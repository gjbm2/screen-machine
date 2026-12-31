"""home-reef: the bubble-tip anemone (Entacmaea quadricolor, the rose form of the view's film) as a shape and a skin.

The shape is cut where the motion moves it (aquarium/tools/home_reef_motion.py, `Anemone`): every finger is its own closed tube, rooted in the
disc and laid along the nine points that the motion gives for it; the column, the disc and the mouth are one rigid piece that never moves.

    from aquarium.tools import home_reef_anemone as A
    crown = A.Crown(root, side, length, rad, centre, disc, seed, rho, Q)      # as home_reef_crown lays it out (home_reef_shapes.crown(row) for the scene's)
    P = crown.points(x)                       # every vertex now, in the tank's frame (metres)
    skin = crown.skin()                       # what aquarium/tools/scene_film.py draws: the mesh, one colour map, its place on the map

What a finger is, from the film's frames and photographs 1 to 8 of the hero sheet (iNaturalist 330735707, 329058866, 88726280, 328946712,
70462590, 73810357, 275273314, 73811725): a soft tube, thickest at its root and thinning all the way to a waist; then, two thirds of the
way out, a swelling shaped like a pear (abrupt below, widest low, half as long again as it is wide) that runs out above into a long thin
nipple, a quarter to a third of the finger, with a blunt, closed end. Swelling and nipple are paler and pinker than the shaft. Most
outer fingers carry the swelling, each at its own place and strength, and one in five is plain; toward the mouth they are thinner, paler
and pinker, with none. Fine pale stripes run along each, plainest on the swelling. Matt: no shine.
The column is smooth and darker, flared at the collar, its foot in the stone; the disc carries fine lines out from a pale-lipped mouth.

One map for the whole animal (2:1). Its left half is eight fingers side by side (six outer kinds, two inner): across a strip is half way
round the finger, mirrored, so there is no seam; down it is root to tip. Its right half: the column on top (round it, mirrored; collar to
foot), the disc below (flat, the mouth in the middle of its square).
"""
from __future__ import annotations

import functools

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter

from aquarium.service.world import home_reef_crown as HC

N = 9                                           # points a finger: the motion's
SIDES = 10                                      # round a finger
KINDS, INNER = 8, 2                             # strips of the map: the last INNER are the thin fingers near the mouth
THICK = 1.0                                     # the drawn thickness over the motion's `rad`
SINK = .003                                     # a finger starts this far inside the disc, so no gap shows when it leans
CAP = .042                                      # of its length: the closed, rounded end
COLUMN = .040                                   # the column's height, collar to foot, metres (most of it is in the rock)
ANGLES = 40                                     # round the column and the disc
# where a finger's rings sit along it: sparse on the shaft, close through the swelling and the tip. The first is the sunk root.
RING_S = np.concatenate([[0.0], np.linspace(0, .50, 5, endpoint=False), [.50, .57, .61, .64, .66, .68, .70, .72, .74, .77, .80, .84, .89, .93],
                         1 - CAP * np.array([1.0, .62, .32, .12])])
RINGS = len(RING_S)
PER = RINGS * SIDES + 1                         # vertices a finger: its rings and the pole of its tip

# a finger's radius along itself, as a multiple of the motion's `rad`: a plain finger, and a fully swollen one
_PLAIN = PchipInterpolator([0, .06, .30, .60, .80, .92, 1.0], [1.25, 1.02, .92, .82, .75, .67, .56])
_BULB = PchipInterpolator([0, .06, .30, .50, .60, .64, .675, .70, .74, .78, .82, .87, .93, 1.0], [1.25, 1.04, .94, .86, .84, 1.02, 1.42, 1.60, 1.50, 1.20, .92, .74, .66, .58])      # mend: 1.6 at most (was 1.78)
BULB_AT = .70                                   # a pear: abrupt below, running out above into the nipple

_srgb = lambda *c: np.where(np.array(c) / 255 <= .04045, np.array(c) / 255 / 12.92, ((np.array(c) / 255 + .055) / 1.055) ** 2.4)
# what the film and the photographs show, in white light (sRGB)
# mend (25 Dec): pinker and lighter, from the film's fingers sampled beside ours on the hero sheet (film middle 170, 100, 75 and its brightest tenth
# 238, 162, 145; ours were 127, 75, 55 and 205, 133, 112). Was ROOT 92, 36, 36; SHAFT 208, 98, 54; SWELL 236, 134, 98; TIP 242, 158, 134
ROOT, SHAFT, SWELL, TIP = _srgb(128, 58, 52), _srgb(216, 116, 88), _srgb(238, 148, 122), _srgb(246, 184, 168)
IN_ROOT, IN_SHAFT, IN_TIP = _srgb(156, 80, 72), _srgb(222, 138, 118), _srgb(244, 188, 174)
COLLAR, FOOT, DISC_C, LIP, SLIT = _srgb(150, 62, 54), _srgb(196, 132, 108), _srgb(150, 68, 58), _srgb(238, 170, 152), _srgb(52, 18, 18)


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def place(s, shift):
    """Where along the pattern (0 root .. 1 tip) each of a finger's own places `s` reads: `shift` moves the swelling toward the root (+)."""
    return np.clip(s[None] + shift[:, None] * step(.25, .55, s)[None], 0, 1)


def profile(s, swell, shift):
    """Radius multiples (fingers, len(s)): `swell` 0 a plain finger .. 1 fully swollen, `shift` moves the swelling along the finger."""
    q = place(s, shift)
    r = _PLAIN(q) * (1 - swell[:, None]) + _BULB(q) * swell[:, None]
    k = np.clip((s - (1 - CAP)) / CAP, 0, 1)
    return r * np.sqrt(np.maximum(1 - k * k, 0))[None]


def _weights(s, n=N):
    """centre = C @ points and tangent = D @ points: a smooth line through a finger's n points (Catmull-Rom; the ends carry straight on)."""
    C, D = np.zeros((len(s), n)), np.zeros((len(s), n))
    for m, sv in enumerate(s):
        u = min(sv * (n - 1), n - 1 - 1e-9)
        i = int(u)
        t = u - i
        w = (-.5 * t ** 3 + t ** 2 - .5 * t, 1.5 * t ** 3 - 2.5 * t ** 2 + 1, -1.5 * t ** 3 + 2 * t ** 2 + .5 * t, .5 * t ** 3 - .5 * t ** 2)
        d = (-1.5 * t ** 2 + 2 * t - .5, 4.5 * t ** 2 - 5 * t, -4.5 * t ** 2 + 4 * t + .5, 1.5 * t ** 2 - t)
        for k, j in enumerate((i - 1, i, i + 1, i + 2)):
            for M, q in ((C, w[k]), (D, d[k])):
                if j < 0:
                    M[m, 0] += 2 * q
                    M[m, 1] -= q
                elif j > n - 1:
                    M[m, n - 1] += 2 * q
                    M[m, n - 2] -= q
                else:
                    M[m, j] += q
    return C, D


def _grid(rows, cols):
    """Faces of `rows` rings of `cols` points each, closed round."""
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols), indexing="ij")
    j1 = (j + 1) % cols
    a, b, c, d = i * cols + j, i * cols + j1, (i + 1) * cols + j, (i + 1) * cols + j1
    return np.concatenate([np.stack([a, d, b], -1), np.stack([a, c, d], -1)]).reshape(-1, 3)


def _mirrored(turn, times=1):
    """0..1..0: a place across a strip of the map for a place round a tube (`turn` 0..1), so that the map needs no seam."""
    return 1 - np.abs((turn * 2 * times) % 2 - 1)


def body(disc_m, Q):
    """The column, the disc and the mouth, about the disc's middle, metres. The disc is the crown's own surface (home_reef_crown.surface); the
    column hangs from its edge, folds and all, and rounds off to a level foot. Points, faces, map places, and which part each point is
    (0 column, 1 disc)."""
    a = np.arange(ANGLES) / ANGLES * 2 * np.pi
    ca, sa = np.cos(a), np.sin(a)
    # the column, collar (h = 0) to foot (h = 1): a rolled collar under the disc's edge, a waist, narrowing on into the stone (what is under the collar stands in the rock)
    h = np.array([0, .04, .10, .20, .35, .55, .75, .90, 1.0])
    r = PchipInterpolator([0, .04, .10, .35, .70, .90, 1.0], [1.0, 1.035, .98, .76, .66, .56, .46])(h)
    edge = HC.surface(np.ones(ANGLES), a, disc_m, Q)                    # the edge itself, which the column's top follows
    keep = (1 - step(.0, .8, h))[:, None]                                  # .. less and less on the way down
    low = -.35 * disc_m
    col = np.stack([r[:, None] * (edge[None, :, 0] * keep + disc_m * ca[None] * (1 - keep)), edge[None, :, 1] * keep + low * (1 - keep) - h[:, None] * COLUMN,
                    r[:, None] * (edge[None, :, 2] * keep + disc_m * sa[None] * (1 - keep))], -1)
    col_uv = np.stack([np.broadcast_to(.5 + .5 * (.02 + .96 * _mirrored(a / (2 * np.pi), 2))[None], (len(h), ANGLES)),
                       np.broadcast_to((.01 + .48 * h)[:, None], (len(h), ANGLES))], -1)
    # the disc, edge (rho = 1) to the mouth: a low dome, the lips raised round a slit that lies along x
    rho = np.array([1.0, .95, .86, .74, .62, .50, .38, .27, .18, .11, .06, .025])
    X, Z = rho[:, None] * ca[None], rho[:, None] * sa[None]
    lips = np.hypot(X / .15, Z / .10)
    y = .10 * np.exp(-lips ** 2) - .13 * np.exp(-(np.hypot(X / .085, Z / .028)) ** 2)        # in disc radii, on top of the disc's own shape
    disc = HC.surface(rho[:, None], a[None], disc_m, Q) + y[..., None] * disc_m * Q[:, 1]
    disc_uv = np.stack([.5 + .25 * (.5 + .47 * X), .5 + .5 * (.5 + .47 * Z)], -1)
    mid = HC.surface([0.0], [0.0], disc_m, Q) + (.10 - .13) * disc_m * Q[:, 1]
    P = np.concatenate([col.reshape(-1, 3), disc.reshape(-1, 3), mid])
    uv = np.concatenate([col_uv.reshape(-1, 2), disc_uv.reshape(-1, 2), [[.625, .75]]])
    part = np.concatenate([np.zeros(col.shape[0] * ANGLES, int), np.ones(disc.shape[0] * ANGLES + 1, int)])
    n0 = col.shape[0] * ANGLES
    last = n0 + (len(rho) - 1) * ANGLES
    fan = np.stack([last + np.arange(ANGLES), np.full(ANGLES, len(P) - 1), last + (np.arange(ANGLES) + 1) % ANGLES], -1)
    F = np.concatenate([_grid(len(h), ANGLES)[:, ::-1], n0 + _grid(len(rho), ANGLES)[:, ::-1], fan[:, ::-1]])
    return P, F, uv, part


class Crown:
    """An anemone's mesh for a given set of fingers. Vertices: finger 0's (its rings root to tip, SIDES each, then its tip's pole), finger 1's
    ... and then the body's."""

    def __init__(self, root, side, length, rad, centre, disc, seed=4, rho=None, Q=np.eye(3)):
        s = len(root)
        rng = np.random.default_rng(seed)
        self.n, self.centre, self.disc = s, np.asarray(centre, float), float(disc)
        self.root, self.side, self.len, self.rad = (np.asarray(a, float) for a in (root, side, length, rad))
        self.rho = np.hypot(self.root[:, 0] - self.centre[0], self.root[:, 2] - self.centre[2]) / self.disc if rho is None else np.asarray(rho, float)
        # each finger's own swelling (the outer ones full, the inner hardly), where it sits, and which strip of the map it wears
        # mend (run 5): the film's crown is bubble-tipped nearly all over, its short front fingers clubs; ours had 38 % swollen, the short ones plain stubs
        self.swell = np.clip((.55 + .45 * step(.25, .60, self.rho)) * np.where(rng.uniform(size=s) < .12, rng.uniform(0, .25, s), rng.uniform(.60, 1.25, s)), 0, 1.25)
        self.swell *= .70 + .30 * step(.55, .90, self.len / self.disc)          # the short ones of the front apron: clubs, a little less swollen
        self.shift = rng.uniform(-.09, .06, s)                         # a long nipple (+) or a short one
        self.kind = np.where(self.rho > .40, rng.integers(0, KINDS - INNER, s), rng.integers(KINDS - INNER, KINDS, s))
        self.r = profile(RING_S, self.swell, self.shift) * (self.rad * THICK)[:, None]
        self.C, self.D = _weights(RING_S)
        turn = np.arange(SIDES) / SIDES
        self.cos, self.sin = np.cos(2 * np.pi * turn), np.sin(2 * np.pi * turn)
        one = np.concatenate([_grid(RINGS, SIDES), np.stack([(RINGS - 1) * SIDES + np.arange(SIDES), np.full(SIDES, RINGS * SIDES),
                                                               (RINGS - 1) * SIDES + (np.arange(SIDES) + 1) % SIDES], -1)])
        bp, bf, buv, bpart = body(self.disc, np.asarray(Q, float))
        self.body = bp
        self.faces = np.concatenate([(one[None] + (np.arange(s) * PER)[:, None, None]).reshape(-1, 3), bf + s * PER])
        # the map: a finger's strip, across by the mirrored turn, down by its length
        across = .04 + .92 * _mirrored(turn)
        u = (self.kind[:, None, None] + across[None, None]) / KINDS * .5 + np.zeros((s, RINGS, 1))
        v = np.clip(place(RING_S, self.shift), .003, .997)[:, :, None] + np.zeros((s, 1, SIDES))
        pole = np.stack([(self.kind + .5) / KINDS * .5, np.full(s, .999)], -1)
        self.uv = np.concatenate([np.concatenate([np.stack([u, v], -1).reshape(s, -1, 2), pole[:, None]], 1).reshape(-1, 2), buv])
        # what the motion needs of every vertex: its finger (-1: the body), how far along it, how far round, its distance from the middle line
        self.finger = np.concatenate([np.repeat(np.arange(s), PER), np.full(len(bp), -1)])
        along = np.concatenate([np.repeat(RING_S, SIDES), [1.0]])
        self.along = np.concatenate([np.tile(along, s), np.zeros(len(bp))])
        self.turn = np.concatenate([np.tile(np.concatenate([np.tile(turn, RINGS), [0.0]]), s), np.zeros(len(bp))])
        self.radius = np.concatenate([np.concatenate([np.repeat(self.r, SIDES, 1), np.zeros((s, 1))], 1).reshape(-1), np.zeros(len(bp))])
        self.part = np.concatenate([np.ones(s * PER, int), np.where(bpart == 0, 0, 2)])        # 0 column, 1 finger, 2 disc

    def points(self, x):
        """Every vertex now, from the fingers' points x (fingers, 9, 3)."""
        c = np.einsum("mj,sjk->smk", self.C, x)
        t = _unit(np.einsum("mj,sjk->smk", self.D, x))
        a = np.empty_like(t)
        a0 = self.side[:, 0] - (self.side[:, 0] * t[:, 0]).sum(1, keepdims=True) * t[:, 0]
        a1 = self.side[:, 1] - (self.side[:, 1] * t[:, 0]).sum(1, keepdims=True) * t[:, 0]
        a[:, 0] = _unit(np.where(np.linalg.norm(a0, axis=1, keepdims=True) < .3, a1, a0))
        for m in range(1, RINGS):                                      # carried along the finger without twisting
            q = a[:, m - 1] - (a[:, m - 1] * t[:, m]).sum(1, keepdims=True) * t[:, m]
            a[:, m] = _unit(q)
        b = np.cross(t, a)
        c[:, 0] -= t[:, 0] * SINK
        ring = c[:, :, None] + self.r[:, :, None, None] * (self.cos[None, None, :, None] * a[:, :, None] + self.sin[None, None, :, None] * b[:, :, None])
        fingers = np.concatenate([ring.reshape(self.n, -1, 3), x[:, -1:]], 1).reshape(-1, 3)
        return np.concatenate([fingers, self.body + self.centre])

    def skin(self, px=1024, shade=True):
        """For scene_film. `shade`: the inside of the crown and the body under it are darkened in the map, since that drawing casts no shadows."""
        return _Skin(self, maps(px), shade)


class _Skin:
    half, length, across = .5, 1.0, np.zeros(1, np.int64)

    def __init__(self, crown, colour, shade):
        colour = colour.astype(np.float64).copy()
        if shade:
            h, w = colour.shape[:2]
            s = (np.arange(h) + .5) / h
            colour[:, :w // 2] *= (.45 + .55 * step(.0, .50, s))[:, None, None]
            colour[:h // 2, w // 2:] *= .50
            colour[h // 2:, w // 2:] *= .42
        self.maps, self.relief = colour[None], np.zeros((1,) + colour.shape[:2])
        n = len(crown.uv)
        self.mesh = {"points": np.zeros((n, 3)), "faces": crown.faces.astype(np.int64), "flat": np.stack([crown.uv[:, 0] - .5, crown.uv[:, 1]], 1),
                     "skin": np.zeros(n, np.int64), "colours": np.full((n, 3), .3)}


def _noise(rng, shape, size):
    """Soft random field of about `size` pixels, spread 1."""
    g = gaussian_filter(rng.normal(0, 1, shape), size, mode="wrap")
    return g / g.std()


@functools.lru_cache(2)
def maps(px=1024, seed=7):
    """The animal's colour map, (px, 2 px, 3) linear, in plain white light, with no shading in it."""
    rng = np.random.default_rng(seed)
    out = np.zeros((px, 2 * px, 3))
    # ---- the fingers: KINDS strips
    w = px // KINDS
    s = ((np.arange(px) + .5) / px)[:, None]                                 # root to tip, down
    u = ((np.arange(w) + .5) / w)[None]                                      # half way round, across
    for k in range(KINDS):
        inner = k >= KINDS - INNER
        soft, fine = _noise(rng, (px, w), px / 40), _noise(rng, (px, w), 1.2)
        lines = 5 + k % 3                                                    # pale stripes along it, a little wavy, uneven in strength
        wave = .5 + .5 * np.cos(np.pi * (u * lines + .35 * gaussian_filter(rng.normal(0, 1, (px, 1)), px / 12, mode="wrap") * 3))
        stripe = wave ** 2 * (.6 + .4 * np.clip(_noise(rng, (1, w), 3), -1, 1))
        bulb = np.exp(-((s - BULB_AT) / .07) ** 2)
        tip = step(.74, .88, s)
        if inner:
            c = IN_ROOT + (IN_SHAFT - IN_ROOT) * step(.0, .35, s)[..., None]
            c = c + (IN_TIP - c) * step(.70, .98, s)[..., None]
            c = c * (1 + .05 * stripe + .04 * soft + .015 * fine)[..., None]
        else:
            c = ROOT + (SHAFT - ROOT) * step(.05, .72, s)[..., None]
            c = c + (SWELL - c) * (.85 * bulb)[..., None]
            c = c + (TIP - c) * tip[..., None]
            c = c * (1 + (.05 + .11 * bulb) * stripe * (1 - tip) + .045 * soft + .015 * fine)[..., None]
            c = c * (1 - .07 * np.exp(-((s - .60) / .025) ** 2))[..., None]  # a slightly darker waist under the swelling
            speck = (rng.uniform(size=(px, w)) > .9985) * step(.60, .68, s) * (1 - tip)           # a few pale specks on the swelling
            c = c + .10 * gaussian_filter(speck.astype(float), .8)[..., None] * 3
        out[:, k * w:(k + 1) * w] = c
    # ---- the column: round it across (mirrored), collar to foot over the top half
    h2 = px // 2
    hh = ((np.arange(h2) + .5) / h2)[:, None]
    uu = ((np.arange(px) + .5) / px)[None]
    soft, fine = _noise(rng, (h2, px), px / 30), _noise(rng, (h2, px), 1.5)
    c = COLLAR + (FOOT - COLLAR) * step(.45, 1.0, hh + .05 * soft)[..., None]
    ribs = .5 + .5 * np.cos(np.pi * uu * 44 + 1.5 * soft)                    # faint lengthwise lines
    c = c * (1 + .05 * ribs * (1 - step(.6, .9, hh)) + .05 * soft + .02 * fine)[..., None]
    c = c * (1 + .10 * np.exp(-(hh / .05) ** 2))[..., None]                  # the collar's roll is a little paler
    out[:h2, px:] = c
    # ---- the disc: flat, the mouth in the middle of its square
    y, x = np.mgrid[0:h2, 0:h2]
    X, Z = ((x + .5) / h2 - .5) / .47, ((y + .5) / h2 - .5) / .47
    rho, ang = np.hypot(X, Z), np.arctan2(Z, X)
    soft, fine = _noise(rng, (h2, h2), h2 / 20), _noise(rng, (h2, h2), 1.5)
    c = DISC_C * (1 + .06 * soft + .02 * fine)[..., None]
    rays = (.5 + .5 * np.cos(ang * 48 + 2 * soft)) ** 2 * step(.12, .3, rho)
    c = c * (1 + .09 * rays)[..., None]
    lips = np.exp(-(np.hypot(X / .15, Z / .10)) ** 2)
    c = c + (LIP - c) * (.8 * lips)[..., None]
    slit = np.exp(-(np.hypot(X / .075, Z / .016)) ** 2)
    c = c + (SLIT - c) * (.9 * slit)[..., None]
    out[h2:, px:px + h2] = c
    out[h2:, px + h2:] = DISC_C
    return np.clip(out, 0, 1).astype(np.float32)
