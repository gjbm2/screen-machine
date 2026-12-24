"""The shared moving water: the same as the two it was made from, its acceleration and displacement true to its velocity, and what goes on the wire."""
import json
import math
import time
from pathlib import Path

import numpy as np

from aquarium.service.world import flow as W

SCENES = Path(__file__).resolve().parents[4] / "scene"


def _kelp():
    return json.loads((SCENES / "kelp.json").read_text())["water"]


def _home():
    """The living-room reef's own numbers in the shared names."""
    tanks = json.loads((SCENES / "home-reef.json").read_text())["tanks"]
    out = []
    for t in tanks:
        f = t["flow"]
        out.append({"bed": 0.0, "surface": t["inside"][1], "drift": f["drift"],
                    "eddies": {"count": f["eddies"], "size": f["eddy_size"], "speed": f["eddy_speed"], "period": f["eddy_period"]},
                    "gusts": {"speed": f["gust"], "shape": f["gust_shape"], "from": f["gust_from"], "spread": f["gust_spread"], "crosses": f["gust_cross"],
                              "shiver": f["shiver"], "every": f["gust_every"], "first": f["gust_first"]}})
    return tanks, out


def test_equal_to_kelps():
    from aquarium.service.world import kelp_body as KB
    s = _kelp()
    f = W.Flow(s, 1)
    wv, tb, cur = KB.sea(s)
    rng = np.random.default_rng(0)
    P = rng.uniform((-8, s["bed"], -14), (8, s["surface"], 1), (10000, 3))
    worst = 0.0
    for t in (0.0, 3.7, 912.3):
        old = [np.zeros_like(P) for _ in range(4)]
        KB._water(P, t, wv, tb, cur, s["bed"], s["surface"], *old)
        for a, b in zip(old, f.full(P, t)):
            worst = max(worst, np.abs(a - b).max())
        worst = max(worst, np.abs(old[0] - f.velocity(P, t)).max())
    print("kelp: worst difference", worst)
    assert worst < 1e-9


def test_equal_to_the_living_room_reefs():
    from aquarium.service.world import home_reef_core as HC
    tanks, spec = _home()
    T, seed = len(tanks), 7
    origin = np.array([[-1.2, -.46, 0.0], [1.1, -.46, 0.0]])[:T]
    f = W.Flow(spec, seed, origin)
    began = [k for t in np.arange(0, 60, 1 / 30) for k in f.step(t)]
    assert set(began) == set(range(T))
    # the old arrays, drawn as home_reef.World._flows and _pump draw them
    unit = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True)                                   # noqa: E731
    rng = np.random.default_rng([seed, 3])
    ne = max(t["flow"]["eddies"] for t in tanks)
    drift, par, nxt = np.zeros((T, 3)), np.zeros((T, 7)), np.zeros(T)
    ek, ea, ew, ep = np.zeros((T, ne, 3)), np.zeros((T, ne, 3)), np.zeros((T, ne)), np.zeros((T, ne))
    sk, sa, sw, sp = np.zeros((T, 3, 3)), np.zeros((T, 3, 3)), np.zeros((T, 3)), np.zeros((T, 3))
    gust = np.full((T, 2, 4), -1e9)
    gust[:, :, 1:] = 0
    for k, t in enumerate(tanks):
        q, n = t["flow"], t["flow"]["eddies"]
        drift[k] = q["drift"]
        kk = unit(rng.normal(size=(n, 3))) * (2 * np.pi / rng.uniform(*q["eddy_size"], n))[:, None]
        ek[k, :n] = kk
        ea[k, :n] = unit(np.cross(kk, rng.normal(size=(n, 3)))) * rng.uniform(*q["eddy_speed"], n)[:, None]
        ew[k, :n], ep[k, :n] = 2 * np.pi / rng.uniform(*q["eddy_period"], n), rng.uniform(0, 6.28, n)
        k2 = unit(rng.normal(size=(3, 3))) * (2 * np.pi / rng.uniform(.05, .09, 3))[:, None]
        sk[k], sa[k] = k2, unit(np.cross(k2, rng.normal(size=(3, 3))))
        sw[k], sp[k] = 2 * np.pi / rng.uniform(.25, .5, 3), rng.uniform(0, 6.28, 3)
        par[k] = q["gust"], *q["gust_shape"], q["gust_cross"], q["shiver"], 0.0
        nxt[k] = rng.uniform(*q["gust_first"])
    for t in np.arange(0, 60, 1 / 30):
        for k in range(T):
            if t < nxt[k]:
                continue
            q = tanks[k]["flow"]
            down, up, fro = q["gust_spread"]
            way = unit(np.array([-float(q["gust_from"]), rng.uniform(-down, up), rng.uniform(-fro, fro)]))
            gust[k, 0] = gust[k, 1]
            gust[k, 1] = t, *way
            nxt[k] = t + rng.uniform(*q["gust_every"])
    r2 = np.random.default_rng(1)
    worst = blew = 0.0
    for k in range(T):
        P = origin[k] + r2.uniform((-.82, 0, -.6), (.82, .93, 0), (5000, 3))
        for t in (2.0, gust[k, 1, 0] + .4, gust[k, 1, 0] + 1.3, gust[k, 1, 0] + 2.6):
            old = np.array([HC._free(*p, t, k, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par) for p in P])
            new = f.velocity(P, t, k)
            one = np.array([W.at(*p, t, k, f.F) for p in P[:200]])
            worst, blew = max(worst, np.abs(old - new).max(), np.abs(one - new[:200]).max()), max(blew, f.gust(t, k))
    print("living-room reef: worst difference", worst)
    assert worst < 1e-9 and blew > .5


def test_its_own_derivatives_and_no_piling_up():
    s = {"bed": -5.0, "surface": 1.0, "swell": [[.12, 7.2, 53, 14, 0], [.05, 5.1, 34, -28, 1.9]], "tide": [.03, -.01], "drift": [0, 0, .01],
         "eddies": {"count": 6, "speed": .03, "seed": 2},
         "gusts": {"speed": .4, "shape": [.6, 1.4, .8], "from": [1, 0, 1], "spread": [.1, .1, .2], "crosses": 1.5, "shiver": .3, "every": [5, 9]}}
    f = W.Flow(s, 3)
    f.step(100.0, now=(0,))
    P = np.random.default_rng(2).uniform((-3, -4.8, -4), (3, .9, 0), (400, 3))
    e, t = 1e-5, 101.13
    v, a, d, slow = f.full(P, t)
    before, after = f.full(P, t - e), f.full(P, t + e)
    calm = np.abs(f.full(P, t - .01)[1] - a).max(1) < 1.0                                # not at a kink of the gust's shape
    assert np.abs((after[0] - before[0]) / (2 * e) - a)[calm].max() < 2e-3 and calm.mean() > .8
    assert np.abs((after[2] - before[2]) / (2 * e) - (v - slow)).max() < 1e-7
    f.F.gust[:, :, 0] = W.NEVER                                                          # a jet is not made divergence-free; the rest is
    f.F.tide[:] = 0                                                                      # (nor need a tide be: it is, but say it plainly)
    div = sum((f.velocity(P + h, t)[:, i] - f.velocity(P - h, t)[:, i]) / 2e-4 for i, h in enumerate(np.eye(3) * 1e-4))
    assert np.abs(div).max() < 1e-6
    # the surface rises as fast as it says
    h0, r = W.surface(.3, -2.0, t, 0, f.F)
    h1, _ = W.surface(.3, -2.0, t + 1e-4, 0, f.F)
    assert abs((h1 - h0) / 1e-4 - r) < 1e-4


def test_the_wire_says_where_the_water_is():
    """What the plug-in draws (SMStateLink.h: u = A cos(k.x - (omega T - phase))) is where the world's water is, at any time, by either clock."""
    f = W.Flow(_kelp(), 1)
    f.F.swell[0, 1:, 0] = 0                                                             # it can carry the first train only
    P = np.random.default_rng(4).uniform((-5, 0, -9), (5, 0, 0), (50, 3))
    P[:, 1] = f.F.top[0]
    for t, lag in ((0.0, 0.0), (77.7, 12.0), (40000.3, 5.0)):
        dx, dz, A, k, w, phase, _, _ = np.array(f.params(t, t + lag), np.float32).astype(float)
        u = A * np.cos(k * (dx * P[:, 0] + dz * P[:, 2]) - (w * (t + lag) - phase))
        true = f.full(P, t)[2]
        assert np.abs(u[:, None] * [dx, dz] - true[:, [0, 2]]).max() < 1e-5
    f.swell = .5
    assert math.isclose(f.params(0)[2], .06)


def test_a_material_draws_the_same_swell():
    s = _kelp()
    s["swell"] = [[a, W.whole(p), *r] for a, p, *r in s["swell"]]
    f, rows = W.Flow(s, 1), W.trains(s)
    P = np.random.default_rng(5).uniform((-5, 0, -9), (5, 0, 0), (50, 3))
    P[:, 1] = s["surface"]
    X, Y = -100 * P[:, 2], 100 * P[:, 0]                                                # Unreal's
    for t in (3.0, 3000.0 * 7 + 3.0):
        T, ux, uy = t % 3000.0, 0.0, 0.0
        for kx, ky, w, ph, A in rows:
            u, q = A * np.cos(kx * X + ky * Y - w * T + ph), math.hypot(kx, ky)
            ux, uy = ux + u * kx / q, uy + u * ky / q
        d = f.full(P, t)[2]
        assert np.abs(ux / 100 + d[:, 2]).max() < 1e-6 and np.abs(uy / 100 - d[:, 0]).max() < 1e-6


def test_still_water_and_its_cost():
    f = W.Flow({"bed": 0, "surface": 1})
    P = np.random.default_rng(0).uniform(0, 1, (9, 3))
    assert not f.velocity(P, 5.0).any() and f.params(1.0)[2] == 0 and f.step(9.0) == []
    P = np.random.default_rng(0).uniform(-1, 1, (3000, 3))
    for name, w in (("kelp", W.Flow(_kelp(), 1)), ("living-room reef", W.Flow(_home()[1], 1))):
        w.velocity(P, 1.0)
        t0 = time.perf_counter()
        for i in range(20):
            w.velocity(P, i * .1)
        print(name, "microseconds a point:", round((time.perf_counter() - t0) / 20 / len(P) * 1e6, 3))
