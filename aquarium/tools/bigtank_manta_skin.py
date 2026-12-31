"""The manta's skin as maps: colour and relief of the belly and the back, laid flat on the animal as seen from below or above.

Drawn from photographs (iNaturalist observations 4646080, 338015344, 327460329 for the reef manta; 296014943, 51674870 for the oceanic one):
a swollen throat with five long, bowed gill flaps a side, creased at its rim; pleated pelvic fins and a vent at the tail; faint fin rays.
`oceanic`: black round the mouth, a ragged dark V along the trailing edge, dark blots behind the last gills, a cluster of spots mid belly.
`reef`: a pale mouth, dark flecks between the gills and round spots scattered over the hind belly, only the tips and hem grey.

Close to, no skin is even (the same photographs, and 190114411, 239385771, 329159206): cloudy grey smudges and a warm film in patches, fine
scratches, the ovals remoras leave, the fin's rays showing through, a grain of denticles. The closed gill slits are thin lines with a pale lip
on a slightly raised, paler basket; behind the mouth is a smooth pale lip and two creases. The back has drip-like dark streaks and pale scars.
"""
from __future__ import annotations

import functools

import numpy as np
from scipy.ndimage import gaussian_filter

from aquarium.tools.bigtank_manta import HALF, LEAD, TRAIL

LENGTH = 1.02                                  # of the map along the body, from the snout; across it is -HALF..HALF
GILLS = [(.135, .072, .222), (.195, .066, .228), (.255, .061, .222), (.313, .057, .206), (.366, .054, .178)]     # z, inner x, outer x


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _field(rng, shape, size):
    """Soft random relief of about `size` pixels, spread 1."""
    k = max(int(size / 4), 1)
    g = gaussian_filter(rng.normal(0, 1, (shape[0] // k + 9, shape[1] // k + 9)), size / k / 2.2)
    y, x = np.arange(shape[0]) / k, np.arange(shape[1]) / k
    i, j = y.astype(int), x.astype(int)
    u, v = (y - i)[:, None], (x - j)[None]
    g = (g[i][:, j] * (1 - v) + g[i][:, j + 1] * v) * (1 - u) + (g[i + 1][:, j] * (1 - v) + g[i + 1][:, j + 1] * v) * u
    return g / g.std()


def _streaks(rng, shape, across, along):
    """Soft random relief stretched fore and aft: `across` and `along` pixels, spread 1. Its ridges are the back's drips and brushed streaks."""
    k = max(int(along / 6), 1)
    g = gaussian_filter(rng.normal(0, 1, (shape[0] // k + 3, shape[1])), (along / k, across))
    y = np.arange(shape[0]) / k
    i, u = y.astype(int), (y - y.astype(int))[:, None]
    g = g[i] * (1 - u) + g[i + 1] * u
    return (g / g.std()).astype(np.float32)


def _lines(rng, shape, bl, n, long=(.02, .12), lean=(0.0, 3.2), where=None, bend=.6):
    """Thin scratches: `n` of them, each `long` body lengths, leaning `lean` (mean, spread; radians from fore and aft), drawn one pixel wide and
    softened. `where(x, z)` -> bool keeps a scratch's start on the animal. Row 0 is the snout, column 0 the left tip."""
    h, w = shape
    out = np.zeros(shape, np.float32)
    done = 0
    while done < n:
        x0, z0 = rng.uniform(-HALF, HALF), rng.uniform(.02, LENGTH - .04)
        if where is not None and not where(x0, z0):
            continue
        done += 1
        m = int(rng.uniform(*long) * bl * 2) + 2
        a = rng.normal(*lean) + np.cumsum(rng.normal(0, bend / m ** .5, m)) * .25
        j = (x0 + HALF) * bl + np.cumsum(np.sin(a)) * .5
        i = z0 * bl + np.cumsum(np.cos(a)) * .5
        ok = (i >= 0) & (i < h - 1) & (j >= 0) & (j < w - 1)
        fade = np.sin(np.linspace(0, np.pi, m)) ** .5 * rng.uniform(.35, 1.0)
        np.maximum.at(out, (i[ok].astype(int), j[ok].astype(int)), fade[ok].astype(np.float32))
    return gaussian_filter(out, .75) * 1.9


def barrel(s, z):
    """The throat's swelling, 0..1: how far a point is inside its oval."""
    rim = .235 * np.sqrt(np.clip(1 - ((z - .20) / .27) ** 2, 0, 1))
    return step(1.0, .0, np.hypot(s / .245, (z - .20) / .27) ** 2.2) * (rim > 0)


def gill(s, z, k):
    """(distance behind gill k's slit, 0..1 along it from the inner end, inside its length)"""
    at, a, b = GILLS[k]
    u = (s - a) / (b - a)
    line = at - .024 * 4 * u * (1 - u) + .030 * u
    return z - line, u, step(-.02, .10, u) * step(1.02, .90, u)


@functools.lru_cache(4)
def maps(kind="reef", px=2048, seed=3):
    """{"belly", "back"} -> (colour h x w x 3, relief h x w in body lengths); row 0 the snout, column 0 the left wing tip."""
    w, h = px, int(px * LENGTH / (2 * HALF))
    rng = np.random.default_rng(seed)
    x = (np.arange(w) + .5) / w * 2 * HALF - HALF
    z = ((np.arange(h) + .5) / h * LENGTH)[:, None]
    X, s, z = np.broadcast_to(x, (h, w)), np.broadcast_to(np.abs(x), (h, w)), np.broadcast_to(z, (h, w))
    bl = w / (2 * HALF)                                                    # pixels per body length
    f = {q: _field(rng, (h, w), q * bl) for q in (.35, .12, .04, .014, .005)}
    lead, trail = LEAD(np.minimum(s, HALF)), TRAIL(np.minimum(s, HALF))
    v = (z - lead) / np.maximum(trail - lead, 1e-3)
    root = step(.16, .40, s)
    fan = np.arctan2(z - .42, np.maximum(s - .06, 1e-3))                   # the fin's rays fan out from the shoulder to the margin, uneven in strength
    rays = np.sin(170 * fan + 2.0 * f[.35]) * root * (.55 + .45 * np.clip(f[.04], -1, 1)) * step(1.0, .9, v)

    # ---------------------------------------------------------------- the belly
    grain = gaussian_filter(rng.normal(0, 1, (h, w)).astype(np.float32), .8) * 2.3           # the denticles: a pixel or two across
    onbody = lambda a, b: abs(a) < HALF * .97 and LEAD(abs(a)) + .01 < b < TRAIL(abs(a)) - .01
    wing = step(.12, .34, s)
    cloud = np.clip(.55 * f[.35] + .45 * f[.12] + .15, 0, 2.2)                                # grey smudges, more of them out on the wings
    film = np.clip(.7 * _field(rng, (h, w), .22 * bl) + .5 * f[.12] - .35, 0, 1.6)           # a warm film that grows on it in patches
    c = .68 + .020 * f[.12] + .020 * f[.04] + .012 * f[.014] + .012 * grain
    c = c * (1 - (.045 + .10 * wing) * cloud) * (1 - .05 * film) * (1 + .009 * rays)
    relief = .0005 * f[.04] + .00014 * f[.014] + .00010 * rays + .00004 * f[.005] + .00003 * grain
    tint = np.stack([1 + .02 * f[.12] + .035 * film, np.ones_like(c), .95 - .01 * f[.12] - .06 * film], -1)
    scratch = _lines(rng, (h, w), bl, 150, where=onbody)                                    # dark and pale scratches, any way round
    pale = _lines(rng, (h, w), bl, 70, (.015, .07), where=onbody)
    c = c * (1 - .20 * scratch.clip(0, 1)) * (1 + .10 * pale.clip(0, 1))
    relief = relief - .00035 * scratch.clip(0, 1)
    c = c * (1 - .035 * np.exp(-(s / .0035) ** 2) * step(.44, .50, z) * step(.84, .78, z))   # the faint seam down the middle of the belly
    for _ in range(5):                                                                       # where remoras have ridden: a pale oval, ribbed across
        a0, b0, q0 = rng.normal(0, .10), rng.uniform(.30, .72), rng.normal(0, .4)
        u1 = (X - a0) * np.cos(q0) + (z - b0) * np.sin(q0)
        v1 = (z - b0) * np.cos(q0) - (X - a0) * np.sin(q0)
        oval = step(1.15, .7, np.hypot(u1 / .013, v1 / .030))
        c = c * (1 + oval * (.045 + .035 * np.sin(2 * np.pi * v1 / .0042)))
        relief = relief + .00018 * oval * np.sin(2 * np.pi * v1 / .0042)
    # behind the mouth: a smooth pale lip, then two creases across the throat
    back_of = z - lead
    chin = step(.17, .12, s)
    lipband = step(.0, .008, back_of) * step(.034, .022, back_of) * chin
    c = c * (1 + .07 * lipband)
    relief = relief * (1 - .7 * lipband) + .0016 * lipband
    for at, deep in ((.042, 1.0), (.074, .55)):
        fold = np.exp(-((back_of - at - .006 * np.cos(s * 22) + .003 * f[.12]) / .0035) ** 2) * chin
        c = c * (1 - .05 * deep * fold)                          # faint: at .13 and a deeper groove the first read as a painted bar behind the lip
        relief = relief - .0005 * deep * fold
    # the gill basket: the flaps lie on a low, paler swelling
    basket = step(.050, .085, s) * step(.250, .215, s) * step(.105, .135, z) * step(.415, .375, z)
    c = c * (1 + .035 * gaussian_filter(basket.astype(np.float32), .018 * bl))
    relief = relief + .0014 * gaussian_filter(basket.astype(np.float32), .030 * bl)
    # veins: faint pinkish-grey lines where a slow field crosses zero
    c = c * (1 - .06 * np.exp(-(f[.12] / .06) ** 2) * step(.5, .1, s))
    rim = np.hypot(s / .245, (z - .20) / .27)
    c = c * (1 - .09 * np.exp(-((rim - 1) / .06) ** 2) * step(.05, .16, z))        # the crease round the throat
    relief = relief - .0022 * np.exp(-((rim - 1) / .06) ** 2) * step(.05, .16, z) * step(.40, .30, z)
    dark = np.zeros_like(c)
    for k in range(5):
        d, u, on = gill(s, z, k)
        open_ = (.00055, .00065, .0006, .0005, .0004)[k] if kind == "reef" else .0005          # nearly shut as it cruises: thin lines, the front ones widest
        wide = open_ * np.sqrt(np.clip(4 * u * (1 - u), 0, 1)) * (1 + .35 * f[.04].clip(-1.5, 1.5)) + .00035
        slit = step(wide * 1.25, wide * .75, np.abs(d - wide * .3)) * on
        dark = np.maximum(dark, .62 * slit)
        flap = np.where(d < 0, np.exp(d / .020), np.exp(-d / .007)) * on            # each flap swells towards its hind edge
        relief = relief + .0030 * flap - .0035 * slit
        c = c * (1 - .07 * np.exp(-np.maximum(d, 0) / .008) * (d > 0) * on) * (1 + .05 * np.exp(-((d + .006) / .005) ** 2) * on)      # shadow behind, a pale lip before
        pleat = np.sin(2 * np.pi * u * 9 + 3.5 * f[.04] + 2 * f[.12]) * np.exp(-((d + .020) / .013) ** 2) * on      # a few soft wrinkles on each flap
        relief = relief + .00022 * pleat
    blot = np.zeros_like(c)

    def spot(px_, pz, r, long=1.0, lean=0.0, tone=1.0):
        i0, i1 = np.searchsorted(z[:, 0], [pz - 3 * r * long, pz + 3 * r * long])
        j0, j1 = np.searchsorted(x, [px_ - 3 * r * long, px_ + 3 * r * long])
        q = (slice(i0, i1), slice(j0, j1))
        a, b = X[q] - px_, z[q] - pz
        a, b = a * np.cos(lean) + b * np.sin(lean), (b * np.cos(lean) - a * np.sin(lean)) / long
        blot[q] = np.maximum(blot[q], tone * step(1.35, .75, np.hypot(a, b) / r + .16 * f[.014][q] + .06 * f[.005][q]))

    if kind == "reef":
        # Photographs from below (017, 016, 077): few marks, none alike. A handful of dark smears between the two rows of gills, longer than
        # wide and some run together; a loose cluster on the hind belly round the middle; a few small dots out on the wings. Their tones run
        # from near black to a faint grey. (Until 24 Dec: 154 spots of one tone and nearly one size, and it read as a pattern.)
        for _ in range(8):
            spot(rng.normal(0, .017), rng.uniform(.29, .42), rng.uniform(.003, .0085), rng.uniform(1.4, 2.8), rng.normal(0, .25), rng.uniform(.55, 1.0))
        for _ in range(20):
            a, b = rng.normal(0, .085), rng.normal(.655, .055)
            if TRAIL(min(abs(a), .9)) - b > .05:
                spot(a, b, .0028 * (.0145 / .0028) ** rng.uniform(0, 1) ** 1.6, rng.uniform(1, 1.7), rng.uniform(-.8, .8), rng.uniform(.30, 1.0))
        for _ in range(7):
            a, b = rng.uniform(-.55, .55), rng.uniform(.42, .62)
            if TRAIL(min(abs(a), .9)) - b > .04 and b - LEAD(min(abs(a), .9)) > .06:
                spot(a, b, rng.uniform(.0025, .0055), rng.uniform(1, 1.3), rng.uniform(-.6, .6), rng.uniform(.35, .85))
        hem = .55 * step(.84, 1.0, v + .03 * f[.04]) * step(.10, .3, s) + .85 * step(.66, .92, s + .03 * f[.04] + .02 * f[.12] + .10 * (v - .5))
        mouth = .10 * step(.05, .0, z - lead) * step(.17, .10, s)             # the reef manta's lower lip is pale
    else:
        for side in (-1, 1):
            for _ in range(7):
                spot(side * rng.uniform(.07, .16), rng.uniform(.385, .425), rng.uniform(.010, .022), rng.uniform(1, 1.5), rng.uniform(-1, 1))
        for _ in range(17):
            spot(rng.normal(0, .035), rng.uniform(.52, .76), rng.uniform(.008, .017), rng.uniform(1.1, 1.8), rng.normal(0, .5))
        feather = np.sin(2 * np.pi * s * 60 + 2.5 * f[.04]) * .012 + .018 * f[.04] + .012 * f[.014]
        edge = .60 + .05 * np.cos(s * 9) + .22 * step(.20, .0, s)
        hem = .90 * step(-.035, .045, v - edge + feather) * step(.01, .06, s + .3 * (z - .8)) * (1 - .30 * step(.75, 1.0, v))
        hem = np.maximum(hem, .9 * step(.80, .92, s + .02 * f[.04]))
        lip = .066 + .10 * step(.10, .19, s) + .012 * f[.04]
        mouth = .985 * step(.022, -.015, z - lead * .6 - lip) * step(.235, .17, s)
    ink = np.clip(np.maximum(blot * .78, mouth), 0, 1)
    if kind == "reef":                                                      # its margin is a soft grey, cloudy at its inner edge; the oceanic V is black
        c = c * (1 - .62 * np.clip(hem * (.8 + .25 * f[.12]), 0, 1))
    else:
        ink = np.maximum(ink, hem)
    c = c * (1 - ink) + (.035 + .012 * f[.04].clip(-1, 1)) * ink
    # the tail end: two pleated pelvic fins and the vent between them
    fin = step(1.15, .80, np.hypot((s - .036) / .036, (z - .925) / .070))
    pleats = np.sin(2 * np.pi * (s - .036) / .0105)
    pleats = pleats * (.6 + .4 * np.clip(f[.04], -1, 1))                    # a few soft folds, not a ribbed pad
    relief = relief + .0022 * fin + .00022 * pleats * fin
    c = c * (1 - .02 * fin * (.5 + .5 * pleats)) * (1 - .16 * np.exp(-((np.hypot((s - .036) / .036, (z - .925) / .070) - 1) / .09) ** 2) * step(.8, .88, z))
    vent = np.exp(-(s / .0045) ** 2) * step(.835, .85, z) * step(.905, .885, z)
    c, relief = c * (1 - .7 * vent), relief - .004 * vent
    # The rim underneath is dark, as the back is, and greys in over three centimetres: both faces then agree where they meet (the pale beads
    # along the rim at 60 % render size were the belly's white beside the back's black), and a margin that wide is never one pixel.
    edge = step(.020, .0030, np.minimum(z - lead, trail - z)) * step(.185, .215, s)
    c = c * (1 - edge) + .032 * edge
    belly = np.clip(c, .01, .85)[..., None] * tint * (1 - dark[..., None] * np.array([.955, .975, .97]))

    # ---------------------------------------------------------------- the back
    c = .014 + .0015 * f[.12] + .001 * f[.04] + .001 * f[.014]            # near black (.024 came out slate under the tank's lamps, 24 Dec)
    if kind == "reef":
        # Photographs from above (the 24 Dec set, two reef mantas over coral and sand: iNaturalist via ref2/028, 051): the back is near black.
        # Behind the head on each side lies a pale comma: soft and smoky on its outer and front sides, brightest and best defined along its inner
        # and hind edge. A faint pale band runs from the middle of the back out to each wing tip, two soft streaks close in a V on the root of
        # the tail, and the hind half wears a thin grey film torn into dark, drip-shaped gaps.
        # Enlarged (028): each comma is an airbrushed patch with a flat bright core, not a puff: it starts round and brightest near the middle
        # of the back, a third of the way along, and runs out and forward, narrowing and dimming, to the corner of the head, where a small
        # bright spot sits. Its side towards the middle and the head is tight (a centimetre or two); its outer side is smoky and combed into
        # fine fore-and-aft streaks. Behind, from about half way back, the skin is grey, not black, and the black in front runs down into
        # that grey in sharp drips a finger or two wide and a hand or two long.
        ws, wz = s + .005 * f[.12] + .002 * f[.04], z + .005 * np.roll(f[.12], w // 3, 1) + .002 * f[.014]
        comb = _streaks(rng, (h, w), .0016 * bl, .030 * bl)
        q = ((ws - .075) * .53 - (wz - .335) * .85) / .236                                # along the comma: 0 its round hind end, 1 the head's corner
        d = ((ws - .075) * .85 + (wz - .335) * .53) / (1 - .35 * np.clip(q, 0, 1))        # across it, outwards; it narrows forward
        d = d + .030 * (np.clip(q, 0, 1) - .5) ** 2 - .016                               # and bows a little
        across = np.where(d < 0, np.exp(-(np.abs(d) / .034) ** 2.4), np.exp(-(np.abs(d) / .050) ** 2.0))
        along = np.where(q < 0, np.exp(-(np.abs(q) * .236 / .042) ** 2.2), np.where(q > 1, np.exp(-((q - 1) * .236 / .030) ** 2), 1 - .80 * step(.14, .58, q)))
        lobe = across * along * (.90 + .10 * f[.12].clip(-1, 1) + .05 * f[.04].clip(-1, 1))
        lobe = lobe + .40 * np.exp(-((ws - .202) / .013) ** 2 - ((wz - .128) / .011) ** 2)
        t = np.clip((wz - .58) / .36, 0, 1)                                              # the V on the root of the tail
        vee = np.exp(-((ws - (.086 - .070 * t)) / (.024 - .010 * t)) ** 2) * step(.0, .25, t) * step(1.0, .9, t) * (.35 + .65 * t)
        out = np.clip((ws - .08) / .84, 0, 1)                                            # the band out to the wing tip
        band = np.exp(-((wz - (.495 + .03 * out)) / (.040 - .022 * out)) ** 2) * step(.0, .12, out) * (1 - .6 * out)
        run = _streaks(rng, (h, w), .0055 * bl, .060 * bl)                                # the drips: where the black runs back into the grey
        front = .46 + .05 * out + .095 * np.clip(run - .7, 0, 2.2) + .012 * np.clip(run, -1, .7) + .022 * f[.12]            # the grey's ragged front edge
        gaps = step(1.75, 1.95, _streaks(rng, (h, w), .0050 * bl, .045 * bl) + .3 * f[.12])   # and loose drips further back
        film = .030 * step(.0, .010, wz - front) * (1 - .92 * gaps) * step(.86, .55, ws) * (.80 + .20 * f[.12].clip(-1, 1)) * (1 + .18 * comb.clip(-1.5, 1.5))
        bar = np.clip(.68 * lobe + .22 * vee + .07 * band * (.75 + .25 * f[.12].clip(-1, 1)) + film, 0, 1.25)
    else:                                                                   # crisp white triangles with a dark T between
        # Photographs from above (24 Dec set: ref2/131, 126, 119): on each shoulder a white block with clean, slightly ragged edges: its front
        # edge straight across behind the head, its inner edge along the dark middle, and a slanting hind edge from its outer front corner to
        # its inner hind one, with a notch or a dark islet or two; white on the hind part of each wing tip.
        ws, wz = s + .010 * f[.12] + .005 * f[.04] + .002 * f[.014], z + .010 * np.roll(f[.12], w // 5, 1) + .005 * np.roll(f[.04], w // 5, 1) + .002 * f[.014]
        bar = step(.0, .014, wz - .168 - .06 * np.maximum(ws - .13, 0)) * step(.0, .014, ws - .050) * step(.0, .018, (.392 - wz) - 1.17 * (ws - .050))
        bar = bar * (1 - step(2.5, 2.8, f[.014] + .8 * f[.04])) * (1 - .9 * step(1.7, 2.0, np.roll(f[.04], w // 7, 0) + (wz - .30) * 9))
        soft = gaussian_filter(bar.astype(np.float32), .006 * bl)                           # the block's edge is soft over a centimetre or two,
        deep = gaussian_filter(bar.astype(np.float32), .020 * bl)                           # and the white greys towards its edges
        bar = step(.30, .70, soft) * (.66 + .34 * step(.55, .97, deep)) * (.93 + .07 * f[.12].clip(-1.5, 1) + .05 * f[.04].clip(-1.5, 1) + .035 * f[.014].clip(-2, 2) + .025 * f[.005].clip(-2, 2))
        bar = bar + .55 * step(.78, .86, ws) * step(.55, .78, v) * step(.985, .955, v) * step(.935, .90, ws)
    c = c + (.40 if kind == "reef" else .52) * bar * (.82 + .10 * f[.12] + .10 * f[.04]).clip(.45, 1.15) + .010 * step(.90, 1.0, v) * step(.3, .8, s)       # the hind margin: a hint. At .05 it was a pale line on the outline, beaded at 60 % render size
    # a faint pale chevron across the wings, from the root of the tail forward and out; on the oceanic kind two white marks at the tail's root
    chev = np.exp(-((z - (.70 - .30 * s)) / (.035 + .05 * s)) ** 2) * step(.05, .16, s) * step(.80, .45, s)
    c = c + (.020 if kind == "reef" else .030) * chev * (1 + .4 * f[.12]).clip(0, 2)
    if kind == "oceanic":
        c = c + .10 * step(.016, -.010, np.abs(z - (.84 - .55 * s)) - .009 + .006 * f[.04]) * step(.018, .04, s) * step(.095, .065, s)
    c = c * (1 + .14 * np.clip(f[.35], -1.5, 2)) + .0015 * grain                             # the sheen is uneven: lighter and darker reaches
    drip = _lines(rng, (h, w), bl, 60, (.05, .22), (0.0, .10), where=lambda a, b: onbody(a, b) and b > .30, bend=.25)
    c = c * (1 - .55 * drip.clip(0, 1))                                                      # dark streaks running back, as if it had been dripped on
    scar = _lines(rng, (h, w), bl, 55, (.01, .06), where=onbody)                             # and pale scars, thickest toward the wing tips
    c = c + (.020 + .04 * step(.45, .85, s)) * scar.clip(0, 1)
    back = np.clip(c, .006, .7)[..., None] * [.95, .99, 1.05]
    rough = .0005 * f[.04] + .00016 * f[.014] + .00005 * f[.005] + .00010 * rays + .002 * np.exp(-(s / .012) ** 2) * step(.2, .5, z)
    rough = rough + .00004 * grain - .0003 * scar.clip(0, 1)
    return {"belly": (belly.astype(np.float32), relief.astype(np.float32)), "back": (back.astype(np.float32), rough.astype(np.float32))}
