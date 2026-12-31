"""The yellow-spotted river turtle's skin as maps: colour, relief, roughness, in the layout of terrarium_turtle (one sheet of four maps: the shell from above,
from below, the soft skin, the head). 24 Dec 2026, Run 2, stage "shapes".

Drawn from open photographs (credits: <workspace>/assets/terrarium/references/photos/*/sources.json): the shell from turtle_inat_021, _052 and turtle_015; below from
turtle_023; head from turtle_inat_010, _012, turtle_035 and _008; neck and legs from turtle_inat_012, _049, turtle_020, _009 and _035.

    maps(n)  -> {"color": 2n x 2n x 3 linear, "relief": 2n x 2n shell lengths, "rough": 2n x 2n}           n: texels across each of the four
"""
from __future__ import annotations

import functools

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, label
from scipy.spatial import cKDTree

from aquarium.tools import terrarium_turtle as T
from aquarium.tools.terrarium_draw import mix, noise, ramp

LIFE = .36                                              # metres: what one shell length is, for the relief of a grown one


def _grid(n, box):
    """The (u, v) of every texel of a box of an n x n map, 0..1 across what the mesh uses."""
    x0, y0, x1, y1 = box
    c, r = slice(round(x0 * n), round(x1 * n)), slice(round(y0 * n), round(y1 * n))
    w, h = c.stop - c.start, r.stop - r.start
    u = ((np.arange(w) + .5) / w - T.GUT) / (1 - 2 * T.GUT)
    v = ((np.arange(h) + .5) / h - T.GUT) / (1 - 2 * T.GUT)
    return r, c, *np.meshgrid(u, v)


def _plan_grid(n):
    _, _, u, v = _grid(n, (0, 0, 1, 1))
    mx, mz = (u - .5) * T.PLAN_W, (v - .5) * T.PLAN_L
    a, q = T.polar(mx, mz)
    f = np.where(q > 1e-6, T.map_to_out(np.minimum(q, 1.0)) / np.maximum(np.minimum(q, 1.0), 1e-6), 1 + T.WARP)
    return a, T.map_to_out(np.minimum(q, 1.0)), T.C0[0] + (mx - T.C0[0]) * f, T.C0[1] + (mz - T.C0[1]) * f, q


def _to_px(x, z, n):
    a, r = T.polar(np.asarray(x, float), np.asarray(z, float))
    q = T.out_to_map(r) / np.maximum(r, 1e-6)
    u, v = (T.C0[0] + (x - T.C0[0]) * q) / T.PLAN_W + .5, (T.C0[1] + (z - T.C0[1]) * q) / T.PLAN_L + .5
    return np.stack([(T.GUT + (1 - 2 * T.GUT) * u) * n, (T.GUT + (1 - 2 * T.GUT) * v) * n], -1)


def _lines(lines, n, rng, wob=.0022):
    """Seams (lists of plan points) as a picture: how far each texel is from the nearest one (shell lengths, on the map), and the fields between them."""
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    for p in lines:
        p = np.asarray(p, float)
        k = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        g = np.linspace(0, k[-1], max(int(k[-1] / .004), 6))
        q = np.stack([np.interp(g, k, p[:, i]) for i in (0, 1)], 1)
        w = gaussian_filter(rng.normal(0, 1, q.shape), (3, 0)) * wob * 2 * np.minimum(1, np.minimum(np.arange(len(q)), np.arange(len(q))[::-1])[:, None] / 6)
        q = _to_px(*(q + w).T, n)
        d.line([tuple(map(float, z)) for z in q], fill=255, width=max(n // 700, 1))
    a = np.asarray(im) > 0
    return distance_transform_edt(~a) * T.PLAN_W / n, label(~a)[0]


def seams_above():
    """The plates' borders from above (turtle_inat_052): five in the middle, four pairs beside them, twelve pairs round the rim."""
    z = T.T
    at = lambda x, t: (x, z(t))      # noqa: E731
    out = [[at(-.100, .200), at(0, .190), at(.100, .200)], [at(-.100, .405), at(0, .398), at(.100, .405)], [at(-.100, .612), at(0, .606), at(.100, .612)], [at(-.080, .795), at(0, .786), at(.080, .795)]]

    def ring(x, t):                                     # the point of the rim's plates' inner border on the way out through (x, t)
        a, _ = T.polar(np.array(x), np.array(z(t)))
        return np.stack(T.plan(a, T.MARGIN + (.02 if abs(np.cos(a)) < .6 else -.035 * (np.cos(a) < -.6))), -1)
    for s in (-1, 1):
        q = lambda x, t: at(s * x, t)      # noqa: E731
        out += [[ring(s * .150, .02), q(.125, .115), q(.100, .200)], [q(.100, .200), q(.138, .322), q(.100, .405)], [q(.100, .405), q(.142, .512), q(.100, .612)],
                [q(.100, .612), q(.126, .695), q(.080, .795)], [q(.080, .795), q(.120, .87), ring(s * .175, .955)],
                [q(.138, .322), q(.21, .312), ring(s * .32, .285)], [q(.142, .512), q(.22, .515), ring(s * .36, .515)], [q(.126, .695), q(.20, .715), ring(s * .33, .760)]]
    a = np.linspace(-np.pi, np.pi, 400)
    r = T.MARGIN + np.where(np.abs(np.cos(a)) < .6, .02, 0) - .035 * np.clip((-np.cos(a) - .6) / .3, 0, 1)
    r = gaussian_filter(r, 6, mode="wrap")
    x, zz = T.plan(a, r)
    out.append(np.stack([x, zz], 1))
    b = np.linspace(-np.pi, np.pi, 4001)
    x, zz = T.plan(b, 1.0)
    k = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(zz)))])
    for i in range(24):                                 # evenly along the edge, one at the very front and one at the very back
        c = np.interp(k[-1] * i / 24, k, b)
        out.append(np.stack(T.plan(np.array([c, c + .012 * np.sin(c * 3), c]), np.array([1.02, .93, float(np.interp(c, a, r))])), 1))
    return out


def _rings(d, ids, n, x, z, rng, areola):
    """Growth lines: closed curves parallel to each plate's border, closing in on its oldest spot. -> (0 the border .. 1 that spot, a number a plate)"""
    m = int(ids.max()) + 1
    px = np.maximum(np.bincount(ids.ravel(), minlength=m), 1)
    cx, cz = (np.bincount(ids.ravel(), q.ravel(), m) / px for q in (x, z))
    cx, cz = cx * areola[0], cz + areola[1]
    far = np.hypot(x - cx[ids], z - cz[ids])
    return d / np.maximum(d + far, 1e-6), rng.uniform(0, 1, m)[ids], gaussian_filter(rng.normal(0, 1, (m, 64)), (0, 1.1))[ids, np.clip((1 - d / np.maximum(d + far, 1e-6)) * 63, 0, 63).astype(int)] * 2.0


def _above(n):
    rng = np.random.default_rng(52)
    a, r, x, z, q = _plan_grid(n)
    d, ids = _lines(seams_above(), n, rng)
    g, one, band = _rings(d, ids, n, x, z, rng, (.90, .035))
    k = n / 1024
    f = {s: noise((n, n), s * k, rng) for s in (3, 8, 24, 70, 200)}
    fine = f[8] * .5 + f[24] * .8
    # growth lines: many near the border, few and faint near the old middle
    u = (1 - g) ** 1.7 * 15 + .35 * f[70] + .10 * f[24]
    line = np.sin(2 * np.pi * u) * .5 + .5
    outer = ramp(.22, .62, 1 - g)                        # (round 2 drew them to the middle, all as strong: wood grain)
    groove = ramp(.80, 1.0, line) * outer * ramp(-.7, 1.0, f[70] + .5 * f[24])
    band = band * outer
    seam = np.exp(-(d / .0021) ** 2)
    shoulder = np.exp(-((d - .0060) / .0036) ** 2)
    relief = -.0036 * seam + .0006 * shoulder + .0050 * ramp(0, .045, d) - .00060 * groove + .0003 * band
    relief += .00028 * f[8] + .00055 * f[24] * ramp(-.5, 1.2, f[70]) + .0010 * f[70]
    chips = ramp(1.15, 1.45, f[24] + .55 * f[8]) * ramp(.004, .012, d)                    # places where the horn has flaked
    relief -= .0007 * chips
    # colour (turtle_inat_021): brown horn in bands that follow the growth lines, dark soft clouds round the old middle, and only a breath of dried silt
    soft = noise((n, n), 45 * k, rng)
    horn = mix(np.array([.082, .062, .037]), np.array([.036, .033, .025]), ramp(-1.4, 1.4, .8 * band + .5 * f[200] + (one - .5) * .8))
    cloud = ramp(.0, 1.25, 1.25 * g + .60 * soft + .50 * f[200])
    horn = mix(horn, np.array([.017, .019, .021]), .84 * cloud)
    horn = horn * (1 + .10 * f[24] + .08 * f[8] + .05 * f[3])[..., None] * (1 - .30 * groove)[..., None]
    film = ramp(-.6, 2.2, .7 * f[200] + .5 * soft + .30 * f[24] + .8 * groove) * (.45 + .55 * ramp(.0, .9, r))
    c = mix(horn, np.array([.105, .104, .080]), .17 * film)
    c = mix(c, np.array([.17, .160, .120]), .16 * ramp(1.1, 2.2, f[24] + .6 * f[8] + .4 * f[200]))                            # flecks
    c = mix(c, np.array([.020, .019, .017]), .62 * shoulder * ramp(-1.6, .4, f[24]))
    c = mix(c, np.array([.215, .205, .165]), .74 * np.exp(-(d / .0017) ** 2) * ramp(-1.7, -.2, f[24] + .4 * f[70]))
    lip = ramp(.980, .994, r)                                                            # the thin yellow edge all round
    c = mix(c, np.array([.30, .225, .100]) * (1 + .25 * f[24])[..., None], .72 * lip * ramp(-1.9, .2, f[24] + .6 * f[70]))
    rough = .24 + .20 * film + .05 * f[24] - .06 * (1 - film) * ramp(.3, .8, r)
    return np.clip(c, 0, 1), relief, np.clip(rough, .18, .9)


def _below(n):
    rng = np.random.default_rng(23)
    a, r, x, z, q = _plan_grid(n)
    k = n / 1024
    f = {s: noise((n, n), s * k, rng) for s in (3, 8, 24, 70, 200)}
    e = T.plastron_line()
    im = Image.new("L", (n, n), 0)
    ImageDraw.Draw(im).polygon([tuple(map(float, p)) for p in _to_px(e[:, 0], e[:, 1], n)], fill=255)
    inside = np.asarray(im) > 0
    rim_ = distance_transform_edt(inside) * T.PLAN_W / n
    w = lambda zz: np.interp(zz, e[:len(e) // 2, 1][np.argsort(e[:len(e) // 2, 1])], e[:len(e) // 2, 0][np.argsort(e[:len(e) // 2, 1])])      # noqa: E731
    # plastron: a seam down the middle, five across, the small plate at the throat
    ls = [[(0, -.36), (.003, -.12), (0, .07), (.002, .29)]]
    for zz, dz in ((-.335, -.03), (-.126, .010), (.070, .004), (.250, .028)):
        ls.append([(-w(zz) * 1.05, zz + dz), (0, zz), (w(zz) * 1.05, zz + dz)])
    ls += [[(-.045, -.47), (-.030, -.39), (0, -.355), (.030, -.39), (.045, -.47)]]
    d1, _ = _lines(ls, n, rng, .003)
    # the rim's plates seen from below, and the bridge
    b = np.linspace(-np.pi, np.pi, 4001)
    px, pz = T.plan(b, 1.0)
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(px), np.diff(pz)))])
    ls = [np.stack(T.plan(np.full(3, np.interp(s[-1] * i / 24, s, b)), np.array([1.02, .9, .80])), 1) for i in range(24)]
    aa = np.linspace(-np.pi, np.pi, 300)
    ls += [np.stack(T.plan(aa, .80), 1)] + [[(sd * .16, zz), (sd * .33, zz + dz)] for sd in (-1, 1) for zz, dz in ((-.126, -.03), (.070, .02))]
    d2, _ = _lines(ls, n, rng, .003)
    streak = noise((n, n), (6 * k, 60 * k), rng)
    # plastron: honey and bone, burnt brown clouds towards its edges (turtle_023); the seams stand pale
    bone = mix(np.array([.225, .130, .042]), np.array([.285, .200, .098]), ramp(-1.3, 1.6, f[200] + .5 * streak))
    burnt = np.clip(.17 + .26 * f[70] + .16 * f[24] + .06 * f[8] + .14 * streak + .10 * f[200] + .75 * ramp(.095, .0, rim_) + .22 * ramp(.10, .40, np.abs(z + .05)), 0, 1) ** 1.4      # soft clouds, thickest at the edge
    burnt = np.maximum(burnt, .8 * ramp(1.3, 2.3, f[8] + .5 * f[24]) * ramp(-.4, 1.2, f[70]))      # and flecks
    c1 = mix(bone * (1 + .07 * f[8] + .05 * streak)[..., None], np.array([.085, .040, .022]), .85 * burnt)
    c1 = mix(c1, np.array([.34, .28, .20]), .60 * np.exp(-(d1 / .0042) ** 2) * ramp(-1.8, 0, f[24]))
    r1 = -.0014 * np.exp(-(d1 / .0016) ** 2) + .0003 * f[24] + .00015 * f[8]
    # rim and bridge from below: brown black with a grey bloom, honey at the bridge
    c2 = mix(np.array([.055, .034, .026]), np.array([.17, .115, .075]), ramp(.1, 1.5, f[24] + .6 * f[8] + .4 * f[70]))
    c2 = mix(c2, np.array([.26, .20, .12]), .6 * ramp(.80, .62, r) * ramp(-1, 1, f[70]))
    c2 = mix(c2, np.array([.27, .24, .19]), .7 * np.exp(-(d2 / .0030) ** 2))
    c2 = mix(c2, np.array([.36, .265, .105]), .75 * ramp(.965, .985, r))
    hollow = ramp(.83, .74, r) * (1 - np.exp(-((z + .075) / .205) ** 6))                                  # the hollow over the legs is dark skin
    c2 = mix(c2, np.array([.05, .047, .042]), hollow)
    r2 = -.0020 * np.exp(-(d2 / .0020) ** 2) * (1 - hollow) + .0005 * f[24] + .0002 * f[8]
    t = inside
    return np.clip(np.where(t[..., None], c1, c2), 0, 1), np.where(t, r1, r2), np.where(t, .42 + .12 * burnt, .55)


# ---------------------------------------------------------------------------------------------------------------- soft skin

def _pebbles(U, V, pitch, rng, wob=.32, wrap=None):
    """Scales: (distance to the border of each, its number) over coordinates U, V in shell lengths. `pitch`: (across, down)."""
    u0, u1, v0, v1 = U.min(), U.max(), V.min(), V.max()
    gx, gy = np.arange(u0 - 2 * pitch[0], u1 + 2 * pitch[0], pitch[0]), np.arange(v0 - 2 * pitch[1], v1 + 2 * pitch[1], pitch[1])
    gx, gy = np.meshgrid(gx, gy)
    gx = gx + (np.arange(gx.shape[0]) % 2)[:, None] * pitch[0] / 2
    p = np.stack([gx.ravel(), gy.ravel()], 1) / pitch
    p += rng.uniform(-wob, wob, p.shape)
    q = np.stack([U.ravel(), V.ravel()], 1) / pitch
    d, i = cKDTree(p).query(q, k=2)
    gap = np.linalg.norm(p[i[:, 0]] - p[i[:, 1]], axis=1)
    e = (d[:, 1] ** 2 - d[:, 0] ** 2) / (2 * np.maximum(gap, 1e-6))
    return e.reshape(U.shape), i[:, 0].reshape(U.shape)


def _folds(phase, f, wide=.16, broken=.4):
    """Creases across the direction `phase` counts along: 0 between them .. 1 in one."""
    w = np.sin(np.pi * (phase + .45 * f[70] + .22 * f[24]))
    return np.exp(-(w / wide) ** 2) * ramp(-1.4, broken, f[70] + .6 * f[24]), np.abs(w)


SLATE, SMOKE, PALE = np.array([.032, .034, .031]), np.array([.068, .068, .060]), np.array([.190, .182, .150])


def _neck_skin(n, rng):
    r, c, u, v = _grid(n, T.NECK_AT_)
    sh, k = u.shape, n / 1024
    f = {s: noise(sh, s * k, rng, (False, True)) for s in (3, 8, 24, 70, 200)}
    U, V = u * .42, v * .30                              # shell lengths round it and along it
    back = np.sin(np.pi * np.clip(u, 0, 1)) ** 1.0       # 0 the throat .. 1 the nape
    e, i = _pebbles(U + .0015 * f[24], V + .0015 * f[24], (.0074, .0056), rng, .40)
    bead = ramp(0, .34, e)
    e2, _ = _pebbles(U, V, (.0046, .0040), rng)
    long_, _ = _folds(u * 26, f, .15)                    # folds along the neck, that let it draw in
    ring, _ = _folds(v * 15 * (1 + .4 * (1 - v)), f, .13, .9)
    much = .35 + .65 * ramp(.15, .75, back)
    relief = .0013 * bead * much + .0006 * ramp(0, .3, e2) - .0034 * long_ * (1 - .45 * back) - .0024 * ring * (.4 + .6 * (1 - v)) + .0009 * f[24]
    c_ = mix(PALE * .80, SLATE, ramp(.22, .66, back + .08 * f[70]))
    c_ = c_ * (1 + .13 * f[24] + .10 * f[8])[..., None] * rng.uniform(.88, 1.14, int(i.max()) + 1)[i][..., None]
    c_ = c_ * (.74 + .32 * bead)[..., None] * (1 - .50 * long_ - .36 * ring)[..., None]
    c_ = mix(c_, np.array([.10, .098, .085]), (.25 * ramp(.2, 1.6, f[70] + .5 * f[24]))[..., None])
    return r, c, c_, relief, .44 + .06 * f[24]


def _limb_skin(n, rng, box, hind):
    r, c, u, v = _grid(n, box)
    sh, k = u.shape, n / 1024
    f = {s: noise(sh, s * k, rng, (False, True)) for s in (3, 8, 24, 70, 200)}
    girth, long = (.42, .80) if hind else (.33, .72)
    U, V = u * girth, v * long
    ph = 2 * np.pi * u
    lat, palm = np.cos(ph), np.sin(ph)                   # the little toe's edge +1; the sole +1
    foot = ramp(.63, .70, v)
    shank = ramp(.33, .42, v) * (1 - foot)
    # big plates across the outer face and the edge of the lower leg, small beads everywhere else
    e, i = _pebbles(U + .0010 * f[24], V, (.021, .0115), rng, .38)
    plate = ramp(0, .22, e)
    big = np.clip(shank * ramp(.62, .93, lat) + .55 * shank * ramp(-.25, -.80, palm) * ramp(-.2, .9, f[70]), 0, 1)         # (round 1 had them all over: chain mail)
    e2, i2 = _pebbles(U + .0010 * f[24], V + .001 * f[24], (.0062, .0042), rng, .42)
    bead = ramp(0, .32, e2)
    ring, _ = _folds(V / .021, f, .15, .5)               # creases across, everywhere, most at the root and the elbow
    fine, _ = _folds(V / .0095 + 1.6 * f[24] + 1.5 * np.sin(ph + 1), f, .24, .7)
    at_joint = np.exp(-((v - .33) / .07) ** 2) + np.exp(-((v - .65) / .03) ** 2)
    relief = .0026 * plate * big + .0006 * bead * (1 - big) - .0036 * ring * (.55 + .55 * (1 - shank) + .5 * at_joint) * (1 - foot) - .0017 * fine * (1 - big) * (1 - foot) + .0008 * f[24]
    # the foot: bars across each toe, the web between them with folds running out along it
    toes = T.FOOT[2 if hind else 0]["toes"]
    across = np.abs(lat[..., None] - toes).min(-1)
    toe = ramp(.17, .09, across)
    q = np.clip((v - .66) / .34, 0, 1)
    bars = ramp(.25, .5, np.abs((q * 11 + .15 * f[24]) % 1 - .5) * 2)
    webline, _ = _folds(lat * 13 * np.sign(palm + 1e-9), f, .20, .6)
    relief += foot * (toe * .0022 * bars - (1 - toe) * .0014 * webline + (1 - toe) * .0005 * bead)
    out = ramp(.45, -.35, palm + .25 * f[70])            # 1: the outer face, dark; the inner face and sole paler
    c_ = mix(PALE * .62, SLATE, .18 + .82 * out)
    c_ = mix(c_, SMOKE, (.55 * (1 - shank) * (1 - foot) * ramp(-1, 1, f[70]))[..., None])
    c_ = c_ * (1 + .14 * f[24] + .08 * f[8])[..., None]
    c_ = c_ * mix(1.0, .62 + .46 * plate, big)[..., None] * mix(.82 + .22 * bead, 1.0, np.maximum(big, foot))[..., None]
    c_ = c_ * (1 - .46 * ring * (1 - foot))[..., None] * (1 - .26 * fine * (1 - foot) * (1 - big))[..., None] * (1 - foot * (1 - toe) * .38 * webline)[..., None]
    c_ = c_ * mix(1.0, .62 + .50 * bars, foot * toe)[..., None]
    c_ = mix(c_, np.array([.165, .160, .140]), (.45 * big * plate * ramp(.2, 1.3, f[24] + .5 * f[70]))[..., None])
    return r, c, c_, relief, .44 + .05 * f[24]


def _sock_skin(n, rng):
    r, c, u, v = _grid(n, T.SOCK_AT)
    sh, k = u.shape, n / 1024
    f = {s: noise(sh, s * k, rng, (False, True)) for s in (3, 8, 24, 70, 200)}
    a, _ = _folds(v * 34, f, .22, .5)
    b, _ = _folds(u * 30 + v * 9, f, .18, .8)
    e, _ = _pebbles(u * .9, v * .9, (.010, .008), rng)
    c_ = mix(PALE * .75, SMOKE, ramp(-1, 1, f[70])) * (1 + .1 * f[24])[..., None] * (1 - .42 * np.maximum(a, .25 * b))[..., None]
    return r, c, c_, -.0038 * a - .0008 * b + .0008 * ramp(0, .3, e), np.full(sh, .46)


def _small(n, rng):
    out = []
    r, c, u, v = _grid(n, T.TAIL_AT)
    f = {s: noise(u.shape, s * n / 1024, rng, (False, True)) for s in (8, 24, 70)}
    ring, _ = _folds(v * 16, f, .2, .4)
    e, _ = _pebbles(u * .2, v * .17, (.012, .008), rng)
    out.append((r, c, mix(SMOKE, SLATE, ramp(-1, 1, f[70])) * (.6 + .45 * ramp(0, .3, e))[..., None] * (1 - .4 * ring)[..., None], .0016 * ramp(0, .3, e) - .002 * ring, np.full(u.shape, .44)))
    r, c, u, v = _grid(n, T.CLAW_AT)
    f = noise(u.shape, (30 * n / 1024, 5 * n / 1024), rng)
    out.append((r, c, mix(np.array([.045, .038, .030]), np.array([.42, .36, .25]), ramp(.25, .95, v + .05 * f)) * (1 + .10 * f)[..., None], .0002 * f, np.full(u.shape, .30)))
    return out


# ---------------------------------------------------------------------------------------------------------------- the head

YELLOW = np.array([.66, .43, .045])
# the yellow marks, head lengths: from the side (u, y, half long, half high, lean in degrees), then from above (u, how far from the middle, half long, half wide)
MARKS = ((.868, .072, .038, .078, -14), (.585, .165, .026, .046, 12), (.545, -.005, .058, .056, 10), (.565, .085, .020, .032, 20), (.690, -.026, .052, .018, -4))
STREAK = ((.050, .020), (.075, .075), (.150, .108), (.230, .120), (.300, .134))                       # over the ear drum
MARKS_ABOVE = ((.470, .105, .040, .024), (.910, .058, .036, .022), (.330, .060, .026, .014))


def _head_skin(n, rng):
    r, c, uu, v = _grid(n, T.HEAD_AT_)
    sh, k = uu.shape, n / 1024
    f = {s: noise(sh, s * k, rng, (False, True)) for s in (3, 8, 24, 70, 200)}
    u, ph = -.10 + 1.10 * v, 2 * np.pi * np.clip(uu, 0, 1)
    x, y = T.head_plain(np.clip(u, -.1, .9995), ph)
    ax = np.abs(x)
    wid, top, low = (T._h[q](np.clip(u, -.1, .9995)) for q in ("wid", "top", "low"))
    crown = ramp(.55, .92, (y - low) / np.maximum(top - low, 1e-6))
    mouth = T.MOUTH(np.clip(u, 0, 1))
    fore = ramp(.47, .505, u)
    line = np.exp(-((y - mouth) / .0065) ** 2) * fore
    d_eye = np.hypot(u - T.EYE[0], (y - T.EYE[1]) * 1.02) + 10 * (ax < .4 * wid)
    ear = np.hypot((u - T.EAR[0]) / T.EAR[2], (y - T.EAR[1]) / T.EAR[3]) + 10 * (ax < .4 * wid)
    # one big smooth shield over the crown, a few plates on the cheeks, all shiny; pebbled skin behind and on the throat
    e, i = _pebbles(u * .9 + .012 * f[24] * .5, y + .012 * f[24] * .5, (.17, .135), rng, .30)
    plate = np.exp(-(e / .011) ** 2) * ramp(-1.0, .5, f[70] + .4 * f[24]) * (1 - crown * .5) * ramp(1.02, 1.12, ear) * ramp(.50, .44, u) * ramp(.02, .10, u) * (y > mouth - .02)
    e2, _ = _pebbles(u, ph * .32, (.028, .024), rng)
    soft = np.clip(ramp(.10, .0, u) + ramp(.03, .09, mouth - y) * ramp(.60, .40, u) + ramp(.12, .17, mouth - y), 0, 1)
    bead = ramp(0, .3, e2)
    fold, _ = _folds(y * 26 + 4 * u, f, .2, .7)
    c_ = mix(np.array([.022, .023, .023]), np.array([.050, .049, .043]), ramp(-1, 1.3, f[70])) * (1 + .12 * f[24] + .06 * f[8])[..., None]
    c_ = mix(c_, np.array([.105, .074, .045]), (.22 * crown * ramp(0, 1.5, f[70] + .6 * f[24]))[..., None])
    # the upper jaw's sheath: smooth, blue grey to horn; the lower jaw paler
    jaw = fore * ramp(-.004, .008, y - mouth) * ramp(.165, .125, y - mouth) * ramp(.055, .085, d_eye) * ramp(.50, .56, u)
    c_ = mix(c_, np.array([.215, .232, .222]) * (1 + .10 * f[24])[..., None], .88 * jaw)
    chin = fore * ramp(.004, -.008, y - mouth) * ramp(-.150, -.105, y - mouth)
    c_ = mix(c_, np.array([.30, .295, .25]) * (1 + .08 * f[24])[..., None], .85 * chin)
    lip_ = chin * ramp(-.050, -.014, y - mouth)                          # the lower jaw's own edge is bone
    c_ = mix(c_, np.array([.47, .44, .33]), .75 * lip_)
    throat = mix(mix(PALE * .70, SLATE * 1.6, ramp(-.4, 1.4, f[70])), SLATE, ramp(-.12, .06, y)) * (.72 + .36 * bead)[..., None] * (1 - .35 * fold)[..., None]
    c_ = mix(c_, throat, soft * (1 - .9 * chin))
    c_ = c_ * (1 - .55 * plate * (1 - soft))[..., None]
    # the ear drum: a big round plate, brown, in a dark ring
    c_ = mix(c_, mix(np.array([.032, .030, .026]), np.array([.088, .056, .030]), ramp(-1.2, 1.9, f[24] + .8 * f[70] + .8 * (1 - ear))) * (1 + .16 * f[8])[..., None], ramp(1.03, .93, ear))
    c_ = c_ * (1 - .62 * np.exp(-((ear - 1.04) / .07) ** 2))[..., None]
    # the marks
    wob = .10 * f[70] + .09 * f[24] + .03 * f[8]
    m = np.zeros(sh)
    for mu, my, a, b, lean in MARKS:
        co, si = np.cos(np.radians(lean)), np.sin(np.radians(lean))
        p, q = ((u - mu) * co + (y - my) * si) / a, (-(u - mu) * si + (y - my) * co) / b
        m = np.maximum(m, ramp(1.16, .74, np.hypot(p, q) + 1.5 * wob) * (ax > .45 * wid))
    s = np.array(STREAK)
    g = np.linspace(0, 1, 40)
    line_ = np.stack([np.interp(g, np.linspace(0, 1, len(s)), s[:, j]) for j in (0, 1)], 1)
    ds, _ = cKDTree(line_).query(np.stack([u.ravel(), y.ravel()], 1))
    m = np.maximum(m, ramp(1.25, .70, ds.reshape(sh) / (.018 + .010 * ramp(.1, .28, u)) + 1.6 * wob) * (ax > .45 * wid))
    for mu, mx, a, b in MARKS_ABOVE:
        m = np.maximum(m, ramp(1.18, .74, np.hypot((u - mu) / a, (ax - mx) / b) + wob) * (y > .10))
    c_ = mix(c_, mix(np.array([.50, .30, .040]), np.array([.66, .50, .125]), ramp(.55, 1.0, m)) * (1 + .13 * f[24] + .06 * f[8])[..., None], .92 * ramp(.0, .75, m))
    # eye: dark lids in rings; mouth: a dark line; nostrils
    c_ = mix(c_, np.array([.026, .027, .025]) * (1 + .28 * np.sin(d_eye * 300 + 1.1 * f[24]))[..., None], ramp(.100, .086, d_eye))
    c_ = mix(c_, np.array([.018, .014, .012]), .92 * line)
    snout = ramp(.93, .965, u) * (y > .055)
    c_ = mix(c_, np.array([.035, .036, .036]), .85 * snout)
    relief = -.0016 * plate * (1 - soft) + .0010 * bead * soft - .0014 * fold * soft - .0014 * line + .00022 * f[24] + .00010 * f[8]
    relief += .0005 * np.sin(d_eye * 300 + 1.1 * f[24]) * ramp(.092, .080, d_eye) + .00025 * m
    relief = relief * ramp(1.0, .90, u)                                 # nothing but the shape at the snout's pole: anything drawn there runs into rays
    rough = mix(.22, .54, soft) + .05 * f[24]
    # the eyeball
    r2, c2, a, b = _grid(n, T.EYE_AT)
    q = np.hypot(a - .5, b - .5) / .49
    t = np.arctan2(b - .5, a - .5)
    g = np.random.default_rng(4)
    ray = noise((64, 720), (30, 3), g, (False, True))[(np.clip(q, 0, 1) * 63).astype(int), ((t / (2 * np.pi) % 1) * 719).astype(int)]
    iris = mix(np.array([.20, .215, .035]), np.array([.060, .085, .025]), ramp(.26, .47, q)) * (1 + .22 * ray)[..., None]
    iris = mix(iris, np.array([.30, .28, .07]), ramp(.235, .215, q) * .6)
    ec = mix(iris, np.array([.002, .002, .002]), ramp(.195, .180, q))
    ec = mix(ec, np.array([.008, .008, .007]), ramp(.46, .52, q))
    # the nose: blue black, a paler rim, the two holes
    r3, c3, a, b = _grid(n, T.NOSE_AT)
    x3, y3 = (a - .5) * T.NOSE[0] * 3, (.5 - b) * T.NOSE[1] * 3
    s3 = noise(a.shape, 6 * k, rng)
    e3 = np.sqrt(((np.abs(x3) - .0275) / .0165) ** 2 + (y3 / .0205) ** 2)
    nc = mix(np.array([.040, .045, .048]), np.array([.095, .105, .108]), np.exp(-((e3 - 1.25) / .20) ** 2)) * (1 + .10 * s3)[..., None]
    nc = mix(nc, np.array([.003, .003, .003]), ramp(1.05, .80, e3))
    nose = (r3, c3, np.clip(nc, 0, 1), .00010 * s3, np.full(a.shape, .26))
    return [nose, (r, c, np.clip(c_, 0, 1), relief, np.clip(rough, .2, .9)), (r2, c2, np.clip(ec, 0, 1), np.zeros(q.shape), np.full(q.shape, .04))]


def _fill(rows, n, base):
    c, r, q = np.empty((n, n, 3)), np.zeros((n, n)), np.full((n, n), .6)
    c[:] = base
    for a, b, cc, rr, qq in rows:
        c[a, b], r[a, b], q[a, b] = cc, rr, qq
    return c, r, q


@functools.lru_cache(2)
def maps(n=1024):
    rng = np.random.default_rng(12)
    rows = [_neck_skin(n, rng), _limb_skin(n, rng, T.FORE_AT, False), _limb_skin(n, rng, T.HIND_AT, True), _sock_skin(n, rng), *_small(n, rng)]
    soft = _fill(rows, n, SLATE)
    head = _fill(_head_skin(n, rng), n, SLATE)
    four = [_above(n), _below(n), soft, head]
    put = lambda k: np.concatenate([np.concatenate([four[0][k], four[1][k]], 1), np.concatenate([four[2][k], four[3][k]], 1)], 0)      # noqa: E731
    return {"color": np.clip(put(0), 0, 1), "relief": put(1) * LIFE, "rough": np.clip(put(2), .03, 1)}
