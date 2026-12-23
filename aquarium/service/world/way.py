"""A way through the water between rock and surface, for whoever crosses the picture: the drawn curve is tried first
(streams.py), and where the reef leaves no room for one, this looks for a way round.

    points, kept = yield from way(terrain, start, end, clear, top, front, via)      # or: now(way(...))

A* over a coarse grid, a fixed number of steps between two yields: about a millisecond of work, and the same for the same
question whatever the machine is doing. Then pulled straight and smoothed.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np

from aquarium.service.world.compiled import clip, fast, gap, part, rock

GRID = 0.25                                 # metres
PORTION = 600                               # nodes a yield
SPACING, PASSES = 0.2, 120                  # metres between the points of the answer; how often it is smoothed
DEPTHS = 4.0, 9.0                           # metres behind the glass where a way is best seen


def way(terrain, start, end, clear: float, top: float, front: float, via=None):
    """Yields while it works; its value is (points (n, 3), the least distance from rock that they keep), or None.

    ``start`` and ``end``: off stage. ``clear``: metres to keep from rock; if there is no such way, one with 0.8 or 0.6 of it is
    given, so ask for the ``kept`` it comes with. ``top``: the highest y of the centre, ``front``: its nearest z to the glass."""
    x, y, z = _axes(terrain, top, front)
    size = len(x), len(y), len(z)
    if not min(size):
        return None
    room = np.empty(size)
    for n in range(size[0]):                                # a slice at a time
        _room(x[n], y, z, terrain.arrays, room[n])
        if n % 6 == 5:
            yield
    stops = [np.asarray(p, float) for p in ([start, end] if via is None else [start, via, end])]
    for keep in (clear, 0.8 * clear, 0.6 * clear):
        cost = np.empty(size)
        for n in range(0, size[0], 30):
            _costs(room[n:n + 30], z, keep, cost[n:n + 30])
            yield
        at = [_nearest(cost, x, y, z, p) for p in stops]
        yield
        if min(at) < 0:
            continue
        legs = []
        for a, b in zip(at, at[1:]):
            far, back = np.full(cost.size, np.inf), np.full(cost.size, -1)
            heap, n = (np.empty(8 * cost.size), np.empty(8 * cost.size, np.int64)), np.ones(1, np.int64)
            far[a], heap[0][0], heap[1][0] = 0.0, 0.0, a
            while not (found := _search(cost, a, b, far, back, *heap, n, PORTION)):
                yield
            if found < 0:
                break
            nodes = [b]
            while nodes[-1] != a:
                nodes.append(back[nodes[-1]])
            i, j, k = np.unravel_index(nodes[::-1], size)
            legs.append(_straight(np.c_[x[i], y[j], z[k]], terrain.arrays, keep, top, front))
            yield
        else:
            fixed = [0]
            for leg in legs:
                fixed.append(fixed[-1] + len(leg) - 1)
            points = np.vstack([legs[0], *[leg[1:] for leg in legs[1:]]])
            points[0], points[-1] = _inside(stops[0], top, front), _inside(stops[-1], top, front)
            hold = np.zeros(len(points), bool)
            hold[fixed] = True
            for _ in range(PASSES // 10):
                kept = _smooth(points, hold, terrain.arrays, keep, top, front, 10)
                yield
            if kept > 0.85 * keep:
                return points, float(kept)
        yield
    return None


def now(work):
    """The value of ``way`` at once, for whoever can wait."""
    while True:
        try:
            next(work)
        except StopIteration as done:
            return done.value


def ready() -> None:
    """Has all of it compiled, on a puddle: call it once while the world is being built, or the first search waits a minute."""
    size = 9, 5, 9
    d = np.ones(size, np.float32)
    field = np.stack([d, 0 * d, d, 0 * d], -1).reshape(-1, 4)
    puddle = SimpleNamespace(arrays=(field, d.reshape(-1), np.array([-2.0, 0.0, -4.0]), 0.5, size, -0.5))
    assert now(way(puddle, [-1.5, 1, -2], [1.5, 1, -2], 0.3, 1.5, -0.5))


def _axes(terrain, top, front):
    _, _, (x0, y0, z0), cell, size, sand = terrain.arrays
    return (np.arange(x0, x0 + cell * (size[0] - 1) + 1e-9, GRID), np.arange(sand + GRID, top + 1e-9, GRID),
            np.arange(z0, min(front, z0 + cell * (size[2] - 1)) + 1e-9, GRID))


def _inside(p, top, front):
    return np.array([p[0], min(p[1], top), min(p[2], front)])


@fast
def _room(x, y, z, reef, out):
    for j in range(len(y)):
        for k in range(len(z)):
            out[j, k] = gap(x, y[j], z[k], reef)


@fast
def _costs(room, z, keep, out):
    """What a metre costs at each node: more close to rock, and more too near the glass or too far away."""
    for k in range(len(z)):
        depth = -z[k]
        off = 1 + 0.2 * max(DEPTHS[0] - depth, 0.0) + 0.3 * max(depth - DEPTHS[1], 0.0)
        for i in range(room.shape[0]):
            for j in range(room.shape[1]):
                d = room[i, j, k]
                out[i, j, k] = np.inf if d < keep else off + 0.8 * clip(1 - (d - keep) / 0.4, 0.0, 1.0)


@fast
def _nearest(cost, x, y, z, p):
    """The free node nearest to p, or -1 if there is none within a metre and a half (level; the height is free)."""
    best, at, (_, ny, nz) = 1.5 ** 2, -1, cost.shape
    for i in range(len(x)):
        for j in range(ny):
            for k in range(nz):
                d = (x[i] - clip(p[0], x[0], x[-1])) ** 2 + 0.25 * (y[j] - p[1]) ** 2 + (z[k] - p[2]) ** 2
                if d < best and cost[i, j, k] < np.inf:
                    best, at = d, (i * ny + j) * nz + k
    return at


@part
def _push(f, node, n, value, what):
    i = n[0]
    n[0] += 1
    while i > 0 and f[(i - 1) // 2] > value:
        f[i], node[i] = f[(i - 1) // 2], node[(i - 1) // 2]
        i = (i - 1) // 2
    f[i], node[i] = value, what


@part
def _pop(f, node, n):
    first = node[0]
    n[0] -= 1
    last, value, what, i = n[0], f[n[0]], node[n[0]], 0
    while 2 * i + 1 < last:
        c = 2 * i + 1
        if c + 1 < last and f[c + 1] < f[c]:
            c += 1
        if f[c] >= value:
            break
        f[i], node[i] = f[c], node[c]
        i = c
    f[i], node[i] = value, what
    return first


@fast
def _search(cost, start, goal, far, back, f, node, n, portion):
    """1: ``goal`` is reached, -1: there is no way, 0: not done. ``far``: the cost so far; closed nodes have it negative."""
    nx, ny, nz = cost.shape
    gi, gj, gk = goal // (ny * nz), goal // nz % ny, goal % nz
    flat = cost.reshape(-1)
    for _ in range(portion):
        if n[0] == 0:
            return -1
        a = _pop(f, node, n)
        if a == goal:
            return 1
        if far[a] < 0 or (far[a] == 0 and a != start):
            continue
        g = far[a]
        far[a] = -g if g > 0 else -1e-12
        i, j, k = a // (ny * nz), a // nz % ny, a % nz
        for di in range(-1, 2):
            for dj in range(-1, 2):
                for dk in range(-1, 2):
                    p, q, r = i + di, j + dj, k + dk
                    if (di == 0 and dj == 0 and dk == 0) or p < 0 or q < 0 or r < 0 or p >= nx or q >= ny or r >= nz:
                        continue
                    b = (p * ny + q) * nz + r
                    if flat[b] == np.inf or far[b] < 0:
                        continue
                    # up and down cost more than along: nobody weaves over the coral if there is a way beside it
                    new = g + 0.5 * (flat[a] + flat[b]) * GRID * math.sqrt(di * di + 2 * dj * dj + dk * dk)
                    if new < far[b]:
                        far[b], back[b] = new, a
                        left = GRID * math.sqrt((p - gi) ** 2 + (q - gj) ** 2 + (r - gk) ** 2)
                        if n[0] < len(f):
                            _push(f, node, n, new + left, b)
    return 0


@part
def _open(a, b, reef, keep):
    """The straight way from a to b keeps its distance."""
    steps = int(math.sqrt(((b - a) ** 2).sum()) / 0.1) + 1
    for s in range(steps + 1):
        p = a + (b - a) * (s / steps)
        if gap(p[0], p[1], p[2], reef) < keep:
            return False
    return True


@fast
def _straight(p, reef, keep, top, front):
    """Nodes to a string pulled tight round the corners, with a point every SPACING."""
    corners, i = [0], 0
    while i < len(p) - 1:
        j = min(i + 24, len(p) - 1)                         # six metres at most: it is to stay in the depth it was given
        while j > i + 1 and not _open(p[i], p[j], reef, keep):
            j -= 1
        corners.append(j)
        i = j
    out = [p[0].copy()]
    for c in range(len(corners) - 1):
        a, b = p[corners[c]], p[corners[c + 1]]
        steps = max(int(round(math.sqrt(((b - a) ** 2).sum()) / SPACING)), 1)
        for s in range(1, steps + 1):
            out.append(a + (b - a) * (s / steps))
    q = np.empty((len(out), 3))
    for n in range(len(out)):
        q[n] = out[n]
    return q


@fast
def _smooth(p, hold, reef, keep, top, front, passes):
    """Rounds the corners in place, off the rock again after every pass; the least distance from rock along it."""
    was = p.copy()
    for _ in range(passes):
        was[:] = p
        for n in range(1, len(p) - 1):
            if hold[n]:
                continue
            for c in range(3):
                p[n, c] = 0.25 * was[n - 1, c] + 0.5 * was[n, c] + 0.25 * was[n + 1, c]
            d, ox, oy, oz = rock(p[n, 0], p[n, 1], p[n, 2], reef)
            out = clip(1.03 * keep - d, 0.0, 0.05)
            p[n, 0], p[n, 1], p[n, 2] = p[n, 0] + out * ox, min(p[n, 1] + out * oy, top), min(p[n, 2] + out * oz, front)
    least = np.inf
    for n in range(len(p) - 1):
        for half in (0.0, 0.5):
            q = p[n] + half * (p[n + 1] - p[n])
            least = min(least, gap(q[0], q[1], q[2], reef))
    return least
