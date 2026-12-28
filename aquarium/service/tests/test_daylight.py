"""The reef's day: continuous, the level's own at noon, and a clock that gives the evening a pleasant length."""
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

import smconfig
from aquarium.service import config
from aquarium.service.daylight import CLOUD, LATER, LOWEST, MOST_SLIDE, STEP, Day, _slide, sun_outside

SPEC = smconfig.read_data(config.SCENE_DIR / "day.yaml")
LONDON = {"lat": 51.5074, "lon": -0.1278}
LEVEL = {"sun.intensity": 31.0, "sun.shafts": 3.0, "sun.color": [1.0, 0.9, 0.8], "sun.dir": [0.3, 0.9, -0.316], "sky.intensity": 0.7,
         "sky.color": [1.0, 0.95, 0.9], "water.color": [1.0, 1.0, 1.0], "exposure.bias": 0.2,
         "mpc.Caustics": 0.9, "mpc.Rays": 1.0}


def at(h, m=0, month=12, day=21, zone=0):
    return datetime(2026, month, day, h, m, tzinfo=timezone(timedelta(hours=zone)))


def settle(d, t=0.0, seconds=60):
    """Every round of sets until then."""
    rounds = [(s, r) for s in np.arange(t, t + seconds, 0.25) if (r := d.step(float(s)))]
    return rounds


def test_noon_is_the_level_as_built():
    d = Day(SPEC)
    d.engine(LEVEL)
    noon = {**d.built, "sun.dir": d._sun(12.0)}
    assert d.hour == 12 and d.light(12.0) == noon and d.night == 0
    assert set(d.step(0.0, at_once=True)) == {"sun.dir"} and settle(d) == []        # nothing else is sent at all
    d.follow(0.0)
    assert settle(d)
    d.follow(0.7)
    settle(d, 100)
    assert d.sent == noon                           # and exactly the same again after a night
    key = next(k for k in SPEC["keys"] if k["hour"] == 12)
    assert [key[k] for k in ("sun", "shafts", "sky", "caustics", "rays", "exposure", "night")] == [1, 1, 1, 1, 1, 0, 0]


def test_the_day_is_continuous_and_the_sun_stays_in_its_window():
    d = Day(SPEC)
    hours = np.arange(0, 24.001, 1 / 60)
    looks = [d.light(h % 24) for h in hours]
    for path, step in STEP.items():
        v = np.array([k[path] for k in looks], float).reshape(len(hours), -1)
        assert np.abs(np.diff(v, axis=0)).max() < 3.5 * step, path      # a minute of the reef's day hardly shows
        assert np.allclose(v[0], v[-1])
    sun = np.array([k["sun.dir"] for k in looks])
    assert np.allclose(np.linalg.norm(sun, axis=1), 1, atol=1e-4)
    assert np.degrees(np.arcsin(sun[:, 1])).min() >= LOWEST - 0.01 and np.hypot(sun[:, 0], sun[:, 2]).min() > 0.1
    assert np.array([k["sun.color"] for k in looks]).max() <= 1
    # night is dark but not black: the reef's shadows, and the water, which keeps less. Brighter reads as a dull afternoon, not a moon (owner, 23 Dec)
    # In stops against the light the night was judged with: a fill of 0.65 on the reef, and the water's own light at 1 (0.6 since 25 Dec: aq_materials.LOOK).
    dark = np.array([k["exposure.bias"] + np.log2(k["sky.intensity"] * k["sky.color"][1]
                                                  * np.array([1 / 0.65, k["water.color"][1] / d.built["sky.intensity"] * 0.6])) for k in looks]).min(0)
    # 28 Dec (owner: "quite a bit darker", now that the TVs show HDR): 1.5 stops less on the reef and one in the water. On the TV that is a quarter of the
    # night before it and 2 % of noon, for the tone curve takes low light down further; a sixth of the light came out black
    assert -3.9 < dark[0] < -3.3 and -7.3 < dark[1] < -6.4
    moon = d.light(0.0)["sun.intensity"] * 2 ** d.light(0.0)["exposure.bias"] / d.light(12.0)["sun.intensity"]
    assert 0.09 < moon < 0.13


def test_an_older_plug_in_gets_a_night_it_can_draw():
    d, old = Day(SPEC), Day(SPEC)
    old.engine({})                                  # it cannot say what its light is
    old.step(-10.0, at_once=True)
    old.follow(0.0)
    told = [p for _, r in settle(old) for p in r]
    assert told and not set(told) & set(LATER)
    new, was = d.light(0.0), old.light(0.0)
    assert was["sky.intensity"] == pytest.approx(new["sky.intensity"] * (new["sky.color"][1] * new["water.color"][1]) ** .5, rel=1e-3)
    assert old.light(12.0)["sky.intensity"] == d.light(12.0)["sky.intensity"]


def test_another_scene_needs_only_the_keys_it_has():
    spec = {"keys": [{"hour": 0, "sky": 0.2, "exposure": -1, "night": 1}, {"hour": 12, "sky": 1, "exposure": 0, "night": 0}],
            "slider": [[0, 24], [1, 12]], "clock": SPEC["clock"], "built": {"sky.intensity": 2.0, "exposure.bias": 0.5}}
    d = Day(spec)
    d.engine({"sky.intensity": 3.0, "exposure.bias": 0.0})
    d.follow(0.0)
    settle(d)
    assert d.sent == {"sky.intensity": 0.6, "exposure.bias": -1.0} and d.night == 1


def test_the_slider_keeps_its_ends():
    d = Day(SPEC)
    for value, hour in SPEC["slider"]:
        d.follow(value)
        assert d.goal() == hour % 24
    assert d.light(8.0)["exposure.bias"] == 0.4 and d.light(0.0)["exposure.bias"] < -0.8
    for bad in (-0.1, 1.5, float("nan"), "noon", None):
        with pytest.raises((ValueError, TypeError)):
            d.follow(bad)


def test_the_sun_crosses_from_left_to_right_and_the_moon_has_its_own_way():
    d = Day(SPEC)

    def lean(value):                                # of the shafts on the screen, degrees: - from the left
        d.follow(value)
        x, y, _ = d.light(d.goal())["sun.dir"]
        return np.degrees(np.arctan2(x, y))
    assert -45 <= lean(1.0) <= -38 and abs(lean(0.7)) < 10 and 28 < lean(0.45) < 38 and 40 < lean(0.3) <= 48
    assert np.diff([lean(v) for v in np.arange(1.0, 0.29, -0.05)]).min() > 1        # every step of the slider shows
    for value in (0.1, 0.0):
        assert abs(lean(value)) <= 25 and d.light(d.goal())["sun.dir"][2] < -0.3    # high, and beyond the reef
    assert lean(0.0) - lean(0.1) > 15


def test_a_jump_takes_a_few_seconds_and_a_few_messages():
    d = Day(SPEC)
    d.follow(0.0)
    assert d.step(0.0) and 12 < d.hour < 18          # by way of the afternoon
    rounds = settle(d)
    assert 4 <= rounds[-1][0] <= 8 and np.diff([t for t, _ in rounds]).min() >= 2.0
    assert d.sent == d.light(0.0) and d.night == 1
    assert settle(d, 100) == []
    d.follow(1.0)                                   # from the night to the morning by way of the dawn
    d.step(200.0)
    assert 0 < d.hour < 9


@pytest.mark.parametrize("way", [(0.7, 0.0), (0.45, 0.0), (0.45, 0.1), (0.0, 0.7), (1.0, 0.0), (0.0, 1.0), (0.7, 0.45), (0.7, 1.0), (0.7, "auto"), (0.0, "auto")])
def test_the_light_never_swings_across_the_sand_in_full_view(way):
    clock = [at(20)]
    d = Day(SPEC, LONDON, now=lambda: clock[0])
    d.follow(way[0])
    d.step(0.0, at_once=True)
    d.follow(way[1])
    t, was, last = 0.0, dict(d.sent), 0.0
    while t < 40:
        t += 0.25
        clock[0] += timedelta(seconds=0.25)
        if d.step(t):
            if _slide(was["sun.dir"], d.sent["sun.dir"]) > MOST_SLIDE:      # turned: out of sight before it and all through it
                for look in (was, d.sent):
                    assert all(look[p] <= d.built[p] * v + STEP[p] for p, v in CLOUD.items())
            was, last = dict(d.sent), t
            if way[1] != "auto":
                assert t <= 8
    goal = d.light(d.goal())
    for p, step in STEP.items():
        assert np.abs(np.subtract(goal[p], d.sent[p])).max() <= (1.01 * step if way[1] == "auto" else 0), p


def test_a_small_move_of_the_slider_does_not_blink():
    d = Day(SPEC)
    d.step(-10.0, at_once=True)
    d.follow(0.65)
    assert all(r.get("mpc.Caustics", 1) == 1 for _, r in settle(d)) and d.sent == d.light(d.goal())


def test_following_the_clock_sends_little():
    clock = [at(16)]
    d = Day(SPEC, LONDON, now=lambda: clock[0])
    d.follow("auto")
    d.step(0.0, at_once=True)
    was, sent, moving = dict(d.sent), 0, 0
    for s in range(6 * 3600):
        clock[0] = at(16) + timedelta(seconds=s)
        r = d.step(float(s + 10))
        sent, moving = sent + len(r), moving + ("sun.dir" in r)
        for p, v in r.items():
            assert np.abs(np.subtract(v, was[p])).max() < 2 * STEP[p]
        was.update(r)
    print(f"{sent} sets in six hours, {moving} of them moved the sun")
    assert d.night > 0.9 and sent < 6 * 3600 / 8 and moving < 6 * 3600 / 30


def test_sunrise_and_sunset_outside():
    for when, rise, fall in ((at(12), 8 + 4 / 60, 15 + 53 / 60), (at(12, month=6, zone=1), 4 + 43 / 60, 21 + 21 / 60)):
        assert sun_outside(when, **LONDON) == pytest.approx((rise, fall), abs=0.1)
    assert np.isfinite(sun_outside(at(12), 80.0, 20.0)).all()


def test_the_clock_on_the_wall():
    d = Day(SPEC, LONDON)
    winter, summer = d.sun_times(at(12)), d.sun_times(at(12, month=6, zone=1))
    assert 7 < winter[0] < 8 and 19 < winter[1] < 19.6 and 6 < summer[0] < 7 and 20.6 < summer[1] < 21.2
    hours = np.array([d.on_the_clock(at(0) + timedelta(minutes=m)) for m in range(24 * 60)])
    step = np.diff(np.r_[hours, hours[0]]) % 24
    assert step.min() > 0.6 / 60 and step.max() < 1.6 / 60                  # goes once round, evenly enough
    look = {h: d.on_the_clock(at(h)) for h in (9, 13, 18, 20, 22)}
    assert 7 < look[9] < 9 and 11 < look[13] < 12.5 and 16 < look[18] < 17.5 and 18 < look[20] < 19.5 and look[22] > 20
    assert Day(SPEC).on_the_clock(at(20)) == pytest.approx(18)              # no place given: an even day
