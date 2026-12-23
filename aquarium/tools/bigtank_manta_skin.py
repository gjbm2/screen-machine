"""The manta's skin as maps: colour and relief of the belly and the back, laid flat on the animal as seen from below or above.

Drawn from photographs (iNaturalist observations 4646080, 338015344, 327460329 for the reef manta; 296014943, 51674870 for the oceanic one):
a swollen throat with five long, bowed gill flaps a side, creased at its rim; pleated pelvic fins and a vent at the tail; faint fin rays.
`oceanic`: black round the mouth, a ragged dark V along the trailing edge, dark blots behind the last gills, a cluster of spots mid belly.
`reef`: a pale mouth, dark flecks between the gills and round spots scattered over the hind belly, only the tips and hem grey.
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
    rays = np.sin(2 * np.pi * (s * 46 + 1.2 * f[.35] + v * 5)) * root * step(1.02, .75, v)

    # ---------------------------------------------------------------- the belly
    c = .66 + .035 * f[.12] + .025 * f[.04] + .015 * f[.014] + .02 * f[.35]
    relief = .0005 * f[.04] + .00012 * f[.014] + .00009 * rays + .00003 * f[.005]
    tint = np.stack([1 + .02 * f[.12], np.ones_like(c), .95 - .01 * f[.12]], -1)
    # veins: faint pinkish-grey lines where a slow field crosses zero
    c = c * (1 - .06 * np.exp(-(f[.12] / .06) ** 2) * step(.5, .1, s))
    rim = np.hypot(s / .245, (z - .20) / .27)
    c = c * (1 - .09 * np.exp(-((rim - 1) / .06) ** 2) * step(.05, .16, z))        # the crease round the throat
    relief = relief - .0022 * np.exp(-((rim - 1) / .06) ** 2) * step(.05, .16, z) * step(.40, .30, z)
    dark = np.zeros_like(c)
    for k in range(5):
        d, u, on = gill(s, z, k)
        wide = (.0085 if kind == "reef" else .0045) * np.sqrt(np.clip(4 * u * (1 - u), 0, 1)) + .0012
        slit = step(wide * 1.25, wide * .75, np.abs(d - wide * .3)) * on
        dark = np.maximum(dark, slit)
        flap = np.where(d < 0, np.exp(d / .020), np.exp(-d / .007)) * on            # each flap swells towards its hind edge
        relief = relief + .0065 * flap - .010 * slit
        c = c * (1 - .26 * np.exp(-np.maximum(d, 0) / .012) * (d > 0) * on) * (1 + .05 * np.exp(-((d + .008) / .006) ** 2) * on)
        pleat = np.sin(2 * np.pi * u * 13 + 2 * f[.04]) * np.exp(-((d + .026) / .016) ** 2) * on
        relief = relief + .0005 * pleat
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
        hem = .55 * step(.86, 1.0, v + .03 * f[.04]) * step(.10, .3, s) + .75 * step(.74, .93, s + .02 * f[.04] + .10 * (v - .5))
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
        lip = .055 + .10 * step(.10, .19, s) + .012 * f[.04]
        mouth = .93 * step(.022, -.015, z - lead * .6 - lip) * step(.235, .17, s)
    ink = np.clip(np.maximum(np.maximum(blot * .78, hem), mouth), 0, 1)
    c = c * (1 - ink) + (.035 + .012 * f[.04].clip(-1, 1)) * ink
    # the tail end: two pleated pelvic fins and the vent between them
    fin = step(1.15, .80, np.hypot((s - .036) / .036, (z - .925) / .070))
    pleats = np.sin(2 * np.pi * (s - .036) / .0105)
    relief = relief + .006 * fin + .0016 * pleats * fin
    c = c * (1 - .16 * fin * (.5 + .5 * pleats)) * (1 - .35 * np.exp(-((np.hypot((s - .036) / .036, (z - .925) / .070) - 1) / .09) ** 2) * step(.8, .88, z))
    vent = np.exp(-(s / .0045) ** 2) * step(.835, .85, z) * step(.905, .885, z)
    c, relief = c * (1 - .7 * vent), relief - .004 * vent
    belly = np.clip(c, .01, .85)[..., None] * tint * (1 - dark[..., None] * np.array([.955, .975, .97]))

    # ---------------------------------------------------------------- the back
    c = .032 + .006 * f[.12] + .004 * f[.04] + .003 * f[.014]
    if kind == "reef":                                                      # a pale Y: the shoulder patches run back and fade
        bar = np.exp(-((z - (.17 + .45 * np.maximum(s - .13, 0))) / .045) ** 2) * step(.07, .13, s) * step(.42, .24, s + .02 * f[.04])
        bar = bar * .7 + .35 * np.exp(-((s - .17 + .1 * z) / .05) ** 2) * step(.2, .3, z) * step(.55, .35, z)
    else:                                                                   # crisp white triangles with a dark T between
        bar = step(.012, -.012, np.abs(z - (.185 + .30 * (s - .10))) - .055 * step(.40, .16, s) + .01 * f[.04]) * step(.075, .095, s) * step(.42, .36, s)
    c = c + .40 * bar * (.85 + .12 * f[.04]).clip(0, 1.2) + .05 * step(.93, 1.0, v) * step(.3, .8, s)
    scar = np.exp(-(f[.35] / .004) ** 2) * (f[.12] > 1.1)
    c = c + .10 * scar
    back = np.clip(c, .008, .7)[..., None] * [.95, .99, 1.05]
    rough = .0005 * f[.04] + .00016 * f[.014] + .00005 * f[.005] + .00012 * rays + .002 * np.exp(-(s / .012) ** 2) * step(.2, .5, z)
    return {"belly": (belly.astype(np.float32), relief.astype(np.float32)), "back": (back.astype(np.float32), rough.astype(np.float32))}
