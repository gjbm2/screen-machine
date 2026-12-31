"""The open ocean's day and weather (aquarium/scene/open-ocean-day.yaml): its light by the hour, its own wind up to a gale, and its school by night.

    aquarium/tools/builder_cpu.sh python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_open_ocean_day.py
"""
from __future__ import annotations

import pickle

import numpy as np
import pytest
import smconfig

from aquarium.service import breeze, config
from aquarium.service.daylight import Day

SPEC = smconfig.read_data(config.SCENE_DIR / "open-ocean-day.yaml")
VIEWS = [{"eye": [x, -.065, 1.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x in (-1.99, 1.99)]


def at(hour: float) -> dict:
    d = Day(SPEC)
    d.hour = hour
    return d.light(hour)


def water(light: dict) -> float:
    """What the open water's veil comes to in green, where most of its light is: sky x its colour x the water's, by the exposure."""
    return light["sky.intensity"] * light["sky.color"][1] * light["water.color"][1] * 2 ** light["exposure.bias"]


def test_the_record_has_its_day():
    e = config.load_exhibit(config.EXHIBIT_DIR / "open-ocean.yaml")
    assert e.day == "open-ocean-day.yaml" and (config.SCENE_DIR / e.day).is_file()


def test_noon_is_the_level_as_built():
    noon = at(12.0)
    assert {k: v for k, v in noon.items() if k != "sun.dir"} == {k: v for k, v in SPEC["built"].items() if k != "sun.dir"}
    assert np.allclose(noon["sun.dir"], SPEC["built"]["sun.dir"], atol=.01)       # 62 degrees up, 8 to the right, as aq_open_water builds it


def test_the_night_is_dark_but_not_black():
    """Owner, 27 Dec: half the day is far too much, and the TVs cannot show real moonlight. As the reef's since 28 Dec: some 2.3 % of noon (day.yaml),
    and not a sixth of the night before that, which was black. These are the numbers before the tone curve: its dark toe takes some 8 % of noon
    here to 2.3 % on the screen (measured in Unreal, 28 Dec)."""
    day, night = water(at(12.0)), water(at(0.0))
    assert .06 < night / day < .11
    for hour in (21.0, 0.0, 3.0):
        assert water(at(hour)) / day < .11
    assert at(0.0)["sun.intensity"] < .1 * at(12.0)["sun.intensity"]


def test_morning_and_evening_are_low_and_golden():
    for hour in (6.2, 17.8):
        L = at(hour)
        assert L["sun.color"][2] < .5 * L["sun.color"][0]                          # golden
        assert L["sun.shafts"] > SPEC["built"]["sun.shafts"]                       # long slanting shafts
        assert L["sun.dir"][1] < .75                                               # low, as low as the window lets it


def test_the_hours_between():
    d = Day(SPEC)
    for hour in np.arange(0, 24, .25):
        d.hour = float(hour)
        assert 0 <= d.night <= 1
        L = d.light(float(hour))
        assert all(np.isfinite(np.ravel(v)).all() for v in L.values())
    d.follow(0.0)
    assert d.goal() == 0.0                                                          # midnight
    d.follow(0.7)
    assert d.goal() == 12.0


def test_its_wind_goes_up_to_a_gale_and_the_reefs_stays():
    table = breeze.check(SPEC["wind"])
    cvars, swell = breeze.settings(1.0, table)
    assert cvars["sm.Sea.Wind"] == 14.0 and swell == 6.0 and set(cvars) == set(breeze.SEA)
    assert breeze.settings(.5, table) == ({"sm.Sea.Wind": 7.0, "sm.Sea.Fetch": 4.0, "sm.Sea.Chop": 1.4, "sm.Sea.Gust": 1.0}, 1.0)
    assert breeze.settings(1.0) == ({"sm.Sea.Wind": 11.0, "sm.Sea.Fetch": 6.0, "sm.Sea.Chop": 1.6, "sm.Sea.Gust": 1.15}, 1.6)       # the reef's, as before
    b = breeze.Breeze(clock=lambda: 0.0)
    b.scene(SPEC["wind"])
    b.follow(1.0)
    sea = b.step(0.0, at_once=True)
    assert sea["sm.Sea.Wind"] == 14.0 and b.swell == 6.0 and b.status()["wind_ms"] == 14.0
    b.scene(None)
    b.new_engine()
    assert b.step(1.0, at_once=True)["sm.Sea.Wind"] == 11.0 and b.swell == 1.6
    for bad in ({**SPEC["wind"], "sm.Sea.Swell": [1, 1, 1, 1]}, {k: v for k, v in SPEC["wind"].items() if k != "sm.Sea.Gust"}, {**SPEC["wind"], "at": [0, .6, .5, 1]}):
        with pytest.raises(ValueError):
            breeze.check(bad)


def test_the_service_takes_the_scenes_wind(monkeypatch):
    from aquarium.service import __main__ as service
    s = service.Service.__new__(service.Service)
    s.breeze, s.exhibit = breeze.Breeze(), config.load_exhibit(config.EXHIBIT_DIR / "open-ocean.yaml")
    s.day = Day(SPEC)
    s._take_wind()
    assert s.breeze.table["sm.Sea.Wind"][-1] == 14.0
    s.day = service.NoDay()
    s._take_wind()
    assert s.breeze.table is None
    s.day = Day({**SPEC, "wind": {"at": [0, 1]}})
    s._take_wind()                                                                  # said, and the reef's blows
    assert s.breeze.table is None


@pytest.fixture(scope="module")
def ocean():
    from aquarium.service.world.open_ocean import World
    return World(None, 5, VIEWS)


def test_by_night_the_school_comes_apart_and_by_day_it_is_a_ball_again(ocean):
    w, day = ocean, dict(ocean.school.row)
    hungry = [a.hungry for a in w.sharks.all]
    w.set_night(1.0)
    r = w.school.row
    assert r["apart"] > 1.8 * day["apart"] and r["align"] < .6 * day["align"] and r["gather"] < day["gather"]
    w.set_night(.55)                                                                # dusk: the sharks are keenest
    assert all(a.hungry[0] < .5 * h[0] for a, h in zip(w.sharks.all, hungry))
    for _ in range(30):
        w.step()
    w.set_night(0.0)
    from aquarium.service.world.open_ocean import LOOSE
    assert {k: w.school.row[k] for k in LOOSE} == pytest.approx({k: day[k] for k in LOOSE})
    assert all(a.hungry == pytest.approx(h) for a, h in zip(w.sharks.all, hungry))


def test_a_night_world_kept_and_read_back_goes_on_the_same():
    from aquarium.service.world.open_ocean import World
    w = World(None, 3, VIEWS, night=1.0)
    again = pickle.loads(pickle.dumps(w))
    assert again.school.row["apart"] == w.school.row["apart"] and again.night == 1.0
    for n in range(30):
        w.step()
        again.step()
        assert bytes(w.message(n, w.t, 1)) == bytes(again.message(n, again.t, 1)), n
