"""The reef's night: they swim to bed and back, each in its own time, and a whole day hurts nobody."""
from types import SimpleNamespace

import numpy as np
import pytest

from aquarium.service.daylight import Day
from aquarium.service.tests.test_daylight import SPEC
from aquarium.service.tests.test_world import real_reef, watch
from aquarium.service.world import EVENTS
from aquarium.service.world.brain import SLEEP, TRAVEL
from aquarium.service.world.programme import Programme
from aquarium.service.world.sim import World
from aquarium.service.world.terrain import stand_in


@pytest.fixture(scope="module")
def flat():
    return stand_in()


def run(w, seconds, each=lambda: None):
    for _ in range(round(seconds * 60)):
        w.step()
        each()


def out(w):
    a = w.animals
    return int((~a.asleep & a.active & w.windows.shows(a.pos, w.terrain)).sum())


def test_they_go_in_when_the_light_goes_and_come_out_when_it_returns(flat):
    w = World("", 3, terrain=flat)
    w.programme.next = dict.fromkeys(EVENTS, np.inf)
    a, night = w.animals, w.night
    run(w, 5)
    day, sleepers = out(w), int(night.sleeps.sum())
    assert not a.asleep.any() and sleepers > 500
    home = w.brain.home.copy()
    w.set_night(1.0)                                # the slider: quickly, but not all at once
    run(w, 3)
    assert 0 < night.abed.sum() and a.asleep.sum() < 0.3 * sleepers
    run(w, 72)
    assert a.asleep.sum() > 0.95 * sleepers and out(w) < 0.15 * day
    seen = a.asleep & w.windows.shows(a.pos, w.terrain)
    ledge = np.concatenate([w.cast.slots(s) for s in ("parrotfish", "wrasse")])
    assert seen[ledge].sum() <= 2                   # of 22: on half of the seeds one or two find no hidden bed in reach
    still = a.pos.copy()
    run(w, 4)
    assert np.median(np.linalg.norm(a.pos - still, axis=1)[a.asleep]) < 0.03
    snappers = w.cast.slots("snapper")
    assert not a.asleep[snappers].any() and w.night.habits(snappers[0])["controller"] == "resident"
    w.set_night(0.0)
    run(w, 75)
    assert not a.asleep.any() and night.back.sum() < 0.03 * sleepers and out(w) > 0.85 * day
    k = night.sleeps & (w.cast.column("controller") == "hover")
    assert np.median(np.linalg.norm(a.base - home, axis=1)[k]) < 0.6


def test_in_a_slow_dusk_they_go_one_after_another(flat):
    w = World("", 3, terrain=flat)
    k = np.flatnonzero(w.night.sleeps)
    when = np.full(w.cast.n, np.inf)

    def each():
        w.set_night(min(1.0, w.t / 120))            # two minutes for what takes two hours
        when[w.night.abed & np.isinf(when)] = w.t
    run(w, 125, each)
    assert np.isfinite(when[k]).all()
    assert np.histogram(when[k], np.arange(0, 126, 5))[0].max() < 0.15 * len(k)
    assert np.median(when[w.cast.slots("wrasse")]) < np.median(when[w.cast.slots("anthias")])


def test_a_night_that_was_there_from_the_start(flat):
    w = World("", 3, terrain=flat, night=1.0)
    run(w, 6)
    assert w.animals.asleep.sum() > 0.98 * w.night.sleeps.sum()


def test_one_that_gave_up_on_the_way_goes_on_to_its_hidden_bed_after_a_rest(flat):
    w = World("", 3, terrain=flat, night=1.0)
    night, a = w.night, w.animals
    for name, again in (("parrotfish", True), ("chromis", False)):
        i = int(w.cast.slots(name)[0])
        night.bed[i] = a.base[i]                    # lay down where it was, far from its own
        night.own[0][i] = a.base[i] + [0.5, 0.2, -0.4]
        w.brain.mode[i] = SLEEP
        night.leads(i)
        assert (w.brain.mode[i] == TRAVEL) == again and bool(a.asleep[i]) != again


def test_the_same_seed_is_the_same_night(flat):
    def go():
        w = World("", 4, terrain=flat)
        for level in (0.4, 1.0, 0.0):
            w.set_night(level)
            run(w, 6)
        return w.message(1, 1.0)
    assert go() == go()


def test_a_whole_day_at_speed(flat):
    """Noon to noon in under three minutes, visitors and all, on the real reef if there is one: watch() sees that nothing goes
    through rock or glass or pops."""
    scene = real_reef()
    w = World(scene or "", 11, terrain=None if scene else flat)
    day, step, seconds = Day(SPEC), w.step, 170

    def on():
        w.set_night(float(day._at("night", (12 + 24 * min(w.t / seconds, 1)) % 24)))        # and noon it stays, until the last have left
        step()
    w.step = on
    seen = watch(w, seconds, ["shark", "fusiliers", "trevally", "shark", "startle", "surgeonfish"])
    print(f"tick {np.percentile(seen['ms'], 50):.2f} ms p50, {np.percentile(seen['ms'], 99):.2f} ms p99")
    assert seen["rock"] > 0 and seen["glass"] <= -0.3 + 1e-6 and seen["pops"] == 0
    assert seen["yaw"] < 0.30 and seen["hop"] < 0.06
    assert w.night.dark.sum() == 0


def test_the_shark_comes_more_often_at_night_and_the_rest_less():
    def visits(level):
        w = SimpleNamespace(t=0.0, rng=np.random.default_rng(1), passes=[], night=SimpleNamespace(level=level, visits=SPEC["visits"]),
                            boat=SimpleNamespace(there=False, headline=False))
        p, count = Programme(w), dict.fromkeys(EVENTS, 0)

        def start(name):
            from aquarium.service.world.programme import GAPS_MIN
            count[name] += 1
            p.next[name] = w.t + 60 * w.rng.uniform(*GAPS_MIN[name])
            return True
        p.start = start
        for s in range(48 * 3600):
            w.t = float(s)
            p.step()
        return count
    day, night = visits(0.0), visits(1.0)
    assert 2 < night["shark"] / day["shark"] < 4
    assert night["fusiliers"] < 0.25 * day["fusiliers"] and night["eagle_ray"] < day["eagle_ray"] and night["cleaning"] == 0
