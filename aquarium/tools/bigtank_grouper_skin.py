"""The giant grouper's skin as maps, and the colours of its fins. Colours and markings are read by eye off the photographs named in
bigtank_grouper.py: a dull dark grey-brown fish densely mottled with pale patches whose edges are hard and ragged, from a hand's breadth down to
a centimetre, over head, body, lips and fins alike; rounder, single spots on the forehead and the nape; dark pores on the head; small rough
scales; old scars and scuffs. It does not shine.

Three maps, as the sharks have them and in the order the mesh's `skin` counts them: the flanks (up across, along down), the belly and the back
(right across). Every pattern is worked out in the round, so the maps meet without a seam. Both flanks share one map.
"""
from __future__ import annotations

import functools

import numpy as np

from aquarium.tools.bigtank_grouper import END, EYE, HALF, LENGTH, MOUTH, SPINES, Form, plate, step, tip
from aquarium.tools.bigtank_shark_skin import _line, _mix, cells, fbm

# (24 Dec, three rounds of stills: pale at four times the ground in soft round dabs was white paint; at twice the ground in soft clouds it was smooth
# plastic. In the photographs it is about four times the ground, but ragged, hard-edged and small)
DARK = np.array([.062, .052, .041])           # the ground colour
PALE = np.array([.235, .208, .165])           # the patches
UNDER = np.array([.190, .170, .138])          # the belly between its markings
ROOT = DARK * 1.35                            # a fin where it leaves the body (its mottling is the shader's: bigtank_grouper_skin.hlsl)
FIN = np.array([.070, .058, .036])            # the fins: as dark as the body, a little yellower
INK = np.array([.012, .011, .010])


def _paint(form, x, y, s, signed=False):
    """(colour, relief) at points of the body's surface. `signed`: the two sides differ (else the left is the right's mirror image)."""
    x, y, s = np.broadcast_arrays(x, y, s)
    g = form.gape(s)
    shut = tip(s, y > g)                                                 # the pattern is read where the skin really is: the jaws' tips close
    p = np.stack([(x if signed else np.abs(x)) * shut, g + (y - g) * shut, s + .02 * (1 - shut)], -1)
    big, mid, small = fbm(p * 7, 3, 1), fbm(p * 26, 3, 2), fbm(p * 110, 2, 3)
    t = (y - form.mid(s)) / form.high(s)                               # -1 the belly's edge, 1 the back's
    ex, ey, er = EYE
    head = step(.36, .22, s)
    # the mottling. Noise read at a place pushed about by finer noise and cut at a level gives patches with hard, ragged, unrepeating edges. Three
    # sizes: a hand's breadth, a thumb's, a fingertip's; drawn out along the body on the back, clotted on the cheeks and the lower flank
    push = np.stack([fbm(p * 30 + 2.7 * k, 3, 40 + k) for k in range(3)], -1)
    fine = np.stack([fbm(p * 130 + 1.3 * k, 2, 50 + k) for k in range(3)], -1)
    q = (p + .0105 * push + .0026 * fine) @ np.array([[1, 0, 0], [0, 1.0, .22], [0, -.30, .72]])
    thick = fbm(p * 4.5 + 9.1, 2, 4) + .30 * step(.35, -.50, t) - .22 * step(.35, .9, t) + .10 * step(.16, .05, s)      # where on the fish there is much of it
    cut = lambda f, level, soft: step(level - soft, level + soft, f)      # noqa: E731
    large = cut(fbm(q * 24, 3, 11), .50 - .30 * thick, .012)
    middle = cut(fbm(q * 56 + 4.4, 2, 12), .33 - .26 * thick, .025)
    little = cut(fbm(q * 105 + 8.8, 2, 15), .31 - .20 * thick, .05)
    # the forehead and the nape: single spots, roundish, a centimetre or two across
    w = cells(q * [46, 46, 46], 13)
    spots = step(.27, .24, w + .10 * mid + .06 * small) * (.35 + .65 * head) * step(-.35, .15, t)
    pale = np.clip(np.maximum.reduce([large, middle, .92 * little, spots]), 0, 1)
    # islands of the dark inside the large ones, and wear: a patch is not one flat colour
    pale = pale * (1 - .85 * cut(fbm(q * 70 + 1.9, 2, 16), .34, .03) * large)
    tone = .80 + .22 * fbm(p * 60, 2, 14) + .20 * big
    ground = DARK * (1 + .30 * big + .26 * mid + .18 * small)[..., None]
    belly = step(-.40, -.95, t)
    ground = _mix(ground, UNDER * (.62 + .20 * mid + .10 * small)[..., None], .72 * belly)
    c = _mix(ground, PALE * np.clip(tone, .45, 1.3)[..., None] * (1 + .22 * belly)[..., None], pale * (.84 - .20 * step(.2, .9, t)))
    # scales: small, rough, each with a dark hind edge: a net over the body, faint on the cheeks; the head is leathery, pitted with dark pores
    u1 = cells(p * [150, 150, 118], 6)
    body = step(.20, .33, s)
    c = c * (1 - .20 * step(.38, .60, u1) * (.25 + .75 * body))[..., None]
    grit = fbm(p * 420, 2, 21)
    relief = .00050 * mid + .00016 * small + .00007 * grit + .00034 * step(.62, .18, u1) * (.25 + .75 * body)
    relief = relief * step(-.004, .030, s)                               # at the jaws' round tips the map is drawn together, and a relief would read as a dent
    pore = step(.17, .10, cells(p * 78, 8)) * (1 - body) * step(-.5, -.1, t)
    c = c * (1 - .70 * pore)[..., None]
    relief = relief - .00045 * pore
    # wrinkles of slack skin on the cheeks, the throat and behind the gill covers: lines of noise's own zeros, drawn out down the head
    crease = fbm((p + .012 * push) @ np.array([[1, 0, 0], [0, .55, .30], [0, -.35, 1.0]]) * 62, 2, 31)
    line_ = np.exp(-(crease / .050) ** 2) * step(-.2, .15, fbm(p * 12 + 5.5, 2, 32)) * step(.42, .30, s)
    c = c * (1 - .28 * line_)[..., None]
    relief = relief - .00050 * line_
    # an old fish: scuffs where the skin has gone pale and rough, and long thin scars, a few to a side
    scuff = cut(fbm(p * 21 + 7.7, 3, 61), .40, .05) * cut(fbm(p * 150, 2, 62), .02, .10)
    c = _mix(c, PALE * 1.15, .42 * scuff)
    relief = relief + .00016 * scuff
    way = p @ np.array([[1, 0, 0], [0, .92, .39], [0, -.39, .92]])
    scar = np.exp(-(fbm(way * [40, 46, 4.5], 1, 63) / .012) ** 2) * cut(fbm(p * 6.5 + 2.2, 2, 64), .36, .04)
    c = _mix(c, PALE * 1.10, .38 * scar)
    relief = relief + .00030 * scar
    # the lateral line: a faint pale seam arched high over the side fin, down to the middle of the tail's stalk
    line = np.interp(s, [.30, .40, .55, .70, .83], [.085, .092, .070, .030, .002])
    on = _line(y - line, .0016) * step(.30, .33, s) * step(END + .01, END - .01, s)
    c = _mix(c, PALE * .8, .16 * on)
    relief = relief - .0002 * on
    # the gill cover: under its hind edge deep shade, and in the soft folds behind it
    d = s - form.cover(y)
    on = step(-.152, -.125, y) * step(.105, .080, y)
    c = c * (1 - .80 * _line(d - .0024, .0026) * on)[..., None] * (1 + .10 * _line(d + .005, .004) * on)[..., None]
    for off, deep in ((.0085, .50), (.0185, .38), (.0300, .25)):
        c = c * (1 - deep * _line(d - off - .10 * (y + .06), .0026) * step(-.150, -.115, y) * step(.045, -.010, y))[..., None]
    d2 = s - (form.cover(y) - .092 - 1.7 * (y + .02) ** 2)
    c = c * (1 - .45 * _line(d2 - .0016, .0022) * step(-.128, -.100, y) * step(.062, .044, y))[..., None]
    # the side fin's root: a dark crease behind it
    c = c * (1 - .45 * step(1.3, .5, np.hypot((s - .345) / .020, (y + .060) / .040)) * (np.abs(x) > .5 * form.wide(s)))[..., None]
    # the lips are skin as the rest is, mottled, a little paler and rubbed; their very edge dark; dark in the creases round the upper jaw's plate,
    # on the cheek before it and under the chin
    a1 = MOUTH[1][0]
    dm = y - form.gape(s)
    on = step(a1 + .003, a1 - .012, s)
    lip = (np.exp(-((dm - .011) / .0075) ** 2) + np.exp(-((dm + .0145) / .010) ** 2)) * on
    c = c * (1 + .35 * np.clip(lip, 0, 1) * (1 + .5 * small))[..., None]
    inside = np.exp(-(dm / .0030) ** 2) * on
    c = _mix(c, INK * 1.6, np.clip(1.1 * inside, 0, 1))
    q = plate(y, s)
    side = step(.020, .040, s) * (np.abs(x) > .25 * form.wide(s))
    c = c * (1 - .72 * _line(q - .0024, .0022) * side)[..., None]
    for off, deep in ((.0135, .42), (.0255, .30)):
        c = c * (1 - deep * _line(q - off, .0022) * side * step(.006, .022, dm) * step(.045, .075, s) * step(.215, .175, s))[..., None]
    under = step(0, -.010, dm)
    c = c * (1 - .55 * _line(dm + .0335 + .05 * s, .0026) * under * step(.225, .180, s) * step(.016, .055, s))[..., None]
    c = c * (1 - .40 * _line(dm + .0560 + .10 * s, .0028) * under * step(.260, .200, s) * step(.03, .07, s))[..., None]
    # the nostrils: two small dark pits in front of the eye
    ex, ey, er = EYE
    for at, up, r in ((ex - .034, ey - .012, .0030), (ex - .022, ey - .006, .0036)):
        pit = step(1.1, .6, np.hypot(s - at, y - up) / r) * (np.abs(x) > .4 * form.wide(s))
        c = _mix(c, INK * 2, .9 * pit)
        relief = relief - .0008 * pit
    # the eye's turret: darker toward the eye, a pale worn lid round it
    q = np.hypot(s - ex, y - ey) / er
    side = np.abs(x) > .4 * form.wide(s)
    c = c * (1 - .50 * step(1.7, 1.02, q) * side)[..., None]
    c = _mix(c, PALE * .75, .35 * _line(q - 1.24, .09) * step(-.2, .3, mid + .2) * side)
    # the tail's stalk goes over toward the colour the fin's root has (ROOT); the mottling runs on across the join in the shader
    c = _mix(c, c * .5 + ROOT * .5 * (1 + .30 * mid)[..., None], step(END - .045, END - .004, s))
    # the snout's very tip is one colour all the way round: the body there is only a few texels across on any map
    c = _mix(c, DARK * 1.6 + 0 * c, step(.0035, .0010, s))
    return np.clip(c, .006, .88), relief


@functools.lru_cache(2)
def maps(px=2048):
    """(maps 3 x h x w x 3, relief 3 x h x w); the pixels are square."""
    form, w = Form(), int(px * 2 * HALF / LENGTH)
    a = ((np.arange(w) + .5) / w * 2 * HALF - HALF)[None]
    s = np.broadcast_to(np.clip((np.arange(px) + .5) / px * LENGTH, .0005, END), (w, px)).T
    a = np.broadcast_to(a, (px, w))
    out = []
    for skin in range(3):
        if skin == 0:
            y = np.clip(a, form.mid(s) - form.high(s), form.mid(s) + form.high(s))
            x = form.out(y, s)
        else:
            x = np.clip(a, -form.wide(s), form.wide(s))
            y = form.height(x, s, -1 if skin == 1 else 1)
        c, r = _paint(form, x, y, s)
        if skin:                                                         # over the back and the belly the pattern runs on from side to side, and is not a mirror image
            left = np.flatnonzero(a[0] < 0)
            c2, r2 = _paint(form, x[:, left], y[:, left], s[:, left], True)
            far = np.abs(x[:, left]) / form.wide(s[:, left]) + .10 * fbm(np.stack([x[:, left], y[:, left], s[:, left]], -1) * 40, 2, 77)
            w = step(.40, .30, far)                                      # by the seam with the flank (.55 of the width) it is the flank's own again
            c[:, left], r[:, left] = _mix(c[:, left], c2, w), r[:, left] * (1 - w) + r2 * w
        out.append((c, r))
    return np.stack([o[0] for o in out]).astype(np.float32), np.stack([o[1] for o in out]).astype(np.float32)


def fin_colour(name, u, v, side):
    """A fin's ground colour, a value to a point of the mesh: dark, a little yellower than the body, the root the body's own. Its mottling is finer than
    the mesh and is the shader's (bigtank_grouper_skin.hlsl). u from the root to the edge, v from the front (or upper) edge to the hind one."""
    seed = {"dorsal": 2, "anal": 3, "pectoral": 4, "pelvic": 5, "tail": 6}[name]
    u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
    wide = {"dorsal": 5.0, "anal": 2.2, "pectoral": 1.3, "pelvic": .9, "tail": 1.6}[name]      # how much longer the fin is across than out
    p = np.stack([u * 1.0, v * wide, np.full(u.shape, seed * 3.7)], -1)
    mid, small = fbm(p * 5, 3, 20 + seed), fbm(p * 26, 2, 30 + seed)
    c = _mix(FIN + 0 * p, ROOT + 0 * p, step(.55, .10, u)) * (1 + .22 * mid + .10 * small)[..., None]
    if name == "dorsal":                                                # its spiny part is the body's colour
        c = _mix(c, ROOT + 0 * c, step(.52, .40, v))
    if name in ("pectoral", "pelvic"):                                  # held out flat, they are the fins the lamps fall square on
        c = c * .55
    return np.clip(c * (1 - .25 * step(.92, 1.0, u))[..., None], .006, .85)
