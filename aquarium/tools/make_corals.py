"""The reef life no scan covers, modelled: sea fans, soft tree corals, leather corals, goniopora, anemones, feather stars,
sponges and a giant clam. Hard corals come from scans (assets_scans.py). Also gathers both into corals/index.json.

Metres, base at y = 0, up +Y. Vertex colour: R sway 0 at the base to 1 at the tip, G growing tip or rim (pale), B 1 open to 0
deep inside, A 1. Colours are true surface colours: living tissue is dark, and the water takes the red out, not the albedo.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.make_corals [fan_1 ...] [--index]
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import replace

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

from aquarium.tools import noise as N
from aquarium.tools.assets_gltf import image, linear_to_srgb, write_glb
from aquarium.tools.assets_surface import Part, Skin, bake, frame, mesh, pack, unit
from aquarium.tools.common import assets

step = N.smoothstep
SIZE = 1024                     # the branching kinds' texture


def mixed(a, b, k):
    return np.asarray(a) * (1 - np.asarray(k)[..., None]) + np.asarray(b) * np.asarray(k)[..., None]


# ---------------------------------------------------------------------------------------------- branching things

class Build:
    """Triangles with UVs in one of two columns of the texture: 0 is stem (left half), 1 is polyp or tip (right half)."""

    def __init__(self):
        self.v, self.f, self.n, self.uv, self.c, self.count = [], [], [], [], [], 0

    def add(self, v, f, n, uv, sway, grow, open_, column=0):
        self.v.append(v); self.n.append(n); self.f.append(np.asarray(f) + self.count)
        self.uv.append(np.stack([0.5 * column + 0.01 + 0.48 * np.clip(uv[:, 0], 0, 1), uv[:, 1]], -1))
        self.c.append(np.stack([np.broadcast_to(np.asarray(a, float), len(v)) for a in (sway, grow, open_, 1.0)], -1))
        self.count += len(v)

    def tube(self, path, radius, sway, grow=0.0, open_=1.0, ring=6, column=0, turns=6.0, cap=True, wraps=1):
        path, radius = np.asarray(path, float), np.broadcast_to(np.asarray(radius, float), len(path)).copy()
        k = len(path)
        sway, grow, open_ = (np.broadcast_to(np.asarray(a, float), k) for a in (sway, grow, open_))
        t = unit(np.gradient(path, axis=0))
        if cap:                                                     # a rounded end
            path = np.concatenate([path, path[-1:] + t[-1:] * radius[-1] * 0.7, path[-1:] + t[-1:] * radius[-1]])
            radius = np.concatenate([radius, radius[-1:] * 0.7, radius[-1:] * 0.05])
            t = np.concatenate([t, t[-1:], t[-1:]])
            sway, grow, open_ = (np.concatenate([a, a[-1:], a[-1:]]) for a in (sway, grow, open_))
            k += 2
        a = np.array([0, 0, 1.0]) if abs(t[0, 2]) < 0.9 else np.array([1.0, 0, 0])
        b = np.empty_like(path)
        for i in range(k):                                          # carry the frame along without twist
            a = a - t[i] * (a @ t[i])
            a = a / max(np.linalg.norm(a), 1e-9)
            b[i] = a
        c = np.cross(t, b)
        w = np.linspace(0, 2 * math.pi, ring + 1)
        d = np.cos(w)[None, :, None] * b[:, None] + np.sin(w)[None, :, None] * c[:, None]
        P = path[:, None] + d * radius[:, None, None]
        n = d.copy()
        if cap:
            n[-1] = t[-1]; n[-2] = unit(d[-2] + t[-2])
        along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]) * turns
        uv = np.stack(np.broadcast_arrays(np.abs((np.linspace(0, wraps, ring + 1) + 1) % 2 - 1)[None, :], along[:, None]), -1)
        i = np.arange(k * (ring + 1)).reshape(k, ring + 1)
        p, q, r, s = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
        rep = lambda x: np.repeat(x, ring + 1)
        self.add(P.reshape(-1, 3), np.concatenate([np.stack([p, q, r], -1), np.stack([p, r, s], -1)]), n.reshape(-1, 3), uv.reshape(-1, 2),
                 rep(sway), rep(grow), rep(open_), column)

    def many(self, shape, at, axes, scale, sway, grow, open_, column=1):
        """Copies of one small shape (verts, faces, normals, uv; +y is its axis), each turned to an axis."""
        v, f, n, uv = shape
        for p, ax, s, w, g, o in zip(at, axes, *(np.broadcast_to(np.asarray(a, float), len(at)) for a in (scale, sway, grow, open_))):
            x = unit(np.cross(ax, [0.31, 0.2, 0.93]))
            R = np.stack([x, ax, np.cross(x, ax)])
            self.add(v @ R * s + p, f, n @ R, uv, w, g, o, column)

    def write(self, name, kind, maps, source="modelled (aquarium/tools/make_corals.py)"):
        v, f, n, uv, c = (np.concatenate(a) for a in (self.v, self.f, self.n, self.uv, self.c))
        return finish(name, kind, v, f, n, uv, c, maps, source)


def finish(name, kind, v, f, n, uv, c, maps, source="modelled (aquarium/tools/make_corals.py)"):
    v = v - [0, max(v[:, 1].min(), -0.02 * np.ptp(v[:, 1])), 0]
    path = assets() / "corals" / f"{name}.glb"
    write_glb(path, name, v, f, n, uv, c, base=maps[0], normal=maps[1], orm=maps[2])
    info = {"file": f"corals/{name}.glb", "kind": kind, "radius_m": round(float(np.hypot(v[:, 0], v[:, 2]).max()), 4),
            "height_m": round(float(v[:, 1].max()), 4), "faces": int(len(f)), "source": source, "licence": "own work",
            "soft": kind in SOFT, "texture": maps[0].size[0]}
    print(f"  {name:15s} {len(f):6d} faces  r {info['radius_m']:.2f} h {info['height_m']:.2f}  {path.stat().st_size / 1e6:.1f} MB", flush=True)
    return info


def ball(rings=3, ring=6):
    """A small bud: (verts, faces, normals, uv), unit radius about the origin."""
    a, b = np.meshgrid(np.linspace(0, 2 * math.pi, ring + 1), np.linspace(0, math.pi, rings + 1))
    v = np.stack([np.sin(b) * np.cos(a), -np.cos(b), np.sin(b) * np.sin(a)], -1).reshape(-1, 3)
    i = np.arange(len(v)).reshape(rings + 1, ring + 1)
    p, q, r, s = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    f = np.concatenate([np.stack([p, r, q], -1), np.stack([p, s, r], -1)])
    f = f[np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1) > 1e-9]
    return v, f, v.copy(), np.stack([a.ravel() / 6.2832, b.ravel() / math.pi], -1)


def stem_maps(stem, tip, dots=26, relief=1.0, ground=None):
    """Two columns: the stem's skin with small open polyps on it, and the tips'."""
    y, x = np.mgrid[0:SIZE, 0:SIZE] / SIZE
    f1, pick = N.cells(x * dots, y * dots, 3, 0.7)
    # wrap downwards: the last cells copy the first
    wrap = step(1.0, 0.94, y)
    f0, _ = N.cells(x * dots, (y - 1) * dots, 3, 0.7)
    f1 = f1 * wrap + f0 * (1 - wrap)
    cup = np.exp(-(f1 / 0.21) ** 2)                                 # a small raised polyp in each cell
    grain = N.fbm(np.stack([x * 24, y * 24, 0 * x], -1), 3, 8)
    left = x < 0.5
    base = np.where(left[..., None], stem, tip) * (1 + 0.22 * grain + 0.12 * (pick - 0.5))[..., None]
    base = mixed(base, np.where(left[..., None], np.asarray(ground if ground is not None else tip), np.asarray(tip) * 1.35), cup * np.where(left, 0.55, 0.25))
    h = relief_map(0.6 * cup + 0.3 * grain, relief)
    orm = np.stack([1 - 0.25 * cup, 0.66 + 0.1 * grain, 0 * x], -1)
    return image(linear_to_srgb(base)), h, image(orm)


def relief_map(h, strength):
    gy, gx = np.gradient(h)
    n = np.stack([-gx * 14 * strength, gy * 14 * strength, np.ones_like(h)], -1)
    return image(unit(n) * 0.5 + 0.5)


def fan(name, seed, width, height, stem, tip, thick=1.0):
    """A sea fan: branches grow in one plane towards free water (space colonisation), stouter towards the foot."""
    rng = np.random.default_rng(seed)
    p = rng.uniform(-1, 1, (16000, 2))
    lobes = 1 - 0.16 * np.abs(np.sin(2.5 * np.arctan2(p[:, 0], p[:, 1]) + seed)) - 0.08 * np.sin(5 * p[:, 0] + seed)
    p = p[np.hypot(p[:, 0], p[:, 1]) < lobes]
    goal = np.stack([p[:, 0] * width, height * (0.55 + 0.47 * p[:, 1])], -1)
    goal = goal[goal[:, 1] > 0.10 * height + 0.4 * np.abs(goal[:, 0]) ** 1.4][:8000]
    seg, near = height / 130, height / 92
    nodes, parent, live = [np.array([0.0, seg * i]) for i in range(9)], [max(i - 1, 0) for i in range(9)], np.ones(len(goal), bool)
    for _ in range(400):
        tree = cKDTree(np.array(nodes))
        d, j = tree.query(goal[live], distance_upper_bound=height * 0.42)
        ok = np.isfinite(d)
        if not ok.any():
            break
        pull = {}
        for g, k in zip(goal[live][ok], j[ok]):
            pull.setdefault(int(k), []).append(unit(g - nodes[k]))
        new = 0
        for k, dirs in pull.items():
            step_ = nodes[k] + seg * unit(np.mean(dirs, 0) + rng.normal(0, 0.16, 2))
            if tree.query(step_)[0] > 0.45 * seg:
                nodes.append(step_); parent.append(k); new += 1
        live &= cKDTree(np.array(nodes)).query(goal)[0] > near
        if not new:
            break
    nodes, parent = np.array(nodes), np.array(parent)
    load = np.ones(len(nodes))
    for i in range(len(nodes) - 1, 0, -1):
        load[parent[i]] += load[i]
    r = thick * height * (0.0017 + 0.00046 * load ** 0.42)
    y = np.clip(nodes[:, 1] / height, 0, 1.1)
    bulge = lambda q: 0.05 * height * np.sin(q[:, 0] / width * 2.2 + seed) * (q[:, 1] / height) + 0.012 * height * N.perlin(np.stack([q[:, 0] * 9, q[:, 1] * 9, 0 * q[:, 0]], -1) / height * 0.6, seed)
    P = np.stack([nodes[:, 0], nodes[:, 1], bulge(nodes)], -1)
    b = Build()
    kids = [[] for _ in nodes]
    for i in range(1, len(nodes)):
        kids[parent[i]].append(i)
    todo = [(0, None)]
    while todo:                                                     # one tube along each branch's stoutest line
        i, before = todo.pop()
        line = [i] if before is None else [before, i]
        while kids[i]:
            order = sorted(kids[i], key=lambda k: -load[k])
            todo += [(k, i) for k in order[1:]]
            i = order[0]
            line.append(i)
        if len(line) > 1:
            q = np.array(line)
            rad = r[q].copy()
            rad[0] = min(rad[0], rad[1] * 1.15)
            b.tube(P[q], rad, 0.9 * y[q] ** 1.4, grow=step(6, 1, load[q]) * 0.7, open_=0.55 + 0.45 * step(400, 8, load[q]), ring=4 if rad.max() < 0.004 * height else 8, turns=14, column=0)
    return b.write(name, "fan", stem_maps(stem, tip, dots=30, ground=np.asarray(tip) * 1.6))


def soft_tree(name, seed, height, stem, bud, branches=15):
    """Dendronephthya: a pale watery trunk, bundles of bright polyps at the twigs' ends."""
    rng = np.random.default_rng(seed)
    b, shape = Build(), ball()

    def branch(p, d, length, rad, depth, base):
        n = 7
        t = np.linspace(0, 1, n)[:, None]
        bend = unit(np.cross(d, rng.normal(0, 1, 3))) * length * rng.uniform(-0.16, 0.16)
        path = p + d * length * t + bend * np.sin(t * math.pi) + np.array([0, 0.10 * length, 0]) * t * t
        sway = np.clip(path[:, 1] / height, 0, 1) ** 1.2 * 0.9 + 0.1 * t[:, 0] * (depth < 2)
        b.tube(path, rad * (1 - 0.38 * t[:, 0]), sway, open_=0.45 + 0.4 * t[:, 0], ring=(5, 7, 12)[depth], turns=9)
        if depth == 0:
            k = rng.integers(17, 25)
            u = unit(rng.normal(0, 1, (k, 3)) + 0.55 * d)
            size = height * 0.0185 * rng.uniform(0.8, 1.25)
            b.many(shape, path[-1] - d * size * rng.uniform(0, 3.2, k)[:, None] + u * size * 1.6, u, size * rng.uniform(0.7, 1.1, k), np.minimum(sway[-1] + 0.08, 1), rng.uniform(0.1, 0.5, k), 0.62 + 0.38 * step(-0.4, 0.7, u @ d))
            return
        for k in range({2: branches, 1: 9}[depth]):
            at = (0.22 if depth == 2 else 0.12) + 0.80 * (k + rng.uniform(0, 1)) / {2: branches, 1: 9}[depth]
            q = path[min(int(at * n), n - 1)]
            turn = 2.4 * k + base
            x = unit(np.cross(d, [0.2, 0.1, 0.97])); z = np.cross(d, x)
            out = math.cos(turn) * x + math.sin(turn) * z
            at = min(at, 1.0)
            lean = rng.uniform(0.75, 1.15) * (1.35 - 0.75 * at)
            branch(q, unit(d * math.cos(lean) + out * math.sin(lean)), length * (rng.uniform(0.50, 0.66) if depth == 2 else rng.uniform(0.30, 0.46)), rad * (0.36 if depth == 2 else 0.42), depth - 1, turn)

    branch(np.zeros(3), unit(np.array([rng.normal(0, .12), 1, rng.normal(0, .12)])), height * 0.62, height * 0.095, 2, seed)
    return b.write(name, "softtree", stem_maps(stem, bud, dots=34, relief=0.8, ground=np.asarray(stem) * 1.25))


def finger_leather(name, seed, radius, colour, count=26):
    """Sinularia, Lobophytum: a low foot crowded with blunt fleshy fingers."""
    rng = np.random.default_rng(seed)
    b = Build()
    t = np.linspace(0, 1, 10)
    b.tube(np.stack([0 * t, radius * .34 * np.sin(t * 1.5708), 0 * t], -1), radius * .92 * np.cos(t * 1.52) ** .7, 0.1 * t, open_=.3, ring=32, turns=7, cap=False, wraps=8)
    for k in range(count):
        r, a = radius * 0.72 * math.sqrt((k + 0.5) / count), k * 2.39996 + rng.normal(0, .15)
        foot = np.array([r * math.cos(a), radius * (.22 - .22 * (r / radius) ** 2), r * math.sin(a)])
        d = unit(np.array([foot[0] / radius * 0.8, 1, foot[2] / radius * 0.8]) + rng.normal(0, .12, 3))
        for j in range(rng.integers(1, 4)):
            L = radius * rng.uniform(0.62, 1.0) * (1.05 - 0.45 * r / radius)
            t = np.linspace(0, 1, 10)[:, None]
            side = unit(np.cross(d, rng.normal(0, 1, 3)))
            path = foot + d * L * t + side * L * (0.05 + 0.24 * j) * t ** 1.5
            rad = radius * rng.uniform(0.085, 0.12) * (1.25 - 0.45 * t[:, 0] + 0.10 * np.sin(t[:, 0] * 9 + k))
            b.tube(path, rad, t[:, 0] ** 1.3, grow=0.55 * step(.75, 1, t[:, 0]), open_=0.22 + 0.78 * step(0.05, 0.75, t[:, 0]), ring=12, turns=7)
    return b.write(name, "leather", stem_maps(colour, np.asarray(colour) * 1.3, dots=44, relief=0.9, ground=np.asarray(colour) * 1.7))


def anemone(name, seed, radius, tentacle, tip, count=820):
    """Heteractis: a disc carpeted with blunt tentacles, swollen and paler at the ends."""
    rng = np.random.default_rng(seed)
    b = Build()
    t = np.linspace(0, 1, 9)
    prof = np.stack([radius * np.array([.30, .32, .38, .50, .62, .66, .60, .35, .02]), 0 * t, radius * np.array([0, .04, .10, .16, .22, .27, .30, .29, .28])], -1)
    b.tube(np.stack([0 * t, prof[:, 2], 0 * t], -1) + 1e-6 * np.arange(9)[:, None], prof[:, 0], 0.15 * t, open_=0.35 + 0.1 * t, ring=30, turns=6, cap=False, wraps=6)
    for k in range(count):
        s = math.sqrt((k + 0.5) / count)
        a = k * 2.39996
        out = np.array([math.cos(a), 0, math.sin(a)])
        foot = out * radius * 0.64 * s + [0, radius * (0.30 - 0.06 * s * s), 0]
        d = unit(np.array([0, 1.15 - 0.95 * s * s, 0]) + out * (0.25 + 0.95 * s) + rng.normal(0, .16, 3))
        L = radius * rng.uniform(0.56, 0.86)
        u = np.linspace(0, 1, 7)[:, None]
        path = foot + d * L * u + np.array([0, -1, 0]) * L * 0.42 * s * u ** 2 + unit(np.cross(d, rng.normal(0, 1, 3))) * L * 0.17 * np.sin(u * 3)
        rad = radius * 0.031 * (1.0 - 0.28 * u[:, 0] + 0.42 * np.exp(-((u[:, 0] - .97) / .10) ** 2))
        b.tube(path, rad, 0.15 + 0.85 * u[:, 0], grow=step(.70, .92, u[:, 0]), open_=0.18 + 0.82 * step(0, .65, u[:, 0]), ring=6, turns=5, column=0)
        b.uv[-1][:, 0] = np.where(np.repeat(np.r_[u[:, 0], 1, 1], 7) > .80, b.uv[-1][:, 0] + 0.5, b.uv[-1][:, 0])
    return b.write(name, "anemone", stem_maps(tentacle, tip, dots=12, relief=0.10, ground=np.asarray(tentacle) * 1.15))


def feather_star(name, seed, radius, arm, pinnule, count=26):
    rng = np.random.default_rng(seed)
    b = Build()
    for k in range(7):                                                      # the feet it grips with
        a = k * 6.2832 / 7
        u = np.linspace(0, 1, 5)[:, None]
        out = np.array([math.cos(a), 0, math.sin(a)])
        b.tube([0, radius * .10, 0] + out * radius * .16 * u + [0, -1, 0] * u ** 2 * radius * .11, radius * .008, 0, open_=.4, ring=4)
    for k in range(count):
        a = k * 2.39996 + rng.normal(0, .08)
        out = np.array([math.cos(a), 0, math.sin(a)])
        lift = rng.uniform(0.35, 1.15)
        n = 26
        u = np.linspace(0, 1, n)[:, None]
        L = radius * rng.uniform(0.95, 1.2)
        ang = lift * (0.35 + 0.65 * (1 - u)) + 0.9 * u ** 3                         # up, out, and curling in at the end
        d = out * np.cos(ang) + np.array([0, 1.0, 0]) * np.sin(ang)
        path = np.array([0, radius * .10, 0]) + np.cumsum(d * L / n, 0) + np.cross(out, [0, 1, 0]) * L * .08 * np.sin(u * 4 + k)
        b.tube(path, radius * .011 * (1 - .75 * u[:, 0]), .1 + .9 * u[:, 0] ** 1.2, open_=.35 + .65 * step(0, .4, u[:, 0]), ring=5, turns=30)
        t = unit(np.gradient(path, axis=0))
        side = unit(np.cross(t, out + [0, .3, 0]))
        for sgn in (-1, 1):
            q = np.linspace(.06, .985, 58)
            i = q * (n - 1)
            j = np.minimum(i.astype(int), n - 2)
            fr = (i - j)[:, None]
            root, tt, ss = (x[j] * (1 - fr) + x[j + 1] * fr for x in (path, t, side))
            size = radius * .175 * np.sin(np.clip(q * 1.05, 0, 1) * math.pi) ** .55 * (1 - .35 * q)
            tipv = root + (unit(sgn * ss * .88 + tt * .62) + np.cross(tt, ss) * .22) * size[:, None]
            w = tt * radius * .0085
            v = np.stack([root - w, root + w, tipv], 1).reshape(-1, 3)
            normal = np.repeat(unit(np.cross(tt, ss)), 3, 0)
            sway = np.repeat(.1 + .9 * q ** 1.2, 3)
            b.add(v, np.arange(len(v)).reshape(-1, 3), normal, np.tile([[.2, 0], [.8, 0], [.5, 1.0]], (len(q), 1)) * [1, .9], sway, np.tile([0, 0, .8], len(q)), np.tile([.6, .6, 1], len(q)), 1)
    return b.write(name, "featherstar", stem_maps(arm, pinnule, dots=40, relief=0.5))


def flower(petals):
    """An open polyp of unit radius facing +y: a small disc ringed with tentacles, seen from both sides."""
    a = np.repeat(np.arange(petals) * 6.2832 / petals, 3) + np.tile([-.24, .24, 0], petals) * 12 / petals
    r = np.tile([.20, .20, 1.0], petals)
    v = np.stack([r * np.cos(a), np.tile([0, 0, .26], petals), r * np.sin(a)], -1)
    disc = np.arange(8) * 6.2832 / 8
    v = np.concatenate([v, [[0, .12, 0]], np.stack([.26 * np.cos(disc), 0 * disc + .02, .26 * np.sin(disc)], -1)])
    c = petals * 3
    f = np.concatenate([np.arange(c).reshape(-1, 3), [[c, c + 1 + (i + 1) % 8, c + 1 + i] for i in range(8)]])
    n = np.tile([0, 1.0, 0], (len(v), 1))
    uv = np.concatenate([np.tile([[.1, .1], [.3, .1], [.2, .9]], (petals, 1)), np.tile([[.7, .5]], (9, 1))])
    under = unit(v * [1, 0, 1] + [0, .02, 0])                       # tentacles pass light: lit from the side below, not black
    return np.concatenate([v, v - [0, .015, 0]]), np.concatenate([f, f[:, ::-1] + len(v)]), np.concatenate([n, under]), np.concatenate([uv, uv])


def goniopora(name, seed, radius, stalk, face, count=640):
    """A low dome hidden under long polyps, each a stalk with a daisy of tentacles."""
    rng = np.random.default_rng(seed)
    b = Build()
    t = np.linspace(0, 1, 9)
    b.tube(np.stack([0 * t, radius * (.55 * np.sin(t * 1.5708) - .14), 0 * t], -1), radius * .62 * np.cos(t * 1.55), 0, open_=.12, ring=24, cap=False, wraps=6)
    shape = flower(12)
    for k in range(count):
        s = math.sqrt((k + .5) / count)
        g = k * 2.39996
        d = unit(np.array([s * math.cos(g) * 1.05, math.sqrt(max(1.05 - s * s, .02)), s * math.sin(g) * 1.05]) + rng.normal(0, .07, 3))
        foot = d * radius * [.60, .54, .60] - [0, .14 * radius, 0]
        L = radius * rng.uniform(.24, .40)
        u = np.linspace(0, 1, 5)[:, None]
        path = foot + d * L * u + unit(np.cross(d, rng.normal(0, 1, 3))) * L * .12 * np.sin(u * 2.5) + np.array([0, .10, 0]) * L * u * u
        b.tube(path, radius * .0145 * (1 - .2 * u[:, 0]), .1 + .8 * u[:, 0], open_=.18 + .6 * u[:, 0], ring=5, turns=8, cap=False)
        ax = unit(path[-1] - path[-2])
        b.many(shape, path[-1:], [ax], radius * rng.uniform(.074, .096), .95, .35, 1.0)
    return b.write(name, "goniopora", stem_maps(stalk, face, dots=16, relief=0.25))


# ---------------------------------------------------------------------------------------------- closed surfaces

def surfaces(name, kind, parts, size=1024):
    pack(parts, size, size)
    maps = bake(parts, size, size)
    m = mesh(parts, size, size)
    return finish(name, kind, m["verts"], m["faces"], m["normals"], m["uv"], m["colours"], maps)


def polar(u, v):
    a = u * 2 * math.pi
    return np.cos(a), np.sin(a), a


def facing(p: Part, outward) -> Part:
    """Run u the other way if the surface faces the wrong side; `outward(points)` is roughly where it should face."""
    u, v = np.meshgrid(np.linspace(.2, .8, 9), np.array([.4]))
    P, _, _, n = frame(p, u, v)
    if np.sum(n * outward(P)) > 0:
        return p
    return replace(p, surf=lambda u, v: p.surf(1 - u, v), paint=lambda u, v, P: p.paint(1 - u, v, P), mask=lambda u, v: p.mask(1 - u, v))


def toadstool(name, seed, radius, colour):
    """Sarcophyton: a stout stalk under a folded cap, its top furred with polyps."""
    folds = 3 + seed % 2

    def lift(rr, a):
        return radius * (0.10 * rr ** 2 * np.sin(folds * a + seed) + 0.045 * rr ** 4 * np.sin((2 * folds + 1) * a + 2) + .10 * rr ** 2 - .16 * rr ** 6)

    def cap(u, v):
        c, s, a = polar(u, v)
        rr = np.sin(np.minimum(v, 1) * math.pi / 2)
        far = radius * rr * (1 + .06 * np.sin(3 * a + seed))
        return np.stack([far * c, .62 * radius + lift(rr, a), far * s], -1)

    def under(u, v):
        c, s, a = polar(u, v)
        rr = np.where(v < .5, 1 - 1.30 * v, .35)
        foot = step(0, 1, (v - .5) * 2)
        far = radius * np.where(v < .5, rr, .35 + .12 * foot ** 3) * (1 + .06 * np.sin(3 * a + seed) * (1 - foot))
        y = .62 * radius + lift(np.maximum(rr, .36), a) - radius * .085 * np.sin(np.clip(v * 2, 0, 1) * math.pi) - (.60 * radius) * foot
        return np.stack([far * c, y * (1 - foot) + (.02 * radius) * foot, far * s], -1)

    def paint_cap(u, v, P):
        cell = radius * .036
        f1, pick = N.cells(P[..., 0] / cell, P[..., 2] / cell, seed, .75)
        tuft = np.exp(-(f1 / .24) ** 2)
        soft = N.fbm(P / radius * 3, 3, seed)
        col = np.asarray(colour) * (1 + .18 * soft)[..., None] * (.80 + .20 * (1 - tuft))[..., None]
        col = mixed(col, np.asarray(colour) * 1.75, tuft * (.65 + .35 * pick))
        return Skin(col, rough=.7, height=radius * .010 * tuft, occlusion=.7 + .3 * tuft)

    def paint_under(u, v, P):
        ribs = N.fbm(np.stack([u * 40, v * 3, 0 * u], -1), 2, seed)
        return Skin(np.asarray(colour) * (.9 + .25 * ribs)[..., None], rough=.65, height=radius * .004 * ribs, occlusion=.6 + 0 * u)

    parts = [Part("cap", cap, paint_cap, (110, 34), (2 * radius, 2 * radius * .5), mask=lambda u, v: (.35 + .65 * v ** 2, .8 * step(.93, 1, v), .72 + .28 * step(.1, .5, v))),
             Part("under", under, paint_under, (72, 20), (2 * radius, radius * .5), mask=lambda u, v: ((1 - v) ** 2, .6 * step(.05, 0, v), .30 + .35 * (1 - v)))]
    sides = [facing(p, lambda P, up=up: np.array([0, up, 0])) for p, up in zip(parts, (1, -1))]
    pack(sides, SIZE, SIZE)
    maps, m = bake(sides, SIZE, SIZE), mesh(sides, SIZE, SIZE)
    rng = np.random.default_rng(seed)                               # the polyps that stand up from the cap
    k, polyp = 1100, flower(8)
    u, v = rng.uniform(0, 1, k), np.arcsin(np.sqrt(rng.uniform(.004, .97, k))) * 2 / math.pi
    P = sides[0].surf(u, v)
    d = unit(np.array([0, 1.0, 0]) + rng.normal(0, .22, (k, 3)))
    b = Build()
    b.many(polyp, P + d * radius * rng.uniform(.018, .040, k)[:, None], d, radius * rng.uniform(.026, .038, k), .9, .8, 1.0)
    for p, q in zip(P, d):
        b.tube(np.stack([p - q * radius * .01, p + q * radius * .03]), radius * .006, [.5, .9], open_=[.6, .9], ring=4, cap=False)
    x, y, pw, ph = sides[0].rect
    crop = np.s_[int(y) + 4:int(y + ph) - 4, int(x) + 4:int(x + pw) - 4]
    pale, flat = np.asarray(maps[0], float)[crop].sum(-1), np.asarray(maps[1], float)[crop][..., 2] > 250
    ty, tx = np.nonzero(flat & (pale > np.percentile(pale[flat], 80)))                  # they wear the cap's palest flat texels
    pick = rng.integers(0, len(ty), k)
    at = np.stack([tx[pick] + int(x) + 4.5, ty[pick] + int(y) + 4.5], -1) / SIZE
    verts, faces, normals, uv, colours = (np.concatenate(a) for a in (b.v, b.f, b.n, b.uv, b.c))
    each = np.concatenate([np.repeat(np.arange(k), len(polyp[0])), np.repeat(np.arange(k), 10)])
    return finish(name, "leather", np.concatenate([m["verts"], verts]), np.concatenate([m["faces"], faces + len(m["verts"])]), np.concatenate([m["normals"], normals]),
                  np.concatenate([m["uv"], at[each] + (uv - .5) * 1.5 / SIZE]), np.concatenate([m["colours"], colours]), maps)


def barrel(name, seed, radius, height, colour, ridges=17):
    """Xestospongia: a ribbed barrel, open and dark inside."""
    def profile(v):
        """Up the outside (0 to .6), over the lip, and down inside."""
        out = np.clip(v / .62, 0, 1)
        far = .52 + .48 * np.sin(out * 1.9) ** .8
        inn = np.clip((v - .68) / .32, 0, 1)
        lip = np.clip((v - .62) / .06, 0, 1)
        r = np.where(v < .62, far, (far - .15 * lip) * (1 - .55 * inn ** 2))
        y = np.where(v < .62, out, 1 + .02 * np.sin(lip * math.pi) - .62 * inn)
        return r, y

    def surf(u, v):
        c, s, a = polar(u, v)
        r, y = profile(v)
        q = np.stack([c * 2, y * 2, s * 2], -1)
        rib = np.abs(np.sin(a * ridges / 2 + 1.1 * N.fbm(q, 2, seed))) ** .7
        lump = 1 + .10 * N.fbm(q * .8, 2, seed + 1) + (.13 * rib - .06) * step(.0, .15, y) * (v < .66)
        return np.stack([radius * r * lump * c, height * y * (1 + .05 * np.sin(2 * a + seed)), radius * r * lump * s], -1)

    def paint(u, v, P):
        p = P / radius
        f = N.fbm(p * 7, 4, seed)
        f1, _ = N.worley(p * 15, seed)
        pits = 1 - step(.12, .4, f1)
        col = np.asarray(colour) * (1 + .35 * f)[..., None] * (1 - .5 * pits)[..., None]
        inside_ = step(.68, .80, v)
        return Skin(col * (1 - .75 * inside_)[..., None], rough=.85, height=radius * (.018 * f - .012 * pits), occlusion=(1 - .4 * pits) * (1 - .7 * inside_))

    p = facing(Part("barrel", surf, paint, (150, 70), (2 * radius * 2.2, height * 1.9), mask=lambda u, v: (0.0, .7 * np.exp(-((v - .645) / .025) ** 2), np.where(v < .66, .45 + .55 * step(0, .3, v), 1 - .9 * step(.66, .85, v)))), lambda P: P * [1, 0, 1])
    return surfaces(name, "sponge", [p])


def clam(name, seed, half, mantle, accent):
    """Tridacna, hinge down, gaping: two fluted valves with the fleshy mantle spilling over their edges."""
    wave = lambda s: np.cos(s * math.pi * 5)                                       # five folds along the lips, which interlock
    span = lambda s: np.sin(np.clip((s + 1) / 2, 0, 1) * math.pi) ** .55

    def valve(u, v):
        s = 2 * u - 1                                                             # along the shell; v from the hinge to the lip
        grow = v ** .8
        z = half * s * (.35 + .65 * grow)
        y = half * 1.02 * grow * (.35 + .65 * span(s)) + .10 * half * wave(s) * grow ** 3 * span(s)
        x = half * (.10 + .46 * np.sin(v * 1.9) * span(s)) + .085 * half * wave(s) * grow ** 2 * span(s)
        return np.stack([-x, y, z], -1)

    def paint_valve(u, v, P):
        rings = v * 17
        k = rings - np.floor(rings)
        scute = step(.55, .98, k) * step(.15, .4, v) * (.5 + .5 * wave(2 * u - 1))
        f = N.fbm(P / half * 9, 3, seed)
        col = mixed(np.broadcast_to([.36, .31, .24], u.shape + (3,)), [.16, .13, .07], step(-.1, .5, f + .25 * (1 - v)))
        col = mixed(col, [.19, .085, .085], step(.25, .5, N.fbm(P / half * 4, 2, seed + 2)) * .7)
        return Skin(col, rough=.85, height=half * (.045 * scute * k + .012 * f), occlusion=.5 + .5 * v)

    def flesh(u, v):
        s = 2 * u - 1                                                             # v from the slit out over the lip
        lip = valve(u, np.full_like(v, .985))
        out = lip + np.stack([-.05 * half + 0 * u, .035 * half + 0 * u, 0 * u], -1)
        x = out[..., 0] * np.clip(v * 1.10, .035, 1.10)
        ripple = .035 * half * np.sin(s * 34 + 5 * v) * step(.3, 1, v) * span(s)
        y = out[..., 1] - .16 * half * (1 - v) ** 2 * span(s) + .05 * half * np.sin(v * math.pi) + ripple - .07 * half * step(.86, 1, v)
        return np.stack([x, y, out[..., 2]], -1)

    def paint_flesh(u, v, P):
        s = 2 * u - 1
        q = np.stack([s * 14, v * 5, 0 * u], -1)
        w = N.fbm(q, 3, seed)
        f1, pick = N.cells(s * 34, v * 9, seed, .8)
        col = mixed(np.broadcast_to(mantle, u.shape + (3,)), np.asarray(mantle) * .35, step(-.05, .35, w))
        col = mixed(col, accent, (1 - step(.14, .30, f1)) * (.35 + .65 * pick) * step(.12, .4, v))
        col = mixed(col, accent, step(.90, .955, v) * .8)
        col = mixed(col, [.004, .005, .006], 1 - step(.03, .09, v))
        return Skin(col, rough=.42, height=half * .010 * w, occlusion=.3 + .7 * step(0, .3, v))

    parts = [Part("valve", valve, paint_valve, (90, 34), (2.4 * half, 1.5 * half), mask=lambda u, v: (0., 0., .4 + .6 * v), mirror=True),
             Part("mantle", flesh, paint_flesh, (110, 16), (2.4 * half, .7 * half), mask=lambda u, v: (.25 * v, .3 * step(.9, 1, v), .25 + .75 * step(0, .35, v)), mirror=True)]
    parts = [facing(p, lambda P, w=want: np.array(w)) for p, want in zip(parts, ([-1, 0, 0], [0, 1, 0]))]
    return surfaces(name, "clam", parts)


SOFT = {"fan", "softtree", "leather", "goniopora", "anemone", "featherstar"}
KIT = {
    "fan_1": lambda n: fan(n, 3, .42, .80, (.20, .06, .09), (.33, .13, .16)),
    "fan_2": lambda n: fan(n, 8, .36, .62, (.22, .085, .045), (.40, .20, .10)),
    "fan_3": lambda n: fan(n, 14, .50, .95, (.16, .055, .085), (.30, .16, .20), thick=1.15),
    "softtree_1": lambda n: soft_tree(n, 5, .24, (.42, .27, .26), (.42, .055, .085)),
    "softtree_2": lambda n: soft_tree(n, 9, .18, (.40, .30, .32), (.36, .07, .24), branches=13),
    "softtree_3": lambda n: soft_tree(n, 21, .30, (.44, .33, .24), (.50, .15, .045), branches=17),
    "leather_1": lambda n: toadstool(n, 2, .20, (.24, .19, .11)),
    "leather_2": lambda n: toadstool(n, 7, .26, (.21, .165, .085)),
    "leather_3": lambda n: finger_leather(n, 4, .18, (.22, .18, .095)),
    "leather_4": lambda n: finger_leather(n, 12, .24, (.17, .16, .085), count=40),
    "goniopora_1": lambda n: goniopora(n, 3, .17, (.10, .085, .035), (.15, .14, .06)),
    "goniopora_2": lambda n: goniopora(n, 11, .13, (.09, .08, .05), (.19, .13, .14), count=520),
    "goniopora_3": lambda n: goniopora(n, 19, .22, (.09, .095, .035), (.13, .17, .06), count=820),
    "anemone_1": lambda n: anemone(n, 6, .20, (.20, .15, .08), (.40, .30, .17)),
    "anemone_2": lambda n: anemone(n, 13, .16, (.13, .14, .06), (.30, .17, .25), count=420),
    "anemone_3": lambda n: anemone(n, 22, .14, (.17, .12, .055), (.30, .30, .16), count=380),
    "featherstar_1": lambda n: feather_star(n, 2, .10, (.03, .022, .016), (.30, .19, .025)),
    "featherstar_2": lambda n: feather_star(n, 5, .085, (.05, .012, .012), (.13, .02, .022), count=32),
    "featherstar_3": lambda n: feather_star(n, 9, .11, (.02, .02, .022), (.035, .04, .035), count=22),
    "sponge_1": lambda n: barrel(n, 4, .27, .52, (.15, .085, .055)),
    "sponge_2": lambda n: barrel(n, 10, .20, .30, (.17, .105, .075), ridges=13),
    "sponge_3": lambda n: barrel(n, 23, .10, .42, (.12, .075, .085), ridges=9),
    "clam_1": lambda n: clam(n, 3, .14, (.055, .095, .13), (.10, .42, .50)),
    "clam_2": lambda n: clam(n, 8, .11, (.13, .10, .045), (.34, .34, .12)),
    "clam_3": lambda n: clam(n, 15, .125, (.095, .055, .12), (.20, .30, .50)),
}


def gather() -> None:
    """corals/index.json from what each piece recorded about itself."""
    d = assets() / "corals"
    index = {p.stem: json.loads(p.read_text()) for p in sorted((d / "parts").glob("*.json"))}
    index = {k: v for k, v in index.items() if (assets() / v["file"]).exists()}
    tmp = d / "index.json.part"
    tmp.write_text(json.dumps(index, indent=1))
    tmp.replace(d / "index.json")
    print(f"index: {len(index)} shapes, {sum(v['faces'] for v in index.values()):,} faces")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--index", action="store_true", help="only gather the index")
    a = ap.parse_args()
    part = assets() / "corals" / "parts"
    part.mkdir(parents=True, exist_ok=True)
    if not a.index:
        for n in a.names or KIT:
            (part / f"{n}.json").write_text(json.dumps(KIT[n](n)))
    gather()


if __name__ == "__main__":
    main()
