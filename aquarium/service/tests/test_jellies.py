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
    assert np.allclose(a[:, 4, 3], 100, atol=.01) and (a[:, 5:7, 3] >= 0).all() and (a[:, 5:7, 3] <= 100.01).all() and not a[:, 7:, 3].any()
    size = a[:, 0, 3]
    bell, arms, threads = a[:, :320, :3].reshape(-1, 32, 10, 3), a[:, 320:880, :3].reshape(-1, 4, 28, 5, 3), a[:, 880:, :3].reshape(-1, 32, 11, 3)
    assert np.abs(bell.mean((1, 2))).max() < .02 * 13, "a bell is not round its middle"
    crown = bell[:, :, 0].mean(1) - bell[:, :, 7].mean(1)
    assert (np.einsum("ij,ij->i", crown, a[:, 1:4, 3]) > 0).all(), "the axis does not point to the crown"
    assert (np.linalg.norm(threads[:, :, 0] - bell[:, :, 9], axis=-1) < .16 * size[:, None]).all(), "a thread does not start at the rim"
    assert (np.linalg.norm(arms[:, :, 0], axis=-1).max((1, 2)) < size).all() and np.linalg.norm(arms, axis=-1).max() < 5 * 13
    dust = np.stack([q[3] for q in rows[-2:]])
    assert 0 < dust[..., 3].max() <= 100 and (dust[..., 3] > 0).mean() > .9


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
