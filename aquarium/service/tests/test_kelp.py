"""The kelp forest's world (aquarium/service/world/kelp.py, kelp_body.py): it runs, speaks the wire format, fits its tick, and nothing
passes through the glass, the rock, the plants' stems or another animal.

    aquarium/tools/builder_cpu.sh python -m pytest aquarium/service/tests/test_kelp.py -q -s
"""
import time

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service.world import kelp as K
from aquarium.service.world import kelp_body as KB

VIEWS = [{"eye": [x - .9, -.07, 2.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x in (-1.99, 1.99)]
DT = 1 / 60


def test_cast_and_roster():
    c = K.Cast(3)
    r = c.roster()
    assert c.n == len(r) == sum(s["count"] for s in c.species) and list(r["slot"]) == list(range(c.n))
    assert all(set(s) >= {"id", "name", "mesh", "capacity", "wpo_cm"} for s in c.control_list())
    for s in c.species:                                                           # every mesh is a metre long: the scale is the animal's length
        mine = r[r["species"] == s["id"]]
        assert len(mine) == s["count"] and (mine["scale"] >= s["length"][0] - 1e-6).all() and (mine["scale"] <= s["length"][1] + 1e-6).all()
    assert {e.split("_")[0] for e in K.EVENTS} <= {s["name"] for s in c.species}


def test_every_number_says_where_it_comes_from():
    """The scene's file: each block of numbers has a key beside it that says where they are from."""
    sc = K.load()
    for block in ("water", "set"):
        named = {k[:-5] for k in sc[block] if k.endswith("_from")}
        assert all(any(k == n or k.startswith(n) or n.startswith(k) for n in named) or k in ("seen", "surface_seen") for k in sc[block] if not k.endswith("_from")), block
    for s in sc["species"]:
        assert "habit_from" in s and "count_from" in s and "length_from" in s, s["name"]


def test_the_record_round_trip():
    w = K.World(None, 2, VIEWS)
    for _ in range(90):
        w.step()
    b = w.bodies
    msg = w.message(seq=7, time=1.5, epoch=3)
    h = P.unpack_header(msg[:P.HEADER_BYTES])
    assert (h.type, h.seq, h.time, h.epoch, h.index) == (P.STATE, 7, 1.5, 3, len(w.rows))
    surge, groups = P.unpack_state(h, msg[P.HEADER_BYTES:])
    assert len(surge) == 8 and abs(np.hypot(surge[0], surge[1]) - 1) < 1e-6 and surge[2] == pytest.approx(w.scene["water"]["swell"][0][0])
    first = 0
    s = b.state()
    for (species, slot, rec), row in zip(groups, w.rows):
        n = row["count"]
        at = slice(first, first + n)
        assert (species, slot, len(rec), rec.dtype) == (row["id"], first, n, P.REC)
        assert np.allclose(rec["p"], P.unreal_pos(b.X[at]), atol=1e-2)
        q = rec["q"] / 32767.0
        assert np.allclose(np.linalg.norm(q, axis=1), 1, atol=1e-3)
        from scipy.spatial.transform import Rotation
        m = Rotation.from_quat(q).as_matrix()                                     # Unreal's forward, right, up as columns
        fwd = np.einsum("ij,bj->bi", P.C.T, m[:, :, 0])
        assert np.allclose(fwd, -b.R[at][:, :, 2], atol=2e-3)
        assert np.allclose(rec["phase"] / 65536, np.mod(s["phase"][at], 1), atol=1e-4)
        assert np.allclose(rec["amp"] / 255, np.clip(s["amp"][at], 0, 1), atol=3e-3) and np.allclose(rec["pamp"] / 255, s["pamp"][at], atol=3e-3)
        assert np.allclose(rec["k"] / 127, np.clip(s["k"][at], -1, 1), atol=5e-3)
        if not row.get("row"):
            assert not rec["pamp"].any() and not rec["k"].any()                    # an animal that does not row says so
        first += n
    assert (np.concatenate([g[2]["flags"] for g in groups]) == P.TELEPORT).all()   # the first message: every animal is dealt its place
    assert not (np.frombuffer(w.message(8, 1.6)[P.HEADER_BYTES + P.SURGE.size + P.GROUP.size:], P.REC, w.rows[0]["count"])["flags"]).any()
    assert set(w.species()[0]) >= {"id", "name", "mesh", "capacity", "wpo_cm"}
    r = w.report()
    assert r["active"] == w.n and "touched" in r and w.status() == w.report()


def test_every_event_can_be_asked_once():
    w = K.World(None, 4, VIEWS)
    for name in K.EVENTS:
        assert w.event(name) is True, name
    with pytest.raises(ValueError):
        w.event("no_such_thing")
    for _ in range(600):
        w.step()
    assert np.isfinite(w.bodies.X).all()
    w.set_night(.8)
    for _ in range(300):
        w.step()
    assert np.isfinite(w.bodies.X).all() and w.report()["night"] == .8
    asked = {e for _, e, _ in w.history}
    assert {"shark_pass", "seal_visit", "seal_breathe", "garibaldi_patrol", "rockfish_move", "gopher_shift"} <= asked, asked


def test_nothing_knows_where_the_tvs_are():
    """Two worlds of one seed with different windows are the same world."""
    a, b = K.World(None, 5, VIEWS), K.World(None, 5, [{"eye": [9, 0, 4], "ll": [8, -1, 0], "lr": [10, -1, 0], "ul": [8, 1, 0]}])
    for _ in range(400):
        a.step(), b.step()
    assert np.array_equal(a.bodies.X, b.bodies.X) and a.history == b.history


def test_a_step_fits_its_tick():
    """The whole cast in 4 ms on one busy core (docs/AQUARIUM_DAY.md): the middle step (the worst ones are printed). The core's
    own time is counted, not the clock's: this machine's cores are shared by a dozen builders, and a step that was made to wait is not a slow one."""
    w = K.World(None, 1, VIEWS)
    for _ in range(120):
        w.step()
    took = []
    for _ in range(1200):
        t = time.thread_time()
        w.step()
        took.append(time.thread_time() - t)
    took = np.array(took) * 1000
    print(f"\nA STEP of {w.n} animals: middle {np.median(took):.2f} ms, mean {took.mean():.2f}, 95 in 100 under {np.percentile(took, 95):.2f}, worst {took.max():.2f}")
    assert np.median(took) < 4.0


def test_nothing_passes_through_in_ten_minutes():
    """Ten simulated minutes. Ten times a second: no body's middle line is beyond the glass, above the surface, in the rock, in a boulder
    or in a plant's stem; and no two skins overlap by more than a small fish's half thickness. The last resort's springs are hardly felt."""
    w = K.World(None, 1, VIEWS)
    b, g = w.bodies, w.geo
    balls, cols, lg = g["balls"], g["cols"], g["ledge"]
    worst = {"glass": 9.0, "surface": 9.0, "rock": 9.0, "boulder": 9.0, "stem": 9.0, "skin": 9.0}
    who, down = {}, np.zeros(w.n)
    for n in range(10 * 60 * 60):
        w.step()
        if n % 3 == 0 and w.want_gap.min() < worst["skin"]:
            worst["skin"], who["skin"] = float(w.want_gap.min()), (w.names[w.kind[int(np.argmin(w.want_gap))]], round(w.t, 1))
        if n % 6:
            continue
        down += b.R[:, 1, 1] < .3                                                   # on its side or worse
        line = b.lines()[:, ::2]                                                    # (bodies, 9, 3)
        pts = line.reshape(-1, 3)
        own = np.repeat(np.arange(w.n), line.shape[1])
        assert np.isfinite(pts).all()
        over = pts[:, 1] - (lg[0] - lg[1] * pts[:, 2])                                   # the ledge is a solid with a top and a face: out by the nearer
        beside = (lg[2] + lg[3] * pts[:, 2] - pts[:, 0]) / np.hypot(1, lg[3])
        rock = np.minimum(pts[:, 1] - g["bed"], np.maximum(over, beside))
        d = np.linalg.norm(pts[:, None, :] - balls[None, :, :3], axis=2) - balls[None, :, 3]
        b.waters(w.t + w.sea0)
        stem = np.full(len(pts), 9.0)
        for c in range(len(cols)):
            near = (np.abs(pts[:, 0] - cols[c, 0]) < 1.6) & (np.abs(pts[:, 2] - cols[c, 1]) < 1.6) & (pts[:, 1] > cols[c, 2]) & (pts[:, 1] < cols[c, 3])
            for i in np.flatnonzero(near):
                ax, az = KB._axis(c, pts[i, 1], cols, b.sway, g["table"])
                stem[i] = min(stem[i], np.hypot(pts[i, 0] - ax, pts[i, 2] - az) - g["stem"])
        for name, room in (("glass", -pts[:, 2]), ("surface", g["top"] - pts[:, 1]), ("rock", rock), ("boulder", d.min(1)), ("stem", stem)):
            i = int(np.argmin(room))
            if room[i] < worst[name]:
                worst[name], who[name] = float(room[i]), (w.names[w.kind[own[i]]], round(w.t, 1))
    t = w.touched()
    print("\nTEN MINUTES: the nearest any middle line came (m; under 0 is inside):", {k: round(v, 3) for k, v in worst.items()}, who)
    print("the last resort felt, per animal-minute:", t)
    down /= 10 * 60 * 10
    print("the most any one spent on its side or worse:", round(float(down.max()), 4), w.names[w.kind[int(np.argmax(down))]])
    assert down.max() < .01, (down.max(), w.names[w.kind[int(np.argmax(down))]])
    for name in ("glass", "surface", "rock", "boulder", "stem"):
        assert worst[name] > -.01, (name, worst[name], who[name])                    # what it meets gives a little: a centimetre, for a moment
    assert worst["skin"] > -.5 * w.girth.min(), (worst["skin"], who["skin"])
    assert t["glass"] < .05 and t["stem"] < .5 and t["boulder"] < .5
    assert not [e for e in w.history if e[1] == "nothing"]


def test_its_reflexes_do_not_chatter():
    """Over a steady 20 s each kind's controls (the side fins' four efforts, the first fins' angles, the tail fin's lean, the spine's bend)
    and its turning rates reverse on few ticks (docs/AQUARIUM_DAY.md: over 10 to 20 % is chatter)."""
    from aquarium.tools import kelp_swim_check as C
    sc = K.load()
    rows = sorted(sc["species"], key=lambda s: s["id"])
    L = np.array([np.mean(r["length"]) for r in rows])
    for what, speed in (("its easy pace", [r["habit"].get("go_bl", r["swim"]["cruise_bl"]) for r in rows]), ("its cruise", [r["swim"]["cruise_bl"] for r in rows]),
                        ("nothing, in the swell", None)):
        b = C.bench(rows, sc["water"], swell=speed is None)

        def wants(t, bb):
            bb.want[:] = 0.0 if speed is None else np.array([0.0, 0.0, -1.0]) * (np.array(speed) * L)[:, None]
        a = C.run(b, 28, wants)[480:]
        for k, r in enumerate(rows):
            ctl, spin = C.reversals(a[:, k, 5:13]), C.reversals(a[:, k, 13:16])
            print(f"\n{r['name']} wanting {what}: controls {np.round(ctl, 2)}, turning rates {np.round(spin, 2)}", end="")
            own = max(r["row"]["hz"] if r["row"] else 0, r["swim"]["cruise_bl"] / r["swim"]["stride"])          # its own strokes a second: two reversals each
            most = np.full(8, max(.2, .1 + 2 * own / 60))
            most[4:6] = max(.2, 4 * own / 60)                                         # a rowing fin turns over at each end of both its strokes
            assert (ctl < most).all(), (r["name"], what, ctl, most)
            assert spin.max() < max(.25, .17 + 2 * own / 60, 4 * own / 60 if r["row"] else 0), (r["name"], what, spin)


def test_the_plants_on_the_wire_are_in_the_animals_own_water():
    """What the plug-in works out from the SURGE block (height * cos(k . x - (omega * time - phase))) is where the first wave train has carried
    the animals' water, at any place and any time; and the phase stands still."""
    from aquarium.service.world import kelp_body as KB
    w = K.World(None, 2, VIEWS)
    b, was = w.bodies, w.surge()
    for t in (0.0, 3.3, 71.9, 4000.0):
        w.t = t
        dx, dz, high, k, om, phase, *_ = now = w.surge()
        assert now == was
        P_ = np.array([[0.0, b.top, 0.0], [3.0, b.top, -2.0], [-9.0, b.top, -20.0]])
        d, z = np.zeros((3, 3)), np.zeros((3, 3))
        KB._water(P_, t + w.sea0, b.wv[:1], b.tb[:0], b.cur * 0, b.bed, b.top, z, z, d, z)
        along = high * np.cos(k * (dx * P_[:, 0] + dz * P_[:, 2]) - (om * t - phase))
        assert np.allclose(d[:, 0], along * dx, atol=1e-6) and np.allclose(d[:, 2], along * dz, atol=1e-6)


def test_a_fish_that_wants_nothing_goes_with_the_swell():
    """The swell's pressure is on every piece (kelp_body._push): a fish at rest travels to and fro as the water beside it does."""
    from aquarium.tools import kelp_swim_check as C
    sc = K.load()
    rows = [r for r in sorted(sc["species"], key=lambda s: s["id"]) if r["name"] in ("blacksmith", "rockfish")]
    b = C.bench(rows, dict(sc["water"], eddies=dict(sc["water"]["eddies"], speed=0.0), tide=[0.0, 0.0]), swell=True)      # the swell alone
    x, wx = [], []
    for i in range(30 * 60):
        b.want[:] = 0.0
        b.step(DT, i * DT)
        x.append(b.X[:, 0].copy()), wx.append(b.disp[:, 0].copy())
    x, wx = np.array(x)[300:], np.array(wx)[300:]
    for k in range(len(rows)):
        mine, water = np.ptp(x[:, k] - np.polyval(np.polyfit(np.arange(len(x)), x[:, k], 1), np.arange(len(x)))), np.ptp(wx[:, k])
        print(f"\n{rows[k]['name']}: travels {mine:.3f} m, the water {water:.3f} m", end="")
        assert mine == pytest.approx(water, rel=.35)


def test_the_animals_water_is_the_plants_water():
    KM = pytest.importorskip("aquarium.tools.kelp_motion")
    sc = K.load()
    wv, tb, cur = KB.sea(sc["water"])
    wv2, tb2, cur2 = KM.sea()
    assert np.allclose(wv, wv2) and np.allclose(tb, tb2) and np.allclose(cur, cur2)
    pts = np.random.default_rng(1).uniform([-8, -4, -10], [8, 1.9, -1], (20, 3))
    v, a, d = np.zeros((20, 3)), np.zeros((20, 3)), np.zeros((20, 3))
    KB._water(pts, 12.3, wv, tb, cur, sc["water"]["bed"], sc["water"]["surface"], v, a, d, np.zeros((20, 3)))
    for i, p in enumerate(pts):
        f = KM.flow(p[0], p[1], p[2], 12.3, wv2, tb2, cur2, sc["water"]["bed"], sc["water"]["surface"])
        assert np.allclose(v[i], f[:3], atol=1e-6) and np.allclose(a[i], f[3:6], atol=1e-6)
