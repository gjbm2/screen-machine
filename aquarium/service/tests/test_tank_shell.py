"""The tank shell's settings and its water (aquarium/service/world/tank_shell.py), and what the export gives Unreal."""
from dataclasses import replace

import numpy as np

from aquarium.service.world import tank_shell as TS
from aquarium.tools import tank_shell_export as E
from aquarium.tools import tank_shell_motion as M

BRIEF = TS.Shell.outside(1.56, 0.72, 0.574)
RNG = np.random.default_rng(3)
X, Z = RNG.uniform(-0.7, 0.7, 3000), RNG.uniform(-0.5, 0.0, 3000)


def test_outside_gives_the_inside():
    assert np.isclose(BRIEF.width, 1.536) and np.isclose(BRIEF.height, 0.708) and np.isclose(BRIEF.depth, 0.55)
    assert np.isclose(BRIEF.water, 0.683)


def test_the_eye_is_the_rooms():
    back, drop = TS.eye()
    assert 2.0 < back < 3.5 and abs(drop) < 0.3
    p = TS.panes()
    assert set(TS.SCREENS) <= set(p)
    assert p["south-screen"]["eye"][0] < p["north-screen"]["eye"][0]            # each pane is given in its own frame: the eye is off to a different side of each
    raised = TS.panes(rise=0.20)
    assert np.isclose(raised["south-screen"]["eye"][1] - p["south-screen"]["eye"][1], 0.20)


def test_squash_only_under_the_water_and_inside():
    pts = np.array([[0.0, 0.3, -0.40], [0.0, BRIEF.water + 0.01, -0.40], [0.0, 0.3, 0.05], [BRIEF.width, 0.3, -0.40]])
    out = TS.squash(pts, BRIEF)
    assert np.isclose(out[0, 2], -0.40 / TS.K)
    assert np.allclose(out[1:], pts[1:])
    assert np.allclose(out[:, :2], pts[:, :2])


def test_room_for_animals_is_in_the_water():
    lo, hi = TS.room_for_animals(BRIEF)
    assert (lo > [-BRIEF.width / 2, 0, -BRIEF.depth]).all() and (hi < [BRIEF.width / 2, BRIEF.water, 0]).all()


def test_waves_are_real_water():
    k = np.hypot(TS.WAVES[:, 0], TS.WAVES[:, 1])
    assert np.allclose(TS.WAVES[:, 3], TS.omega(k, 0.4))                         # each wave at its own wavelength's rate
    lam, hz = 2 * np.pi / k, TS.WAVES[:, 3] / (2 * np.pi)
    assert 0.04 < lam.min() and lam.max() < 0.20 and 2.5 < hz.min() and hz.max() < 7.0
    assert np.isclose(np.sqrt(((TS.WAVES[:, 2] * k) ** 2).sum() / 2), 1.0)      # the table has slope 1; a shell's ruffle scales it


def test_slope_is_the_heights_slope_and_ruffle_its_size():
    r = TS.Ripple(BRIEF)
    e = 1e-5
    sx, sz = r.slope(X, Z, 1.7)
    assert np.allclose(sx, (r.height(X + e, Z, 1.7) - r.height(X - e, Z, 1.7)) / (2 * e), atol=1e-5)
    assert np.allclose(sz, (r.height(X, Z + e, 1.7) - r.height(X, Z - e, 1.7)) / (2 * e), atol=1e-5)
    rms = np.sqrt(np.mean([np.mean(np.square(r.slope(X, Z, t))) * 2 for t in np.linspace(0, 9, 30)]))
    assert 0.8 * BRIEF.ruffle < rms < 1.2 * BRIEF.ruffle
    still = TS.Ripple(replace(BRIEF, ruffle=0.0))
    assert np.allclose(still.height(X, Z, 1.0), 0) and np.allclose(still.slope(X, Z, 1.0), 0)


def test_flow_turns_the_water_round():
    a, b = TS.Ripple(replace(BRIEF, flow=-1.0)), TS.Ripple(replace(BRIEF, flow=1.0))
    assert np.allclose(a.height(X, Z, 2.2), b.height(-X, Z, 2.2))


def test_a_long_lamp_gives_no_net_and_a_small_one_does():
    bar = TS.Ripple(BRIEF)
    c = bar.caustic(BRIEF.lamps[0], X, np.full_like(X, 0.07), Z, 1.0)
    assert c.std() < 0.02                                                        # a bar's light is even, as in the film
    spots = M.tanks()["tank"][0]["north-screen"]
    c = TS.Ripple(spots).caustic(spots.lamps[0], X, np.full_like(X, 0.07), Z, 1.0)
    assert 0.03 < c.std() < 0.3 and 0.9 < c.mean() < 1.05


def test_drops_fall_at_the_drippers_rate_and_only_there():
    assert TS.Ripple(BRIEF).drops(5.0) == []
    s = TS.terrarium()
    r = TS.Ripple(s)
    for t in (0.5, 5.0, 31.0):
        for x, z, age in r.drops(t):
            assert abs(x - s.mist[0]) <= 0.011 and abs(z - s.mist[1]) <= 0.011 and 0 < age < TS.DROPS * s.drip + s.drip
    falls = sorted({round(t - age, 6) for t in np.arange(0.0, 60.0, 0.25) for _, _, age in r.drops(float(t))})
    gaps = np.diff(falls)
    assert 0.5 * s.drip <= gaps.min() and gaps.max() <= 1.5 * s.drip
    far = r.height(np.array([0.9]), np.array([-0.7]), 0.3)                       # a ring has not reached the far corner a moment after a fall
    assert abs(float(far[0]) - float(TS.Ripple(replace(s, drip=0.0)).height(np.array([0.9]), np.array([-0.7]), 0.3)[0])) < 2e-4


def test_export_rows_and_numbers():
    for which in ("tank", "terrarium"):
        shells, panes = M.tanks()[which]
        rec = E.record("tank-shell", "TankShell", shells, panes)
        assert rec["k"] == TS.K and len(rec["waves"]) == len(TS.WAVES)
        for sc, e in rec["screens"].items():
            s = shells[sc]
            assert all(len(r) == 13 for r in e["solids"] + e["rounds"] + e["standins"])
            assert all(len(r) == 10 for r in e["mirrors"] + e["lines"]) and len(e["sheet"]) == 9
            assert len(e["params"]) == 20 and all(len(v) == 4 for v in e["params"].values())
            assert len(e["lights"]) == 2 * len(s.lamps)
            assert e["params"]["Box"] == [round(v, 6) for v in (s.width, s.height, s.depth, s.water)]
            o = E.C @ TS.place(s, panes[sc]) * 100
            assert np.allclose(e["params"]["Org"][:3], o, atol=1e-3)
            assert np.isclose(e["squash"][1], o[2] + s.water * 100, atol=1e-2)
        assert rec["stands_in"].get("devtest-l") == "south-screen" and rec["stands_in"].get("devtest-r") == "north-screen"


def test_rotator_gives_the_axes_back():
    for _ in range(20):
        q, _ = np.linalg.qr(RNG.normal(size=(3, 3)))
        if np.linalg.det(q) < 0:
            q[:, 2] *= -1
        p, y, r = np.radians(E._rotator(q))
        cp, sp, cy, sy, cr, sr = np.cos(p), np.sin(p), np.cos(y), np.sin(y), np.cos(r), np.sin(r)
        back = np.array([[cp * cy, sr * sp * cy - cr * sy, -(cr * sp * cy + sr * sy)],
                         [cp * sy, sr * sp * sy + cr * cy, cy * sr - cr * sp * sy],
                         [sp, -sr * cp, cr * cp]])                                # Unreal's FRotationMatrix, axes as columns
        assert np.allclose(back, q, atol=1e-5)
