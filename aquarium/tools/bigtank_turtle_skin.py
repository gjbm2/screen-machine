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
UNDER = np.array([.78, .52, .26])               # the pale skin below, as it must be painted to look cream in the tank: its light there has next to no red (see _below)
_MATT = {}                                     # by map: where a matt film lies (0..1), for the export's roughness; filled by maps()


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


def _hide(f, d, i, n, rng):
    """The soft skin of the neck, the shoulders and the arms' roots (24 Dec, beside iNaturalist 130847742, 37190986 and 47831706): warm tan going to rust
    in clouds, low pebbles that hardly show, and narrow broken creases. `d`, `i`: the pebbles' cells. -> (colour, relief)"""
    rust = (.85 * ramp(-.7, 1.1, f[.35] + .6 * f[.12]))[..., None]
    c = np.array([.360, .225, .125]) * (1 - rust) + np.array([.270, .110, .045]) * rust
    c = c * (1 + .13 * f[.04] + .08 * f[.014])[..., None] * rng.uniform(.90, 1.10, n)[i][..., None]
    line = np.exp(-(d / .0014) ** 2) * ramp(-1.2, 1.0, f[.12] + .6 * f[.04])          # (broken and faint: drawn round every pebble they made scales of them)
    speck = (rng.uniform(0, 1, n) < .10)[i] * ramp(.0012, .0030, d) * .55 * ramp(-.3, .9, f[.12])          # here and there a small dark brown fleck
    c = c * (1 - .20 * line)[..., None]
    return c * (1 - speck[..., None]) + np.array([.055, .028, .016]) * speck[..., None], .0005 * ramp(0, .0030, d)


def _crease(u, f, wide=.20):
    """Folds across the direction `u` counts along (one a unit): (how deep in a crease 0..1, the swell between two)."""
    w = np.sin(np.pi * (u + .55 * f[.35] + .42 * f[.12] + .10 * f[.04]))
    return np.exp(-(w / wide) ** 2) * ramp(-1.3, .5, f[.12] + .5 * f[.04]), np.abs(w)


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
    gone = ramp(.06, .17, r)                          # far from the point the same angle is a broad stripe: there the fine strokes take over, and are shorter
    for wide, long, much in ((.55, .55, .55 * gone), (.8, 1.0, .85), (2.0, 1.1, .75 * (1 - .60 * gone)), (9.0, 2.0, .32 * (1 - .70 * gone))):      # (fifth round: broad wedges, a dozen or two a scute; hair-fine rays read as a pompom)
        t = gaussian_filter(rng.normal(0, 1, (n, 12, 512)), (0, long, wide), mode=("nearest", "nearest", "wrap"))
        t /= t.std()
        for dj, q in ((0, 1 - v % 1), (1, v % 1)):
            line = line + much * q * (t[ids, j + dj, i] * (1 - u % 1) + t[ids, j + dj, (i + 1) % 512] * (u % 1))
    return line, r, one[ids]


def _round(s, z):
    """How far round the shell's edge a point lies, 0 the front .. 1 the back; and the same for the outline's own points: (here, along the outline, its z's)"""
    zs = np.linspace(0, 1, 800)
    arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(zs), np.diff(T.WIDE(zs))))]) + float(T.WIDE(0))
    here = np.interp(np.arctan2(s, .45 - z), np.arctan2(T.WIDE(zs), .45 - zs), arc)
    return here / arc[-1], arc / arc[-1], zs


MARKS = np.linspace(.075, 1, 13)[:-1]          # the seams of the rim's scutes, round the edge


def _shell(X, z, f, rng, px):
    """The upper side. Its map is laid out by the curve of the shell, not as seen from above (T.ACROSS): the steep sides get their share of it."""
    s, h, w = np.abs(X), *X.shape
    zz = z + .0035 * f[.12] + .0008 * f[.04]
    xx = X + .0030 * f[.12] + .0008 * f[.014]
    a = np.abs(xx)
    vert = np.array([.050, .205, .395, .585, .765, .925])                         # seams across the middle row
    row = np.searchsorted(vert[1:-1], zz)
    mid = np.array([.128, .305, .495, .680, .850])                                # where the side seams come in
    knots = np.sort(np.concatenate([vert, mid]))
    half = np.interp(zz, knots, np.array([.080, .120, .078, .135, .074, .132, .070, .118, .058, .095, .055]) * .90)
    side = np.searchsorted(mid[1:4] + 0, zz - .16 * np.maximum(a - .13, 0) * np.array([.3, .5, .9])[np.clip(np.searchsorted(mid[1:4], zz), 0, 2)])
    ids = np.where(a < half, row, 5 + side + 4 * (xx > 0))
    outline = np.where((z >= 0) & (z <= 1), T.WIDE(np.clip(z, 0, 1)), -1)
    inside = s < outline
    far = distance_transform_edt(inside) / px
    along, arc, zs = _round(s, z)
    marks = MARKS
    rim = far + .0025 * f[.12] < .052 + .012 * ramp(.3, .8, z)
    n = np.searchsorted(marks, along)
    ids = np.where(rim, np.where(n == 0, 13, 14 + (n - 1) + 12 * (X > 0)), ids)
    edge = np.zeros((h, w), bool)
    edge[1:] |= ids[1:] != ids[:-1]
    edge[:, 1:] |= ids[:, 1:] != ids[:, :-1]
    d = gaussian_filter(distance_transform_edt(~edge), .0011 * px) / px      # (smoothed: the seams were stairs of single points)
    swell = gaussian_filter(gaussian_filter(np.minimum(d, .06)[::4, ::4], .013 * px / 4).repeat(4, 0).repeat(4, 1)[:h, :w], 4)      # (the last: no steps of four points, which showed as a weave)
    # (a scute swells softly: from the bare distance each was a pyramid, whose flat sides flashed in the lamp like window panes)
    zc, xc = (vert[1:] * .90 + vert[:-1] * .10), [.105, .122, .116, .092]      # a scute grows from its rear edge (the middle row) or its rear inner corner: the rays fan forwards and out
    ang = np.interp((np.append(marks, 1)[:-1] + np.append(marks, 1)[1:]) / 2, arc, zs)

    def place(k):
        if k < 5:
            return 0.0, zc[k]
        if k < 13:
            i, sg = (k - 5) % 4, 1 if k >= 9 else -1
            return sg * xc[i], [.285, .470, .650, .805][i]
        if k == 13:
            return 0.0, .05
        i, sg = (k - 14) % 12, 1 if k >= 26 else -1
        return sg * float(T.WIDE(ang[i])) * .97, ang[i] + .035
    line, r, one = _fan(ids, xx, zz, place, rng, f)
    # Fifth round (24 Dec), traced beside photographs (iNaturalist 25424817 from above, 47831706 and 143081182 close): a scute is ONE horn colour,
    # olive-brown, its own shade; from its growth point run rays, amber where the horn is clear and dark where it is not, plainest at the point
    # itself. No patches of two colours: brown and green in blobs read as camouflage paint. Over it lies a matt film (algae, silt), thickest
    # at the back of the shell and along the seams, that takes the rays' contrast and the horn's gloss away where it lies.
    out = ramp(.012, .10, r)
    # Third pass (24 Dec): warmer, and no two scutes alike: each its own horn (brown to olive), its own share of amber, its own strength of ray
    rs, many = np.random.default_rng(31), int(ids.max()) + 1
    olive = (rs.uniform(0, 1, many) ** 1.6 * .75)[ids][..., None]
    strong, share = rs.uniform(.45, 1.0, many)[ids], rs.uniform(-.30, .12, many)[ids]
    c = (np.array([.215, .078, .025]) * (1 - olive) + np.array([.120, .092, .026]) * olive) * (.70 + .60 * one[..., None]) * (1 + .10 * f[.04] + .07 * f[.014])[..., None].clip(.5)
    ray = line * (.90 + .15 * f[.12]) + .15 * f[.014] + .34 * ramp(.05, .15, r) - .22      # (the fine noise tears a ray's edge; more of it, and the rays broke into camouflage blobs. Brown by the growth point, mostly cream by the far edge)
    clear = ramp(-.6, .9, f[.35] + .8 * (2 * one - 1))                   # some scutes are nearly all dark horn, some rayed all over
    # (seventh round, beside iNaturalist from above: CREAM rays with hard torn edges on dark brown. Soft amber on mid-brown read as airbrushed)
    amber = (ramp(.40, .52, ray + share - 2.4 * ramp(.080, .030, r + .022 * f[.12] + .006 * f[.04])) * (.55 + .45 * strong) * (.60 + .40 * clear) * np.where(ids >= 13, .35, 1.0))[..., None]      # (the rim's small scutes: plain; rayed, each showed a bright triangle)
    tip = ramp(.03, .16, r)[..., None]                                      # amber by the growth point, cream further out
    c = c * (1 - amber) + (np.array([.600, .270, .065]) * (1 - tip) + np.array([.760, .540, .260]) * tip) * (.88 + .22 * f[.04])[..., None].clip(.4) * amber
    dark = (ramp(.12, .30, -ray - share) * (.20 + .80 * out) * .80 * (.6 + .4 * strong))[..., None]
    c = c * (1 - dark) + np.array([.028, .014, .007]) * dark
    blot = (ramp(1.0, 1.8, f[.12] + .6 * f[.04]) * .45)[..., None]        # a few darker blotches
    c = c * (1 - blot) + np.array([.028, .017, .010]) * blot
    halo = np.exp(-(d / .010) ** 2)
    c = c * (1 - .15 * halo)[..., None]
    # (24 Dec: in five of the six photographs beside it the seams are fine PALE lines with a thin dark edge; broad black grooves read as a toy's)
    pale = (np.exp(-(d / .0021) ** 2) * (.62 + .22 * f[.04] + .12 * f[.12]).clip(.15, .85))[..., None]
    c = c * (1 - .38 * np.exp(-((d - .0042) / .0018) ** 2))[..., None]
    c = c * (1 - pale) + np.array([.300, .225, .125]) * pale
    c = c * (1 - .25 * ramp(.006, .0, far) * inside)[..., None] + np.array([.16, .12, .06]) * (.25 * ramp(.006, .0, far) * inside)[..., None]
    worn = (ramp(.6, 1.5, f[.35] + .7 * f[.04]) * .28)[..., None]                                # worn patches: dull horn, the rays rubbed faint
    c = c * (1 - worn) + np.array([.120, .098, .064]) * worn
    film = np.clip(ramp(.0, .75, .8 * f[.35] + .7 * f[.12] + .45 * f[.04] + .25 * f[.014] + .8 * ramp(.30, .95, z) - .95) * .62 + .18 * np.exp(-(d / .010) ** 2) * ramp(-.6, .8, f[.12]), 0, .70)
    c = c * (1 - film[..., None]) + (c * .50 + np.array([.120, .118, .046]) * .50) * (1 + .10 * f[.014])[..., None] * film[..., None]
    # horn is matt all over but for the patches something has rubbed clean lately: only those shine wet
    clean = ramp(.55, 1.25, .8 * f[.12] - .5 * f[.35] + .35 * f[.04]) * (1 - ramp(0, .25, film))
    _MATT[X.shape[1]] = np.clip(np.maximum(film + .5 * worn[..., 0], .72 * (1 - .45 * clean))      # (more, and the lamp in it read as a puff of fog)
                                      , 0, 1).astype(np.float32)
    rings = np.sin(2 * np.pi * (swell / .0095 + .35 * f[.12] + .10 * f[.04])) * np.exp(-d / .030) * ramp(-.4, 1.2, f[.12] + .4 * f[.35])             # growth rings, each scute's own
    c = c * (1 + .05 * rings)[..., None]
    relief = -.0013 * np.exp(-(d / .0026) ** 2) + .0005 * np.exp(-((d - .007) / .004) ** 2) + .0040 * ramp(0, .05, swell) + .00010 * rings + .00055 * f[.12] + .00034 * f[.04] + .00012 * f[.014] + .0003 * line * out * .3
    # barnacle scars: a pale ring a centimetre across where one sat and fell away, a few on any grown shell
    for _ in range(7):
        bx, bz, br = rng.uniform(-.30, .30), rng.uniform(.12, .90), rng.uniform(.004, .0095)
        q = np.hypot(X - bx, z - bz + 0 * X)
        ring, disc = np.exp(-((q - br) / .0013) ** 2) * inside, ramp(br, br * .5, q) * inside
        ring, disc = ring * (.6 + .4 * np.clip(f[.014], -1, 1)), disc * (.7 + .3 * np.clip(f[.04], -1, 1))      # broken, dull: a clean pale ring read as a rivet
        c = c * (1 - .30 * ring - .16 * disc)[..., None] + np.array([.21, .19, .14]) * (.30 * ring + .16 * disc)[..., None]
        relief = relief + .0005 * ring - .0003 * disc
    # scratches: fine pale lines every way across the horn, each a little sunk (fourth round: with none the shell read as lacquer)
    rs = np.random.default_rng(77)
    for _ in range(110):
        x0, z0, ang, ln = rs.uniform(-.30, .30), rs.uniform(.08, .90), rs.normal(.35, .5) + (rs.uniform() < .3) * 1.4, rs.uniform(.012, .075)
        u, w = (xx - x0) * np.cos(ang) + (zz - z0) * np.sin(ang), -(xx - x0) * np.sin(ang) + (zz - z0) * np.cos(ang)
        on = np.exp(-(w / .0007) ** 2) * (np.abs(u) < ln)
        on = on * rs.uniform(.3, 1.0) * ramp(-1.2, .4, f[.04])
        c, relief = c * (1 - .45 * on)[..., None] + np.array([.34, .25, .13]) * (.45 * on)[..., None], relief - .00025 * on
    return c, relief


def _below(X, z, f, rng, px):
    s = np.abs(X)
    outline = np.where((z >= 0) & (z <= 1), T.WIDE(np.clip(z, 0, 1)), 0)
    far = outline - s
    plate_w = np.interp(z, [.12, .17, .28, .42, .60, .76, .86, .91], [.05, .16, .235, .262, .235, .165, .085, .02])
    plate = ramp(-.030, .022, plate_w - s + .012 * f[.12] + .005 * f[.04]) * ramp(.100, .150, z + .02 * f[.12]) * ramp(.915, .88, z)
    bridge = ramp(-.01, .01, s - plate_w) * ramp(.050, .058, far) * ramp(.20, .34, z + .035 * f[.12] + .010 * f[.04]) * ramp(.77, .60, z + .035 * f[.12] + .010 * f[.04])
    rim = ramp(.064, .056, far + .003 * f[.12]) * (far > 0)
    along, _, _ = _round(s, z)
    zz, xx = z + .003 * f[.12], X + .003 * f[.12]
    seams = np.exp(-(xx / .0014) ** 2) * plate
    for at, slope in ((.235, -.10), (.355, .05), (.495, .03), (.635, -.05), (.765, -.15)):
        seams = np.maximum(seams, np.exp(-((zz - at - slope * s) / .0014) ** 2) * plate)
    seams = .60 * seams * ramp(.0, .045, plate_w - s)                         # faint, and gone before the plate's edge, which has no line of its own
    for at in (.335, .435, .535, .625):
        seams = np.maximum(seams, np.exp(-((zz - at) / .0014) ** 2) * bridge * .22)
    n = np.searchsorted(MARKS, along)
    ends = np.concatenate([[0], MARKS, [1]])
    k = np.minimum(along - ends[n], ends[n + 1] - along) * 1.45              # to the nearest seam of the rim's scutes: the same seams as above
    seams = np.maximum(seams, np.exp(-(k / .0022) ** 2) * rim)
    # (24 Dec, measured: of what lights the belly the water lets through .08 of the red, .34 of the green, .74 of the blue, so a cream map came out
    # grey-green. Yellow, as a grown green turtle's is by a diver's lamp (iNaturalist 047 of the set), it comes out cream)
    c = np.array([.86, .350, .085]) * (.90 + .07 * f[.12] + .05 * f[.04] + .02 * f[.014])[..., None]
    pale = (.45 * ramp(-.2, 1.5, f[.35] + .5 * f[.12]))[..., None]
    c = c * (1 - pale) + np.array([.84, .440, .170]) * pale
    # the horn of the rim turns under it: as dark as above at the edge, then cream with a dark cloud in each scute (a plain pale band ran round here)
    lip = rim * ramp(.034, .014, far + .007 * f[.04] + .006 * f[.12])
    cloud = rim * ramp(.010, .034, k + .008 * f[.04]) * ramp(.058, .040, far + .006 * f[.12]) * rng.uniform(.35, .95, len(ends))[n]
    horn = np.maximum(lip * .92, cloud * .80)[..., None]
    c = c * (1 - horn) + np.array([.066, .042, .021]) * (1 + .20 * f[.04] + .10 * f[.014])[..., None].clip(.4) * horn
    grime = (.30 * (1 - plate) * ramp(-1.0, 1.2, f[.12] + .5 * f[.35]) * (1 - horn[..., 0]))[..., None]      # and round the bridge the skin is greyer, stained
    c = c * (1 - grime) + np.array([.150, .125, .080]) * grime
    # (the bridge turns up into the shadow under the rim as skin does: horn near the plate, hide towards the rim)
    up = ramp(.25, .85, (s - plate_w) / np.maximum(outline - .056 - plate_w, .02) + .18 * f[.12] + .08 * f[.04])
    soft = np.clip(1 - plate - bridge * (1 - .85 * up) - rim, 0, 1) * ramp(.030, .050, far)
    p = np.stack([X, z * np.ones_like(X)], -1)
    m = (soft > .02) & (far > -.02)
    pebble, hide = np.zeros_like(X), np.zeros(X.shape + (3,))
    if m.any():
        seeds = np.stack(np.meshgrid(np.arange(-.45, .45, .0115), np.arange(0, 1.02, .0115)), -1).reshape(-1, 2)
        i, d = _cells(p[m], seeds + rng.uniform(-.0065, .0065, seeds.shape))
        size = rng.uniform(.0006, .0050, len(seeds))[i]                        # how much of its cell each pebble leaves bare
        hide[m] = _hide({k: v[m] for k, v in f.items()}, d, i, len(seeds), rng)[0]
        pebble[m] = ramp(size, size + .0016, d) * rng.uniform(.35, 1.0, len(seeds))[i]
    # (24 Dec, beside iNaturalist 321909394: this skin was an even mosaic of drawn lines. It is grey-brown and loose, with pale pebbles of every size on it)
    peb = (.45 * pebble * (.75 + .25 * np.clip(f[.04], -1, 1)))[..., None]
    c = c * (1 - soft[..., None]) + (hide * [1.35, .92, .62] * (1 - peb) + np.array([.62, .33, .13]) * peb) * soft[..., None]
    c = c * (1 - .38 * seams)[..., None]
    # the soft skin of the shoulders and the groin lies in folds
    deep, _ = _crease(z * 46 + s * 14, f, .15)
    cross, _ = _crease(z * 30 + s * 34, f, .12)
    wr = np.maximum(deep, .35 * cross) * soft                                   # creases: narrow and sunk, broken, not a wave
    c = c * (1 - .42 * wr)[..., None]
    # the groove under the rim, and the skin that runs up into it, lie in the shell's own shade
    shade = .55 * ramp(.105, .058, far) * (far > .02) * (1 - .6 * rim)
    c = c * (1 - shade)[..., None]
    relief = -.0007 * seams + .0006 * pebble * soft - .0007 * wr + .00016 * f[.04] + .00008 * f[.014]
    return c, relief


def _horn(d, i, n, rng, f1, f2, dark, warm, share, seam, pale, rim=.0018, edge=.55, halo=None):
    """Horny plates parted by seams, as the photographs have them (fifth round, 24 Dec): each plate dark in its own shade (a share of them warm:
    chestnut), a little mottled, darkest in a narrow rim, and then a THIN pale seam: a tenth of the plate, not a third. Wide even seams over
    mid-grey plates read as a tiled mosaic. `d`: distance to the plate's border, `i`: which plate; `share`: one number or one a plate.
    -> (colour, how much of each point is seam)"""
    tone = rng.uniform(.65, 1.35, n)[i][..., None]
    much = (rng.uniform(.25, 1.0, n) * (rng.uniform(0, 1, n) < share))[i][..., None]
    c = (np.asarray(dark) * (1 - much) + np.asarray(warm) * much) * tone
    c = c * (1 + .28 * np.clip(f1, -1.5, 1.5) + .20 * np.clip(f2, -1.5, 1.5)).clip(.35)[..., None]
    # (first stills in the engine, 24 Dec: seams of one width with hard edges round flat plates read as stained glass. A seam's width wanders,
    # its edge is soft, and with `halo` the plate pales to that colour towards it: dark middle, brown border, cream seam, as a flipper's are)
    w = seam * rng.uniform(.55, 1.6, n)[i] * (1 + .45 * np.clip(f1, -1, 1))
    g = (edge * ramp(w + rim * (1 + .4 * np.clip(f2, -1, 1)), w, d))[..., None]
    c = c * (1 - g) if halo is None else c * (1 - g) + np.asarray(halo) * tone * g
    line = ramp(w * 1.6, w * .40, d)
    return c * (1 - line[..., None]) + np.asarray(pale) * (.85 + .15 * np.clip(f1, -1, 1))[..., None] * line[..., None], line


def _blade(rng):
    """The front flipper's plates, traced from four photographs that show the whole blade (iNaturalist 47831706, 70615542, 105872402, 57271330):
    along the leading edge one row of big plates, DEEPER across the blade than they are long, turning long and low at the tip; a second row
    behind it, smaller; in the middle of the blade a field of small scales, which runs out before the tip; along the hind edge a row of
    middling plates, biggest near the arm. One size of cell all over reads as a honeycomb. As seeds (distance along the flipper, across it),
    and each one's row: 0 leading, 1 second, 2 small, 3 hind."""
    pts, row = [], []

    def line(k, start, share, pitch):
        r = start
        while r < T.REACH - .008:
            lead, deep = float(T.LEAD(r)), float(T.TRAIL(r) - T.LEAD(r))
            if k != 1 or r < T.REACH - .045:
                pts.append((r + rng.uniform(-.08, .08) * pitch(r), lead + (share(r) + rng.uniform(-.018, .018)) * deep))
                row.append(k)
            r += pitch(r) * rng.uniform(.82, 1.22)
    tip = lambda r: ramp(.56, .68, r)
    line(0, .165, lambda r: .155 + .10 * tip(r), lambda r: .033 + .014 * tip(r))
    line(1, .185, lambda r: .425 + .10 * tip(r), lambda r: .029 + .006 * tip(r))
    for lo, hi in zip(T.LOBES[:-1], T.LOBES[1:]):                          # the hind row: a plate to each lobe of the edge
        r = lo + .56 * (hi - lo)
        pts.append((r, float(T.LEAD(r)) + (.86 - .05 * tip(r)) * float(T.TRAIL(r) - T.LEAD(r))))
        row.append(3)
    big = np.array(pts)
    tree = cKDTree(big)

    def small(a):
        lead, deep = T.LEAD(a[:, 0]), T.TRAIL(a[:, 0]) - T.LEAD(a[:, 0])
        u = (a[:, 1] - lead) / np.maximum(deep, 1e-4)
        blade = (a[:, 0] > .20) & (a[:, 0] < .60) & (u > .56) & (u < .80)
        arm = (a[:, 0] < .235) & (u > .02) & (u < .98)
        return (blade | arm) & (tree.query(a)[0] > .0155)
    fine = _scatter(rng, small, lambda a: .0085 + .0050 * ramp(.30, .55, a[:, 0]) + .0015 * ramp(.26, .16, a[:, 0]), (.0, .64, -.10, .11), 14000)
    return np.concatenate([big, fine]), np.concatenate([row, np.full(len(fine), 2)]).astype(int)


def _flippers(X, z, f, rng, px):
    r = np.abs(X)
    c, relief = np.broadcast_to(BONE * .6, X.shape + (3,)).copy(), np.zeros_like(X)
    wob = .0010 * f[.04] + .0004 * f[.014]
    seam_cream = CREAM * [.62, .53, .34]
    for top, off in ((True, .13), (False, .40)):
        q = z - off + wob
        lead, trail = T.LEAD(np.minimum(r, T.REACH)), T.TRAIL(np.minimum(r, T.REACH))
        m = (np.abs(z - off) < .125) & (r < T.REACH)
        seeds, rows = _blade(rng)
        at = np.stack([r + wob, q], -1)[m]
        i, d = _cells(at, seeds)
        trail = trail + T.HEM(np.minimum(r, T.REACH))                       # the drawn edge, with its lobes
        uu = ((q - lead) / np.maximum(trail - lead, 1e-4))[m].clip(0, 1)
        arm = ramp(.30, .22, r[m])                                        # the arm: small scales on soft skin, more of it showing between them
        f1, f2 = f[.04][m], f[.014][m]
        if top:
            pc, line = _horn(d, i, len(seeds), rng, f1, f2, [.019, .014, .011], [.060, .030, .014], .12, np.where(rows[i] == 2, .00075, .00105) + .0006 * arm, seam_cream,
                             rim=.0030, edge=.55, halo=[.075, .045, .022])
            # the plates of the two front rows (and some of the hind one) are of two colours: tan towards the leading edge, black behind, the border
            # between them torn into streaks that run across the blade
            two = (np.array([.90, .70, .12, .35])[rows] * rng.uniform(.25, 1.0, len(rows)) * (rng.uniform(0, 1, len(rows)) < [[.92, .7, .2, .5][k] for k in rows]))[i]
            deep = np.maximum(T.TRAIL(seeds[i, 0]) - T.LEAD(seeds[i, 0]), .02)
            torn = .35 * np.sin(at[:, 0] * 2100 + 5 * f1) + .30 * np.sin(at[:, 0] * 900 + 4 * f[.12][m] + i * 1.7) + .5 * f1
            tan = two * ramp(.045, -.060, (at[:, 1] - seeds[i, 1]) / deep + .045 * torn + rng.uniform(-.05, .07, len(rows))[i]) * (1 - line) * (1 - .6 * arm)
            pc = pc * (1 - tan[:, None]) + np.array([.150, .088, .040]) * (.8 + .3 * rng.uniform(0, 1, len(rows))[i] + .12 * f2)[:, None] * tan[:, None]
            pc = pc + (BONE * [.40, .36, .28] - seam_cream) * (.85 * line * arm)[..., None]      # on the arm the skin between the scales is dull, not cream
            # the root of the arm is the shoulders' own skin, and the scales stand on it singly, fewer and fewer
            skin, _ = _hide({k: v[m] for k, v in f.items()}, d, i, len(seeds), rng)
            root = (ramp(.235, .150, r[m] + .012 * f[.04][m]) * (.55 + .45 * ramp(.0052, .0022, d)))[..., None]
            pc = pc * (1 - root) + skin * root
            hem = (.55 * ramp(.005, .001, (trail - q)[m]))[..., None]     # the hind edge is thin and pale; the leading edge is plates right round
            pc = pc * (1 - hem) + CREAM * [.85, .80, .62] * hem
        else:                                                             # below: pale, the plates grey and only in the outer half and along the leading edge
            grey, line = _horn(d, i, len(seeds), rng, f1, f2, [.075, .058, .040], [.10, .07, .04], .10, .0020, UNDER * .55, edge=.3)
            out = (np.maximum(ramp(.28, .52, r[m] + .03 * f[.12][m]), ramp(.034, .012, (q - lead)[m]) * ramp(.20, .30, r[m])) * .82)[..., None]
            pale = UNDER * (1 - .14 * line + .07 * f[.12][m] + .05 * f2)[..., None]
            pc = pale * (1 - out) + grey * out
        c[m] = pc
        # raised plates, sunk seams: the lamp catches a plate's edge and the seam goes dark by shading
        relief[m] = .0015 * ramp(0, .0028, d) + .0005 * ramp(.002, .012, d) + .00018 * f2 + .00012 * f1
    # the hind flippers: big plates along both edges, smaller between
    m = z > .60
    p = np.stack([r, z * np.ones_like(X)], -1)[m]
    across = lambda a: (a[:, 0] % .30) - .16
    seeds = _scatter(rng, lambda a: a[:, 0] > 0, lambda a: .019 + .012 * ramp(.03, .075, np.abs(across(a))), (.02, .62, .60, .96), 6000)
    i, d = _cells(p, seeds)
    f1, f2 = f[.04][m], f[.014][m]
    pc, line = _horn(d, i, len(seeds), rng, f1, f2, [.020, .015, .011], [.060, .030, .014], .20, .0015, seam_cream, rim=.0045, edge=.55, halo=[.105, .062, .028])
    grey, gl = _horn(d, i, len(seeds), rng, f1, f2, [.075, .058, .040], [.10, .07, .04], .10, .0020, UNDER * .55, edge=.3)
    under = (r[m] > .32)[..., None]
    zz, mid = (z * np.ones_like(X))[m], np.abs(r[m] - .46)
    out = (np.maximum(ramp(.62 + .28 * T.HIND, .62 + .78 * T.HIND, zz + .03 * f[.12][m]), ramp(.045, .085, mid + .012 * f1)) * .85)[..., None]
    pale = UNDER * (1 - .16 * gl)[..., None]
    c[m] = np.where(under, pale * (1 - out) + grey * out, pc)
    relief[m] = .0014 * ramp(0, .0028, d) + .0004 * ramp(.002, .012, d) + .00016 * f2
    return c, relief


def _head(X, z, f, rng, px):
    """Laid out as a (round from the top, .2 = the throat) and h (from the snout), both sides alike.

    The plates are traced (fifth round; iNaturalist 47831706 from above, 143081182 and 105872402 from the side): ONE pair of long prefrontals
    (the green turtle's mark), the frontal, the frontoparietal, a pair of parietals, a supraocular over each eye, four postoculars in a column
    behind it, the temporals behind those. The crown's plates are chestnut in the middle and dark at the rim; the cheek's are black; the seams
    cream, thin on the crown and wide between the cheek's plates. Behind the head all is soft skin, tan to rust, creased; the throat is cream."""
    a, h = np.abs(X) / HEAD_MAP, z / HEAD_MAP * np.ones_like(X)
    a, h = a + .0006 * f[.12] + .00025 * f[.04], h + .0006 * f[.12]
    top = [(.014, .046), (.0, .074), (.040, .070), (.0, .106), (.017, .150), (.0, .186), (.044, .112), (.046, .150), (.036, .182)]
    side = [(.052, .101), (.069, .107), (.087, .104), (.103, .092), (.063, .127), (.080, .130), (.097, .124), (.112, .112),
            (.060, .149), (.077, .153), (.093, .148), (.109, .138), (.123, .126), (.060, .172), (.080, .176), (.099, .170), (.116, .160), (.100, .073), (.093, .052), (.074, .036), (.050, .044)]
    seeds = np.array(top + side)
    n = len(seeds)
    tree = cKDTree(seeds)
    back = _scatter(rng, lambda q: (q[:, 0] >= 0) & (tree.query(q)[0] > .012), lambda q: .0110 - .0040 * ramp(.19, .25, q[:, 1]) + .0010 * ramp(.10, .19, q[:, 0]),
                    (0, .205, .186, .43), 26000)
    jaw = _scatter(rng, lambda q: (q[:, 0] > .128) & (tree.query(q)[0] > .014), lambda q: np.full(len(q), .0105), (.12, .205, .10, .19), 2500)
    pair = seeds[(seeds[:, 0] > 0) & (seeds[:, 0] < .02)] * [-1, 1]      # a plate beside the middle has its twin across it; one ON the middle is one plate
    every = np.concatenate([seeds, back, jaw, pair])
    i, d = _cells(np.stack([a, h], -1), every)
    i = np.where(i >= len(every) - len(pair), 0, i)                      # (never the nearest: a is not negative)
    m = i < n
    crown = np.concatenate([ramp(.052, .036, seeds[:, 0]), np.zeros(len(every) - n)])
    f1, f2 = f[.04], f[.014]
    cream = CREAM * [.70, .62, .40]
    plate, line = _horn(d, i, len(every), rng, f1, f2, [.020, .014, .010], [.230, .092, .030], crown, .0013 + .0013 * (1 - crown[i]), cream * (1 - .75 * (1 - crown[i]))[..., None] + np.array([.60, .425, .225]) * (.75 * (1 - crown[i]))[..., None], rim=.0032, edge=.55, halo=[.075, .036, .018])
    # the nape and the neck: soft skin, tan to rust, in creases, paler under the throat (third pass, 24 Dec: hard scales in dark horn all down the neck
    # read as armour). Only close behind the head do small dark scales stand on it, singly, over the top
    hide, low_r = _hide(f, d, i, len(every), rng)
    pale = (ramp(.125, .175, a + .008 * f[.12]) * ramp(.34, .20, h) * .75)[..., None]
    hide = hide * (1 - pale) + UNDER * [.88, .86, .80] * (1 + .08 * f[.04] + .05 * f[.014])[..., None] * pale * (1 - .10 * np.exp(-(d / .0014) ** 2))[..., None]
    lone = (rng.uniform(0, 1, len(every))[i] < .60 * ramp(.250, .190, h) * ramp(.115, .060, a)) * ramp(.0016, .0050, d) * .60
    hide = hide * (1 - lone[..., None]) + np.array([.034, .020, .013]) * lone[..., None]
    ring, swell = _crease(h * 55 + a * 14, f, .15)
    along, _ = _crease(a * 30 + h * 26, f, .12)
    ring = np.maximum(ring * ramp(.185, .225, h), .35 * along * ramp(.20, .25, h) * ramp(.05, .09, a) * ramp(.17, .14, a))
    neck = hide * (1 - .40 * ring)[..., None] * (.90 + .16 * swell * ramp(.20, .25, h))[..., None]
    c = np.where(m[..., None], plate, neck)
    # the beak: horn, pale tan with dark streaks above the gape, cream below it
    gape = .117
    horn = ramp(.027, .019, h + .10 * np.maximum(a - .055, 0) - .35 * np.maximum(a - .098, 0) * (a < gape)) * ramp(.0, .012, a + (h < .020) * .02)
    # (faded out towards the snout's tip: the map closes to a point there and the streaks drew a fan round it)
    streak = ramp(.2, 1.4, np.abs(f1) + .5 * f[.12]) * ramp(.004, .014, h)
    tan = np.array([.300, .185, .085]) * (1 - .55 * streak)[..., None] * (1 + .15 * f[.12])[..., None]
    c = c * (1 - horn[..., None] * (a < gape)[..., None]) + tan * (horn * (a < gape))[..., None]
    low = ramp(gape - .001, gape + .001, a) * ramp(.075, .060, h + .35 * np.maximum(a - gape, 0))
    c = c * (1 - low[..., None]) + UNDER * [.62, .62, .62] * (.98 - .22 * streak * ramp(.03, .0, a - gape) + .10 * f[.12])[..., None] * low[..., None]
    slit = np.exp(-((a - gape - .010 * ramp(.07, .11, h)) / .0011) ** 2) * ramp(.112, .100, h) * ramp(.002, .006, h)
    c = c * (1 - .92 * slit)[..., None]
    nose = ramp(1.2, .7, np.hypot((a - .022) / .0035, (h - .010) / .0022))
    c = c * (1 - .93 * nose)[..., None]
    # round the eye: heavy folded lids
    ea, eh = T.EYE[1] * .2 / np.pi, T.EYE[0]
    q = np.hypot((h - eh) / .0390, (a - ea) / .0290) * (1 + .05 * f1)
    lid = ramp(1.06, .84, q)
    rnd = np.sin(2 * np.pi * (q * 2.3 + .30 * f[.12] + .16 * f1)) * ramp(-1.2, .8, f[.12] + f1)
    spoke = np.sin(np.arctan2(a - ea, h - eh) * 17 + 2 * np.sin(q * 6) + 1.6 * f1)
    lids = np.array([.400, .300, .180]) * (.74 + .10 * rnd + .15 * ramp(-.2, .5, spoke) + .06 * f2)[..., None]
    c = c * (1 - lid[..., None]) + lids * lid[..., None]
    # (kept low: the export turns depth into dirt, and at twice this every crease and seam had a black line drawn down it)
    plated = np.where(m, 1.0, .0 + .5 * lone)
    relief = (.0002 + .0004 * plated) * ramp(0, .0028, d) * (1 - low) * (1 - horn) - .0012 * slit - .001 * nose + .00018 * rnd * lid - .00035 * ring * (1 - m)
    relief = relief + .00016 * f2 * (1 - horn)
    return c, relief * HEAD_MAP


def matt(px=2048):
    """Where a matt film lies on the shell's upper side (0..1), as maps(px)'s first map is laid out."""
    maps(px)
    return _MATT[px]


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
