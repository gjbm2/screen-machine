"""The skins of the discus tank's set (aquarium/tools/planted_set.py): worn root wood, four leaves on one sheet, pale sand. Tiles in numpy, nothing from a photograph's
pixels; made in minutes, so they stay in a file of their own and are not made again when a shape changes.

    from aquarium.tools import planted_set as P
    P.maps()                                     # all of them, kept in ~/.cache

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_set tiles OUT.jpg
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import map_coordinates

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import hx

step = N.smoothstep
WOOD_TILE = (.14, .42)                                             # metres of the wood's skin: round a limb, along it
SAND_TILE = .15

SHAPES = {
    "almond": dict(half=[(0, .012), (.05, .07), (.2, .165), (.45, .265), (.65, .315), (.8, .285), (.92, .165), (.98, .06), (1, 0)], lobes=0, veins=9, slope=.42),
    "oak": dict(half=[(0, .012), (.05, .05), (.2, .13), (.45, .235), (.65, .29), (.82, .235), (.94, .12), (1, 0)], lobes=5, veins=6, slope=.62),
    "guava": dict(half=[(0, .012), (.04, .06), (.18, .185), (.38, .245), (.6, .225), (.8, .14), (.93, .05), (1, 0)], lobes=0, veins=13, slope=.34),
    "willow": dict(half=[(0, .010), (.05, .035), (.2, .085), (.42, .115), (.65, .100), (.85, .05), (1, 0)], lobes=0, veins=17, slope=.22)}
CELLS = {n: ((i % 2) * .5, (i // 2) * .5, .5, .5) for i, n in enumerate(SHAPES)}             # where each lies on the leaf map


def _half(kind, t):
    s = SHAPES[kind]
    from scipy.interpolate import PchipInterpolator
    h = PchipInterpolator(*np.array(s["half"]).T)(np.clip(t, 0, 1))
    if s["lobes"]:
        h = h * (1 - .42 * step(.08, .2, t) * (1 - step(.93, 1, t)) * np.abs(np.cos(np.pi * (t * s["lobes"] + .1))) ** 1.6)
    return np.maximum(h, 0)


# ------------------------------------------------------------------------------------------------------------------------------- the skins

def _streak(shape, across, along, rng):
    """Even noise that runs round at the edges, `across` and `along` its grain in texels, unit size."""
    h, w = shape
    f = np.fft.rfft2(rng.normal(size=shape))
    ky, kx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
    q = np.fft.irfft2(f * np.exp(-2 * np.pi ** 2 * ((kx * across) ** 2 + (ky * along) ** 2)), s=shape)
    return q / q.std()


def _bump(h, metres, strength=1.0):
    """A glTF normal map (green up) of a height in metres on a tile `metres` wide and high; the edges run round."""
    gy, gx = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 / (metres[1] / h.shape[0]), (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 / (metres[0] / h.shape[1])
    n = np.stack([-gx * strength, gy * strength, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return (n * 127.5 + 127.5).round().astype(np.uint8)


def _bytes(c):
    from aquarium.tools.assets_gltf import linear_to_srgb
    return (np.clip(linear_to_srgb(np.clip(c, 0, 1)), 0, 1) * 255).round().astype(np.uint8)


def _mix(a, b, k):
    k = np.clip(k, 0, 1)[..., None]
    return a * (1 - k) + b * k


def tile_wood(w=1024, h=2048):
    """Weathered root wood: long fibres that part round knots, dark checks between them, pale worn ribs. The grain runs along the tile's height."""
    rng = np.random.default_rng(4)
    s = (h, w)
    Y, X = np.meshgrid(np.arange(h, dtype=float), np.arange(w, dtype=float), indexing="ij")
    dx = 26 * _streak(s, 90, 210, rng) + 7 * _streak(s, 22, 70, rng)
    knot = np.zeros(s)
    for _ in range(5):                                                               # knots: the grain goes round them
        cx, cy, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(16, 34)
        ax, ay = (X - cx + w / 2) % w - w / 2, ((Y - cy + h / 2) % h - h / 2) / 2.3
        d = np.hypot(ax, ay)
        dx += np.sign(ax) * -r * .9 * np.exp(-(d / (2.6 * r)) ** 2) * np.minimum(np.abs(ax) / (.4 * r), 1)
        knot = np.maximum(knot, np.exp(-(d / (.62 * r)) ** 2))
    bent = lambda q: map_coordinates(q, [Y, X + dx], order=1, mode="wrap")      # noqa: E731
    broad, fibre, hair = bent(_streak(s, 17, 420, rng)), bent(_streak(s, 5.0, 240, rng)), bent(_streak(s, 1.5, 85, rng))
    slow = _streak(s, 70, 190, rng)
    check = np.exp(-(bent(_streak(s, 9, 330, rng)) / .055) ** 2) * step(.1, 1.1, bent(_streak(s, 26, 150, rng)))      # splits along the grain
    pore = step(1.7, 2.6, _streak(s, 1.6, 6, rng))
    rib = 1 - np.abs(np.tanh(broad * .9))                                              # sharp edged, as weathered wood is
    up = .42 * np.tanh(broad) + .30 * fibre * .5 + .16 * hair * .5 - .30 * rib ** 6
    height = .00085 * up - .0016 * check - .0007 * knot - .0003 * pore
    dark, mid, pale, red = hx("#2A170D"), hx("#6B4527"), hx("#B08A5E"), hx("#6A3218")
    k = .47 + .24 * np.tanh(broad) + .12 * fibre + .09 * hair + .06 * slow
    c = _mix(np.broadcast_to(dark, (*s, 3)), np.broadcast_to(mid, (*s, 3)), step(.05, .48, k))
    c = _mix(c, np.broadcast_to(pale, (*s, 3)), step(.48, 1.05, k))
    c = _mix(c, np.broadcast_to(red, (*s, 3)), .45 * step(.2, 1.6, slow - .4 * fibre))
    c = _mix(c, np.broadcast_to(hx("#140B06"), (*s, 3)), np.maximum(.88 * check, np.maximum(.65 * knot, .4 * pore)))
    cavity = np.clip(1 - .75 * check - .22 * rib ** 4 - .35 * knot, 0, 1)
    rough = np.clip(.74 - .10 * np.tanh(broad) + .12 * check + .03 * hair, 0, 1)
    return {"BC": _bytes(c), "N": _bump(height, WOOD_TILE), "ORM": (np.stack([cavity, rough, 0 * rough], -1) * 255).round().astype(np.uint8)}


def tile_leaves(n=2048):
    """Four leaves that have lain in the water, one a quarter: midrib, side veins, the net between, blotches of rot, a darker edge."""
    base, relief, orm = np.empty((n, n, 3)), np.zeros((n, n)), np.zeros((n, n, 3))
    tones = {"almond": ("#7A4522", "#9A6434"), "oak": ("#5E3B20", "#84582E"), "guava": ("#6E3A1E", "#8C5230"), "willow": ("#86683C", "#A08250")}
    for i, (kind, s) in enumerate(SHAPES.items()):
        x0, y0, w, h = CELLS[kind]
        q = slice(int(y0 * n), int((y0 + h) * n)), slice(int(x0 * n), int((x0 + w) * n))
        m = n // 2
        V, U = np.meshgrid((np.arange(m) + .5) / m, (np.arange(m) + .5) / m, indexing="ij")
        t, z = (U - .04) / .92, (V - .5) / 1.35
        half = np.maximum(_half(kind, t), .012)
        r = np.clip(np.abs(z) / half, 0, 1.3)
        p = np.stack([t * 1.0, z, 0 * t + i], -1)
        soft, fine = N.fbm(p * 7, 3, 91), N.fbm(p * 60, 2, 93)
        rib = np.exp(-(np.abs(z) / (.0085 * (1.25 - .9 * np.clip(t, 0, 1)))) ** 2)
        lane = (t - np.abs(z) * (1 / s["slope"]) * .42 - .35 * z * z) * s["veins"] + .25 * np.sign(z) * .5 + .10 * soft
        f = np.abs(lane - np.floor(lane) - .5) * 2                                       # 1 on a side vein
        vein = np.exp(-((1 - f) / .085) ** 2) * (1 - step(.75, 1.02, r) * .7)
        a, b = N.worley(np.stack([t * 46, z * 46, 0 * t + .5], -1), 95)
        net = np.exp(-((b - a) / .09) ** 2)
        c = _mix(np.broadcast_to(hx(tones[kind][0]), (m, m, 3)), np.broadcast_to(hx(tones[kind][1]), (m, m, 3)), .5 + .9 * soft)
        c = c * (1 + .16 * fine + .10 * (1 - f))[..., None]
        blot = step(.16, .42, N.fbm(p * 11 + 5, 3, 97))
        c = _mix(c, np.broadcast_to(hx("#2C170C"), (m, m, 3)), .62 * blot)
        c = _mix(c, np.broadcast_to(hx("#B98A54"), (m, m, 3)), .55 * step(.22, .5, N.fbm(p * 6 + 9, 3, 99)) * (1 - blot))
        c = _mix(c, c * .45, step(.80, 1.0, r + .10 * soft) * .75)
        c = _mix(c, np.broadcast_to(hx("#C09A66"), (m, m, 3)), np.clip(.62 * rib + .34 * vein, 0, 1) * (1 - .4 * blot))
        c = _mix(c, c * .62, .38 * net)
        base[q] = c
        relief[q] = .0011 * (1 - ((1 - f) - .5) ** 2) * (1 - rib) * .35 + .0006 * rib + .00030 * vein - .00012 * net + .0003 * fine
        orm[q] = np.stack([np.clip(1 - .30 * net - .18 * blot, 0, 1), np.clip(.52 + .16 * blot + .10 * soft, 0, 1), 0 * t], -1)
    size = .115 / .92 * 2                                                                 # a leaf of 11 cm fills its quarter
    return {"BC": _bytes(base), "N": _bump(relief, (size, size)), "ORM": (orm * 255).round().astype(np.uint8)}


def tile_sand(n=1024):
    """Fine pale quartz: grains of half a millimetre to one, each its own shade, a few dark."""
    g = np.arange(n) / n
    Y, X = np.meshgrid(g, g, indexing="ij")
    out = hx("#CDB890") * np.ones((n, n, 3))
    height = np.zeros((n, n))
    rng = np.random.default_rng(8)
    pick = None
    for cells_, big in ((250, 1.0), (150, 1.5)):
        p = np.stack([X * cells_, Y * cells_, 0 * X + .5], -1)
        i0 = np.floor(p).astype(np.int64)
        best, who = np.full((n, n), 9.0), np.zeros((n, n, 3))
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                c = i0 + np.array([dx, dy, 0])
                h = N._cellhash(c % [cells_, cells_, 1], 17 + cells_)
                d = np.hypot(c[..., 0] + .5 + .85 * (h[..., 0] - .5) - p[..., 0], c[..., 1] + .5 + .85 * (h[..., 1] - .5) - p[..., 1])
                m = d < best
                best, who = np.where(m, d, best), np.where(m[..., None], N._cellhash(c % [cells_, cells_, 1], 40 + cells_), who)
        top = np.sqrt(np.clip(1 - (best / .72) ** 2, 0, 1)) / cells_ * SAND_TILE * .5
        on = np.ones((n, n), bool) if pick is None else (who[..., 2] > .80) & (top > 1e-6)
        shade = np.stack([.62 + .62 * who[..., 0], .60 + .62 * who[..., 0], .55 + .62 * who[..., 0]], -1)
        c = hx("#CFB88C") * shade
        c = np.where((who[..., 1] > .90)[..., None], hx("#8A6238") * shade, c)
        c = np.where((who[..., 1] > .972)[..., None], hx("#2E241C") * shade, c)
        c = np.where((who[..., 1] < .20)[..., None], hx("#EFE6D2") * shade, c)
        c = c * (.42 + .58 * np.clip(top / (SAND_TILE / cells_ * .5) * 1.4, 0, 1))[..., None]
        out, height = np.where(on[..., None], c, out), np.where(on, top + (0 if pick is None else .0002), height)
        pick = who
    return {"BC": _bytes(out), "N": _bump(height, (SAND_TILE, SAND_TILE), .8), "ORM": (np.stack([np.clip(.45 + height / height.max(), 0, 1), np.full((n, n), .72), 0 * height], -1) * 255).round().astype(np.uint8)}
