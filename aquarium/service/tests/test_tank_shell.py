"""The tank shell's settings and its water (aquarium/service/world/tank_shell.py), its tracer, and what the export gives Unreal."""
import json
from dataclasses import replace

import numpy as np

from aquarium.service.world import tank_shell as TS
from aquarium.tools import tank_shell_export as E
from aquarium.tools import tank_shell_motion as M

FULL = TS.Shell(depth=0.60)
RNG = np.random.default_rng(3)
X, Z = RNG.uniform(-0.8, 0.8, 3000), RNG.uniform(-0.6, 0.0, 3000)
SPOT = TS.Lamp(x=-0.4, z=-0.3, above=0.40, length=0.02, width=0.02, cone=38.0)


def test_the_screen_is_the_front_glass_seen_by_somebody_in_front_of_it():
    assert json.loads(TS.SCENE.read_text())["eye"] == {"scale": 1.0, "eye_back": 1.5, "eye_drop": 0.065, "strength": 0.0}      # the owner's rule, 24 Dec
    panes = TS.panes()
    for sc in TS.SCREENS:
        p = panes[sc]
        s = TS.fit(FULL, p)
        o = TS.place(p)
        for x, y, k in ((-1, 0, "ll"), (1, 0, "lr"), (-1, 1, "ul")):
            assert np.allclose(o + [x * s.width / 2, y * s.height, 0], p[k])
        assert np.allclose(p["eye"] - o, [0, s.height / 2 - 0.065, 1.5])          # square to the middle of its own glass
        assert np.isclose(s.width, 1.65, atol=0.01) and s.height - s.level <= 0.005


def test_nothing_is_drawn_in_front_of_or_beside_the_glass():
    for which in ("tank", "terrarium"):
        shells, panes = M.tanks(which)
        rec = E.record("tank-shell", "TankShell", shells, panes)
        for sc, e in rec["screens"].items():
            s, o = shells[sc], np.array(e["origin"])
            for row in e["solids"]:
                q = (E._corners(row) / 100) @ E.C - o                            # Unreal's place, back in the shell's frame
                assert q[:, 2].max() <= 0.0                                       # behind the glass
                assert np.abs(q[:, 0]).max() <= s.width / 2 + E.THICK + 1e-6      # and not past the end walls
            for row in (e["line"], e["sheet"], e["haze"]):                     # on the glass: within the picture
                q = (E._corners(row, True) / 100) @ E.C - o
                assert q[:, 2].max() <= 1e-9 and np.abs(q[:, 0]).max() <= s.width / 2 + 1e-6 and q[:, 1].max() <= s.height + 1e-6
            for row in e["mirrors"]:                                              # inside: up to the water, which in a full tank stands over the picture's edge
                q = (E._corners(row, True) / 100) @ E.C - o
                assert q[:, 2].max() <= 1e-9 and np.abs(q[:, 0]).max() <= s.width / 2 + 1e-6 and q[:, 1].max() <= max(s.height, s.drawn) + 1e-6


def test_squash_only_under_the_water_and_behind_the_glass():
    s = TS.terrarium()
    pts = np.array([[0.0, 0.2, -0.40], [0.0, s.level + 0.01, -0.40], [0.0, 0.2, 0.05]])
    out = TS.squash(pts, s)
    assert np.isclose(out[0, 2], -0.40 / TS.K)
    assert np.allclose(out[1:], pts[1:]) and np.allclose(out[:, :2], pts[:, :2])


def test_room_for_animals_is_in_the_water():
    lo, hi = TS.room_for_animals(FULL)
    assert (lo > [-FULL.width / 2, 0, -FULL.depth]).all() and (hi < [FULL.width / 2, FULL.level, 0]).all()


def test_waves_are_real_water():
    k = np.hypot(TS.WAVES[:, 0], TS.WAVES[:, 1])
    assert np.allclose(TS.WAVES[:, 3], TS.omega(k, 0.4))                         # each wave at its own wavelength's rate
    lam, hz = 2 * np.pi / k, TS.WAVES[:, 3] / (2 * np.pi)
    assert 0.03 < lam.min() and lam.max() < 0.33 and 2.0 < hz.min() and hz.max() < 11.0           # 4 to 30 cm (25 Dec)
    assert np.isclose(np.sqrt(((TS.WAVES[:, 2] * k) ** 2).sum() / 2), 1.0)      # the table has slope 1; a shell's ruffle scales it


def test_slope_and_bend_are_the_heights_and_ruffle_its_size():
    r, e = TS.Ripple(FULL), 1e-5
    sx, sz = r.slope(X, Z, 1.7)
    assert np.allclose(sx, (r.height(X + e, Z, 1.7) - r.height(X - e, Z, 1.7)) / (2 * e), atol=1e-5)
    assert np.allclose(sz, (r.height(X, Z + e, 1.7) - r.height(X, Z - e, 1.7)) / (2 * e), atol=1e-5)
    a, b = r.slope(X + e, Z, 1.7), r.slope(X - e, Z, 1.7)
    hxx, hxz, _ = r.bend(X, Z, 1.7)
    assert np.allclose(hxx, (a[0] - b[0]) / (2 * e), atol=2e-3) and np.allclose(hxz, (a[1] - b[1]) / (2 * e), atol=2e-3)
    level = replace(FULL, lively=0.0)
    rms = np.sqrt(np.mean([np.mean(np.square(TS.Ripple(level).slope(X, Z, t))) * 2 for t in np.linspace(0, 9, 30)]))
    assert 0.8 * FULL.ruffle < rms < 1.2 * FULL.ruffle
    still = TS.Ripple(replace(FULL, ruffle=0.0))
    assert np.allclose(still.height(X, Z, 1.0), 0) and np.allclose(still.slope(X, Z, 1.0), 0)


def test_flow_turns_the_water_round_and_its_end_is_livelier():
    a, b = TS.Ripple(replace(FULL, flow=-1.0)), TS.Ripple(replace(FULL, flow=1.0))
    assert np.allclose(a.height(X, Z, 2.2), b.height(-X, Z, 2.2))
    rough = lambda m: np.mean([np.hypot(*a.slope(X[m], Z[m], t)).mean() for t in np.linspace(0, 6, 25)])      # noqa: E731
    assert rough(X < -0.5) > 1.4 * rough(X > 0.5)


def test_a_long_lamp_gives_no_net_and_a_small_one_does():
    y = np.full_like(X, 0.05)
    assert TS.Ripple(FULL).caustic(TS.Lamp(), X, y, Z, 1.0).std() < 0.05
    c = TS.Ripple(replace(FULL, ruffle=0.065)).caustic(SPOT, X, y, Z, 1.0)
    assert 0.1 < c.std() < 0.6 and 0.85 < c.mean() < 1.1


def test_drops_fall_at_the_drippers_rate_and_only_there():
    assert TS.Ripple(FULL).drops(5.0) == []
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


def test_the_tracers_water_is_the_worlds():
    """Its compiled slope and its tables of the lamps' net, beside Ripple's."""
    s = replace(TS.terrarium(), lamps=(replace(SPOT, power=2.0),))
    r = TS.Ripple(s)
    dr = np.array(r.drops(3.3), float).reshape(-1, 3)
    for x, z in zip(X[:40], Z[:40]):
        h, gx, gz = M._slope(x, z, 3.3, r.w, r.tilt, dr)
        assert np.allclose([h, gx, gz], [float(r.height(x, z, 3.3)), *map(float, r.slope(x, z, 3.3))], atol=2e-5)
    P, L, _ = M.packed(s)
    out = np.ones((2, *M.NET), np.float32)
    M._nets(out, P, L, np.array([TS.glows(s.lamps[0], s)]), r.w, r.tilt, dr, 3.3)
    i, k, m = RNG.integers(0, M.NET[0], 200), RNG.integers(0, M.NET[1], 200), RNG.integers(0, M.NET[2], 200)
    x, y, z = (np.linspace(a, b, n) for a, b, n in ((-s.width / 2, s.width / 2, M.NET[0]), (0, s.level, M.NET[1]), (-s.depth, 0, M.NET[2])))
    assert np.allclose(out[0, i, k, m], r.caustic(s.lamps[0], x[i], y[k], z[m], 3.3), atol=5e-3)
    assert np.allclose(out[1, i, k, m], r.caustic(s.lamps[0], x[i], y[k], -z[m], 3.3), atol=5e-3)


def test_the_picture_is_the_inside_of_a_tank():
    """Both ends alike, the surface along the top, the bed along the bottom: the shares the owner's rule names."""
    shells, panes = M.tanks("tank")
    a, b = (M.Tracer(shells[sc], panes[sc], (320, 180), 1, points=3, steps=2) for sc in TS.SCREENS)
    for t in (a, b):
        kind = t.kind.reshape(180, 320)
        assert (kind[100, :34] == M.END).all() and (kind[100, -34:] == M.END).all()           # about 11 % of the width each, from the picture's edges
        assert (kind[2, 8:-8] == M.SURFACE).all() and np.isin(kind[-1], (M.BED,)).all()
        assert 0.09 < t.share["the water's surface"] < 0.15 and 0.08 < t.share["bed"] < 0.16
    one, two = a.frame(1.0).astype(int), a.frame(1.2).astype(int)
    assert np.abs(one - two)[:22].mean() > 4 * np.abs(one - two)[60:120].mean()               # what moves is the surface


def test_export_rows_and_numbers():
    for which in ("tank", "terrarium"):
        shells, panes = M.tanks(which)
        rec = E.record("tank-shell", "TankShell", shells, panes)
        assert rec["k"] == TS.K and len(rec["waves"]) == len(TS.WAVES)
        for sc, e in rec["screens"].items():
            s = shells[sc]
            assert all(len(r) == 13 for r in e["solids"] + e["boxes"] + e["balls"])
            assert all(len(r) == 10 for r in e["mirrors"]) and all(len(e[k]) == 9 for k in ("line", "sheet", "haze"))
            assert len(e["mirrors"]) == (1 if which == "terrarium" else 3)
            assert len(e["params"]) == 20 and all(len(v) == 4 for v in e["params"].values())
            pieces = [max(1, round(TS.glows(l, s)[0] / E.PIECE)) for l in s.lamps]                   # a bar goes on in the mirrored ends
            assert len(e["lights"]) == sum((2 if s.air else 1) * n + 1 + (s.ends.count("glass") if n > 1 else 0) for n in pieces)
            assert np.allclose(e["params"]["Box"], (s.width, s.height, s.depth, s.drawn), atol=1e-6)
            o = E.C @ TS.place(panes[sc]) * 100
            assert np.allclose(e["params"]["Org"][:3], o, atol=1e-3) and np.isclose(e["squash"][1], o[2] + s.drawn * 100, atol=1e-2)
            cam = rec["cameras"][sc]
            corners = np.array([E.C @ (np.array(e["origin"]) + p) * 100 for p in ([-s.width / 2, 0, 0], [s.width / 2, s.height, 0])])
            assert np.allclose(E._project(cam, corners, (3840, 2160)), [[0, 2160], [3840, 0]], atol=0.1)      # the front glass is the picture
        assert rec["stands_in"].get("devtest-l") == "south-screen" and rec["stands_in"].get("devtest-r") == "north-screen"


def test_rotator_gives_the_axes_back():
    for _ in range(20):
        q, _ = np.linalg.qr(RNG.normal(size=(3, 3)))
        if np.linalg.det(q) < 0:
            q[:, 2] *= -1
        assert np.allclose(E._axes(E._rotator(q)), q, atol=1e-5)


def test_the_beds_heaps_are_the_shaders_and_fit_in_its_box():
    import re
    text = (E.Path(E.__file__).resolve().parents[1] / "unreal" / "Shaders" / "tank_shell_bed.hlsl").read_text()
    table = [tuple(float(v) for v in m.split(",")) for m in re.findall(r"float4\(([-\d.]+, [-\d.]+, [-\d.]+, [-\d.]+)\)", text)]
    assert table == [tuple(h) for h in TS.HEAPS]
    h = TS.heap(FULL, X, Z)
    assert h.min() >= 0.0 and h.max() <= TS.HEAP and h.max() > 0.6 * TS.HEAP          # over the plane only, never under it
    assert np.all(TS.heap(replace(FULL, heaps=0.0), X, Z) == 0) and np.all(TS.heap(replace(FULL, substrate=(0.0, 0.0)), X, Z) == 0)
    shells, panes = M.tanks("tank")
    rec = E.record("tank-shell", "TankShell", shells, panes)
    for sc, e in rec["screens"].items():
        s, o = shells[sc], np.array(e["origin"])
        (row,) = e["bed"]
        flat = [r for r in e["solids"] if r[-1] == E.GRAINS]
        assert len(flat) == 1 and 2.0 < row[-1] <= 2.25
        q = (E._corners(row) / 100) @ E.C - o                                        # its top stands the highest heap over the flat bed's, all the way back
        f = (E._corners(flat[0]) / 100) @ E.C - o
        assert q[:, 1].max() - f[:, 1].max() >= TS.HEAP * min(s.heaps, 1.0) and q[:, 2].max() <= 0.0
