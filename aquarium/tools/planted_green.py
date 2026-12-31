"""The planted view's living green, and the green tank's set (right TV): meshes read off aquarium/scene/planted.json, never moved here, so a fish steers clear of
exactly what is drawn. Run 5 (the keeper, 24 Dec, 22:00: "some living green, as in the film, so that it is not brown on brown"; the right tank's set was never made).

    from aquarium.tools import planted_green as G
    G.meshes("discus")           # {"anubias": Mesh}: the clumps on the discus tank's roots (its own balls "plant" in the scene file)
    G.meshes("green")            # {"bed", "carpet", "stones", "wood", "moss", "bushes", "stems", "fern"}: the green tank, in its own frame

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_green"
    $CPU count                   # triangles and sizes of each, and how far each clump keeps inside its solid

Frame: the tank's own (metres; origin the middle of the picture's bottom edge, x right, y up, z towards the viewer, inside z < 0), as planted_set.py.
Every mesh is a planted_set.Mesh. Its paint is planted_set.hlsl: Kind 0 wood, 2 bed, 3 a plant's leaves, 4 stone. For a plant:
  uv0  across the leaf (0..1) and along it from its stalk (0..1): the shader draws the midrib from it
  uv1  x its own number, y which plant (0 Anubias, 1 Java fern, 2 stems, 3 carpet, 4 moss, 5 bushes)
  colours r how young and pale (0 deep .. 1 fresh), g brown, algae or a red tip, b open to the light, a 1
A stone: uv0 the bed's tile at a stone's scale, colours r its own tone, g in a crevice, b open to the light. The bed: as planted_set's sand.

What each is, from the films (aquarium/handover/planted.md): Jungle River (pKf5hRhO_e8) has Anubias on the roots, bright green against the dark wood;
the green tank is Green Aqua's (go3vX6SM6a4): two mossy mounds of stone and wood, a pale path between, stems behind tall at both ends, a carpet to the glass.
Nothing here moves: a tank is not a kelp forest (planted.md, "What moves and what does not").
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

from aquarium.tools import noise as N
from aquarium.tools import planted_set as PS
from aquarium.tools.planted_set import Mesh

SCENE = Path(__file__).resolve().parents[1] / "scene" / "planted.json"           # the world's: only read here
DATA = json.loads(SCENE.read_text())
TANKS = {t["key"]: t for t in DATA["tanks"]}
WIDE, WATER = PS.WIDE, PS.WATER
ANUBIAS, FERN, STEM, CARPET, MOSS, BUSH = range(6)
step = N.smoothstep


def floor(key, x, z):
    """The bed's height: the world's own rule (service/world/planted.bed)."""
    from aquarium.service.world.planted import bed
    return bed(TANKS[key], x, z)


def on_path(x, z):
    """How far inside the green tank's sand path, below 1 inside: planted_sketch.Set.ground's rule."""
    t = TANKS["green"]
    px, over, half, less = t["floor"]["path"]
    k = np.clip(-np.asarray(z) / t["shell"]["depth"], 0, 1)
    return np.abs(np.asarray(x) - (px + over * k)) / np.maximum(half - less * k, 1e-3)


@lru_cache(None)
def set_for(key):
    """planted_set.py once more, for another tank: its wood is made by the same code from that tank's own limbs."""
    if key == "discus":
        return PS
    spec = importlib.util.spec_from_file_location(f"planted_set_{key}", PS.__file__)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    m.TANK, m.DEEP = TANKS[key], TANKS[key]["shell"]["depth"]
    m.floor = lambda x, z: floor(key, x, z)
    return m


# ------------------------------------------------------------------------------------------------------------------ leaves as small bent cards

class Cards:
    def __init__(self):
        self.P, self.F, self.U0, self.U1, self.C, self.n = [], [], [], [], [], 0

    def add(self, P, F, u0, u1, c):
        self.P.append(P), self.F.append(F + self.n), self.U0.append(u0), self.U1.append(u1), self.C.append(c)
        self.n += len(P)

    def mesh(self) -> Mesh:
        from aquarium.tools.scene_glb import smooth
        P, F = np.concatenate(self.P), np.concatenate(self.F)
        n = smooth(P, F)
        return Mesh(P, F, n, np.concatenate(self.U0), np.concatenate(self.U1), np.concatenate(self.C))


WIDTH = {                                                          # half width along a leaf, 0 at its stalk .. 1 its tip, as a share of its greatest
    "ovate": lambda s: (np.clip(s, 0, 1) ** .55 * np.clip(1 - s, 0, 1) ** .80) / .52,                         # Anubias: broad below the middle, a blunt point
    "lance": lambda s: np.sin(np.pi * np.clip(s, 0, 1) ** .85) ** .9 * (1 - .25 * s),                       # Java fern, a stem's leaf
    "round": lambda s: np.sin(np.pi * np.clip(s, 0, 1)) ** .7,                                            # the carpet's
}


def leaf(cards, at, along, up, long, wide, shape="ovate", droop=.25, fold=.18, twist=0.0, own=0.0, plant=0, young=.5, brown=0.0, open_=1.0, n=7):
    """One leaf from its stalk's end `at`, pointing `along`, its face towards `up` (both turned square to it here), bent down at the tip by `droop`
    (a share of its length), folded along its midrib by `fold`, twisted by `twist` radians over its length."""
    t = np.asarray(along, float)
    t /= np.linalg.norm(t)
    side = np.cross(up, t)
    if np.linalg.norm(side) < 1e-6:
        side = np.cross([0, 0, 1.0], t)
    side /= np.linalg.norm(side)
    nrm = np.cross(t, side)
    s = np.linspace(0, 1, n)
    a = np.array([-1.0, 0.0, 1.0])
    S, A = np.meshgrid(s, a, indexing="ij")
    w = WIDTH[shape](S) * wide / 2
    tw = twist * S
    sd, nd = side * np.cos(tw)[..., None] + nrm * np.sin(tw)[..., None], nrm * np.cos(tw)[..., None] - side * np.sin(tw)[..., None]
    mid = np.asarray(at) + t * (S * long)[..., None] - nrm * (droop * long * S ** 2)[..., None]
    P = (mid + sd * (A * w)[..., None] + nd * (np.abs(A) * w * fold)[..., None]).reshape(-1, 3)
    J = np.arange(n * 3).reshape(n, 3)
    p, q, r, v = J[:-1, :-1].ravel(), J[:-1, 1:].ravel(), J[1:, 1:].ravel(), J[1:, :-1].ravel()
    F = np.concatenate([np.stack([p, q, r], 1), np.stack([p, r, v], 1)])
    u0 = np.stack([(A.ravel() + 1) / 2, S.ravel()], 1)
    m = len(P)
    tip = S.ravel()
    c = np.stack([np.full(m, young), np.clip(brown * step(.55, 1.0, tip), 0, 1), np.full(m, open_), np.ones(m)], 1)
    cards.add(P, F, u0, np.tile([own, plant], (m, 1)), c)


def stalk(cards, a, b, wide, own, plant, young=.4, open_=1.0):
    """A thin flat stalk or stem from a to b, turned to face the viewer."""
    t = np.asarray(b, float) - a
    side = np.cross([0, 0, 1.0], t)
    if np.linalg.norm(side) < 1e-9:
        side = np.array([1.0, 0, 0])
    side = side / np.linalg.norm(side) * wide / 2
    P = np.array([a - side, a + side, b + side, b - side])
    cards.add(P, np.array([[0, 1, 2], [0, 2, 3]]), np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float), np.tile([own, plant], (4, 1)),
              np.tile([young, 0, open_, 1], (4, 1)))


def _open(key, P):
    """Light from above and the front, by depth and height: plants are not in one another's way enough to ask more of it at this size."""
    d = TANKS[key]["shell"]["depth"]
    return np.clip(.35 + .55 * np.clip(P[..., 1] / WATER, 0, 1) + .25 * np.clip(1 + P[..., 2] / d, 0, 1), 0, 1)


# ------------------------------------------------------------------------------------------------------------------ the plants

def anubias(cards, at, size, rng, key="discus", own=0.0):
    """A clump of Anubias on wood: a rhizome with fourteen to twenty-four leaves on stalks, held up and out towards the light, broad, dark and glossy; the newest paler.
    Each blade turns its face out and up, to the light and so mostly to the glass (run 5: with the faces level they were seen edge on, as spikes)."""
    n = int(rng.integers(14, 25))
    for k in range(n):
        az = rng.uniform(0, 2 * np.pi)
        el = math.radians(rng.uniform(20, 72))
        way = np.array([math.cos(az) * math.cos(el), math.sin(el), math.sin(az) * math.cos(el)])
        way[2] += .35                                              # it grows to the light, which comes in from the front as much as from above
        way /= np.linalg.norm(way)
        base = np.asarray(at) + rng.normal(0, .010 * size, 3) * (1, .3, 1)
        pet = rng.uniform(.020, .042) * size
        end = base + way * pet
        stalk(cards, base, end, .0028 * size, own + k * .01, ANUBIAS, .35, float(_open(key, end)))
        long = rng.uniform(.050, .085) * size
        blade = way + np.array([0, -.25, 0]) * rng.uniform(0, 1)
        face = way * np.array([1.0, 0, 1.0]) + np.array([0, .9, .55]) + rng.normal(0, .25, 3)        # out from the rhizome, up, and to the front
        young = float(np.clip(rng.beta(1.2, 4.0) + (.5 if k == n - 1 else 0), 0, 1))
        leaf(cards, end, blade, face, long, .52 * long, "ovate", droop=rng.uniform(.08, .28), fold=rng.uniform(.06, .20), twist=rng.normal(0, .25),
             own=own + k * .01, plant=ANUBIAS, young=young, brown=rng.uniform(0, .5) * (rng.uniform() < .35), open_=float(_open(key, end)))


def bush(cards, ball, rng, plant=BUSH, leaf_m=(.006, .011), per_m2=26000, key="green", own=0.0):
    """A dense clump of small leaves over an ellipsoid of the scene (a mound of stem plants, or moss on wood): leaves on the outer shell, pointing out and up."""
    c, h = np.asarray(ball["at"], float), np.asarray(ball["half"], float)
    yaw = math.radians(ball.get("yaw", 0.0))
    area = 4 * np.pi * ((h[0] * h[1]) ** 1.6 + (h[0] * h[2]) ** 1.6 + (h[1] * h[2]) ** 1.6) ** (1 / 1.6) / 3
    n = int(area * per_m2)
    u = rng.normal(size=(n, 3))
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    u = u[(u[:, 1] > -.35)]                                        # nothing grows on its underside, which lies on the bed or the wood
    lump = 1 + .10 * N.fbm(u * 3 + c * 9, 2, 171) + .06 * N.fbm(u * 9 + c * 5, 2, 173)
    depth = 1 - .18 * rng.uniform(size=len(u)) ** 2
    p = u * h * (lump * depth)[:, None]
    cs, sn = math.cos(yaw), math.sin(yaw)
    p = np.stack([p[:, 0] * cs + p[:, 2] * sn, p[:, 1], -p[:, 0] * sn + p[:, 2] * cs], 1) + c
    out = u / h
    out = np.stack([out[:, 0] * cs + out[:, 2] * sn, out[:, 1], -out[:, 0] * sn + out[:, 2] * cs], 1)
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    lit = _open(key, p) * (.55 + .45 * np.clip(out[:, 1] * .7 + out[:, 2] * .5 + .3, 0, 1))
    ground = floor(key, p[:, 0], p[:, 2])
    for k in range(len(p)):
        if p[k, 1] < ground[k] - .005:
            continue
        way = out[k] + rng.normal(0, .55, 3) + (0, .35, 0)
        long = rng.uniform(*leaf_m)
        leaf(cards, p[k], way, out[k] + (0, .5, 0), long, long * (.30 if plant == MOSS else .55), "lance" if plant == MOSS else "round", droop=.15, fold=.1,
             own=own + k * 1e-4, plant=plant, young=float(np.clip(.35 + .5 * (depth[k] - .82) / .18 + rng.normal(0, .15), 0, 1)), open_=float(lit[k]), n=3)


def coat(cards, m: Mesh, rng, up=.25, per_m2=110000, leaf_m=(.008, .015), cover=.65, key="green", own=0.0, young=(.35, .95), deep=.006):
    """Moss grown on a real mesh (the wood, the stones): on the faces that look up enough, in patches, a fluffy layer up to 7 mm thick, each frond out
    and up. Run 5, round 3: the Green Aqua film's wood and stones are mostly under bright moss; ours were bare stakes and pale boulders. Round 4: fronds of
    one to one and a half centimetres, several deep (at 6 mm and 34 000 a square metre they covered a quarter of the wood: a sprinkle, not moss)."""
    P, F = m.points, m.faces
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    cr = np.cross(b - a, c - a)
    area = .5 * np.linalg.norm(cr, axis=1)
    n = cr / np.maximum(2 * area, 1e-12)[:, None]
    n *= np.sign((n * m.normals[F].mean(1)).sum(1))[:, None]       # outward, as the mesh's own normals
    mid = (a + b + c) / 3
    patch = N.fbm(mid * 9 + own * 7, 3, 211) + .5 * N.fbm(mid * 31 + own * 3, 2, 213)
    w = area * (n[:, 1] > up) * (patch > np.quantile(patch, 1 - cover)) * np.clip((n[:, 1] - up) / .25, 0, 1)
    if w.sum() <= 0:
        return
    k = rng.choice(len(F), int(w.sum() * per_m2), p=w / w.sum())
    r = rng.uniform(size=(len(k), 2))
    r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r)
    p = a[k] + (b[k] - a[k]) * r[:, :1] + (c[k] - a[k]) * r[:, 1:] + n[k] * rng.uniform(0, deep, (len(k), 1)) ** 1.5 / deep ** .5
    lit = _open(key, p) * (.6 + .4 * np.clip(n[k, 1], 0, 1))
    for j in range(len(k)):
        out = n[k[j]]
        long = rng.uniform(*leaf_m)
        leaf(cards, p[j], out + rng.normal(0, .6, 3) + (0, .45, 0), out + (0, .5, 0), long, long * .45, "lance", droop=.2, fold=.1, twist=rng.normal(0, .4),
             own=own + j * 1e-5, plant=MOSS, young=float(rng.uniform(*young)), open_=float(lit[j]), n=3)


# The stands of stems, each one of these (the film's back has many kinds: fine Rotala with red tops, long-leaved Hygrophila, round Ludwigia, small Bacopa)
STEM_KINDS = ({"every": .007, "leaf": (.009, .015), "wide": .22, "shape": "lance", "red": 1.0, "young": .35, "many": (16, 24)},
              {"every": .017, "leaf": (.028, .042), "wide": .28, "shape": "lance", "red": 0.0, "young": .15, "many": (8, 12)},
              {"every": .012, "leaf": (.015, .022), "wide": .60, "shape": "round", "red": .6, "young": .25, "many": (10, 16)},
              {"every": .009, "leaf": (.009, .013), "wide": .75, "shape": "round", "red": 0.0, "young": .45, "many": (14, 20)})


def stem(cards, path, rng, plant=STEM, every=.011, leaf_m=(.016, .026), red=0.0, key="green", own=0.0, wide=.32, shape="lance", young_at=.25):
    """A stem plant along a line of points (floor first): a thin stem with a pair of narrow leaves at each node, each pair turned a quarter from the last;
    the top's leaves smaller and, in some kinds, reddish (Rotala)."""
    path = np.asarray(path, float)
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    gap = every * np.exp(rng.normal(0, .25, int(s[-1] / every * 2) + 4)) * np.linspace(1.0, .6, int(s[-1] / every * 2) + 4)    # uneven, closer to the top
    nodes = np.cumsum(gap) - gap[0] * rng.uniform(.5, 1.0)
    nodes = nodes[(nodes > 0) & (nodes < s[-1])]
    for a, b in zip(path[:-1], path[1:]):
        stalk(cards, a, b, .0018, own, plant, .3, float(_open(key, a)))
    turn = rng.uniform(0, np.pi)
    for k, q in enumerate(nodes):
        j = min(np.searchsorted(s, q) - 1, len(seg) - 1)
        f = (q - s[j]) / max(seg[j], 1e-9)
        p = path[j] + (path[j + 1] - path[j]) * f
        t = (path[j + 1] - path[j]) / max(seg[j], 1e-9)
        top = q / s[-1]
        side = np.cross(t, [math.cos(turn + k * 2.39996), 0, math.sin(turn + k * 2.39996)])        # each pair turned on from the last by the golden angle, not a ladder
        if np.linalg.norm(side) < 1e-6:
            continue
        side /= np.linalg.norm(side)
        long = rng.uniform(*leaf_m) * (1 - .45 * step(.80, 1.0, top))
        for sgn in (-1, 1):
            way = sgn * side * rng.uniform(.5, .9) + t * rng.uniform(.9, 1.5)                                         # held up along the stem
            leaf(cards, p, way, t + np.array([0, 0, .6]), long, long * wide, shape, droop=rng.uniform(.04, .16), fold=.2, twist=rng.normal(0, .3), own=own + k * 1e-3, plant=plant,
                 young=float(np.clip(young_at + .6 * top + rng.normal(0, .1), 0, 1)), brown=red * step(.7, .95, top), open_=float(_open(key, p)), n=4)


def frond(cards, path, wide, rng, key="green", own=0.0):
    """Java fern: one long leaf whose midrib is a limb of the scene, lanceolate, a little wavy at its edge, dark."""
    path = np.asarray(path, float)
    from scipy.interpolate import CubicSpline
    ch = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    sp = CubicSpline(ch, path) if len(path) > 2 else None
    s = np.linspace(0, ch[-1], 14)
    mid = sp(s) if sp else path[0] + (path[-1] - path[0]) * (s / ch[-1])[:, None]
    t = np.gradient(mid, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    face = np.array([0, .6, 1.0])
    side = np.cross(face, t)
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    nrm = np.cross(t, side)
    u = s / ch[-1]
    w = WIDTH["lance"](u) * wide / 2 * (1 + .12 * np.sin(u * 37 + own * 9))
    a = np.array([-1.0, 0, 1.0])
    P = (mid[:, None] + side[:, None] * (a[None] * w[:, None])[..., None] + nrm[:, None] * (np.abs(a)[None] * w[:, None] * .25)[..., None]).reshape(-1, 3)
    J = np.arange(len(s) * 3).reshape(len(s), 3)
    p, q, r, v = J[:-1, :-1].ravel(), J[:-1, 1:].ravel(), J[1:, 1:].ravel(), J[1:, :-1].ravel()
    m = len(P)
    U, A = np.meshgrid(u, a, indexing="ij")
    cards.add(P, np.concatenate([np.stack([p, q, r], 1), np.stack([p, r, v], 1)]), np.stack([(A.ravel() + 1) / 2, U.ravel()], 1), np.tile([own, FERN], (m, 1)),
              np.stack([np.full(m, .5), .4 * step(.8, 1, U.ravel()), _open(key, P), np.ones(m)], 1))


def carpet(cards, rng, cell=.0075, key="green"):
    """The carpet over the green tank's floor, but not on the path, under a stone or a mound: small round leaves on short stalks, two or three to a place."""
    t = TANKS[key]
    d = t["shell"]["depth"]
    xs, zs = np.arange(-WIDE / 2 + .004, WIDE / 2, cell), np.arange(-d + .004, -.002, cell)
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    X, Z = X.ravel() + rng.uniform(-.4, .4, X.size) * cell, Z.ravel() + rng.uniform(-.4, .4, Z.size) * cell
    keep = on_path(X, Z) > 1.0 + .25 * N.perlin(np.stack([X * 30, Z * 30, 0 * X], -1), 181)        # its edge is ragged where it grows over the path
    for b in t["set"]["balls"]:                                    # nor under what stands on the bed
        c, h = np.asarray(b["at"]), np.asarray(b["half"])
        if b["what"] in ("stone", "plant") and c[1] - h[1] < floor(key, c[0], c[2]) + .02:
            keep &= ((X - c[0]) / (h[0] * .92)) ** 2 + ((Z - c[2]) / (h[2] * .92)) ** 2 > 1
    X, Z = X[keep], Z[keep]
    Y = bed_height(key, X, Z) + .001                               # on the bed as drawn, with its relief (run 5: on its mean, half the carpet was under it)
    for k in range(len(X)):
        for _ in range(int(rng.integers(2, 4))):
            az = rng.uniform(0, 2 * np.pi)
            way = np.array([math.cos(az), rng.uniform(1.0, 2.2), math.sin(az)])             # a carpet stands up off the soil, a few millimetres deep
            long = rng.uniform(.0045, .0075)
            at = np.array([X[k], Y[k], Z[k]]) + rng.normal(0, .0015, 3) * (1, .4, 1)
            leaf(cards, at, way, np.array([0, .7, .7]) + rng.normal(0, .3, 3), long, long * .85, "round", droop=.05, fold=.12, own=k * 1e-4, plant=CARPET,
                 young=float(np.clip(.55 + rng.normal(0, .18), 0, 1)), open_=float(_open(key, at)), n=3)


def stones(rng, key="green") -> Mesh:
    """The scene's stones as stones: each ball cut by a few broad faces and pitted, the cuts sharp and the faces worn (seiryu stone, the Green Aqua film)."""
    from aquarium.tools.scene_glb import smooth
    base = _sphere(4)
    out = Cards()
    for i, b in enumerate(x for x in TANKS[key]["set"]["balls"] if x["what"] == "stone"):
        c, h = np.asarray(b["at"], float), np.asarray(b["half"], float)
        yaw = math.radians(b.get("yaw", 0.0))
        r = rng.normal(size=(13, 3))
        r /= np.linalg.norm(r, axis=1, keepdims=True)
        r[:, 1] = np.abs(r[:, 1]) * .5 + r[:, 1] * .5
        cut = rng.uniform(.58, .88, len(r))                       # run 5: .72 to .93 left them round as potatoes
        u = base[0]
        k = np.full(len(u), 1.18)
        for q, d in zip(r, cut):                                   # the nearest face of each point's ray
            dot = u @ q
            k = np.where(dot > 1e-3, np.minimum(k, d / np.maximum(dot, 1e-3)), k)
        k = np.minimum(k, 1.0 + .06 * N.fbm(u * 2.5 + i, 2, 191))
        k = k * (1 + .035 * N.fbm(u * 7 + i, 3, 193) - .02 * np.abs(N.fbm(u * 19 + i, 2, 197)))
        around = np.arctan2(u[:, 2], u[:, 0])                      # seiryu stone: weathered into upright ridges and grooves, sharp along their edges
        k = k * (1 - .09 * np.abs(np.sin(around * 5 + 2.5 * N.fbm(u * np.array([2.0, .6, 2.0]) + i, 2, 199) + i)) ** .6 * (1 - .6 * np.abs(u[:, 1])))
        p = u * k[:, None] * h
        cs, sn = math.cos(yaw), math.sin(yaw)
        p = np.stack([p[:, 0] * cs + p[:, 2] * sn, p[:, 1], -p[:, 0] * sn + p[:, 2] * cs], 1) + c
        crev = np.clip(-N.fbm(u * 19 + i, 2, 197) * 2.5, 0, 1)                    # pits and cracks
        tone = np.full(len(u), rng.uniform())
        uv = np.stack([u[:, 0] * h[0] + u[:, 1] * h[1], u[:, 2] * h[2] + u[:, 1] * h[1]], 1) / .15 * 2 + i * .37
        lit = _open(key, p) * np.clip(.6 + .4 * u[:, 1], 0, 1)
        out.add(p, base[1], uv, np.tile([i * .13 % 1, 0], (len(u), 1)), np.stack([tone, crev, lit, np.ones(len(u))], 1))
    P, F = np.concatenate(out.P), np.concatenate(out.F)
    return Mesh(P, F, smooth(P, F), np.concatenate(out.U0), np.concatenate(out.U1), np.concatenate(out.C))


@lru_cache(None)
def _sphere(level):
    """An icosphere: (unit points, faces), wound outwards."""
    t = (1 + 5 ** .5) / 2
    V = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8),
         (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    V = [np.array(v, float) / np.linalg.norm(v) for v in V]
    for _ in range(level):
        mid, G = {}, []

        def m(a, b):
            k = (min(a, b), max(a, b))
            if k not in mid:
                q = V[a] + V[b]
                V.append(q / np.linalg.norm(q))
                mid[k] = len(V) - 1
            return mid[k]
        for a, b, c in F:
            ab, bc, ca = m(a, b), m(b, c), m(c, a)
            G += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        F = G
    P, F = np.array(V), np.array(F)
    if (np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]) * P[F[:, 0]]).sum(1).mean() < 0:
        F = F[:, ::-1]
    return P, F


def bed(key="green", cell=.006) -> Mesh:
    """The green tank's bed: dark soil under the carpet, a pale sand path up the valley; its section against the glass."""
    from aquarium.tools.planted_skins import SAND_TILE
    d = TANKS[key]["shell"]["depth"]
    nx, nz = int(WIDE / cell) + 1, int(d / cell) + 1
    X, Z = np.meshgrid(np.linspace(-WIDE / 2, WIDE / 2, nx), -np.linspace(0, d, nz), indexing="ij")
    p = np.stack([X, Z, 0 * X], -1)
    y = floor(key, X, Z) + N.fbm(p * 8, 3, 201) * .006
    deep = 6
    down = np.linspace(0, 1, deep + 1)[1:][::-1]
    X = np.concatenate([np.repeat(X[:, :1], deep, 1), X], 1)
    Z = np.concatenate([np.zeros((nx, deep)) - .0006, Z - .0006 * (Z > -.0006)], 1)
    y = np.concatenate([y[:, :1] * (1 - down), y], 1)
    P = np.stack([X, y, Z], -1).reshape(-1, 3)
    J = np.arange(X.size).reshape(X.shape)
    a, b, c, e = J[:-1, :-1].ravel(), J[1:, :-1].ravel(), J[1:, 1:].ravel(), J[:-1, 1:].ravel()
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)])
    n = PS._normals(P, F)
    if n[:, 1].mean() < 0:
        F, n = F[:, ::-1], -n
    soil = np.clip(1.6 - on_path(X, Z) * 1.1, 0, 1).ravel()             # 1 on the path; under the carpet dark aqua soil (the shader's VC.a below 1)
    front = (np.arange(X.shape[1]) < deep)[None].repeat(nx, 0).ravel()
    sand = np.where(front, .25 + .5 * soil, soil)                       # the section against the glass: soil with sand among it
    uv = np.stack([X.ravel(), (Z + np.where(np.arange(X.shape[1]) < deep, y[:, deep:deep + 1] - y, 0)).ravel()], 1) / SAND_TILE      # the section mapped by height, not stretched
    return Mesh(P, F, n, uv, 0 * uv, np.stack([.15 * (1 - soil), .5 + .5 * N.fbm(P * 3, 2, 203), _open(key, P) * np.where(front, .8, 1), sand], 1))


def bed_height(key, X, Z):
    """The bed's top as bed() makes it, with its small relief: what lies on it lies here."""
    return floor(key, X, Z) + N.fbm(np.stack([X, Z, 0 * X], -1) * 8, 3, 201) * .006


# ------------------------------------------------------------------------------------------------------------------ the two tanks

def _clumps(key):
    return [b for b in TANKS[key]["set"]["balls"] if b["what"] == "plant"]


def make(key, name, seed=7) -> Mesh:
    rng = np.random.default_rng([seed, sum(map(ord, name))])
    t, cards = TANKS[key], Cards()
    if name == "anubias":
        for i, b in enumerate(_clumps(key) if key == "discus" else []):
            size = float(b["half"][0] / .07)
            anubias(cards, np.asarray(b["at"]) - (0, .45 * b["half"][1], 0), size, rng, key, own=i * .131 % 1)
    elif name == "stones":
        return stones(rng, key)
    elif name == "wood":
        return set_for(key).wood()
    elif name == "bed":
        return bed(key)
    elif name == "carpet":
        carpet(cards, rng, key=key)
    elif name in ("moss", "bushes"):
        for i, b in enumerate(_clumps(key)):
            tall = b["half"][1] > 1.8 * b["half"][0]
            on_wood = b["at"][1] > .45 and not tall
            if tall or on_wood != (name == "moss"):
                continue
            bush(cards, b, rng, MOSS if on_wood else BUSH, (.005, .009) if on_wood else (.006, .011), 38000 if on_wood else 30000, key, own=i * .131 % 1)
        if name == "moss" and key == "green":                     # run 5, round 3: the wood and the stones under moss, as in the film
            got = meshes(key, ("wood", "stones"))
            coat(cards, got["wood"], rng, up=-.10, cover=.88, key=key, own=.21, leaf_m=(.010, .018), deep=.011)     # run 6: thicker, down the sides (Green Aqua's wood is mostly under moss)
            coat(cards, got["stones"], rng, up=.30, cover=.60, key=key, own=.47)
    elif name == "stems":
        for i, b in enumerate(_clumps(key)):                     # the columns: a stand of stems each
            if b["half"][1] <= 1.8 * b["half"][0]:
                continue
            c, h = np.asarray(b["at"]), np.asarray(b["half"])
            kind = STEM_KINDS[i % len(STEM_KINDS)]               # engine stage: each stand its own plant and height (run 5's were one kind in even columns)
            tall = rng.uniform(.45, 1.0)
            for _ in range(int(rng.integers(*kind["many"]))):
                x, z = c[0] + rng.normal(0, .55) * h[0], c[2] + rng.normal(0, .55) * h[2]
                y0 = floor(key, x, z) - .005
                y1 = y0 + (c[1] + h[1] - y0) * tall * rng.uniform(.6, 1.0)
                bend = rng.normal(0, .03, 2)
                path = [(x, y0, z), (x + bend[0] * .5, (y0 + y1) / 2, z + bend[1] * .5), (x + bend[0], y1, z + bend[1])]
                stem(cards, path, rng, STEM, kind["every"], kind["leaf"], kind["red"], key, own=i * .131 % 1, wide=kind["wide"], shape=kind["shape"], young_at=kind["young"])
        for i, l in enumerate(x for x in t["set"]["limbs"] if x["what"] == "plant" and x["r"][0] < .01):      # the tall ones that reach the surface and lie along it
            stem(cards, l["at"], rng, STEM, .014, (.020, .032), 0.0, key, own=.5 + i * .07)
    elif name == "fern":
        for i, l in enumerate(x for x in t["set"]["limbs"] if x["what"] == "plant" and x["r"][0] >= .01):      # round 4: three narrow fronds about each of the
            at = np.asarray(l["at"], float)                                                                   # scene's (one 5.5 cm wide read as an agave)
            for k, turn in enumerate((0.0, -.35, .35)):
                q = at - at[0]
                c_, s_ = math.cos(turn), math.sin(turn)
                q = np.stack([q[:, 0] * c_ - q[:, 2] * s_, q[:, 1] * rng.uniform(.85, 1.05), q[:, 0] * s_ + q[:, 2] * c_], 1) * (1.0 if k == 0 else rng.uniform(.75, .95))
                frond(cards, at[0] + q, 1.3 * l["r"][0] * rng.uniform(.85, 1.1), rng, key, own=(i * 3 + k) * .17 % 1)
    if not cards.P:
        raise ValueError(f"nothing called {name} in the {key} tank")
    return cards.mesh()


def falling(seed=3) -> Mesh:
    """The leaf that falls (aquarium/service/world/planted_leaf.py): one litter leaf, one length long, fresh and tan. In the body's frame as the record has it:
    x across, y up off its face, z to its stalk (the chord the world steps runs to -z, the tip). Set_Leaf's colours and uv1 as the litter's."""
    rng = np.random.default_rng(seed)
    P, F, uv = PS._leaf("almond", 1.0, rng)
    P = np.stack([P[:, 2], P[:, 1] - P[:, 1].mean(), -P[:, 0]], 1)
    if PS._normals(P, F)[:, 1].mean() < 0:
        F = F[:, ::-1]
    n = PS._normals(P, F)
    return Mesh(P, F, n, uv, np.tile([.37, .05], (len(P), 1)), np.tile([.05, .5, 1.0, 0.0], (len(P), 1)))


NAMES = {"discus": ("anubias",), "green": ("bed", "carpet", "stones", "wood", "moss", "bushes", "stems", "fern")}
KIND = {"anubias": 3, "carpet": 3, "moss": 3, "bushes": 3, "stems": 3, "fern": 3, "stones": 4, "wood": 0, "bed": 2}


def meshes(key, names=None) -> dict:
    """{name: Mesh}, kept until this file, planted_set.py or the scene changes."""
    from aquarium.tools.scene_film import kept
    return {n: Mesh(**kept(f"planted_green_{key}_{n}", lambda n=n: vars(make(key, n)), __file__, PS.__file__, str(SCENE))) for n in (names or NAMES[key])}


def main() -> None:
    a = sys.argv[1:]
    if a[:1] != ["count"]:
        raise SystemExit(__doc__)
    for key in NAMES:
        for n, m in meshes(key).items():
            print(key, n, len(m.faces), "triangles;", (m.points.max(0) - m.points.min(0)).round(3).tolist(), flush=True)


if __name__ == "__main__":
    main()
