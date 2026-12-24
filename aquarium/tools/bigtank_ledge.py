"""The big tank's ledges (24 Dec, evening): the third set of rockwork, composed as an exhibit builder does. Two long broken ledges, one off each TV's outer
side, run back into the water and are met there by two higher ones that come in from the sides, so that the eye follows them into the gloom; the
middle is open sand. All from scans of real shores (Poly Haven, CC0, in assets/rocks): rows of leaning slabs lying in their own rubble
(coast_land_rocks_02 and _03) are the bases, and overhanging slabs on cracked bedrock (coast_rocks_05) are stacked on and against them.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_ledge                  # the boxes the animals keep out of, and the ways between them
    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_ledge OUT.png [MAP.png] # and what both TVs see (lamps, shadows, water), and a plan

The colour is the material's (M_BigTankLedge: bigtank_ground.hlsl). The vertices carry what the second set's do (bigtank_rock.py): r how open to the
light, g the scan's own light and dark, b how near the sand, a which rock.
"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import (binary_closing, binary_fill_holes, distance_transform_edt, gaussian_filter, label, map_coordinates, minimum_filter)

from aquarium.tools import bigtank_rock as R
from aquarium.tools import bigtank_tank as T

ROW, HEAP, SLAB, TOP, LUMP, STONES = "coast_land_rocks_02", "coast_land_rocks_03", "coast_rocks_05", "coast_rocks_05 slab", "boulder_01", ("rock_07", "rock_09")
# mesh, scan, the other way round (its z turned over), x (m, the viewer's right), z (into the water), turn (degrees; 90: its long side runs straight into the
# water), lean and roll (degrees), size (against life), how much taller than life, and how high the scan's own ground lies over the sand (m; below: sunk)
ROCKS: list[tuple] = [
    # off the left TV's outer side, and inwards as it goes back, so that its length shows: high at first, broken lower, a last slab
    ("a", ROW, False, -5.25, -8.60, 66, 0, 0, .84, 1.05, -.13),
    ("a", SLAB, False, -5.55, -7.35, 128, -7, 4, 1.00, 1.12, .02),
    ("a", TOP, True, -5.05, -8.15, 25, 11, -5, .80, .85, .70),
    ("a", SLAB, True, -4.75, -9.50, 60, 9, -3, .86, .95, .02),
    ("a", SLAB, False, -3.80, -11.05, 248, 9, 7, .70, .90, -.10),
    # behind it, from the left and in towards the middle: the highest
    ("b", HEAP, True, -5.22, -16.88, 28, 0, 0, .78, 1.25, -.12),
    ("b", SLAB, False, -6.62, -16.23, 20, 8, 0, 1.08, 1.25, .15),
    ("b", TOP, True, -6.52, -16.58, 62, -6, 5, .84, .95, 1.02),
    ("b", SLAB, True, -4.77, -17.08, 200, -9, 5, .95, 1.10, .10),
    ("b", SLAB, False, -3.42, -17.83, 100, 5, 0, .72, .95, -.05),
    # off the right TV's outer side: lower and longer
    ("c", HEAP, True, 5.55, -8.90, 112, 0, 0, .84, .90, -.12),
    ("c", SLAB, False, 5.75, -8.10, 250, 7, -4, .84, .85, -.04),
    ("c", TOP, False, 5.10, -9.35, 160, -8, 7, .66, .80, .40),
    ("c", SLAB, True, 4.65, -11.05, 118, -6, 0, .84, .85, -.05),
    # and behind it
    ("d", ROW, True, 5.30, -17.35, 146, 0, 0, .80, 1.15, -.12),
    ("d", SLAB, True, 6.50, -16.75, 300, 8, 0, 1.08, 1.15, .06),
    ("d", SLAB, False, 4.10, -18.05, 170, -6, 4, .85, 1.00, .00),
    # standing off by themselves in the open sand
    ("e", LUMP, False, -1.55, -9.70, 130, 0, 0, .34, .80, -.10),
    ("e", SLAB, False, 1.95, -14.70, 230, -5, 0, .50, .95, -.17),
    ("e", LUMP, True, 2.35, -8.70, 30, 0, 0, .26, .85, -.07),
]
LIE = .30                        # what stands lower than this over the sand has no box: no animal comes that near the sand
BOXES = 20


def ground(p):
    """The scan's own ground under each point: the lowest things within a metre, evened out. A shore slopes; the tank's floor does not."""
    step = .2
    at = np.floor((p[:, [0, 2]] - p[:, [0, 2]].min(0)) / step).astype(int) + 2
    low = np.full(at.max(0) + 3, np.inf)
    np.minimum.at(low, (at[:, 0], at[:, 1]), p[:, 1])
    near = distance_transform_edt(~np.isfinite(low), return_distances=False, return_indices=True)
    low = gaussian_filter(minimum_filter(low[tuple(near)], 9), 3)
    q = (p[:, [0, 2]] - p[:, [0, 2]].min(0)) / step + 1.5
    return map_coordinates(low, q.T, order=1, mode="nearest")


def rim(p):
    """How far inside the scan's outline each point lies, metres."""
    step = .06
    lo = p[:, [0, 2]].min(0)
    at = np.floor((p[:, [0, 2]] - lo) / step).astype(int) + 4
    full = np.zeros(at.max(0) + 5, bool)
    full[at[:, 0], at[:, 1]] = True
    far = distance_transform_edt(binary_fill_holes(binary_closing(full, iterations=3))) * step
    return map_coordinates(far, ((p[:, [0, 2]] - lo) / step + 3.5).T, order=1)


def coarser(p, f, tone):
    """bigtank_rock.coarser, with a cell that grows with the distance from the eye: about three of the picture's points everywhere."""
    away = np.maximum(1.5 - p[:, 2], 5.5)
    band = np.round(np.log(away) / .18).astype(np.int64)
    cell = .0014 * np.exp(band * .18)
    _, at, count = np.unique(np.column_stack([np.floor(p / cell[:, None]).astype(np.int64), band]), axis=0, return_inverse=True, return_counts=True)
    at = at.ravel()
    f = at[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    _, first = np.unique(np.sort(f, 1), axis=0, return_index=True)
    return np.stack([np.bincount(at, p[:, k]) / count for k in range(3)], 1), f[np.sort(first)], np.bincount(at, tone) / count


def turned(p, turn, lean, roll):
    a, b, c = np.radians([turn, lean, roll])
    p = p @ np.array([[1, 0, 0], [0, np.cos(b), np.sin(b)], [0, -np.sin(b), np.cos(b)]])
    p = p @ np.array([[np.cos(c), np.sin(c), 0], [-np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return p @ np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])


def used(p, f, tone, keep):
    f = f[keep[f].any(1)]
    who = np.unique(f)
    at = np.full(len(p), -1)
    at[who] = np.arange(len(who))
    return p[who], at[f], tone[who]


def part(p, f, tone, floor, mine):
    n = R.normals(p, f)
    top = p[:, 1] > np.quantile(p[:, 1], .7)
    if n[top, 1].mean() < 0:
        f, n = f[:, ::-1], -n
    o = R.open_to_light(p, n)
    return p, f, n, np.stack([o, np.clip(tone / 2, 0, 1), np.clip((p[:, 1] - floor) / .5, 0, 1), np.full(len(p), mine)], 1)


GX, GZ, STEP = np.arange(-16, 16, .06), np.arange(-26, 0, .06), .06


def feet(parts, floor):
    """Where rock stands in the sand (a map over GZ, GX), and how far every other place is from it."""
    foot = np.zeros((len(GZ), len(GX)), bool)
    for p in parts:
        p = p[(p[:, 1] > floor + .02) & (p[:, 1] < floor + .30)]
        foot[np.clip(np.round((p[:, 2] - GZ[0]) / STEP).astype(int), 0, len(GZ) - 1), np.clip(np.round((p[:, 0] - GX[0]) / STEP).astype(int), 0, len(GX) - 1)] = True
    inside = binary_fill_holes(binary_closing(foot, iterations=2))
    names, _ = label(inside)
    size = np.bincount(names.ravel())
    big = inside & (size[names] > 120)                         # half a square metre: what sand banks against
    return big, distance_transform_edt(~big) * STEP


def _cloud(seed, wide):
    q = gaussian_filter(np.random.default_rng(seed).standard_normal((len(GZ), len(GX))), wide)
    return q / q.std()


def _read(field, X, Z, mode="constant"):
    return map_coordinates(field, [(Z - GZ[0]) / STEP, (X - GX[0]) / STEP], order=1, mode=mode)


def banked(big, far):
    """The sand against the rock, metres to add: high in the lee and in the corners, next to nothing elsewhere, never the same line twice."""
    lee = gaussian_filter(big.astype(float), 9)
    corner = np.clip(lee - .30, 0, .5) * ~big
    lee = np.clip(np.roll(lee, 8, 1) - np.roll(lee, -8, 1), -1, 1)
    high = np.clip(.10 + .10 * lee + .06 * _cloud(3, 9) + .30 * corner, .01, .30)
    return gaussian_filter(np.where(big, .10, high * np.exp(-far / (.22 + 1.1 * high))), 1.5)


def gravel(big, far):
    """0..1: how thick the small stones lie: thick at the foot, thinning out over a metre or two, in tongues."""
    return np.clip(np.exp(-far / .55) * (.85 + .45 * _cloud(5, 10)) + .5 * np.exp(-far / 1.5) * np.clip(_cloud(7, 14) - .2, 0, 1), 0, 1) * (far < 4)


def boxes_of(parts, floor, most=BOXES):
    """At most `most` boxes that fit all that stands higher than LIE, wasting the least water: the box whose cut saves the most is cut next."""
    P = np.concatenate([p[p[:, 1] > floor + LIE] for _, p in parts])
    step = .10
    ix, iz = np.floor((P[:, 0] + 16) / step).astype(int), np.floor((P[:, 2] + 26) / step).astype(int)
    top = np.zeros((320, 260))
    np.maximum.at(top, (ix, iz), P[:, 1] - floor)
    names, n = label(binary_closing(top > 0, iterations=2) | (top > 0), np.ones((3, 3)))
    size = np.bincount(names.ravel())
    small = [k for k in range(1, n + 1) if size[k] < 9 and top[names == k].max() < LIE + .12]        # a single stone just over the mark
    top[np.isin(names, small)] = 0

    def fit(x0, x1, z0, z1):
        q = top[x0:x1, z0:z1]
        xs, zs = np.flatnonzero(q.any(1)), np.flatnonzero(q.any(0))
        if not len(xs):
            return None
        return x0 + xs[0], x0 + xs[-1] + 1, z0 + zs[0], z0 + zs[-1] + 1, float(q.max())
    # what a box costs: its water, and the breadth an animal keeps from it on every side
    cost = lambda b: 0 if b is None else (b[1] - b[0] + 5) * (b[3] - b[2] + 5) * (b[4] + .3)          # noqa: E731

    def cut(b):
        best = (0, None)
        for axis in (0, 2):
            for at in range(b[axis] + 4, b[axis + 1] - 3):
                one, two = ((b[0], at, b[2], b[3]), (at, b[1], b[2], b[3])) if axis == 0 else ((b[0], b[1], b[2], at), (b[0], b[1], at, b[3]))
                one, two = fit(*one), fit(*two)
                saved = cost(b) - cost(one) - cost(two)
                if saved > best[0]:
                    best = (saved, (one, two))
        return best
    big = [fit(0, 160, 0, 260), fit(160, 320, 0, 260)]
    held = [(b, *cut(b)) for b in big]
    while len(held) < most:
        k = max(range(len(held)), key=lambda i: held[i][1])
        if held[k][2] is None:
            break
        _, _, two = held.pop(k)
        held += [(b, *cut(b)) for b in two if b is not None]
    held = [h for h in held if h[0][4] > LIE + .08 or (h[0][1] - h[0][0]) * (h[0][3] - h[0][2]) > 40]      # not one for a corner's last stones
    out = [{"group": "", "x": [b[0] * step - 16, b[1] * step - 16], "y": [floor, floor + b[4]], "z": [b[2] * step - 26, b[3] * step - 26]} for b, *_ in held]
    for b in out:                                              # which ledge it is of
        c = np.array([np.mean(b["x"]), np.mean(b["z"])])
        b["group"] = min(parts, key=lambda q: np.min(np.linalg.norm(q[1][::200][:, [0, 2]] - c, axis=1)))[0]
    return sorted(out, key=lambda b: (b["group"], -b["z"][1]))


def build(floor: float):
    """The ledges in the tank's axes (y up, z negative into the water): the meshes, the boxes, and the two maps the sand is laid by."""
    held, group, solid, rng = {}, {}, [], np.random.default_rng(12)
    for g, name, over, x, z, turn, lean, roll, size, tall, lift in ROCKS:
        if name not in held:
            held[name] = R.scan(name.split()[0])
        s = held[name]
        p, f, tone = s["p"].copy(), s["f"], s["tone"]
        if name == ROW:                                        # its long side along x
            p = np.stack([p[:, 2], p[:, 1], -p[:, 0]], 1)
        if name == TOP:                                        # the slab without the bedrock it lies on: it sits on another rock (its hidden side is open)
            p, f, tone = used(p, f, tone, (p[:, 1] > .53) & (p[:, 0] < .80))
            p = p - [-.33, .53, 0]
        if over:
            p, f = p * [1, 1, -1], f[:, ::-1]
        inside = rim(p)
        if name in (ROW, HEAP):
            p[:, 1] -= ground(p)
        elif name == SLAB:
            p[:, 1] -= .22                                     # its bedrock's middle height
        p *= [size, size * tall, size]
        p = turned(p, turn, lean, roll) + [x, lift, z]
        # the rim bent down under the sand, unevenly: no sheet of ground ends in an edge
        soft = (.55 + .30 * np.sin(1.9 * p[:, 0] + z) * np.sin(2.3 * p[:, 2] + x)) * size
        if name not in (LUMP, TOP):
            p[:, 1] -= (max(lift, 0) + .42) * np.clip(1 - inside * size / soft, 0, 1) ** 1.5
        # and it is not quite the same rock as its brothers: its outline is bent in the plan too, so that no slab is a rectangle
        bend = lambda u, v, k: np.sin(2.3 * u + 1.1 * v + k) + .6 * np.sin(4.1 * v - 1.7 * u + 2 * k)          # noqa: E731
        p[:, [0, 2]] += .11 * min(size, 1) * np.stack([bend(p[:, 2], p[:, 1], 3 * x), bend(p[:, 0], p[:, 1], 2 * z)], 1)
        if g == "c":                                           # its outermost stones, which no TV shows, would leave no way past them
            p[:, 1] -= 1.6 * np.clip((p[:, 0] - 6.9) / .5, 0, 1)
        p[:, 1] *= 1 + .10 * np.sin(1.3 * p[:, 0] + 2 * x) * np.sin(1.1 * p[:, 2] + 3 * z)
        p, f, tone = coarser(p, f, tone)
        p, f, tone = used(p, f, tone, p[:, 1] > -.10)
        p[:, 1] += floor
        group.setdefault(g, []).append(part(p, f, tone, floor, rng.random()))
        solid.append((g, p))
    big, far = feet([p for _, p in solid], floor)
    bank, stones = banked(big, far), gravel(big, far)
    # loose stones, whole ones: a hand's breadth to a forearm's length, close under the rock and few further out
    small, sand = [R.scan(n) for n in STONES], lying(floor)
    p0 = stones * np.exp(-far / .9) * (far < 2.6) * ~big * np.clip((GZ[:, None] + 21) / 2, 0, 1)
    pick = rng.choice(p0.size, 900, replace=False, p=(p0 / p0.sum()).ravel())
    for k in pick:
        z, x = GZ[k // len(GX)] + rng.uniform(-.03, .03), GX[k % len(GX)] + rng.uniform(-.03, .03)
        s = small[int(rng.random() < .4)]
        long = float(np.clip(.075 * np.exp(.55 * rng.standard_normal()), .03, .26)) * (1 if far.flat[k] < .8 else .7)
        q = turned(s["p"] - [0, np.ptp(s["p"][:, 1]) / 2, 0], rng.uniform(0, 360), rng.uniform(-35, 35), rng.uniform(-35, 35)) * long / np.ptp(s["p"][:, [0, 2]], 0).max()
        cell = max(long / 11, .0011 * (1.5 - z))
        q, f, tone = R.coarser(q, s["f"], s["tone"], cell)
        if len(f) < 12:
            continue
        lie = float(_read(bank, np.array([x]), np.array([z]))[0])
        q = q + [x, float(sand(np.array([x]), np.array([z]))[0]) + lie + np.ptp(q[:, 1]) * rng.uniform(-.05, .32), z]
        n = R.normals(q, f)
        if (n * (q - q.mean(0))).sum(1).mean() < 0:
            f, n = f[:, ::-1], -n
        near = min(solid, key=lambda b: np.min((b[1][::997, 0] - x) ** 2 + (b[1][::997, 2] - z) ** 2))[0]
        c = np.stack([.55 + .4 * np.clip(n[:, 1], -.5, 1), np.clip(tone / 2, 0, 1), np.full(len(q), .5), np.full(len(q), rng.random())], 1)
        group[near].append((q, f, n, c))
    out = []
    for g, parts in group.items():
        n0 = np.cumsum([0] + [len(q[0]) for q in parts])
        out.append({"name": g, "p": np.concatenate([q[0] for q in parts]), "f": np.concatenate([q[1] + k for q, k in zip(parts, n0)]),
                    "n": np.concatenate([q[2] for q in parts]), "c": np.concatenate([q[3] for q in parts])})
    return out, boxes_of(solid, floor), {"bank": bank, "gravel": stones}


def drift(X, Z, maps):
    """What the ledges do to the sand at the points X, Z: metres to add, and how much gravel lies there."""
    return _read(maps["bank"], X, Z), _read(maps["gravel"], X, Z)


def lying(floor):
    """The sand's own height at any points (x, z), before the banks: bigtank_export.sand_base, read between its points."""
    from aquarium.tools.bigtank_export import sand_base
    X, Z, y = sand_base(floor)
    xs, zs = X[0], Z[:, 0]
    return lambda x, z: map_coordinates(y, [np.interp(z, zs, np.arange(len(zs))), np.interp(x, xs, np.arange(len(xs)))], order=1, mode="nearest")


def ways(boxes, size):
    """The narrowest way round each heap at one setting of "how big the tank is": how much of the water's plan a manta (3 m clear) can be in, and in
    how many separate pieces that is: one piece, and no place that has only one way in, is what we want."""
    side, back = 10.5 + size * 2.5, 15 + size * 15
    step = .1
    x, z = np.meshgrid(np.arange(-side, side, step), np.arange(-back, 0, step))
    rock = np.zeros(x.shape, bool)
    for b in boxes:
        rock |= (x > b["x"][0]) & (x < b["x"][1]) & (z > b["z"][0]) & (z < b["z"][1])
    pad = np.pad(~rock, 1)
    pad[-1, 1:-1] = True                                       # (the glass: the room's side is judged by the boxes' distance from it)
    clear = distance_transform_edt(pad)[1:-1, 1:-1] * step > 1.5
    names, n = label(clear)
    big = [k for k in range(1, n + 1) if (names == k).sum() > 100]
    return float(clear.mean()), len(big), clear, rock


def seen(made, maps, floor, wide=1280):
    """What each TV shows of it, for judging the arrangement: points, lit by the lamps with their shadows, the albedo of the ledges' material and the
    sand's, and the water between. Not the engine's picture."""
    from aquarium.tools.bigtank_export import LAMP
    gx, gz = np.meshgrid(np.arange(-13, 13, .016), -np.exp(np.linspace(np.log(3.2), np.log(24), 1100)))
    jog = np.random.default_rng(2)
    gx, gz = gx + jog.uniform(-.008, .008, gx.shape), gz * (1 + jog.uniform(-.001, .001, gz.shape))          # no stripes from the grid
    add, grav = drift(gx, gz, maps)
    sy = lying(floor)(gx, gz) + add
    dx, dz = np.gradient(sy, axis=1) / .016, np.gradient(sy, axis=0) / np.gradient(gz, axis=0)
    sn = np.stack([-dx, np.ones_like(dx), -dz], -1)
    sn /= np.linalg.norm(sn, axis=-1, keepdims=True)
    r = np.random.default_rng(1).random(gx.shape)
    sc = np.array([.26, .245, .215]) * (1 - .75 * (r < .75 * grav ** 1.2)[..., None] * (gz > -11)[..., None]) * (.9 + .2 * r[..., None])
    P, N, C, O = [np.stack([gx, sy, gz], -1).reshape(-1, 3)], [sn.reshape(-1, 3)], [sc.reshape(-1, 3)], [np.ones(gx.size)]
    for g in made:
        c, n = g["c"], g["n"]
        tone = np.clip(c[:, 1] * 2, .25, 1.9)
        crev = np.clip((c[:, 0] - .18) / .57, 0, 1)
        P.append(g["p"]); N.append(n); O.append(crev)
        C.append(np.array([.098, .087, .070]) * (tone * (.05 + .95 * crev))[:, None])
    P, N, C, O = (np.concatenate(v) for v in (P, N, C, O))
    # the lamps' shadow: the highest thing on each line of their light
    h = P[:, 1] - floor
    u, v = P[:, 0] - LAMP[0] / LAMP[1] * h, P[:, 2] - LAMP[2] / LAMP[1] * h
    iu, iv = np.floor((u + 16) / .03).astype(int), np.floor((v + 28) / .03).astype(int)
    ok = (iu >= 0) & (iu < 1070) & (iv >= 0) & (iv < 1000)
    top = np.full((1070, 1000), -9.)
    np.maximum.at(top, (iu[ok], iv[ok]), h[ok])
    lit = np.ones(len(P))
    lit[ok] = 1 - np.clip((gaussian_filter(np.maximum(top, -.2), .8)[iu[ok], iv[ok]] - h[ok] - .05) / .06, 0, 1)
    light = 2.6 * np.clip(N @ LAMP, 0, 1)[:, None] * lit[:, None] * T.LIGHT + (.30 + .22 * N[:, 1:2]) * np.array([.25, .75, 1.3]) * O[:, None] ** .5
    out, tall = [], wide * 9 // 16
    for w in list(T.standing().values())[:2]:                  # (the Lab's two see the same)
        d = np.linalg.norm(P - w["eye"], axis=1)
        t = w["eye"][2] / (w["eye"][2] - P[:, 2])
        x = ((w["eye"][0] + (P[:, 0] - w["eye"][0]) * t - w["mid"][0]) / w["width"] + .5) * wide
        y = (.5 - (w["eye"][1] + (P[:, 1] - w["eye"][1]) * t - w["mid"][1]) / (w["width"] * 9 / 16)) * tall
        ok = (x > 1) & (x < wide - 3) & (y > 1) & (y < tall - 3) & ((N * (w["eye"] - P)).sum(1) > 0)
        path = np.maximum(d - 1.5, 0)[ok]
        gone = np.exp(-path[:, None] * T.LOSS)
        far = np.clip((-P[ok, 2] - 11) / 8, 0, 1)[:, None]
        col = C[ok] * light[ok] * (1 - .4 * far) * gone + T.WATER * .8 * (1 - np.exp(-path[:, None] * .105))
        im = np.tile(T.WATER * .8, (tall, wide, 1)) * np.linspace(1.6, .55, tall)[:, None, None]
        z = np.full((tall, wide), 1e9)
        o = np.argsort(-d[ok])
        xi, yi, col, dd = x[ok][o].astype(int), y[ok][o].astype(int), col[o], d[ok][o]
        for a, b in ((0, 0), (1, 0), (0, 1), (1, 1), (2, 1), (1, 2)):      # nearest last
            closer = dd <= z[yi + b, xi + a] + .03
            im[yi[closer] + b, xi[closer] + a] = col[closer]
            np.minimum.at(z, (yi + b, xi + a), dd)
        out.append(np.clip(im * 1.25, 0, 1))
    return [Image.fromarray((np.where(i < .0031308, i * 12.92, 1.055 * i ** (1 / 2.4) - .055) * 255).astype("u1")) for i in out]


def plan(made, boxes, maps):
    """From above, the glass at the foot: the rock, the gravel, the boxes, the TVs' eyes and what each sees; pale where a manta has 3 m."""
    k = 40
    im = Image.new("RGB", (26 * k, 26 * k), (30, 60, 90))
    to = lambda x, z: ((x + 13) * k, (24.5 + z) * k)                                          # noqa: E731
    _, _, clear, _ = ways(boxes, .5)
    c = Image.fromarray((clear * 45).astype("u1")).resize((int(23.5 * k), int(22.5 * k)))
    im.paste((90, 140, 170), tuple(int(v) for v in to(-11.75, -22.5)), c.point(lambda v: v * 3))
    a = np.asarray(im).copy()
    for g in made:
        x, y = to(g["p"][:, 0], g["p"][:, 2])
        ok = (x > 0) & (x < a.shape[1]) & (y > 0) & (y < a.shape[0])
        h = np.clip((g["p"][:, 1] - T.panes()[1]) / 1.8, 0, 1)
        o = np.argsort(h[ok])
        a[y[ok][o].astype(int), x[ok][o].astype(int)] = (np.stack([90 + 165 * h, 70 + 170 * h, 50 + 100 * h], 1)[ok][o]).astype("u1")
    im = Image.fromarray(a)
    d = ImageDraw.Draw(im)
    for b in boxes:
        d.rectangle([*to(b["x"][0], b["z"][0]), *to(b["x"][1], b["z"][1])], outline=(255, 60, 60), width=2)
        d.text(to(b["x"][0], b["z"][0]), "%.1f" % (b["y"][1] - b["y"][0]), fill=(255, 255, 255))
    for w in T.standing().values():
        ex, ez, half = w["eye"][0], w["eye"][2], w["width"] / 2
        for s in (-1, 1):
            d.line([*to(ex, ez), *to(ex + s * half / ez * (ez + 24), -24)], fill=(255, 220, 0))
    for size in (0, .5):
        d.rectangle([*to(-10.5 - 2.5 * size, -15 - 15 * size), *to(10.5 + 2.5 * size, 0)], outline=(200, 200, 200))
    return im


if __name__ == "__main__":
    _, floor = T.panes()
    made, boxes, maps = build(floor)
    for b in boxes:
        print(b["group"], {k: [round(float(x), 2) for x in b[k]] for k in "xyz"}, "top %.2f m over the sand" % (b["y"][1] - floor))
    print(len(boxes), "boxes; triangles", {g["name"]: len(g["f"]) for g in made})
    for s in (0, .5, 1):
        share, n, *_ = ways(boxes, s)
        print("size %.1f: a manta has 3 m clear in %.0f %% of the plan, in %d piece(s)" % (s, 100 * share, n))
    from aquarium.tools.common import workspace
    import json
    now = json.loads((workspace() / "assets" / "big-tank" / "rocks.json").read_text())["boxes"]
    print("the rocks the level has now, the same:", ["%.0f %%, %d" % (100 * ways(now, s)[0], ways(now, s)[1]) for s in (0, .5, 1)])
    if len(sys.argv) > 1:
        shots = [s.crop((0, s.height * 2 // 5, s.width, s.height)) for s in seen(made, maps, floor, 1800)]      # the rest is water
        S = Image.new("RGB", (shots[0].width, shots[0].height * len(shots)))
        for i, s in enumerate(shots):
            S.paste(s, (0, i * s.height))
        S.save(sys.argv[1])
    if len(sys.argv) > 2:
        plan(made, boxes, maps).save(sys.argv[2])
