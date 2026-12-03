"""A restart never loses an important block (owner, 3 Dec: "a restart can't fuck a daily scheduler"; the cloud's
Commission_day was cut short 10 s in by a Flask restart and the screens kept the previous day's set).

On the simulated house (scheduler_sim.py): the real loop step and queue; Sim.restart loses what is in memory, as
Flask restarting does. routes/scheduler_inflight.py is what is tested.
"""
from datetime import datetime

import pytest

import routes.scheduler_inflight as inflight
from scheduler_sim import Sim
from test_scheduler_e2e import names, on, pub, wait

START = datetime(2026, 12, 3, 3, 0, 0)
HOUSE = {"north": ["room"], "cloud": ["room"]}


@pytest.fixture
def sim(monkeypatch, tmp_path):
    return Sim(monkeypatch, tmp_path, START, HOUSE)


def test_an_important_block_cut_short_by_a_restart_runs_again_from_the_start(sim):
    sim.install("north", {"triggers": [on("Commission", pub("one"), wait(60), pub("two"), important=True)]})
    sim.throw("north", "Commission")
    sim.run(seconds=10)
    assert names(sim.shown("north")) == ["one"]
    sim.restart("north")
    sim.run(seconds=120)
    assert names(sim.shown("north")) == ["one", "one", "two"]


def test_its_event_comes_back_with_it(sim):
    sim.install("north", {"triggers": [on("Go", pub("{{ _event.payload.pic }}"), wait(60), pub("end"),
                                          important=True)]})
    sim.throw("north", "Go", payload={"pic": "theirs"})
    sim.run(seconds=10)
    sim.restart("north")
    sim.run(seconds=120)
    assert names(sim.shown("north")) == ["theirs", "theirs", "end"]


def test_a_finished_block_is_not_run_again(sim):
    sim.install("north", {"triggers": [on("Go", pub("a"), pub("b"), important=True)]})
    sim.throw("north", "Go")
    sim.run(seconds=10)
    sim.restart("north")
    sim.run(seconds=60)
    assert names(sim.shown("north")) == ["a", "b"]


def test_a_terminated_block_is_not_run_again(sim):
    sim.install("north", {"triggers": [on("Go", pub("a"), {"action": "terminate", "mode": "block"}, wait(60),
                                          pub("never"), important=True)]})
    sim.throw("north", "Go")
    sim.run(seconds=10)
    sim.restart("north")
    sim.run(seconds=120)
    assert names(sim.shown("north")) == ["a"]


def test_a_normal_block_is_not_run_again(sim):
    sim.install("north", {"triggers": [on("Go", pub("a"), wait(60), pub("b"))]})
    sim.throw("north", "Go")
    sim.run(seconds=10)
    sim.restart("north")
    sim.run(seconds=120)
    assert names(sim.shown("north")) == ["a"]


def test_a_block_that_keeps_being_cut_short_stops_after_its_attempts(sim):
    sim.install("north", {"triggers": [on("Go", pub("a"), wait(60), pub("b"), important=True)]})
    sim.throw("north", "Go")
    sim.run(seconds=10)
    for _ in range(inflight.MAX_ATTEMPTS + 2):
        sim.restart("north")
        sim.run(seconds=70)          # the wait it was in is waited out (it is in the saved context), then "a" again
    assert names(sim.shown("north")) == ["a"] * (inflight.MAX_ATTEMPTS + 1)


def test_a_deliberate_stop_is_not_undone_by_a_restart(sim):
    import routes.scheduler_queue as sq
    sim.install("north", {"triggers": [on("Go", pub("a"), wait(60), pub("b"), important=True)]})
    sim.throw("north", "Go")
    sim.run(seconds=10)
    sq.clear_instruction_queue("north")      # what stop_scheduler and an unload do
    sim.restart("north")
    sim.run(seconds=120)
    assert names(sim.shown("north")) == ["a"]
