"""The sharks' skin as maps, and the colours of their fins. Colours and markings are read by eye off the photographs named in bigtank_shark.py.

Three maps, in the order the mesh's `skin` counts them: the flanks (up across, along down), the belly and the back (right across). Every pattern is worked
out in the round, at the place on the body a pixel stands for, so the maps meet without a seam. Both flanks share one map: their spots are mirrored.
"""
from __future__ import annotations

import functools

import numpy as np
from numba import njit

from aquarium.tools.bigtank_shark import HALF, KINDS, LENGTH, Form, step

# where the back's colour ends: (along, up)
EDGE = {"sandtiger": ((0, .06, .12, .20, .30, .45, .60, .72, .785, .86, .94, 1), (-.001, -.006, -.018, -.034, -.040, -.036, -.028, -.018, -.012, .020, .070, .115)),
        "blacktip": ((0, .04, .076, .12, .20, .30, .38, .47, .56, .64, .72, .785, .86, .94, 1),
                     (.002, -.001, -.0085, -.010, -.012, -.018, -.012, .002, .006, -.001, -.008, -.012, .004, .048, .085))}
SOFT = {"sandtiger": .026, "blacktip": .0085}
BACK = {"sandtiger": np.array([.235, .160, .092]), "blacktip": np.array([.255, .202, .145])}
UNDER = {"sandtiger": np.array([.54, .50, .43]), "blacktip": np.array([.70, .69, .63])}
INK = np.array([.012, .012, .014])


@njit(cache=True)
def _hash(i, j, k, seed):
    h = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791) ^ (seed * 26544357)
    h = ((h ^ (h >> 13)) * 1540483477) & 0xFFFFFFFF
    h = ((h ^ (h >> 15)) * 668265263) & 0xFFFFFFFF
    return (h ^ (h >> 16)) & 0xFFFFFF


@njit(cache=True)
def _fbm(p, octaves, seed):
    out = np.zeros(len(p))
    for n in range(len(p)):
        amp, total = 1.0, 0.0
        for o in range(octaves):
            f = 2.0 ** o
            x, y, z = p[n, 0] * f, p[n, 1] * f, p[n, 2] * f
            i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
            x, y, z = x - i, y - j, z - k
            q = 0.0
            for a in (0, 1):
                for b in (0, 1):
                    for c in (0, 1):
                        h = _hash(i + a, j + b, k + c, seed + 17 * o)
                        g = ((h & 255) / 127.5 - 1) * (x - a) + ((h >> 8 & 255) / 127.5 - 1) * (y - b) + ((h >> 16 & 255) / 127.5 - 1) * (z - c)
                        u, v, w = 1 - abs(x - a), 1 - abs(y - b), 1 - abs(z - c)
                        q += g * u * u * (3 - 2 * u) * v * v * (3 - 2 * v) * w * w * (3 - 2 * w)
            total += amp * q
            amp *= .5
        out[n] = total / (2 - 2 * amp) * 1.6
    return out


@njit(cache=True)
def _cells(p, seed):
    out = np.empty(len(p))
    for n in range(len(p)):
        i, j, k = int(np.floor(p[n, 0])), int(np.floor(p[n, 1])), int(np.floor(p[n, 2]))
        best = 9.0
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for c in (-1, 0, 1):
                    h = _hash(i + a, j + b, k + c, seed)
                    d = ((i + a + .05 + (h & 255) / 283 - p[n, 0]) ** 2 + (j + b + .05 + (h >> 8 & 255) / 283 - p[n, 1]) ** 2
                         + (k + c + .05 + (h >> 16 & 255) / 283 - p[n, 2]) ** 2)
                    best = min(best, d)
        out[n] = np.sqrt(best)
    return out


def fbm(p, octaves=3, seed=0):
    """Soft noise in the round, about -1..1."""
    return _fbm(p.reshape(-1, 3).astype(float), octaves, seed).reshape(p.shape[:-1])


def cells(p, seed=0):
    """Distance to the nearest of a scatter of points, one to a unit cube."""
    return _cells(p.reshape(-1, 3).astype(float), seed).reshape(p.shape[:-1])


def _mix(a, b, t):
    return a + (b - a) * np.asarray(t)[..., None]


def _line(d, wide):
    return np.exp(-(d / wide) ** 2)


def _paint(kind, form, x, y, s):
    """(colour, relief) at points of the body's surface."""
    k, tiger = KINDS[kind], kind == "sandtiger"
    p = np.stack(np.broadcast_arrays(np.abs(x), y, s), -1)
    big, mid, small = fbm(p * 14, 2, 1), fbm(p * 45, 3, 2), fbm(p * 170, 2, 3)
    s = p[..., 2]
    edge = np.interp(s, *EDGE[kind]) + (.020 * big + .005 * mid if tiger else .004 * big + .0012 * mid)
    # the line between back and belly: crisp along the head, under the eye, to the gills; soft and clouded behind them (photographs, 24 Dec)
    soft = SOFT[kind] * (.30 + .70 * step(.14, .34, s)) if tiger else SOFT[kind]
    dark = step(-soft, soft, y - edge)
    back = BACK[kind] * (1 + .30 * big + .22 * mid + .10 * small)[..., None]
    back = back * (1 - .22 * step(.02, .08, y - form.mid(s)))[..., None]
    under = UNDER[kind] * (1 + .10 * big + .08 * mid + .05 * small)[..., None]
    c = _mix(under, back, dark)
    relief = .00030 * mid + .00008 * small
    if tiger:
        # rusty spots, thicker towards the tail
        # uneven: thumbprints and pinheads, a little ragged at the edge, none two alike (a row of equal discs read as paint; warped hard they
        # ran together into grey stains: beside the photographs they are many, roundish and apart)
        near = cells(p * [44, 44, 36] + .32 * np.stack([fbm(p * 60, 2, 41), fbm(p * 60, 2, 42), fbm(p * 60, 2, 43)], -1), 5)
        lot, size = fbm(p * 11, 1, 9), fbm(p * 23, 1, 44)
        spot = step(.33, .20, near + .07 * mid + .04 * small + .10 * size) * step(-.50, -.05, lot + 1.1 * (s - .55)) * step(.25, .34, s) * step(-.055, -.02, y - form.mid(s) + .02)
        c = _mix(c, np.array([.125, .056, .024]) * (1 + .5 * size)[..., None], (.58 + .25 * np.clip(-size, -1, 1)) * spot)
        # old scars: a few thin pale scratches on the flank and behind the head, each with a darker lip (every grown sand tiger carries them)
        rng = np.random.default_rng(31)
        for _ in range(11):
            s0, y0, run, lean, bow = rng.uniform(.18, .74), rng.uniform(-.045, .055), rng.uniform(.012, .05), rng.uniform(-.5, .5), rng.uniform(-6, 6)
            u = (s - s0) / run
            d = (y - form.mid(s)) - y0 - lean * (s - s0) - bow * (s - s0) ** 2 + .0006 * mid
            on = step(0, .15, u) * step(1, .8, u) * (np.abs(x) > .35 * form.wide(s))
            c = c * (1 + .42 * _line(d, .00045) * on - .12 * _line(d - .0009, .0006) * on)[..., None]
            relief = relief - .00010 * _line(d, .0006) * on
        # folds of loose skin round the jaw and the throat
        fold = np.sin(2 * np.pi * (s * 95 + 3.0 * big + y * 30)) * step(.07, .11, s) * step(.21, .16, s) * step(.012, -.02, y)
        relief = relief + .00022 * fold
    else:
        # a dark patch round the eye; sensory pores in rows on the snout and under the eye
        c = _mix(c, BACK[kind] * .52, .75 * step(1.0, .35, np.hypot((s - k.eye[0]) / .026, (y - k.eye[1] + .001) / .016)) * (y > -.02))
    near = cells(p * 260, 8)
    pore = step(.20, .10, near) * step(.012, .02, s) * step(.125, .085, s) * step(.03, .0, np.abs(y - k.eye[1])) * step(-.15, .15, fbm(p * 60, 1, 4))
    c, relief = c * (1 - .6 * pore)[..., None], relief - .0003 * pore

    # the gills: a dark slit under the lip of the flap before it
    for g in k.gills:
        lean = .10 * (y - k.gill_y[0])
        d = s - g + lean - .0010 * np.sin(y * 160 + g * 400)
        on = step(k.gill_y[0], k.gill_y[0] + .006, y) * step(k.gill_y[1], k.gill_y[1] - .008, y) * (np.abs(x) > .4 * form.wide(s))
        slit = _line(d - .0010, .0012 if tiger else .0008) * on
        # a fold lying in its own shadow, not a line of ink: the dark is deepest under the flap's lip and dies away over the next flap
        c = c * (1 - (.52 if tiger else .60) * slit - .26 * np.exp(-np.maximum(d, 0) / .0065) * (d > 0) * on)[..., None] * (1 + .10 * _line(d + .0028, .0020) * on)[..., None]
        relief = relief + (.0016 if tiger else .0009) * np.where(d < 0, np.exp(d / .006), np.exp(-d / .0012)) * on - .0012 * slit
    # the mouth: dark inside, a pink gum, a fold at each corner
    d, on = form.lip(x, s)
    a, b, wide, gap = k.mouth
    on = on * step(.35, -.15, (y - form.mid(s)) / form.high(s))
    inside = step(gap * .78, gap * .45, np.abs(d)) * on
    gum = _line(np.abs(d) - gap * .80, gap * .22 + .0006) * on
    c = _mix(c, np.array([.42, .20, .17]) if tiger else np.array([.40, .30, .26]), .60 * gum)
    c = _mix(c, np.array([.030, .014, .013]), inside)
    crease = _line(np.hypot((np.abs(x) - wide * 1.00) / .0035, (s - b - .004) / .010), 1.0) * step(.35, -.15, (y - form.mid(s)) / form.high(s))
    c, relief = c * (1 - .55 * crease)[..., None], relief - .0010 * crease
    # nostrils: a slot under the snout with a flap across its middle
    at, out = k.nostril
    u, v = (np.abs(x) - out) * .85 + (s - at) * .52, (s - at) * .85 - (np.abs(x) - out) * .52
    low = step(.55, .15, (y - form.mid(s)) / form.high(s))
    hole = step(1.1, .65, np.hypot(u / .0068, v / .0021)) * low
    flap = step(1.1, .6, np.hypot((u + .0005) / .0024, (v - .0004) / .0024)) * low
    c = _mix(c, INK, .92 * hole * (1 - .8 * flap))
    relief = relief - .0012 * hole + .0012 * flap + .0006 * _line(np.hypot(u / .0085, v / .0036) - 1, .3) * low
    # the claspers' place and the vent stay plain; the lateral line is a thin pale seam
    side = _line(y - form.mid(s) - .22 * form.high(s), .0009) * step(.27, .32, s) * step(.86, .78, s) * (np.abs(x) > .5 * form.wide(s))
    c, relief = c * (1 + .10 * side)[..., None], relief - .00012 * side
    return np.clip(c, .006, .85), relief


@functools.lru_cache(4)
def maps(kind="sandtiger", px=2048):
    """(maps 3 x h x w x 3, relief 3 x h x w); the pixels are square."""
    form, w = Form(kind), int(px * 2 * HALF / LENGTH)
    a = ((np.arange(w) + .5) / w * 2 * HALF - HALF)[None]
    s = np.broadcast_to(np.clip((np.arange(px) + .5) / px * LENGTH, .0005, .999)[:, None], (px, w))
    a = np.broadcast_to(a, (px, w))
    out = []
    for skin in range(3):
        if skin == 0:
            y = np.clip(a, form.mid(s) - form.high(s), form.mid(s) + form.high(s))
            x = form.out(y, s)
        else:
            x = np.clip(a, -form.wide(s), form.wide(s))
            y = form.height(x, s, -1 if skin == 1 else 1)
        out.append(_paint(kind, form, x, y, s))
    return np.stack([o[0] for o in out]).astype(np.float32), np.stack([o[1] for o in out]).astype(np.float32)


def fin_colour(kind, name, u, v, side):
    """A fin's colour: u from its root to its tip, v from the front edge to the hind one; for the paired fins side 1 is the upper face."""
    seed = {"dorsal": 1, "dorsal2": 2, "anal": 3, "pectoral": 4, "pelvic": 5, "tail": 6}[name]
    p = np.stack([u * 1.6, v, np.full_like(u, seed * 3.7)], -1)
    mid, small = fbm(p * 4, 3, 20 + seed), fbm(p * 22, 2, 30 + seed)
    back, under = BACK[kind] * (1 + .25 * mid + .12 * small)[..., None], UNDER[kind] * (1 + .10 * mid + .06 * small)[..., None]
    paired = name in ("pectoral", "pelvic")
    if kind == "sandtiger":
        if paired and side < 0:
            c = under * .92
            hem = step(.80, 1.0, np.maximum(v, u) + .10 * mid + .16 * small)
            return np.clip(_mix(c, np.array([.055, .045, .038]), .85 * hem), .006, .8)
        c = back * 1.05 if name != "anal" else _mix(under, back, .45 + 0 * u)
        if name == "tail":
            c = _mix(c, under * .75, .55 * step(.45, .85, v) * step(.55, .15, u))
        spot = step(.30, .18, cells(p * [8, 9, 1], 40 + seed)) * (name in ("tail", "dorsal2", "anal", "dorsal"))
        c = _mix(c, np.array([.115, .055, .027]), .6 * spot)
        hem = step(.90, 1.0, v + .06 * mid + .08 * small) * step(.05, .2, u)
        return np.clip(_mix(c, np.array([.045, .034, .026]), .75 * hem), .006, .8)
    if paired and side < 0:
        c = under
        ink = np.maximum(step(.80, .87, u + .05 * v + .03 * mid), .8 * step(.93, .99, v + .02 * mid) * step(.3, .5, u))
        return np.clip(_mix(c, INK, ink), .006, .8)
    c = back
    if name in ("dorsal", "dorsal2"):
        c = _mix(back, under * .80, .75 * step(.38, .64, u + .04 * mid))
        ink = step(.68, .715, u + .06 * v + .025 * mid)
    elif name == "anal":
        c = _mix(under, back, .25 + 0 * u)
        ink = step(.55, .62, u + .03 * mid)
    elif name == "tail":
        c = _mix(back, under * .85, .75 * step(.25, .60, v + .08 * mid) * step(.95, .6, u))
        # the lower lobe is the bulge near the root; its tip and a hem down the hind edge are black
        lobe = step(.55, .72, v + .03 * mid) * step(.10, .20, u) * step(.42, .34, u)
        ink = np.maximum(lobe, np.maximum(.95 * step(.955, .985, v + .012 * mid) * step(.3, .4, u), step(.93, .97, u + .02 * mid)))
    else:
        ink = step(.86, .92, u + .05 * v + .03 * mid)
    return np.clip(_mix(c, INK, ink), .006, .8)
