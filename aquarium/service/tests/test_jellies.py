"""The jellyfish's world (aquarium/service/world/jellies.py): it runs, sends what the contract says (aquarium/handover/jellies-contract.md, section 0),
and keeps everybody in the tank, also while the tank and the number of animals are changed. Half a minute of it is run once for all the tests; the
first time ever, numba compiles for a minute or two before that. How well they use the tank: aquarium/tools/jellies_tank_check.py."""
import json

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service import shapes
from aquarium.service.world import jelly_sheet as J
from aquarium.service.world import jellies as W


def view(x):
    return {"eye": [x, -.065, 1.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]}


VIEWS = [view(-1.99), view(1.99), view(-1.99), view(1.99)]        # the TVs, and the Lab's screens standing in for them


class Watch:
    """Runs a world and keeps the furthest that any shown point went in a tick, and how far bells went through the glass."""

    def __init__(self, w):
        self.w, self.jump, self.speck, self.glass, self.n, self.was, self.dust = w, 0.0, 0.0, -9.0, 0, None, None

    def go(self, seconds):
        w = self.w
        for _ in range(int(seconds * 60)):
            w.step()
            self.m = w.message(self.n, self.n / 60)
            self.n += 1
            ids = np.flatnonzero(w.light > 0)
            at = np.full((W.ROWS, J.N, 3), np.nan)
            at[ids] = w.out[ids, :, :3] + (w.middle[ids][:, None, [1, 0, 2]] * W.CM)
            assert np.isfinite(at[ids]).all() and np.isfinite(w.speck_rows).all(), self.n
            if self.was is not None:
                self.jump = max(self.jump, float(np.nanmax(np.abs(at - self.was))))
                both = (self.dust[..., 3] > 0) & (w.speck_rows[..., 3] > 0)
                self.speck = max(self.speck, float(np.abs(w.speck_rows - self.dust)[both][:, :3].max()))
            self.was, self.dust = at, w.speck_rows.copy()
            self.glass = max(self.glass, float((-at[ids][:, :J.NB, 0].min(1) / (w.sizes[ids] * W.CM)).max()))
        return self


@pytest.fixture(scope="module")
def run():
    return Watch(W.World(None, 5, VIEWS, threads=0)).go(25)


def test_quick_maths():
    x = np.linspace(-1, 1, 2001)
    assert max(abs(J._quarter.py_func(J.F(v)) - np.sin(np.pi / 2 * v)) for v in x) < 2e-6
    f = J.njit(lambda v: (J._log(v), J._exp(-v), J._sin1(v)))
    for v in np.geomspace(1e-6, 60, 400).astype(J.F):
        got = f(v)
        assert abs(got[0] - np.log(float(v))) < 2e-5 and abs(got[1] - np.exp(-float(v))) < 1e-5 and abs(got[2] - np.sin(2 * np.pi * float(v))) < 3e-5, v


def test_cast():
    c = W.Cast(3)
    r = c.roster()
    assert c.n == len(r) == 64 and list(r["slot"]) == list(r["variant"]) == list(range(64)) and (r["scale"] == 1).all() and not r["species"].any()
    assert [s["name"] for s in c.control_list()] == ["moon"] and set(c.control_list()[0]) == {"id", "name", "mesh", "capacity", "wpo_cm"}


def test_tanks():
    wins = W.windows(VIEWS)
    assert len(wins) == 2, "a screen standing in for another looks into the same tank"
    one = W.tanks(wins, 1.0, 1.2)
    assert len(one) == 2 and np.allclose(one[0], [-1.99 - .825, -1.99 + .825, 0, 1.2, -.464, .464])
    assert len(W.tanks(wins, 2.0, 1.2)) == 2
    both = W.tanks(wins, 3.0, 1.2)
    assert len(both) == 1 and np.allclose(both[0], [-1.99 - 2.475, 1.99 + 2.475, 0, 2.4, -1.392, 1.392])
    assert len(W.windows(None)) == 1


def test_message(run):
    w = run.w
    (h, state), (g, body) = shapes.split(run.m)
    _, groups = P.unpack_state(h, state)
    assert [(s, first, len(r)) for s, first, r in groups] == [(0, 0, 64)] and (g.seq, g.time, g.epoch) == (h.seq, h.time, h.epoch)
    r, here = groups[0][2], w._here()
    assert len(here) == 24 and sorted(np.flatnonzero((r["flags"] & P.HIDDEN) == 0)) == list(here)
    assert np.allclose(r["p"][here], P.unreal_pos(np.stack([w.middle[here, 0], w.middle[here, 2], -w.middle[here, 1]], -1) * J.UNIT_M), atol=1e-2)
    rows = shapes.unpack_shapes(g, body)
    assert g.flags == J.N == 1232 and [q[0] for q in rows] == list(here) + [64, 65] and not any(q[1] for q in rows)
    a = np.stack([q[3] for q in rows[:-2]])
    for q, o in zip(rows, [*w.out[here], *w.speck_rows]):
        assert np.abs(q[3] - o).max() <= q[2] / 32767
    assert np.allclose(a[:, 0, 3], 13 * w.sizes[here], atol=.01) and np.allclose(np.linalg.norm(a[:, 1:4, 3], axis=1), 100, atol=.5)
    assert np.allclose(a[:, 4, 3], 100, atol=.01) and (a[:, 5:7, 3] >= 0).all() and (a[:, 5:7, 3] <= 100.01).all() and not a[:, 11:, 3].any()
    assert (a[:, 7, 3] > 0).all() and (a[:, 7, 3] <= 100.01).all() and (np.abs(a[:, 8:11, 3]) <= 100.01).all()      # the lamp's light, and its slope
    size = a[:, 0, 3]
    bell, arms, threads = a[:, :320, :3].reshape(-1, 32, 10, 3), a[:, 320:880, :3].reshape(-1, 4, 28, 5, 3), a[:, 880:, :3].reshape(-1, 32, 11, 3)
    assert np.abs(bell.mean((1, 2))).max() < .02 * 13, "a bell is not round its middle"
    crown = bell[:, :, 0].mean(1) - bell[:, :, 7].mean(1)
    assert (np.einsum("ij,ij->i", crown, a[:, 1:4, 3]) > 0).all(), "the axis does not point to the crown"
    assert (np.linalg.norm(threads[:, :, 0] - bell[:, :, 9], axis=-1) < .16 * size[:, None]).all(), "a thread does not start at the rim"
    assert (np.linalg.norm(arms[:, :, 0], axis=-1).max((1, 2)) < size).all() and np.linalg.norm(arms, axis=-1).max() < 5 * 13
    dust = np.stack([q[3] for q in rows[-2:]])
    g = w.cast.scene["specks"]
    assert 0 < dust[..., 3].max() <= 25 * g["bright"][2] * 3.5 * (1.3 + 2 * g["glint"]["peak"]) and (dust[..., 3] > 0).mean() > .9


def test_all_well(run):
    w = run.w
    assert run.jump < 1.0 and run.speck < 1.0, (run.jump, run.speck)
    assert run.glass < .05, f"a bell went {run.glass:.2f} of its radius through the glass"
    assert [int((w.home == k).sum()) for k in range(1) if len(w.boxes) == 2] and all((w.wanted & (w.home == k)).sum() == 12 for k in range(2))
    beats = np.concatenate([g.block.beats for g in w.shoals])[w._here()]
    assert beats.min() >= 3 and len(set(np.round(w.sizes, 3))) > 40


def test_settings_while_it_runs():
    w = W.World(None, 6, VIEWS[:1], warm=4, threads=0)
    k = Watch(w).go(1)
    assert len(w._here()) == 12
    w.setting("how_many", 15)
    k.go(1)
    late = np.flatnonzero(w.wanted & (w.light < 1))
    assert w.report()["active"] == 15 and len(late) == 3 and (w.light[late] < .2).all()
    w.setting("tank_size", 2)
    assert w.report()["active"] == round(15 * 6 ** .5) and np.allclose(w.boxes[0][:2], [-1.99 - 1.65, -1.99 + 1.65])
    k.go(14)
    assert (w.light[w.wanted] == 1).all()
    w.setting("tank_size", 1)
    w.setting("how_many", 5)
    k.go(10)
    assert len(w._here()) == 5 == w.report()["active"]
    assert k.jump < 1.5 and k.speck < 1.0, (k.jump, k.speck)
    w.setting("how_many", 900)
    assert w.each == 24
    with pytest.raises(ValueError):
        w.setting("colour", 1)


def test_beside_the_tick():
    """Worked out on a thread of its own it is the same world, and a step that does not come holds nobody up: the picture goes on, then waits."""
    a, b = (W.World(None, 7, VIEWS[:1], warm=1, threads=n) for n in (0, 1))
    for n in range(60):
        a.step()
        b.ticks[:] = np.inf                                      # as if it ran as fast as it goes
        b.step()
    assert np.array_equal(a.out, b.out) and np.array_equal(a.middle, b.middle) and b.late == 0
    b.ticks[:] = -1e9                                            # as if it ran by the clock
    shoal = b.shoals[0]
    shoal.ready = lambda: False
    was, went = b.middle.copy(), []
    for n in range(30):
        b.ticks[:] = -1e9
        b.step()
        went.append(float(np.abs(b.middle - was).max()))
        was = b.middle.copy()
    assert b.late > 20 and max(went) < .1 and went[-1] == 0 and np.isfinite(b.out).all()
    del shoal.ready
    shoal.job.result()
    b.step()
    assert shoal.ahead >= 0


def test_report(run):
    w = run.w
    d = json.loads(json.dumps(w.report()))
    assert d["active"] == 24 and d["tank_size"] == 1.0 and d["how_many"] == 12 and [t["animals"] for t in d["tanks"]] == [12, 12] and len(d["in_view"]) == 2
    w.set_night(1.0)
    with pytest.raises(ValueError):
        w.event("whale")


def test_the_lamp(run):
    """A bar of black light above the water at the top front: brighter near it, up and to the front, and 1 on the tank's mean; an animal's light
    is the lamp's where its middle is, and its slope points to the lamp."""
    w, box, bar = run.w, run.w.boxes[0], run.w.lit[0]
    assert np.allclose(w.lit, w.lamps) and bar[3] > box[5] and box[2] < bar[2] < box[3] / 3 and box[0] < bar[0] < bar[1] < box[1]
    at = lambda x, d, y: W._bar(x, d, y, bar)                                                     # noqa: E731
    mid, top, low, front, back = (box[0] + box[1]) / 2, box[5] - .1, box[4] + .1, .15, box[3] - .1
    assert at(mid, front, top) > 2 * at(mid, front, low) and at(mid, front, 0) > 1.5 * at(mid, back, 0) and at(mid, front, 0) > at(box[0] + .05, front, 0)
    g = [np.linspace(lo + .06 * (hi - lo), hi - .06 * (hi - lo), 7) for lo, hi in ((box[0], box[1]), (box[2], box[3]), (box[4], box[5]))]
    assert abs(np.mean([at(x, d, y) for x in g[0] for d in g[1] for y in g[2]]) - 1) < .05
    here = w._here()
    light, grad = np.zeros(len(here)), np.zeros((len(here), 3))
    W._lit(w.middle[here], w.home[here], w.lit, light, grad)
    assert np.allclose(w.out[here, 7, 3], 40 * np.minimum(light, W.LIGHT_MOST), atol=1e-3) and (light > .2).all()
    m = w.middle[here] * J.UNIT_M
    low = m[:, 2] < np.array([w.boxes[k][4] for k in w.home[here]]) + .3
    assert (grad[low, 2] > 0).all(), "near the bottom the light grows upwards"


def test_the_specks_glint():
    """Each speck takes the lamp's light where it is, and the flakes among them glint now and then: brief, and many times their own light."""
    w = W.World(None, 9, VIEWS[:1], warm=1, threads=0)
    seen = []
    for _ in range(300):
        w.step()
        seen.append(w.speck_rows.reshape(-1, 4)[:, 3].copy())
    b = np.array(seen)
    on = (b > 0).all(0) & (w.shine > 0)
    base = np.median(b[:, on], 0)
    peak = b[:, on] / base
    assert (peak.max(0) > 3).mean() > .1, "few flakes glint in five seconds"
    assert (peak > 3).mean() < .03, "a glint is not brief"
    up = w.speck[:, 2] * J.UNIT_M > w.boxes[0][5] - .2
    down = w.speck[:, 2] * J.UNIT_M < w.boxes[0][4] + .2
    keep = (b > 0).all(0)
    assert np.median(b[:, keep & up]) > 1.5 * np.median(b[:, keep & down]), "the specks near the lamp are not brighter"


def test_the_opening_is_all_over():
    """When the scene opens the animals are all over the picture and at every distance, not in its middle (owner, 27 Dec)."""
    xs, ys, ds = [], [], []
    for seed in (1, 2, 3):
        w = W.World(None, seed, VIEWS, threads=0)
        here = w._here()
        for k, win in enumerate(w.wins):
            a, e = w.middle[here[w.home[here] == k]] * J.UNIT_M, win["eye"]
            s = e[2] / (e[2] + a[:, 1])
            xs += list((e[0] + (a[:, 0] - e[0]) * s - win["x"]) / win["w"])
            ys += list((e[1] + (a[:, 2] - e[1]) * s - win["y"]) / win["h"])
            ds += list(a[:, 1])
    x, y, d = map(np.array, (xs, ys, ds))
    assert ((np.abs(x) > .5) | (np.abs(y) > .5)).mean() > .4 and (np.abs(y) > .5).mean() > .15
    assert (d < .25).mean() > .2 and (d > .7).mean() > .15


def test_a_pickle_goes_on_the_same():
    import pickle
    w = W.World(None, 11, VIEWS, threads=0)
    for _ in range(5):
        w.step()
    v = pickle.loads(pickle.dumps(w, 5))
    for n in range(30):
        w.step()
        v.step()
        if w.message(n, n / 60) != v.message(n, n / 60):
            d = {k: float(np.abs(getattr(w, k) - getattr(v, k)).max()) for k in ("out", "middle", "speck", "speck_rows", "light")}
            d["blocks"] = [float(np.abs(a.block.st.X - b.block.st.X).max()) for a, b in zip(w.shoals, v.shoals)]
            raise AssertionError(f"tick {n}: {d}")
