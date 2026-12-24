"""The trevally's skin as maps, and the colours of its fins, in two looks on the one body: `bigeye` (Caranx sexfasciatus: a mirror flank under
an olive back, a white belly, dark scutes down the tail's stalk, a small black spot at the top of the gill cover, dusky fins, the dorsal lobe's
tip white) and `golden` (Gnathanodon speciosus: yellow, faint dark bars, the first through the eye, yellow fins, the tail's tips black). Where
things are is traced (bigtank_jack.py); colours are measured off photographs of living fish under water (Wikimedia Commons: B. Dupont's schools,
CC BY-SA 2.0; J. Petersen's, CC BY 2.5), never copied from them.

Three maps, as the sharks have them and in the order the mesh's `skin` counts them: the flanks (up across, along down), the belly and the back
(right across). Every pattern is worked out in the round, so the maps meet without a seam. Both flanks share one map. Beside the colour and the
relief there is a third: how much of a mirror the skin is at each place (the surface sheet's blue), which is what bigtank_jack_skin.hlsl makes
the silver from: 0 on the matt back, rising over a broad band to the flank, a little less on the white belly, none on the scutes.

(24 Dec, the fifth round) Nothing is drawn as a hard line. The gill cover's and the cheek plate's edges are steps in the relief with a soft
shade behind them; the lateral line is a faint seam until the scutes; the mouth is a groove. The eye here is only what the processor films
show: in Unreal the shader draws it over this, as sharp as the screen (iris, pupil and a wet front that takes its glint from the lamps).
"""
from __future__ import annotations

import functools

import numpy as np

from aquarium.tools.bigtank_jack import END, HALF, KINDS, LENGTH, Form, step
from aquarium.tools.bigtank_shark_skin import _line, _mix, cells, fbm

LOOKS = ("bigeye", "golden")
BACK = {"bigeye": np.array([.014, .038, .041]), "golden": np.array([.250, .220, .070])}
FLANK = {"bigeye": np.array([.500, .530, .530]), "golden": np.array([.600, .500, .170])}
UNDER = {"bigeye": np.array([.720, .725, .700]), "golden": np.array([.720, .670, .400])}
FIN = {"bigeye": np.array([.105, .120, .118]), "golden": np.array([.760, .540, .050])}
INK = np.array([.012, .013, .015])
IRIS = {"bigeye": np.array([.165, .152, .105]), "golden": np.array([.50, .42, .16])}
BARS = ((.092, .013), (.205, .007), (.270, .014), (.335, .007), (.400, .014), (.465, .007), (.530, .013), (.595, .007), (.660, .011), (.725, .006), (.785, .008))


def _paint(look, form, x, y, s):
    """(colour, relief, mirror) at points of the body's surface."""
    k, gold = form.k, look == "golden"
    p = np.stack(np.broadcast_arrays(np.abs(x), y, s), -1)
    big, mid, small = fbm(p * 12, 2, 1), fbm(p * 40, 3, 2), fbm(p * 150, 2, 3)
    s = p[..., 2]
    t = (y - form.mid(s)) / form.high(s)                               # -1 the belly's edge, 1 the back's
    line = np.interp(s, *k.line)                                       # the lateral line's height
    # the back's colour comes down towards the lateral line in front and the scutes behind, and gives way to the silver over a broad band:
    # in the photographs there is no edge between them at all
    # it runs straight from over the eye to the stalk (following the lateral line's arch and dive, it made a step in the middle of the side)
    edge = np.interp(s, (0, .05, .10, .25, .45, .62, .80, 1), (-.004, .012, .036, .074, .062, .034, .013, .006)) + .010 * big + .003 * mid
    dark = step(-.050, .042, y - edge)
    belly = step(-.20, -.85, t)
    c = _mix(FLANK[look] * (1 + .08 * big + .06 * mid + .04 * small)[..., None], BACK[look] * (1 + .18 * big + .14 * mid + .08 * small)[..., None], dark)
    c = _mix(c, UNDER[look] * (1 + .05 * mid + .04 * small)[..., None], belly)
    mirror = (.02 + .98 * (1 - dark) ** 1.4) * (1 - .40 * belly) * (.90 + .10 * big)      # (the back returns a little of the water too: with none it was a black hole wherever the lamps did not reach)
    # scales: small, in rows that lean back; no more than a grain at this size (the shader breaks the mirror up by scale, finer than a sheet holds)
    near = cells(p * [330, 300, 230], 5)
    c = c * (1 - .04 * step(.42, .30, near) * step(.10, .16, s))[..., None]
    relief = .00010 * mid + .00001 * small + .00001 * step(.42, .30, near) * step(.10, .16, s)      # (three times this, the mirror broke into salt and pepper at a metre)
    # the lateral line: a faint seam arched over the side fin, then the scutes on the straight part: dark keeled plates, larger towards the stalk
    wide = .0010 + step(k.scutes - .03, k.scutes + .06, s) * (.0042 + .0050 * step(k.scutes, .80, s))
    on = _line(y - line, wide) * step(k.line[0][0] - .010, k.line[0][0] + .010, s) * step(END + .01, END - .01, s) * step(.85, .60, np.abs(t))     # never as far as the back's or the belly's map
    plate = .5 + .5 * np.sin(2 * np.pi * s * 150)
    armour = step(k.scutes - .02, k.scutes + .06, s)
    scute = INK * 1.4 if not gold else np.array([.42, .34, .06])                # in a school the scutes are the one black line on every fish
    c = _mix(c, scute * (.75 + .5 * plate)[..., None], np.minimum(on * (.10 + 1.1 * armour), 1))
    mirror = mirror * (1 - np.minimum(on * (.15 + 1.1 * armour), 1))
    relief = relief + on * armour * (.0010 + .0007 * plate) - on * (1 - armour) * .00015
    # the gill cover: it lies over the body behind it. A step in the relief, easy in front and soft behind, and the shade it throws there: no line
    lo, hi = (k.edge[0][0], k.edge[0][-1]) if getattr(k, "edge", None) else (-.105, .07)
    head = step(lo - .014, lo + .022, y) * step(hi + .004, hi - .034, y)
    d = s - form.cover(y)
    relief = relief + .0032 * np.where(d < 0, np.exp(d / .030), np.exp(-d / .0032)) * head
    under = np.where(d > 0, np.exp(-d / .012), np.exp(d / .0012)) * head                       # the shade the cover throws: dark at its edge, gone in a hundredth
    c = c * (1 - .55 * under)[..., None]
    mirror = mirror * (1 - .72 * under)
    # the cheek plate's edge before it, fainter; the upper jaw's plate under the eye
    d2 = s - form.plate(y)
    relief = relief + .0018 * np.where(d2 < 0, np.exp(d2 / .020), np.exp(-d2 / .0032)) * head * step(.02, .05, s)
    under = np.where(d2 > 0, np.exp(-d2 / .008), np.exp(d2 / .0012)) * head
    c = c * (1 - .30 * under)[..., None]
    mirror = mirror * (1 - .42 * under)
    # the head has no scales: its silver is thin skin over bone, dented like foil, and it breaks the light up in small bright creases
    foil = step(.006, -.012, d) * step(.012, .04, s) * step(1.25, 1.7, np.hypot(s - k.eye[0], y - k.eye[1]) / k.eye[2])
    relief = relief + foil * (.0024 * fbm(p * [22, 34, 30], 2, 7) + .0019 * fbm(np.stack([p[..., 0] * 30, (y + .55 * s) * 95, (s - .55 * y) * 26], -1), 3, 11) * (.35 + .65 * step(.012, -.030, y - form.lips(s))))
    mirror = mirror * (1 - foil * np.clip(.14 + .40 * fbm(p * [30, 60, 48], 3, 9), 0, .45))                  # and is dull and bright by turns, a finger wide
    c = c * (1 - .30 * step(1.2, .5, np.hypot((s - k_root(form)[0]) / .012, (y - k_root(form)[1]) / .018)) * (np.abs(x) > .5 * form.wide(s)))[..., None]     # the side fin's root
    if gold:
        # dark bars down the flank, broad and narrow by turns, fading towards the belly: faint on a grown fish
        for at, half in BARS:
            bar = step(1.25, .75, np.abs(s - at - .012 * t + .004 * big) / half) * step(-.75, -.15, t)
            c = _mix(c, np.array([.045, .040, .020]), .42 * bar * (1 if at > .1 else .8))
    else:
        # the small black spot at the top of the gill cover; the nape and the snout's top darker
        at, up, r = k.spot
        spot = step(1.25, .60, np.hypot(s - at, (y - up) * 1.2) / r)
        c = _mix(c, INK, .92 * spot)
        mirror = mirror * (1 - spot)
        c = c * (1 - .25 * step(.14, .04, s) * np.maximum(step(.0, .6, t), step(.03, .01, s)))[..., None]
    # the eye, for the processor's films (Unreal's shader draws its own over this): a pale ring, a black pupil, the clear lid's darker rim
    ex, ey, er = k.eye
    ux, uy, ur = getattr(k, "pupil", None) or (ex, ey, .5 * er)
    q = np.hypot(s - ex, y - ey) / er
    eye = step(1.04, .96, q) * (np.abs(x) > .3 * form.wide(s))
    iris = IRIS[look] * (1 - .35 * step(.72, 1.0, q) - .25 * step(.1, .9, (y - ey) / er))[..., None]
    iris = iris * (1 - .985 * step(1.06, .94, np.hypot(s - ux, y - uy) / ur))[..., None] + .008
    c = _mix(c, iris, eye) * (1 - .22 * _line(q - 1.10, .10))[..., None]
    mirror = mirror * (1 - eye)
    relief = relief + .0006 * eye * np.sqrt(np.maximum(1 - np.minimum(q, 1) ** 2, 0)) - .0004 * _line(q - 1.10, .10)
    # the mouth: a groove from the snout's tip, the lips parting as far as under the eye's front; behind that only the upper jaw's lower edge
    (a0, _), (a1, _) = k.mouth
    g1 = k.gape[0][-1] if getattr(k, "gape", None) else a1
    d = y - form.lips(s)
    # (the lips part at the snout and close behind it: a wedge that thins and fades, not a line drawn as far as the corner)
    back = np.clip((s - a0) / (a1 - a0), 0, 1)
    slit = np.exp(-(d / (.0056 - .0042 * back)) ** 2) * step(a0 - .006, a0 + .002, s) * step(.92, .30, back)
    jaw = np.exp(-(d / .0034) ** 2) * step(.30, .75, back) * step(g1 + .004, g1 - .030, s)
    c = _mix(c, INK * 2, .90 * slit) * (1 - .12 * jaw)[..., None]
    mirror = mirror * (1 - .9 * slit) * (1 - .16 * jaw)
    relief = relief - .0014 * slit - .0003 * jaw
    # the lips either side of it, and the upper jaw's bone: a plate that widens backwards under the eye and lies over the cheek
    lips = step(a0 - .004, a0 + .004, s) * step(a1 + .012, a1 - .012, s)
    relief = relief + (.0011 * np.exp(-((d - .0070) / .0050) ** 2) + .0024 * np.exp(-((d + .0120) / .0095) ** 2)) * lips
    tall = .007 + .020 * np.clip((s - a0) / (g1 - a0), 0, 1)
    tall = tall * np.sqrt(np.clip(1 - (np.maximum(s - (g1 - .016), 0) / .0185) ** 2, 0, 1))                 # its hind end is round
    bone = step(-.0075, .0050, d) * step(tall + .0040, tall - .0090, d) * step(g1 + .0045, g1 + .0005, s) * step(a0 + .010, a0 + .030, s)
    relief = relief + .0019 * bone * (1 + .5 * mid)
    rim = step(-.0060, -.0008, d) * step(tall + .0075, tall + .0010, d) * step(g1 + .012, g1 + .003, s) * step(a0 + .015, a0 + .045, s) * (1 - bone)
    c = c * (1 - .20 * rim)[..., None]
    mirror = mirror * (1 - .30 * rim)
    # the two nostrils in front of the eye
    for ns, ny in ((.0560, .0350), (.0635, .0372)):
        hole = step(1.3, .6, np.hypot(s - ns, (y - ny) * 1.3) / .0021)
        c, mirror, relief = c * (1 - .85 * hole)[..., None], mirror * (1 - .9 * hole), relief - .0006 * hole
    # the snout's very tip and the tail's stalk are one colour all the way round (the stalk is its scutes): the body there is only a few texels
    # across on any map, and the three maps cannot agree about anything finer than that (bigtank_jack_check `seam`)
    plates = scute * (.75 + .5 * plate)[..., None]
    stalk = step(.770, .812, s)
    c = _mix(c, _mix(FLANK[look] * .8 + 0 * c, plates, .85 + 0 * s), stalk)
    mirror = mirror * (1 - .85 * stalk)
    c = _mix(c, FIN[look] * 1.3 + 0 * c, step(.812, .856, s))                    # the stalk's flesh thins over the tail's rays: their colour by its end
    tip = step(.012, .004, s)
    c = _mix(c, FLANK[look] * .25 + 0 * c, tip)
    mirror = mirror * (1 - .7 * tip)
    return np.clip(c, .006, .88), relief, np.clip(mirror, 0, 1)


def k_root(form):
    """Where the side fin's root is: (along, up)."""
    from aquarium.tools.bigtank_jack import PAIRED
    at, up, _ = PAIRED["pectoral"][2]
    return at, float(form.mid(at) + up * form.high(at))


@functools.lru_cache(4)
def maps(look="bigeye", px=1024):
    """(maps 3 x h x w x 3, relief 3 x h x w, mirror 3 x h x w); the pixels are square."""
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
    return tuple(np.stack([o[i] for o in out]).astype(np.float32) for i in range(3))


def fin_colour(look, name, u, v, side):
    """A fin's colour at its own place. The fins in the middle plane: u from the root to the free edge, v from the fin's front to its back. The
    tail's lobes and the paired fins: u from the root to the tip, v from the outer (front) edge to the inner (hind) one. Only the broad colour:
    the rays, and the light that comes through, are the shader's."""
    seed = {"dorsal1": 1, "dorsal": 2, "anal": 3, "pectoral": 4, "pelvic": 5, "tail": 6}[name]
    p = np.stack([u * 1.6, v, np.full_like(u, seed * 3.7)], -1)
    mid = fbm(p * 4, 3, 20 + seed)
    c = FIN[look] * (1 + .20 * mid)[..., None]
    if look == "golden":
        if name == "tail":
            c = _mix(c, INK * 2, .9 * step(.80, .93, u + .03 * mid))           # the lobes' tips
        if name in ("pectoral", "pelvic"):
            c = c * 1.05
        return np.clip(c, .006, .85)
    if name == "dorsal1":
        c = c * (1 - .35 * u)[..., None]                                       # the spines' webs: dusky, darker to the edge
    elif name == "dorsal":
        lobe = step(.52, .40, v) * step(.04, .12, v)                           # the sickle lobe (the rays in front of the low part): dark, its tip white
        c = _mix(c, FIN[look] * .40, .8 * lobe * step(.15, .5, u))
        c = _mix(c, np.array([.80, .80, .76]), step(.75, .95, u) * step(.12, .07, np.abs(v - .286)))
        c = _mix(c, FIN[look] * 1.5, .5 * step(.50, .62, v) * (1 - u))         # the low part: paler, clear
    elif name == "anal":
        lobe = step(.50, .38, v) * step(.04, .12, v)
        c = _mix(c * 1.6, np.array([.42, .43, .40]), .60 * lobe * step(.80, .97, u))      # paler than the dorsal, a white-tipped lobe
    elif name == "tail":
        c = _mix(c * 1.3, np.array([.17, .17, .10]), .40 * step(.15, .6, u))     # dusky, a little yellow in it, paler up the middle of each lobe
        c = c * (1 - .55 * step(.30, .0, v) * step(.1, .4, u))[..., None]        # the outer edges dark
        c = _mix(c, INK * 1.5, .90 * np.maximum(step(.70, .98, v) * step(.35, .50, u), .8 * step(.90, 1.0, u)))      # the hind edge and the tips black
    elif name == "pectoral":
        c = _mix(c, np.array([.045, .054, .056]), .85 + 0 * u)                  # its front edge, rays and smudge; between them the shader shows the flank
        c = c * (1 - .75 * np.maximum(step(.40, .0, v), step(.10, .0, u)))[..., None] * (1 - .25 * step(.5, 1.0, u))[..., None]      # its front edge dark, the sickle's tip thin
    elif name == "pelvic":
        c = _mix(c, np.array([.40, .41, .38]), .8 + 0 * u)                       # pale, under the white belly
    return np.clip(c, .006, .85)
