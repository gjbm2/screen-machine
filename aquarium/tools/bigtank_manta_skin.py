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
    line = at - .016 * 4 * u * (1 - u) + .022 * u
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
        c = c * (1 - .13 * deep * fold)
        relief = relief - .0012 * deep * fold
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
        open_ = (.0050, .0058, .0052, .0044, .0036)[k] if kind == "reef" else .0040          # nearly shut as it cruises: thin lines, the front ones widest
        wide = open_ * np.sqrt(np.clip(4 * u * (1 - u), 0, 1)) + .0010
        slit = step(wide * 1.25, wide * .75, np.abs(d - wide * .3)) * on
        dark = np.maximum(dark, slit)
        flap = np.where(d < 0, np.exp(d / .020), np.exp(-d / .007)) * on            # each flap swells towards its hind edge
        relief = relief + .0065 * flap - .010 * slit
        c = c * (1 - .24 * np.exp(-np.maximum(d, 0) / .012) * (d > 0) * on) * (1 + .10 * np.exp(-((d + .006) / .005) ** 2) * on)      # shadow behind, a pale lip before
        pleat = np.sin(2 * np.pi * u * 9 + 3.5 * f[.04] + 2 * f[.12]) * np.exp(-((d + .020) / .013) ** 2) * on      # a few soft wrinkles on each flap
        relief = relief + .00022 * pleat
    blot = np.zeros_like(c)

    def spot(px_, pz, r, long=1.0, lean=0.0):
        i0, i1 = np.searchsorted(z[:, 0], [pz - 3 * r * long, pz + 3 * r * long])
        j0, j1 = np.searchsorted(x, [px_ - 3 * r * long, px_ + 3 * r * long])
        q = (slice(i0, i1), slice(j0, j1))
        a, b = X[q] - px_, z[q] - pz
        a, b = a * np.cos(lean) + b * np.sin(lean), (b * np.cos(lean) - a * np.sin(lean)) / long
        blot[q] = np.maximum(blot[q], step(1.35, .75, np.hypot(a, b) / r + .09 * f[.014][q] + .05 * f[.005][q]))

    if kind == "reef":
        for _ in range(34):
            spot(rng.normal(0, .020), rng.uniform(.27, .43), rng.uniform(.003, .009), rng.uniform(1.2, 2.2), rng.normal(0, .3))
        for _ in range(120):
            a, b = rng.normal(0, .22), rng.normal(.66, .075)
            if TRAIL(min(abs(a), .9)) - b > .05:
                spot(a, b, rng.uniform(.004, .0115), rng.uniform(1, 1.5), rng.uniform(-.6, .6))
        hem = .55 * step(.84, 1.0, v + .03 * f[.04]) * step(.10, .3, s) + .85 * step(.66, .92, s + .03 * f[.04] + .02 * f[.12] + .10 * (v - .5))
        mouth = .30 * step(.05, .0, z - lead) * step(.17, .10, s)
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
    relief = relief + .006 * fin + .0006 * pleats * fin
    c = c * (1 - .05 * fin * (.5 + .5 * pleats)) * (1 - .35 * np.exp(-((np.hypot((s - .036) / .036, (z - .925) / .070) - 1) / .09) ** 2) * step(.8, .88, z))
    vent = np.exp(-(s / .0045) ** 2) * step(.835, .85, z) * step(.905, .885, z)
    c, relief = c * (1 - .7 * vent), relief - .004 * vent
    belly = np.clip(c, .01, .85)[..., None] * tint * (1 - dark[..., None] * np.array([.955, .975, .97]))

    # ---------------------------------------------------------------- the back
    c = .032 + .006 * f[.12] + .004 * f[.04] + .003 * f[.014]
    if kind == "reef":                                                      # a pale Y: the shoulder patches run back and fade
        bar = np.exp(-((z - (.17 + .45 * np.maximum(s - .13, 0))) / .045) ** 2) * step(.07, .13, s) * step(.42, .24, s + .02 * f[.04])
        bar = bar * 1.15 + .50 * np.exp(-((s - .17 + .1 * z) / .05) ** 2) * step(.2, .3, z) * step(.55, .35, z)
        bar = bar * (.75 + .35 * step(.30, .10, s))                        # brightest by the middle, where the two nearly meet
    else:                                                                   # crisp white triangles with a dark T between
        bar = step(.012, -.012, np.abs(z - (.185 + .30 * (s - .10))) - .055 * step(.40, .16, s) + .01 * f[.04]) * step(.075, .095, s) * step(.42, .36, s)
    c = c + .40 * bar * (.85 + .12 * f[.04]).clip(0, 1.2) + .05 * step(.93, 1.0, v) * step(.3, .8, s)
    # a faint pale chevron across the wings, from the root of the tail forward and out; on the oceanic kind two white marks at the tail's root
    chev = np.exp(-((z - (.70 - .30 * s)) / (.035 + .05 * s)) ** 2) * step(.05, .16, s) * step(.80, .45, s)
    c = c + (.075 if kind == "reef" else .030) * chev * (1 + .4 * f[.12]).clip(0, 2)
    if kind == "oceanic":
        c = c + .38 * step(.012, -.010, np.abs(z - (.80 - .55 * s)) - .022 + .006 * f[.04]) * step(.025, .04, s) * step(.15, .12, s)
    c = c * (1 + .22 * np.clip(f[.35], -1.5, 2)) + .0025 * grain                             # the sheen is uneven: lighter and darker reaches
    drip = _lines(rng, (h, w), bl, 60, (.05, .22), (0.0, .10), where=lambda a, b: onbody(a, b) and b > .30, bend=.25)
    c = c * (1 - .55 * drip.clip(0, 1))                                                      # dark streaks running back, as if it had been dripped on
    scar = _lines(rng, (h, w), bl, 90, (.01, .06), where=onbody)                             # and pale scars, thickest toward the wing tips
    c = c + (.035 + .07 * step(.45, .85, s)) * scar.clip(0, 1)
    back = np.clip(c, .008, .7)[..., None] * [.95, .99, 1.05]
    rough = .0005 * f[.04] + .00016 * f[.014] + .00005 * f[.005] + .00010 * rays + .002 * np.exp(-(s / .012) ** 2) * step(.2, .5, z)
    rough = rough + .00004 * grain - .0003 * scar.clip(0, 1)
    return {"belly": (belly.astype(np.float32), relief.astype(np.float32)), "back": (back.astype(np.float32), rough.astype(np.float32))}
