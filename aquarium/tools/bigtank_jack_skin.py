"""The trevally's skin as maps, and the colours of its fins, in two looks on the one body: `bigeye` (Caranx sexfasciatus: silver, a blue-grey
back, dark scutes down the tail's stalk, a small black spot at the top of the gill cover, dusky fins, the dorsal lobe's tip white) and `golden`
(Gnathanodon speciosus: yellow, faint dark bars, the first through the eye, yellow fins, the tail's tips black). Colours are read by eye off the
photographs named in bigtank_jack.py.

Three maps, as the sharks have them and in the order the mesh's `skin` counts them: the flanks (up across, along down), the belly and the back
(right across). Every pattern is worked out in the round, so the maps meet without a seam. Both flanks share one map. The eye is painted: on a
fish this size, among many, an eyeball of its own is not worth its points.
"""
from __future__ import annotations

import functools

import numpy as np

from aquarium.tools.bigtank_jack import END, HALF, KINDS, LENGTH, Form, step
from aquarium.tools.bigtank_shark_skin import _line, _mix, cells, fbm

LOOKS = ("bigeye", "golden")
BACK = {"bigeye": np.array([.070, .110, .078]), "golden": np.array([.250, .220, .070])}
FLANK = {"bigeye": np.array([.470, .510, .520]), "golden": np.array([.600, .500, .170])}
UNDER = {"bigeye": np.array([.700, .710, .690]), "golden": np.array([.720, .670, .400])}
FIN = {"bigeye": np.array([.150, .170, .170]), "golden": np.array([.760, .540, .050])}
INK = np.array([.012, .013, .015])
BARS = ((.092, .013), (.205, .007), (.270, .014), (.335, .007), (.400, .014), (.465, .007), (.530, .013), (.595, .007), (.660, .011), (.725, .006), (.785, .008))


def _paint(look, form, x, y, s):
    """(colour, relief) at points of the body's surface."""
    k, gold = form.k, look == "golden"
    p = np.stack(np.broadcast_arrays(np.abs(x), y, s), -1)
    big, mid, small = fbm(p * 12, 2, 1), fbm(p * 40, 3, 2), fbm(p * 150, 2, 3)
    s = p[..., 2]
    t = (y - form.mid(s)) / form.high(s)                               # -1 the belly's edge, 1 the back's
    line = np.interp(s, *k.line)                                       # the lateral line's height
    # the back's colour comes down to the lateral line in front and to the scutes behind
    edge = np.maximum(line + .020, form.mid(s) + .34 * form.high(s)) + .010 * big + .003 * mid
    dark = step(-.085, .060, y - edge)
    c = _mix(FLANK[look] * (1 + .10 * big + .08 * mid + .05 * small)[..., None], BACK[look] * (1 + .18 * big + .14 * mid + .08 * small)[..., None], dark)
    c = _mix(c, UNDER[look] * (1 + .05 * mid + .04 * small)[..., None], step(-.25, -.80, t))
    # scales: small, in rows that lean back; no more than a grain at this size
    near = cells(p * [330, 300, 230], 5)
    c = c * (1 - .07 * step(.42, .30, near) * step(.10, .16, s))[..., None]
    relief = .00020 * mid + .00006 * small + .00010 * step(.42, .30, near) * step(.10, .16, s)
    # the lateral line: a fine seam arched over the side fin, then the scutes: dark plates with pale hind edges, wider towards the stalk
    wide = .0012 + step(k.scutes - .02, k.scutes + .06, s) * (.0030 + .0045 * step(k.scutes, .80, s))
    on = _line(y - line, wide) * step(.205, .225, s) * step(END + .01, END - .01, s) * step(.85, .60, np.abs(t))      # never as far as the back's or the belly's map
    plate = .5 + .5 * np.sin(2 * np.pi * s * 150)
    armour = step(k.scutes - .02, k.scutes + .04, s)
    c = _mix(c, (BACK[look] * .55 if not gold else np.array([.42, .34, .06])) * (.75 + .5 * plate)[..., None], on * (.30 + .55 * armour))
    relief = relief + on * armour * (.0009 + .0007 * plate) - on * (1 - armour) * .0002
    # the gill cover: its hind edge a shadowed step, the cheek's plate before it a fainter one
    d = s - form.cover(y)
    head = step(-.105, -.08, y) * step(.070, .045, y)
    c = c * (1 - .50 * _line(d - .0015, .0018) * head)[..., None] * (1 + .10 * _line(d + .004, .003) * head)[..., None]
    relief = relief + .0012 * np.where(d < 0, np.exp(d / .010), np.exp(-d / .0015)) * head
    c = c * (1 - .35 * step(1.2, .5, np.hypot((s - .262) / .012, (y + .028) / .016)) * (np.abs(x) > .5 * form.wide(s)))[..., None]     # the side fin's root
    d2 = s - (.160 - .5 * (y + .02) ** 2 / .1)
    c = c * (1 - .16 * _line(d2, .0022) * step(-.10, -.07, y) * step(.05, .02, y))[..., None]
    if gold:
        # dark bars down the flank, broad and narrow by turns, fading towards the belly: faint on a grown fish
        for at, half in BARS:
            bar = step(1.25, .75, np.abs(s - at - .012 * t + .004 * big) / half) * step(-.75, -.15, t)
            c = _mix(c, np.array([.045, .040, .020]), .42 * bar * (1 if at > .1 else .8))
    else:
        # the small black spot at the top of the gill cover; the nape and the snout darker
        at, up, r = k.spot
        c = _mix(c, INK, .92 * step(1.15, .70, np.hypot(s - at, (y - up) * 1.3) / r))
        c = c * (1 - .25 * step(.14, .04, s) * np.maximum(step(.0, .6, t), step(.03, .01, s)))[..., None]
    # the eye: large, a silver-gold ring, a black pupil; a darker rim where the clear lid lies over it
    ex, ey, er = k.eye
    q = np.hypot(s - ex, y - ey) / er
    eye = step(1.04, .96, q) * (np.abs(x) > .3 * form.wide(s))
    iris = (np.array([.62, .58, .42]) if not gold else np.array([.50, .42, .16]))      # (24 Dec: a pale ring round the dark eye, as its name has it; dark, the eye was a dot) * (1 - .40 * step(.70, .98, q) - .30 * step(.0, .5, (y - ey) / er))[..., None]
    iris = iris * (1 - .97 * step(.80, .70, q))[..., None] + .012
    iris = _mix(iris, np.array([.85, .88, .90]), .9 * step(1.0, .4, np.hypot(s - ex + .30 * er, y - ey - .32 * er) / (.17 * er)))       # a wet glint
    c = _mix(c, iris, eye) * (1 - .35 * _line(q - 1.04, .08))[..., None]
    relief = relief + .0006 * eye * np.sqrt(np.maximum(1 - np.minimum(q, 1) ** 2, 0)) - .0003 * _line(q - 1.05, .05)
    # the mouth: a slanting slit from the snout's tip to under the eye's front edge, the lips paler
    (a0, b0), (a1, b1) = k.mouth
    u = np.clip((s - a0) / (a1 - a0), 0, 1)
    d = y - (b0 + (b1 - b0) * u ** 1.25)
    slit = _line(d, .0011) * step(a0 - .004, a0 + .004, s) * step(a1 + .004, a1 - .010, s)
    c = _mix(c * (1 + .12 * _line(np.abs(d) - .004, .0025) * step(a1 + .01, a1 - .01, s))[..., None], INK * 4, .45 * slit)
    relief = relief - .0008 * slit
    # the snout's very tip and the tail's stalk are one colour all the way round (the stalk is its scutes): the body there is only a few texels
    # across on any map, and the three maps cannot agree about anything finer than that (bigtank_jack_check `seam`)
    plates = (BACK[look] * .55 if not gold else np.array([.42, .34, .06])) * (.75 + .5 * plate)[..., None]
    c = _mix(c, _mix(FLANK[look] * .8 + 0 * c, plates, .85 + 0 * s), step(.745, .790, s))
    c = _mix(c, FLANK[look] * .75 + 0 * c, step(.010, .004, s))
    return np.clip(c, .006, .88), relief


@functools.lru_cache(4)
def maps(look="bigeye", px=1024):
    """(maps 3 x h x w x 3, relief 3 x h x w); the pixels are square."""
    form, w = Form("bigeye"), int(px * 2 * HALF / LENGTH)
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
        out.append(_paint(look, form, x, y, s))
    return np.stack([o[0] for o in out]).astype(np.float32), np.stack([o[1] for o in out]).astype(np.float32)


def fin_colour(look, name, u, v, side):
    """A fin's colour. The fins in the middle plane: u from the root to the free edge, v from the front to the back. The tail's lobes and the
    paired fins: u from the root to the tip, v from the outer (front) edge to the inner (hind) one."""
    seed = {"dorsal1": 1, "dorsal": 2, "anal": 3, "pectoral": 4, "pelvic": 5, "tail": 6}[name]
    p = np.stack([u * 1.6, v, np.full_like(u, seed * 3.7)], -1)
    mid, small = fbm(p * 4, 3, 20 + seed), fbm(p * 24, 2, 30 + seed)
    rays = .5 + .5 * np.sin(2 * np.pi * (v if name in ("dorsal1", "dorsal", "anal") else (v - .5) * (1 - .6 * u)) * (26 if name != "tail" else 16))
    c = FIN[look] * (1 + .20 * mid + .10 * small + .14 * (rays - .5))[..., None]
    if look == "golden":
        if name == "tail":
            c = _mix(c, INK * 2, .9 * step(.80, .93, u + .03 * mid))           # the lobes' tips
        if name in ("pectoral", "pelvic"):
            c = c * 1.05
        return np.clip(c, .006, .85)
    if name == "dorsal":
        lobe = step(.34, .20, v)                                               # the sickle lobe: darker, its tip white
        c = _mix(c, FIN[look] * .55, .7 * lobe * step(.1, .5, u))
        c = _mix(c, np.array([.74, .75, .72]), lobe * step(.78, .90, u + .03 * mid))
    elif name == "anal":
        c = _mix(c * 1.3, np.array([.62, .64, .62]), .8 * step(.60, .85, u + .03 * mid))     # paler, a white hem
    elif name == "tail":
        c = _mix(c, np.array([.24, .225, .09]), .6 * step(.2, .7, u))            # yellowish olive towards the tips
        c = _mix(c, INK * 2, .85 * step(.86, .97, v + .04 * mid) * step(.25, .40, u))        # the hind edge is black
    elif name in ("pectoral", "pelvic"):
        c = _mix(c, np.array([.065, .075, .080]), .92 + 0 * u) * (1 - .25 * step(.5, 1.0, u))[..., None]     # thin and clear: darker than the flank it lies on
    return np.clip(c, .006, .85)
