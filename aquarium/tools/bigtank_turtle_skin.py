"""The green turtle's skin as maps: colour and relief, in the layout of bigtank_turtle.shape: 0 shell above, 1 below, 2 flippers, 3 and 4 the head.

Drawn from photographs (iNaturalist observations 25424817, 70615542, 47831706 for the shell; 47831706, 143081182, 105872402 for head and flippers;
55567334, 20743500 for below): five middle scutes, four pairs beside them, a rim of small ones, each fanned with brown and cream streaks from one
point; dark plates with cream seams on head and flippers; a cream underside with faint seams.
"""
from __future__ import annotations

import functools

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.spatial import cKDTree

from aquarium.tools import bigtank_turtle as T
from aquarium.tools.bigtank_manta_skin import _field
from aquarium.tools.bigtank_turtle import HALF, HEAD_MAP, LENGTH, ramp

CREAM, BONE = np.array([.60, .50, .30]), np.array([.62, .55, .40])


def _cells(p, seeds):
    """(which seed is nearest, distance to the border with the next one)"""
    d, i = cKDTree(seeds).query(p, k=2)
    gap = np.linalg.norm(seeds[i[..., 0]] - seeds[i[..., 1]], axis=-1)
    return i[..., 0], (d[..., 1] ** 2 - d[..., 0] ** 2) / (2 * np.maximum(gap, 1e-6))


def _scatter(rng, inside, pitch, box, tries=9000):
    """Points no nearer to each other than `pitch(p)`, where `inside(p)`; both are asked about all the points at once (n x 2)."""
    q = rng.uniform([box[0], box[2]], [box[1], box[3]], (tries, 2))
    q = q[inside(q)]
    far, keep, n = pitch(q) ** 2, np.empty((len(q), 2)), 0
    for k in range(len(q)):
        if n == 0 or ((keep[:n] - q[k]) ** 2).sum(1).min() > far[k]:
            keep[n] = q[k]
            n += 1
    return keep[:n]


def _fan(ids, x, z, place, rng, f):
    """Streaks fanned out from each scute's own point: (streak -1..1, distance from the point, one number per scute)."""
    n = int(ids.max()) + 1
    at = np.array([place(k) for k in range(n)])
    dx, dz = x - at[ids, 0], z - at[ids, 1]
    r, a = np.hypot(dx, dz), np.arctan2(dz, dx) + .025 * f[.12] + .012 * f[.04]
    one = rng.uniform(0, 1, n)
    line, u = 0, (a / (2 * np.pi) % 1) * 512
    i, v = u.astype(int) % 512, np.clip(r / .30, 0, .999) * 10       # strokes: long along the fan, narrow across it, each ending somewhere
    j = v.astype(int)
    for wide, long, much in ((1.3, .9, .85), (4.5, 1.6, .75)):
        t = gaussian_filter(rng.normal(0, 1, (n, 12, 512)), (0, long, wide), mode=("nearest", "nearest", "wrap"))
        t /= t.std()
        for dj, q in ((0, 1 - v % 1), (1, v % 1)):
            line = line + much * q * (t[ids, j + dj, i] * (1 - u % 1) + t[ids, j + dj, (i + 1) % 512] * (u % 1))
    return line, r, one[ids]


def _shell(X, z, f, rng, px):
    """The upper side."""
    s, h, w = np.abs(X), *X.shape
    zz = z + .0035 * f[.12] + .0008 * f[.04]
    xx = X + .0030 * f[.12] + .0008 * f[.014]
    a = np.abs(xx)
    vert = np.array([.050, .205, .395, .585, .765, .925])                         # seams across the middle row
    row = np.searchsorted(vert[1:-1], zz)
    mid = np.array([.128, .305, .495, .680, .850])                                # where the side seams come in
    knots = np.sort(np.concatenate([vert, mid]))
    half = np.interp(zz, knots, [.080, .120, .078, .135, .074, .132, .070, .118, .058, .095, .055])
    side = np.searchsorted(mid[1:4] + 0, zz - .16 * np.maximum(a - .13, 0) * np.array([.3, .5, .9])[np.clip(np.searchsorted(mid[1:4], zz), 0, 2)])
    ids = np.where(a < half, row, 5 + side + 4 * (xx > 0))
    outline = np.where((z >= 0) & (z <= 1), T.WIDE(np.clip(z, 0, 1)), -1)
    inside = s < outline
    far = distance_transform_edt(inside) / px
    zs = np.linspace(0, 1, 800)
    arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(zs), np.diff(T.WIDE(zs))))]) + float(T.WIDE(0))
    turn = np.arctan2(T.WIDE(zs), .45 - zs)
    along = np.interp(np.arctan2(s, .45 - z), turn, arc)
    along = along / arc[-1]
    marks = np.linspace(.075, 1, 13)[:-1]
    rim = far + .0025 * f[.12] < .052 + .012 * ramp(.3, .8, z)
    n = np.searchsorted(marks, along)
    ids = np.where(rim, np.where(n == 0, 13, 14 + (n - 1) + 12 * (X > 0)), ids)
    edge = np.zeros((h, w), bool)
    edge[1:] |= ids[1:] != ids[:-1]
    edge[:, 1:] |= ids[:, 1:] != ids[:, :-1]
    d = distance_transform_edt(~edge) / px
    zc, xc = (vert[1:] * .72 + vert[:-1] * .28), [.130, .150, .142, .112]
    ang = np.interp((np.append(marks, 1)[:-1] + np.append(marks, 1)[1:]) / 2, arc / arc[-1], zs)

    def place(k):
        if k < 5:
            return 0.0, zc[k]
        if k < 13:
            i, sg = (k - 5) % 4, 1 if k >= 9 else -1
            return sg * xc[i], [.245, .425, .605, .770][i]
        if k == 13:
            return 0.0, .05
        i, sg = (k - 14) % 12, 1 if k >= 26 else -1
        return sg * float(T.WIDE(ang[i])) * .97, ang[i] + .035
    line, r, one = _fan(ids, xx, zz, place, rng, f)
    ray = line * (.75 + .35 * f[.12]) + .40 * f[.014] + .25 * f[.04]            # (third round: the fan less regular)
    out = ramp(.02, .13, r)
    brown = np.array([.155, .052, .018]) * (.75 + .6 * one[..., None])
    c = brown * (1 + .10 * f[.12] + .06 * f[.014])[..., None].clip(.4)
    olive = ramp(-.3, .7, line * .5 + .8 * f[.12])[..., None] * .55
    c = c * (1 - olive) + np.array([.095, .068, .022]) * olive
    broke = ramp(-.10, .70, f[.04] + .6 * f[.014])                       # the streaks come and go along their length
    dark = (ramp(.35, 1.0, -ray) * (.35 + .65 * out) * (.45 + .55 * broke))[..., None]
    c = c * (1 - .62 * dark) + np.array([.022, .013, .008]) * .62 * dark
    pale = (ramp(.85, 1.45, ray + .45 * out - .30 + .45 * f[.35] + .25 * f[.12]) * out * np.where(rim, .30, .44) * ramp(-.2, .6, -f[.04] + .7 * f[.014] + .3 * f[.12]))[..., None]
    c = c * (1 - pale) + CREAM * [.66, .52, .34] * (.8 + .25 * f[.04])[..., None].clip(.3) * pale
    seam = np.exp(-(d / .0026) ** 2)
    halo = np.exp(-(d / .010) ** 2)
    c = c * (1 - .30 * halo)[..., None]
    c = c * (1 - .55 * seam)[..., None] + np.array([.26, .21, .12]) * (.55 * seam * (.75 + .35 * f[.04]).clip(.2))[..., None]
    c = c * (1 - .4 * ramp(.006, .0, far) * inside)[..., None] + np.array([.40, .33, .2]) * (.4 * ramp(.006, .0, far) * inside)[..., None]
    worn = (ramp(.5, 1.4, f[.35] + .7 * f[.04]) * .30)[..., None]                                # worn patches: dull horn, the streaks rubbed faint
    c = c * (1 - worn) + np.array([.150, .125, .085]) * worn
    alga = (ramp(.2, 1.3, f[.12] + .6 * f[.04] + .5 * ramp(.3, .9, z)) * .60)[..., None]        # a thin green-grey film on the older parts
    c = c * (1 - alga) + np.array([.085, .095, .050]) * alga
    rings = np.sin(2 * np.pi * (d / .0085 + .25 * f[.12])) * np.exp(-d / .045)             # growth rings, each scute's own
    c = c * (1 + .07 * rings)[..., None]
    relief = -.0042 * np.exp(-(d / .0035) ** 2) + .0013 * np.exp(-((d - .008) / .004) ** 2) + .0050 * ramp(0, .06, d) + .00020 * rings + .00022 * f[.04] + .00010 * f[.014] + .0003 * line * out * .3
    # barnacle scars: a pale ring a centimetre across where one sat and fell away, a few on any grown shell
    for _ in range(16):
        bx, bz, br = rng.uniform(-.30, .30), rng.uniform(.12, .90), rng.uniform(.004, .0095)
        q = np.hypot(X - bx, z - bz + 0 * X)
        ring, disc = np.exp(-((q - br) / .0013) ** 2) * inside, ramp(br, br * .5, q) * inside
        c = c * (1 - .55 * ring - .22 * disc)[..., None] + np.array([.34, .31, .24]) * (.55 * ring + .22 * disc)[..., None]
        relief = relief + .0005 * ring - .0003 * disc
    # scratches: fine pale lines every way across the horn, each a little sunk (fourth round: with none the shell read as lacquer)
    rs = np.random.default_rng(77)
    for _ in range(45):
        x0, z0, ang, ln = rs.uniform(-.30, .30), rs.uniform(.08, .90), rs.uniform(0, np.pi), rs.uniform(.02, .07)
        u, w = (xx - x0) * np.cos(ang) + (zz - z0) * np.sin(ang), -(xx - x0) * np.sin(ang) + (zz - z0) * np.cos(ang)
        on = np.exp(-(w / .0007) ** 2) * (np.abs(u) < ln)
        c, relief = c * (1 + .5 * on)[..., None], relief - .00025 * on
    return c, relief


def _below(X, z, f, rng, px):
    s = np.abs(X)
    outline = np.where((z >= 0) & (z <= 1), T.WIDE(np.clip(z, 0, 1)), 0)
    far = outline - s
    plate_w = np.interp(z, [.12, .17, .28, .42, .60, .76, .86, .91], [.05, .16, .235, .262, .235, .165, .085, .02])
    plate = ramp(-.010, .006, plate_w - s + .004 * f[.12]) * ramp(.115, .13, z) * ramp(.915, .90, z)
    bridge = ramp(-.01, .01, s - plate_w) * ramp(.050, .058, far) * ramp(.24, .28, z) * ramp(.70, .64, z)
    rim = ramp(.060, .052, far) * (far > 0)
    zz, xx = z + .003 * f[.12], X + .003 * f[.12]
    seams = np.exp(-(xx / .0014) ** 2) * plate
    for at, slope in ((.235, -.10), (.355, .05), (.495, .03), (.635, -.05), (.765, -.15)):
        seams = np.maximum(seams, np.exp(-((zz - at - slope * s) / .0014) ** 2) * plate)
    seams = np.maximum(seams, np.exp(-((s - plate_w) / .002) ** 2) * ramp(.2, .25, z) * ramp(.75, .7, z))
    for at in (.335, .435, .535, .625):
        seams = np.maximum(seams, np.exp(-((zz - at) / .0014) ** 2) * bridge)
    k = np.sin(np.pi * (z + .25 * s) / .083)
    seams = np.maximum(seams, np.exp(-(k / .06) ** 2) * rim)
    seams = np.maximum(seams, np.exp(-((far - .056) / .0018) ** 2) * ramp(.10, .16, z))
    c = BONE * [.98, .92, .78] * (.86 + .09 * f[.12] + .05 * f[.04] + .02 * f[.014])[..., None]
    pink = (.30 * ramp(0, 1.6, f[.35] + .5 * f[.12]))[..., None]
    c = c * (1 - pink) + np.array([.58, .40, .30]) * pink
    blotch = (.60 * rim * ramp(.4, 1.2, f[.04] * .5 + .9 * -np.abs(k) + 1.15) * ramp(.012, .03, far))[..., None]
    c = c * (1 - blotch) + np.array([.10, .065, .035]) * blotch
    soft = np.clip(1 - plate - bridge - rim, 0, 1)
    p = np.stack([X, z * np.ones_like(X)], -1)
    m = (soft > .02) & (far > -.02)
    scale = np.zeros_like(X)
    if m.any():
        seeds = np.stack(np.meshgrid(np.arange(-.45, .45, .0125), np.arange(0, 1.02, .0125)), -1).reshape(-1, 2)
        i, d = _cells(p[m], seeds + rng.uniform(-.005, .005, seeds.shape))
        scale[m] = np.exp(-(d / .0011) ** 2)
    c = c * (1 - .30 * scale * soft)[..., None]
    c = c * (1 - .38 * seams)[..., None]
    # the soft skin of the shoulders and the groin lies in folds
    wr = np.sin(2 * np.pi * (z * 58 + 1.3 * f[.35] + .7 * f[.12] + .25 * s * 30)) * soft
    c = c * (1 + .09 * wr)[..., None]
    relief = -.0010 * seams - .0008 * scale * soft + .0007 * wr + .00016 * f[.04] + .00008 * f[.014]
    return c, relief


def _plates(p, seeds, seam, dark, pale, rng, f, warm=.35, f2=None, centre=1.0):
    """Horny plates parted by seams. No two plates alike (24 Dec, beside photographs: flat colour between even lines read as a drawing): each is
    dark, olive, brown or ochre by its own amount, and mottled within by `f` and the finer `f2`."""
    i, d = _cells(p, seeds)
    n = len(seeds)
    f2 = f if f2 is None else f2
    tone = rng.uniform(.6, 1.5, n)[i][..., None]
    hue = np.array([[1, 1, 1], [.80, 1.10, .62], [2.6, 1.7, 1.1], [3.0, 2.3, 1.0]])[rng.choice(4, n, p=[.70 - warm, .22, warm, .08])]
    c = dark * hue[i] * tone
    c = c * (1 + .40 * f.clip(-1.5, 1.5) * ramp(.0012, .006, d) + .28 * f2.clip(-1.5, 1.5)).clip(.3)[..., None]
    # the seams: no two as wide or as bright, some nearly closed, stained where they meet (an even bright net read as tiles; photographs, 24 Dec)
    own = rng.uniform(.55, 1.15, n)[i]
    wide = seam * own * (.80 + .30 * f.clip(-1, 1))
    line = ramp(wide * 1.25, wide * .55, d) * (.62 + .30 * rng.uniform(0, 1, n)[i])
    c = c * (1 + centre * .35 * ramp(.002, .009, d) * rng.uniform(-.6, 1, n)[i]).clip(.25)[..., None]        # a plate is paler in its own middle, by its own amount (centre -1: darker)
    stain = (pale * (.80 + .22 * f.clip(-1, 1))[..., None]) * [1.0, .93, .80]
    return c * (1 - line[..., None]) + stain * line[..., None], d, line


def _flippers(X, z, f, rng, px):
    r = np.abs(X)
    c, relief = np.broadcast_to(BONE * .6, X.shape + (3,)).copy(), np.zeros_like(X)
    wob = .0010 * f[.04] + .0004 * f[.014]
    for top, off in ((True, .13), (False, .40)):
        q = z - off + wob
        lead, trail = T.LEAD(np.minimum(r, T.REACH)), T.TRAIL(np.minimum(r, T.REACH))
        m = (np.abs(z - off) < .125) & (r < T.REACH)

        def inside(a):
            return (T.LEAD(a[:, 0]) + .004 < a[:, 1]) & (a[:, 1] < T.TRAIL(a[:, 0]) - .002)

        def pitch(a):
            u = (a[:, 1] - T.LEAD(a[:, 0])) / (T.TRAIL(a[:, 0]) - T.LEAD(a[:, 0]))
            # (third round, beside the photographs: an even mosaic read as tiles. The big plates are the leading edge's; behind them the scales
            # get smaller towards the trailing edge, no two the same size)
            big = .030 * np.exp(-(u / .22) ** 2) + .0135 * (1 - .50 * u) * (1 + .5 * ramp(.35, .6, a[:, 0]))
            big = big * (1 + .30 * np.sin(a[:, 0] * 311.7 + a[:, 1] * 517.3))
            return big * (.55 + .45 * ramp(.08, .34, a[:, 0]))
        row = np.arange(.20, T.REACH - .02, .030)
        first = np.stack([row, T.LEAD(row) + .014], 1)
        rest = _scatter(rng, lambda a: inside(a) & (cKDTree(first).query(a)[0] > pitch(a) * .8), pitch, (.0, T.REACH, -.095, .106))
        seeds = np.concatenate([first, rest])
        root = ramp(.30, .14, r)
        dark = np.array([.030, .022, .016]) if top else np.array([.085, .066, .045])
        uu = ((q - lead) / np.maximum(trail - lead, 1e-4))[m].clip(0, 1)       # pale skin shows between the scales, more of it towards the trailing edge
        pc, d, line = _plates(np.stack([r + wob, q], -1)[m], seeds, (.0024 + .0018 * uu) if top else .0026, dark, (CREAM * .64 if top else BONE * .50), rng, f[.04][m], .08 if top else .1, f[.014][m], centre=-1.0 if top else 1.0)
        if not top:                                                       # below: pale, with grey plates only in the outer half
            out = (ramp(.26, .50, r[m] + .03 * f[.12][m]) * .85)[..., None]
            pc = BONE * [.92, .86, .70] * (1 - .16 * ramp(.004, .0, d) + .07 * f[.12][m] + .05 * f[.014][m])[..., None] * (1 - out) + pc * out
        else:
            pc = pc * (1 - .30 * root[m][..., None]) + BONE * [.60, .52, .40] * .30 * root[m][..., None]
        hem = (.75 * ramp(.006, .001, np.minimum(q - lead, trail - q)[m]))[..., None]
        pc = pc * (1 - hem) + CREAM * hem
        c[m] = pc
        # raised plates, sunk seams: the lamp catches a plate's edge and the seam goes dark by shading
        relief[m] = .0015 * ramp(0, .0028, d) + .0005 * ramp(.002, .012, d) + .00018 * f[.014][m] + .00012 * f[.04][m]
    m = z > .60
    p = np.stack([r, z * np.ones_like(X)], -1)[m]
    seeds = _scatter(rng, lambda a: a[:, 0] > 0, lambda a: .015 + .012 * np.exp(-(((a[:, 0] % .30) - .235) / .03) ** 2), (.02, .62, .60, .96), 6000)
    pc, d, line = _plates(p, seeds, .0024, np.array([.034, .026, .018]), CREAM * .32, rng, f[.04][m], .25, f[.014][m])
    # their undersides as the front flippers': pale at the root with faint seams, grey plates parted by bone towards the tip and the edges
    under = (r[m] > .32)[..., None]
    grey = (pc - CREAM * .32 * line[..., None]) * 2.6 + BONE * .50 * line[..., None]
    zz, mid = (z * np.ones_like(X))[m], np.abs(r[m] - .46)
    out = (np.maximum(ramp(.62 + .28 * T.HIND, .62 + .78 * T.HIND, zz + .03 * f[.12][m]), ramp(.045, .085, mid + .012 * f[.04][m])) * .85)[..., None]
    pale = BONE * (1 - .22 * ramp(.004, 0, d))[..., None]
    c[m] = np.where(under, pale * (1 - out) + grey * out, pc)
    relief[m] = .0014 * ramp(0, .0028, d) + .0004 * ramp(.002, .012, d) + .00016 * f[.014][m]
    return c, relief


def _head(X, z, f, rng, px):
    """Laid out as a (round from the top, .2 = the throat) and h (from the snout), both sides alike."""
    a, h = np.abs(X) / HEAD_MAP, z / HEAD_MAP * np.ones_like(X)
    a, h = a + .0006 * f[.12] + .00025 * f[.04], h + .0006 * f[.12]
    top = [(.010, .032), (.0, .066), (.0, .066), (.029, .064), (.030, .040), (.013, .104), (.033, .098), (.0, .138), (.024, .140), (.046, .128), (.040, .160), (.012, .172)]
    side = [(.052, .101), (.069, .107), (.087, .104), (.103, .092), (.063, .127), (.080, .130), (.097, .124), (.112, .112),
            (.060, .149), (.077, .153), (.093, .148), (.109, .138), (.123, .126), (.060, .172), (.080, .176), (.099, .170), (.116, .160), (.100, .073), (.093, .052), (.074, .036), (.050, .044)]
    seeds = np.array(top + side)
    seeds = np.unique(seeds, axis=0)
    back = _scatter(rng, lambda q: q[:, 0] >= 0, lambda q: np.full(len(q), .0085), (0, .205, .188, .43), 6000)
    jaw = _scatter(rng, lambda q: (q[:, 0] > .128) & (cKDTree(seeds).query(q)[0] > .014), lambda q: np.full(len(q), .0105), (.12, .205, .10, .19), 2500)
    every = np.concatenate([seeds, seeds[seeds[:, 0] < .02] * [-1, 1] - [1e-5, 0], back, jaw])
    p = np.stack([a, h], -1)
    i, d = _cells(p, every)
    n = len(seeds)
    m = i < n
    crown = ramp(.052, .040, seeds[:, 0])[np.minimum(i, n - 1)]
    tone = rng.uniform(.7, 1.4, n)[np.minimum(i, n - 1)][..., None]
    red, black = np.array([.085, .036, .016]), np.array([.022, .015, .011])      # (fourth round: each plate dark brown-black in its middle)
    core = ramp(.0, .011, d + .0012 * f[.04])[..., None]
    plate = (red * (1.40 - .80 * core) * crown[..., None] + black * (1 - crown[..., None])) * tone * (1 + .30 * f[.04] + .22 * f[.014]).clip(.35)[..., None]
    wide = .0017 + .0016 * (1 - crown)
    seam = ramp(wide * 1.3, wide * .6, d)[..., None]
    c = plate * (1 - seam) + CREAM * (.80 + .12 * f[.04]).clip(.4)[..., None] * [1, .95, .74] * seam       # cream-yellow seams: the head's whole character in the photographs
    # the neck and throat: small wrinkled scales, pale below, browner above
    skin = (BONE * .88 * (1 - .62 * ramp(.10, .02, a + .012 * f[.12]))[..., None]) * (1 - .45 * ramp(.0016, .0004, d)[..., None]) * (1 - .22 * ramp(0, 1.4, f[.12] + .4 * f[.04]))[..., None]
    fold = np.sin(2 * np.pi * (h * 62 + .9 * f[.35] + .5 * f[.12]))
    skin = skin * (1 + .16 * fold * ramp(.19, .22, h))[..., None]
    c = np.where(m[..., None], c, skin)
    # the beak: horn, pale tan with dark streaks above the gape, cream below it
    gape = .117
    horn = ramp(.027, .019, h + .10 * np.maximum(a - .055, 0) - .35 * np.maximum(a - .098, 0) * (a < gape)) * ramp(.0, .012, a + (h < .020) * .02)
    # (faded out towards the snout's tip: the map closes to a point there and the streaks drew a fan round it)
    streak = ramp(.2, 1.4, np.abs(f[.04]) + .5 * f[.12]) * ramp(.004, .014, h)
    tan = np.array([.40, .31, .19]) * (1 - .55 * streak)[..., None] * (1 + .15 * f[.12])[..., None]
    c = c * (1 - horn[..., None] * (a < gape)[..., None]) + tan * (horn * (a < gape))[..., None]
    low = ramp(gape - .001, gape + .001, a) * ramp(.075, .060, h + .35 * np.maximum(a - gape, 0))
    c = c * (1 - low[..., None]) + BONE * [.80, .74, .62] * (.98 - .22 * streak * ramp(.03, .0, a - gape) + .10 * f[.12])[..., None] * low[..., None]
    slit = np.exp(-((a - gape - .010 * ramp(.07, .11, h)) / .0011) ** 2) * ramp(.112, .100, h) * ramp(.002, .006, h)
    c = c * (1 - .92 * slit)[..., None]
    nose = ramp(1.2, .7, np.hypot((a - .022) / .0035, (h - .010) / .0022))
    c = c * (1 - .93 * nose)[..., None]
    # round the eye: heavy folded lids
    ea, eh = T.EYE[1] * .2 / np.pi, T.EYE[0]
    q = np.hypot((h - eh) / .0275, (a - ea) / .0150)
    lid = ramp(1.12, .95, q)
    ring = np.sin(2 * np.pi * (q * 3.4 + .1 * f[.04]))
    spoke = np.sin(np.arctan2(a - ea, h - eh) * 13 + 2 * np.sin(q * 6))
    lids = np.array([.33, .27, .17]) * (.62 + .22 * ring + .20 * ramp(-.2, .5, spoke))[..., None]
    c = c * (1 - lid[..., None]) + lids * lid[..., None]
    relief = np.where(m, .0015, .0005) * ramp(0, .0028, d) * (1 - low) * (1 - horn) - .0012 * slit - .001 * nose + .0002 * ring * lid + .0006 * fold * ramp(.19, .22, h)
    relief = relief + .00016 * f[.014] * (1 - horn)
    return c, relief * HEAD_MAP


@functools.lru_cache(2)
def maps(px=2048, seed=5):
    """(colour 5 x h x w x 3, relief 5 x h x w in shell lengths); row 0 the front, column 0 the left."""
    w, h = px, int(px * LENGTH / (2 * HALF))
    rng = np.random.default_rng(seed)
    X = np.broadcast_to((np.arange(w) + .5) / w * 2 * HALF - HALF, (h, w))
    z = ((np.arange(h) + .5) / h * LENGTH)[:, None]
    per = w / (2 * HALF)
    f = {q: _field(rng, (h, w), q * per) for q in (.35, .12, .04, .014)}
    z = np.broadcast_to(z, (h, w))
    got = [make(X, z, f, rng, per) for make in (_shell, _below, _flippers, _head)]
    got.append(got[3])
    return np.stack([np.clip(c, .006, .8).astype(np.float32) for c, _ in got]), np.stack([r.astype(np.float32) for _, r in got])
