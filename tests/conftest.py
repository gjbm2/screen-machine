import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from smconfig import isolate as _isolate  # noqa: E402  cut off from the house, first (smconfig/isolate.py)

_isolate.isolate()

import pytest
import os
import json
from datetime import datetime

# Alerting must never send real emails from test runs; utils/alerts honors
# this env override before config.ALERTING_ENABLED (see utils/alerts/dispatcher.py)
os.environ.setdefault("ALERTING_ENABLED", "0")
# tests never send work to the house renderer's GPU (routes/clip_ease.py _on_gpu): their clips ease on the CPU
os.environ.setdefault("CLIP_EASE_GPU", "0")
# The generation job tracker (routes/jobs) must never write the live jobs.db from tests
import tempfile as _tempfile
os.environ.setdefault("JOBS_DB", os.path.join(_tempfile.mkdtemp(prefix="jobs_tests_"), "jobs.db"))
# ...nor importing the app open the live accounts (routes/auth/spaces.py)
os.environ.setdefault("ACCOUNTS_DB", os.path.join(_tempfile.mkdtemp(prefix="accounts_tests_"), "accounts.db"))
from routes.scheduler_utils import scheduler_contexts_stacks, scheduler_schedule_stacks, scheduler_states, scheduler_logs
from routes.scheduler_utils import VARS_REGISTRY_PATH
from flask import Flask, g
from flask.testing import FlaskClient
import tempfile
from unittest.mock import patch
from scheduler_fakes import MockFuture

# -----------------------------------------------------------------------------
# Pytest global configuration: redirect ALL persistence paths to temp dirs
# -----------------------------------------------------------------------------

def pytest_configure(config):
    """Early-phase hook that runs once at collection time.
    It patches *scheduler_utils* so that **no test can touch production files**,
    even if a particular test module defines its own fixtures or calls the
    code before local fixtures run."""
    from routes import scheduler_utils as _sutils
    
    temp_root = tempfile.mkdtemp(prefix="scheduler_tests_")
    vars_path = os.path.join(temp_root, "_vars.json")
    storage_dir = os.path.join(temp_root, "state")
    os.makedirs(storage_dir, exist_ok=True)

    # Patch the registry path
    _sutils.VARS_REGISTRY_PATH = vars_path

    # Patch the storage path function
    def _mock_get_storage_path(dest_id: str) -> str:
        return os.path.join(storage_dir, f"{dest_id}.json")
    _sutils.get_scheduler_storage_path = _mock_get_storage_path

@pytest.fixture(autouse=True)
def _no_screen_state_push(monkeypatch):
    """A publish in a test never tells real pages anything (routes/screen_state.py pushes through room_service)."""
    from routes import screen_state
    monkeypatch.setattr(screen_state, "push", lambda screen, state: None)


@pytest.fixture
def no_scheduler_thread(monkeypatch):
    """start_scheduler / resume_scheduler start no thread: no event loop is made and the loop's coroutine is closed
    unrun; what they keep in running_schedulers is a pending MockFuture. Returns the futures handed out."""
    import asyncio
    import routes.scheduler as _sched
    futures = []

    def run_coroutine_threadsafe(coro, loop):
        coro.close()
        futures.append(MockFuture())
        return futures[-1]
    monkeypatch.setattr(_sched, "get_event_loop", lambda *a, **k: object())
    monkeypatch.setattr(asyncio, "run_coroutine_threadsafe", run_coroutine_threadsafe)
    return futures


@pytest.fixture
def test_destinations(monkeypatch):
    """The site's destinations are the tests' own, as in scheduler_sim: events thrown to test_dest, a group or global
    reach these (each with a bucket), never the house's screens."""
    import copy
    import routes.utils as _ru
    ids = ["test_dest", "test_dest1", "test_dest2", "test_dest3", "test_destination", "dest1", "dest2", "dest3",
           "test_integration_dest", "integration_test"]
    dests = [{"id": d, "name": d, "groups": ["test_group"], "has_bucket": True, "type": "output_file", "file": d}
             for d in ids]
    real_load = _ru._load_json_once
    monkeypatch.setattr(_ru, "_load_json_once",
                        lambda cat, name, *a, **k: copy.deepcopy(dests) if cat == "destination" else real_load(cat, name, *a, **k))
    return ids


@pytest.fixture
def temp_registry_file(clean_scheduler_state):
    """Get the temporary registry file path from clean_scheduler_state.
    This ensures all tests use the same isolated registry path."""
    return clean_scheduler_state["registry_path"]

@pytest.fixture
def mock_scheduler_context():
    """Create a mock scheduler context."""
    return {
        "vars": {},
        "last_generated": None,
        "publish_destination": "test_dest"
    }

# The scheduler's in-memory state: dicts in routes.scheduler_utils that routes.scheduler, scheduler_api and many tests
# import by name, so a test gets them emptied in place (never swapped for new dicts, which left the names a test
# imported and the ones the code reads pointing at different objects), and they are put back after it.
_SCHEDULER_GLOBALS = ("scheduler_contexts_stacks", "scheduler_schedule_stacks", "scheduler_states", "scheduler_logs",
                      "running_schedulers", "important_triggers", "active_events", "event_history",
                      "last_trigger_executions")


@pytest.fixture
def clean_scheduler_state(monkeypatch, tmp_path, no_scheduler_thread):
    """An empty scheduler: its stacks, states, logs, running loops, events and instruction queues start empty (and
    what was there before comes back after the test), its state files and variable registry go to tmp_path, and
    start_scheduler starts no thread (no_scheduler_thread)."""
    import routes.scheduler_utils as _sutils
    import routes.scheduler_queue as _squeue
    test_storage_dir = tmp_path / "scheduler_storage"
    test_storage_dir.mkdir(exist_ok=True)
    test_registry_dir = tmp_path / "vars_registry"
    test_registry_dir.mkdir(exist_ok=True)
    test_registry_path = str(test_registry_dir / "_vars.json")

    saved = {}
    for name in _SCHEDULER_GLOBALS + ("instruction_queues",):
        d = getattr(_squeue if name == "instruction_queues" else _sutils, name)
        saved[name] = (d, dict(d))
        d.clear()

    monkeypatch.setattr(_sutils, "VARS_REGISTRY_PATH", test_registry_path)
    monkeypatch.setattr(_sutils, "get_scheduler_storage_path",
                        lambda publish_destination: str(test_storage_dir / f"{publish_destination}.json"))

    yield {
        "contexts": _sutils.scheduler_contexts_stacks,
        "schedules": _sutils.scheduler_schedule_stacks,
        "states": _sutils.scheduler_states,
        "logs": _sutils.scheduler_logs,
        "storage_dir": test_storage_dir,
        "registry_path": test_registry_path
    }

    for d, before in saved.values():
        d.clear()
        d.update(before)


@pytest.fixture
def setup_test_destination(clean_scheduler_state):
    """Setup a test destination with a basic context."""
    dest_id = "test_dest"
    
    # Setup empty context stack
    clean_scheduler_state["contexts"][dest_id] = [{
        "vars": {},
        "last_generated": None,
        "publish_destination": dest_id
    }]
    
    # Setup empty schedule stack
    clean_scheduler_state["schedules"][dest_id] = []
    
    # Set state to stopped
    clean_scheduler_state["states"][dest_id] = "stopped"
    
    # Setup empty logs
    clean_scheduler_state["logs"][dest_id] = []
    
    # Add to global stacks to ensure they exist
    from routes.scheduler_utils import scheduler_contexts_stacks, scheduler_schedule_stacks, scheduler_states
    
    scheduler_contexts_stacks[dest_id] = clean_scheduler_state["contexts"][dest_id]
    scheduler_schedule_stacks[dest_id] = clean_scheduler_state["schedules"][dest_id]
    scheduler_states[dest_id] = clean_scheduler_state["states"][dest_id]
    
    return dest_id

@pytest.fixture
def current_time():
    """Return the current time."""
    return datetime.now()

@pytest.fixture
def mock_now():
    """Return the current time (alternative name)."""
    return datetime.now()

@pytest.fixture
def output_list():
    """Provide an empty output list for logging."""
    return []

@pytest.fixture
def mock_scheduler_storage_path(clean_scheduler_state):
    """Get the temporary scheduler storage path from clean_scheduler_state.
    This ensures all tests use the same isolated storage path."""
    return clean_scheduler_state["storage_dir"]

@pytest.fixture
def enable_testing_mode(monkeypatch):
    """Set the TESTING environment variable to use mock services."""
    # Save previous value
    previous_value = os.environ.get('TESTING')
    # Set testing mode
    os.environ['TESTING'] = 'true'
    
    yield
    
    # Restore previous value or remove if it wasn't set
    if previous_value is not None:
        os.environ['TESTING'] = previous_value
    else:
        os.environ.pop('TESTING', None)

@pytest.fixture
def test_schedule_basic():
    """Create a basic test schedule with just initial_actions."""
    return {
        "initial_actions": {
            "instructions_block": [
                {"action": "set_var", "var": "test_var", "input": {"value": "initial_value"}}
            ]
        }
    }

@pytest.fixture
def test_schedule_with_final():
    """Create a test schedule with initial and final actions."""
    return {
        "initial_actions": {
            "instructions_block": [
                {"action": "set_var", "var": "initial_var", "input": {"value": "initial_value"}}
            ]
        },
        "final_actions": {
            "instructions_block": [
                {"action": "set_var", "var": "final_var", "input": {"value": "final_value"}}
            ]
        }
    }

@pytest.fixture
def test_schedule_with_trigger():
    """Create a test schedule with a day_of_week trigger."""
    today = datetime.now().strftime("%A")  # Current day of week
    current_time = datetime.now().strftime("%H:%M")  # Current time
    
    return {
        "initial_actions": {
            "instructions_block": [
                {"action": "set_var", "var": "initial_var", "input": {"value": "initial_value"}}
            ]
        },
        "triggers": [
            {
                "type": "day_of_week",
                "days": [today],
                "scheduled_actions": [
                    {
                        "time": current_time,
                        "trigger_actions": {
                            "instructions_block": [
                                {"action": "set_var", "var": "trigger_var", "input": {"value": "trigger_value"}}
                            ]
                        }
                    }
                ]
            }
        ],
        "final_actions": {
            "instructions_block": [
                {"action": "set_var", "var": "final_var", "input": {"value": "final_value"}}
            ]
        }
    }

@pytest.fixture
def test_schedule_with_event():
    """Create a test schedule with an event trigger."""
    return {
        "initial_actions": {
            "instructions_block": [
                {"action": "set_var", "var": "initial_var", "input": {"value": "initial_value"}}
            ]
        },
        "triggers": [
            {
                "type": "event",
                "value": "TestEvent",
                "trigger_actions": {
                    "instructions_block": [
                        {"action": "set_var", "var": "event_var", "input": {"value": "event_value"}}
                    ]
                }
            }
        ],
        "final_actions": {
            "instructions_block": [
                {"action": "set_var", "var": "final_var", "input": {"value": "final_value"}}
            ]
        }
    }

@pytest.fixture
def test_schedule_generate_animate():
    """Create a test schedule that uses generate and animate instructions."""
    return {
        "initial_actions": {
            "instructions_block": [
                {"action": "set_var", "var": "prompt", "input": {"value": "test prompt for generation"}},
                {
                    "action": "generate",
                    "input": {
                        "prompt": "test prompt for generation"
                    },
                    "refiner": "test_refiner",
                    "workflow": "text-to-image",
                    "history_var": "generation_history"
                },
                {
                    "action": "animate",
                    "input": {
                        "prompt": "animate the generated image"
                    },
                    "refiner": "animator"
                }
            ]
        }
    }

@pytest.fixture
def app(clean_scheduler_state):
    """Create and configure a Flask app for testing."""
    # Create a minimal Flask app for testing
    app = Flask(__name__)
    app.config['TESTING'] = True
    
    # Set the scheduler directory to our test storage directory
    app.config['SCHEDULER_DIR'] = str(clean_scheduler_state["storage_dir"])
    
    yield app

@pytest.fixture
def client(app):
    """A test client for the app."""
    return app.test_client()

@pytest.fixture
def app_context(app):
    """Provide an application context for tests that need it."""
    with app.app_context():
        yield

@pytest.fixture
def request_context(app):
    """Provide a request context for tests that need it."""
    with app.test_request_context():
        yield

@pytest.fixture
def app_request_context(app):
    """Provide both application and request context for tests that need it."""
    with app.app_context():
        with app.test_request_context():
            yield

@pytest.fixture
def test_schedule():
    """Create a test schedule with the correct schema."""
    return {
        "initial_actions": {
            "instructions_block": [
                {"action": "set_var", "var": "initialized", "input": {"value": True}}
            ]
        },
        "triggers": [
            {
                "type": "day_of_week",
                "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                "scheduled_actions": [
                    {
                        "time": "12:00",
                        "trigger_actions": {
                            "instructions_block": [
                                {"action": "set_var", "var": "lunch_time", "input": {"value": True}}
                            ]
                        }
                    }
                ]
            }
        ]
    } 