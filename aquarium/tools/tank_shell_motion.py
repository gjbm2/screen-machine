"""The inside of a tank through its front glass, moving, on the processor: the underside of the surface as a shivering mirror of what is in the
tank, the line where it meets the glass along the picture's top edge, the end panes as mirrors, the lamps' light rippling on the bed and the
back wall and standing in the water as shafts; and the terrarium's pool seen from above with a dripper's rings. One small ripple field for
each enclosure drives all of it (aquarium/service/world/tank_shell.py, Ripple). The picture is the front glass, corner to corner.

    RUN="aquarium/tools/builder_cpu.sh python -m aquarium.tools.tank_shell_motion"
    $RUN still --which tank --size 640x360 --ss 1 --t 1.0            # one quick look, both TVs side by side, and each part's share of the picture
    $RUN sheet --which tank --tag _r1                                 # a round's sheet: the film's frames over ours, laid out alike
    $RUN film --which tank --seconds 15                               # <workspace>/renders/tank_shell/motion_tank.mp4, 1920 x 540, 30 a second
    $RUN film --which terrarium --seconds 15

A small ray tracer, not the engine: light bends at the glass and the water (Snell, 1.333), the end panes and the underside of the surface are
the mirrors they are, the rest is grey with the lamps' light by the same sums as the shaders (tank_shell.hlsl). What stands still is traced
once; for each frame only the rays that meet the surface are followed again, the lamps' net is read anew, and the line at the glass is drawn.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
from pathlib import Path

import numpy as np
from numba import njit

from aquarium.service.world import tank_shell as TS

N = TS.N_WATER
GLOW, ROOM, FRONT = 0.055, 0.02, 0.8       # the water's own light for one open bar of power 1; the room's; how much of a lamp's light the front glass throws back
SOFT = 0.60                                # how much of a spot's cone is its soft edge; a wide bar's is a fifth (``soft``)
CARD = 0.30                                # a white card a metre under a lamp of power 1
GRAIN = 0.0045                             # the bed's grains, m
END, BACK, SURFACE, BED, THINGS, LINE, SEAM, WALL = range(8)
NAMES = ["end walls", "back wall", "the water's surface", "bed", "things inside", "waterline", "corners", "walls above the water"]
NET = (133, 7, 49)                         # the table of the lamps' net over the tank: x, height, z


# ---------------------------------------------------------------- what stands inside, for a picture of the shell alone

def standins(s: TS.Shell) -> list[tuple]:
    """A few grey solids: ("box" | "ball", middle, half sizes, how light). They feed the mirrors and catch the light; they are nobody's layout."""
    D, b = s.depth, lambda z: float(TS.bed(s, z))
    if s.air:                                                            # a bank at the back, a log and a post through the waterline, a stone in the pool
        w = s.level
        return [("ball", (-0.42, w - 0.12, -D + 0.10), (0.52, 0.24, 0.16), 0.40), ("ball", (0.60, w - 0.10, -D + 0.10), (0.34, 0.19, 0.16), 0.40),
                ("box", (-0.30, w - 0.015, -0.34), (0.26, 0.045, 0.05), 0.34), ("box", (0.50, 0.40, -0.45), (0.028, 0.40, 0.028), 0.42),
                ("ball", (-0.05, b(-0.2) + 0.03, -0.20), (0.10, 0.06, 0.07), 0.5), ("ball", (0.33, w - 0.02, -0.52), (0.09, 0.07, 0.07), 0.5)]
    return [("ball", (-0.47, b(-0.36) + 0.13, -0.37), (0.21, 0.19, 0.13), 0.46), ("ball", (-0.24, b(-0.26) + 0.045, -0.26), (0.11, 0.075, 0.085), 0.5),
            ("ball", (-0.62, b(-0.17) + 0.03, -0.17), (0.07, 0.05, 0.055), 0.5),
            ("box", (0.50, b(-0.38) + 0.10, -0.38), (0.13, 0.12, 0.09), 0.42), ("box", (0.30, 0.43, -0.42), (0.013, 0.44, 0.013), 0.36),
            ("ball", (0.69, 0.60, -0.30), (0.045, 0.026, 0.014), 0.62), ("ball", (0.02, 0.80, -0.36), (0.045, 0.026, 0.014), 0.62),
            ("ball", (-0.08, 0.54, -0.22), (0.045, 0.026, 0.014), 0.62)]


# ---------------------------------------------------------------- the compiled part. P: the shell's numbers; L: its lamps; O: the solids
# P: 0 half width, 1 depth, 2 level, 3 wall top, 4 bed at the glass, 5 bed's slope, 6..8 loss, 9..11 veil, 12 ends' kind left, 13 right,
#    14 back's kind (0 glass, 1 painted, 2 black, 3 lit), 15..17 paint, 18 seam's width, 19 its lightness, 20 the lamps' light on the water together (TS.flux), 21 has air, 22 their light in the air
# L: 0 x, 1 height above the water, 2 z, 3 power, 4 half its length, 5 sine of its cone, 6 makes a net, 7..9 colour
# O: 0 kind (0 box, 1 ball), 1..3 middle, 4..6 half sizes, 7 lightness

FAST = dict(cache=True, fastmath=True, nogil=True)


@njit(**FAST)
def _slope(x, z, t, Wv, tilt, dr):
    """(height, slope x, slope z) of the surface."""
    h = gx = gz = 0.0
    for i in range(Wv.shape[0]):
        p = Wv[i, 0] * x + Wv[i, 1] * z - Wv[i, 3] * t + Wv[i, 4]
        a, sn = Wv[i, 2], math.sin(p)
        h += a * math.cos(p)
        gx -= a * Wv[i, 0] * sn
        gz -= a * Wv[i, 1] * sn
    e = 1.0 + tilt * x
    gx, gz, h = e * gx + tilt * h, e * gz, e * h
    for j in range(dr.shape[0]):
        age = dr[j, 2]
        for m in range(2):
            ex, ez, k = x - dr[j, 0], z - (dr[j, 1] if m == 0 else -dr[j, 1]), 1.0 if m == 0 else 0.6
            r = math.sqrt(ex * ex + ez * ez)
            far = TS.RING_SPEED * age
            wide = 0.022 + 0.20 * far
            u = (r - far) / wide
            if abs(u) > 4.0:
                continue
            a = TS.DROP_HEIGHT * math.exp(-age / TS.RING_LIFE - u * u) * min(age / 0.08, 1.0) * math.sqrt(0.10 / (r + 0.10))
            ph = TS.RING_K * (r - TS.RING_PHASE * age)
            hh = a * math.cos(ph)
            dh = a * (-TS.RING_K * math.sin(ph) - 2.0 * u / wide * math.cos(ph)) - 0.5 * hh / (r + 0.10)
            r = max(r, 1e-4)
            h += k * hh
            gx += k * dh * ex / r
            gz += k * dh * ez / r
    return h, gx, gz


@njit(**FAST)
def _hash(i, j, k):
    n = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791)
    n = (n ^ (n >> 13)) * 1274126177
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


@njit(**FAST)
def _noise(x, y, z):
    i, j, k = math.floor(x), math.floor(y), math.floor(z)
    a, b, c = x - i, y - j, z - k
    a, b, c = a * a * (3 - 2 * a), b * b * (3 - 2 * b), c * c * (3 - 2 * c)
    i, j, k = int(i), int(j), int(k)
    v = 0.0
    for q in range(8):
        dx, dy, dz = q & 1, (q >> 1) & 1, q >> 2
        v += (a if dx else 1 - a) * (b if dy else 1 - b) * (c if dz else 1 - c) * _hash(i + dx, j + dy, k + dz)
    return v


@njit(**FAST)
def _things(ox, oy, oz, dx, dy, dz, far, O):
    """(distance, which, normal) of the first solid nearer than ``far``."""
    best, w, nx, ny, nz = far, -1, 0.0, 0.0, 0.0
    for i in range(O.shape[0]):
        ax, ay, az = ox - O[i, 1], oy - O[i, 2], oz - O[i, 3]
        rx, ry, rz = O[i, 4], O[i, 5], O[i, 6]
        if O[i, 0] > 0.5:
            px, py, pz, qx, qy, qz = ax / rx, ay / ry, az / rz, dx / rx, dy / ry, dz / rz
            a, b, c = qx * qx + qy * qy + qz * qz, px * qx + py * qy + pz * qz, px * px + py * py + pz * pz - 1.0
            q = b * b - a * c
            if q <= 0.0 or c < 0.0:
                continue
            t = (-b - math.sqrt(q)) / a
            if 1e-6 < t < best:
                best, w = t, i
                nx, ny, nz = (ax + t * dx) / (rx * rx), (ay + t * dy) / (ry * ry), (az + t * dz) / (rz * rz)
                l = math.sqrt(nx * nx + ny * ny + nz * nz)
                nx, ny, nz = nx / l, ny / l, nz / l
        else:
            ix, iy, iz = 1.0 / dx, 1.0 / dy, 1.0 / dz
            t1x, t1y, t1z = -ax * ix - rx * abs(ix), -ay * iy - ry * abs(iy), -az * iz - rz * abs(iz)
            t2 = min(-ax * ix + rx * abs(ix), -ay * iy + ry * abs(iy), -az * iz + rz * abs(iz))
            t = max(t1x, t1y, t1z)
            if t < t2 and 1e-6 < t < best:
                best, w, nx, ny, nz = t, i, 0.0, 0.0, 0.0
                if t == t1x:
                    nx = -1.0 if dx > 0 else 1.0
                elif t == t1y:
                    ny = -1.0 if dy > 0 else 1.0
                else:
                    nz = -1.0 if dz > 0 else 1.0
    return best, w, nx, ny, nz


@njit(**FAST)
def soft(c):
    """How much of a lamp's cone is its soft edge, by the sine of the cone: a spot's beam fades from its middle out, an open bar's goes nearly to its edge."""
    return SOFT - (SOFT - 0.2) * min(max((c - 0.8) / 0.2, 0.0), 1.0)


@njit(**FAST)
def lamp_light(px, py, pz, nx, ny, nz, wet, j, mirrored, L, O, level, points, shadows):
    """Lamp j's light on a point facing n : a row of points that shine mostly down inside a cone.
    Seen from under the water a lamp stands 1.333 times as high and is 1.777 times as strong, and no light runs flatter than 48.6 degrees."""
    s = 0.0
    points = points if L[j, 4] > 0.05 else 1
    y = level + L[j, 1] * (N if wet else 1.0)
    z = -L[j, 2] if mirrored else L[j, 2]
    for i in range(points):
        lx = L[j, 0] + L[j, 4] * ((2 * i + 1) / points - 1.0) - px
        ly, lz = y - py, z - pz
        r2 = lx * lx + ly * ly + lz * lz
        r = math.sqrt(r2)
        lx, ly, lz = lx / r, ly / r, lz / r
        if ly <= 0.0:
            continue
        f = nx * lx + ny * ly + nz * lz
        if f <= 0.0:
            continue
        sn = math.sqrt(max(1.0 - ly * ly, 0.0)) * (N if wet else 1.0) / L[j, 5]
        if sn >= 1.0:
            continue
        c = min(max((1.0 - sn) / soft(L[j, 5]), 0.0), 1.0)
        f *= (0.9 * ly + 0.1) * c * c * (3.0 - 2.0 * c)
        if shadows and _things(px + nx * 3e-4, py + ny * 3e-4, pz + nz * 3e-4, lx, ly + 1e-12, lz + 1e-12, r, O)[1] >= 0:
            continue
        s += f / max(r2, 0.02)
    return s * L[j, 3] * CARD * (N * N if wet else 1.0) / points


@njit(**FAST)
def passing(px, py, pz, j, L, level):
    """Lamp j's light that passes a point under water (on a white card held up to it), for the haze and its shafts. A long lamp is summed along
    its length by the formula for a line, so that a bar gives one even sheet of light; its cone and its slant are those of its nearest point."""
    a = L[j, 4]
    ly, lz = level + L[j, 1] * N - py, L[j, 2] - pz
    lx = min(max(px - L[j, 0], -a), a) + L[j, 0] - px
    h2, r2 = ly * ly + lz * lz, lx * lx + ly * ly + lz * lz
    up = ly / math.sqrt(r2)
    sn = math.sqrt(max(1.0 - up * up, 0.0)) * N / L[j, 5]
    if up <= 0.0 or sn >= 1.0:
        return 0.0
    c = min((1.0 - sn) / soft(L[j, 5]), 1.0)
    if a > 0.02:
        h = math.sqrt(h2)
        e = (math.atan((L[j, 0] + a - px) / h) - math.atan((L[j, 0] - a - px) / h)) / (2.0 * a * h)
    else:
        e = 1.0 / r2
    return min(e, 50.0) * (0.9 * up + 0.1) * c * c * (3.0 - 2.0 * c) * L[j, 3] * CARD * N * N


@njit(**FAST)
def _read(net, j, x, y, z, P):
    """A lamp's net at a true place under water, from this frame's tables: 2j the lamp's own, 2j + 1 its light off the front glass."""
    a = min(max((x + P[0]) / (2 * P[0]), 0.0), 0.99999) * (NET[0] - 1)
    b = min(max(y / P[2], 0.0), 0.99999) * (NET[1] - 1)
    c = min(max((z + P[1]) / P[1], 0.0), 0.99999) * (NET[2] - 1)
    i, k, m = int(a), int(b), int(c)
    a, b, c = a - i, b - k, c - m
    v = 0.0
    for q in range(8):
        dx, dy, dz = q & 1, (q >> 1) & 1, q >> 2
        v += (a if dx else 1 - a) * (b if dy else 1 - b) * (c if dz else 1 - c) * net[j, i + dx, k + dy, m + dz]
    return v


@njit(**FAST)
def _shade(px, py, pz, nx, ny, nz, ar, ag, ab, wet, T, col, keep, P, L, O, net, live, points):
    """The light a point throws back, onto col. A net's lamp is kept apart in ``keep`` (the standing rays: read anew each frame) or read now."""
    level = P[2]
    if wet:
        amb = ROOM + GLOW * P[20] * (1.0 - 0.35 * ny)
        er = eg = eb = amb
    else:
        a = 0.16 * P[22]                                                  # painted walls throw the lamps' light about the air inside
        er, eg, eb = ROOM + a * P[15], ROOM + a * P[16], ROOM + a * P[17]
    for j in range(L.shape[0]):
        d = lamp_light(px, py, pz, nx, ny, nz, wet, j, False, L, O, level, points, True)
        m = FRONT * lamp_light(px, py, pz, nx, ny, nz, wet, j, True, L, O, level, points, False) if wet else 0.0
        if wet and L[j, 6] > 0.5:
            if live:
                d, m = d * _read(net, 2 * j, px, py, pz, P), m * _read(net, 2 * j + 1, px, py, pz, P)
            else:
                keep[2 * j] += d
                keep[2 * j + 1] += m
                continue
        er, eg, eb = er + (d + m) * L[j, 7], eg + (d + m) * L[j, 8], eb + (d + m) * L[j, 9]
    if not wet and P[21] > 0.5:                                           # the lit pool, as a dim lamp shining up
        up = max(-ny, 0.0) * 0.12 * P[20] + (1.0 - abs(ny)) * 0.04 * P[20]
        up *= math.exp(-max(py - level, 0.0) / 0.35)
        er, eg, eb = er + up, eg + up, eb + up
    col[0] += T[0] * ar * er
    col[1] += T[1] * ag * eg
    col[2] += T[2] * ab * eb


@njit(**FAST)
def _haze(ox, oy, oz, dx, dy, dz, far, T, col, P, L, O, steps):
    """What the water between here and there throws into the line of sight, and what it takes: onto col, off T."""
    ds = far / steps
    for i in range(steps):
        q = (i + 0.5) * ds
        x, y, z = ox + dx * q, oy + dy * q, oz + dz * q
        r = g = b = GLOW * P[20]
        for j in range(L.shape[0]):
            e = passing(x, y, z, j, L, P[2])
            if e > 0.0:                                                       # a shaft is cut by what stands in it
                lx = min(max(x - L[j, 0], -L[j, 4]), L[j, 4]) + L[j, 0] - x + 1e-12
                ly, lz = P[2] + L[j, 1] * N - y, L[j, 2] - z + 1e-12
                l = math.sqrt(lx * lx + ly * ly + lz * lz)
                if _things(x, y, z, lx / l, ly / l, lz / l, l, O)[1] >= 0:
                    e *= 0.35 if L[j, 4] > 0.1 else 0.0
            r, g, b = r + e * L[j, 7], g + e * L[j, 8], b + e * L[j, 9]
        col[0] += T[0] * math.exp(-P[6] * q) * P[9] * r * ds
        col[1] += T[1] * math.exp(-P[7] * q) * P[10] * g * ds
        col[2] += T[2] * math.exp(-P[8] * q) * P[11] * b * ds
    T[0] *= math.exp(-P[6] * far)
    T[1] *= math.exp(-P[7] * far)
    T[2] *= math.exp(-P[8] * far)


@njit(**FAST)
def _go(o, d, wet, T, col, keep, end, P, L, O, Wv, tilt, dr, net, t, live, points, steps):
    """Follow one ray from the glass inwards. Standing (live False): it stops at the surface and says so (its place, line and share are left in
    o, d, T); where it ends, ``end`` gets the place, the colour and whether a net falls there. Live: the surface leans as it does at t.
    Gives back (what it first met, 1 when it waits at the surface, and the share, place, line of a second ray split off at the surface)."""
    W, D, level = P[0], P[1], P[2]
    first, waits, split = -1, 0, 0.0
    sx = sy = sz = sdx = sdy = sdz = 0.0
    swet = False
    for bounce in range(7):
        for k in range(3):
            if abs(d[k]) < 1e-9:
                d[k] = 1e-9
        # the box itself
        far, what = 1e9, -1
        e = ((W if d[0] > 0 else -W) - o[0]) / d[0]
        if 0 <= e < far:
            far, what = e, 0
        e = (-D - o[2]) / d[2]
        if d[2] < 0 and e < far:
            far, what = e, 1
        if d[2] > 0:
            e = -o[2] / d[2]
            if e < far:
                far, what = e, 2
        up = level if wet else P[3]
        if d[1] > 0:
            e = (up - o[1]) / d[1]
            if e < far:
                far, what = e, 3
        elif not wet:
            e = (level - o[1]) / d[1]
            if 0 <= e < far:
                far, what = e, 3
        if wet:
            q = d[1] + P[5] * d[2]                                            # the bed's top: y = bed at the glass - slope * z
            if q < 0:
                e = (P[4] - o[1] - P[5] * o[2]) / q
                if e < far:
                    far, what = max(e, 0.0), 4
        far, w, nx, ny, nz = _things(o[0], o[1], o[2], d[0], d[1], d[2], far, O)
        if w >= 0:
            what = 5
        if wet and far > 0:
            _haze(o[0], o[1], o[2], d[0], d[1], d[2], far, T, col, P, L, O, steps)
        x, y, z = o[0] + far * d[0], o[1] + far * d[1], o[2] + far * d[2]
        ar = ag = ab = 0.0
        done = True
        if what == 5:
            kind, a = THINGS, O[w, 7]
            f = 26.0                                                          # a stone's skin, so that light and mirror have something to show
            if O[w, 4] > 0.05:
                a *= 0.74 + 0.36 * _noise(x * f, y * f, z * f) + 0.16 * _noise(x * 110, y * 110, z * 110)
                O_up = ny
                for f, g in ((17.0, 0.55), (43.0, 0.30), (120.0, 0.16)):
                    g *= min(max(0.15 + 1.6 * O_up, 0.1), 1.0)                # (less round the waist, where the light only grazes it)
                    nx += g * (_noise(x * f, y * f, z * f) - 0.5)
                    ny += g * (_noise(x * f + 31, y * f, z * f) - 0.5)
                    nz += g * (_noise(x * f, y * f + 57, z * f) - 0.5)
                l = math.sqrt(nx * nx + ny * ny + nz * nz)
                nx, ny, nz = nx / l, ny / l, nz / l
            ar = ag = ab = a
        elif what == 4:
            kind = BED
            i, j = int(math.floor(x / GRAIN)), int(math.floor(z / GRAIN))
            a = 0.52 * (0.72 + 0.5 * _hash(i, j, 3)) * (0.86 + 0.28 * _noise(x * 9, 0.0, z * 9))
            nx, ny, nz = 0.7 * (_hash(i, j, 5) - 0.5), 1.0, P[5] + 0.7 * (_hash(i, j, 7) - 0.5)
            l = math.sqrt(nx * nx + ny * ny + nz * nz)
            nx, ny, nz = nx / l, ny / l, nz / l
            ar, ag, ab = a * 1.04, a, a * 0.92
        elif what == 1:
            kind = BACK if wet else WALL
            nx, ny, nz = 0.0, 0.0, 1.0
            k = int(P[14])
            ar, ag, ab = (P[15], P[16], P[17]) if k == 1 else ((0.02, 0.02, 0.022) if k == 2 else (0.85, 0.85, 0.85))
            if abs(x) > W - P[18] and not P[21] > 0.5:
                kind, ar, ag, ab = SEAM, P[19] * 0.92, P[19], P[19] * 1.04
            if abs(y - level) < 0.004:                                        # where the water climbs the wall
                ar, ag, ab = ar * 0.4, ag * 0.4, ab * 0.4
        elif what == 0:
            k = int(P[12] if d[0] < 0 else P[13])
            kind = END if wet else WALL
            nx, ny, nz = (1.0 if d[0] < 0 else -1.0), 0.0, 0.0
            if k == 0 and z > -D + P[18]:                                     # an end pane: a full mirror
                done = False
                g = 0.45 if abs(y - level) < 0.003 else 1.0
                T[0] *= TS.END_TINT[0] * g
                T[1] *= TS.END_TINT[1] * g
                T[2] *= TS.END_TINT[2] * g
                d[0] = -d[0]
            elif k == 0:
                kind, ar, ag, ab = SEAM, P[19] * 0.92, P[19], P[19] * 1.04
            else:
                ar, ag, ab = (P[15], P[16], P[17]) if k == 1 else (0.02, 0.02, 0.022)
                if abs(y - level) < 0.004:
                    ar, ag, ab = ar * 0.4, ag * 0.4, ab * 0.4
        elif what == 2:                                                       # back at the front glass: thrown back, or out into the room
            kind = -1
            if wet and d[0] * d[0] + d[1] * d[1] > 1.0 / (N * N):
                done, d[2] = False, -d[2]
            else:
                col[0] += T[0] * 0.03
                col[1] += T[1] * 0.03
                col[2] += T[2] * 0.03
                return first, 0, 0.0, sx, sy, sz, sdx, sdy, sdz, swet
        elif what == 3 and not wet and d[1] > 0:                              # up out of an open enclosure
            col[0] += T[0] * 0.02
            col[1] += T[1] * 0.02
            col[2] += T[2] * 0.02
            return WALL if first < 0 else first, 0, 0.0, sx, sy, sz, sdx, sdy, sdz, swet
        else:                                                                 # the water's surface
            kind = SURFACE
            if not live:
                o[0], o[1], o[2] = x, level, z
                return SURFACE if first < 0 else first, 1, 0.0, sx, sy, sz, sdx, sdy, sdz, swet
            done = False
            _, gx, gz = _slope(x, z, t, Wv, tilt, dr)
            l = math.sqrt(1.0 + gx * gx + gz * gz)
            sg = -1.0 if wet else 1.0                                         # the normal on the ray's side
            nx, ny, nz = -gx / l * sg, sg / l, -gz / l * sg
            c = -(d[0] * nx + d[1] * ny + d[2] * nz)
            if c < 1e-4:
                c = 1e-4
            eta = N if wet else 1.0 / N
            q = 1.0 - eta * eta * (1.0 - c * c)
            back = 1.0
            if q > 0:
                ct = math.sqrt(q)
                rs, rp = (eta * c - ct) / (eta * c + ct), (eta * ct - c) / (eta * ct + c)
                back = 0.5 * (rs * rs + rp * rp)
            rx, ry, rz = d[0] + 2 * c * nx, d[1] + 2 * c * ny, d[2] + 2 * c * nz
            if ry * sg <= 1e-4:                                               # thrown back to the side it came from, however the water leans
                ry = sg * max(abs(ry), 1e-3)
            if back < 0.98:
                sdx, sdy, sdz = eta * d[0] + (eta * c - ct) * nx, eta * d[1] + (eta * c - ct) * ny, eta * d[2] + (eta * c - ct) * nz
                sx, sy, sz, swet = x, level - sg * 1e-6, z, not wet
                if split == 0.0:
                    split = 1.0 - back
                    for k in range(3):
                        end[k] = T[k] * split
                    for k in range(3):
                        T[k] *= back
            d[0], d[1], d[2] = rx, ry, rz
            y = level + sg * 1e-6
        if first < 0 and kind >= 0:
            first = kind
        if done:
            if what == 1 and int(P[14]) == 3 and kind != SEAM:                # a lit panel
                for k in range(3):
                    col[k] += T[k] * 0.8
            else:
                _shade(x, y, z, nx, ny, nz, ar, ag, ab, wet, T, col, keep, P, L, O, net, live, points)
            if not live:
                end[0], end[1], end[2] = x, y, z
                end[3], end[4], end[5] = T[0] * ar, T[1] * ag, T[2] * ab
            break
        o[0], o[1], o[2] = x, y, z
        # a hair off the wall it left
        o[0] = min(max(o[0], -W + 1e-7), W - 1e-7)
    return first, waits, split, sx, sy, sz, sdx, sdy, sdz, swet


@njit(**FAST)
def standing(eye, size, ss, P, L, O, Wv, points, steps, base, kind, place, tint, gains, wait_o, wait_d, wait_t, waiting, lean):
    """The first pass over every ray: what stands still, and the rays that wait at the surface."""
    w, h = size[0] * ss[0], size[1] * ss[1]
    net, dr = np.zeros((1, 2, 2, 2), np.float32), np.zeros((0, 3))
    o, d, T, col, keep, end = np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(8), np.zeros(6)
    height = 2 * P[0] * size[1] / size[0]
    n = 0
    for j in range(h):
        for i in range(w):
            r = j * w + i
            o[0], o[1], o[2] = ((i + 0.5) / w - 0.5) * 2 * P[0], (1 - (j + 0.5) / h) * height, 0.0
            l = math.sqrt((o[0] - eye[0]) ** 2 + (o[1] - eye[1]) ** 2 + eye[2] ** 2)
            d[0], d[1], d[2] = (o[0] - eye[0]) / l, (o[1] - eye[1]) / l, -eye[2] / l
            wet = o[1] < P[2]
            col[:], keep[:], end[:], T[:] = 0.0, 0.0, 0.0, 0.97
            if not wet and P[21] < 0.5:                                       # the last 4 mm of a full tank, over its line: the line's own
                o[1], wet = P[2] - 1e-4, True
            if wet:
                d[0], d[1] = d[0] / N, d[1] / N
                d[2] = -math.sqrt(1 - d[0] * d[0] - d[1] * d[1])
                if o[1] < P[4]:                                               # the bed in section against the glass
                    g = 0.40 * (0.6 + 0.8 * _hash(int(math.floor(o[0] / GRAIN)), int(math.floor(o[1] / GRAIN)), 11))
                    _shade(o[0], o[1], -0.002, 0.0, 0.25, 0.97, g * 1.04, g, g * 0.92, True, T, col, keep, P, L, O, net, False, points)
                    kind[r] = BED
                    base[r] = col
                    place[r, 0], place[r, 1], place[r, 2] = o[0], o[1], -0.002
                    tint[r, 0], tint[r, 1], tint[r, 2] = T[0] * g * 1.04, T[1] * g, T[2] * g * 0.92
                    gains[r] = keep[:gains.shape[1]]
                    continue
            f = _go(o, d, wet, T, col, keep, end, P, L, O, Wv, 0.0, dr, net, 0.0, False, points, steps)
            kind[r] = f[0]
            base[r] = col
            if f[1]:
                waiting[n] = r
                wait_o[n], wait_d[n], wait_t[n] = o, d, T
                lean[n] = d[1] > 0
                n += 1
            else:
                place[r] = end[:3]
                tint[r] = end[3:]
                gains[r] = keep[:gains.shape[1]]
    return n


@njit(**FAST)
def moving(acc, n, P, L, O, Wv, tilt, dr, net, t, points, steps, place, tint, gains, wait_o, wait_d, wait_t, waiting, lean):
    """One frame onto acc: the lamps' net on what stands still, then the waiting rays followed on from the surface as it leans now."""
    nl = L.shape[0]
    for r in range(acc.shape[0]):
        for j in range(nl):
            a, b = gains[r, 2 * j], gains[r, 2 * j + 1]
            if a > 0 or b > 0:
                e = 0.0
                if a > 0:
                    e += a * _read(net, 2 * j, place[r, 0], place[r, 1], place[r, 2], P)
                if b > 0:                                                    # the light off the front glass came through the same surface
                    e += b * _read(net, 2 * j + 1, place[r, 0], place[r, 1], place[r, 2], P)
                acc[r, 0] += tint[r, 0] * e * L[j, 7]
                acc[r, 1] += tint[r, 1] * e * L[j, 8]
                acc[r, 2] += tint[r, 2] * e * L[j, 9]
    o, d, T, col, keep, end = np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(8), np.zeros(6)
    for i in range(n):
        o[:], d[:], T[:], col[:] = wait_o[i], wait_d[i], wait_t[i], 0.0
        wet = lean[i]
        o[1] = P[2] - 1e-6 if wet else P[2] + 1e-6
        f = _go(o, d, wet, T, col, keep, end, P, L, O, Wv, tilt, dr, net, t, True, points, steps)
        if f[2] > 0.0:                                                        # the other half, through the surface
            o[0], o[1], o[2], d[0], d[1], d[2] = f[3], f[4], f[5], f[6], f[7], f[8]
            T[0], T[1], T[2] = end[0], end[1], end[2]
            _go(o, d, f[9], T, col, keep, end, P, L, O, Wv, tilt, dr, net, t, True, points, steps)
        r = waiting[i]
        acc[r, 0] += col[0]
        acc[r, 1] += col[1]
        acc[r, 2] += col[2]


@njit(**FAST)
def _nets(out, P, L, src, Wv, tilt, dr, t):
    """The lamps' nets over the tank at time t, as Ripple.caustic has them (the test holds the two together)."""
    W, D, level = P[0], P[1], P[2]
    keep = np.zeros(Wv.shape[0])
    for j in range(L.shape[0]):
        if L[j, 6] < 0.5:
            continue
        up = N * max(L[j, 1], 0.03)
        for iy in range(NET[1]):
            depth = max(level - level * iy / (NET[1] - 1), 0.0)
            share = depth / (depth + up)
            lean = depth * (1 - 1 / N) * (1 - share)
            for w in range(keep.size):
                keep[w] = Wv[w, 2] * math.exp(-((Wv[w, 0] * src[j, 0] * depth / up) ** 2 + (Wv[w, 1] * src[j, 1] * depth / up) ** 2) / 24.0)
            for m in range(2):
                for ix in range(NET[0]):
                    x = W * (2.0 * ix / (NET[0] - 1) - 1.0)
                    for iz in range(NET[2]):
                        z = (D - D * iz / (NET[2] - 1)) * (-1.0 if m == 0 else 1.0)
                        qx, qz = x + (L[j, 0] - x) * share, z + (L[j, 2] - z) * share
                        hh = gx = gz = 0.0
                        for w in range(keep.size):
                            p = Wv[w, 0] * qx + Wv[w, 1] * qz - Wv[w, 3] * t + Wv[w, 4]
                            sn = keep[w] * math.sin(p)
                            hh += keep[w] * math.cos(p)
                            gx -= Wv[w, 0] * sn
                            gz -= Wv[w, 1] * sn
                        e = 1.0 + tilt * qx
                        gx, gz = e * gx + tilt * hh, e * gz
                        if dr.shape[0]:
                            _, rx, rz = _slope(qx, qz, t, Wv[:0], 0.0, dr)
                            gx, gz = gx + rx, gz + rz
                        qx, qz = qx - lean * gx, qz - lean * gz
                        gx = gz = a = b = c = 0.0
                        for w in range(keep.size):
                            kx, kz = Wv[w, 0], Wv[w, 1]
                            p = kx * qx + kz * qz - Wv[w, 3] * t + Wv[w, 4]
                            cs, sn = keep[w] * math.cos(p), keep[w] * math.sin(p)
                            gx -= kx * sn
                            gz -= kz * sn
                            a -= kx * kx * cs
                            b -= kx * kz * cs
                            c -= kz * kz * cs
                        e = 1.0 + tilt * qx
                        a, b, c = e * a + 2 * tilt * gx, e * b + tilt * gz, e * c
                        if dr.shape[0]:
                            _, x1, z1 = _slope(qx + 0.004, qz, t, Wv[:0], 0.0, dr)
                            _, x2, z2 = _slope(qx - 0.004, qz, t, Wv[:0], 0.0, dr)
                            _, x3, z3 = _slope(qx, qz + 0.004, t, Wv[:0], 0.0, dr)
                            _, x4, z4 = _slope(qx, qz - 0.004, t, Wv[:0], 0.0, dr)
                            a, b, c = a + (x1 - x2) / 0.008, b + (x3 - x4) / 0.008, c + (z3 - z4) / 0.008
                        det = (1 + lean * a) * (1 + lean * c) - lean * lean * b * b
                        out[2 * j + m, ix, iy, iz] = 1.0 / math.sqrt(det * det + 0.06)


# ---------------------------------------------------------------- one enclosure through its glass

def packed(s: TS.Shell) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A shell, its lamps and its stand-ins as the compiled part takes them."""
    kinds = {"glass": 0, "none": 0, "painted": 1, "black": 2, "lit": 3}
    rip = TS.Ripple(s)
    P = np.array([s.width / 2, s.depth, s.level, s.wall_top, s.substrate[0], (s.substrate[1] - s.substrate[0]) / s.depth, *s.loss, *s.veil,
                  kinds[s.ends[0]], kinds[s.ends[1]], kinds[s.back], *s.paint, *s.seam, TS.flux(s)[1], float(s.air), TS.flux(s)[0]], float)
    L = np.zeros((len(s.lamps), 10))
    for j, lamp in enumerate(s.lamps):
        at = TS.lamp_at(lamp, s)
        L[j] = [at[0], lamp.above, at[2], lamp.power, TS.glows(lamp, s)[0] / 2, math.sin(math.radians(lamp.cone)), rip.makes_net(lamp), *lamp.colour]
    O = np.array([[k == "ball", *c, *r, a] for k, c, r, a in standins(s)], float)
    return P, L, O


class Tracer:
    """``frame(t)`` is the picture at time t, 0..255."""

    def __init__(self, s: TS.Shell, pane: dict, size=(960, 540), ss=2, points: int = 14, steps: int = 6):
        self.s = s = TS.fit(s, pane)
        self.rip, self.size, self.ss = TS.Ripple(s), size, ((ss, ss) if isinstance(ss, int) else tuple(ss))
        self.points, self.steps = points, steps
        self.eye = np.asarray(pane["eye"], float) - TS.place(pane)
        self.P, self.L, self.O = packed(s)
        n, nl = size[0] * size[1] * self.ss[0] * self.ss[1], len(s.lamps)
        f = np.float32
        self.base, self.at, self.tint, self.gains = np.zeros((n, 3), f), np.zeros((n, 3), f), np.zeros((n, 3), f), np.zeros((n, 2 * nl), f)
        self.kind = np.zeros(n, np.int8)
        wo, wd, wt, who, lean = np.zeros((n, 3), f), np.zeros((n, 3), f), np.zeros((n, 3), f), np.zeros(n, np.int32), np.zeros(n, np.bool_)
        k = standing(self.eye, np.array(size), np.array(self.ss), self.P, self.L, self.O, self.rip.w, points, steps, self.base, self.kind, self.at, self.tint, self.gains, wo, wd, wt, who, lean)
        self.n = k
        self.wait = [a[:k].copy() for a in (wo, wd, wt, who, lean)]
        h = size[1] * self.ss[1]
        self.y = (1 - (np.arange(h) + 0.5) / h) * s.height                    # the heights of the rows of rays on the glass, and their places along it
        w = size[0] * self.ss[0]
        self.x = ((np.arange(w) + 0.5) / w - 0.5) * s.width
        reach = 0.010 + s.stain
        self.rows = np.flatnonzero(np.abs(self.y - s.level) < reach)
        kind = self.kind.reshape(h, w).copy()
        kind[np.abs(self.y - s.level) < s.meniscus] = LINE
        self.share = {NAMES[q]: float((kind == q).mean()) for q in range(8)}

    def net(self, t: float) -> np.ndarray:
        """Each lamp's net over the tank, and that of its light off the front glass, which came through the same surface."""
        out = np.ones((2 * len(self.s.lamps), *NET), np.float32)
        src = np.array([TS.glows(lamp, self.s) for lamp in self.s.lamps], float)
        _nets(out, self.P, self.L, src, self.rip.w, self.rip.tilt, np.array(self.rip.drops(t), float).reshape(-1, 3), t)
        return out

    def light(self, t: float) -> np.ndarray:
        """The picture's light before the eye: (rays down, rays across, 3)."""
        s, acc = self.s, self.base.copy()
        dr = np.array(self.rip.drops(t), float).reshape(-1, 3)
        moving(acc, self.n, self.P, self.L, self.O, self.rip.w, self.rip.tilt, dr, self.net(t), t, self.points, self.steps, self.at, self.tint, self.gains, *self.wait)
        img = acc.reshape(len(self.y), len(self.x), 3)
        # the line where the water climbs the glass: a small lens, dark (it looks into the dark air above), with glints where a ripple tips it to the lamps
        h = self.rip.height(self.x, 0.0 * self.x, t)
        tip = self.rip.slope(self.x, 0.0 * self.x, t)[1] / 0.05
        soft = s.height / len(self.y)
        y = self.y[self.rows][:, None] - s.level - h[None, :]
        m = s.meniscus
        step = lambda a: np.clip((y - a) / soft + 0.5, 0, 1)                  # noqa: E731
        above = 1 - step(m) if s.air else np.ones_like(y)                     # over a full tank's line there is nothing but the picture's edge
        line = step(-0.4 * m) * above
        glint = (step(-0.75 * m) * (1 - step(-0.1 * m)) * np.clip(tip - 0.35, 0, 1.2)[None, :] * min(self.P[22], 1.5))[..., None]
        a = img[self.rows]
        if s.stain:
            band = (step(m) * (1 - step(m + s.stain)))[..., None]
            a = a * (1 - 0.12 * band) + 0.030 * band * min(self.P[22], 1.5)
        a = a * (1 - 0.72 * line[..., None]) + 0.75 * glint * np.array([0.95, 1.0, 0.98])
        img[self.rows] = a
        return img

    def frame(self, t: float) -> np.ndarray:
        img = self.light(t)
        img = (1 - np.exp(-1.25 * np.maximum(img, 0))) ** (1 / 2.2)
        img = img.reshape(self.size[1], self.ss[1], self.size[0], self.ss[0], 3).mean((1, 3))
        return (img * 255 + 0.5).astype(np.uint8)


# ---------------------------------------------------------------- pictures and films

def tanks(which: str) -> tuple[dict, dict]:
    """({TV: Shell}, the panes): what the shell's own pictures show (aquarium/scene/tank-shell.json)."""
    d, panes = json.loads(TS.SCENE.read_text())[which], TS.panes()
    make = TS.terrarium if which == "terrarium" else TS.Shell
    return {sc: TS.fit(TS.read(v, make), panes[sc]) for sc, v in d.items()}, panes


def tracers(which: str, size, ss, tv: str = "both") -> list[Tracer]:
    shells, panes = tanks(which)
    return [Tracer(shells[sc], panes[sc], size, ss) for sc in TS.SCREENS if tv in ("both", sc.split("-")[0])]


def out_dir() -> Path:
    from aquarium.tools.common import workspace
    d = workspace() / "renders" / "tank_shell"
    d.mkdir(parents=True, exist_ok=True)
    return d


def still(a):
    from PIL import Image
    began = time.time()
    tr = tracers(a.which, a.size, a.ss, a.tv)
    print(f"set up in {time.time() - began:.1f} s")
    for t in a.t:
        began = time.time()
        img = np.concatenate([x.frame(t) for x in tr], 1)
        print(f"frame in {time.time() - began:.2f} s")
        path = (a.out or out_dir()) / f"motion_{a.which}{a.tag}_{t:05.2f}.jpg"
        Image.fromarray(img).save(path, quality=93)
        print(path)
    for x in tr:
        print("  ".join(f"{k} {100 * v:.1f}%" for k, v in x.share.items() if v > 0.0005))


def label(img, text: str):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.fromarray(img) if isinstance(img, np.ndarray) else img
    out = Image.new("RGB", (im.width, im.height + 22), (0, 0, 0))
    out.paste(im, (0, 22))
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    except OSError:
        f = ImageFont.load_default()
    ImageDraw.Draw(out).text((6, 3), text, fill=(255, 235, 90), font=f)
    return out


def stack(rows: list[list], path: Path, gap: int = 6):
    from PIL import Image
    w = max(sum(im.width + gap for im in r) for r in rows) + gap
    out = Image.new("RGB", (w, sum(max(im.height for im in r) + gap for r in rows) + gap), (22, 22, 22))
    y = gap
    for r in rows:
        x = gap
        for im in r:
            out.paste(im, (x, y))
            x += im.width + gap
        y += max(im.height for im in r) + gap
    out.save(path, quality=92)
    print(path)


# The film's frames that a round is laid beside: (file under the workspace's assets, first second, crop w:h:x:y or "" for all of it, title).
# The first is an empty tank that fills the picture from edge to edge, as ours does; the second and third have a surface seen from below.
FILMS = {
    "tank": [("goldfish/references/film/ryukin_on_gravel_9TdfY9ys5a0.mp4", 5.0, "1220:686:0:34", "an empty tank, edge to edge"),
             ("planted/references/film/wild-discus-1120l_WLx_xAjcFWc.mp4", 6.0, "560:315:20:32", "a tank under spots")],
    "terrarium": [("terrarium/references/film/exhibit-unifilis-NNPD9G4_oWk-240p.mp4", 8.0, "", "a zoo's pool through its glass"),
                  ("terrarium/references/film/lake-haul-out-2AKQH7Fr4wk.mp4", 8.0, "", "a pool from low above")],
}
# (title, the film's crop as shares of its whole-frame crop, our TV, our crop): four frames in a row of each, 1/15 s apart
CLOSE = {
    "tank": [("the mirror under the surface", (1, (0.0, 0.0, 1.0, 0.22)), 1, (0.0, 0.0, 1.0, 0.22)),
             ("the line at the glass and an end", (0, (0.60, 0.0, 1.0, 0.22)), 0, (0.60, 0.0, 1.0, 0.22)),
             ("the light on the bed", (1, (0.0, 0.62, 1.0, 1.0)), 1, (0.0, 0.62, 1.0, 1.0))],
    "terrarium": [("the pool from above", (1, (0.0, 0.30, 1.0, 0.75)), 0, (0.25, 0.55, 0.85, 0.80)),
                  ("under the line", (0, (0.0, 0.3, 1.0, 0.8)), 1, (0.0, 0.60, 1.0, 1.0))],
}


def grab(which: str, i: int, n: int, step: float, width: int = 640):
    """n frames of the film, ``step`` seconds apart."""
    from PIL import Image
    from aquarium.tools.common import workspace
    file, t0, crop, _ = FILMS[which][i]
    vf = (f"crop={crop}," if crop else "") + f"fps={1 / step:.4f},scale={width}:-2:flags=lanczos"
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-threads", "1", "-ss", str(t0), "-i", str(workspace() / "assets" / file), "-frames:v", str(n), "-vf", vf,
                        "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True)
    import io
    out, buf = [], p.stdout
    for part in buf.split(b"\x89PNG\r\n\x1a\n")[1:]:
        out.append(Image.open(io.BytesIO(b"\x89PNG\r\n\x1a\n" + part)).convert("RGB"))
    return out


def cut(im, box, width: int = 640):
    from PIL import Image
    x0, y0, x1, y1 = box
    c = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
    return c.resize((width, max(int(c.height * width / c.width), 1)), Image.LANCZOS)


def sheet(a):
    """A round's sheet, the film's frames over ours and laid out alike: both of its tanks and both of our TVs whole at two moments a second apart;
    then each telling part at four moments a fifteenth of a second apart, the film's row over ours."""
    from PIL import Image
    tr = tracers(a.which, a.size, a.ss)
    whole = {(i, k): im for i in range(2) for k, im in enumerate(grab(a.which, i, 2, 1.0))}
    ours = lambda tv, t: Image.fromarray(tr[tv].frame(t))                     # noqa: E731
    T = a.t0
    F = {(tv, t): ours(tv, t) for tv in (0, 1) for t in (T, T + 1.0, *(T + k / 15 for k in range(1, 4)))}
    rows = [[label(whole[i, k], f"FILM: {FILMS[a.which][i][3]}, +{k} s") for i in range(2) for k in range(2)],
            [label(cut(F[tv, T + k], (0, 0, 1, 1)), f"OURS: {'left' if tv == 0 else 'right'} TV, +{k} s") for tv in range(2) for k in range(2)]]
    for title, (i, box), tv, own in CLOSE[a.which]:
        film_ = grab(a.which, i, 4, 1 / 15)
        rows.append([label(cut(im, box), f"FILM: {title}, +{k}/15 s") for k, im in enumerate(film_)])
        rows.append([label(cut(F[tv, T + k / 15 if k else T], own), f"OURS: {title}, +{k}/15 s") for k in range(4)])
    d = (a.out or out_dir()) / "rounds"
    d.mkdir(parents=True, exist_ok=True)
    stack(rows, d / f"inside_{a.which}{a.tag}.jpg")
    for x in tr:
        print("  ".join(f"{k} {100 * v:.1f}%" for k, v in x.share.items() if v > 0.0005))


def film(a):
    """Both TVs side by side (or one: --tv)."""
    tr = tracers(a.which, a.size, a.ss, a.tv)
    W, H = a.size[0] * len(tr), a.size[1]
    path = (a.out or out_dir()) / f"motion_{a.which}{'' if a.tv == 'both' else '_' + a.tv}{a.tag}.mp4"
    began = time.time()
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-threads", "1", str(path)], stdin=subprocess.PIPE)
    n = int(round(a.seconds * a.fps))
    for k in range(n):
        ff.stdin.write(np.concatenate([x.frame(a.t0 + k / a.fps) for x in tr], 1).tobytes())
        if k % 60 == 0:
            print(f"frame {k} of {n}, {time.time() - began:.0f} s", flush=True)
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=("still", "sheet", "film"))
    ap.add_argument("--which", default="tank", choices=("tank", "terrarium"))
    ap.add_argument("--tv", default="both", choices=("both", "south", "north"))
    ap.add_argument("--tag", default="", help="a word for the round, in the picture's name")
    ap.add_argument("--size", default="960x540")
    ap.add_argument("--ss", default="2", help="rays across each pixel and down it: 2, or 1x2")
    ap.add_argument("--t", type=float, nargs="*", default=[1.0], help="still: the moments")
    ap.add_argument("--t0", type=float, default=2.0, help="sheet, film: the first moment")
    ap.add_argument("--seconds", type=float, default=15.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    a.size = tuple(int(x) for x in a.size.split("x"))
    a.ss = int(a.ss) if a.ss.isdigit() else tuple(int(x) for x in a.ss.split("x"))
    {"still": still, "sheet": sheet, "film": film}[a.what](a)


if __name__ == "__main__":
    main()
