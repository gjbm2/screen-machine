"""The solids of a set, and the touch: glass, bed, surface, stones, wood, and one animal's skin against another's
(aquarium/handover/platform/solids.md has the interface and an example).

A `Set` is every shape of a scene as plain arrays. It goes whole, as one argument, into any compiled loop, which asks `nearest` how far a point is
from the nearest thing, or how deep in it, and which way is out. `Touch` is a real touch: where a piece of a body meets something, a stiff damped
spring pushes on that piece, and swim.py makes force and moment of it. Never a move. Animals keep clear by looking ahead (life.py) and by their own
fins; a touch is what is left when that failed, so it is counted.

Frame: the world's, metres, y up, the front glass at a room's greatest z, water at smaller z. A room is one tank, or the whole sea; things in
different rooms never meet.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import NamedTuple

import numba
import numpy as np

HERE = Path(__file__).resolve().parent
NOTHING, GLASS, BACK, END, SURFACE, BED, SOLID, STEM, ANIMAL = range(9)
KINDS = ("nothing", "glass", "back", "end", "surface", "bed", "solid", "stem", "animal")
ELLIPSOID, BLOCK, CAPSULE = 0, 1, 2
INF = float("inf")
G = 9.81


def fast_for(own: str, *sources: str):
    """A decorator like numba.njit(cache=True) for the file `own` (its __file__), compiled again when any of `sources` changes too: files whose
    compiled functions it calls (names beside this file, or paths). numba by itself looks only at the file a function is in, and would go on
    running the old ones: a change that does nothing."""
    files = [Path(own)] + [HERE / s for s in sources]
    key = hashlib.sha1(b"".join(f.read_bytes() for f in files)).hexdigest()[:12]
    folder = str(Path(own).resolve().parent / "__pycache__" / f"{Path(own).stem}-{key}")

    def fast(f):
        was, numba.config.CACHE_DIR = numba.config.CACHE_DIR, folder
        try:
            return numba.njit(cache=True, error_model="numpy")(f)
        finally:
            numba.config.CACHE_DIR = was
    return fast


fast = fast_for(__file__)
part = numba.njit(error_model="numpy")          # a piece of a loop: compiled into whatever calls it


class Set(NamedTuple):
    box: np.ndarray         # (rooms, 6): x0, x1, y0, y1, z0, z1; infinite where there is no side
    air: np.ndarray         # (rooms,) 1: air above y1, a body may come out; 0: a lid
    bed: np.ndarray         # (rooms, 7): its first height's place in `h`, how many along x and along z (0: no bed), x0, z0, a cell's x and z
    h: np.ndarray           # the beds' heights, one after another, a row for each z
    c: np.ndarray           # (solids, 3) ellipsoids, blocks and capsules: the middle
    r: np.ndarray           # (solids, 3) half sizes. A capsule: radius, half its straight part, radius (it lies along its own second axis)
    q: np.ndarray           # (solids, 3, 3) its own axes as columns
    form: np.ndarray        # (solids,) ELLIPSOID, BLOCK, CAPSULE
    room: np.ndarray        # (solids,)
    what: np.ndarray        # (solids,) the scene's own number for it: never read here
    big: np.ndarray         # (solids,) the radius of a ball round it
    m_a: np.ndarray         # (moving, 3) capsules that move (kelp stems): the scene writes them in place, each tick
    m_b: np.ndarray
    m_r: np.ndarray         # (moving,)
    m_v: np.ndarray         # (moving, 3) how fast it moves
    m_room: np.ndarray      # (moving,) -1: not there


def axes(yaw=0.0, pitch=0.0, roll=0.0) -> np.ndarray:
    """A thing's axes (right, up, tail as columns) from degrees: yaw to the right, nose up, right side up. As a body's R."""
    y, p, r = np.radians([yaw, pitch, roll])
    cy, sy, cp, sp, cr, sr = np.cos(y), np.sin(y), np.cos(p), np.sin(p), np.cos(r), np.sin(r)
    tail = -np.array([sy * cp, sp, -cy * cp])
    right = np.array([cy, 0.0, sy])
    up = np.cross(tail, right)
    return np.stack([cr * right + sr * up, cr * up - sr * right, tail], 1)


def make(rooms: list[dict], solids: list[dict] = (), moving: int = 0) -> Set:
    """The arrays from a scene's rows (solids.md)."""
    box, air, bed, h = [], [], [], [np.zeros(0)]
    n = 0
    for room in rooms:
        b = [(-INF if i % 2 == 0 else INF) if v is None else float(v) for i, v in enumerate(room.get("box") or [None] * 6)]
        box.append(b)
        air.append(1 if room.get("air") else 0)
        g = room.get("bed")
        if g is None:
            bed.append([0.0] * 7)
            continue
        if not isinstance(g, dict):                                        # its height at the front glass and at the back: a plane, as four heights
            assert np.isfinite([b[0], b[1], b[4], b[5]]).all(), "a bed given by two heights needs a box round it: give it as a grid"
            g = {"x0": b[0], "z0": b[4], "cell": (b[1] - b[0], b[5] - b[4]), "h": [[g[1]] * 2, [g[0]] * 2]}
        H = np.asarray(g["h"], float)
        cell = np.broadcast_to(np.asarray(g["cell"], float), 2)
        assert H.ndim == 2 and min(H.shape) >= 2, "a bed's heights: a row for each z, at least two by two"
        bed.append([n, H.shape[1], H.shape[0], float(g["x0"]), float(g["z0"]), cell[0], cell[1]])
        h.append(H.ravel())
        n += H.size
    c, r, q, form, of, what, big = [], [], [], [], [], [], []
    for s in solids:
        kind = s.get("form", "ellipsoid")
        if kind == "capsule":
            a, b = np.asarray(s["from"], float), np.asarray(s["to"], float)
            d = b - a
            long = float(np.linalg.norm(d))
            up = d / long if long > 1e-9 else np.array([0.0, 1.0, 0.0])
            side = np.cross(up, [1.0, 0, 0] if abs(up[0]) < .8 else [0, 0, 1.0])
            side /= np.linalg.norm(side)
            rad = float(s["radius"])
            c.append((a + b) / 2), r.append([rad, long / 2, rad]), q.append(np.stack([side, up, np.cross(side, up)], 1))
            form.append(CAPSULE), big.append(rad + long / 2)
        else:
            half = np.broadcast_to(np.asarray(s["half"], float), 3)
            t = s.get("turn")
            t = np.eye(3) if t is None else np.asarray(t, float)
            c.append(np.asarray(s["at"], float)), r.append(half), q.append(t if t.shape == (3, 3) else axes(*t))
            form.append(BLOCK if kind == "block" else ELLIPSOID)
            big.append(float(half.max() if form[-1] == ELLIPSOID else np.linalg.norm(half)))
        of.append(int(s.get("room", 0))), what.append(int(s.get("what", 0)))
    f3 = lambda v: np.ascontiguousarray(np.array(v, float).reshape(-1, 3))      # noqa: E731
    i1 = lambda v: np.array(v, np.int64).reshape(-1)                            # noqa: E731
    return Set(np.array(box, float).reshape(-1, 6), i1(air), np.array(bed, float).reshape(-1, 7), np.concatenate(h), f3(c), f3(r),
               np.ascontiguousarray(np.array(q, float).reshape(-1, 3, 3)), i1(form), i1(of), i1(what), np.array(big, float).reshape(-1),
               np.zeros((moving, 3)), np.zeros((moving, 3)), np.zeros(moving), np.zeros((moving, 3)), np.full(moving, -1, np.int64))


# ------------------------------------------------------------------------------------------------------------------ asking

@part
def _bed(x, z, room, S):
    """The bed under a place: its height, and its slope along x and z. Beyond the grid the edge goes on level."""
    at, nx, nz = int(S.bed[room, 0]), int(S.bed[room, 1]), int(S.bed[room, 2])
    if nx == 0:
        return -INF, 0.0, 0.0
    cx, cz = S.bed[room, 5], S.bed[room, 6]
    u, w = (x - S.bed[room, 3]) / cx, (z - S.bed[room, 4]) / cz
    inx, inz = 0.0 <= u <= nx - 1, 0.0 <= w <= nz - 1
    u, w = min(max(u, 0.0), nx - 1.0), min(max(w, 0.0), nz - 1.0)
    i, k = min(int(u), nx - 2), min(int(w), nz - 2)
    u, w = u - i, w - k
    a = at + k * nx + i
    h00, h10, h01, h11 = S.h[a], S.h[a + 1], S.h[a + nx], S.h[a + nx + 1]
    h = (h00 * (1 - u) + h10 * u) * (1 - w) + (h01 * (1 - u) + h11 * u) * w
    sx = ((h10 - h00) * (1 - w) + (h11 - h01) * w) / cx if inx else 0.0
    sz = ((h01 - h00) * (1 - u) + (h11 - h10) * u) / cz if inz else 0.0
    return h, sx, sz


@part
def floor(x, z, room, S):
    """The bed's height under a place (minus infinity where there is none)."""
    return _bed(x, z, room, S)[0]


@part
def _shape(x, y, z, j, S):
    """One solid of the set at a point: (metres clear of it, negative inside; the way out)."""
    dx, dy, dz = x - S.c[j, 0], y - S.c[j, 1], z - S.c[j, 2]
    q = S.q
    lx = q[j, 0, 0] * dx + q[j, 1, 0] * dy + q[j, 2, 0] * dz
    ly = q[j, 0, 1] * dx + q[j, 1, 1] * dy + q[j, 2, 1] * dz
    lz = q[j, 0, 2] * dx + q[j, 1, 2] * dy + q[j, 2, 2] * dz
    rx, ry, rz = S.r[j, 0], S.r[j, 1], S.r[j, 2]
    form = S.form[j]
    if form == ELLIPSOID:
        ex, ey, ez = lx / rx, ly / ry, lz / rz
        k0 = math.sqrt(ex * ex + ey * ey + ez * ez)
        gx, gy, gz = ex / rx, ey / ry, ez / rz
        k1 = math.sqrt(gx * gx + gy * gy + gz * gz)
        if k0 > 1:                                      # outside: the nearest point of its skin, found by a few Newton steps (from below: never past it)
            ax, ay, az = rx * lx, ry * ly, rz * lz
            r2 = max(rx, ry, rz) ** 2
            t = max(math.sqrt(ax * ax + ay * ay + az * az) - r2, abs(ax) - rx * rx, abs(ay) - ry * ry, abs(az) - rz * rz, 0.0)
            for _ in range(5):
                ux, uy, uz = 1 / (rx * rx + t), 1 / (ry * ry + t), 1 / (rz * rz + t)
                sx, sy, sz = (ax * ux) ** 2, (ay * uy) ** 2, (az * uz) ** 2
                f = sx + sy + sz
                if f < 1.000002:
                    break
                t += f / (sx * ux + sy * uy + sz * uz) * (math.sqrt(f) - 1)
            gx, gy, gz = lx * t / (rx * rx + t), ly * t / (ry * ry + t), lz * t / (rz * rz + t)
            gap = math.sqrt(gx * gx + gy * gy + gz * gz)
            if gap > 1e-6:
                gx, gy, gz = gx / gap, gy / gap, gz / gap
            else:
                gx, gy, gz = ex / rx / k1, ey / ry / k1, ez / rz / k1
        elif k1 < 1e-9:                                 # its very middle: out by its shortest way
            gap = -min(rx, ry, rz)
            gx, gy, gz = (1.0 if rx <= ry and rx <= rz else 0.0), (1.0 if ry < rx and ry <= rz else 0.0), (1.0 if rz < rx and rz < ry else 0.0)
        else:
            gap = k0 * (k0 - 1) / k1 if k0 > .5 else (k0 - 1) * min(rx, ry, rz)
            gx, gy, gz = gx / k1, gy / k1, gz / k1
    elif form == CAPSULE:
        t = min(max(ly, -ry), ry)
        gx, gy, gz = lx, ly - t, lz
        d = math.sqrt(gx * gx + gy * gy + gz * gz)
        gap = d - rx
        if d < 1e-9:
            gx, gy, gz = 1.0, 0.0, 0.0
        else:
            gx, gy, gz = gx / d, gy / d, gz / d
    else:                                               # a block
        ax, ay, az = abs(lx) - rx, abs(ly) - ry, abs(lz) - rz
        sx, sy, sz = (1.0 if lx >= 0 else -1.0), (1.0 if ly >= 0 else -1.0), (1.0 if lz >= 0 else -1.0)
        if ax <= 0 and ay <= 0 and az <= 0:
            gap = max(ax, ay, az)
            gx, gy, gz = (sx, 0.0, 0.0) if gap == ax else (0.0, sy, 0.0) if gap == ay else (0.0, 0.0, sz)
        else:
            gx, gy, gz = max(ax, 0.0) * sx, max(ay, 0.0) * sy, max(az, 0.0) * sz
            gap = math.sqrt(gx * gx + gy * gy + gz * gz)
            gx, gy, gz = gx / gap, gy / gap, gz / gap
    return (gap, q[j, 0, 0] * gx + q[j, 0, 1] * gy + q[j, 0, 2] * gz, q[j, 1, 0] * gx + q[j, 1, 1] * gy + q[j, 1, 2] * gz,
            q[j, 2, 0] * gx + q[j, 2, 1] * gy + q[j, 2, 2] * gz)


@part
def _stem(x, y, z, j, S):
    """One moving capsule at a point: as `_shape`."""
    ex, ey, ez = S.m_b[j, 0] - S.m_a[j, 0], S.m_b[j, 1] - S.m_a[j, 1], S.m_b[j, 2] - S.m_a[j, 2]
    dx, dy, dz = x - S.m_a[j, 0], y - S.m_a[j, 1], z - S.m_a[j, 2]
    t = min(max((dx * ex + dy * ey + dz * ez) / max(ex * ex + ey * ey + ez * ez, 1e-12), 0.0), 1.0)
    dx, dy, dz = dx - t * ex, dy - t * ey, dz - t * ez
    d = math.sqrt(dx * dx + dy * dy + dz * dz)
    if d < 1e-9:
        return -S.m_r[j], 1.0, 0.0, 0.0
    return d - S.m_r[j], dx / d, dy / d, dz / d


@part
def nearest_of(x, y, z, room, S, solids_only):
    """`nearest`; with `solids_only` 1, without the box and the surface."""
    best, nx, ny, nz, kind, index = INF, 0.0, 1.0, 0.0, NOTHING, -1
    if not solids_only:
        b = S.box
        if b[room, 5] - z < best:
            best, nx, ny, nz, kind = b[room, 5] - z, 0.0, 0.0, -1.0, GLASS
        if z - b[room, 4] < best:
            best, nx, ny, nz, kind = z - b[room, 4], 0.0, 0.0, 1.0, BACK
        if x - b[room, 0] < best:
            best, nx, ny, nz, kind = x - b[room, 0], 1.0, 0.0, 0.0, END
        if b[room, 1] - x < best:
            best, nx, ny, nz, kind = b[room, 1] - x, -1.0, 0.0, 0.0, END
        if not S.air[room] and b[room, 3] - y < best:
            best, nx, ny, nz, kind = b[room, 3] - y, 0.0, -1.0, 0.0, SURFACE
    if S.bed[room, 1] > 0 or S.box[room, 2] > -INF:
        h, sx, sz = _bed(x, z, room, S)
        if S.box[room, 2] > h:
            h, sx, sz = S.box[room, 2], 0.0, 0.0
        s = 1 / math.sqrt(1 + sx * sx + sz * sz)
        if (y - h) * s < best:
            best, nx, ny, nz, kind = (y - h) * s, -sx * s, s, -sz * s, BED
    for j in range(S.c.shape[0]):
        if S.room[j] != room:
            continue
        dx, dy, dz = x - S.c[j, 0], y - S.c[j, 1], z - S.c[j, 2]
        far = best + S.big[j]
        if far <= 0 or dx * dx + dy * dy + dz * dz >= far * far:                  # not nearer than what it has
            continue
        d, ax, ay, az = _shape(x, y, z, j, S)
        if d < best:
            best, nx, ny, nz, kind, index = d, ax, ay, az, SOLID, j
    for j in range(S.m_r.shape[0]):
        if S.m_room[j] != room:
            continue
        d, ax, ay, az = _stem(x, y, z, j, S)
        if d < best:
            best, nx, ny, nz, kind, index = d, ax, ay, az, STEM, j
    return best, nx, ny, nz, kind, index


@part
def nearest(x, y, z, room, S):
    """The nearest thing to a point: (metres clear of it, negative inside; the way out of it x 3; what kind; which)."""
    return nearest_of(x, y, z, room, S, 0)


@part
def ahead(x, y, z, dx, dy, dz, far, radius, room, S):
    """How far a ball of `radius` gets along the unit way (dx, dy, dz) before it touches something: at most `far`; 0 if it already does and the
    way leads further in."""
    s = 0.0
    for _ in range(24):
        gap, nx, ny, nz, _k, _i = nearest(x + dx * s, y + dy * s, z + dz * s, room, S)
        gap -= radius
        if gap < 1e-3:
            if dx * nx + dy * ny + dz * nz < 0:         # going in; one that leaves or slides along goes on
                return min(s, far)
            gap = .5 * radius + .002
        s += gap
        if s >= far:
            return far
    return min(s, far)


@fast
def _many(P, room, S, solids_only, gap, way, kind, index):
    for i in range(P.shape[0]):
        gap[i], way[i, 0], way[i, 1], way[i, 2], kind[i], index[i] = nearest_of(P[i, 0], P[i, 1], P[i, 2], room[i], S, solids_only)


def nearest_many(P, rooms, S: Set, solids_only=False):
    """For plain Python: (gap (n,), way (n, 3), kind (n,), index (n,))."""
    P = np.ascontiguousarray(np.atleast_2d(P), float)
    n = len(P)
    gap, way, kind, index = np.zeros(n), np.zeros((n, 3)), np.zeros(n, np.int64), np.zeros(n, np.int64)
    _many(P, np.ascontiguousarray(np.broadcast_to(np.asarray(rooms, np.int64), (n,))), S, int(solids_only), gap, way, kind, index)
    return gap, way, kind, index


# ------------------------------------------------------------------------------------------------------------------ the touch

@part
def _bears(b, R, inert, rx, ry, rz, ax, ay, az):
    """What a body weighs against a push along (a) at a place (r from its middle): one touched at its tail's tip turns away, and weighs little."""
    s = 0.0
    cx, cy, cz = ry * az - rz * ay, rz * ax - rx * az, rx * ay - ry * ax
    m = 0.0
    for i in range(3):
        along = R[b, 0, i] * ax + R[b, 1, i] * ay + R[b, 2, i] * az
        about = R[b, 0, i] * cx + R[b, 1, i] * cy + R[b, 2, i] * cz
        m += inert[b, i] * along * along
        s += about * about / inert[b, 3 + i]
    return 1 / (1 / m + s)


@part
def _apart(ax, ay, az, ux, uy, uz, a, bx, by, bz, vx, vy, vz, b):
    """Two short upright bars (middle, direction, half length): the nearest points of the two, as places along each (-a..a, -b..b)."""
    wx, wy, wz = ax - bx, ay - by, az - bz
    uv, uw, vw = ux * vx + uy * vy + uz * vz, ux * wx + uy * wy + uz * wz, vx * wx + vy * wy + vz * wz
    den = 1 - uv * uv
    s = min(max((uv * vw - uw) / den, -a), a) if den > 1e-6 else 0.0
    t = min(max(uv * s + vw, -b), b)
    s = min(max(uv * t - uw, -a), a)
    return s, t


STICK = 30.0                    # radians a second: how firmly friction holds a thing to where it lies
MOST = 96                       # the most contacts one body is given in a step


@fast
def _press(dt, owner, first, room, X, R, xi, pr, pb, mu, inert, half, tall, big, S, stiff, rub, skin, grip, anchor, push, wet, now, clear, counts, deepest):
    """Everything a body meets, and the newtons it gives each piece."""
    nb = X.shape[0]
    push[:] = 0.0
    E = owner.shape[0]
    at, up = np.empty((E, 3)), np.empty((E, 3))
    for e in range(E):
        o = owner[e]
        for i in range(3):
            at[e, i] = X[o, i] + R[o, i, 0] * pr[e, 0] + R[o, i, 1] * pr[e, 1] + R[o, i, 2] * pr[e, 2]
            up[e, i] = R[o, i, 0] * pb[e, 0] + R[o, i, 1] * pb[e, 1] + R[o, i, 2] * pb[e, 2]
    # the contacts of every body, first all found, then answered: many pieces at once share the body's weight between them
    who, where = np.empty((nb, MOST), np.int64), np.empty((nb, MOST, 3))
    way, deep, sort = np.empty((nb, MOST, 3)), np.empty((nb, MOST)), np.empty((nb, MOST), np.int64)
    other, n = np.empty((nb, MOST), np.int64), np.zeros(nb, np.int64)
    k_sol, k_mov = np.empty(S.c.shape[0], np.int64), np.empty(S.m_r.shape[0], np.int64)
    for b in range(nb):
        k = room[b]
        x, y, z, far = X[b, 0], X[b, 1], X[b, 2], big[b] + skin
        lo, hi = first[b], (first[b + 1] if b + 1 < nb else E)
        top = S.box[k, 3]
        out = S.air[k] and y + far > top
        for e in range(lo, hi):
            wet[e] = 1.0
            if out:                                                         # out of the water: nothing holds it up there
                h = max(half[e], tall[e], .002)
                w = min(max((top - at[e, 1] + h) / (2 * h), 0.0), 1.0)
                wet[e] = w
                push[e, 1] -= mu[e] * G * (1 - w)
        box = S.box
        sides = (z + far > box[k, 5] or z - far < box[k, 4] or x - far < box[k, 0] or x + far > box[k, 1] or (not S.air[k] and y + far > top))
        h, sx, sz = _bed(x, z, k, S)
        bedded = S.bed[k, 1] > 0 or box[k, 2] > -INF
        rises = 0.0
        if S.bed[k, 1] > 0:                                                 # the highest the bed comes under this body: its cells' heights round it
            a, mx, mz = int(S.bed[k, 0]), int(S.bed[k, 1]), int(S.bed[k, 2])
            i0, i1 = int((x - far - S.bed[k, 3]) / S.bed[k, 5]), int((x + far - S.bed[k, 3]) / S.bed[k, 5]) + 1
            j0, j1 = int((z - far - S.bed[k, 4]) / S.bed[k, 6]), int((z + far - S.bed[k, 4]) / S.bed[k, 6]) + 1
            if (i1 - i0) * (j1 - j0) > 400:                                 # a very fine grid: asked piece by piece
                rises = INF
            else:
                for jj in range(max(j0, 0), min(j1, mz - 1) + 1):
                    for ii in range(max(i0, 0), min(i1, mx - 1) + 1):
                        rises = max(rises, S.h[a + jj * mx + ii] - h)
        low = bedded and y - far < max(h + rises, box[k, 2])
        ns = nm = 0
        for j in range(S.c.shape[0]):
            if S.room[j] == k:
                dx, dy, dz, g = x - S.c[j, 0], y - S.c[j, 1], z - S.c[j, 2], S.big[j] + far
                if dx * dx + dy * dy + dz * dz < g * g and _shape(x, y, z, j, S)[0] < far * 1.5:
                    k_sol[ns] = j
                    ns += 1
        for j in range(S.m_r.shape[0]):
            if S.m_room[j] == k and _stem(x, y, z, j, S)[0] < far:
                k_mov[nm] = j
                nm += 1
        if not (sides or low or ns or nm):
            continue
        for e in range(lo, hi):
            if half[e] <= 0:
                continue
            rad = half[e] + skin
            span = max(tall[e] - half[e], 0.0)
            for part_ in range(3 if span > 1e-4 else 1):
                off = 0.0 if part_ == 0 else (span if part_ == 1 else -span)
                px, py, pz = at[e, 0] + up[e, 0] * off, at[e, 1] + up[e, 1] * off, at[e, 2] + up[e, 2] * off
                for q in range(6 + ns + nm):
                    if q < 5:
                        if not sides:
                            continue
                        if q == 0:
                            d, ax, ay, az, kind = box[k, 5] - pz, 0.0, 0.0, -1.0, GLASS
                        elif q == 1:
                            d, ax, ay, az, kind = pz - box[k, 4], 0.0, 0.0, 1.0, BACK
                        elif q == 2:
                            d, ax, ay, az, kind = px - box[k, 0], 1.0, 0.0, 0.0, END
                        elif q == 3:
                            d, ax, ay, az, kind = box[k, 1] - px, -1.0, 0.0, 0.0, END
                        else:
                            if S.air[k]:
                                continue
                            d, ax, ay, az, kind = top - py, 0.0, -1.0, 0.0, SURFACE
                        index = -1
                    elif q == 5:
                        if not low:
                            continue
                        h, sx, sz = _bed(px, pz, k, S)
                        if box[k, 2] > h:
                            h, sx, sz = box[k, 2], 0.0, 0.0
                        s = 1 / math.sqrt(1 + sx * sx + sz * sz)
                        d, ax, ay, az, kind, index = (py - h) * s, -sx * s, s, -sz * s, BED, -1
                    elif q < 6 + ns:
                        index, kind = k_sol[q - 6], SOLID
                        d, ax, ay, az = _shape(px, py, pz, index, S)
                    else:
                        index, kind = k_mov[q - 6 - ns], STEM
                        d, ax, ay, az = _stem(px, py, pz, index, S)
                    # one that rests has hold of what is within a hair of it, too
                    if d < rad + (.003 if grip[b] > 0 and kind >= BED else 0.0) and n[b] < MOST:
                        m = n[b]
                        who[b, m], deep[b, m], sort[b, m], other[b, m] = e, rad - d, kind, index
                        where[b, m, 0], where[b, m, 1], where[b, m, 2] = px - ax * d, py - ay * d, pz - az * d
                        way[b, m, 0], way[b, m, 1], way[b, m, 2] = ax, ay, az
                        n[b] += 1
    # answered: a spring and a damper at each, worked out as they will be at the end of the step, so that a stiff one never throws the body back
    for b in range(nb):
        for q in range(9):
            now[b, q] = 0
        held = False
        for m in range(n[b]):
            e = who[b, m]
            rx, ry, rz = where[b, m, 0] - X[b, 0], where[b, m, 1] - X[b, 1], where[b, m, 2] - X[b, 2]
            vx = xi[b, 0] + xi[b, 4] * rz - xi[b, 5] * ry
            vy = xi[b, 1] + xi[b, 5] * rx - xi[b, 3] * rz
            vz = xi[b, 2] + xi[b, 3] * ry - xi[b, 4] * rx
            if sort[b, m] == STEM:
                j = other[b, m]
                vx, vy, vz = vx - S.m_v[j, 0], vy - S.m_v[j, 1], vz - S.m_v[j, 2]
            ax, ay, az = way[b, m, 0], way[b, m, 1], way[b, m, 2]
            leaving = vx * ax + vy * ay + vz * az
            share = _bears(b, R, inert, rx, ry, rz, ax, ay, az) / n[b]
            k_, c_ = share * stiff * stiff, 2 * share * stiff
            f = 0.0
            if deep[b, m] > 0:
                f = max((k_ * deep[b, m] - (c_ + k_ * dt) * leaving) / (1 + (c_ + k_ * dt) * dt / share), 0.0)
                now[b, sort[b, m]] = 1
                deepest[b] = max(deepest[b], deep[b, m])
            push[e, 0], push[e, 1], push[e, 2] = push[e, 0] + f * ax, push[e, 1] + f * ay, push[e, 2] + f * az
            if sort[b, m] >= BED and (f > 0 or grip[b] > 0):                # glass and the surface are smooth. The rest rubs: what lies there stays where it
                tx, ty, tz = vx - leaving * ax, vy - leaving * ay, vz - leaving * az                  # came to lie, until more than the friction pulls at it
                ox, oy, oz = X[b, 0] - anchor[b, 0], X[b, 1] - anchor[b, 1], X[b, 2] - anchor[b, 2]
                o = (ox * ax + oy * ay + oz * az)
                if sort[b, m] == STEM:                                      # (on what moves, only the sliding is resisted)
                    ox = oy = oz = o = 0.0
                size = max(math.sqrt(tx * tx + ty * ty + tz * tz), 1e-9)
                along = _bears(b, R, inert, rx, ry, rz, tx / size, ty / size, tz / size) / n[b] if size > 1e-6 else share       # (it weighs less against a turn)
                k_, c_ = along * STICK * STICK, 2 * along * STICK
                h = 1 / (1 + (c_ + k_ * dt) * dt / along)
                tx, ty, tz = (k_ * (ox - o * ax) + (c_ + k_ * dt) * tx) * h, (k_ * (oy - o * ay) + (c_ + k_ * dt) * ty) * h, (k_ * (oz - o * az) + (c_ + k_ * dt) * tz) * h
                size, most = math.sqrt(tx * tx + ty * ty + tz * tz), rub * f
                g = 1.0
                if grip[b] <= 0 and size > most:
                    g = most / size                                         # it slides
                else:
                    held = True
                push[e, 0], push[e, 1], push[e, 2] = push[e, 0] - g * tx, push[e, 1] - g * ty, push[e, 2] - g * tz
            if grip[b] > 0:                                                 # and does not let go by itself (a swell would lift it off)
                g = share * 10.0 * grip[b] * max(leaving, 0.0)
                push[e, 0] -= g * ax
                push[e, 1] -= g * ay
                push[e, 2] -= g * az
        if not held:
            anchor[b, 0], anchor[b, 1], anchor[b, 2] = X[b, 0], X[b, 1], X[b, 2]
    # skin on skin: each piece as an upright bar with a round edge; both feel the same push
    for a in range(nb):
        for b in range(a + 1, nb):
            if room[a] != room[b]:
                continue
            dx, dy, dz, far = X[a, 0] - X[b, 0], X[a, 1] - X[b, 1], X[a, 2] - X[b, 2], big[a] + big[b] + skin
            if dx * dx + dy * dy + dz * dz > far * far:
                continue
            found = 0
            for ea in range(first[a], first[a + 1] if a + 1 < nb else E):
                if half[ea] <= 0:
                    continue
                ha, ta = half[ea], max(tall[ea] - half[ea], 0.0)
                dx, dy, dz, far = at[ea, 0] - X[b, 0], at[ea, 1] - X[b, 1], at[ea, 2] - X[b, 2], big[b] + ha + ta + skin
                if dx * dx + dy * dy + dz * dz > far * far:
                    continue
                for eb in range(first[b], first[b + 1] if b + 1 < nb else E):
                    if half[eb] <= 0:
                        continue
                    hb, tb = half[eb], max(tall[eb] - half[eb], 0.0)
                    dx, dy, dz, far = at[ea, 0] - at[eb, 0], at[ea, 1] - at[eb, 1], at[ea, 2] - at[eb, 2], ha + hb + ta + tb + skin
                    if dx * dx + dy * dy + dz * dz > far * far:
                        continue
                    s, t = _apart(at[ea, 0], at[ea, 1], at[ea, 2], up[ea, 0], up[ea, 1], up[ea, 2], ta,
                                  at[eb, 0], at[eb, 1], at[eb, 2], up[eb, 0], up[eb, 1], up[eb, 2], tb)
                    dx, dy, dz = dx + s * up[ea, 0] - t * up[eb, 0], dy + s * up[ea, 1] - t * up[eb, 1], dz + s * up[ea, 2] - t * up[eb, 2]
                    d = math.sqrt(dx * dx + dy * dy + dz * dz)
                    past = ha + hb + skin - d
                    if past <= 0:
                        continue
                    if d < 1e-6:
                        dx, dy, dz, d = 0.0, 1.0, 0.0, 1.0
                    dx, dy, dz = dx / d, dy / d, dz / d
                    va, vb = 0.0, 0.0                                       # how fast each skin goes along the line between them
                    for q in range(3):
                        g = (dx, dy, dz)[q]
                        i, j = (q + 1) % 3, (q + 2) % 3
                        va += g * (xi[a, q] + xi[a, 3 + i] * (at[ea, j] - X[a, j]) - xi[a, 3 + j] * (at[ea, i] - X[a, i]))
                        vb += g * (xi[b, q] + xi[b, 3 + i] * (at[eb, j] - X[b, j]) - xi[b, 3 + j] * (at[eb, i] - X[b, i]))
                    share = 1 / (1 / _bears(a, R, inert, at[ea, 0] - X[a, 0], at[ea, 1] - X[a, 1], at[ea, 2] - X[a, 2], dx, dy, dz)
                                 + 1 / _bears(b, R, inert, at[eb, 0] - X[b, 0], at[eb, 1] - X[b, 1], at[eb, 2] - X[b, 2], dx, dy, dz))
                    k_, c_ = share * stiff * stiff, 2 * share * stiff
                    f = max((k_ * past - (c_ + k_ * dt) * (va - vb)) / (1 + (c_ + k_ * dt) * dt / share), 0.0) / (1 + found)
                    found += 1
                    push[ea, 0] += f * dx
                    push[ea, 1] += f * dy
                    push[ea, 2] += f * dz
                    push[eb, 0] -= f * dx
                    push[eb, 1] -= f * dy
                    push[eb, 2] -= f * dz
                    now[a, ANIMAL] = now[b, ANIMAL] = 1
                    deepest[a], deepest[b] = max(deepest[a], past), max(deepest[b], past)
    for b in range(nb):
        for q in range(9):
            if now[b, q]:
                if clear[b, q] > .25:
                    counts[b, q] += 1
                clear[b, q] = 0.0
            else:
                clear[b, q] += dt


@fast
def _thin(wet, base, now):
    for f in range(base.shape[0]):
        for e in range(wet.shape[0]):
            now[f, e] = base[f, e] * wet[e]


class Touch:
    """What a world's bodies meet. `pieces`: its swim.Pieces, sizes already written; `room` (B,); `half`, `tall` (E,): each piece's half thickness
    sideways (0: it touches nothing) and half height along its own up."""

    WATERS = ("mn", "mb", "kn", "kb", "kt", "ln", "lb", "sn", "sb", "qn")

    def __init__(self, pieces, room, half, tall, stiff=120.0, rub=0.5, skin=0.0):
        self.p = pieces
        b = int(pieces.owner.max()) + 1
        self.room = np.array(np.broadcast_to(np.asarray(room, np.int64), (b,)))
        self.half, self.tall = np.array(half, float), np.maximum(np.array(tall, float), half)
        self.stiff, self.rub, self.skin = float(stiff), float(rub), float(skin)
        # what each weighs against a push along its own axes, and against a turn about them, the water it carries included
        r, o = pieces.r, pieces.owner
        sum_ = lambda v: np.bincount(o, v, b)                                                   # noqa: E731
        self.inert = np.stack([sum_(pieces.mu + pieces.mn), sum_(pieces.mu + pieces.mb), sum_(pieces.mu),
                               sum_((pieces.mu + pieces.mb) * r[:, 2] ** 2 + pieces.mu * r[:, 1] ** 2 + .1 * pieces.iroll),
                               sum_((pieces.mu + pieces.mn) * r[:, 2] ** 2 + pieces.mu * r[:, 0] ** 2 + .1 * pieces.iroll),
                               sum_(pieces.mu * (r[:, 0] ** 2 + r[:, 1] ** 2) + pieces.iroll)], 1)
        # a ball round each body, a little wider than its shape is now: it bends
        self.big = 1.15 * np.array([np.max(np.linalg.norm(pieces.r[pieces.owner == i], axis=1) + self.tall[pieces.owner == i]) for i in range(b)])
        self.grip, self.anchor = np.zeros(b), np.zeros((b, 3))
        e = len(pieces.owner)
        self.push, self.wet = np.zeros((e, 3)), np.ones(e)
        self.now, self.clear, self.counts, self.deepest = np.zeros((b, 9), np.int8), np.full((b, 9), 9.0), np.zeros((b, 9), np.int64), np.zeros(b)
        self._base = None

    def press(self, swim, S: Set, dt: float) -> np.ndarray:
        p = self.p
        _press(dt, p.owner, p.first, self.room, swim.X, swim.R, swim.xi, p.r, p.b, p.mu, self.inert, self.half, self.tall, self.big, S, self.stiff,
               self.rub, self.skin, self.grip, self.anchor, self.push, self.wet, self.now, self.clear, self.counts, self.deepest)
        return self.push

    def thin(self):
        """What is out of the water has no hold on it: the pieces' sizes as the water feels them, by how wet each is. The sizes are those the
        pieces had at the first call: for a body that changes them as it moves, scale them there by `wet` instead."""
        if self._base is None:
            self._base = np.stack([getattr(self.p, f) for f in self.WATERS])
            self._thin = np.zeros_like(self._base)
            for f, row in zip(self.WATERS, self._thin):                     # the pieces now read these rows
                setattr(self.p, f, row)
        _thin(self.wet, self._base, self._thin)

    def report(self) -> dict:
        """How often steering was not enough: touches begun, by kind."""
        return {KINDS[q]: int(n) for q, n in enumerate(self.counts.sum(0)) if n}
