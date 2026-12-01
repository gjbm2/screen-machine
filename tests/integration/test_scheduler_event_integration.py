"""Events thrown to a running scheduler reach its triggers, each with its own payload, on the simulated house of
tests/unit/scheduler_sim.py (the real loop step, queue, triggers and event store on a clock the test moves).

These were wall-clock tests on a real scheduler thread (2-9 s of sleeps each, reading the state file) with the old
event API (scope "dest" + dest_id) and set_var's old fields (var_name / value at the top); same checks, today's API."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "unit"))
from scheduler_sim import Sim  # noqa: E402
from routes.scheduler_utils import event_history  # noqa: E402

DEST = "test_integration_dest"


def on(event, var):
    """An event trigger that keeps "<payload.value> at <created_at>" in var."""
    return {"type": "event", "value": event,
            "trigger_actions": {"instructions_block": [
                {"action": "set_var", "var": var,
                 "input": {"value": "{{ _event.payload.value }} at {{ _event.created_at }}"}}]}}


SCHEDULE = {"triggers": [on("event_one", "last_event_one"), on("event_two", "last_event_two")]}


@pytest.fixture
def sim(monkeypatch, tmp_path):
    s = Sim(monkeypatch, tmp_path, datetime(2026, 12, 1, 12, 0), {DEST: ["room"]})
    s.install(DEST, SCHEDULE)
    s.run(seconds=2)
    return s


def consumed(key):
    return {e.unique_id for e in event_history.get(DEST, []) if e.key == key and e.status == "CONSUMED"}


def test_multiple_events_variables(sim):
    """Each event sets its own variable, and _event is gone once its block has run."""
    sim.throw(DEST, "event_one", {"value": "First event data"})
    sim.run(seconds=2)
    sim.throw(DEST, "event_two", {"value": "Second event data"})
    sim.run(seconds=2)

    v = sim.vars(DEST)
    assert "First event data" in v["last_event_one"]
    assert "Second event data" in v["last_event_two"]
    assert "_event" not in v
    assert len(consumed("event_one")) == 1 and len(consumed("event_two")) == 1


def test_rapid_fire_events(sim):
    """Five events thrown at once all run, in the order thrown (a trigger takes one of its events a tick)."""
    for i in range(5):
        sim.throw(DEST, "event_one", {"value": f"Rapid event #{i + 1}"})
    seen = []
    for _ in range(15):
        sim.run(seconds=1)
        v = sim.vars(DEST).get("last_event_one")
        if v and (not seen or seen[-1] != v):
            seen.append(v)
    assert [v.split(" at ")[0] for v in seen] == [f"Rapid event #{i + 1}" for i in range(5)]

    assert "Rapid event #5" in sim.vars(DEST)["last_event_one"]
    assert len(consumed("event_one")) == 5


def test_event_payload_access(sim):
    """A nested payload is there for the block's Jinja."""
    payload = {"nested": {"data": {"value": "test_value"}}, "array": [1, 2, 3], "boolean": True}
    sim.install(DEST, {"triggers": [{"type": "event", "value": "event_one", "trigger_actions": {"instructions_block": [
        {"action": "set_var", "var": "last_event_one",
         "input": {"value": "{{ _event.payload.nested.data.value }} {{ _event.payload.array | sum }}"}}]}}]})
    sim.throw(DEST, "event_one", payload)
    sim.run(seconds=2)

    assert sim.vars(DEST)["last_event_one"] == "test_value 6"
    assert len(consumed("event_one")) == 1
