"""The loops that run hundreds of times a tick, compiled (numba): one animal or one point at a time, in plain arithmetic.

numba compiles a function the first time it is called and keeps the result in ``__pycache__/compiled-*``; after a change to one
of SOURCES, or on a new machine, the first start of the world waits half a minute for that. Do it before a restart instead:
``python -m aquarium.service.world.compiled``.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numba

HERE = Path(__file__).resolve().parent
SOURCES = "compiled.py", "body.py", "animals.py", "kicks.py", "terrain.py", "company.py", "shoal_core.py"
# numba looks only at the file a function is in, not at what it calls or the constants it took from elsewhere: a folder for
# every state of all of them, or it would go on running the old ones
numba.config.CACHE_DIR = str(HERE / "__pycache__" / (
    "compiled-" + hashlib.sha1(b"".join((HERE / f).read_bytes() for f in SOURCES if (HERE / f).is_file())).hexdigest()[:12]))

fast = numba.njit(cache=True, error_model="numpy")
part = numba.njit(error_model="numpy")                  # a piece of a loop: compiled into whatever calls it


@part
def ease(dt, tau):
    """The share of the way to go in dt for a first-order lag of tau."""
    return 1 - math.exp(-dt / tau)


@part
def clip(x, lo, hi):
    return min(max(x, lo), hi)


@part
def smooth(a, b, x):
    q = clip((x - a) / (b - a), 0.0, 1.0)
    return q * q * (3 - 2 * q)


@part
def wrap(x):
    return (x + math.pi) % (2 * math.pi) - math.pi


@part
def heading(yaw, pitch):
    c = math.cos(pitch)
    return math.sin(yaw) * c, math.sin(pitch), -math.cos(yaw) * c


# ------------------------------------------------------------------ the rock (``reef``: Terrain.arrays)
@part
def _corner(x, y, z, origin, cell, shape):
    """(where the lowest of the eight corners round a point is in the field, the point's place in that cell, beyond the grid)."""
    qx, qy, qz = (x - origin[0]) / cell, (y - origin[1]) / cell, (z - origin[2]) / cell
    i = min(max(int(max(qx, 0.0)), 0), shape[0] - 2)
    j = min(max(int(max(qy, 0.0)), 0), shape[1] - 2)
    k = min(max(int(max(qz, 0.0)), 0), shape[2] - 2)
    out = not (0 <= qx <= shape[0] - 1 and 0 <= qy <= shape[1] - 1 and 0 <= qz <= shape[2] - 1)
    return (i * shape[1] + j) * shape[2] + k, qx - i, qy - j, qz - k, out


@part
def rock(x, y, z, reef):
    """(metres to rock, the way out of it) at one point; beyond the grid, open water over sand."""
    field, _, origin, cell, shape, sand = reef
    at, fx, fy, fz, out = _corner(x, y, z, origin, cell, shape)
    if out:
        return y - sand, 0.0, 1.0, 0.0
    d = nx = ny = nz = 0.0
    for a in (0, 1):
        wa = fx if a else 1 - fx
        for b in (0, 1):
            wb = wa * (fy if b else 1 - fy)
            for c in (0, 1):
                w = wb * (fz if c else 1 - fz)
                m = at + (a * shape[1] + b) * shape[2] + c
                d += w * field[m, 0]
                nx += w * field[m, 1]
                ny += w * field[m, 2]
                nz += w * field[m, 3]
    s = 1 / (math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6)
    return d, nx * s, ny * s, nz * s


@part
def gap(x, y, z, reef):
    """``rock`` without the way out of it."""
    _, dist, origin, cell, shape, sand = reef
    at, fx, fy, fz, out = _corner(x, y, z, origin, cell, shape)
    if out:
        return y - sand
    d = 0.0
    for a in (0, 1):
        wa = fx if a else 1 - fx
        for b in (0, 1):
            m = at + (a * shape[1] + b) * shape[2]
            d += wa * (fy if b else 1 - fy) * ((1 - fz) * dist[m] + fz * dist[m + 1])
    return d


@fast
def sample(p, reef, d, n):
    for i in range(len(p)):
        d[i], n[i, 0], n[i, 1], n[i, 2] = rock(p[i, 0], p[i, 1], p[i, 2], reef)


@fast
def distance(p, reef, d):
    for i in range(len(p)):
        d[i] = gap(p[i, 0], p[i, 1], p[i, 2], reef)


if __name__ == "__main__":
    from aquarium.service import config
    from aquarium.service.world.sim import World
    World(config.built_scene(), 1).step()                   # the reef as the service has it (the stand-in without one); it calls all of them
