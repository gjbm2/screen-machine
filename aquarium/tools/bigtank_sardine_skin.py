"""The sardine's skin as maps, and the colours of its fins (bigtank_fusilier_skin.py is where the way of it is explained: three maps, everything
painted in the round, `silver` how much of a mirror, `gloss` a scale's own roughness).

What the pictures say. Out of the water (iNaturalist 104693181, 37 of my sheet): the back dark blue-green down to about a third of the way to the
middle, then a thin green-gold edge, then silver to the belly; a row of dark spots, a dozen, a little under the dark's edge; the head silver with a
dusky snout; the eye large, a pale ring round a black pupil; scales large (about 50 along the body) and striped where the light catches their edges.
In the water (iNaturalist 123396879): most of the fish is the water's own colour, because it is a mirror, and what is seen of it is one white
streak along the upper flank, broken into beads by the scales, under the dark back. So the colour here matters little and the mirror is nearly
everything: it reaches up under the dark edge, and every scale has its own share of it.
"""
from __future__ import annotations

import numpy as np

from aquarium.tools import bigtank_fusilier_skin as F
from aquarium.tools.bigtank_fusilier_skin import INK, _hash, scales
from aquarium.tools.bigtank_sardine import HALF, Form, step
from aquarium.tools.bigtank_shark_skin import _line, _mix, fbm

LOOKS = ("sardine",)
BACK = np.array([.010, .050, .080])
RIDGE = np.array([.008, .028, .044])
EDGE = np.array([.200, .270, .120])                # the green-gold line under the dark
UNDER = np.array([.600, .640, .660])
PITCH, ROWS = .0125, 20
SPOTS = (.233, .262, .288, .326, .362, .392, .430, .464, .502, .540, .578, .604, .632)


def _paint(look, form, x, y, s):
    """(colour, relief, silver, gloss) at points of the body's surface."""
    k = form.k
    p = np.stack(np.broadcast_arrays(np.abs(x), y, s), -1)
    big, mid = fbm(p * 14, 2, 1), fbm(p * 46, 3, 2)
    s = p[..., 2]
    t = (y - form.mid(s)) / form.high(s)
    a, b, h1, h2, here, phi = scales(form, x, y, s, PITCH, ROWS, .185)
    # the dark of the back, its edge ragged by the scale; the green-gold line; silver under it
    at = .50 + .05 * big + .10 * (h1 - .5) * here
    dark = step(at - .07, at + .13, t)
    c = _mix(UNDER * (1 + .05 * mid)[..., None], EDGE * (1 + .15 * mid)[..., None], .55 * _line(t - at + .02, .10))
    c = _mix(c, _mix(BACK * (1 + .20 * big + .15 * mid)[..., None], RIDGE + 0 * c, step(.70, 1.0, t)), dark)
    silver = .95 * (1 - dark) * (1 - .55 * step(-.05, -.75, t))                                          # (first still: the back a fifth of a mirror took the lit water above and was pale; at a twentieth it still was)
    # the head: silver cheeks, the snout and the crown dusky and a little see-through
    head = step(.215, .175, s)
    crown = np.maximum(step(.35, .75, t), .7 * step(.045, .012, s)) * head
    c = _mix(c, np.array([.150, .180, .180]) * (1 + .12 * mid)[..., None], .75 * crown * (1 - dark))
    silver = silver * (1 - .55 * crown)
    # the scales, as the fusilier's; the mirror differs more from one to the next
    fade = here * (1 - .67 * np.exp(-((np.abs(phi) - F.JOIN) / .11) ** 2))
    c = c * (1 + fade * (.12 * (h1 - .5) - .20 * np.exp(-(a / .14) ** 2) + .08 * np.exp(-((1 - a) / .18) ** 2)))[..., None]
    relief = .00010 * mid + here * (.00050 * a ** 1.4 + .00050 * (h2 - .5) * b)
    silver = silver * (1 - fade * (.25 * h2 + .30 * np.exp(-(a / .14) ** 2)))
    gloss = here * (.12 * (h1 - .5) - .06 * np.exp(-((1 - a) / .25) ** 2))
    # the row of spots
    line = np.interp(s, *k.line)
    for i, q in enumerate(SPOTS):
        spot = .85 * step(1.3, .6, np.hypot(s - q, y - line - .003 * (_hash(np.float64(i), 3.0, 5) - .5)) / (.0065 - .003 * i / len(SPOTS)))
        c = _mix(c, INK * 1.5, spot)
        silver = silver * (1 - spot)
    # the gill cover's soft edge, and the fine ribs that run down it
    d = s - form.cover(y)
    band = step(-.070, -.045, y) * step(.050, .025, y)
    c = c * (1 - .22 * np.where(d < 0, np.exp(d / .004), np.exp(-d / .008)) * band)[..., None]
    relief = relief + .0005 * np.where(d < 0, np.exp(d / .018), np.exp(-d / .005)) * band
    ribs = np.sin((s + .6 * np.abs(y + .02)) * 900) * step(.150, .160, s) * step(.196, .186, s) * step(-.012, -.022, y) * band
    c = c * (1 + .06 * ribs)[..., None]
    # the eye: a black pupil 0.6 of it across, a thin silver ring half in the brow's shade, dusky outside it
    ex, ey, er = k.eye
    dy, ds = (y - ey) / er, (s - ex) / er
    q = np.hypot(ds, dy)
    eye = step(1.04, .96, q) * (np.abs(x) > .3 * form.wide(s))
    iris = np.array([.340, .400, .420]) * (1 - .70 * step(-.25, .55, dy))[..., None]
    iris = _mix(iris, np.array([.100, .110, .130]) + 0 * iris, .85 * step(.78, .92, q))
    iris = _mix(iris, INK * .4 + 0 * iris, step(.64, .56, q))
    iris = _mix(iris, np.array([.92, .96, 1.0]) + 0 * iris, .65 * step(1.0, .2, np.hypot(ds - .16, dy - .26) / .16))
    ring = _line(q - 1.05, .07)
    c = _mix(c * (1 - .30 * ring)[..., None], iris, eye)
    silver = silver * (1 - eye) * (1 - ring)
    relief = relief * (1 - eye) + .0022 * eye * np.sqrt(np.maximum(1 - np.minimum(q, 1) ** 2, 0))
    gloss = gloss * (1 - eye) - eye
    # the mouth: from the snout's tip down and back to under the eye
    (a0, b0), (a1, b1) = k.mouth
    u = np.clip((s - a0) / (a1 - a0), 0, 1)
    slit = _line(y - (b0 + (b1 - b0) * u ** 1.1), .0018) * step(a0 - .004, a0 + .004, s) * step(a1 + .004, a1 - .008, s)
    c = _mix(c, INK * 4, .50 * slit)
    relief = relief - .0005 * slit
    # one colour all the way round at the snout's very tip and on the stalk (bigtank_fusilier_skin.py says why)
    end = step(.745, .785, s)
    c = _mix(c, FIN["tail"] * (1 + .06 * mid)[..., None], end)
    silver = silver * (1 - .7 * step(.720, .790, s))                      # the tail is no mirror: the flank's goes out before it
    tip = step(.010, .004, s)
    c = _mix(c, np.array([.150, .180, .180]) + 0 * c, tip)
    silver = silver * (1 - tip)
    return np.clip(c, .004, .95), relief, np.clip(silver, 0, 1), np.clip(gloss, -1, 1)


def maps(look="sardine", px=1024, over=2):
    return F.maps(look, px, over, (Form("sardine"), HALF), _paint)


FIN = {"dorsal": np.array([.230, .270, .260]), "anal": np.array([.420, .450, .460]), "tail": np.array([.300, .370, .360]),
       "pectoral": np.array([.080, .110, .140]), "pelvic": np.array([.420, .450, .460])}
SOLID = {"dorsal": .35, "anal": .25, "tail": .55, "pectoral": 1.0, "pelvic": .25}


def fin_colour(look, name, u, v, side):
    """A fin's colour, and fourth how solid it is there (bigtank_fusilier_skin.fin_colour)."""
    seed = {"dorsal": 2, "anal": 3, "pectoral": 4, "pelvic": 5, "tail": 6}[name]
    mid = fbm(np.stack([u * 1.6, v, np.full_like(u, seed * 3.7)], -1) * 4, 3, 20 + seed)
    c = FIN[name] * (1 + .14 * mid)[..., None]
    solid = 1 - (1 - SOLID[name]) * step(.0, .40, u)
    if name == "tail":
        c = c * (1 - .30 * step(.05, .30, u) - .35 * step(.55, 1.0, u))[..., None]                # dusky toward the tips
        solid = np.maximum(solid, .85 * step(.34, .0, v))
    return np.concatenate([np.clip(c, .004, .85), np.clip(solid, 0, 1)[..., None]], -1)
