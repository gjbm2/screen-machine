"""The ground of the terrarium's two enclosures: the pool's bed, the bank, and the section of it that stands against the glass (24 Dec 2026, stage "shapes").

The heights are the scene file's (terrarium_set.Enclosure.height: what the turtles walk on), roughened by a few millimetres. The surface is laid from scans (Poly Haven, CC0): south,
a muddy river bank with rotting leaves, bare wet mud at the water's edge, silt and stones under it; north, a sand beach going down into the pool, leaves only at the back.
What the water does is painted by height: a dark wet band, brown silt below.

    ground(screen, n) -> {"points", "faces", "uv", "maps"}         screen 0 south, 1 north; n: texels across the 1.65 m (4096 to keep: 2,480 a metre)
"""
from __future__ import annotations

import functools

import numpy as np
from scipy.ndimage import map_coordinates

from aquarium.service.world import terrarium_set as TS
from aquarium.tools import terrarium_sketch as S
from aquarium.tools.terrarium_draw import mix, noise, ramp
from aquarium.tools.terrarium_wood import enclosure, scan

METRES = {"mud_forest": 2.35, "damp_sand": 2.04, "dry_decay_leaves": 2.0, "ganges_river_pebbles": 2.16}
DEEP = {"mud_forest": 28, "damp_sand": 12, "dry_decay_leaves": 14, "ganges_river_pebbles": 30}          # millimetres, bottom to top
SKIRT = .37                                              # metres of the section against the glass
STEP = .006


def _lay(name, x, z, scale=1.0, shift=(0, 0), turn=0.0):
    """A scan laid flat on the ground: (colour, relief)."""
    c, d = scan(name, DEEP[name])
    n, m = len(c), METRES[name] * scale
    co, si = np.cos(turn), np.sin(turn)
    u, v = ((x * co - z * si) / m + shift[0]) % 1 * n, ((x * si + z * co) / m + shift[1]) % 1 * n
    pad = lambda a: np.concatenate([np.concatenate([a, a[:, :1]], 1), np.concatenate([a, a[:, :1]], 1)[:1]], 0)      # noqa: E731
    one = lambda a: map_coordinates(pad(a), [v, u], order=1)      # noqa: E731
    return np.stack([one(c[..., i]) for i in range(3)], -1), one(d) * scale


def _warp(x, d):
    """A shore is never ruled: where a place takes its height from, up to a few centimetres off; nothing at the glass, whose line the scene file gives."""
    far = np.clip(d / .10, 0, 1)
    s = np.sin
    wx = .014 * s(11 * d + 6 * x + 1)
    wd = .020 * s(8.3 * x + 2) + .012 * s(19 * x + 7 * d + 1) + .0045 * s(43 * x - 19 * d + 2)            # broad bays: finer ones hang down a slope like a curtain (round 4)
    return wx * far, wd * far


@functools.lru_cache(1)
def _lumps():
    """Unevenness of no pattern (round 3's was made of sines: an egg box), metres, one value each 5 mm."""
    g = np.random.default_rng(31)
    return .0034 * noise((220, 360), 44, g) + .0016 * noise((220, 360), 13, g) + .0010 * noise((220, 360), 4, g)


def _height(room, x, z):
    wx, wd = _warp(x, -z)
    if room is enclosure(1):
        wx, wd = .45 * wx, .45 * wd                      # a long flat beach shows every wave
    lump = map_coordinates(_lumps(), [np.asarray(-z) / .005 + 5, (np.asarray(x) + S.HALF_W) / .005 + 5], order=1, mode="nearest")
    P = np.stack([np.clip(x + wx, -S.HALF_W, S.HALF_W).ravel(), 0 * x.ravel(), np.clip(z - wd, -room.depth, 0).ravel()], 1)
    return room.height(P).reshape(x.shape) + lump * np.clip(-z / .06, 0, 1)


def _look(room, beach, x, z, n_noise):
    """Colour, relief and roughness of the ground at places seen from above (h x w grids of x and z)."""
    wl = room.wl
    y = _height(room, x, z) - wl
    # the scans are laid along the ground, not dropped on it from above: down a steep bank they keep their grain
    down = np.gradient(y, axis=0) / np.gradient(z, axis=0)
    from scipy.ndimage import gaussian_filter
    step = np.abs(np.gradient(z, axis=0))
    flat, z = z, -np.cumsum(np.sqrt(1 + gaussian_filter(down, 2) ** 2) * step, 0)
    rng = np.random.default_rng(5 if beach else 4)
    f = {s: noise(x.shape, s * n_noise / 1650, rng) for s in (25, 90, 300)}                      # sizes in millimetres
    sand, ds = _lay("damp_sand", x, z, .8, (.1, .3))
    mud, dm = _lay("mud_forest", x, z, .55, (.52, .10), .6)
    leaf, dl = _lay("dry_decay_leaves", x, z, .55, (.2, .7), .3)
    stone, dp = _lay("ganges_river_pebbles", x, z, .55, (.4, .1), 1.1)
    sand = sand * (np.array([.60, .76, .98]) if beach else np.array([.40, .53, .70]))      # the scan is an orange beach; south it is river silt
    mud = mud * np.array([1.30, 1.28, 1.22])
    leaf = leaf * np.array([.48, .56, .57])
    back = ramp(.30, .60, -flat - TS.edge(room.g["edge"], x) + .06 * f[90])                                      # how far inland
    if beach:
        soil = ramp(-.2, .5, back * 2 - .9 + .25 * f[300])
        litter = ramp(.4, 1.0, .5 * f[90] + .5 * f[25] + 1.4 * back - .7)
        pebble = ramp(.65, .95, .55 * f[90] + .35 * f[300] - .35 * np.abs(y + .05) / .08)
    else:
        soil = np.maximum(ramp(-.02, .035, y + .016 * f[90]), .75 * ramp(-.3, .8, f[90] + .6 * f[300] + .3 * f[25]))
        litter = ramp(.10, .65, .7 * f[90] + .5 * f[25] + ramp(.03, .12, y) - .30)
        pebble = ramp(.35, .75, .6 * f[90] + .5 * f[300] - .1)
    c, r = mix(sand, mud, soil), ds * (1 - soil) + dm * soil
    pebble = pebble * (1 - soil) * ramp(-.003, .006, dp)
    c, r = mix(c, stone * np.array([.62, .58, .50]), pebble), r * (1 - pebble) + (dp + .002) * pebble
    litter = litter * ramp(.004, .018, y) * ramp(-.0015, .0010, dl + .001 * f[25])
    c, r = mix(c, leaf, litter), r * (1 - litter) + (dl + .003) * litter
    c = c * (1 + .06 * f[90] + .05 * f[300])[..., None]
    c = c * mix(1.0, np.array([.74, .70, .66]) if beach else np.array([.54, .50, .47]), ramp(.004, .035, y + .006 * f[90]))          # the land is dark earth, never dry
    edge_ = y + .004 * f[90]
    wet = ramp(.030, .008, edge_)
    c = c * (1 - .50 * wet)[..., None]
    under = ramp(.002, -.015, edge_)
    silt = under * ramp(-.9, 1.1, f[90] + .5 * f[25] - 220 * r)
    c = mix(c, np.array([.105, .078, .042]), .42 * silt)
    return np.clip(c, 0, 1), r, np.clip(.92 - .36 * wet, .5, 1)


@functools.lru_cache(1)
def ground(screen=0, n=2048):
    room = enclosure(screen)
    W, B = 2 * S.HALF_W, room.depth
    h0, h1 = round(n * B / W), round(n * SKIRT / W)
    tx, tz = np.meshgrid((np.arange(n) + .5) / n * W - S.HALF_W, -(np.arange(h0) + .5) / h0 * B)
    c, r, q = _look(room, screen == 1, tx, tz, n)
    # the section against the glass: packed sand and mud pressed flat on it, darker with depth, fine roots, green where the light gets in
    rng = np.random.default_rng(6 + screen)
    x = (np.arange(n) + .5) / n * W - S.HALF_W
    top = room.height(np.stack([x, 0 * x, 0 * x], 1))
    X, D = np.meshgrid(x, (np.arange(h1) + .5) / h1 * SKIRT)
    low = top.max() - top[None] + D                      # depth under the highest place: earth lies in level beds, whatever the slope cut through them
    a, da = _lay("damp_sand", X, low, .5, (.3, .2))
    b, db = _lay("mud_forest", X, low, .4, (.1, .6))
    b = (b @ np.array([.30, .59, .11]))[..., None] * np.array([1.30, .98, .68]) * .8 + .2 * b
    from scipy.ndimage import gaussian_filter as soften
    b = .35 * b + .65 * soften(b, (18 * n / 1650, 18 * n / 1650, 0))          # earth cut through and pressed on the glass: the scan's leaves lie on top, not in it
    f = {s: noise(X.shape, s * n / 1650, rng) for s in (25, 90)}
    beds = noise((round(1.6 * h1), n), (12 * n / 1650, 260 * n / 1650), rng)
    layer = map_coordinates(beds, [np.clip((low + .008 * f[90]) / SKIRT * h1, 0, len(beds) - 1), np.broadcast_to(np.arange(n), X.shape)], order=1)
    g = {s: noise(X.shape, max(s * n / 1650, .7), rng) for s in (1.1, 2.6, 6.5)}           # grit, crumbs, clods, in millimetres
    crumb = .16 * g[1.1] + .20 * g[2.6] + .15 * g[6.5]
    hole = ramp(-.9, -1.9, g[2.6] + .8 * g[6.5])          # dark gaps between crumbs, where the earth does not touch the glass
    grit = ramp(1.7, 2.4, g[1.1] + .5 * g[2.6])
    over = (top - room.wl)[None] - D                     # each texel's height over the water
    st, dst = _lay("ganges_river_pebbles", X, low, .42, (.6, .2), .4)
    s_c = mix(a * (np.array([.52, .64, .76]) if screen else np.array([.30, .36, .44])), b * (np.array([.80, .84, .86]) if screen else np.array([.62, .62, .62])), ramp(-.6, .7, layer) if screen else .85)
    s_c = s_c * (1 + .16 * layer + .10 * f[25] + .10 * f[90])[..., None] * np.clip(1 + crumb - .55 * hole, .25, 1.9)[..., None]
    s_c = mix(s_c, np.array([.17, .145, .11]), .55 * grit)
    y_ = top[None] - D                                   # height in the tank
    drain = ramp(.018, -.018, y_ + .405 + .012 * f[90] + .008 * f[25])             # washed stones at the bottom of a planted bank, to drain it
    lone = ramp(.7, 1.0, f[25] + .5 * f[90]) * ramp(.03, .06, D) * (1 - drain) * ramp(.004, .009, dst)
    rock = np.maximum(drain * ramp(-.004, .004, dst), lone)
    s_c = mix(s_c, st * np.array([.62, .62, .60]), rock)
    humus = ramp(.034, .010, D + .008 * f[25] + .006 * f[90]) * ramp(-.01, .02, over)
    s_c = mix(s_c, np.array([.020, .015, .010]) * (1 + .5 * f[25])[..., None], .85 * humus)
    root = np.zeros(X.shape)                             # pale rootlets pressed on the glass, down from what grows above
    for _ in range(26 if screen == 0 else 9):
        x0, long, w = rng.uniform(-.2 if screen == 0 else .3, .82), rng.uniform(.03, .15), rng.uniform(.0006, .0016)
        way = x0 + rng.uniform(-.25, .25) * D + .006 * np.sin(D * rng.uniform(40, 110) + rng.uniform(0, 6)) + .0025 * np.sin(D * rng.uniform(200, 400))
        root = np.maximum(root, ramp(1.3, .6, np.abs(X - way) / (w * (1.1 - .8 * np.clip(D / long, 0, 1)))) * ramp(long, .8 * long, D))
    root = root * ramp(-.05, .02, over)
    s_c = mix(s_c, np.array([.26, .20, .12]), .75 * root)
    wet_glass = ramp(.0, -.02, over)
    s_c = mix(s_c, np.array([.040, .055, .018]), .50 * wet_glass * ramp(-.3, 1.2, f[90] + .5 * f[25] - 8 * np.clip(D - .1, 0, 1)))         # green film where the water stands against the glass
    s_c = mix(s_c, np.array([.045, .070, .018]), .75 * ramp(.022, .0, D + .008 * f[25]) * ramp(-.5, .8, f[90] + .4 * f[25]))
    da = da * (1 - rock) + (dst * 2 + .004) * rock + .002 * root + .004 * (crumb - .8 * hole) * (1 - rock)
    maps = {"color": np.concatenate([c, np.clip(s_c, 0, 1)]), "relief": np.concatenate([r, .25 * (da + db)]), "rough": np.concatenate([q, np.full(X.shape, .45)])}
    # the mesh: a grid, lifted by the scans' own relief where a grid can hold it
    gx, gd = np.linspace(-S.HALF_W, S.HALF_W, round(W / STEP) + 1), np.linspace(0, B, round(B / STEP) + 1)
    GX, GD = np.meshgrid(gx, gd)
    from scipy.ndimage import gaussian_filter
    soft = gaussian_filter(r, STEP / W * n * .5)
    lift = map_coordinates(soft, [np.clip(GD / B * h0 - .5, 0, h0 - 1), np.clip((GX / W + .5) * n - .5, 0, n - 1)], order=1)
    Y = _height(room, GX, -GD) + np.clip(lift, -.006, .008)
    tall = (h0 + h1) / 1.0
    P = np.stack([GX, Y, -GD], -1).reshape(-1, 3)
    UV = np.stack([GX / W + .5, GD / B * h0 / tall], -1).reshape(-1, 2)
    rows, cols = GX.shape
    from aquarium.tools.terrarium_turtle import quads
    F = quads(rows, cols)
    v = np.linspace(0, 1, 9)
    SP = np.stack([np.repeat(gx[None], 9, 0), Y[0][None] - v[:, None] * SKIRT, np.zeros((9, cols))], -1).reshape(-1, 3)
    SU = np.stack([np.repeat(gx[None] / W + .5, 9, 0), (h0 + v[:, None] * h1 + 0 * gx[None]) / tall], -1).reshape(-1, 2)
    F2 = quads(9, cols, True) + len(P)
    maps["relief"] = maps["relief"] - np.concatenate([np.clip(soft, -.006, .008), np.zeros(X.shape)])          # what the mesh already carries
    return {"points": np.concatenate([P, SP]), "faces": np.concatenate([F, F2]), "uv": np.concatenate([UV, SU]), "maps": maps, "grid": (gx, gd, Y)}


def surface(screen=0):
    """The ground's own mesh as a grid: x's, distances behind the glass, heights (what lies on it is laid by this)."""
    return ground(screen, 1024)["grid"]
