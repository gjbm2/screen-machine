"""The jellyfish's world (aquarium/service/world/jellies.py): it runs, sends what the contract says, and keeps everybody in the water. A minute of it
is run once for all the tests; the first time ever, numba compiles for a minute or two before that."""
import json
import time

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service import shapes
from aquarium.service.world import jellies as W

VIEWS = [{"eye": [ex, -.2, 2.0], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x, ex in ((-1.99, -1.085), (1.99, .905))]


def inside(w, i):
    """How far (in bell radii) any of its strands' points stands above its own bell's under side."""
    J = w.J
    roof, rad = J.soft[i].mean(0), J.D[i] / 2
    q = J.X[i].T - J.pos[i]
    y = q @ J.R[i, 1]
    r = np.sqrt(np.maximum((q ** 2).sum(1) - y ** 2, 0)) / rad
    near = r < .95 * roof[-1, 0]
    near[:2 * W.TENT] = False                                     # a strand starts on the rim itself
    return float((y[near] / rad - np.interp(r[near], roof[:, 0], roof[:, 1])).max(initial=-1.0))


@pytest.fixture(scope="module")
def run():
    w = W.World(None, 5, VIEWS)
    was, jump, speck, counts, through, ms = w.out.copy(), 0.0, 0.0, [], -1.0, []
    low, high = np.full(3, 9.0), np.full(3, -9.0)
    middle = w.middle.copy()
    for n in range(60 * 60):
        old = w.speck_rows.copy()
        t = time.perf_counter()
        w.step()
        m = w.message(n, n / 60)
        ms.append(1000 * (time.perf_counter() - t))
        now = w.out[:, :, :3] + P.unreal_pos(w.middle)[:, None]
        jump = max(jump, float(np.abs(now - was[:, :, :3] - P.unreal_pos(middle)[:, None]).max()) if n else 0.0)
        shown = (old[..., 3] > 0) & (w.speck_rows[..., 3] > 0)
        speck = max(speck, float(np.abs(w.speck_rows - old)[shown][:, :3].max()))
        was, middle = w.out.copy(), w.middle.copy()
        low, high = np.minimum(low, w.middle.min(0)), np.maximum(high, w.middle.max(0))
        if n % 30 == 0:
            counts.append(w.in_view())
            through = max(through, max(inside(w, i) for i in range(w.cast.n)))
            assert np.isfinite(w.out).all() and np.isfinite(w.speck_rows).all() and np.isfinite(w.J.rings).all(), n
    print(f"\na step and its message: {np.percentile(ms, 50):.1f} ms middling, {np.percentile(ms, 95):.1f} worst twentieth; "
          f"in view {np.mean(counts, 0).round(1)}, least {np.min(counts)}; furthest any point went in a tick {jump:.2f} cm, a speck {speck:.2f} cm")
    return w, m, jump, speck, np.array(counts), through, low, high


def test_cast():
    c = W.Cast(3)
    r = c.roster()
    assert c.n == len(r) == 48 and list(r["slot"]) == list(range(48)) and list(r["variant"]) == list(range(48)) and (r["scale"] == 1).all()
    assert [s["name"] for s in c.control_list()] == ["moon", "crystal"] and list(np.bincount(r["species"])) == [40, 8]
    assert all(set(s) >= {"id", "name", "mesh", "capacity", "wpo_cm"} for s in c.control_list())


def test_message(run):
    w, m, *_ = run
    (h, state), (g, body) = shapes.split(m)
    _, groups = P.unpack_state(h, state)
    assert [(s, first, len(r)) for s, first, r in groups] == [(0, 0, 40), (1, 40, 8)] and (g.seq, g.time, g.epoch) == (h.seq, h.time, h.epoch)
    p = np.concatenate([r["p"] for _, _, r in groups])
    assert np.allclose(p, P.unreal_pos(w.middle), atol=1e-3) and all((r["q"] == [0, 0, 0, 32767]).all() for _, _, r in groups)
    rows = shapes.unpack_shapes(g, body)
    assert [r[0] for r in rows] == list(range(48)) + list(range(64, 69)) and not any(r[1] for r in rows)
    for (_, _, reach, a), o in zip(rows, [*w.out, *w.speck_rows]):
        assert np.abs(a - o).max() <= reach / 32767
    a = np.stack([r[3] for r in rows[:48]])
    assert np.allclose(a[:, 0, 3], 50 * w.J.D * W.WIDE[w.J.kind], atol=.01) and np.allclose(np.linalg.norm(a[:, 1:4, 3], axis=1), 100, atol=.5)
    assert np.allclose(a[:, 4, 3], 100, atol=.01) and not a[:, 7:, 3].any()
    assert (np.abs(a[:, :176, :3]).max((1, 2)) < 75 * w.J.D).all(), "a bell is not round its middle"
    fringe = a[:, 176:512, :3].reshape(48, 24, 14, 3)
    rim = a[:, :176, :3].reshape(48, 16, 11, 3)[:, ::2, 10]       # every third strand starts at a meridian's end
    assert np.abs(fringe[:, ::3, 0] - rim).max() < .02


def test_all_well(run):
    w, _, jump, speck, counts, through, low, high = run
    X, y0, H, back = w.sea.size
    assert low[0] > -X and high[0] < X and low[1] > y0 and high[1] < y0 + H and low[2] > -back and high[2] < -.02, (low, high)
    assert through < .06, f"a strand stands {through:.2f} radii up through its bell"
    assert jump < 2.0 and speck < 1.0, (jump, speck)
    assert counts.min() >= 2 and counts.sum(1).mean() > 12, counts.mean(0)


def test_events_and_report(run):
    w = run[0]
    json.dumps(w.report())
    assert {"active", "in_view", "on", "night", "events"} <= set(w.report())
    assert isinstance(w.event("near"), bool) and w.event("gather") is True
    w.set_night(1.0)
    with pytest.raises(ValueError):
        w.event("whale")
