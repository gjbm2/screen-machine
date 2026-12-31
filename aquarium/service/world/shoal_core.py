"""The big schools' loops, compiled: from about a hundred fish to five thousand, one plain rule each, neighbours from a grid.

Built from the prototype in research_notes/Aquarium views/prototypes/school-and-kelp and kelp-and-school.md part 2: line up, keep apart
and drift together within 1.7 spacings, about a guide (a way through the tank, or a drum to go round). What spreads, spreads from fish to
fish: a start or a shimmer is copied from a neighbour 0.084 s later, a little weaker each time. The guide only holds the school's core; the
flanks find their own way round the coral. shoal.py says what is to happen; arrays are its own, one row a fish.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world.compiled import fast, part, rock

REACH = 1.7                 # neighbours are those within so many spacings
LATE_S = 0.084              # before a neighbour's roll is copied (Rosenthal 2015; shimmer, PLoS ONE 2023)
ROLL_S = 0.38               # the roll and back: a whole flank, long enough to be seen
AGAIN_S = 3.4               # before the same hunter makes the same fish shy again: waves come every 3 to 4 s (sulphur mollies)
FAINT = 0.25                # an alarm weaker than this goes no further
STRIDE = 0.65
FASTEST = 6.0               # body lengths a second to aim for, in flight
SHARPEST = math.cos(0.15)   # the most a nose comes round in a sixtieth of a second


@fast
def grid(live, p, cell, start, order, key):
    """Sort the live ones into boxes. Returns the corner, the counts and the size of the boxes: ``cell``, or larger if they would not fit."""
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for i in live:
        for c in range(3):
            lo[c], hi[c] = min(lo[c], p[i, c]), max(hi[c], p[i, c])
    dim, wide = np.empty(3, np.int64), cell
    while True:
        for c in range(3):
            dim[c] = int((hi[c] - lo[c]) / wide) + 1
        if dim[0] * dim[1] * dim[2] + 1 <= len(start):
            break
        wide *= 1.15                                        # someone is very far off: larger boxes for all, never a last box for many
    boxes = dim[0] * dim[1] * dim[2]
    start[:boxes + 1] = 0
    for i in live:
        key[i] = _box(p[i], lo, wide, dim)
        start[key[i] + 1] += 1
    for k in range(boxes):
        start[k + 1] += start[k]
    fill = start[:boxes].copy()
    for i in live:
        order[fill[key[i]]] = i
        fill[key[i]] += 1
    return lo, dim, wide


@fast
def closest(live, p, threat):
    """Metres from the nearest of them to the middle of the nearest hunter."""
    best = 81.0
    for i in live:
        for n in range(len(threat)):
            x, y, z = p[i, 0] - threat[n, 0], p[i, 1] - threat[n, 1], p[i, 2] - threat[n, 2]
            best = min(best, x * x + y * y + z * z)
    return math.sqrt(best)


@part
def _box(q, lo, cell, dim):
    a = min(max(int((q[0] - lo[0]) / cell), 0), dim[0] - 1)
    b = min(max(int((q[1] - lo[1]) / cell), 0), dim[1] - 1)
    c = min(max(int((q[2] - lo[2]) / cell), 0), dim[2] - 1)
    return (a * dim[1] + b) * dim[2] + c


@part
def _line(s, points, ways, step, length):
    q = min(max(s / step, 0.0), len(points) - 1.001)
    i = int(q)
    f, over = q - i, s - min(max(s, 0.0), length)
    t = ways[i]
    return (points[i, 0] * (1 - f) + points[i + 1, 0] * f + t[0] * over, points[i, 1] * (1 - f) + points[i + 1, 1] * f + t[1] * over,
            points[i, 2] * (1 - f) + points[i + 1, 2] * f + t[2] * over, t[0], t[1], t[2])


@fast
def think(live, off, every, secs, t, p, h, v, want, pace, own, seed, s, round_, alarm, rest, side, room, L, spacing, points, ways, step,
          length, head, tube, long, drum, threat, bulge, reef, z_most, y_most, start, order, lo, dim, wide, cell):
    """What every ``every``-th fish wants next. ``threat`` rows: middle, course, half length, how far it is minded, its speed.
    ``wide``: the grid's boxes; ``cell``: how far a fish looks for others."""
    for q in range(off, len(live), every):
        i = live[q]
        x, y, z = p[i]
        a = min(max(int((x - lo[0]) / wide), 0), dim[0] - 1)
        b = min(max(int((y - lo[1]) / wide), 0), dim[1] - 1)
        c = min(max(int((z - lo[2]) / wide), 0), dim[2] - 1)
        sx = sy = sz = ax = ay = az = cx = cy = cz = 0.0
        met, heard, way = 0, 0.0, 0.0
        mine = spacing * (1 + 0.28 * math.sin(seed[i]))     # the room it wants changes by the second: no lattice (Graves: 1.2 +- 0.3)
        for e in range(max(a - 1, 0), min(a + 2, dim[0])):
            for f in range(max(b - 1, 0), min(b + 2, dim[1])):
                for g in range(max(c - 1, 0), min(c + 2, dim[2])):
                    box = (e * dim[1] + f) * dim[2] + g
                    for n in range(start[box], start[box + 1]):
                        j = order[n]
                        dx, dy, dz = p[j, 0] - x, p[j, 1] - y, p[j, 2] - z
                        d2 = dx * dx + dy * dy + dz * dz
                        if j == i or d2 > cell * cell:
                            continue
                        d = math.sqrt(d2) + 1e-6
                        met += 1
                        if d < mine:
                            w = (1 - d / mine) ** 2 * 7 / d
                            sx, sy, sz = sx - dx * w, sy - dy * w, sz - dz * w
                        ax, ay, az = ax + h[j, 0], ay + h[j, 1], az + h[j, 2]
                        cx, cy, cz = cx + dx, cy + dy, cz + dz
                        if alarm[j] > heard and rest[j] < 0.5:
                            heard, way = alarm[j], side[j]
        k = 1.0 / max(met, 1)
        own_pace = own[i]
        if round_[i]:                                       # round the drum: middle, radius, half width, half height, way
            X, Y, Z = x - drum[0], y - drum[1], z - drum[2]
            r = math.sqrt(X * X + Z * Z) + 1e-6
            ring = drum[3] * (1 + 0.10 * math.sin(2 * math.atan2(Z, X) + 0.11 * t))
            er, ey = (r - ring) / drum[4], Y / drum[5]
            e = math.sqrt(er * er + ey * ey) + 1e-6
            g = min(max(e - 0.75, 0.0) * 1.6, 2.0)
            inward = -g * er / e - 0.35 * drum[4] / drum[3]
            fx, fy, fz = -Z / r * drum[6] + inward * X / r, -0.8 * g * ey / e, X / r * drum[6] + inward * Z / r
            own_pace *= 0.85 + 0.25 * min(r / ring, 1.3)     # a slow untidy middle, a faster edge (Tunstrom 2013)
        else:
            mx, my, mz, tx, ty, tz = _line(s[i], points, ways, step, length)
            s[i] += max(min((x - mx) * tx + (y - my) * ty + (z - mz) * tz, 0.6), -0.1 * secs)
            mx, my, mz, tx, ty, tz = _line(s[i], points, ways, step, length)
            _, _, _, fx, fy, fz = _line(s[i] + 0.7, points, ways, step, length)
            back = head - s[i]                              # how far behind the head of the school it is
            # thick and thin places that move slowly along it, and sheets: what is above goes one way, what is below the other
            m = int(min(max(back / long, 0.0), 0.999) * len(bulge))
            level = math.sqrt(tx * tx + tz * tz) + 1e-6
            nx, nz = -tz / level, tx / level                # to the right of the way
            lat, up = (x - mx) * nx + (z - mz) * nz, y - my
            fold = 0.22 * math.sin(1.1 * back - 0.23 * t + 2.2 * up + seed[i] * 0.15)
            er, ey = lat / (tube[0] * bulge[m]), up / (tube[1] * bulge[m])
            e = math.sqrt(er * er + ey * ey) + 1e-6
            g = min(max(e - 0.75, 0.0) * 1.4, 1.6)
            fx += (fold - g * er / e) * nx
            fz += (fold - g * er / e) * nz
            fy += -0.8 * g * ey / e + 0.10 * math.sin(0.8 * back + 0.31 * t + 1.7 * lat)
            own_pace *= 1 + 0.10 * math.sin(1.7 * back - 0.37 * t) + 0.25 * min(max((back - long) / 2, 0.0), 1.0)
        wx = fx + 0.9 * ax * k + sx + 0.22 * cx * k / spacing
        wy = fy + 0.9 * ay * k + sy + 0.22 * cy * k / spacing
        wz = fz + 0.9 * az * k + sz + 0.22 * cz * k / spacing
        # hunters: off their body, towards their tail, and round behind them (Bartashevich 2024)
        rush = 0.0                                          # the most pressing of them sets the pace: a crowd of them must not add up
        for n in range(len(threat)):
            T = threat[n]
            dx, dy, dz = x - T[0], y - T[1], z - T[2]
            along = min(max(dx * T[3] + dy * T[4] + dz * T[5], -T[6]), T[6])
            dx, dy, dz = dx - along * T[3], dy - along * T[4], dz - along * T[5]
            d = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6
            if d < T[7]:
                f = 1 - d / T[7]
                w, off = min(1.0, 2.2 * f), 1 + 2 * f * f    # the nearer, the more simply away from it
                wx = wx * (1 - w) + w * (off * dx / d - 0.55 * T[3]) * 1.6
                wy = wy * (1 - w) + w * (off * dy / d - 0.55 * T[4]) * 1.6
                wz = wz * (1 - w) + w * (off * dz / d - 0.55 * T[5]) * 1.6
                rush = max(rush, min(2.6, 1.4 + T[8]) * f)
                if f > 0.4 and alarm[i] == 0 and rest[i] > AGAIN_S:
                    alarm[i], side[i] = min(0.45 + 0.35 * T[8], 1.0), 1.0 if dx * h[i, 2] - dz * h[i, 0] < 0 else -1.0
                    rest[i] = 0.0
        own_pace = min(own_pace * (1 + rush), FASTEST * L[i])
        # each its own way a little
        wander = 1.25 * (1 - min(rush, 1.0)) * math.sin(seed[i] * 3.1 + 2 * x) * math.cos(seed[i] * 1.3 + 3 * y)
        wx, wz = wx - wander * h[i, 2], wz + wander * h[i, 0]
        wy += 0.34 * math.sin(seed[i] * 2.3 + 2 * z)
        # rock ahead and beside: along it, not at it
        d, nx, ny, nz = rock(x, y, z, reef)
        room[i] = d
        if d < 1.6:
            far = 0.35 + 0.6 * v[i]
            d2, ax, ay, az = rock(x + far * h[i, 0], y + far * h[i, 1], z + far * h[i, 2], reef)
            if d2 < d:
                d, nx, ny, nz = d2, ax, ay, az
            near = min(max(1 - d / 0.55, 0.0), 1.2)
            if near > 0:
                into = min(wx * nx + wy * ny + wz * nz, 0.0)
                wx, wy, wz = wx + (2.2 * near - into * min(near * 2, 1)) * nx, wy + (2.2 * near - into * min(near * 2, 1)) * ny, wz + (
                    2.2 * near - into * min(near * 2, 1)) * nz
        wy -= 2.0 * max(1 - (y_most - y) / 0.3, 0.0)
        wz -= 2.0 * max(1 - (z_most - z) / 0.5, 0.0)
        flat = math.sqrt(wx * wx + wz * wz) + 1e-6
        wy = min(max(wy, -0.45 * flat), 0.45 * flat)
        n_ = 1 / math.sqrt(flat * flat + wy * wy)
        want[i, 0], want[i, 1], want[i, 2], pace[i] = wx * n_, wy * n_, wz * n_, own_pace
        if heard * 0.93 > FAINT and alarm[i] == 0:
            alarm[i], side[i] = -0.93 * heard, way           # heard: its own comes after the latency


@fast
def move(live, rows, dt, p, h, v, want, pace, seed, alarm, wait, side, rest, roll, beat, phase, room, turn, quick, L, reef, z_most, y_most, out_pos, out_base, out_yaw, out_pitch, out_roll, out_v, out_phase, out_amp, out_bend, out_pect,
         out_pamp, spine):
    """One tick: the nose turns to where it wants to go, the body goes where the nose points. Then the pose, for the world."""
    tau = 1 - math.exp(-dt / 0.09)
    for i in live:
        size = L[i]
        if alarm[i] < 0:
            wait[i] += dt
            if wait[i] > LATE_S:
                alarm[i], wait[i] = -alarm[i], 0.0
                rest[i] = 0.0
        else:
            rest[i] += dt                                   # since its last start
            if rest[i] > 1.6:                               # then it can be set off again
                alarm[i] = 0.0
        on = alarm[i] > 0 and rest[i] < ROLL_S
        wx, wy, wz = want[i]
        if on:                                              # a shy to the side and back, with the roll
            sway = 0.55 * side[i] * alarm[i] * math.cos(math.pi * rest[i] / ROLL_S)
            wx, wz = wx - sway * h[i, 2], wz + sway * h[i, 0]
        hx, hy, hz = h[i]
        n = 1 / (math.sqrt(wx * wx + wy * wy + wz * wz) + 1e-9)
        # heading and pitch each for itself: a fish that turns back goes round, never over
        yaw, tilt = math.atan2(hx, -hz), math.asin(min(max(hy, -1.0), 1.0))
        err, up = math.atan2(wx, -wz) - yaw, math.asin(min(max(wy * n, -1.0), 1.0)) - tilt
        err -= 2 * math.pi * round(err / (2 * math.pi))
        if abs(err) > 2.8:                                  # straight back: round by its own side
            err = side[i] * abs(err)
        f = min(turn * (1.7 if on or pace[i] > 3.5 * size else 1.0) * dt / (abs(err) + abs(up) + 1e-6), dt / 0.14, 1.0)
        yaw, tilt = yaw + err * f, tilt + up * f
        level = math.cos(tilt)
        x, y, z = level * math.sin(yaw), math.sin(tilt), -level * math.cos(yaw)
        # nobody through the rock, whatever it wants
        if room[i] < 0.75:
            d, nx, ny, nz = rock(p[i, 0], p[i, 1], p[i, 2], reef)
            room[i] = d
            into = -(x * nx + y * ny + z * nz)
            keep = 0.06 + 0.10 * size + 0.5 * size * abs(into)
            if d < keep + 0.10 and into > 0:                # slides along: takes the nose round with it
                x, y, z = x + into * nx * 0.35, y + into * ny * 0.35, z + into * nz * 0.35
            if d < keep:
                push = min(keep - d, 1.2 * dt)
                p[i, 0], p[i, 1], p[i, 2] = p[i, 0] + push * nx, p[i, 1] + push * ny, p[i, 2] + push * nz
        n = 1 / math.sqrt(x * x + y * y + z * z)
        x, y, z = x * n, min(max(y * n, -0.7), 0.7), z * n
        c = hx * x + hy * y + hz * z
        if c < SHARPEST:                                    # however hard the rock presses, no nose snaps round
            f = 0.15 / math.acos(max(c, -1.0))
            x, y, z = hx + (x - hx) * f, hy + (y - hy) * f, hz + (z - hz) * f
            n = 1 / math.sqrt(x * x + y * y + z * z)
            x, y, z = x * n, y * n, z * n
        yaw_rate = (hx * z - hz * x) / dt                   # + to the right
        h[i, 0], h[i, 1], h[i, 2] = x, y, z
        # whole beats while it is under its pace, then a glide
        if v[i] < 0.93 * pace[i]:
            beat[i] = 1.0
        elif v[i] > 1.07 * pace[i]:
            beat[i] = 0.0
        if beat[i] > 0:
            v[i] += (1.25 * pace[i] - v[i]) * min(dt / 0.3, 1.0)
        else:
            v[i] /= 1 + 0.5 * v[i] * dt / size
        p[i, 0] += x * v[i] * dt
        p[i, 1] = min(p[i, 1] + y * v[i] * dt, y_most)
        p[i, 2] = min(p[i, 2] + z * v[i] * dt, z_most)
        seed[i] += 0.5 * dt
        bank = 0.40 * math.tanh(yaw_rate / 1.4) + 0.10 * math.sin(seed[i] * 2.6)
        if on:
            bank += 0.95 * side[i] * min(1.0, 0.5 + alarm[i])
        roll[i] += (bank - roll[i]) * tau
        phase[i] = (phase[i] + dt * min(max(v[i] / size, 0.8) / STRIDE, quick)) % 1.0
        r = rows[i]
        for c in range(3):
            out_pos[r, c] = out_base[r, c] = p[i, c]
        out_yaw[r], out_pitch[r], out_roll[r], out_v[r] = math.atan2(x, -z), math.asin(min(max(y, -1.0), 1.0)), roll[i], v[i]
        out_phase[r] = phase[i]
        out_amp[r] += ((1.0 if beat[i] > 0 else 0.12) - out_amp[r]) * tau
        K = min(max(yaw_rate * size / max(v[i], 0.9 * size), -2.7), 2.7)            # the body lies along the way it has swum
        lag = size / max(v[i], 0.9 * size)
        spine[r, 0] += (K - spine[r, 0]) * tau
        spine[r, 1] += (spine[r, 0] - spine[r, 1]) * min(dt / (0.17 * lag), 1.0)
        spine[r, 2] += (spine[r, 1] - spine[r, 2]) * min(dt / (0.25 * lag), 1.0)
        out_bend[r] = min(max(0.357 * (spine[r, 0] + spine[r, 1] + spine[r, 2]), -1.0), 1.0)
        out_pamp[r], out_pect[r] = 0.1 + 0.25 * (1 - beat[i]), (out_pect[r] + 1.6 * dt) % 1.0
