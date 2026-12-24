"""The giant grouper's skin as maps, and the colours of its fins. Colours and markings are read by eye off the photographs named in
bigtank_grouper.py: a dark grey-brown fish clouded with pale blotches at two sizes and peppered with small pale spots, thickest on the head and the
back; a paler belly; thick lips, the lower one pale-spotted; the head's skin pitted with dark pores; fins dull yellow, crowded with black spots
that run together toward their edges.

Three maps, as the sharks have them and in the order the mesh's `skin` counts them: the flanks (up across, along down), the belly and the back
(right across). Every pattern is worked out in the round, so the maps meet without a seam. Both flanks share one map.
"""
from __future__ import annotations

import functools

import numpy as np

from aquarium.tools.bigtank_grouper import END, EYE, HALF, HINGE, LENGTH, MOUTH, SPINES, Form, step
from aquarium.tools.bigtank_shark_skin import _line, _mix, cells, fbm

# (stills in the tank's light, 24 Dec: pale at four times the ground, then at two and a half with a gain on both, was white paint in round dabs.
# In the photographs a big fish's marbling is ragged, drawn out, and about twice the ground at most)
DARK = np.array([.098, .086, .069])           # the ground colour
PALE = np.array([.205, .187, .152])           # the blotches and spots
UNDER = np.array([.215, .200, .170])          # the belly
LIP = np.array([.165, .147, .122])
ROOT = DARK * .92                              # a fin where it leaves the body
FIN = np.array([.105, .090, .050])            # the fins' membrane: dusky, a little yellow (a grown fish's; the young one's is bright)
INK = np.array([.012, .011, .010])
MOUTH_IN = np.array([.060, .034, .030])       # inside the lips


def _paint(form, x, y, s):
    """(colour, relief) at points of the body's surface."""
    p = np.stack(np.broadcast_arrays(np.abs(x), y, s), -1)
    s = p[..., 2]
    big, mid, small = fbm(p * 7, 3, 1), fbm(p * 26, 3, 2), fbm(p * 110, 2, 3)
    t = (y - form.mid(s)) / form.high(s)                               # -1 the belly's edge, 1 the back's
    # the marbling: ragged pale patches at two sizes, no dabs. What is thresholded is noise read at a place pushed about by other noise, a little
    # drawn out down and back across the flank as in the photographs, and how pale it gets varies inside a patch too
    push = np.stack([fbm(p * 9 + 2.7 * k, 2, 40 + k) for k in range(3)], -1)
    q = (p + .040 * push) @ np.array([[1, 0, 0], [0, .80, .35], [0, -.45, .95]])
    large = fbm(q * 13, 4, 11) + .30 * mid + .16 * small
    little = fbm(q * 38 + 4.4, 3, 12) + .34 * small
    drift = step(-.30, .30, fbm(p * 4 + 9.1, 2, 4))                    # whole stretches of the fish carry little of it
    cloud = step(.02, .34, large - .16 * (1 - drift))
    blot = step(.10, .40, little - .14 * (1 - drift))
    spot = step(.27, .14, cells(q * 60, 13) + .22 * small + .12 * mid) * step(-.05, .30, fbm(p * 11 + 3.3, 2, 5))      # freckles, a centimetre or less
    pale = np.clip(np.maximum(np.maximum(.85 * cloud, .70 * blot), .45 * spot), 0, 1) * (.62 + .38 * np.clip(.5 + 1.2 * fbm(p * 60, 2, 14), 0, 1))
    ground = DARK * (1 + .30 * big + .22 * mid + .12 * small)[..., None] * 1.0
    c = _mix(ground, PALE * (1 + .16 * mid + .12 * small)[..., None], pale * (.50 + .35 * step(-.9, -.2, t)) * (.75 + .5 * np.clip(big + .5, 0, 1)))
    belly = step(-.45, -.92, t)
    c = _mix(c, UNDER * (1 + .14 * mid + .08 * small)[..., None] * (1 - .25 * blot)[..., None], .80 * belly)
    # countershaded: the back, the forehead and the snout's upper side are the darkest skin it has. The lamps stand straight over them, and without
    # it they came out bleached (24 Dec)
    c = c * (1 - .50 * step(.05, .85, t))[..., None]
    # scales: small and deep-set, no more than a grain; the head has none and is pitted with dark pores instead
    scale = cells(p * [300, 300, 240], 6)
    body = step(.22, .34, s)
    c = c * (1 - .10 * step(.40, .28, scale) * body)[..., None]
    relief = .00030 * mid + .00008 * small + .00012 * step(.40, .28, scale) * body
    pore = step(.20, .12, cells(p * 150, 8)) * (1 - body) * step(-.6, -.2, t)
    c = c * (1 - .55 * pore)[..., None]
    relief = relief - .00025 * pore
    # the lateral line: a faint pale seam arched high over the side fin, down to the middle of the tail's stalk
    line = np.interp(s, [.30, .40, .55, .70, .83], [.085, .092, .070, .030, .002])
    on = _line(y - line, .0016) * step(.30, .33, s) * step(END + .01, END - .01, s)
    c = _mix(c, PALE * .8, .16 * on)
    relief = relief - .0002 * on
    # the gill cover: its hind edge a shadowed step with a pale hem; the cheek's plate a fainter one
    d = s - form.cover(y)
    head = step(-.150, -.120, y) * step(.105, .080, y)
    c = c * (1 - .55 * _line(d - .0020, .0022) * head)[..., None] * (1 + .12 * _line(d + .005, .004) * head)[..., None]
    relief = relief + .0016 * np.where(d < 0, np.exp(d / .012), np.exp(-d / .0018)) * head
    d2 = s - (form.cover(y) - .085 - 1.5 * (y + .02) ** 2)
    c = c * (1 - .28 * _line(d2 - .0015, .0020) * step(-.130, -.100, y) * step(.070, .050, y))[..., None]
    # the side fin's root: a dark crease behind it
    c = c * (1 - .35 * step(1.3, .5, np.hypot((s - .345) / .018, (y + .060) / .034)) * (np.abs(x) > .5 * form.wide(s)))[..., None]
    # the lips: thick, paler than the head, the upper one dusky along its top; inside the mouth dark and a little red
    (a0, b0), (a1, b1) = MOUTH
    dm = y - form.gape(s)
    on = step(a1 + .004, a1 - .014, s)
    lip = (np.exp(-((dm - .0125) / .0095) ** 2) + np.exp(-((dm + .0120) / .0095) ** 2)) * on
    c = _mix(c, LIP * (1 + .18 * mid + .10 * small)[..., None] * (1 - .35 * step(.010, .024, dm))[..., None], .70 * np.clip(lip, 0, 1) * (1 - .6 * spot)[...])
    inside = np.exp(-(dm / .0050) ** 2) * on
    c = _mix(c, MOUTH_IN * (1 + .2 * small)[..., None], np.clip(1.25 * inside, 0, 1))
    relief = relief - .0010 * inside
    # the upper jaw's plate: its lower edge and its end shadowed
    plate = _line(dm - .050, .0022) * step(.045, .060, s) * step(a1 + .020, a1 + .008, s)
    c = c * (1 - .30 * plate)[..., None]
    # the nostrils: two small dark pits in front of the eye
    ex, ey, er = EYE
    for at, up, r in ((ex - .034, ey - .012, .0030), (ex - .022, ey - .006, .0036)):
        pit = step(1.1, .6, np.hypot(s - at, y - up) / r) * (np.abs(x) > .4 * form.wide(s))
        c = _mix(c, INK * 2, .9 * pit)
        relief = relief - .0008 * pit
    # round the eye: a darker socket, a pale ring at its rim
    q = np.hypot(s - ex, y - ey) / er
    side = np.abs(x) > .4 * form.wide(s)
    c = c * (1 - .45 * step(1.9, 1.15, q) * side)[..., None]
    c = _mix(c, PALE * .9, .35 * _line(q - 1.22, .10) * side)
    # the tail's stalk goes over into the fin without a seam: the marbling fades into the colour the fin's root has (ROOT)
    c = _mix(c, ROOT * (1 + .30 * mid)[..., None], step(END - .065, END - .008, s))
    # the snout's very tip and the tail's stalk are one colour all the way round: the body there is only a few texels across on any map
    c = _mix(c, LIP * .9 + 0 * c, step(.008, .003, s))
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
        out.append(_paint(form, x, y, s))
    return np.stack([o[0] for o in out]).astype(np.float32), np.stack([o[1] for o in out]).astype(np.float32)


def fin_colour(name, u, v, side):
    """A fin's colour. The fins in the middle plane: u from the root to the free edge, v from the front to the back. The tail and the paired
    fins: u from the root to the edge, v from the upper edge to the lower one. Dull yellow, the root the body's own dark, black spots that
    crowd and run together toward the edge."""
    seed = {"dorsal": 2, "anal": 3, "pectoral": 4, "pelvic": 5, "tail": 6}[name]
    u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
    wide = {"dorsal": 5.0, "anal": 2.2, "pectoral": 1.3, "pelvic": .9, "tail": 1.6}[name]      # how much longer the fin is across than out
    p = np.stack([u * 1.0, v * wide, np.full(u.shape, seed * 3.7)], -1)
    mid, small = fbm(p * 5, 3, 20 + seed), fbm(p * 26, 2, 30 + seed)
    spots = step(.36, .24, cells(p * [13, 13, 1], 40 + seed) - .10 * step(.45, .95, u)) * step(.06, .22, u)
    rays = .5 + .5 * np.sin(2 * np.pi * (v * (60 if name == "dorsal" else 24 if name in ("tail", "pectoral") else 14) + .6 * mid))
    c = FIN * (1 + .22 * mid + .10 * small + .16 * (rays - .5))[..., None]
    c = _mix(c, ROOT * (1 + .30 * mid)[..., None], step(.55, .10, u))                         # the root wears the body's skin
    if name == "dorsal":                                                # the spiny part is the body's colour, dark, with pale blots
        a, b, _ = SPINES
        spiny = step(.52, .40, v)
        c = _mix(c, _mix(DARK * 1.2 + 0 * c, PALE * .8 + 0 * c, .6 * step(.1, .3, mid)), .85 * spiny)
    c = _mix(c, INK * 1.5, .80 * spots)
    c = c * (1 - .30 * step(.90, 1.0, u))[..., None]                    # a thin dusky hem
    if name == "pectoral":                                             # held out flat, it is the one fin the lamps fall square on
        c = c * .24
    return np.clip(c, .006, .85)
