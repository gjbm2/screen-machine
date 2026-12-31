"""The school of the open ocean: thousands of sardines, each acting on a few neighbours, on what frightens it, on light and depth. Nothing else.

There is no centre, no shape, no route, no wave and no mood in here. What a fish does, 8 to 15 times a second (`_think`):
- it looks at its seven nearest within sight, poorly behind; lies as they lie, keeps its own room from them, hurries after those ahead;
- where the school thins out on one side it leans to the side where the fish are (`_crowd`: how many there are about, seen a metre or two away).
  In the thick of it there is nothing to lean to, so the school has a skin and no middle, and folds, lobes and streams are free to come;
- it gets out of the way of a large body: off the line that body is on, and round towards its tail;
- it likes a band of depth and a stretch of sea that it knows. Inside, that pulls at nothing. Outside, each by its own measure would rather go back;
- it has a will of its own that wanders.
Then it swims (`_move`, every tick): along its nose, turning no faster than a sardine can, and it banks as it turns. The bank is what flashes.

A start (`_spread`) is a roll and back. Whoever sees a neighbour do it does it too, 0.084 s later, a little weaker each time, and is tired of it for a
while after. The running light is that and nothing more.

From the reef's shoal_core.py: neighbours from a grid, thinking in turns, the late copy of a start. What is new here, and what that core could take
over, is in aquarium/handover/wip/open-ocean/school.md. Interface: aquarium/handover/platform/open-ocean-school.md.

One row a fish in plain arrays; each fish has its own random numbers (`luck`), so the answer does not depend on how many threads share the work.
"""
from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from numba import njit

# What a scene's `school` block may say. Lengths are the fish's own unless metres are said.
ROW = {
    "count": 10000,
    "length": [0.17, 0.21],             # m
    "pace": 1.9,                        # lengths a second, at ease
    "apart": 1.4, "near": 0.80,         # the room it wants, at ease and in fear. To the nearest it then is about 1.2 (anchovy at sea 1.2 +- 0.3, Graves 1977) and 0.7 (Sosna 2019)
    "align": 1.5, "wander": 0.25,       # how much it lies as its neighbours do; its own will
    "follow": 1.0,                      # how much it goes after those ahead of it that draw away
    "notion": 1.5,                      # times a second that somebody in the whole school takes it into its head to go another way
    "gather": 0.25,                     # how much it leans to where the fish are, where they thin out
    "turn": 2.6, "bolt": 9.0,           # rad/s: its quickest turn at ease, and in flight
    "flee": 1.15,                       # m from a hunter's skin at which it gets out of the way (more in front of it, less behind)
    "depth": [0.7, 4.6],                # m under the surface: the band it likes
    "water": [-7.5, 7.5, -12.5, -4.6],  # m, x then z: the stretch of sea it knows
    "shy": 0.10,                        # starts a second in the whole school that nobody can see a cause for
}

SEVEN = 7                   # neighbours it minds
REACH = 1.9                 # it finds them within so many times the usual distance to the nearest
SEEN = 0.85                 # m at which a neighbour's roll is seen
LATE_S = 0.084              # before it is copied (Rosenthal 2015; the shimmer model of PLoS ONE 2023)
ROLL_S = 0.40               # a roll and back
AGAIN_S = 3.2               # and then it is tired of it: real waves come every 3 to 4 s
FAINT = 0.93                # what is left of a start each time it is copied
WALL = 0.45                 # m from the house's wall that no fish wants to pass
BOXES = 240_000
SIGHT = 0.6                 # m: the boxes in which the crowd is counted

fast = njit(cache=True, nogil=True, error_model="numpy", fastmath=True)


@fast
def _rand(luck, i):
    """0..1, from the fish's own numbers (xorshift)."""
    x = luck[i]
    x ^= (x << np.uint32(13)) & np.uint32(0xFFFFFFFF)
    x ^= x >> np.uint32(17)
    x ^= (x << np.uint32(5)) & np.uint32(0xFFFFFFFF)
    luck[i] = x
    return x * 2.3283064e-10


@fast
def _sort(p, h, rate, lo, cell, dim, start, order, key, q):
    """The fish into boxes, and a copy of them box by box (`q`: place, nose, how fast each is turning), so that neighbours lie side by side in memory."""
    boxes = dim[0] * dim[1] * dim[2]
    start[:boxes + 1] = 0
    for i in range(len(p)):
        a = min(max(int((p[i, 0] - lo[0]) / cell), 0), dim[0] - 1)      # whoever is beyond the grid shares its last box
        b = min(max(int((p[i, 1] - lo[1]) / cell), 0), dim[1] - 1)
        c = min(max(int((p[i, 2] - lo[2]) / cell), 0), dim[2] - 1)
        key[i] = (a * dim[1] + b) * dim[2] + c
        start[key[i] + 1] += 1
    for k in range(boxes):
        start[k + 1] += start[k]
    for i in range(len(p) - 1, -1, -1):                                 # from the back: `start` ends as the first of each box
        k = key[i] + 1
        start[k] -= 1
        order[start[k]] = i
    for k in range(boxes):
        start[k] = start[k + 1]
    start[boxes] = len(p)
    for k in range(len(p)):
        i = order[k]
        q[k, 0], q[k, 1], q[k, 2], q[k, 3], q[k, 4], q[k, 5], q[k, 6] = p[i, 0], p[i, 1], p[i, 2], h[i, 0], h[i, 1], h[i, 2], rate[i]


@fast
def _blur(a, b, axis, box):
    """The mean of three along one axis, `a` into `b`, inside `box` (first and last on each axis)."""
    n = a.shape[axis] - 1
    s = 1.0 / 3
    for i in range(box[0], box[1] + 1):
        for j in range(box[2], box[3] + 1):
            if axis == 2:
                for k in range(box[4], box[5] + 1):
                    t = 0.0
                    for m in range(max(k - 1, 0), min(k + 1, n) + 1):
                        t += a[i, j, m]
                    b[i, j, k] = t * s
                continue
            for k in range(box[4], box[5] + 1):
                b[i, j, k] = 0
            at = i if axis == 0 else j
            for m in range(max(at - 1, 0), min(at + 1, n) + 1):
                if axis == 0:
                    for k in range(box[4], box[5] + 1):
                        b[i, j, k] += a[m, j, k] * s
                else:
                    for k in range(box[4], box[5] + 1):
                        b[i, j, k] += a[i, m, k] * s


@fast
def _crowd(p, lo, usual, a, b, box):
    """How thick with fish the water is, as seen from a metre or two away: 1 where they swim at their usual distance."""
    a[box[0]:box[1] + 1, box[2]:box[3] + 1, box[4]:box[5] + 1] = 0      # where they were the last time
    b[box[0]:box[1] + 1, box[2]:box[3] + 1, box[4]:box[5] + 1] = 0
    for c in range(3):
        box[2 * c], box[2 * c + 1] = a.shape[c] - 1, 0
    one = 1.0 / (SIGHT ** 3 * usual)
    for i in range(len(p)):
        x, y, z = (p[i, 0] - lo[0]) / SIGHT - .5, (p[i, 1] - lo[1]) / SIGHT - .5, (p[i, 2] - lo[2]) / SIGHT - .5
        u, v, w = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
        if u < 0 or v < 0 or w < 0 or u > a.shape[0] - 2 or v > a.shape[1] - 2 or w > a.shape[2] - 2:
            continue
        box[0], box[1], box[2], box[3] = min(box[0], u), max(box[1], u + 1), min(box[2], v), max(box[3], v + 1)
        box[4], box[5] = min(box[4], w), max(box[5], w + 1)
        x, y, z = x - u, y - v, z - w
        for e in range(2):
            for f in range(2):
                m = one * (x if e else 1 - x) * (y if f else 1 - y)
                a[u + e, v + f, w] += m * (1 - z)
                a[u + e, v + f, w + 1] += m * z
    for c in range(3):                                                  # as far beyond the outermost as the blur carries
        box[2 * c], box[2 * c + 1] = max(box[2 * c] - 4, 0), min(box[2 * c + 1] + 4, a.shape[c] - 1)
    for axis in range(3):                                               # four narrow means are round; one wide one is a square, and so was the school
        for _ in range(2):
            _blur(a, b, axis, box)
            _blur(b, a, axis, box)


@fast
def _thick(a, x, y, z):
    """`_crowd`'s number at a point, in boxes from its corner."""
    x, y, z = min(max(x - .5, 0.), a.shape[0] - 1.001), min(max(y - .5, 0.), a.shape[1] - 1.001), min(max(z - .5, 0.), a.shape[2] - 1.001)
    u, v, w = int(x), int(y), int(z)
    x, y, z = x - u, y - v, z - w
    return (((a[u, v, w] * (1 - z) + a[u, v, w + 1] * z) * (1 - y) + (a[u, v + 1, w] * (1 - z) + a[u, v + 1, w + 1] * z) * y) * (1 - x)
            + ((a[u + 1, v, w] * (1 - z) + a[u + 1, v, w + 1] * z) * (1 - y) + (a[u + 1, v + 1, w] * (1 - z) + a[u + 1, v + 1, w + 1] * z) * y) * x)


@fast
def _think(first, last, off, every, secs, q, start, order, lo, cell, dim, crowd, corner, hunters, row, L, own, bold, luck, will, fear, rest, near,
           want, pace, shy):
    """What the fish of places `first` to `last` in the sorted list whose turn it is want next: a direction, a speed, and whether they start."""
    apart, close, align, wander, gather, follow, flee, high, low, x0, x1, z0, z1 = row
    who, far = np.empty(SEVEN, np.int64), np.empty(SEVEN)
    fade, much = math.exp(-secs / 1.3), math.sqrt(1 - math.exp(-2 * secs / 1.3))
    calm = math.exp(-secs / 4.0)
    for k in range(first, last):
        i = order[k]
        if (i + off) % every:
            continue
        x, y, z, hx, hy, hz = q[k, 0], q[k, 1], q[k, 2], q[k, 3], q[k, 4], q[k, 5]
        # ---- the nearest seven within sight
        a = min(max(int((x - lo[0]) / cell), 0), dim[0] - 1)
        b = min(max(int((y - lo[1]) / cell), 0), dim[1] - 1)
        c = min(max(int((z - lo[2]) / cell), 0), dim[2] - 1)
        met, most = 0, cell * cell
        for e in range(max(a - 1, 0), min(a + 2, dim[0])):
            for f in range(max(b - 1, 0), min(b + 2, dim[1])):
                box = (e * dim[1] + f) * dim[2]
                for n in range(start[box + max(c - 1, 0)], start[box + min(c + 1, dim[2] - 1) + 1]):
                    dx, dy, dz = q[n, 0] - x, q[n, 1] - y, q[n, 2] - z
                    d2 = dx * dx + dy * dy + dz * dz
                    if d2 >= most or n == k:
                        continue
                    ahead = dx * hx + dy * hy + dz * hz
                    if ahead < 0 and ahead * ahead > .55 * d2:          # behind its tail it sees nothing
                        continue
                    m = min(met, SEVEN - 1)
                    while m > 0 and far[m - 1] > d2:
                        far[m], who[m] = far[m - 1], who[m - 1]
                        m -= 1
                    far[m], who[m] = d2, n
                    met = min(met + 1, SEVEN)
                    if met == SEVEN:
                        most = far[SEVEN - 1]
        room = L[i] * (apart + (close - apart) * fear[i]) * bold[i]
        ax = ay = az = sx = sy = sz = wsum = lead = 0.0
        for m in range(met):
            n, d = who[m], math.sqrt(far[m]) + 1e-6
            dx, dy, dz = (q[n, 0] - x) / d, (q[n, 1] - y) / d, (q[n, 2] - z) / d
            ahead = dx * hx + dy * hy + dz * hz
            w = (1.0 + .7 * ahead) * (1 + 1.5 * min(q[n, 6] / 1.5, 2.))      # one that turns away catches the eye
            ax, ay, az, wsum = ax + w * q[n, 3], ay + w * q[n, 4], az + w * q[n, 5], wsum + w
            own_room = room * (.78 + .50 * ahead * ahead)              # closer side by side than nose to tail
            lead += w * ahead * min(d / own_room - 1, .6)
            if d < own_room:
                s = 2.6 * (1 - d / own_room) ** 1.5
                sx, sy, sz = sx - s * dx, sy - s * dy, sz - s * dz
            elif ahead > 0:
                s = follow * ahead * min(2 * (d / own_room - 1), 1.)
                sx, sy, sz = sx + s * dx, sy + s * dy, sz + s * dz
        near[i] = math.sqrt(far[0]) if met else 9.0
        # ---- its own will, wandering
        for m in range(3):
            will[i, m] = will[i, m] * fade + much * (_rand(luck, i) + _rand(luck, i) + _rand(luck, i) - 1.5) * 2
        wx, wy, wz = wander * will[i, 0], .6 * wander * will[i, 1], wander * will[i, 2]
        if met:
            w = align / wsum
            wx, wy, wz = wx + w * ax + sx, wy + w * ay + sy, wz + w * az + sz
        else:
            wx, wy, wz = wx + .6 * hx, wy + .6 * hy, wz + .6 * hz
        wy -= .22 * hy                                                 # it would rather lie level
        # ---- where the school thins out, to the side where they are
        u, v, w = (x - corner[0]) / SIGHT, (y - corner[1]) / SIGHT, (z - corner[2]) / SIGHT
        thin = 1.05 - _thick(crowd, u, v, w)
        if thin > .1:
            gx = _thick(crowd, u + 1, v, w) - _thick(crowd, u - 1, v, w)
            gy = _thick(crowd, u, v + 1, w) - _thick(crowd, u, v - 1, w)
            gz = _thick(crowd, u, v, w + 1) - _thick(crowd, u, v, w - 1)
            s = gather * min(1.6 * (thin - .1), 1.0) * (1 + .8 * fear[i]) / (math.sqrt(gx * gx + gy * gy + gz * gz) + .02)
            wx, wy, wz = wx + s * gx, wy + s * gy, wz + s * gz
            if met < 3:                                                 # on its own: it makes for one of them that it can see
                n = min(int(_rand(luck, i) * len(q)), len(q) - 1)
                dx, dy, dz = q[n, 0] - x, q[n, 1] - y, q[n, 2] - z
                d = math.sqrt(dx * dx + dy * dy + dz * dz) + .1
                if d < 9:
                    wx, wy, wz = wx + dx / d, wy + dy / d, wz + dz / d
        # ---- the sea it knows and the depth it likes: each its own measure of too far
        own_edge = 1.5 * (bold[i] - 1) * 6
        s = 1 / 2.5
        wx += 1.1 * (min(max((x0 - own_edge - x) * s, 0.), 1.5) - min(max((x - x1 - own_edge) * s, 0.), 1.5))
        wz += 1.1 * (min(max((z0 - own_edge - z) * s, 0.), 1.5) - min(max((z - z1 - .4 * own_edge) * s, 0.), 1.5))
        wy += min(max((low - own_edge - y) * .30, 0.), 1.2) - min(max((y - high - .4 * own_edge) * .9, 0.), 2.0)      # deep is dull, the surface is danger
        speed = own[i] * (1 + .5 * min(max(lead / max(wsum, 1.), -.5), .8))
        # ---- a large body: off the line it is on, and round to its tail (Bartashevich 2024)
        rush, felt = 0.0, 0.0
        for n in range(len(hunters)):
            T = hunters[n]
            dx, dy, dz = x - T[0], y - T[1], z - T[2]
            along = dx * T[3] + dy * T[4] + dz * T[5]
            on = min(max(along, -T[6]), T[6] + .9 * T[8])              # the water it will be in within the second counts as its own
            dx, dy, dz = dx - on * T[3], dy - on * T[4], dz - on * T[5]
            d = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6
            skin = max(d - T[7], 0.0)
            minds = flee * bold[i] * (.75 + .25 * min(max(along / T[6], -1.), 1.)) * math.sqrt(T[9])
            felt = max(felt, T[9] * min(max(2.2 - skin / minds * .55, 0.), 1.0))
            if skin < minds:
                f = 1 - skin / minds
                s = min(2.5 * f, 1.0)
                e = 1.6 / d
                wx = wx * (1 - .85 * s) + s * (e * dx - .8 * T[3]) * 1.5
                wy = wy * (1 - .85 * s) + s * (e * dy - .8 * T[4]) * 1.5
                wz = wz * (1 - .85 * s) + s * (e * dz - .8 * T[5]) * 1.5
                rush = max(rush, f)
                if f > .25 and rest[i] > AGAIN_S and T[8] > .3:
                    shy[i] = min(.35 + .45 * f + .15 * T[8], 1.0) * (1.0 if dx * hz - dz * hx < 0 else -1.0)
        fear[i] = max(fear[i] * calm, felt)
        speed *= 1 + .35 * fear[i] + 2.6 * rush
        # ---- the house's wall is a thing, not a liking
        s = min(max((z + .7 * hz * speed + WALL + .5) * 2., 0.), 3.)
        wz -= s
        flat = math.sqrt(wx * wx + wz * wz) + 1e-6
        wy = min(max(wy, -1.1 * flat), 1.1 * flat)
        s = 1 / math.sqrt(flat * flat + wy * wy)
        want[i, 0], want[i, 1], want[i, 2], pace[i] = wx * s, wy * s, wz * s, speed


@fast
def _spread(t, p, q, start, order, lo, cell, dim, shy, heard, due, rest, side, strong, bold):
    """Who starts now: those that a hunter set off, and those that saw a neighbour do it LATE_S ago. Each start is shown to the fish about it."""
    began = 0
    r = int(math.ceil(SEEN / cell))
    for i in range(len(p)):
        s = shy[i]
        if s == 0 and heard[i] != 0 and t >= due[i]:
            s = heard[i]
        if s == 0:
            continue
        shy[i] = 0
        if heard[i] != 0 and t >= due[i]:
            heard[i] = 0
        if rest[i] < AGAIN_S:
            continue
        rest[i], strong[i], side[i] = 0.0, abs(s), 1.0 if s > 0 else -1.0
        began += 1
        on = abs(s) * FAINT
        x, y, z = p[i]
        a = min(max(int((x - lo[0]) / cell), 0), dim[0] - 1)
        b = min(max(int((y - lo[1]) / cell), 0), dim[1] - 1)
        c = min(max(int((z - lo[2]) / cell), 0), dim[2] - 1)
        for e in range(max(a - r, 0), min(a + r + 1, dim[0])):
            for f in range(max(b - r, 0), min(b + r + 1, dim[1])):
                box = (e * dim[1] + f) * dim[2]
                for n in range(start[box + max(c - r, 0)], start[box + min(c + r, dim[2] - 1) + 1]):
                    j = order[n]
                    if heard[j] != 0 or rest[j] < AGAIN_S:
                        continue
                    dx, dy, dz = q[n, 0] - x, q[n, 1] - y, q[n, 2] - z
                    d = math.sqrt(dx * dx + dy * dy + dz * dz)
                    s = on * (1 - .22 * d / SEEN)
                    if d < SEEN and s > .22 + 1.2 * (bold[j] - .88):    # some hardly mind, some always do
                        heard[j] = s * side[i]
                        due[j] = t + LATE_S * (.7 + 2.5 * abs(bold[j] - 1) + .3 * d / SEEN)
    return began


@fast
def _move(first, last, tick, tock, turn, bolt, high, p, h, v, want, pace, L, rest, side, strong, will, bold, fear, rate, roll, phase, amp, bend, drift):
    """One tick: the nose comes round to where it wants to go, the body goes where the nose points. A calm fish turns its nose on every second
    tick, by twice as much, and only swims on in between; one that rolls or flees, on every one."""
    for i in range(first, last):
        hx, hy, hz = h[i]
        dt = tock
        if rest[i] > 1.5 * ROLL_S and pace[i] < 2.6 * L[i]:
            if (i + tick) & 1:
                p[i, 0] += (hx * v[i] + drift[0]) * dt
                p[i, 1] = min(p[i, 1] + (hy * v[i] + drift[1]) * dt, high)
                p[i, 2] += (hz * v[i] + drift[2]) * dt
                continue
            dt = 2 * tock
        wx, wy, wz = want[i]
        rest[i] += dt
        on = rest[i] < ROLL_S
        if on:                                                          # it shies: to the side and back
            s = .5 * side[i] * strong[i] * (1 if rest[i] < .5 * ROLL_S else -1)
            wx, wz = wx - s * hz, wz + s * hx
        c = wx * hx + wy * hy + wz * hz
        if c < -.2:                                                     # straight back: round by one side, never over
            s = 1.0 if wz * hx - wx * hz >= 0 else -1.0
            if c < -.9:
                s = side[i]
            wx, wy, wz = -s * hz, .3 * wy, s * hx
            c = wx * hx + wy * hy + wz * hz
        tx, ty, tz = wx - c * hx, wy - c * hy, wz - c * hz              # the way the nose has to go
        s = math.sqrt(tx * tx + ty * ty + tz * tz) + 1e-9
        err = math.atan2(s, c)
        most = turn + (bolt - turn) * min(max(pace[i] / (3.0 * L[i]) - 1, 0.) + (.6 if on else 0.), 1.0)
        go = min(err / .16, most)
        rate[i] += (go - rate[i]) * min(dt / .07, 1.0)
        s = min(rate[i] * dt, err) / s
        x, y, z = hx + s * tx, hy + s * ty, hz + s * tz
        y = min(max(y, -.85), .85)
        s = 1 / math.sqrt(x * x + y * y + z * z)
        x, y, z = x * s, y * s, z * s
        yaw = (hx * z - hz * x) / dt                                    # + to the right
        h[i, 0], h[i, 1], h[i, 2] = x, y, z
        quick = pace[i] > v[i]
        v[i] += (pace[i] - v[i]) * min(dt / (.22 if quick else .8), 1.0)
        p[i, 0] += (x * v[i] + drift[0]) * tock
        p[i, 1] = min(p[i, 1] + (y * v[i] + drift[1]) * tock, high)
        p[i, 2] += (z * v[i] + drift[2]) * tock
        bank = .62 * yaw / (1.6 + abs(yaw)) + .13 * min(max(will[i, 1], -2.), 2.)
        if on:
            u = rest[i] / ROLL_S
            bank += side[i] * (.45 + .6 * strong[i]) * 4 * u * (1 - u)
        roll[i] += (bank - roll[i]) * min(dt / .07, 1.0)
        rel = v[i] / L[i]
        phase[i] = (phase[i] + dt * min(1.2 + rel / .75, 9.0)) % 1.0
        amp[i] += (min(.35 + .10 * rel + (.3 if quick else 0.), 1.0) - amp[i]) * min(dt / .15, 1.0)
        bend[i] += (min(max(yaw * .75 / max(rel, 1.5), -1.), 1.) - bend[i]) * min(dt / .09, 1.0)


@fast
def _touch(p, fear, hunters, dt):
    """The last resort: a fish that a body has reached is pushed by its skin (a spindle, thin at both ends). How many were."""
    met = 0
    for i in range(len(p)):
        if fear[i] < .95:
            continue
        for n in range(len(hunters)):
            T = hunters[n]
            dx, dy, dz = p[i, 0] - T[0], p[i, 1] - T[1], p[i, 2] - T[2]
            along = dx * T[3] + dy * T[4] + dz * T[5]
            u = along / T[6]
            if abs(u) >= 1:
                continue
            dx, dy, dz = dx - along * T[3], dy - along * T[4], dz - along * T[5]
            d = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-5
            over = T[7] * (1 - u * u) - d
            if over > 0:
                met += 1
                s = min(over, 2.0 * dt) / d
                p[i, 0], p[i, 1], p[i, 2] = p[i, 0] + s * dx, p[i, 1] + s * dy, p[i, 2] + s * dz
    return met


@fast
def _write(p, h, roll, phase, amp, bend, f4, i2, u2, u1, i1):
    """protocol.REC, without an angle: the half turns come from the nose itself."""
    for i in range(len(p)):
        f4[i, 0], f4[i, 1], f4[i, 2] = -100 * p[i, 2], 100 * p[i, 0], 100 * p[i, 1]
        cp = math.sqrt(max(1 - h[i, 1] * h[i, 1], 1e-9))
        cpp = math.sqrt((1 + cp) / 2)
        sp = h[i, 1] / (2 * cpp)
        c, s = -h[i, 2] / cp, h[i, 0] / cp
        if c > 0:
            cy = math.sqrt((1 + c) / 2)
            sy = s / (2 * cy)
        else:
            sy = math.sqrt((1 - c) / 2) * (1 if s >= 0 else -1)
            cy = s / (2 * sy)
        sr, cr = math.sin(roll[i] / 2), math.cos(roll[i] / 2)
        i2[i, 6] = round((cr * sp * sy - sr * cpp * cy) * 32767)
        i2[i, 7] = round((-cr * sp * cy - sr * cpp * sy) * 32767)
        i2[i, 8] = round((cr * cpp * sy - sr * sp * cy) * 32767)
        i2[i, 9] = round((cr * cpp * cy + sr * sp * sy) * 32767)
        u2[i, 10], u2[i, 11] = int(phase[i] * 65535) & 0xFFFF, 0
        u1[i, 24], u1[i, 25] = round(min(max(amp[i], 0.), 1.) * 255), 0
        i1[i, 26] = round(min(max(bend[i], -1.), 1.) * 127)
        i1[i, 28], i1[i, 29], i1[i, 30] = 0, 0, 0


NOBODY = np.zeros((0, 10))


class School:
    def __init__(self, row: dict | None = None, rng=0, surface: float = 2.2, threads: int = 1, every: int | None = None):
        self.row = r = {**ROW, **(row or {})}
        rng = self.rng = np.random.default_rng(rng)
        n = self.n = int(r["count"])
        f = np.float32
        self.L = rng.uniform(*r["length"], n).astype(f)
        self.size = float(np.mean(r["length"]))
        self.surface = surface
        self.high, self.low = surface - r["depth"][0], surface - r["depth"][1]
        self.every = every or (4 if n <= 4000 else 6)
        self.own = (np.clip(rng.normal(1, .09, n), .75, 1.25) * r["pace"] * self.L).astype(f)
        self.bold = np.clip(rng.normal(1, .07, n), .82, 1.2).astype(f)          # its own measure of things: its room, its fright, how far is too far
        self.luck = rng.integers(1, 2 ** 32 - 1, n, dtype=np.uint32)
        # where they begin: a loose patch somewhere in the water they know, all more or less one way
        x0, x1, z0, z1 = r["water"]
        room = n * 1.35 * (r["apart"] * self.size) ** 3
        half = np.array([2.2, .9, 1.3])
        half *= (room / (4.19 * half.prod())) ** (1 / 3)
        half[1] = min(half[1], .45 * (self.high - self.low))
        q = rng.normal(size=(n, 3))
        q *= (rng.random(n) ** (1 / 3) / np.linalg.norm(q, axis=1))[:, None]
        at = np.array([rng.uniform(.3 * x0, .3 * x1), (self.high + self.low) / 2, (z0 + z1) / 2])
        self.p = (at + q * half).astype(f)
        a = rng.uniform(0, 2 * math.pi) + rng.normal(0, .5, n)
        self.h = np.c_[np.sin(a), np.zeros(n), -np.cos(a)].astype(f)
        self.v, self.want, self.pace = self.own.copy(), self.h.copy(), self.own.copy()
        one = lambda v=0.0: np.full(n, v, f)  # noqa: E731
        self.fear, self.rest, self.near, self.shy, self.heard, self.strong = one(), one(99), one(self.size * r["apart"]), one(), one(), one()
        self.due, self.side = np.zeros(n), rng.choice([-1, 1], n).astype(f)
        self.rate, self.roll, self.phase, self.amp, self.bend = one(), one(), rng.random(n).astype(f), one(.5), one()
        self.will = rng.normal(0, 1, (n, 3)).astype(f)
        # the grid covers the water they know and some way beyond
        self.lo = np.array([x0 - 5, min(self.low, surface - r["depth"][1]) - 3, z0 - 5])
        self.span = np.array([x1 + 5, surface, 0.0]) - self.lo
        self.start, self.order, self.key = np.zeros(BOXES + 1, np.int32), np.zeros(n, np.int32), np.zeros(n, np.int32)
        self.q = np.zeros((n, 7), f)
        self.crowd = np.zeros(np.ceil(self.span / SIGHT).astype(int) + 2, f)
        self._b, self._box = self.crowd.copy(), np.array([0, 0, 0, 0, 0, 0])
        self.usual = 1 / (1.35 * (r["apart"] * self.size) ** 3)
        self.t, self.tick, self.started, self.touched, self.cell = 0.0, 0, 0, 0, 0.0      # touched: fish times ticks against a hunter's skin
        self.threads = threads
        self._pool = ThreadPoolExecutor(threads) if threads > 1 else None
        self.ms = np.zeros(600)

    def yaw(self):
        return np.arctan2(self.h[:, 0], -self.h[:, 2])

    def pitch(self):
        return np.arcsin(np.clip(self.h[:, 1], -1, 1))

    @property
    def lit(self):
        return self.rest

    def startle(self, i: int, strength: float = .5) -> None:
        self.shy[i] = strength * (1 if self.rng.random() < .5 else -1)

    def _all(self, f, *a):
        if self._pool is None:
            return f(0, self.n, *a)
        cut = np.linspace(0, self.n, 4 * self.threads + 1).astype(int)
        list(self._pool.map(lambda k: f(cut[k], cut[k + 1], *a), range(len(cut) - 1)))

    def step(self, dt: float = 1 / 60, hunters=None, water=None) -> None:
        begun = time.perf_counter()
        r = self.row
        T = NOBODY if hunters is None or not len(hunters) else np.ascontiguousarray(hunters, float)
        self.t += dt
        if self.tick % 30 == 0:                                         # the boxes follow how close they swim
            usual = float(np.median(self.near[::7]))
            self.cell = float(np.clip(REACH * usual, 1.2 * self.size, 2.2 * r["apart"] * self.size))
            self.cell = max(self.cell, float((self.span.prod() / (.95 * BOXES)) ** (1 / 3)))
            self.dim = (self.span / self.cell).astype(np.int64) + 1
        _sort(self.p, self.h, self.rate, self.lo, self.cell, self.dim, self.start, self.order, self.key, self.q)
        if self.tick % 6 == 0:
            _crowd(self.p, self.lo, self.usual, self.crowd, self._b, self._box)
        row = (r["apart"] * 1.5, r["near"] * 1.5, r["align"], r["wander"], r["gather"], r["follow"], r["flee"], self.high, self.low, *map(float, r["water"]))
        self._all(_think, self.tick % self.every, self.every, self.every * dt, self.q, self.start, self.order, self.lo, self.cell, self.dim,
                  self.crowd, self.lo, T, row, self.L, self.own, self.bold, self.luck, self.will, self.fear, self.rest, self.near,
                  self.want, self.pace, self.shy)
        if self.rng.random() < r["shy"] * dt:                           # one of them shies at nothing. Most such starts die out near by
            self.startle(int(self.rng.integers(self.n)), float(np.clip(self.rng.gamma(4, .12), .3, 1)))
        if self.rng.random() < r["notion"] * dt:                        # one of them would rather go another way, and means it
            i = int(self.rng.integers(self.n))
            a = math.atan2(self.h[i, 0], -self.h[i, 2]) + self.rng.choice([-1, 1]) * self.rng.uniform(.7, 2.6)
            self.will[i] = 1.6 / max(r["wander"], .05) * self.rng.uniform(.7, 1.5) * np.array([math.sin(a), self.rng.normal(0, 1.4), -math.cos(a)])
        self.started = _spread(self.t, self.p, self.q, self.start, self.order, self.lo, self.cell, self.dim, self.shy, self.heard, self.due,
                               self.rest, self.side, self.strong, self.bold)
        drift = np.zeros(3) if water is None else np.asarray(water, float)
        self._all(_move, self.tick, dt, r["turn"], r["bolt"], self.surface - .12, self.p, self.h, self.v, self.want, self.pace, self.L, self.rest, self.side,
                  self.strong, self.will, self.bold, self.fear, self.rate, self.roll, self.phase, self.amp, self.bend, drift)
        if len(T):
            self.touched += _touch(self.p, self.fear, T, dt)
        self.ms[self.tick % len(self.ms)] = 1e3 * (time.perf_counter() - begun)
        self.tick += 1

    def settle(self, seconds: float, dt: float = 1 / 60) -> None:
        for _ in range(int(seconds / dt)):
            self.step(dt)

    def write(self, rec) -> None:
        """Into protocol.REC rows without numbers of their own."""
        raw = rec.view(np.uint8).reshape(len(rec), 32)
        _write(self.p, self.h, self.roll, self.phase, self.amp, self.bend, raw.view("<f4"), raw.view("<i2"), raw.view("<u2"), raw, raw.view("i1"))

    def report(self) -> dict:
        """How they swim now, for the scene's report and for tests: nothing in the school reads any of it."""
        p = self.p - np.median(self.p, 0)
        flat = np.hypot(p[:, 0], p[:, 2]) + 1e-6
        turning = float(np.mean((self.h[:, 0] * p[:, 2] - self.h[:, 2] * p[:, 0]) / flat))
        near = self.near / self.L
        return {"n": self.n, "order": float(np.linalg.norm(self.h.mean(0))), "turning": turning, "nearest": float(np.median(near)),
                "closest_1pc": float(np.percentile(near, 1)), "lit": int((self.rest < ROLL_S).sum()), "fear": float(self.fear.mean()),
                "middle": np.median(self.p, 0).round(2).tolist(), "size": (np.percentile(self.p, 95, 0) - np.percentile(self.p, 5, 0)).round(1).tolist(),
                "touched": self.touched, "farthest": float(np.linalg.norm(p, axis=1).max()), "speed": float(self.v.mean()), "ms": float(np.median(self.ms[:max(min(self.tick, 600), 1)]))}
