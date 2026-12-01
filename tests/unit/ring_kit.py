"""Running a schedule's block as the scheduler loop does, at a fixed time, for the day's-set tests (test_day_ring.py)
and a deployment's own live-schedule tests (deployments/<id>/tests)."""
from datetime import datetime as real_datetime

import pytest

import routes.scheduler as sch
import routes.scheduler_utils as su
from routes.scheduler_queue import get_instruction_queue

DEST = "test-ring"


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    """No scheduler state written to disk, no exported-var registry."""
    monkeypatch.setattr(sch, "update_scheduler_state", lambda *a, **k: None)
    monkeypatch.setattr(sch, "get_context_stack", lambda d: [])
    get_instruction_queue(DEST).clear()


def at(monkeypatch, hh, mm):
    class Fixed(real_datetime):
        @classmethod
        def now(cls, tz=None):
            return real_datetime(2026, 11, 24, hh, mm, 0)
    monkeypatch.setattr(su, "datetime", Fixed)


def run(block, ctx, important=False, generate=None):
    """Run a block as the scheduler loop does (queue, front-pushed for_each rounds, terminate), skipping imports and
    recording waits and publishes instead of doing them (generate(instruction, ctx) stands in for a generation)."""
    q = get_instruction_queue(DEST)
    q.clear()
    q.push_block(block, important=important)
    done = []
    while (e := q.pop_next()):
        ins = e["instruction"]
        if ins.get("action") == "import_var":
            continue
        if ins.get("action") in ("wait", "publish", "animate", "generate"):
            done.append(su.process_instruction_jinja(ins, ctx, DEST))
            if generate and ins["action"] == "generate":
                generate(done[-1], ctx)
            continue
        if sch.run_instruction(ins, ctx, real_datetime.now(), [], DEST) == "EXIT_BLOCK":
            q.remove_block(e.get("block"))                                       # as the loop does
    return done
