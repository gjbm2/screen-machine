"""The kelp forest's world (aquarium/service/world/kelp.py), what is its own: nothing goes through the glass, the rock, a stem or another animal in ten minutes; the
events come to something; the tick fits; the record is what its header says; the reflexes do not chatter at this world's one step a tick; and a fish goes with the
swell that the plants go with. What every scene must do is test_scenes.py's.

    aquarium/tools/builder_cpu.sh python -m pytest aquarium/service/tests/test_kelp.py -q -s
"""
import time

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world import fins as FN
from aquarium.service.world import flow
from aquarium.service.world import kelp as K

DT = 1 / 60


def test_every_number_says_where_it_comes_from():
    """The scene's file: each block of numbers has a key beside it that says where they are from."""
    sc = K.load()
    for block in ("water", "set"):
        named = {k[:-5] for k in sc[block] if k.endswith("_from")}
        assert all(any(k == n or k.startswith(n) or n.startswith(k) for n in named) or k in ("seen", "surface_seen") for k in sc[block] if not k.endswith("_from")), block
    for s in sc["species"]:
        assert all(s.get(f"{k}_from") for k in ("count", "length", "urges", "fears", "keeps")), s["name"]
        assert all(s["body"].get(f"{k}_from") for k in ("outline", "does")), s["name"]


def test_the_record_round_trip():
    w = K.World(None, 2)
    for _ in range(90):
        w.step()
    _, groups = P.unpack_state(P.unpack_header((m := w.message(7, 1.5, epoch=3))[:P.HEADER_BYTES]), m[P.HEADER_BYTES:])
    b, first = w.b, 0
    for (species, slot, rec), row in zip(groups, w.cast.species):
        n = row["count"]
        at, st = slice(first, first + n), b.state(slice(first, first + n))
        assert (species, slot, len(rec)) == (row["id"], first, n)
        assert np.allclose(rec["p"], P.unreal_pos(b.X[at]), atol=1e-2)
        assert np.allclose(rec["phase"] / 65536, np.mod(st["phase"], 1), atol=1e-4) and np.allclose(rec["amp"] / 255, np.clip(st["amp"], 0, 1), atol=3e-3)
        assert np.allclose(rec["bend"] / 127, np.clip(st["bend"], -1, 1), atol=5e-3)
        if row["name"] in ("shark", "seal"):
            assert not rec["pamp"].any() and not rec["k"].any() and not rec["x"].any()       # an animal that does not row says so
        else:
            assert np.allclose(rec["pamp"] / 255, st["pamp"], atol=3e-3) and np.allclose(rec["k"] / 127, np.clip(st["k"], -1, 1), atol=5e-3)
            assert np.allclose(rec["x"] / 127, np.clip(st["x"], -1, 1), atol=5e-3)
        first += n


def test_every_event_comes_to_something():
    w = K.World(None, 4)
    for name in K.EVENTS:
        assert w.event(name) is True, name
    for _ in range(90 * 60):
        w.step()
    assert {"shark_passes", "seal_passes", "goes_up"} <= set(w.counts), w.counts
    done = {(kind, what) for kind, what in w.life.counts}
    assert {("seal", "breathe"), ("garibaldi", "patrol")} <= done
    w.set_night(.8)
    for _ in range(300):
        w.step()
    assert np.isfinite(w.b.X).all() and w.report()["night"] == .8


def test_a_step_fits_its_tick():
    """The whole cast in 4 ms on one core: a quarter of the steps show what the core can do; the middle one, which says as much about who else is on the chip,
    keeps the platform's own limit. (The core's own time, not the clock's.)"""
    w = K.World(None, 1)
    took = []
    for k in range(1300):
        t = time.thread_time()
        w.step()
        if k > 100:
            took.append(1000 * (time.thread_time() - t))
    print(f"\nA STEP of {w.cast.n} animals: a quarter under {np.percentile(took, 25):.2f} ms, middle {np.median(took):.2f} ms, 95 in 100 under {np.percentile(took, 95):.2f}, worst {max(took):.2f}")
    assert np.percentile(took, 25) < 4.0 and np.median(took) < 6.0


def test_nothing_passes_through_in_ten_minutes():
    """Ten times a second the bodies' middle lines, snout to tail tip, measured here against the glass, the rock and the stems' bundles (whose radius is more than the
    stems'), without the touch's own word; the touch says how deep anything pressed in at any step; and nobody lies on its side."""
    w = K.World(None, 1)
    b, g, S = w.b, w.geo, w.S
    least, down = {k: (9.0, None) for k in ("solid", "stem", "glass", "surface", "rock")}, np.zeros(w.cast.n)
    for n in range(10 * 3600):
        w.step()
        if n == 60:
            w.felt.deepest[:] = 0                                                   # (one may be dealt touching a rock; it is pushed off before anybody looks)
        if n % 6:
            continue
        down += b.R[:, 1, 1] < .3
        lines = b.lines()[:, ::2]
        pts = lines.reshape(-1, 3)
        assert np.isfinite(pts).all()
        lg = g["ledge"]
        rock = np.minimum(pts[:, 1] - g["bed"], np.maximum(pts[:, 1] - (lg[0] - lg[1] * pts[:, 2]), (lg[2] + lg[3] * pts[:, 2] - pts[:, 0]) / np.hypot(1, lg[3])))
        size = g["balls"][:, 3:4] * np.stack([np.ones(len(g["balls"])), g["balls"][:, 4], np.ones(len(g["balls"]))], 1)
        solid = ((np.linalg.norm((pts[:, None] - g["balls"][None, :, :3]) / size, axis=2) - 1) * size.min(1)).min(1)
        d = S.m_b - S.m_a
        t = np.clip(((pts[:, None] - S.m_a[None]) * d).sum(2) / (d * d).sum(1), 0, 1)
        stem = (np.linalg.norm(pts[:, None] - S.m_a[None] - t[..., None] * d, axis=2) - S.m_r).min(1)
        for k, v in (("solid", solid), ("stem", stem), ("glass", -pts[:, 2]), ("surface", g["top"] - pts[:, 1]), ("rock", rock)):
            i = int(np.argmin(v))
            if v[i] < least[k][0]:
                least[k] = (round(float(v[i]), 3), w.names[w.kind[i // lines.shape[1]]], round(w.t, 1))
    deep = w.felt.deepest
    print("\nTEN MINUTES, the middle lines' least room (m; under 0 is inside):", least, "| touches an animal-minute:", w.touched())
    print("the deepest anything pressed in:", {r["name"]: round(float(deep[w.life.who[k]].max()), 3) for k, r in enumerate(w.cast.species)})
    down /= 10 * 600
    print("the most any one spent on its side or worse:", round(float(down.max()), 4), w.names[w.kind[int(np.argmax(down))]])
    assert down.max() < .01
    assert least["glass"][0] > 0 and least["surface"][0] > -.01 and least["rock"][0] > -K.GIVE
    assert least["solid"][0] > -K.GIVE and least["stem"][0] > -K.GIVE and deep.max() < 1.5 * K.GIVE
    t = w.touched()
    assert t.get("glass", 0) < .05 and t.get("stem", 0) < .5 and t.get("solid", 0) < .5 and t.get("animal", 0) < .2


def test_its_reflexes_do_not_chatter():
    """Half a minute of their own lives, a step a tick: each control of each fish turns back on itself in few steps. (A stroke turns every control it drives back
    twice; a fish at 6 strokes a second does so in a fifth of the steps.) The shark and the seal answer every eddy with controls that are strong for so heavy a body,
    so what is held here is what a viewer could see: how much their bodies shake, faster than eight times a second."""
    w = K.World(None, 3)
    log, tilt = [], []
    for _ in range(1800):
        w.step()
        log.append(w.b.controls().copy())
        tilt.append(np.stack([w.b.R[w.big, 1, 2], np.arctan2(w.b.R[w.big, 0, 2], w.b.R[w.big, 2, 2]), w.b.R[w.big, 1, 0]], 1))
    got, tilt = FN.chatter(np.array(log)), np.unwrap(np.array(tilt), axis=0)[300:]
    f = np.fft.rfft(tilt * np.hanning(len(tilt))[:, None, None], axis=0)
    f[np.fft.rfftfreq(len(tilt), DT) < 8] = 0
    shake = np.degrees(np.fft.irfft(f, len(tilt), axis=0).std(0)).max(1)
    print("\nthe shake of the shark and the seal, degrees:", shake.round(3), end="")
    assert shake.max() < .1
    for k, r in enumerate(w.cast.species):
        if "range" in r:
            continue
        mine, hz = got[w.life.who[k]], r["body"]["does"].get("row_hz", 1.0)
        print(f"\n{r['name']}: worst control {mine.max():.2f}, the middle one {np.median(mine):.2f}", end="")
        assert np.median(mine) < .15 and mine.max() < max(.2, .1 + 3 * hz / 60), r["name"]


def test_a_fish_that_wants_nothing_goes_with_the_swell():
    sc = K.load()
    rows = [{**r, "count": 1} for r in sc["species"] if r["name"] in ("blacksmith", "rockfish")]
    water = flow.Flow({**sc["water"], "eddies": {"count": 0}, "tide": None}, 0)
    X = np.array([[0.0, .5, -20.0], [4.0, .5, -20.0]])
    b = FN.Bodies(rows, [.16, .35], X, np.zeros(2), 0)
    was, x, wx = X.copy(), [], []
    for i in range(30 * 60):
        vel, acc, moved, _ = water.full(b.X, i * DT)
        b.want[:], b.stay[:] = 0.0, True
        b.step(DT, vel, b.p.mu[:, None] * acc[b.p.owner])
        x.append(b.X[:, 0].copy()), wx.append(moved[:, 0])
    x, wx = np.array(x)[300:], np.array(wx)[300:]
    for k in range(2):
        t = np.arange(len(x))
        mine, its = np.ptp(x[:, k] - np.polyval(np.polyfit(t, x[:, k], 1), t)), np.ptp(wx[:, k])
        print(f"\n{rows[k]['name']}: travels {mine:.3f} m, the water {its:.3f} m", end="")
        assert mine == pytest.approx(its, rel=.35)
    assert np.isfinite(was).all()


def test_the_animals_water_is_the_plants_water():
    """The drawn plants (kelp_motion.py) and the animals (flow.py) are in one sea; and the SURGE block says where its first train has carried it."""
    KM = pytest.importorskip("aquarium.tools.kelp_motion")
    sc = K.load()
    w = K.World(None, int(sc["water"]["eddies"]["seed"]))
    wv, tb, cur = KM.sea()
    for p in np.random.default_rng(1).uniform([-8, -4, -10], [8, 1.9, -1], (20, 3)):
        f = KM.flow(p[0], p[1], p[2], 12.3, wv, tb, cur, sc["water"]["bed"], sc["water"]["surface"])
        vel, acc, *_ = w.water.full(p[None], 12.3)
        assert np.allclose(vel[0], f[:3], atol=2e-3) and np.allclose(acc[0], f[3:6], atol=2e-3)
    one = flow.Flow({**sc["water"], "swell": sc["water"]["swell"][:1], "eddies": {"count": 0}}, 0)
    for t in (0.0, 3.3, 71.9, 4000.0):
        w.t = w.sent_at = t
        dx, dz, high, k, om, phase, *_ = w.surge()
        at = np.array([[0.0, 2.0, 0.0], [3.0, 2.0, -2.0], [-9.0, 2.0, -20.0]])
        d = one.full(at, t)[2]
        along = high * np.cos(k * (dx * at[:, 0] + dz * at[:, 2]) - (om * t - phase))
        assert np.allclose(d[:, 0], along * dx, atol=1e-3) and np.allclose(d[:, 2], along * dz, atol=1e-3)
