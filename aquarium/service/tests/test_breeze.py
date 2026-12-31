import numpy as np
import pytest

from aquarium.service.breeze import AT, SEA, SWELL, Breeze, wander


def run(b, seconds, start=0.0, dt=0.25):
    said, levels = {}, []
    for t in np.arange(start, start + seconds, dt):
        out = b.step(float(t))
        for k, v in out.items():
            said.setdefault(k, []).append(v)
        levels.append(b.level)
    return said, levels


def test_a_new_engine_is_told_everything_once():
    b = Breeze()
    b.follow(0.5)
    first = b.step(0.0, at_once=True)
    assert set(first) == set(SEA) and first["sm.Sea.Wind"] == 7.0
    assert b.step(1.0) == {}
    b.new_engine()
    assert b.step(1.1) == first


def test_by_hand_it_is_there_in_seconds_and_never_jumps():
    b = Breeze()
    b.follow(0.0)
    b.step(0.0, at_once=True)
    b.follow(1.0)
    _, up = run(b, 15, 0.25)
    assert np.argmax(np.array(up) > 0.9) * 0.25 < 4 and np.abs(np.diff(up)).max() < 0.25
    assert b.swell > 0.95 * SWELL[-1]
    b.follow(0.0)
    _, down = run(b, 15, 15.25)
    assert np.argmax(np.array(down) < 0.1) * 0.25 < 4
    assert b.swell < 0.05


def test_by_itself_it_builds_in_half_a_minute_and_dies_down_slower_and_the_swell_below_is_slower_still(monkeypatch):
    b = Breeze()
    b.follow("auto")
    to = [0.0]
    monkeypatch.setattr(b, "goal", lambda night: to[0])
    b.step(0.0, at_once=True)
    to[0] = 1.0
    said, up = run(b, 20, 0.25)
    assert b.level > 0.85 and b.swell < 0.6 * SWELL[-1]
    _, more = run(b, 40, 20.25)
    to[0] = 0.0
    _, down = run(b, 60, 60.25)
    assert 10 < np.argmax(np.array(up + more) > 0.9) * 0.25 < 30 < np.argmax(np.array(down) < 0.1) * 0.25 < 60
    assert np.abs(np.diff(said["sm.Sea.Wind"])).max() < 1.0
    assert np.abs(np.diff(up)).max() < 0.05


def test_by_itself_it_is_mostly_light_with_rare_calms_and_blows_and_too_slow_to_see():
    v = np.array([wander(1.8e9 + 100 * i) for i in range(200_000)])         # 231 days
    wind = np.interp(v, (0, 0.5, 1), (1, 7, 11))
    assert ((wind > 2) & (wind < 7)).mean() > 0.75
    assert 0.01 < (wind < 1.5).mean() < 0.15 and 0.005 < (wind > 8.5).mean() < 0.12
    assert np.abs(np.diff(v)).max() < 0.05                                  # in 100 s
    hour = np.abs(wind[36:] - wind[:-36])
    assert 0.5 < np.median(hour) < 2.5                                      # an evening shows it
    b = Breeze(clock=lambda: 1.8e9)
    b.follow("auto")
    assert b.goal(1.0) < b.goal(0.0)


def test_by_itself_the_waves_the_gusts_and_the_swell_below_go_together():
    now = [1.8e9]
    b = Breeze(clock=lambda: now[0])
    b.follow("auto")
    told, off, most = b.step(0.0, at_once=True), [], 0.0
    for t in np.arange(2.0, 86400.0, 2.0):
        now[0] = 1.8e9 + t
        out = b.step(float(t))
        most = max(most, abs(out.get("sm.Sea.Wind", told["sm.Sea.Wind"]) - told["sm.Sea.Wind"]))
        told |= out
        off.append([told[n] - np.interp(b.level, AT, SEA[n][0]) for n in SEA] + [b.swell - np.interp(b.level, AT, SWELL)])
    off = np.abs(off).max(0)
    assert off[0] < 0.05 and off[1] < 0.04 and off[2] < 0.011 and off[3] < 0.011      # wind, fetch, chop, gusts: what the engine has
    assert off[4] < 0.06                                                              # the swell: a minute behind, no more
    assert most < 0.06                                                                # m/s a step


def test_only_a_level_or_auto():
    b = Breeze()
    for bad in (1.5, -0.1, "windy"):
        with pytest.raises(ValueError):
            b.follow(bad)
