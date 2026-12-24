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
import numpy as np

from aquarium.service import protocol as P

HERE = Path(__file__).resolve().parent
SOURCES = "compiled.py", "body.py", "animals.py", "kicks.py", "terrain.py"         # company, shoal_core, way: nobody calls into them
# numba looks only at the file a function is in, not at what it calls or the constants it took from elsewhere: a folder for
# every state of all of them, or it would go on running the old ones
numba.config.CACHE_DIR = str(HERE / "__pycache__" / (
    "compiled-" + hashlib.sha1(b"".join((HERE / f).read_bytes() for f in SOURCES if (HERE / f).is_file())).hexdigest()[:12]))

LOOPS = []                                              # all that is compiled by itself: what the run at the foot has to reach


def fast(f):
    LOOPS.append(numba.njit(cache=True, error_model="numpy")(f))
    return LOOPS[-1]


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


# ------------------------------------------------------------------ what is sent
def records(a) -> np.ndarray:
    """protocol.records of all the ``a``nimals: nothing is worked out for those that are not there."""
    rec = np.zeros(a.n, P.REC)
    flags = np.where(a.active, 0, P.HIDDEN) | np.where(a.teleported, P.TELEPORT, 0)
    _records(a.active, a.pos, a.yaw, a.pitch, a.roll, a.phase, a.pect, a.amp, a.pamp, a.bend, a.bends.K, flags, P.FULL_K,
             rec.view("<f4").reshape(-1, 8), rec.view("<i2").reshape(-1, 16), rec.view("<u2").reshape(-1, 16),
             rec.view("u1").reshape(-1, 32), rec.view("i1").reshape(-1, 32))
    return rec


@fast
def _records(active, pos, yaw, pitch, roll, phase, pect, amp, pamp, bend, K, flags, full_k, f4, i2, u2, u1, i1):
    """The fields by where they are in protocol.REC: p at 0, q 12, phase 20, pect 22, amp 24, pamp 25, bend 26, flags 27, k 28."""
    for i in range(len(yaw)):
        u1[i, 27] = flags[i]
        if not active[i]:
            i2[i, 9] = 32767
            continue
        f4[i, 0], f4[i, 1], f4[i, 2] = -100 * pos[i, 2], 100 * pos[i, 0], 100 * pos[i, 1]
        sp, cp, sy, cy = math.sin(pitch[i] / 2), math.cos(pitch[i] / 2), math.sin(yaw[i] / 2), math.cos(yaw[i] / 2)
        sr, cr = math.sin(roll[i] / 2), math.cos(roll[i] / 2)
        i2[i, 6] = round((cr * sp * sy - sr * cp * cy) * 32767)
        i2[i, 7] = round((-cr * sp * cy - sr * cp * sy) * 32767)
        i2[i, 8] = round((cr * cp * sy - sr * sp * cy) * 32767)
        i2[i, 9] = round((cr * cp * cy + sr * sp * sy) * 32767)
        u2[i, 10], u2[i, 11] = int(phase[i] % 1.0 * 65536) & 0xFFFF, int(pect[i] % 1.0 * 65536) & 0xFFFF
        u1[i, 24], u1[i, 25] = round(clip(amp[i], 0.0, 1.0) * 255), round(clip(pamp[i], 0.0, 1.0) * 255)
        i1[i, 26] = round(clip(bend[i], -1.0, 1.0) * 127)
        for c in range(3):
            i1[i, 28 + c] = round(clip(K[i, c] / full_k, -1.0, 1.0) * 127)


if __name__ == "__main__":
    from aquarium.service import config
    from aquarium.service.world.compiled import LOOPS as loops      # the ones the world uses, not this run's own
    from aquarium.service.world.sim import World
    w = World(config.built_scene(), 1)                      # the reef as the service has it (the stand-in without one)
    w.message(0, 0.0)
    # some loops wait for somebody on a way or in company: a tank with visitors in it, until all have been called. One left out
    # would be compiled in the running tank, which stands still for seconds
    for n in range(3600):
        if n % 600 == 0:
            w.event(("trevally", "shark", "eagle_ray")[n // 600 % 3])
        w.step()
        if all(f.signatures for f in loops):
            break
    print("not reached:", ", ".join(f.__name__ for f in loops if not f.signatures) or "none", f"({n + 1} steps)")
