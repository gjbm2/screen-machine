"""The deep sea's anglerfish as a shape: a black seadevil (Melanocetus), 42 cm from its lower jaw to the end of its tail stalk and 57 with the tail fan.

    from aquarium.tools import deep_sea_angler as A
    fish = A.angler()                    # kept in ~/.cache/sm-aquarium-film until this file changes
    P = A.posed(fish, pose, i, jaw)      # its points in its own axes for a pose of deep_sea_motion.Angler: the same wave, the same fins

The form is read off the film (MBARI 2014, 0:17 to 0:30) and photographs (Marc Martin Sola's of the living fish off Tenerife; evolbyo's; two museum casts), in
the motion model's own axes: x its right, y its back, z toward the tail, origin where its lift acts, metres.
What makes it this fish and no other, all measured off frame 0:26.5 (0.67 mm to a point of the enlargement):
- the skull: two long round bulges side by side from the snout back over the crown, a groove between them in which the rod lies;
- the upper jaw: a ledge straight across the whole width of the face, the small eyes just above it;
- the lower jaw: a deep scoop as wide as the head, reaching 13 cm past the upper jaw, long thin teeth along its rim, a bony spine at its hinge;
- behind the jaws a cheek, then a body that is nothing but a taper into the tail; the side fins on short arms.

How it is made: the solid parts are one implicit solid (distances, joined softly: `solid`), meshed by surface nets and drawn onto the solid again. Teeth, eyes,
gills, rod, lure and the five fans are set on it. Everything is one mesh with one set of maps (deep_sea_angler_skin.py draws them).

What each point carries for the movement (the mesh's second UV set and its colours; `data` below):
    part    0 what goes with the body (skin, teeth, eyes, gills), 1 tail fan, 2 back fan, 3 belly fan, 4 right side fin, 5 left side fin, 6 rod, 7 lure
    jaw     0..1, how much it goes with the lower jaw, which turns about the x axis through HINGE
    u, s    in a fan: across it 0..1 (ray by ray) and along the rays 0..1; on the rod: s from its root
    off     in a fan or on the rod: metres off the middle sheet, along its normal
"""
from __future__ import annotations

import functools
import sys

import numpy as np
from numba import njit
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from aquarium.tools import deep_sea_motion as M
from aquarium.tools import scene_film as F

STEP = .0028                                          # metres: the net's cell
HINGE = np.array([0.0, -.092, -.092])                 # the lower jaw turns about the x axis through here; a positive angle shuts it
JAW = (np.radians(-6), np.radians(30))                # how far it may open more, and shut

# --- the body behind the face: z, how high its back, how deep its belly, half its width
TRUNK = np.array([(-.14, .080, .104, .082), (-.10, .092, .112, .096), (-.06, .098, .114, .100), (-.02, .102, .113, .095), (.02, .104, .111, .080), (.06, .101, .105, .058), (.10, .089, .092, .043),
                  (.15, .064, .067, .031), (.20, .045, .045, .017), (.216, .0395, .0395, .0112), (.230, .0360, .0360, .0080), (.240, .0310, .0310, .0066), (.250, .0220, .0220, .0053), (.262, .0100, .0100, .0034)])
SNOUT, CORNER = np.array([.090, -.050]), np.array([-.086, -.102])      # (y, z): the middle of the upper lip, and the corners of the mouth
RIM = np.array([.071, -.153])                         # (y, z): the middle of the lower lip
UPPER = np.array([(0, .092), (.030, .090), (.057, .079), (.079, .052), (.092, .008), (.097, -.042), (.094, -.086)])      # the upper lip: x, y on its plane
LOWER = np.array([(0, .084), (.031, .076), (.058, .049), (.077, .006), (.088, -.044), (.093, -.084)])                    # the lower lip: x, and along its plane toward the front
EYE, EYE_R = np.array([.0735, .047, -.036]), .0070
ROD_AT, ROD_L, ROD_REST = np.array([0, .093, -.046]), .165, np.radians(-66)       # the film's rod: from just behind the lip, back along the groove
# its radius along it (s 0 root .. 1 tip): thin, then a dark knob as wide as the pearl on which the pearl sits (the film, 0:17.2: a teardrop that tapers into
# the rod over about two of the pearl's widths). Run 5: before, it ended at .006 and the knob was missing
ROD_R = ([0, .06, .30, .74, .84, .91, .96, .985, 1], [.0075, .0050, .0030, .0024, .0030, .0058, .0084, .0088, .0072])
LURE = .0095

TAIL = dict(rays=9, long=.158, root=.0305, z=.224, thick=.0032, na=16, stalk=.0064)     # stalk: half its thickness where the body runs out into it: thicker than the end of the body, which so ends inside it and shows no edge
PECT_OUT = np.array([.50, .14, .85]) / np.linalg.norm([.50, .14, .85])          # at rest the side fins lie back along the body, their flat to the side (the film)
DORSAL = dict(rays=14, long=.096, z=(.084, .216), thick=.0032, na=10)
ANAL = dict(rays=4, long=.062, z=(.158, .212), thick=.0030, na=9)
PECT = dict(rays=17, long=.138, arm=.34, thick=.0026, na=17)
PER = 6                                               # points across from one ray to the next

_d = lambda v: v / np.linalg.norm(v)
_e1 = _d(SNOUT - CORNER)                              # up the upper jaw's plane, from the corners to the snout (y, z)
_n1 = np.array([_e1[1], -_e1[0]])                     # out of it, forward
_f1 = _d(RIM - CORNER)                                # the lower jaw's plane
_f2 = np.array([_f1[1], -_f1[0]])                     # out of the jaw's underside, forward
_JC = (RIM + CORNER) / 2


def upper(n=61, k=UPPER):
    """The upper lip from corner to corner, in the round."""
    return _lip(k, n, lambda v: SNOUT[1] + (v - SNOUT[0]) * (_e1[1] / _e1[0]), lambda v: v)


def lower(n=61, k=LOWER):
    return _lip(k, n, lambda v: _JC[1] + v * _f1[1], lambda v: _JC[0] + v * _f1[0])


def _lip(k, n, z, y):
    from scipy.interpolate import CubicSpline
    k = np.concatenate([k[:0:-1] * [-1, 1], k])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(k, axis=0), axis=1))])
    c = CubicSpline(s, k)(np.linspace(0, s[-1], n))
    return np.stack([c[:, 0], y(c[:, 1]), z(c[:, 1])], 1)


# ------------------------------------------------------------------------------------------------------------------ the solid

def ball(P, c, r):
    """About how far each point is from an ellipsoid with these half axes (Quilez)."""
    q = (P - np.asarray(c, float)) / np.asarray(r, float)
    k = np.sqrt((q * q).sum(-1))
    g = np.sqrt(((q / np.asarray(r, float)) ** 2).sum(-1))
    return k * (k - 1) / np.maximum(g, 1e-6)


def rope(P, points, radii):
    """A tube through these points, its radius changing along it."""
    out = np.full(P.shape[:-1], 9.0)
    for a, b, ra, rb in zip(points[:-1], points[1:], radii[:-1], radii[1:]):
        ab = b - a
        t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
        out = np.minimum(out, np.linalg.norm(P - a - t[..., None] * ab, axis=-1) - (ra + (rb - ra) * t))
    return out


def join(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k / 4


def cut(a, b, k):
    """a without b, the edge rounded over k."""
    return -join(-a, b, k)


def meet(a, b, k):
    return -join(-a, -b, k)


def _in(P, e1, e2, c):
    """Points in a jaw's plane: across, along it to the front, out of it."""
    y, z = P[..., 1] - c[0], P[..., 2] - c[1]
    return np.stack([P[..., 0], y * e1[0] + z * e1[1], y * e2[0] + z * e2[1]], -1)


def parts(P):
    """How far points are from the head and body, and from the lower jaw (negative inside). The fish is the same on both sides here; `lumps` undoes that."""
    P = np.array(P, float)
    P[..., 0] = np.abs(P[..., 0])
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    top, bot, half = (np.interp(z, TRUNK[:, 0], TRUNK[:, i]) for i in (1, 2, 3))
    mid, h = (top - bot) / 2, (top + bot) / 2
    qx, qy = x / half, (y - mid) / h
    k = np.sqrt(qx * qx + qy * qy)
    head = k * (k - 1) / np.maximum(np.sqrt((qx / half) ** 2 + (qy / h) ** 2), 1e-6)
    head = meet(head, z - .258, .010)
    # the skull's two bulges, a groove for the rod between them, and the dark hollow behind each, in front of the side fin's arm
    head = join(head, rope(P, np.array([(.028, .074, -.022), (.034, .081, .010), (.035, .081, .050), (.028, .072, .098)]), [.0335, .0385, .0370, .0220]), .012)
    head = cut(head, rope(P, np.array([(0, .121, -.055), (0, .130, .000), (0, .132, .060), (0, .126, .115)]), [.0165, .0175, .0165, .011]), .012)
    head = cut(head, rope(P, np.array([(.054, .062, .124), (.066, .046, .092), (.077, .038, .056), (.086, .038, .020), (.092, .048, -.004)]), [.014, .025, .031, .025, .012]), .018)
    # the cheek: full from the eye to the jaw's hinge, then a hollow behind it where the gills open
    head = join(head, rope(P, np.array([(.068, .024, -.038), (.079, -.012, -.048), (.079, -.052, -.060), (.070, -.084, -.074)]), [.0165, .0205, .0205, .0170]), .020)
    head = cut(head, rope(P, np.array([(.102, -.004, .026), (.099, -.046, .012), (.088, -.088, -.012), (.064, -.128, -.034)]), [.019, .021, .016, .010]), .020)
    # the arm's shoulder; behind it the gill's flap, and its hole
    head = join(head, rope(P, np.array([(.050, -.030, .028), (.074, -.021, .050)]), [.017, .0110]), .014)
    head = join(head, ball(P, (.054, -.056, .058), (.010, .026, .024)), .010)
    head = cut(head, ball(P, (.062, -.052, .086), (.014, .014, .009)), .007)
    # the face: cut off along the upper jaw
    p = _in(P, _e1, _n1, SNOUT)
    head = meet(head, p[..., 2], .012)
    # its mouth: a wide vault, and the gullet
    head = cut(head, ball(p, (0, -.105, .006), (.082, .083, .046)), .010)
    head = cut(head, ball(P, (0, -.050, -.050), (.040, .036, .070)), .016)
    fine = _half(upper(41))
    head = join(head, rope(P, fine, np.interp(fine[:, 0], [0, .05, .097], [.0058, .0052, .0044])), .0075)
    head = join(head, ball(P, (.060, .061, -.047), (.011, .009, .009)), .008)                     # nostrils and brow, on the ledge
    head = join(head, ball(P, EYE - (.0015, 0, -.0005), (.0125, .0125, .0125)), .010)
    head = cut(head, ball(P, EYE + (.0085, .001, -.0035), (.0072, .0072, .0072)), .004)
    # the lower jaw: a deep scoop, its keel furthest forward, hollow, with a lip; and the spine at its hinge
    q = _in(P, _f1, _f2, _JC)
    out = join(ball(q, (0, .020, 0), (.071, .064, .047)), ball(q, (0, -.034, .000), (.0925, .070, .041)), .030)
    out = meet(out, -q[..., 2] - .002, .006)
    hole = join(ball(q, (0, .018, -.006), (.0605, .0545, .037)), ball(q, (0, -.030, -.006), (.078, .062, .026)), .024)
    jaw = cut(out, hole, .008)
    fine = _half(lower(41))
    jaw = join(jaw, rope(P, fine, np.interp(fine[:, 0], [0, .06, .093], [.0048, .0044, .0040])), .008)
    jaw = join(jaw, ball(q, (0, -.006, .012), (.053, .056, .036)), .014)                           # its floor stands up in a big grey dome: what one sees behind the teeth
    # the throat: from the jaw's keel to the belly it is one skin; and the head's lower corner draws out into the spine at the hinge
    throat = ball(P, (0, -.080, -.098), (.086, .042, .050))
    head, jaw = join(head, np.maximum(throat, -.094 - z), .024), join(jaw, np.maximum(throat, z + .094), .024)
    horn = rope(P, np.array([(.064, -.074, -.068), (.074, -.098, -.086), (.080, -.114, -.099), (.083, -.125, -.106)]), [.028, .0200, .0105, .0014])
    head = join(head, horn, .022)
    # the skin of the cheek, stretched between the jaws at the corners of the mouth: it closes the back third of the gape, its free edge hollow
    a, b = -p[..., 2], q[..., 2]                                                                  # behind the upper jaw's plane, in front of the lower's
    w = np.clip((p[..., 2]) / np.maximum(p[..., 2] - q[..., 2], 1e-4), 0, 1)                      # 0 at the upper lip, 1 at the lower
    edge = -.004 - .040 * (4 * w * (1 - w)) ** .7
    leaf = np.maximum(np.abs(x - np.interp(y, UPPER[::-1, 1], UPPER[::-1, 0]) + .0035 + .010 * w * (1 - w)) - .0021, np.maximum(np.maximum(a, b) - .003, np.maximum(y - edge, -.100 - y)))
    head = join(head, np.maximum(leaf, (w - .5) * .03), .006)
    jaw = join(jaw, np.maximum(leaf, (.5 - w) * .03), .006)
    return head, jaw


def _half(c):
    c = c[c[:, 0] >= -1e-9].copy()
    return c


def solid(P):
    return join(*parts(P), .010)


@njit(cache=True)
def _net(D, lo, h):
    """Surface nets: a point in every cell the surface crosses, a square across every edge it crosses."""
    nx, ny, nz = D.shape
    ids = np.full((nx, ny, nz), -1, np.int64)
    pts, quads = [], []
    for i in range(nx - 1):
        for j in range(ny - 1):
            for k in range(nz - 1):
                sx = sy = sz = 0.0
                n = 0
                for axis in range(3):
                    for a in range(2):
                        for b in range(2):
                            p = [i, j, k]
                            o1, o2 = (axis + 1) % 3, (axis + 2) % 3
                            p[o1] += a; p[o2] += b
                            q = [p[0], p[1], p[2]]
                            q[axis] += 1
                            u, v = D[p[0], p[1], p[2]], D[q[0], q[1], q[2]]
                            if (u < 0) != (v < 0):
                                t = u / (u - v)
                                sx += p[0] + (q[0] - p[0]) * t; sy += p[1] + (q[1] - p[1]) * t; sz += p[2] + (q[2] - p[2]) * t
                                n += 1
                if n:
                    ids[i, j, k] = len(pts)
                    pts.append((lo[0] + h * sx / n, lo[1] + h * sy / n, lo[2] + h * sz / n))
    for i in range(1, nx - 1):
        for j in range(1, ny - 1):
            for k in range(1, nz - 1):
                u = D[i, j, k] < 0
                for axis in range(3):
                    q = [i, j, k]
                    q[axis] += 1
                    if u == (D[q[0], q[1], q[2]] < 0):
                        continue
                    o1, o2 = (axis + 1) % 3, (axis + 2) % 3
                    c = []
                    for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = [i, j, k]
                        p[o1] -= a; p[o2] -= b
                        c.append(ids[p[0], p[1], p[2]])
                    if u:
                        quads.append((c[0], c[1], c[2], c[3]))
                    else:
                        quads.append((c[3], c[2], c[1], c[0]))
    return np.array(pts), np.array(quads)


@njit(cache=True, fastmath=True)
def _hash(i, j, k, s):
    n = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791) ^ (s * 49979687)
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 16777215.0


@njit(cache=True, fastmath=True)
def noise(P, sx, sy, sz, seed):
    """Smooth random -1..1 in the round, one change every (sx, sy, sz) metres."""
    out = np.empty(len(P), np.float32)
    for n in range(len(P)):
        x, y, z = P[n, 0] / sx + 500.0, P[n, 1] / sy + 500.0, P[n, 2] / sz + 500.0
        i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
        u, v, w = x - i, y - j, z - k
        u, v, w = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10), w * w * w * (w * (w * 6 - 15) + 10)
        t = 0.0
        for a in range(2):
            for b in range(2):
                for c in range(2):
                    t += _hash(i + a, j + b, k + c, seed) * (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w)
        out[n] = 2 * t - 1
    return out


@njit(cache=True, fastmath=True)
def cells(P, size, seed):
    """Scattered dots: how far each point is from the nearest one (metres), and that dot's own random number. One dot for each `size` cube or so."""
    d, r = np.empty(len(P), np.float32), np.empty(len(P), np.float32)
    for n in range(len(P)):
        x, y, z = P[n, 0] / size + 500.0, P[n, 1] / size + 500.0, P[n, 2] / size + 500.0
        i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
        best, own = 9.0, 0.0
        for a in range(-1, 2):
            for b in range(-1, 2):
                for c in range(-1, 2):
                    q = (i + a + _hash(i + a, j + b, k + c, seed) - x) ** 2 + (j + b + _hash(i + a, j + b, k + c, seed + 1) - y) ** 2 + (k + c + _hash(i + a, j + b, k + c, seed + 2) - z) ** 2
                    if q < best:
                        best, own = q, _hash(i + a, j + b, k + c, seed + 3)
        d[n], r[n] = np.sqrt(best) * size, own
    return d, r


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grad(f, P, e=6e-4):
    g = np.stack([f(P + e * np.eye(3)[i]) - f(P - e * np.eye(3)[i]) for i in range(3)], 1) / (2 * e)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def folds(P):
    """The skin's loose lie, metres out: what a net of 3 mm can carry (the finer relief is in the maps). Different on the two sides."""
    n = lambda s, seed, a=(1, 1, 1): noise(P, s * a[0], s * a[1], s * a[2], seed)
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
    out = .0017 * n(.070, 3) + .0005 * n(.030, 4)
    behind = step(-.045, .0, z) * step(.17, .09, z) * step(.085, .03, y)                     # behind the cheek it hangs in folds that run round the body
    out += .0017 * behind * (1 - np.abs(n(.026, 5, (3, 3, .55)))) - .0009 * behind
    crease = step(.030, .008, np.abs(np.hypot(y + .070, (z + .072) * 1.1) - .040)) * step(.055, .08, x) * step(-.10, -.04, z)     # and creases round the corner of the mouth
    out += .0010 * crease * n(.009, 6, (4, 1, 1))
    ledge = step(.020, .004, np.abs((P[:, 1:] - SNOUT) @ _n1 + .008)) * step(.0, .04, y + .02)   # warts and pores along the ledge
    d, r = cells(P, .013, 8)
    out += ledge * (r > .45) * .0032 * step(.0062, .001, d)
    return out


# ------------------------------------------------------------------------------------------------------------------ the parts set on it

def tube(points, radii, n=8, close=True):
    """A round tube through points. (points, faces, u round it, s along it)"""
    points = np.asarray(points, float)
    t = np.gradient(points, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    a = np.cross(t[0], [.31, .17, .93])
    a /= np.linalg.norm(a)
    P, k = [], len(points)
    ang = np.arange(n) * 2 * np.pi / n
    for i in range(k):
        a = a - t[i] * (a @ t[i])
        a /= np.linalg.norm(a)
        b = np.cross(t[i], a)
        P.append(points[i] + radii[i] * (np.cos(ang)[:, None] * a + np.sin(ang)[:, None] * b))
    P = np.concatenate(P)
    f = []
    for i in range(k - 1):
        for j in range(n):
            p, q, r, s = i * n + j, i * n + (j + 1) % n, (i + 1) * n + j, (i + 1) * n + (j + 1) % n
            f += [(p, q, s), (p, s, r)]
    if close:
        P = np.concatenate([P, points[-1:]])
        f += [((k - 1) * n + j, (k - 1) * n + (j + 1) % n, k * n) for j in range(n)]
    s = np.repeat(np.linspace(0, 1, k), n)
    u = np.tile(np.arange(n) / n, k)
    if close:
        s, u = np.append(s, 1), np.append(u, .5)
    return P, np.array(f), u, s


def tooth(root, way, lean, long, wide, n=7, k=6):
    """A thin fang from `root` along `way`, curving over toward `lean`."""
    t = np.linspace(0, 1, k)
    line = root + long * (t[:, None] * way + (.34 * t ** 2)[:, None] * lean)
    return tube(line, wide * (1 - t ** 1.35) * (1 + .5 * np.exp(-t * 9)) + 1e-5, n)


def teeth(rng):
    """(points, faces, how much with the jaw, u, s) of every tooth: on the lower jaw long thin ones among short, on the upper shorter, all leaning in."""
    out = []
    for lip, sign, jaw, count, long in ((lower(400), 1.0, 1.0, 46, .0215), (upper(400), -1.0, 0.0, 36, .0150)):
        mouth = lip.mean(0)
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(lip, axis=0), axis=1))])
        at = np.sort((np.arange(count) + rng.uniform(-.33, .33, count) + .5) / count)
        axis = (np.array([0, -_f2[0], -_f2[1]]) if sign > 0 else np.array([0, _n1[0], _n1[1]]))            # out of the gum, across the mouth
        for a in at:
            p = np.array([np.interp(a * run[-1], run, lip[:, i]) for i in range(3)])
            inward = mouth - p
            inward -= axis * (inward @ axis)
            inward /= np.linalg.norm(inward)
            mid = np.sin(np.pi * a) ** .7                                                         # small at the corners
            size = long * rng.choice([.34, .5, .75, 1.0, 1.38], p=[.32, .28, .22, .12, .06]) * (.35 + .65 * mid) * rng.uniform(.85, 1.15)
            way = axis + inward * rng.normal(.05, .16) + np.array([rng.normal(0, .12), 0, 0])
            way /= np.linalg.norm(way)
            P, f, u, s = tooth(p + axis * .0030 + inward * rng.uniform(-.0015, .0035), way, inward, size, .0008 + .043 * size)
            out.append((P, f, np.full(len(P), jaw), np.full(len(P), rng.uniform()), s))
    return out


def gills(rng):
    """The red combs of the gills, seen at the back of the open mouth: soft slats from its roof to its floor, a side."""
    out = []
    for side in (-1, 1):
        for i in range(12):
            t = i / 11
            a = np.array([side * (.054 + .004 * t), -.026 - .050 * t, -.048 - .018 * t])
            b = np.array([side * (.056 + .004 * t), -.034 - .045 * t, -.120 + .016 * t])
            m = (a + b) / 2 + np.array([-side * (.010 + .004 * rng.uniform()), 0, .006]) + rng.normal(0, .0018, 3)
            g = np.linspace(0, 1, 7)[:, None]
            line = a * (1 - g) ** 2 + 2 * m * g * (1 - g) + b * g ** 2
            P, f, u, s = tube(line, np.full(7, .0021) * rng.uniform(.7, 1.3) * np.array([1.2, 1, .85, .8, .85, 1, 1.2]), 6, False)
            out.append((P, f, step(.15, .95, s), u, s))
    return out


def globe(c, r, nu=20, nv=11):
    P, f = M._ball(r, nu, nv)
    if (np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]]) * P[f].mean(1)).sum() < 0:
        f = f[:, ::-1]
    return P + c, f


# --- the fans: sheets with a ray's thickness, posed by the motion model's own sums

def ray_cut(u, rays):
    """0 midway between two rays, 1 on a ray."""
    return .5 + .5 * np.cos(2 * np.pi * u * (rays - 1))


def sheet(cfg, seed):
    """A fan's grid: (u, s, off, faces). Two skins, a ray's thickness apart on the rays and next to nothing between them."""
    nu, na = (cfg["rays"] - 1) * PER + 1, cfg["na"]
    u, s = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, na) ** .9, indexing="ij")
    ray = ray_cut(u, cfg["rays"]) ** 3
    off = cfg["thick"] / 2 * (.10 + .90 * ray) * (1 - .78 * s) * (1 - s ** 9)
    if "stalk" in cfg:                                                                            # the body does not stop at the fan: it thins out along it
        off = np.maximum(off, (cfg["stalk"] * step(.66, .20, s) + .016 * np.clip(.10 - s, 0, 1)) * np.sqrt(np.clip(1 - np.abs(2 * u - 1) ** 3, 0, 1)))
    if "arm" in cfg:                                                                              # a side fin stands on a round arm
        off = np.maximum(off, .0088 * np.sqrt(np.clip(1 - (2 * u - 1) ** 2, 0, 1)) * step(cfg["arm"] * 1.5, cfg["arm"] * .55, s))
    i, j = np.meshgrid(np.arange(nu - 1), np.arange(na - 1), indexing="ij")
    a, b, c, d = i * na + j, (i + 1) * na + j, (i + 1) * na + j + 1, i * na + j + 1
    f = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    n = nu * na
    rim = []
    for e in (np.arange(na), (nu - 1) * na + np.arange(na)):                                      # close the two outer edges
        rim += [(e[k], e[k + 1], e[k + 1] + n) for k in range(na - 1)] + [(e[k], e[k + 1] + n, e[k] + n) for k in range(na - 1)]
    return np.tile(u.ravel(), 2), np.tile(s.ravel(), 2), np.concatenate([off.ravel(), -off.ravel()]), np.concatenate([f, f[:, ::-1] + n, np.array(rim)]), (nu, na)


def clear_at(part, u, s, kind):
    """How clear each point is, 0 skin .. 1 a fan's web. The tail's skin runs out onto its fan, furthest along the rays, so that nothing ends at a line."""
    ray = ray_cut(u, TAIL["rays"])
    return np.where(kind == 4, np.where(part == 1, step(.10 + .22 * ray, .52 + .34 * ray, s), 1.0), 0.0)


def reach(u, cfg, seed):
    """How long the fan is at u: the rays stand out past the skin between them, each its own length."""
    rng = np.random.default_rng(seed)
    k = cfg["rays"]
    each = 1 + rng.normal(0, .022, k)
    ray = ray_cut(u, k)
    return np.interp(u * (k - 1), np.arange(k), each) * (.965 + .035 * ray)


def fan_points(cfg, u, s, off, shape, roots, dirs, lens, normal, curl, wrist=0.0):
    """A fan's points at rest from its middle sheet's: roots, ways and lengths for each u (functions of the grid's columns)."""
    nu, na = shape
    U, S = u[:nu * na].reshape(nu, na), s[:nu * na].reshape(nu, na)
    curl = curl * np.linspace(.7, 1.3, nu)[:, None]
    at, rows = np.array(roots, float), [np.array(roots, float)]
    for j in range(1, na):
        ds, mid = S[:, j] - S[:, j - 1], (S[:, j] + S[:, j - 1]) / 2
        w = (1 - step(.78 * wrist, 1.06 * wrist, mid))[:, None] if wrist else np.zeros((nu, 1))         # `wrist`: how far up the rays the arm goes; there they part, and run straight
        way = M._unit(dirs * (1 - w) + dirs.mean(0) * w)
        c = curl[:, 0] * mid * 1.3
        way = M._unit(way * np.cos(c)[:, None] + normal * np.sin(c)[:, None])
        at = at + way * (ds * lens)[:, None]
        rows.append(at)
    return np.stack(rows, 1)                                                                      # nu x na x 3


def thicken(G, off):
    """Both skins of a sheet, from its middle and how far off it they lie."""
    nu, na = G.shape[:2]
    n = np.cross(np.gradient(G, axis=0), np.gradient(G, axis=1))
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)
    m, n = np.concatenate([G.reshape(-1, 3)] * 2), np.concatenate([n.reshape(-1, 3)] * 2)
    return m - n * off[:, None]


# ------------------------------------------------------------------------------------------------------------------ charts: the skin laid flat

SIZE = 4096                                           # the maps', for laying out; they may be drawn smaller
# the parts that are drawn by their own measure: name -> (left, top, width, height) in points of a 4096 map
STRIPS = {"tail": (16, 3560, 1000, 520), "dorsal": (1040, 3560, 1000, 520), "anal": (2064, 3560, 380, 520), "pect": (2468, 3560, 900, 520), "rod": (3392, 3560, 220, 520),
          "tooth": (3636, 3560, 150, 520), "eye": (3810, 3560, 260, 260), "gill": (3810, 3840, 120, 240), "lure": (3946, 3840, 130, 240)}


def charts(P, F, N, wide=4080, high=3530, gap=10):
    """Lay the skin out flat: each run of faces that looks mostly one way is laid down along that way, all at one scale. (points' place in P, faces, uv in points)"""
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-15)
    fn = fn + .8 * N[F].mean(1)
    ways = np.array([(1, 0, 0), (-1, 0, 0), (0, .9, 0), (0, -.9, 0), (0, 0, -.95), (0, 0, .8)])
    key = (fn @ ways.T).argmax(1)
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    who = np.tile(np.arange(len(F)), 3)
    o = np.lexsort((e[:, 1], e[:, 0]))
    e, who = e[o], who[o]
    same = (e[1:] == e[:-1]).all(1)
    a, b = who[:-1][same], who[1:][same]
    m = len(F)
    near = coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), (m, m)).tocsr()
    for _ in range(12):                                                                           # ragged borders drawn smooth
        votes = np.stack([near @ (key == k).astype(float) for k in range(6)], 1) + .9 * np.eye(6)[key]
        key = votes.argmax(1)
    for _ in range(4):
        on = key[a] == key[b]
        n, lab = connected_components(coo_matrix((np.ones(on.sum()), (a[on], b[on])), (m, m)), directed=False)
        count = np.bincount(lab, minlength=n)
        small = count[lab] < 260
        if not small.any():
            break
        votes = np.stack([near @ ((key == k) & ~small).astype(float) for k in range(6)], 1)
        votes = np.stack([np.bincount(lab, votes[:, k], n) for k in range(6)], 1)
        best = votes.argmax(1)
        key = np.where(small & (votes[lab].sum(1) > 0), best[lab], key)
    on = key[a] == key[b]
    n, lab = connected_components(coo_matrix((np.ones(on.sum()), (a[on], b[on])), (m, m)), directed=False)
    flat = {0: (2, 1, -1, -1), 1: (2, 1, 1, -1), 2: (0, 2, 1, 1), 3: (0, 2, -1, 1), 4: (0, 1, -1, -1), 5: (0, 1, 1, -1)}                # (across, down, signs)
    boxes = []
    for c in range(n):
        f = np.nonzero(lab == c)[0]
        i, j, si, sj = flat[key[f[0]]]
        v, back = np.unique(F[f], return_inverse=True)
        q = np.stack([si * P[v, i], sj * P[v, j]], 1)
        q -= q.min(0)
        boxes.append((f, v, back.reshape(-1, 3), q))
    lo, hi = 500.0, 9000.0
    for _ in range(22):                                                                           # the largest scale at which they all fit, on shelves
        scale = (lo + hi) / 2
        order = sorted(range(n), key=lambda c: -boxes[c][3][:, 1].max())
        x = y = shelf = 0.0
        put, ok = {}, True
        for c in order:
            w, h = boxes[c][3].max(0) * scale + 2 * gap
            if x + w > wide:
                x, y, shelf = 0.0, y + shelf, 0.0
            if w > wide or y + h > high:
                ok = False
                break
            put[c] = (x + gap, y + gap)
            x, shelf = x + w, max(shelf, h)
        if ok:
            lo, best = scale, put
        else:
            hi = scale
    vs, fs, uv, first = [], [], [], 0
    for c in range(n):
        f, v, back, q = boxes[c]
        vs.append(v)
        fs.append(back + first)
        uv.append(q * lo + best[c] + 8)
        first += len(v)
    print(f"charts: {n}, {lo:.0f} points a metre", flush=True)
    return np.concatenate(vs), np.concatenate(fs), np.concatenate(uv), lo


# ------------------------------------------------------------------------------------------------------------------ the whole fish

def make():
    """The fish at rest, as arrays."""
    lo, hi = np.array([-.125, -.150, -.198]), np.array([.125, .150, .262])
    n = np.ceil((hi - lo) / STEP).astype(int) + 1
    ax = [lo[i] + STEP * np.arange(n[i]) for i in range(3)]
    D = np.empty(n)
    for i in range(0, n[0], 8):                                                                   # in slices: a tenth of the memory
        g = np.stack(np.meshgrid(ax[0][i:i + 8], ax[1], ax[2], indexing="ij"), -1)
        D[i:i + 8] = solid(g)
    P, Q = _net(D, lo, STEP)
    Fs = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
    n_, lab = connected_components(coo_matrix((np.ones(3 * len(Fs)), (Fs.ravel(), np.roll(Fs, 1, 1).ravel())), (len(P), len(P))), directed=False)
    keep = lab == np.bincount(lab).argmax()                                                       # one skin: no crumbs
    where = np.cumsum(keep) - 1
    P, Fs = P[keep], where[Fs[keep[Fs].all(1)]]
    edge = np.concatenate([Fs[:, [0, 1]], Fs[:, [1, 2]], Fs[:, [2, 0]]])
    near = coo_matrix((np.ones(len(edge) * 2), (np.r_[edge[:, 0], edge[:, 1]], np.r_[edge[:, 1], edge[:, 0]])), (len(P), len(P))).tocsr()
    near = near.multiply(1 / near.sum(1)).tocsr()
    for _ in range(3):                                                                            # evened out along the skin, and back onto the solid
        N = grad(solid, P)
        away = near @ P - P
        P = P + .5 * (away - N * (away * N).sum(1, keepdims=True))
        P = P - N * np.clip(solid(P), -.002, .002)[:, None]
    N = grad(solid, P)
    head, jaw = parts(P)
    shade = np.zeros(len(P))                                                                      # how shut in each point is: in the mouth, the groove, the gill
    for r, w in ((.006, .30), (.014, .30), (.030, .25), (.060, .15)):
        shade += w * np.clip(1 - solid(P + N * r) / r, 0, 1)
    shade *= 1 - step(.188, .234, P[:, 2])                                                         # none where the body enters the tail fan, which has none
    P = P + N * folds(P)[:, None]
    fn = np.cross(P[Fs[:, 1]] - P[Fs[:, 0]], P[Fs[:, 2]] - P[Fs[:, 0]])
    if ((fn * N[Fs].mean(1)).sum(1) < 0).mean() > .5:
        Fs = Fs[:, ::-1]
    N = F.normals(P, np.ascontiguousarray(Fs))
    v, f, uv, scale = charts(P, Fs, N)
    out = {"P": [P[v]], "F": [f], "N": [N[v]], "uv": [uv], "part": [np.zeros(len(v))], "jaw": [step(-.020, .020, (head - jaw)[v])], "u": [np.zeros(len(v))], "s": [np.zeros(len(v))],
           "off": [np.zeros(len(v))], "shade": [np.clip(shade[v], 0, 1)], "kind": [np.zeros(len(v))]}
    count = len(v)

    def add(P, f, part, kind, strip, u, s, jaw=0.0, off=0.0, N=None, shade=0.0, uv=None):
        nonlocal count
        k = len(P)
        full = lambda x: np.broadcast_to(np.asarray(x, float), (k,)).copy()
        l, t, w, h = STRIPS[strip]
        u, s = full(u), full(s)
        N = F.normals(np.ascontiguousarray(P), np.ascontiguousarray(f)) if N is None else N
        uv = np.stack([l + 6 + u * (w - 12), t + 6 + s * (h - 12)], 1) if uv is None else uv
        for name, x in zip(("P", "F", "N", "uv", "part", "jaw", "u", "s", "off", "shade", "kind"),
                           (P, f + count, N, uv, full(part), full(jaw), full(u), full(s), full(off), full(shade), full(kind))):
            out[name].append(x)
        count += k
    rng = np.random.default_rng(41)
    for P, f, jaw, u, s in teeth(rng):
        add(P, f, 0, 1, "tooth", u, s, jaw, shade=.25 * (1 - s))
    for P, f, jaw, u, s in gills(rng):
        add(P, f, 0, 2, "gill", u, s, jaw, shade=.45)
    l, t, w, h = STRIPS["eye"]
    for side in (-1, 1):
        c = (EYE + (.0040, .0005, -.0018)) * [side, 1, 1]
        P, f = globe(c, EYE_R)
        look = _d(np.array([side * .93, .10, -.36]))
        a = _d(np.cross([0, 1, 0], look))
        q = (P - c) @ np.stack([a, np.cross(look, a)], 1) / EYE_R
        front = (P - c) @ look > 0
        q = np.where(front[:, None], q * .5, q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-6) * .5)
        add(P, f, 0, 3, "eye", 0, 0, uv=np.stack([l + 8 + (q[:, 0] + .5) * (w - 16), t + 8 + (q[:, 1] + .5) * (h - 16)], 1))
    for part, cfg, name in ((1, TAIL, "tail"), (2, DORSAL, "dorsal"), (3, ANAL, "anal"), (4, PECT, "pect"), (5, PECT, "pect")):
        u, s, off, f, shape = sheet(cfg, part)
        add(np.zeros((len(u), 3)), f, part, 4, name, u, s, off=off, N=np.zeros((len(u), 3)))
    n = 10
    s = np.linspace(0, 1, 15)
    s = np.unique(np.concatenate([np.linspace(0, 1, 15), np.linspace(.80, 1, 11)]))                  # finer where it swells into the knob
    r = np.interp(s, *ROD_R)
    P, f, u, s_ = tube(np.stack([0 * s, s * ROD_L, 0 * s], 1), r, n, False)
    add(P, f, 6, 5, "rod", u, s_, off=0)
    P, f = globe(np.zeros(3), 1.0, 18, 12)
    add(P * [LURE * .92, LURE * 1.55, LURE * .92], f, 7, 6, "lure", .5, (P[:, 1] + 1) / 2)
    fish = {k: np.concatenate(v) for k, v in out.items()}
    fish["scale"] = np.array(scale)
    fish["base"] = fish["P"]
    rest = posed(fish, still(), 0)
    fish["P"] = rest
    for p in range(1, 6):                                                                         # every fan's skins face outward
        on = (fish["part"][fish["F"]] == p).all(1)
        f, half = fish["F"][on], int((fish["part"] == p).sum()) // 2
        i = np.flatnonzero(fish["part"] == p)
        mid = np.zeros_like(rest)
        mid[i[:half]] = mid[i[half:]] = (rest[i[:half]] + rest[i[half:]]) / 2
        if (np.cross(rest[f[:, 1]] - rest[f[:, 0]], rest[f[:, 2]] - rest[f[:, 0]]) * (rest - mid)[f].mean(1)).sum() < 0:
            fish["F"][on] = f[:, ::-1]
    late = fish["part"] > 0
    fish["N"][late] = F.normals(np.ascontiguousarray(rest), np.ascontiguousarray(fish["F"]))[late]
    return fish


@functools.lru_cache(None)
def angler():
    """The fish at rest: P, F, N, uv (points of a 4096 map), part, jaw, u, s, off, shade (how shut in), kind (0 skin, 1 tooth, 2 gill, 3 eye, 4 fan, 5 rod, 6 lure)."""
    f = F.kept("deep-sea-angler", make, __file__, M.__file__)
    f["F"] = np.ascontiguousarray(f["F"].astype(np.int64))
    return f


@functools.lru_cache(1)
def _join():
    """Where the body runs out into the tail fan: the body's points there, each one's nearest points of the fan and their shares, and how far it leans on them."""
    fish = angler()
    body = np.flatnonzero((fish["part"] == 0) & (fish["kind"] == 0) & (fish["base"][:, 2] > .200))
    fan = np.flatnonzero((fish["part"] == 1) & (fish["s"] < .45))
    d, i = cKDTree(fish["P"][fan]).query(fish["P"][body], k=8)
    w = 1 / (d + .0015) ** 2
    return body, fan[i], w / w.sum(1, keepdims=True), step(.200, .236, fish["base"][body, 2])[:, None]


def joined(N):
    """The fish's normals with the body's end taking the fan's, little by little: seen from the side no line shows where the one enters the other. For any pose."""
    body, fan, share, w = _join()
    N = N.copy()
    n = N[body] * (1 - w) + _d((N[fan] * share[..., None]).sum(1)) * w
    N[body] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    return N


def still(fan=.75, open_=.7):
    """A pose of the motion model's with nothing moving, the fans half open."""
    one = lambda x: np.array([x], float)
    return {"amp": one(0), "bias": one(0), "q": one(0), "fan": np.full((1, 3), fan), "phi": np.zeros((1, 2)), "psi": np.zeros((1, 2)), "plane": np.zeros((1, 2)),
            "open": np.full((1, 2), open_), "rod": one(0), "prate": np.zeros((1, 2)), "wash": np.zeros((1, 3))}


def hinged(P, weight, angle):
    """The lower jaw shut by `angle` radians (negative: opened further)."""
    if not angle:
        return P
    a = weight * angle
    y, z = P[:, 1] - HINGE[1], P[:, 2] - HINGE[2]
    return np.stack([P[:, 0], HINGE[1] + y * np.cos(a) - z * np.sin(a), HINGE[2] + y * np.sin(a) + z * np.cos(a)], 1)


def fin_frames(one):
    """deep_sea_motion's `_frames`, with this file's rest for the side fins: for each fin (left, right), along it, across it and its normal."""
    e_, t_, n_ = (np.zeros((1, 2, 3)) for _ in range(3))
    for side, sign in ((0, -1.0), (1, 1.0)):
        phi, psi, plane = (float(one[k][0, side]) for k in ("phi", "psi", "plane"))
        e0 = PECT_OUT * [sign, 1, 1]
        f1 = M._unit(np.array([0, 0, 1.0]) - e0[2] * e0)
        f2 = np.cross(e0, f1)
        f2 = f2 * (-1.0 if f2[1] > 0 else 1.0)
        d = np.cos(plane) * f1 + np.sin(plane) * f2
        e, w = np.cos(phi) * e0 + np.sin(phi) * d, np.cos(phi) * d - np.sin(phi) * e0
        g = np.cross(e, w)
        e_[0, side], n_[0, side], t_[0, side] = e, np.cos(psi) * w + np.sin(psi) * g, np.cos(psi) * g - np.sin(psi) * w
    return {"pect_e": e_, "pect_t": t_, "pect_n": n_}


def posed(fish, pose, i=0, jaw=0.0):
    """The fish's points in its own axes: fish i of a pose of deep_sea_motion.Angler, its jaw shut by `jaw` radians. The wave, the fans' opening, the side fins' stroke
    and the rod's flick are the motion model's numbers put through the motion model's sums (`line`, `bend`, `_frames`)."""
    one = {k: np.asarray(v)[i:i + 1] for k, v in pose.items()}
    amp, bias, beat, wash = float(one["amp"][0]), float(one["bias"][0]), float(one["q"][0]), one["wash"][0]
    part, out = fish["part"], fish["base"].copy()
    body = part == 0
    out[body] = M.bend(hinged(fish["base"][body], fish["jaw"][body], jaw), M.line(amp, bias, beat))[0]
    f = fin_frames(one)
    X = np.array([1.0, 0, 0])

    def get(p, cfg):
        on = part == p
        shape = ((cfg["rays"] - 1) * PER + 1, cfg["na"])
        return on, fish["u"][on], fish["s"][on], fish["off"][on], shape, fish["u"][on][:shape[0] * shape[1]].reshape(shape)[:, 0]

    def wave(G, S, late, U=None, fold=0.0):
        """A fan's middle onto the wave, each point the later the further out along its ray it is, and the outer rays later than the middle ones."""
        out = np.empty_like(G)
        for j in range(G.shape[1]):
            s = S[0, j]
            if fold:
                a, b = (M.bend(G[:, j], M.line(amp, bias, beat - late * s - fold * s * e))[0] for e in (0.0, 1.0))
                w = np.abs(2 * U - 1)[:, None] ** 1.5
                out[:, j] = a * (1 - w) + b * w
            else:
                out[:, j] = M.bend(G[:, j], M.line(amp, bias, beat - late * s))[0]
        return out
    # the tail fan
    on, u, s, off, shape, U = get(1, TAIL)
    S = s[:shape[0] * shape[1]].reshape(shape)
    spread = M.TAIL_G[0] + float(one["fan"][0, 0]) * (M.TAIL_G[1] - M.TAIL_G[0])
    g = (2 * U - 1) * spread
    G = fan_points(TAIL, u, s, off, shape, np.stack([0 * g, (2 * U - 1) * TAIL["root"], np.full(len(g), TAIL["z"])], 1), np.stack([0 * g, np.sin(g), np.cos(g)], 1),
                   TAIL["long"] * reach(U, TAIL, 1) * (1 - .20 * np.abs(2 * U - 1) ** 2), X, float(np.clip(.6 * wash[0], -.4, .4)))
    out[on] = thicken(wave(G, S, .05, U, .10), off)
    # the back and belly fans
    for p, cfg, old, j in ((2, DORSAL, M.DORSAL, 1), (3, ANAL, M.ANAL, 2)):
        on, u, s, off, shape, U = get(p, cfg)
        S = s[:shape[0] * shape[1]].reshape(shape)
        o, side = float(one["fan"][0, j]), old["side"]
        z = cfg["z"][0] + (cfg["z"][1] - cfg["z"][0]) * U
        y = side * (np.interp(z, TRUNK[:, 0], TRUNK[:, 1 if side > 0 else 2]) - .007)
        a = np.radians((old["closed"][0] + (old["closed"][1] - old["closed"][0]) * U) * (1 - o) + (old["open"][0] + (old["open"][1] - old["open"][0]) * U) * o)
        G = fan_points(cfg, u, s, off, shape, np.stack([0 * z, y, z], 1), np.stack([0 * z, side * np.sin(a), np.cos(a)], 1), cfg["long"] * reach(U, cfg, p) * (.42 + .58 * np.sin(np.pi * (.10 + .72 * U))),
                       X, float(np.clip(.6 * wash[j], -.5, .5)))
        out[on] = thicken(wave(G, S, M.LATE * cfg["long"]), off * side)
    # the side fins: on their arms
    for p, side in ((4, 1), (5, 0)):
        on, u, s, off, shape, U = get(p, PECT)
        sign = 1.0 if side else -1.0
        e, t, nn = f["pect_e"][0, side], f["pect_t"][0, side], f["pect_n"][0, side]
        spread = 1.12 * (M.PECT_G[0] + float(one["open"][0, side]) * (M.PECT_G[1] - M.PECT_G[0]))
        g = (2 * U - 1) * spread
        trail = -float(np.clip(.22 * one["prate"][0, side], -.6, .6)) * float(np.cos(one["psi"][0, side]))
        G = fan_points(PECT, u, s, off, shape, M.PECT_AT * [sign, 1, 1] - e * .010 + t * ((2 * U - 1) * .0120)[:, None], np.cos(g)[:, None] * e + np.sin(g)[:, None] * t,
                       PECT["long"] * reach(U, PECT, 4) * (1 - .36 * np.abs(2 * U - 1) ** 2.2), nn, trail, PECT["arm"])
        G = M.bend(G.reshape(-1, 3), M.line(amp, bias, beat))[0].reshape(G.shape)
        out[on] = thicken(G, off * sign)
    # the rod, bowed a little, and the lure on its end
    th = ROD_REST + float(one["rod"][0])
    along = lambda a: np.stack([0 * a, np.cos(a), -np.sin(a)], -1)
    on = part == 6
    s = fish["s"][on]
    bow = -.16 * s ** 1.6
    # its ring at s: rebuilt from u, so that nothing is lost by posing a pose
    r = np.interp(s, *ROD_R)
    ang = 2 * np.pi * fish["u"][on]
    d = along(np.full(len(s), th))
    up = np.cross(d, X)
    mid = ROD_AT + d * (s * ROD_L)[:, None] - up * (bow * ROD_L * .5)[:, None]
    out[on] = mid + r[:, None] * (np.cos(ang)[:, None] * X + np.sin(ang)[:, None] * up)
    on = part == 7
    d1 = _d(along(np.array(th)) - np.cross(along(np.array(th)), X) * -.16 * .8)
    tip = ROD_AT + along(np.array(th)) * ROD_L - np.cross(along(np.array(th)), X) * (-.16 * ROD_L * .5)
    L = fish["base"][on]
    out[on] = tip + d1 * (LURE * 1.1) + L[:, :1] * X + L[:, 1:2] * d1 + L[:, 2:] * np.cross(X, d1)
    return out


def main():
    f = angler()
    print({k: v.shape for k, v in f.items()})
    print("skin", int((f["kind"][f["F"]].max(1) == 0).sum()), "of", len(f["F"]), "faces; box", f["P"].min(0).round(3), f["P"].max(0).round(3))


if __name__ == "__main__":
    sys.exit(main())
