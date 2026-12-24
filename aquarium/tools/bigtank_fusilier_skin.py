"""The fusilier's skin as maps, and the colours of its fins, in two looks on the one body: `yellowback` (Caesio xanthonota: the nape, the back
and the whole tail yellow, the yellow coming down to cover the stalk; a blue flank under it with a violet cast, going to silver-white; the head
violet above and pale below; the pectoral's root black) and `bluegold` (Caesio caerulaurea: a blue-green back, a gold stripe along the upper
flank just above the lateral line with a light blue line either side of it, blue-silver below, a black streak down each lobe of the tail).

Second round (24 Dec; the first read as a toy). What is measured, off the pictures named in bigtank_fusilier.py:
- the yellow, in three pictures (a flash, open water, a school): hue 60 to 78 degrees, saturation 0.80 to 0.99, and NOT bright: 0.54 to 0.59 of
  white in the two that are not burnt out. The first round's albedo (.90, .60, .01) came out of the engine at 0.86 of white with a saturation of
  0.50: the tank's lamps on a near-white paint ran it up the tone curve's shoulder, which bleaches, and the bleaching hid what the lamps do to a
  yellow: they are cyan-white (measured off the second round's first still: 0.59 of an albedo's red comes back for 1.14 of its green), so
  (.56, .385, .004) came out lime, hue 72. red is 1.95 times green, which those
  lamps bring to equal parts, hue 60: (.80, .41, .002), which was hue 58 but pale (0.54); and so a third darker, YELLOW (.54, .275, .001).
- the yellow's lower edge: it follows the lateral line, 0.012 under it, up to the nape at 0.105 of the length, and is ragged by the scale: it
  goes from yellow to blue over about three rows, each scale a little ahead of or behind the next (third round: scales wholly yellow or not were a
  torn edge). Where it lies differs a little from fish to fish: the shader's (Fin.w).
- the scales: about 60 along the lateral line (0.0093 of the length each), in rows round the body (30 from the belly's middle to the back's),
  each a shallow ramp that ends in a curved hind edge over the next, and each with its own brightness, roughness and tilt.
- the eye: 0.052 of the length across. A black pupil 0.6 as wide, a little forward of the middle; a thin pale-blue ring round it, half of it in
  the shade of the brow; the rest as dusky as the head; one small soft catch-light.
- the head: violet over the snout and above the eye, pale blue-silver on the cheek, white under. The gill cover's edge is a soft shade.

Three maps, as the trevally has them and in the order the mesh's `skin` counts them: the flanks (up across, along down), the belly and the
back (right across). Every pattern is worked out in the round, so the maps meet without a seam: and nothing in them is finer than two texels,
because two maps cannot agree about what falls between their texels (the first round's scales were a third of a texel: bigtank_jack_check
`seam` found them as 0.06 steps at the joins). The maps are painted at twice their size and averaged down. Along the two joins themselves (62
degrees up and down from level) the scales' own colour fades to a third; their relief, roughness and mirror stay.

With the colour and the relief come `silver` (how much of a mirror the skin is at each place: the surface sheet's blue channel) and `gloss`
(what a scale takes off or adds to the roughness; on the eye, -1: smooth and wet, which the shader reads as an eye). The belly, the cheeks and
the lower flank are a silver fish's mirror; the blue flank half so; the yellow, the gold stripe and the dark of the back are pigment.
"""
from __future__ import annotations

import functools

import numpy as np

from aquarium.tools.bigtank_fusilier import END, HALF, LENGTH, Form, step
from aquarium.tools.bigtank_shark_skin import _line, _mix, fbm

LOOKS = ("yellowback", "bluegold")
YELLOW = np.array([.500, .290, .001])
# (24 Dec, the lead: both colours too pale in the group. Measured down the sides of the school of 321915103, light: the flank (.002, .07 .. .14,
# .55 .. .60), next to no red at all, where ours had .20 to .36 of it, the lit water in its mirror; the yellow's hue 73 degrees at the stalk, 100 to
# 120 over the back, 146 at the nape, 175 along the blue; the belly a dull (.01, .10, .20). So the blue is pigment and the mirror begins under it)
GREEN = np.array([.110, .240, .018])              # the yellow along the blue's edge, and over the nape
OLIVE = np.array([.300, .175, .004])               # the ridge of the back and the nape's shade
BLUE = np.array([.006, .085, .520])                # the flank's band under the yellow, lit
VIOLET = np.array([.060, .130, .440])              # what the band goes to lower down
UNDER = np.array([.360, .420, .520])               # the silver's own paint (the shader takes most of it away and gives the mirror instead)
HEAD = np.array([.170, .110, .330])                # over the snout and above the eye
CHEEK = np.array([.270, .340, .480])
LIP = np.array([.300, .220, .300])
TEAL = np.array([.008, .120, .230])                # the blue-and-gold's back
NAPE = np.array([.010, .060, .110])                # ... and its ridge
SEA = np.array([.010, .130, .500])                 # ... and its flank under the stripe
GOLD = np.array([.540, .300, .002])
SKY = np.array([.150, .500, .800])                 # the light lines beside the stripe
INK = np.array([.012, .013, .015])
PITCH, ROWS = .0093, 30                            # a scale's length; the rows from the belly's middle to the back's
JOIN = np.radians(62)                              # where the flanks' map meets the back's and the belly's (bigtank_fusilier.shape)


def _hash(a, b, seed):
    """0..1 for a pair of whole numbers."""
    h = np.sin(a * 127.1 + b * 311.7 + seed * 74.7) * 43758.5453
    return h - np.floor(h)


def scales(form, x, y, s, pitch=PITCH, rows=ROWS, start=.165):
    """The scales at points of the skin: (how far through its scale a point is from the front, 0..1; across it, -.5..5; two numbers of the
    scale's own, 0..1; how much there is of scales here)."""
    phi = np.arctan2((y - form.mid(s)) / form.high(s), np.abs(x) / form.wide(s))       # -90 degrees the belly's middle, 90 the back's
    v = phi / (np.pi / 2) * rows
    row = np.floor(v)
    b = v - row - .5
    w = s / pitch + .5 * (row % 2) + .30 * (2 * b) ** 2                # the hind edge is an arc: furthest back in the row's middle
    k = np.floor(w)
    here = step(start, start + .060, s + .25 * np.abs(y)) * step(END - .010, END - .055, s)            # (none on the stalk: the tail has none)
    return w - k, b, _hash(k, row, 1), _hash(k, row, 2), here, phi


def _eye(k, x, y, s, form):
    """(how much of an eye, its colour, its dome 0..1, its ring) at points of the skin."""
    ex, ey, er = k.eye
    dy, ds = (y - ey) / er, (s - ex) / er
    q = np.hypot(ds, dy)
    eye = step(1.03, .97, q) * (np.abs(x) > .3 * form.wide(s))
    # (the head still of the second round: a pale iris out to the rim was a doll's eye. In the picture the pupil is half the eye, the bright
    # ring round it is narrow, and the rest of the iris is as dark as the head and goes into it)
    # (third round: still a cartoon's: a wide bright ring. Now a thin one, and half of it in the brow's shade)
    p = np.hypot(ds + .06, dy + .02)                                   # from the pupil's middle
    iris = np.array([.060, .062, .130]) * (1 - .45 * step(.05, .85, dy))[..., None]                                      # the outer iris: dusky violet-blue
    iris = _mix(iris, np.array([.260, .400, .520]) * (1 - .72 * step(-.25, .55, dy))[..., None], .8 * step(.80, .70, p))        # the bright ring, going out into it
    iris = _mix(iris, np.array([.100, .080, .180]) + 0 * iris, .5 * step(.90, 1.0, q))                                   # the rim
    iris = _mix(iris, INK * .4 + 0 * iris, step(.68, .61, p))                                                            # the pupil
    iris = _mix(iris, np.array([.92, .96, 1.0]) + 0 * iris, .65 * step(1.0, .2, np.hypot(ds - .16, dy - .26) / .15))    # the catch-light
    return eye, iris, np.sqrt(np.maximum(1 - np.minimum(q, 1) ** 2, 0)), _line(q - 1.04, .06)


def _paint(look, form, x, y, s):
    """(colour, relief, silver, gloss) at points of the body's surface."""
    k, gold = form.k, look == "bluegold"
    p = np.stack(np.broadcast_arrays(np.abs(x), y, s), -1)
    big, mid, small = fbm(p * 14, 2, 1), fbm(p * 46, 3, 2), fbm(p * 110, 2, 3)
    s = p[..., 2]
    t = (y - form.mid(s)) / form.high(s)                               # -1 the belly's edge, 1 the back's
    line = np.interp(s, *k.line)                                       # the lateral line's height
    a, b, h1, h2, here, phi = scales(form, x, y, s)
    under = UNDER * (1 + .05 * mid)[..., None]
    if gold:
        # the back blue-green, darker along its ridge; the stripe above the lateral line; blue under it to the middle line, then silver
        c = _mix(TEAL * (1 + .16 * big + .12 * mid)[..., None], NAPE * (1 + .15 * big + .10 * mid)[..., None], step(.55, .95, t))
        at = line + .013 - .010 * step(.26, .16, s)                    # on the head it runs down to the eye's upper rim
        low = step(-.030, -.095, y - at + .004 * big + .008 * (h1 - .5) * here)
        c = _mix(c, SEA * (1 + .14 * big + .10 * mid)[..., None], step(-.004, -.030, y - at) * (1 - low))
        c = _mix(c, _mix(under, SEA * (1 + .08 * mid)[..., None], .80 * step(-.65, -.05, t)), low)
        silver = low * (.60 - .45 * step(-.65, -.05, t)) + .08 * (1 - low) * step(-.004, -.030, y - at)
        half = .0150 * step(.13, .20, s) * (1 - .35 * step(.60, .80, s))
        for off, wide in ((half + .0045, .0040), (-half - .0065, .0060)):         # the light lines: the lower one the broader
            on = _line(y - at - off, wide) * step(.15, .22, s)
            c = _mix(c, SKY * (1 + .10 * mid)[..., None], .85 * on)
            silver = np.maximum(silver * (1 - on), .35 * on)
        on = step(1.15, .80, np.abs(y - at + .004 * (h1 - .5) * here) / np.maximum(half, 1e-4)) * step(.13, .19, s)
        c = _mix(c, GOLD * (1 + .14 * mid)[..., None], .95 * on)
        silver = silver * (1 - on)
    else:
        # the yellow of the nape and the back, down to cover the stalk, its edge following the lateral line and ragged by the scale; the blue
        # band under it, violet as it goes down; then silver
        edge = line - .012 - .040 * step(.62, .78, s) + .010 * step(.20, .10, s) + .005 * big
        yel = step(-.017, .013, y - edge - .008 * (h1 - .5) * here - .003 * mid)
        d = (edge - y) / (.068 + .032 * step(.20, .45, s))            # 0 at the yellow's edge, 1 the band's depth below it
        blue = step(1.55, .55, d)
        band = _mix(BLUE * (1 + .14 * big + .10 * mid)[..., None], VIOLET * (1 + .10 * mid)[..., None], step(.15, 1.0, d))
        c = _mix(under, band, blue)
        gold_ = _mix(YELLOW * (1 + .08 * big + .06 * mid)[..., None], GREEN * (1 + .10 * mid)[..., None],
                     np.maximum(.80 * step(.055, .0, y - edge) * step(.70, .50, s), .50 * step(.42, .14, s)))          # green to the blue and to the nape
        c = _mix(c, gold_, yel)
        c = _mix(c, OLIVE * (1 + .10 * mid)[..., None], (.55 * step(.72, 1.0, t) + .30 * step(.24, .12, s)) * yel)    # the ridge; the nape duller
        silver = (1 - yel) * (.80 - .74 * blue) * (1 - .45 * step(-.25, -.85, t))      # the belly is white skin as much as mirror
    # the head: violet over the snout and above the eye, to pale blue-silver on the cheek and white under; the body's colours come in behind it
    ex, ey, er = k.eye
    head = step(.215, .120, s - .10 * (y - ey)) if gold else step(.250, .150, s + 1.6 * np.maximum(y - ey, 0) - .25 * np.minimum(y - ey, 0))
    tone = step(ey - er * 1.5, ey + er * .9, y)
    skin = _mix(_mix(under, CHEEK * (1 + .06 * mid)[..., None], step(-.085, -.035, y - ey)), (TEAL * 1.1 if gold else HEAD) * (1 + .10 * big + .08 * mid)[..., None], tone)
    c = _mix(c, skin, head)
    silver = silver * (1 - head) + head * (.75 * (1 - tone))
    lips = step(.050, .012, s) * step(-.034, -.012, y) * step(.034, .016, y)
    c = _mix(c, LIP * (1 + .08 * mid)[..., None], .65 * lips)
    silver = silver * (1 - .8 * lips)
    # scales: each a shallow ramp up to a curved hind edge; a thin shade under that edge, a thin light on it; no two alike. Their colour fades
    # along the maps' joins (the note at the top)
    fade = here * (1 - .67 * np.exp(-((np.abs(phi) - JOIN) / .11) ** 2))
    c = c * (1 + fade * (.10 * (h1 - .5) - .13 * np.exp(-(a / .16) ** 2) + .07 * np.exp(-((1 - a) / .18) ** 2)))[..., None]
    relief = .00012 * mid + here * (.00042 * a ** 1.4 + .00030 * (h2 - .5) * b)
    silver = silver * (1 - .12 * here * h2)
    gloss = here * (.10 * (h1 - .5) - .08 * np.exp(-((1 - a) / .25) ** 2))
    # the lateral line: a fine dark seam
    on = _line(y - line, .0014) * step(.235, .255, s) * step(END + .005, END - .015, s) * step(.85, .60, np.abs(t))
    c = c * (1 - .22 * on)[..., None]
    relief = relief - on * .00012
    # the gill cover: its hind edge no more than a soft shade and a soft change of slope (first round: a ruled line down the head)
    d = s - form.cover(y)
    band = step(-.095, -.055, y) * step(.070, .030, y)
    c = c * (1 - .12 * np.where(d < 0, np.exp(d / .004), np.exp(-d / .012)) * band)[..., None]
    relief = relief + .0005 * np.where(d < 0, np.exp(d / .020), np.exp(-d / .006)) * band
    # the pectoral's root: black, the fusiliers' mark. It is in the fin's armpit, so what shows past a folded fin is a small dusky patch (a round
    # black spot was a button)
    at, up, r = k.spot
    spot = step(1.25, .70, np.hypot((s - at) * .8, (y - up) * 1.9) / r) * (np.abs(x) > .5 * form.wide(s))
    c = _mix(c, INK, .45 * spot)
    silver = silver * (1 - .6 * spot)
    # the eye
    eye, iris, dome, ring = _eye(k, x, y, s, form)
    c = _mix(c * (1 - .30 * ring)[..., None], iris, eye)
    silver = silver * (1 - eye) * (1 - ring)
    relief = relief * (1 - eye) + .0030 * eye * dome - .0003 * ring
    gloss = gloss * (1 - eye) - eye
    # the mouth: small, at the snout's tip, slanting down and back from it; the lower jaw's tip a little ahead
    (a0, b0), (a1, b1) = k.mouth
    u = np.clip((s - a0) / (a1 - a0), 0, 1)
    d = y - (b0 + (b1 - b0) * u ** 1.15)
    slit = _line(d, .0016) * step(a0 - .004, a0 + .004, s) * step(a1 + .004, a1 - .008, s)
    c = _mix(c, INK * 3, .55 * slit)
    relief = relief - .0006 * slit
    # the snout's very tip and the tail's stalk are one colour all the way round: the body there is only a few texels across on any map, and
    # the three maps cannot agree about anything finer than that (bigtank_jack_check `seam`)
    stalk = (GOLD * .55 + TEAL * .45) if gold else YELLOW
    c = _mix(c, stalk * (1 + .06 * mid)[..., None], step(.735, .775, s))
    silver = silver * step(.775, .735, s)
    tip = LIP if not gold else TEAL * 1.2
    c = _mix(c, tip + 0 * c, step(.010, .004, s))
    silver = silver * step(.004, .010, s)
    return np.clip(c, .004, .95), relief, np.clip(silver, 0, 1), np.clip(gloss, -1, 1)


@functools.lru_cache(4)
def maps(look="yellowback", px=1024, over=2, body=None, paint=None):
    """(maps 3 x h x w x 3, relief 3 x h x w, silver 3 x h x w, gloss 3 x h x w); the pixels are square. Painted `over` times as fine and
    averaged down. body, paint: another fish's form and half-width of map, and its own _paint (bigtank_sardine_skin.py)."""
    form, half = body or (Form("yellowback"), HALF)
    paint, w = paint or _paint, int(px * 2 * half / LENGTH)
    n, m = px * over, w * over
    a = ((np.arange(m) + .5) / m * 2 * half - half)[None]
    s = np.broadcast_to(np.clip((np.arange(n) + .5) / n * LENGTH, .0005, .999)[:, None], (n, m))
    a = np.broadcast_to(a, (n, m))
    # Beyond its own strip of the skin (the join and two degrees over it) a map carries on the colour it has there. It went on round the body: the
    # back's map had the white flank just beside a back 4 texels wide, and at the outline the sampler took it in: white flecks along the sardine
    out, over_ = [], JOIN + np.radians(2)
    x_most, y_most = form.wide(s) * np.cos(2 * JOIN - over_) ** (2 / form.square(s)), form.high(s) * np.sin(over_) ** (2 / form.square(s))
    x_most = np.minimum(x_most * 1.06, form.wide(s))
    for skin in range(3):
        if skin == 0:
            y = np.clip(a, form.mid(s) - y_most, form.mid(s) + y_most)
            x = form.out(y, s)
        else:
            x = np.clip(a, -x_most, x_most)
            y = form.height(x, s, -1 if skin == 1 else 1)
        out.append([q.reshape((px, over, w, over) + q.shape[2:]).mean((1, 3)) for q in paint(look, form, x, y, s)])
    return tuple(np.stack([o[i] for o in out]).astype(np.float32) for i in range(4))


FIN = {"yellowback": {"dorsal": np.array([.500, .255, .003]), "anal": np.array([.420, .440, .440]), "tail": np.array([.500, .290, .001]),
                      "pectoral": np.array([.050, .110, .330]), "pelvic": np.array([.460, .480, .500])},
       "bluegold": {"dorsal": np.array([.100, .240, .280]), "anal": np.array([.420, .440, .460]), "tail": np.array([.180, .320, .420]),
                    "pectoral": np.array([.050, .110, .330]), "pelvic": np.array([.460, .480, .500])}}
# (the pectoral lies on the flank: what shows through it is the flank, not the water, so it is solid and wears the flank's own colour)
SOLID = {"dorsal": .75, "anal": .45, "tail": .62, "pectoral": 1.0, "pelvic": .45}       # how solid a fin's web is at its free edge (its root is skin: 1)


def fin_colour(look, name, u, v, side):
    """A fin's colour, and fourth how solid it is there (1 opaque; less, the water shows through its web). The fins in the middle plane: u from
    the root to the free edge, v from the front to the back. The tail's lobes and the paired fins: u from the root to the tip, v from the outer
    (front) edge to the inner (hind) one."""
    seed = {"dorsal": 2, "anal": 3, "pectoral": 4, "pelvic": 5, "tail": 6}[name]
    p = np.stack([u * 1.6, v, np.full_like(u, seed * 3.7)], -1)
    mid, small = fbm(p * 4, 3, 20 + seed), fbm(p * 24, 2, 30 + seed)
    c = FIN[look][name] * (1 + .14 * mid + .06 * small)[..., None]
    solid = 1 - (1 - SOLID[name]) * step(.0, .45, u)
    if name == "tail":
        if look == "bluegold":
            # the black streak down the middle of each lobe, widening to the tip; the lobe's edges pale
            # (the fin has four points across: the streak is its two middle ones, or it is lost between them)
            on = step(.45, .30, np.abs(v - .5)) * step(.02, .16, u)
            c = _mix(c, INK * 2, .92 * on)
            solid = np.maximum(solid, .9 * on)
        else:
            # yellow to the tips, the hind edge of each lobe dark (262140489), the leading ray a little, the tips a little dusky and green
            c = c * (1 - .18 * step(.24, .0, v) - .25 * step(.55, 1.0, u) - .42 * step(.68, 1.0, v) * step(.10, .35, u))[..., None]
            solid = np.maximum(solid, .85 * step(.34, .0, v))
    elif name == "dorsal" and look == "yellowback":
        c = c * (1 - .20 * step(.55, .95, u))[..., None]
    return np.concatenate([np.clip(c, .004, .85), np.clip(solid, 0, 1)[..., None]], -1)
