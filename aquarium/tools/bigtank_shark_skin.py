"""The sharks' skin as maps, and the colours of their fins. Colours and markings are read by eye off the photographs named in bigtank_shark.py.

Three maps, in the order the mesh's `skin` counts them: the flanks (up across, along down), the belly and the back (right across). Every pattern is worked
out in the round, at the place on the body a pixel stands for, so the maps meet without a seam. Both flanks share one map, so nothing
on it may be a mark the eye remembers: spots, scars and wear are the shader's, from `wear` below, by each animal's own number and by side.
"""
from __future__ import annotations

import functools

import numpy as np
from numba import njit

from aquarium.tools.bigtank_shark import HALF, KINDS, LENGTH, Form, gill, step

# where the back's colour ends: along the body; above its middle there, in shares of its half height (-1 its underside: all back)
EDGE = {"sandtiger": ((0, .06, .12, .20, .30, .45, .60, .72, .785, .83, .86, 1), (-.33, .02, -.27, -.54, -.65, -.68, -.57, -.33, -.32, -1.2, -1.9, -1.9)),
        "blacktip": ((0, .04, .076, .12, .20, .30, .38, .47, .56, .64, .72, .785, .83, .86, 1),
                     (.08, -.13, -.32, -.31, -.41, -.55, -.48, -.22, -.08, -.11, -.14, -.20, -1.1, -1.9, -1.9))}
SOFT = {"sandtiger": .046, "blacktip": .0085}
# the blacktip: sand-bronze, not grey; the sand tiger's belly: clean off-white where the light reaches it (24 Dec, beside the photographs)
BACK = {"sandtiger": np.array([.212, .160, .106]), "blacktip": np.array([.305, .212, .120])}
UNDER = {"sandtiger": np.array([.69, .67, .61]), "blacktip": np.array([.70, .69, .63])}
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
    # (third round: along the snout the line runs smooth; ragged, it stood out as a pale torn edge in the top light)
    # it goes by the body's own middle and half height, not by a fixed one: the tail's spine, lowered, was caught under it, a pale rod up the lobe (24 Dec)
    high = form.high(s)
    thin = 1 - (1 - np.clip(high / .030, .15, 1)) * step(.60, .70, s)                               # on a thin stalk the crumbling and the softness are smaller too
    edge = thin * ((.020 * big + .005 * mid) * (.25 + .75 * step(.10, .30, s)) if tiger else .004 * big + .0012 * mid)
    if tiger:                                                         # behind the gills the change wanders a hand up and down the flank (iNaturalist 234346103)
        edge = edge + thin * .020 * fbm(p * [6, 6, 5], 2, 81) * step(.22, .40, s)
    # the line crumbles: short dashes along the body and a pepper of the back's colour strewn into the pale (an airbrushed edge read as moulded)
    dash, pepper = fbm(p * [170, 170, 44], 2, 23), fbm(p * 430, 2, 24)
    calm = .45 + .55 * step(.05, .16, s)
    edge = form.mid(s) + high * np.interp(s, *EDGE[kind]) + edge + thin * calm * ((.0055 * dash + .0040 * pepper) if tiger else (.0026 * dash + .0020 * pepper))
    # the line between back and belly: crisp along the head, under the eye, to the gills; soft and clouded behind them (photographs, 24 Dec)
    soft = SOFT[kind] * (.22 + .98 * step(.15, .40, s)) if tiger else SOFT[kind] * .62
    edge = edge - .004 * step(.80, .88, s)                             # and clear of the spine where it runs out to nothing
    soft = soft * thin
    if tiger:                                                         # on the stalk no softer than the stalk is deep: it came out white to its top
        soft = soft + (np.minimum(soft, .60 * high) - soft) * step(.55, .72, s)
    dark = step(-soft, soft, y - edge)
    back = BACK[kind] * (1 + .30 * big + .22 * mid + .10 * small)[..., None]
    back = back * (1 - .22 * step(.02, .08, y - form.mid(s)))[..., None]
    under = UNDER[kind] * (1 + (.045 * big + .035 * mid + .025 * small if tiger else .10 * big + .08 * mid + .05 * small))[..., None]
    if tiger:
        under = under * (1 - .14 * step(.16, .04, s))[..., None]          # under the snout a shade greyer: bone white there caught the lamps
    c = _mix(under, back, dark)
    relief = .00009 * mid + .00006 * small      # (.00030: hand-wide swellings that took the lamps like wet clay)
    if tiger:
        # (its spots and scars are the shader's: each animal its own, and the left side not the right one's mirror)
        # loose skin: fine creases along the throat and under the jaw's corner, no two as long or as deep (even folds read as corduroy)
        crease = np.maximum(1 - 2.6 * np.abs(fbm(p * [150, 150, 11] + .5 * big[..., None], 2, 21)), 0) ** 2
        relief = relief - .00017 * crease * step(.09, .14, s) * step(.30, .22, s) * step(.010, -.022, y - edge) * step(-.5, .5, fbm(p * 24, 2, 22))
    else:
        # a dark patch round the eye; sensory pores in rows on the snout and under the eye
        c = _mix(c, BACK[kind] * .52, .75 * step(1.0, .35, np.hypot((s - k.eye[0]) / .026, (y - k.eye[1] + .001) / .016)) * (y > -.02))
    near = cells(p * 260, 8)
    pore = step(.20, .10, near) * step(.012, .02, s) * step(.125, .085, s) * step(.03, .0, np.abs(y - k.eye[1])) * step(-.15, .15, fbm(p * 60, 1, 4))
    if tiger:
        # the sand tiger's: no two of a size, a few large among many small, thick in some places and none in others, not all as dark (photographs)
        bent = p * 235 + 1.5 * np.stack([fbm(p * 85, 2, q) for q in (31, 32, 33)], -1)
        size, thick = .085 + .21 * step(-.35, .50, fbm(p * 140, 1, 34)) ** 1.5, step(-.25, .20, fbm(p * 38, 2, 35))
        large = step(size, .50 * size, cells(bent, 8)) * thick * (.55 + .45 * step(-.4, .4, fbm(p * 110, 1, 36)))
        fine = step(.24, .09, cells(p * 430 + 1.2 * bent / 2.35, 9)) * step(-.30, .30, fbm(p * 52, 2, 37)) * .60
        pore = np.maximum(large, fine) * step(.010, .020, s) * step(.135, .080, s) * step(.034, .0, np.abs(y - k.eye[1])) * step(-soft, .6 * soft, y - edge)
    c, relief = c * (1 - .6 * pore)[..., None], relief - .0003 * pore

    # the gills: a dark slit under the lip of the flap before it
    # and between and before them the loose skin's own fine upright wrinkles, as at the root of the side fin
    flank = np.abs(x) > .4 * form.wide(s)
    wrinkle = np.maximum(1 - 2.4 * np.abs(fbm(p * [16, 16, 210] + .6 * mid[..., None], 2, 25)), 0) ** 2 * step(-.6, .5, fbm(p * 30, 2, 26))
    a0, b0 = k.fins["pectoral"][:2]
    near = step(k.gills[0] - .030, k.gills[0], s) * step(k.gills[-1] + .035, k.gills[-1] + .004, s) * step(k.gill_y[0] - .030, k.gill_y[0], y) * step(k.gill_y[1] + .020, k.gill_y[1], y)
    root = np.exp(-(((s - (a0 + b0) / 2) / (.60 * (b0 - a0))) ** 2 + ((y - form.mid(s) + .52 * form.high(s)) / .020) ** 2))
    relief = relief - (.00016 if tiger else .00009) * wrinkle * np.maximum(near, root) * flank
    c = c * (1 - .10 * wrinkle * np.maximum(near, root) * flank)[..., None]
    for i, g in enumerate(k.gills):
        run, aft = gill(k, i, y)
        d = s - g - aft - .0007 * np.sin(y * 160 + g * 400) - .0006 * mid
        on = run * flank
        slit = _line(d - .0010, (.0012 if tiger else .0008) * (.55 + .6 * run)) * on
        # a fold lying in its own shadow, not a line of ink: the dark is deepest under the flap's lip and dies away over the next flap
        c = c * (1 - (.34 if tiger else .46) * slit - (.05 if tiger else .10) * np.exp(-np.maximum(d, 0) / .0050) * (d > 0) * on)[..., None] * (1 + .10 * _line(d + .0028, .0020) * on)[..., None]
        relief = relief + (.0006 if tiger else .0008) * np.where(d < 0, np.exp(d / .006), np.exp(-d / .0012)) * on - .0007 * slit
    # the mouth: dark inside, a pink gum, a fold at each corner
    d, on = form.lip(x, s)
    a, b, wide, gap = k.mouth
    on = on * step(.35, -.15, (y - form.mid(s)) / form.high(s))
    inside = step(gap * .78, gap * .45, np.abs(d)) * on
    # the sand tiger's gums show: a pink-grey band inside the lip, the teeth standing out of it; the mouth behind them dark red, not black
    gum = _line(np.abs(d) - gap * (.70 if tiger else .80), gap * (.36 if tiger else .22) + .0006) * on
    if tiger:                                                         # the opening dark, before it the upper gum, behind it the shelf of the lower one
        top, sill = form.part(np.abs(x) / wide)
        inside = step(-top * .78, -top * .45, d) * step(sill * .66, sill * .42, d) * on
        gum = step(-top * .98, -top * .74, d) * step(sill * 1.06, sill * .97, d) * on
        # the gums are a greyish pink, stand in a lobe round every tooth's foot and are never one tone: bloodless on the lobes, darker and wet between
        # them, dark red only in the clefts and up under the lip (photographs). No two lobes as wide or as deep: even ones read as a striped cloth
        round_ = form.jaw(np.abs(x) / wide)                                 # the same on both sides: one map serves both flanks
        turn = 2 * np.pi * round_ / .0845 + 1.7 * np.sin(19 * round_ + .7) + 1.2 * np.sin(43 * round_ + 2.1) + 1.8 * mid
        fold = .5 + (.33 + .17 * np.sin(31 * round_ + 1.3)) * np.cos(turn)
        blot = step(-.25, .45, fbm(p * 210, 2, 77))
        flesh = _mix(np.array([.47, .335, .335]), np.array([.60, .505, .495]), np.clip(.15 + .75 * fold + .25 * small, 0, 1))
        flesh = _mix(flesh, np.array([.40, .235, .245]), .55 * blot * (1 - .6 * fold))
        c = _mix(c, flesh * (1 + .16 * mid)[..., None], .95 * gum)
        c = _mix(c, np.array([.165, .070, .074]), inside * (.94 - .60 * fold * step(sill * .05, sill * .40, d)))
        relief = relief + .0011 * (fold - .5) * np.maximum(gum, inside)
        # behind the opening the lips go on shut, a crease to .117 of the body running back and a little down, and under it a small pale fold of loose skin
        t = (s - .0985) / .0185
        shut = form.height(.040, .1000, -1) + .0008 - .0068 * np.maximum(t, 0) ** 1.2
        low = shut - .0040 * np.sin(np.pi * np.clip((t + .28) / 1.36, 0, 1))
        here = step(.45, .62, np.abs(x) / form.wide(s)) * (y < form.mid(s))
        seam = _line(y - shut, .00065) * step(-.26, -.06, t) * step(1.06, .72, t) * here
        lobe = np.clip((y - low) / np.maximum(shut - low, 1e-5), 0, 1); lobe = 4 * lobe * (1 - lobe) * (t > -.28) * (t < 1.08) * here
        rim = _line(y - low, .00080) * step(.02, .40, t) * step(1.06, .70, t) * here
        c = _mix(c, UNDER[kind] * np.array([1.06, 1.0, .98]), .60 * lobe)
        c = c * (1 - .60 * seam)[..., None] * (1 - .16 * rim)[..., None]
        relief = relief + .0007 * lobe - .0009 * seam - .0004 * rim
    else:
        c = _mix(c, np.array([.40, .30, .26]), .60 * gum)
        c = _mix(c, np.array([.030, .014, .013]), inside)
        crease = _line(np.hypot((np.abs(x) - wide * 1.00) / .0035, (s - b - .004) / .010), 1.0) * step(.35, -.15, (y - form.mid(s)) / form.high(s))
        c, relief = c * (1 - .55 * crease)[..., None], relief - .0010 * crease
    # nostrils: a slot under the snout with a flap across its middle
    if tiger:
        # the sand tiger's is a short upright slit on the snout's side, from under the back's colour half way to the lip: a round hole at its top, hooked
        # forward, and a pale flap lying along it (iNaturalist 150646864 and 68481348)
        t = ((y - form.mid(s)) / form.high(s) + .39) / .30                 # 1 its top, -1 its foot
        v = s - .0368 - .0007 * np.sin(1.9 * t) + .0012 * step(.10, 1.15, t)
        here = (np.abs(x) > .45 * form.wide(s)) * step(1.12, .94, np.abs(t))
        hole = step(1.75, .30, np.abs(v) / (.00085 + .00085 * step(.05, .80, t) * step(1.15, .85, t))) * here
        flap = _line(np.abs(v + .0004) - .0021, .0009) * here
        # deepest in the round hole at its top, dying away into the skin towards its foot; the hollow round it lies in a little shade
        hollow = np.exp(-(v / .0042) ** 2) * here
        c = c * (1 - .16 * hollow)[..., None]
        c = _mix(c, np.array([.075, .040, .042]), hole * (.55 + .37 * step(-.9, .5, t)))
        c = c * (1 + .16 * flap)[..., None]
        relief = relief - .0006 * hole + .0003 * flap                       # (deeper, its rims caught the lamps as white glints)
    else:
        at, out = k.nostril
        u, v = (np.abs(x) - out) * .85 + (s - at) * .52, (s - at) * .85 - (np.abs(x) - out) * .52
        low = step(.55, .15, (y - form.mid(s)) / form.high(s))
        hole = step(1.1, .65, np.hypot(u / .0068, v / .0021)) * low
        flap = step(1.1, .6, np.hypot((u + .0005) / .0024, (v - .0004) / .0024)) * low
        c = _mix(c, INK, .92 * hole * (1 - .8 * flap))
        relief = relief - .0012 * hole + .0012 * flap + .0006 * _line(np.hypot(u / .0085, v / .0036) - 1, .3) * low
    # the claspers' place and the vent stay plain; the lateral line is a thin pale seam
    # (third round: fainter, and broken along its length; whole, it read as a line drawn on)
    brk = step(-.25, .15, fbm(p * 38, 1, 61))
    side = _line(y - form.mid(s) - .22 * form.high(s), .0009) * step(.27, .32, s) * step(.86, .78, s) * (np.abs(x) > .5 * form.wide(s)) * brk
    c, relief = c * (1 + .05 * side)[..., None], relief - .00010 * side + .00003 * brk * _line(y - form.mid(s) - .22 * form.high(s) - .0022, .0016) * step(.27, .32, s) * step(.86, .78, s)
    # what catches the top light by shading: the swelling a fin rises from, and the ridge along the tail's stalk
    up = y > form.mid(s)
    for name in ("dorsal", "dorsal2"):
        a0, b0 = k.fins[name][:2]
        relief = relief + .0016 * np.exp(-(np.abs(x) / .013) ** 2) * step(a0 - .025, a0 + .005, s) * step(b0 + .03, b0 - .005, s) * up
    relief = relief + .0012 * _line(y - form.mid(s), .0045) * step(.74, .79, s) * step(.90, .84, s) * (np.abs(x) > .5 * form.wide(s))
    if not tiger:
        # its tone is uneven: long faint streaks and patches of wear (third round: beside the photographs it was too clean and even)
        c = c * (1 + .09 * fbm(p * [40, 40, 6], 2, 71) + .06 * fbm(p * [9, 9, 3], 2, 72))[..., None]
    # the snout's tip: the three bands meet at a point there, and each brought its own colour (a step of up to 0.09 on the screen): one colour
    # (the back's: a paler mix stood out as a white cap in the top light) and no relief over the last centimetre
    tip = step(.0075, .0025, s)
    c = _mix(c, BACK[kind] * 1.06, tip)
    relief = relief * (1 - tip)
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


def wet(kind, px):
    """Where the skin is wet flesh and not hide, as `maps` lies: the sand tiger's gums and the inside of its lips (0..1)."""
    form, w = Form(kind), int(px * 2 * HALF / LENGTH)
    s = np.broadcast_to(np.clip((np.arange(px) + .5) / px * LENGTH, .0005, .999)[:, None], (px, w))
    a = np.broadcast_to((np.arange(w) + .5) / w * 2 * HALF - HALF, (px, w))
    out = np.zeros((3, px, w), np.float32)
    if form.shelf:
        for skin in (0, 1):
            y = np.clip(a, form.mid(s) - form.high(s), form.mid(s) + form.high(s)) if skin == 0 else None
            x = form.out(y, s) if skin == 0 else np.clip(a, -form.wide(s), form.wide(s))
            y = form.height(x, s, -1) if skin else y
            d, on = form.lip(x, s)
            top, sill = form.part(np.abs(x) / form.k.mouth[2])
            out[skin] = step(-top * .98, -top * .74, d) * step(sill * 1.06, sill * .97, d) * on * step(.35, -.15, (y - form.mid(s)) / form.high(s))
    return out


def fin_colour(kind, name, u, v, side, at=None):
    """A fin's colour: u how far out of its height (a tail: along it), v from the front edge to the hind one; for the paired
    fins side 1 is the upper face. `at`: a tail's places, (along, up)."""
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
        c = back * 1.05 if name != "anal" else _mix(under, back, .42 + 0 * u)
        if paired:
            c = back * .74          # (fourth round) dark above like the back: the back is darkened in the shader, a fin is not, and paler it read as a pale blade
        if name == "tail":
            c = _mix(c, under * .75, .55 * step(.45, .85, v) * step(.55, .15, u))
        # (its rusty spots are the shader's, one scatter over the flank, the tail and the back fins)
        hem = step(.90, 1.0, v + .06 * mid + .08 * small) * step(.05, .2, u)
        return np.clip(_mix(c, np.array([.045, .034, .026]), .75 * hem), .006, .8)
    if paired and side < 0:
        c = under
        ink = np.maximum(step(.80, .87, u + .05 * v + .03 * mid), .8 * step(.93, .99, v + .02 * mid) * step(.3, .5, u))
        return np.clip(_mix(c, INK, ink), .006, .8)
    c = back * (.78 if paired else 1.0)
    if name in ("dorsal", "dorsal2"):
        # the black tip comes further down behind than in front, its edge ragged, a clear pale band under it (traced with the edges, 24 Dec)
        c = _mix(back, under * .95, .88 * step(.22, .42, u + .04 * mid))
        ink = step(.78, .80, u + (.17 if name == "dorsal" else .20) * v + .025 * mid + .02 * small)
    elif name == "anal":
        c = _mix(under, back, .25 + 0 * u)
        ink = step(.74, .77, u + .30 * v + .03 * mid + .02 * small)
    elif name == "tail":
        c = _mix(back, under * .85, .75 * step(.25, .60, v + .08 * mid) * step(.95, .6, u))
        # the lower lobe's end is black, up to a ragged line across it, and a hem runs up the hind edge and round the tip (traced with the edges)
        lobe = step(-.0035, .0035, (at[..., 0] - .848) * .83 - (at[..., 1] + .089) * .555 + .010 * mid + .004 * small) * step(-.040, -.046, at[..., 1])
        ink = np.maximum(lobe, np.maximum(.95 * step(.945, .965, v + .012 * mid) * step(.15, .25, u), .8 * step(.97, .985, 1 - v + .008 * mid) * step(.1, .3, u)))
    else:
        ink = step(.86, .92, u + .05 * v + .03 * mid)
    return np.clip(_mix(c, INK, ink), .006, .8)


WEAR = .5                                      # of a body length: what one tile of the wear sheet covers each way


def _streaks(rng, px, along, across, angle):
    """Noise drawn out along one way (texels; radians off the body's length), without a seam: about -1..1."""
    fy, fx = np.meshgrid(np.fft.fftfreq(px), np.fft.fftfreq(px), indexing="ij")
    u, v = fx * np.cos(angle) + fy * np.sin(angle), -fx * np.sin(angle) + fy * np.cos(angle)
    out = np.fft.ifft2(np.fft.fft2(rng.normal(size=(px, px))) * np.exp(-2 * np.pi ** 2 * ((along * u) ** 2 + (across * v) ** 2))).real
    return out / (2 * out.std())


def wear(kind, px=2048):
    """What life leaves on a hide, as one tile: aft along the columns, up the flank (or to the right) down the rows; px x px x 4. r, g: the slope along and up,
    .5 + .8 x; b: lighter or darker than the hide, .5 none; a: rougher or smoother, .5 none. Laid on by the shader at a place of each animal's
    own. Read off the photographs (sand tiger iNaturalist close-ups at the head and flank, blacktips the same): a fine streaked grain, small pale
    flecks in drifts, scuffed patches, long thin scratches singly, rakes of three to six side by side, and an arc of tooth marks here and there."""
    k, tiger = KINDS[kind], kind == "sandtiger"
    rng = np.random.default_rng([71, int(k.metres * 100)])
    mm = k.metres * 1000 * WEAR / px                                     # millimetres to a texel
    grain = .55 * _streaks(rng, px, 7 / mm, .8 / mm, .10) + .45 * _streaks(rng, px, 5 / mm, .8 / mm, -.42) + .35 * _streaks(rng, px, .8 / mm, .8 / mm, 0)
    drift = _streaks(rng, px, 60 / mm, 34 / mm, .15)
    mottle = _streaks(rng, px, 16 / mm, 5 / mm, -.12)                    # fingertip patches, drawn out along the body
    # the grain has to be strong enough to break the light: at a third of this it could not be seen on the animal (24 Dec)
    high = .115 * grain + .05 * mottle                                   # mm
    tone = (.19 if tiger else .155) * grain + (.13 if tiger else .10) * mottle
    rough = .16 * _streaks(rng, px, 38 / mm, 22 / mm, .1) + .22 * grain + .12 * mottle

    def stroke(at, angle, long, wide, bow, light, deep, broken=.5):
        """One mark, mm: a bowed line, tapered and broken along its length."""
        r = int((long * .55 + abs(bow) + 4 * wide) / mm) + 3
        j, i = np.meshgrid(np.arange(-r, r + 1), np.arange(-r, r + 1), indexing="ij")
        u, v = (i * np.cos(angle) + j * np.sin(angle)) * mm, (-i * np.sin(angle) + j * np.cos(angle)) * mm
        t = np.clip(u / long + .5, 0, 1)
        knots = rng.uniform(0, 1, 14)
        line = v - bow * (1 - (2 * t - 1) ** 2) - .5 * wide * np.interp(t, np.linspace(0, 1, 14), rng.uniform(-1, 1, 14))
        body = np.exp(-(line / (wide * (.5 + .7 * np.interp(t, np.linspace(0, 1, 14), knots)))) ** 2)
        body = body * np.clip(np.minimum(t / .12, (1 - t) / .25), 0, 1) * np.clip(1.25 - broken * 2 * np.interp(t, np.linspace(0, 1, 14), knots[::-1]), 0, 1)
        y, x = (int(at[1] * px) + j) % px, (int(at[0] * px) + i) % px
        high[y, x] -= deep * body
        tone[y, x] += 1.7 * light * body
        rough[y, x] += .25 * body

    big = k.metres / 2.3                                                 # a small shark's marks are smaller, not by as much
    size = big ** .6
    for _ in range(46 if tiger else 60):                                 # scratches, singly
        stroke(rng.random(2), rng.normal(.0, .55), size * rng.uniform(14, 95) * rng.uniform(.5, 1), size * rng.uniform(.7, 1.6), rng.normal(0, 2.2), rng.choice([.20, .32, .46, -.22]) * rng.uniform(.6, 1.1), rng.uniform(.03, .14))
    for _ in range(9 if tiger else 8):                                   # rakes: a tooth row dragged across
        at, angle, gap, long = rng.random(2), rng.normal(.0, .8), size * rng.uniform(6, 12), size * rng.uniform(25, 80)
        light, bow = rng.choice([.40, .28, -.26]), long * rng.normal(0, .045)
        for n in range(rng.integers(3, 7)):
            off = n * gap * rng.uniform(.85, 1.15) / (mm * px)
            stroke(at + off * np.array([-np.sin(angle), np.cos(angle)]) + rng.normal(0, .004, 2), angle + rng.normal(0, .05), long * rng.uniform(.5, 1.05), size * rng.uniform(1.0, 2.1), bow, light * rng.uniform(.6, 1.1), rng.uniform(.08, .22))
    for _ in range(4 if tiger else 3):                                   # a bite: tooth marks along an arc, healed dark or pale
        at, r, turn, light = rng.random(2), size * rng.uniform(45, 85), rng.uniform(0, 6.28), rng.choice([.38, -.34])
        for q in np.arange(-.95, .95, rng.uniform(.13, .19)):
            a = turn + q + rng.normal(0, .03)
            stroke(at + r / (mm * px) * np.array([np.cos(a), np.sin(a)]), a + rng.normal(0, .25), size * rng.uniform(6, 15), size * rng.uniform(1.2, 2.2), 0, light * rng.uniform(.4, 1.1), rng.uniform(.1, .3), .2)
    for _ in range(9 if tiger else 7):                                   # scuffs: a patch of short pale scratches, all one way
        at, angle, reach_ = rng.random(2), rng.normal(0, .7), size * rng.uniform(12, 30)
        for _ in range(rng.integers(12, 34)):
            stroke(at + rng.normal(0, reach_, 2) / (mm * px), angle + rng.normal(0, .3), size * rng.uniform(3, 14), size * rng.uniform(.4, .8), 0, rng.uniform(.10, .34), rng.uniform(.02, .06))
    for _ in range(1500 if tiger else 900):                               # flecks, pale and a few dark, in drifts
        at = rng.random(2)
        if drift[int(at[1] * px), int(at[0] * px)] + rng.normal(0, .25) > .15:
            stroke(at, rng.uniform(0, 3.1), size * rng.uniform(1.2, 4.2), size * rng.uniform(.6, 1.5), 0, rng.choice([.34, .24, .16, -.30]) * rng.uniform(.6, 1.1), .02, .1)
    slope = lambda axis: (np.roll(high, -1, axis) - np.roll(high, 1, axis)) / (2 * mm)
    return np.clip(np.stack([.5 + .8 * slope(1), .5 + .8 * slope(0), .5 + .5 * tone, .5 + .5 * rough], -1), 0, 1)
