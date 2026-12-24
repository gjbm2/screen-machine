"""The jellyfish's lamp: slow, even, never brighter or darker by itself, and as bright as the room needs."""
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from aquarium.service import glow as G
from aquarium.service.glow import AT, DAY, END, Glow, tint

LONDON = {"lat": 51.5074, "lon": -0.1278}
_LMS = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]])


def lab(rgb):
    """Linear red green blue -> OKLab, by its author's own numbers."""
    return np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099],
                     [.0259040371, .7827717662, -.8086757660]]) @ np.cbrt(_LMS @ np.array(rgb))


CLOCK = [None]


def glow(h=23.0, location=None):
    CLOCK[0] = datetime(2026, 12, 23, tzinfo=timezone.utc) + timedelta(hours=h)
    return Glow(location, now=lambda: CLOCK[0])


def run(g, seconds, t=0.0, every=0.25):
    """Every round of sets until then, as it is made."""
    for k in range(round(seconds / every)):
        if out := g.step(t + k * every):
            yield t + k * every, out


def test_every_colour_is_as_light_as_the_next_and_a_screen_can_show_it():
    line = np.array([tint(a) for a in np.linspace(0, END, 80)])
    look = np.array([lab(c) for c in line])
    assert np.abs(look[:, 0] - G.LIGHT).max() < 0.002                                   # nothing pulses
    assert line.min() >= 0 and line.max() <= 1 and np.hypot(look[:, 1], look[:, 2]).min() > 0.09         # and it is never white
    hue = np.degrees(np.arctan2(look[:, 2], look[:, 1])) % 360
    assert 215 < hue.min() and hue.max() < 287                                          # nor green, nor pink
    steps = np.linalg.norm(np.diff(look, axis=0), axis=1)
    assert steps.max() < 1.1 * steps.min()                                             # even, to the eye


def test_it_drifts_too_slowly_to_see():
    g = glow()
    g.step(0.0, at_once=True)
    was, sets, near = g.sent["mpc:Jellies.Tint"], [], []
    for t, out in run(g, 4 * 3600, 1.0, every=1.0):
        assert set(out) == {"mpc:Jellies.Tint"}                                                 # night: only the colour moves
        assert np.linalg.norm(lab(out["mpc:Jellies.Tint"]) - lab(was)) < 0.002                  # 0.02 can just be seen, side by side
        was = out["mpc:Jellies.Tint"]
        sets.append(t)
        if (n := g.status()["near"]) not in near[-1:]:
            near.append(n)
    assert np.diff(sets).min() > 15 and len(sets) < 1000
    assert set(near) == set(AT)                                                         # all of them in an evening
    gaps = np.diff(sorted(AT.values())) / G.PACE
    assert gaps.min() == pytest.approx(1200) and gaps.max() < 4000


def test_a_colour_that_is_picked_comes_in_a_moment_and_stays():
    g = glow()
    g.step(0.0, at_once=True)
    for name in ("violet", "blue-green", "blue-violet"):
        g.follow(name)
        rounds = list(run(g, 60))
        assert g.sent["mpc:Jellies.Tint"] == tint(AT[name]) and rounds[-1][0] - rounds[0][0] < 20
        assert list(run(g, 600, 60.0)) == []
        g.next = 0.0
    g.follow("drift")
    out = g.step(700.0)
    assert not out or np.linalg.norm(lab(out["mpc:Jellies.Tint"]) - lab(tint(AT["blue-violet"]))) < 0.1       # from where it is
    for bad in ("pink", 0.7, None, "auto"):
        with pytest.raises(ValueError):
            g.follow(bad)
    assert g.follows == "drift"


def test_by_day_it_glows_more_and_the_change_is_never_seen():
    g = glow(0, LONDON)
    g.engine({"mpc:Jellies.Body": 0.5, "mpc:Jellies.Specks": 2.0})                                      # in proportion to its level
    g.follow("violet")
    g.step(0.0, at_once=True)
    start, body = CLOCK[0], []
    for s in range(0, 86400, 10):
        CLOCK[0] = start + timedelta(seconds=s)
        g.step(float(s))
        body.append(g.sent["mpc:Jellies.Body"])
    body = np.array(body)
    assert body[0] == body[-1] == 0.5 and body[13 * 360] == 0.5 * DAY["mpc:Jellies.Body"]
    assert np.abs(np.diff(np.log(body))).max() < 0.02
    assert g.sent["mpc:Jellies.Specks"] == 2.0 and g.night == 1
    assert body[round(16.5 * 360)] == 0.5 and body[9 * 360] > 0.6                       # sunset in London is at 15:55


def test_another_engine_is_told_all_of_it():
    g = glow(12)
    assert set(g.step(0.0, at_once=True)) == {"mpc:Jellies.Tint", *DAY}
    g.engine({"mpc:Jellies.Body": 3.0})
    out = g.step(1.0, at_once=True)
    assert out["mpc:Jellies.Body"] == pytest.approx(3 * DAY["mpc:Jellies.Body"]) and "mpc:Jellies.Tint" in out


def test_a_restart_goes_on_where_it_was():
    a = glow(20)
    list(run(a, 1800, every=1.0))
    b = glow(20.5)
    assert abs(a.at - b.at) < 0.001 and a.way == b.way
    assert 0 <= b.at <= END
