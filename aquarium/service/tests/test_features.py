"""Animals and their corals: a small made-up reef with corals on it, and the same reef without their sizes."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from aquarium.service.protocol import heading
from aquarium.service.world import features, sim
from aquarium.service.world.brain import DIVE, FEED, HIDE
from aquarium.service.world.features import GRAZER, LODGER, OWNER, Colonies
from aquarium.service.world.sim import World
from aquarium.service.world.terrain import Terrain, stand_in


def planted(folder, sized=True) -> Terrain:
    """Corals on the stand-in reef: written to folder/reef.json, and in the distances as layout.py puts them there."""
    flat, rng, objects, balls = stand_in(), np.random.default_rng(5), [], []
    p = np.c_[rng.uniform(-3.5, 3.5, 4000), rng.uniform(-1.1, 0.9, 4000), rng.uniform(-5.5, -1.4, 4000)]
    p = flat.to_height(p, 0.0, 8)
    d, n = flat.sample(p)
    for q in p[(np.abs(d) < 0.01) & (n[:, 1] > 0.6)]:
        kind = ["staghorn", "bushy", "massive", "brain", "table"][len(objects) % 5]
        r, h = {"table": (0.65, 0.55), "massive": (0.35, 0.40)}.get(kind, (0.24, 0.30))
        if any(np.linalg.norm(q - o["at"]) < 0.7 * (r + o["radius"]) for o in objects):
            continue
        o = dict(role="coral", kind=kind, asset="", at=q.round(4).tolist())
        objects.append({**o, "up": [0, 1, 0], "radius": r, "height": h})
        if kind == "table":
            a = np.arange(0, 6.2, np.pi / 4)
            balls += [[*(q + [0, 0.3 * h, 0]), 0.18 * r], [*(q + [0, 0.8 * h, 0]), 0.22 * r]]
            balls += [[*(q + [0.62 * r * np.cos(t), 0.8 * h, 0.62 * r * np.sin(t)]), 0.2 * r] for t in a]
        else:
            balls.append([*(q + [0, 0.35 * h, 0]), 0.78 * r])
    _, dist, origin, cell, shape, _ = flat.arrays
    dist = dist.reshape(shape).copy()
    for *p, r in balls:                                     # as far as it matters: a box of a metre round each
        lo = np.clip(((p - origin - 1.0) / cell).astype(int), 0, None)
        box = tuple(slice(a, a + 21) for a in lo)
        x, y, z = np.meshgrid(*[origin[k] + cell * np.arange(shape[k])[box[k]] - p[k] for k in range(3)], indexing="ij")
        dist[box] = np.minimum(dist[box], np.sqrt(x * x + y * y + z * z) - r)
    if not sized:
        objects = [{k: v for k, v in o.items() if k not in ("radius", "height")} for o in objects]
    (folder / "reef.json").write_text(json.dumps({"features": [], "objects": objects}))
    return Terrain(dist, origin, cell, flat.features)


@pytest.fixture(scope="module")
def reef(tmp_path_factory):
    folder = tmp_path_factory.mktemp("reef")
    return folder, planted(folder)


def test_without_sizes_nothing_changes(tmp_path):
    """A scene from before corals had their sizes: the same animals in the same places as without any corals."""
    terrain = planted(tmp_path, sized=False)
    assert Colonies.load(tmp_path).n == 0 and Colonies.load("").n == 0
    def run(scene):
        w = World(scene, 4, terrain=terrain)
        for _ in range(120):
            w.step()
        return w.message(1, 1.0)
    assert run(tmp_path) == run("")


def test_a_cloud_drops_in_among_the_branches_of_its_own_coral_and_comes_out_one_by_one(reef):
    folder, terrain = reef
    w = World(folder, 3, terrain=terrain)
    a, b, f = w.animals, w.brain, w.features
    k = np.flatnonzero((f.role == OWNER) & (w.cast.sp == w.cast.by_name["dascyllus"]["id"]))
    assert len(k) >= 18
    g = w.cast.group[k[0]]
    k = b.groups[g]
    h = f.head_of[g][0]
    away = lambda: np.linalg.norm(a.pos[k] - f.c.at[h] - f.c.up[h] * 0.5 * f.c.H[h], axis=1)      # noqa: E731
    for _ in range(300):
        w.step()
    assert np.median(away()) < f.c.R[h] + 0.45               # it lives over its coral
    w.school.fright(k, w.rng.uniform(0, 0.2, len(k)), w.rng.uniform(-3, 3, len(k)))
    out, last = np.full(len(k), np.nan), None
    for n in range(150 * 60):
        w.step()
        hidden = np.isin(b.mode[k], (DIVE, HIDE))
        if n == 5 * 60:
            assert hidden.mean() > 0.8 and (away()[hidden] < f.c.R[h] + 0.15).mean() > 0.8
        if last is not None:
            gone = last & ~hidden & np.isnan(out) & (n > 5 * 60)
            out[gone] = n / 60
        last = hidden
    out = np.sort(out[~np.isnan(out)])
    assert len(out) >= 0.7 * len(k) and out[0] > 8 and out[-1] - out[0] > 20
    assert max(((out >= t) & (out < t + 4)).sum() for t in out) <= 0.5 * len(k)          # never in a rush


def test_grazers_bite_the_coral_and_lodgers_have_a_roof(reef):
    folder, terrain = reef
    w = World(folder, 3, terrain=terrain)
    a, b, f, c = w.animals, w.brain, w.features, w.features.c
    k, off = np.flatnonzero(f.role == GRAZER), []
    assert len(k) and (f.role == LODGER).any()
    for n in range(90 * 60):
        w.step()
        for i in k[(b.mode[k] == FEED) & (f.eating[k] >= 0)] if n % 15 == 0 else ():
            if np.linalg.norm(a.base[i] - b.then[i]) < 0.1 * a.L[i]:
                h = f.meals[w.cast.group[i]]["head"][f.eating[i]]
                mouth = a.base[i] + 0.47 * a.L[i] * heading(a.yaw[i], a.pitch[i])
                q = np.linalg.norm((mouth - c.at[h] - c.up[h] * 0.45 * c.H[h]) / [0.93 * c.R[h], 0.57 * c.H[h], 0.93 * c.R[h]])
                off.append(abs(q - 1) * min(c.R[h], c.H[h]))
                assert a.pitch[i] < 0
    assert len(off) > 5 and np.median(off) < 0.08
    for g, beds in f.beds.items():
        L = a.L[b.groups[g]].max()
        up = np.linspace(0.33 * L, 0.33 * L + 0.65, 14)[:, None, None] * [0, 1.0, 0]
        assert (terrain.distance(beds + up) < 0.1).any(0).all()


def test_a_colony_goes_in_for_a_hunter_that_comes_nearer_than_it_likes(reef):
    folder, terrain = reef
    w = World(folder, 3, terrain=terrain)
    a, b, f, s = w.animals, w.brain, w.features, w.school
    g = next(g for g in f.head_of if len(b.groups[g]) < 20)
    k, h, j = b.groups[g], f.head_of[g][0], w.cast.slots("reef_shark")[0]
    i, react = int(k[0]), s.react.copy()
    a.active[j], a.v[j] = True, 0.65
    f.watch()                                                # a shark that only cruises by: they don't start until it is close
    assert np.allclose(s.react[k], features.CRUISING * react[k]) and np.allclose(np.delete(s.react, f.owners), np.delete(react, f.owners))
    s.hunter[:], s.close[:], w.t = j, 1.5, 1000.0
    a.yaw[j], a.pitch[j], f.wary[g] = 0.0, 0.0, 1.0
    top, near = f.c.top[h] + [0, 0.15, 0], react[i]
    a.base[j] = top + [0, 1.1 * near, 0]                     # a little too far off for this colony to mind
    assert not f._passes_by(i) and np.isinf(s.bolt_at).all()
    a.base[j] = top - [0, 3.0, 0]                            # there is rock between them
    f.wary[g] = 9.0
    assert not f._passes_by(i)
    a.base[j], f.wary[g] = top + [0, 0.9 * near, 0], 1.0
    assert f._passes_by(i) and np.isfinite(s.bolt_at[k]).all() and np.isinf(np.delete(s.bolt_at, k)).all()
    assert not f._passes_by(i)                               # it has seen this one off; not again for a while
    a.v[j] = 2.0                                             # a charge
    f.watch()
    assert np.allclose(s.react, react)


def test_nobody_is_given_a_place_in_an_anemone(reef, monkeypatch):
    folder, terrain = reef
    c = Colonies.load(folder)
    k = c.of("staghorn", "bushy", "massive", "table")[::3]
    n = len(k)
    made = SimpleNamespace(n=n, foot=c.at[k], up=c.up[k], R=np.full(n, 0.25), nearest=lambda p: -1)
    monkeypatch.setattr(sim.settled.Anemones, "load", classmethod(lambda cls, *a: made))
    w = World(folder, 3, terrain=terrain)
    f = w.features
    assert f.nooks and f.meals and f.beds
    places = [*(w.brain.places[g] for g in f.nooks), *f.nooks.values(), *(m["mouth"] for m in f.meals.values()), *f.beds.values()]
    assert not f._stung(np.vstack(places), 0.0).any()
    assert all((~t).any() for t in w.brain.taken.values())    # a cloud without a free place stops the world
