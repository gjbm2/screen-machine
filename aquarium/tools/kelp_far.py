"""The kelp forest's far part: the pale wall of plants behind the ones that move one by one, and the canopy that lies along the surface and shades the floor.
Cheap on purpose: a handful of whole-plant meshes, set down some hundred and fifty times. Where they stand is worked out here from the few numbers in
aquarium/scene/kelp.json (`set.far`), only where one of the two TVs can see them; `kelp_look.py` draws them; the engine gets the meshes and the list of places.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_far export          # meshes and kelp-far.json into <workspace>/assets/kelp/

A plant is a column of seven to nine fronds from its foot (y 0) to the surface, each a ribbon hung with drooping blades; a blade is a pointed sheet of a few
sections, with its place in the strap's map. The canopy is the same fronds laid out flat along the surface, down the tide.
"""
from __future__ import annotations

import json
import math
import sys

import numpy as np

from aquarium.service.world import base
from aquarium.service.world import kelp as KW
from aquarium.tools import kelp_plant as P
from aquarium.tools import kelp_plant_skin as S

THICK = 1.5                                                       # sheets, to light: many of the far blades lie double
KINDS_, LEVELS = 5, ((16.0, 1.0), (99.0, 2.1))                    # different plants; nearer than, and how much coarser


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def leaves(root, way, long, wide, droop, rng, sections=4):
    """Many blades at once: from `root` along `way`, bending down (or up, where droop is under 0) as they go. -> P, F, uv, along (0..1)."""
    n, m = len(root), sections + 1
    s = np.linspace(0, 1, m)
    d = way[:, None] + (droop * [0, -1.0, 0])[:, None] * (s ** 1.3)[None, :, None] + rng.normal(0, .10, (n, 1, 3)) * s[None, :, None]
    d = _unit(d)
    mid = root[:, None] + np.concatenate([np.zeros((n, 1, 3)), np.cumsum((d[:, 1:] + d[:, :-1]) / 2, 1)], 1) * (long / sections)[:, None, None]
    side = _unit(np.cross(d, [0, 1.0, 0]) + 1e-6)
    twist = (rng.uniform(-1.3, 1.3, (n, 1)) + rng.uniform(-1.4, 1.4, (n, 1)) * s)[..., None]
    side = side * np.cos(twist) + np.cross(d, side) * np.sin(twist)
    shape = np.interp(s, [0, .08, .33, .7, .9, 1], [.10, .55, 1.0, .74, .38, .03])
    half = .5 * wide[:, None] * shape
    ruffle = rng.normal(0, .16, (n, m, 1)) * wide[:, None, None]
    face = np.cross(side, d)
    Q = np.stack([mid - side * half[..., None] + face * ruffle, mid + side * half[..., None] - face * ruffle], 2)
    j = np.arange(n * m * 2).reshape(n, m, 2)
    a, b, c, e = j[:, :-1, 0].ravel(), j[:, :-1, 1].ravel(), j[:, 1:, 1].ravel(), j[:, 1:, 0].ravel()
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)])
    uv = np.stack([np.broadcast_to(.5 + np.array([-.42, .42]) * 1.0, (n, m, 2)) * 1.0, np.broadcast_to(s[None, :, None], (n, m, 2))], -1)
    return Q.reshape(-1, 3), F, uv.reshape(-1, 2), np.broadcast_to(s[None, :, None], (n, m, 2)).ravel()


def ribbon(line, wide):
    """A frond's stem as two crossed strips."""
    t = _unit(np.gradient(line, axis=0))
    a = _unit(np.cross(t, [.3, .1, 1.0]))
    out, F, n = [], [], 0
    for w in (a, np.cross(t, a)):
        out.append(np.stack([line - w * wide / 2, line + w * wide / 2], 1).reshape(-1, 3))
        i = np.arange(len(line) - 1) * 2 + n
        F.append(np.concatenate([np.stack([i, i + 1, i + 3], 1), np.stack([i, i + 3, i + 2], 1)]))
        n += 2 * len(line)
    return np.concatenate(out), np.concatenate(F)


def plant(kind: int, tall: float, coarse=1.0):
    """One far plant, its foot at the origin. -> P, F, uv, tint, where (0 its heart .. 1 its outside), leaf (1 a blade, 0 a stem)."""
    rng = np.random.default_rng(700 + kind)
    fronds, Ps, Fs, us, ts, wh, lf, n = 7 + kind % 3, [], [], [], [], [], [], 0

    def put(Q, F, uv, tint, where, leaf):
        nonlocal n
        Ps.append(Q), Fs.append(F + n), us.append(uv), ts.append(np.broadcast_to(tint, (len(Q),)).copy()), wh.append(np.broadcast_to(where, (len(Q),)).copy()), lf.append(np.full(len(Q), float(leaf)))
        n += len(Q)
    lean, bow = rng.normal(0, .10, 2), rng.normal(0, .22, (2, 2))
    for f in range(fronds):
        a, r = 2 * np.pi * (f + rng.uniform(-.3, .3)) / fronds, rng.uniform(.10, .30)
        high = tall * (rng.uniform(.55, .95) if f % 3 == 2 else rng.uniform(.97, 1.0))
        s = np.linspace(0, 1, 15)
        y = s * high
        q = y / tall
        ph = rng.uniform(0, 6.28, 4)
        x = lean[0] * q * tall * .4 + bow[0, 0] * np.sin(2.2 * q + 1) + bow[1, 0] * np.sin(5 * q) * .4 + r * np.minimum(1, q * 5) ** .7 * np.cos(a + 1.6 * q) + .05 * np.sin(6 * q * 3 + ph[0])
        z = lean[1] * q * tall * .4 + bow[0, 1] * np.sin(2.2 * q + 2) + bow[1, 1] * np.sin(5 * q) * .4 + r * np.minimum(1, q * 5) ** .7 * np.sin(a + 1.6 * q) + .05 * np.sin(6 * q * 3 + ph[1])
        line = np.stack([x, y, z], 1)
        Q, F = ribbon(line, .020 * coarse)
        put(Q, F, np.zeros((len(Q), 2)), .55, .2, 0)
        m = int(high / (.125 * coarse))
        t = np.sort((np.arange(m) + rng.uniform(0, .8, m)) / m)
        t = t[t > rng.uniform(.04, .14)]
        root = np.stack([np.interp(t * high, y, line[:, k]) for k in range(3)], 1)
        out = a + rng.normal(0, 1.0, len(t)) + np.pi * (np.arange(len(t)) % 2) * .8
        way = _unit(np.stack([np.cos(out), rng.uniform(-.35, .55, len(t)), np.sin(out)], 1))
        big = np.interp(t, [0, .1, .4, .9, 1], [.6, .85, 1.0, .85, .45]) * rng.uniform(.7, 1.2, len(t))
        Q, F, uv, along = leaves(root, way, (.36 * big * coarse ** .35), .095 * big * coarse ** .75, rng.uniform(.6, 2.4, len(t))[:, None], rng, 4 if coarse < 1.5 else 3)
        per = len(Q) // len(t)
        put(Q, F, uv, np.repeat(rng.uniform(.75, 1.25, len(t)), per), np.clip(.15 + .85 * along, 0, 1), 1)
    return np.concatenate(Ps), np.concatenate(Fs), np.concatenate(us), np.concatenate(ts), np.concatenate(wh), np.concatenate(lf)


def canopy(kind: int):
    """A raft of fronds lying along the surface (y 0 is the surface, the raft just under it), about 3.4 m down the tide by 1.6 m."""
    rng = np.random.default_rng(900 + kind)
    Ps, Fs, us, ts, n = [], [], [], [], 0
    for f in range(11):
        s = np.linspace(0, 1, 12)
        x0, z0, long = rng.uniform(-1.4, .2), rng.normal(0, .42), rng.uniform(1.4, 2.8)
        line = np.stack([x0 + s * long, -.05 - .30 * (1 - s) ** 3 - .05 * rng.uniform(0, 1, 12), z0 + .22 * np.sin(3 * s + rng.uniform(0, 6)) + rng.normal(0, .1) * s], 1)
        Q, F = ribbon(line, .016)
        Ps.append(Q), Fs.append(F + n), us.append(np.zeros((len(Q), 2))), ts.append(np.full(len(Q), .6))
        n += len(Q)
        t = np.sort(rng.uniform(.03, 1, int(long / .085)))
        root = np.stack([np.interp(t, s, line[:, k]) for k in range(3)], 1)
        side = np.where(np.arange(len(t)) % 2, 1.0, -1.0)
        way = _unit(np.stack([rng.uniform(.2, 1.1, len(t)), rng.uniform(-.55, .02, len(t)), side * rng.uniform(.3, 1.0, len(t))], 1))
        big = rng.uniform(.7, 1.2, len(t))
        Q, F, uv, _ = leaves(root, way, .46 * big, .12 * big, rng.uniform(-.25, .5, len(t))[:, None], rng)
        Ps.append(Q), Fs.append(F + n), us.append(uv), ts.append(np.repeat(rng.uniform(.75, 1.25, len(t)), len(Q) // len(t)))
        n += len(Q)
    Q = np.concatenate(Ps)
    Q[:, 1] = np.minimum(Q[:, 1], -.02)
    return Q, np.concatenate(Fs), np.concatenate(us), np.concatenate(ts)


def stands(scene=None) -> dict:
    """Where each stands: {"plants": rows of x, foot y, z, turn, kind, height; "rafts": rows of x, z, turn, kind}. Only what a TV can see."""
    from aquarium.service.panes import panes
    sc = scene or KW.load()
    geo, u = KW.geometry(sc), sc["set"]["far"]
    rng = np.random.default_rng(u["seed"])
    ps = list(panes(scale=1.0, eye_back=sc["eye"]["back"], eye_drop=sc["eye"]["drop"]).values())

    def seen(x, z, room):
        ok = np.zeros(len(x), bool)
        for p in ps:
            e = np.asarray(p["eye"], float)
            q = e[0] + (x - e[0]) * e[2] / (e[2] - z)                                      # where the glass is crossed
            m = room * e[2] / (e[2] - z)
            a, b = p["ll"][0], p["lr"][0]
            ok |= (q > min(a, b) - m) & (q < max(a, b) + m)
        return ok

    def scatter(z0, z1, per_m2, apart, taken, room):
        far = max(abs(z0), abs(z1))
        wide = 3.0 * (far + 2.5) / 2.5
        n = int(per_m2 * 2 * wide * (z1 - z0) * 3)
        x, z = rng.uniform(-wide, wide, n), rng.uniform(z0, z1, n)
        ok = seen(x, z, room)
        got = []
        want = int(per_m2 * 2 * wide * (z1 - z0) * ok.mean())
        clump = P.fbm(np.stack([x / 3.2, 0 * x, z / 3.2], 1), u["seed"], 2)                 # they stand in companies, with lanes of light between
        for i in np.flatnonzero(ok & (clump > np.quantile(clump[ok], u["lanes"]))):
            q = np.array([x[i], z[i]])
            if all(np.hypot(*(q - t[:2])) > apart * t[2] for t in taken):
                got.append(q), taken.append((*q, 1.0))
                if len(got) >= want:
                    break
        return np.array(got).reshape(-1, 2)
    near = [(c[0], c[1], 1.4) for c in geo["cols"]]
    at = scatter(-u["behind_m"][1], -u["behind_m"][0], u["per_m2"], u["apart_m"], near, .8)
    foot = KW.sea_floor(geo, at[:, 0], at[:, 1])
    plants = np.column_stack([at[:, 0], foot, at[:, 1], rng.uniform(0, 2 * np.pi, len(at)), rng.integers(0, KINDS_, len(at)), geo["top"] - .05 - foot])
    r = u["raft"]
    at = scatter(-r["behind_m"][1], -r["behind_m"][0], r["per_m2"], r["apart_m"], [], 1.6)
    a, b, d = r["open"]
    at = at[~((at[:, 0] > a) & (at[:, 0] < b) & (at[:, 1] > -d))]
    way = math.atan2(-sc["water"]["tide"][1], sc["water"]["tide"][0])
    rafts = np.column_stack([at[:, 0], at[:, 1], way + rng.normal(0, .35, len(at)), rng.integers(0, 3, len(at))])
    return {"plants": plants, "rafts": rafts}


def _turned(Q, a):
    c, s = np.cos(a), np.sin(a)
    return np.stack([c * Q[:, 0] + s * Q[:, 2], Q[:, 1], c * Q[:, 2] - s * Q[:, 0]], 1)


GREEN = np.array([.26, .165, .050])                               # a far blade's own colour, linear


def into(out: "P.Mesh", scene=None, plants=True, rafts=(0.0, 99.0)) -> None:
    """The far forest into a kelp_plant.Mesh, for kelp_look. rafts: those that lie so many metres behind the glass."""
    sc = scene or KW.load()
    st = stands(sc)
    made = {}
    if plants:
        for x, y, z, turn, k, tall in st["plants"]:
            coarse = next(c for d, c in LEVELS if -z < d)
            if (k, coarse, tall > 4) not in made:
                made[k, coarse, tall > 4] = plant(int(k), TALL[tall > 4], coarse)
            Q, F, uv, tint, where, leaf = made[k, coarse, tall > 4]
            col = np.where(leaf[:, None] > .5, GREEN * tint[:, None] * (.75 + .35 * where[:, None]), [.10, .065, .022])
            out.add(_turned(Q * [1, tall / TALL[tall > 4], 1], turn) + [x, y, z], F, col, np.where(leaf > .5, THICK, 3.0), P.TIP, uv)
    if rafts:
        top = sc["water"]["surface"]
        for x, z, turn, k in st["rafts"][(-st["rafts"][:, 1] >= rafts[0]) & (-st["rafts"][:, 1] < rafts[1])]:
            if ("raft", k) not in made:
                made["raft", k] = canopy(int(k))
            Q, F, uv, tint = made["raft", k]
            out.add(_turned(Q, turn) + [x, top, z], F, GREEN * tint[:, None], THICK, P.TIP, uv)


TALL = {True: 6.5, False: 3.0}                                    # a plant of the bed, and one of the ledge


def export() -> dict:
    from aquarium.tools import scene_glb as G
    out, rows = G.folder("kelp"), []

    def put(name, Q, F, uv, col, foot, high, leaf, what):
        uv0 = np.stack([uv[:, 0] / S.KINDS, uv[:, 1]], 1)
        uv1 = np.stack([np.clip((Q[:, 1] - foot) / high, 0, 1), leaf], 1)
        G.glb(out / f"{name}.glb", name, Q, F, G.smooth(Q, F), [uv0, uv1], np.concatenate([np.clip(col, 0, 1), np.ones((len(Q), 1))], 1))
        c = G.check(out / f"{name}.glb")
        rows.append({"file": f"{name}.glb", "what": what, "size_m": [round(float(b - a), 3) for a, b in zip(c["min"], c["max"])], "points": c["points"], "triangles": c["faces"]})
    for k in range(KINDS_):
        for tall in (True, False):
            for lv, (_, coarse) in enumerate(LEVELS):
                Q, F, uv, tint, where, leaf = plant(k, TALL[tall], coarse)
                put(f"SM_KelpFar_{'Bed' if tall else 'Ledge'}_{'ABCDE'[k]}_L{lv}", Q, F, uv, np.stack([tint / 1.5, where, leaf], 1), 0.0, TALL[tall], leaf, f"a whole far plant {TALL[tall]} m high, its foot at the origin")
    for k in range(3):
        Q, F, uv, tint = canopy(k)
        put(f"SM_KelpRaft_{'ABC'[k]}", Q, F, uv, np.stack([tint / 1.5, 0 * tint + 1, 0 * tint + 1], 1), -.6, .6, np.ones(len(Q)), "fronds lying along the surface; y 0 is the surface, x down the tide")
    st = stands()
    doc = {"made_by": "aquarium/tools/kelp_far.py export", "meshes": rows,
           "vertex_data": "UV0: a blade's place in the strap's part of the blade maps (T_KelpBlade_*); a stem's is 0, 0. UV1: x the share of the plant's height (its share of the water's travel is set.column.sway "
                          "of kelp.json at that height), y 1 on a blade, 0 on a stem. Colour (linear): red its tint / 1.5, green 0 at the plant's heart .. 1 at its outside, blue as UV1 y. The blade's own rule for light "
                          "through it (kelp-shapes.json) applies, thickness %.1f sheets." % THICK,
           "levels": "L0 nearer than %.0f m, L1 beyond" % LEVELS[0][0],
           "plants": {"columns": ["x", "foot y", "z", "turn (rad, about up)", "kind A..E", "height, m: scale y by it over the mesh's"], "rows": np.round(st["plants"], 3).tolist()},
           "rafts": {"columns": ["x", "z (at the surface)", "turn", "kind A..C"], "rows": np.round(st["rafts"], 3).tolist()}}
    (out / "kelp-far.json").write_text(json.dumps(doc))
    for r in rows:
        print(f"{r['file']:32s} {r['triangles']:6d} triangles {r['size_m']}")
    print(len(st["plants"]), "plants,", len(st["rafts"]), "rafts")
    return doc


if __name__ == "__main__":
    if sys.argv[1:] == ["export"]:
        export()
    else:
        raise SystemExit(__doc__)
