"""Real places to sit: the corals' own surfaces as heights over a patch of reef, and how a small fish lies on them. Compiled loops.

The distance grid (terrain.py) knows a coral as a ball. ``coral_tops.npz`` (tools/coral_tops.py) has every shape as Unreal draws it, seen from
above; here they are stood where reef.json has them, and a fish is let down on to them: of all the ways it could tip, it takes
the one that brings it lowest. That is where a body comes to rest, so belly, fins and coral meet whatever the coral's slope is.
Nobody else's loops are called from here and nobody calls into these, so this file is not among compiled.SOURCES.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world.compiled import fast, part

NOTHING = -99.0
# the underside of the hawkfish (tools/assets_hawkfish.py, SHAPE), body lengths: from snout to tail, its lowest line, the height of its
# widest line, its half width. Fins fold; they do not hold it up
S = np.array([.00, .04, .10, .18, .26, .34, .42, .50, .58, .66, .74, .82, .90, .98])
LOW = np.array([-.014, -.047, -.068, -.085, -.092, -.095, -.092, -.084, -.069, -.053, -.040, -.035, -.050, -.070])
MID = np.array([.000, .010, .022, .040, .052, .052, .048, .044, .037, .030, .022, .012, .010, .010])
WIDE = np.array([.013, .044, .064, .077, .080, .077, .069, .058, .046, .034, .023, .012, .004, .003])


def under() -> np.ndarray:
    """(n, 3): points of the underside: ahead of the middle, to the right, up; body lengths."""
    rows = []
    for s, low, mid, wide in zip(S, LOW, MID, WIDE):
        rows += [(.5 - s, 0.0, low), (.5 - s, .8 * wide, low + .35 * (mid - low)), (.5 - s, -.8 * wide, low + .35 * (mid - low)),
                 (.5 - s, wide + .02, mid), (.5 - s, -wide - .02, mid)]
    return np.array(rows)


UNDER = under()
BELLY = UNDER[(np.arange(len(UNDER)) % 5 < 3) & (UNDER[:, 0] > -0.45)]          # without its sides: enough to find how it tips
SINK = 0.008                    # body lengths that skin and polyps give: a millimetre
LEVEL, UPRIGHT = 0.10, 0.7      # it holds itself up on its fins: what tipping by a radian squared must gain, body lengths
TIPS = np.radians(np.arange(-32, 33, 8.0))


@fast
def plant(H, who, at_x, at_z, cell, top, half, tall, R, foot, scale, number):
    """Stand one coral's map in the patch: each of its cells over as many of the patch's as it covers."""
    side = top.shape[0]
    step = 2 * half / side
    m = int(math.ceil(max(0.5 * step * scale / cell - 0.5, 0.0)))
    for i in range(side):
        for j in range(side):
            if top[i, j] == 0:
                continue
            u, v, h = ((i + 0.5) * step - half) * scale, ((j + 0.5) * step - half) * scale, (top[i, j] - 1) / 254.0 * tall * scale
            x = foot[0] + R[0, 0] * u + R[0, 1] * h + R[0, 2] * v
            y = foot[1] + R[1, 0] * u + R[1, 1] * h + R[1, 2] * v
            z = foot[2] + R[2, 0] * u + R[2, 1] * h + R[2, 2] * v
            a, b = int(math.floor((x - at_x) / cell)), int(math.floor((z - at_z) / cell))
            for p in range(max(a - m, 0), min(a + m + 1, H.shape[0])):
                for q in range(max(b - m, 0), min(b + m + 1, H.shape[1])):
                    if y > H[p, q]:
                        H[p, q], who[p, q] = y, number


@part
def _high(H, at_x, at_z, cell, x, z):
    p, q = int(math.floor((x - at_x) / cell)), int(math.floor((z - at_z) / cell))
    return H[p, q] if 0 <= p < H.shape[0] and 0 <= q < H.shape[1] else NOTHING


@part
def _rest(H, at_x, at_z, cell, x, z, yaw, L, pitch, roll, U):
    """How high the middle of the body is when it comes to rest there in that attitude."""
    sy, cy, sp, cp, sr, cr = math.sin(yaw), math.cos(yaw), math.sin(pitch), math.cos(pitch), math.sin(roll), math.cos(roll)
    y = NOTHING
    for k in range(len(U)):
        f, r, u = U[k, 0] * L, U[k, 1] * L, U[k, 2] * L
        side, up = r * cr + u * sr, u * cr - r * sr          # roll > 0: its right side down
        on, up = f * cp - up * sp, f * sp + up * cp
        y = max(y, _high(H, at_x, at_z, cell, x + on * sy + side * cy, z - on * cy + side * sy) - up)
    return y - SINK * L


@part
def _seat(H, at_x, at_z, cell, x, z, yaw, L, U):
    """(height, pitch, roll) at rest: the lowest of all it could tip to."""
    best, p, r = 99.0, 0.0, 0.0
    for t in TIPS:
        y = _rest(H, at_x, at_z, cell, x, z, yaw, L, t, 0.0, BELLY) + LEVEL * L * t * t
        if y < best:
            best, p = y, t
    q = p
    for t in (-0.18, -0.09, 0.09, 0.18):
        y = _rest(H, at_x, at_z, cell, x, z, yaw, L, q, t, BELLY) + (LEVEL * q * q + UPRIGHT * t * t) * L
        if y < best:
            best, r = y, t
    for t in (q - 0.07, q - 0.035, q + 0.035, q + 0.07):
        y = _rest(H, at_x, at_z, cell, x, z, yaw, L, t, r, BELLY) + (LEVEL * t * t + UPRIGHT * r * r) * L
        if y < best:
            best, p = y, t
    return _rest(H, at_x, at_z, cell, x, z, yaw, L, p, r, U), p, r


@fast
def seats(H, who, at_x, at_z, cell, place, yaws, L, U, out):
    """For every place (x, z) and yaw a row: x, y, z, yaw, pitch, roll, held (0..1: how much of its belly the coral carries, with something
    under the breast, something further back, and close to it along half its length), hollow (metres that what is round it stands over its middle), over (metres its
    middle is above what is round it), coral."""
    n = 0
    for a in range(len(place)):
        x, z = place[a]
        for yaw in yaws:
            y, pitch, roll = _seat(H, at_x, at_z, cell, x, z, yaw, L, U)
            sy, cy, sp, cp, sr, cr = math.sin(yaw), math.cos(yaw), math.sin(pitch), math.cos(pitch), math.sin(roll), math.cos(roll)
            front = back = 0.0
            row, bare = -1, 9                                   # of the nine places along the body: those with nothing close under them
            for k in range(len(U)):
                s = 0.5 - U[k, 0]
                if k % 5 > 2 or not 0.17 < s < 0.83:
                    continue
                f, r, u = U[k, 0] * L, U[k, 1] * L, U[k, 2] * L
                side, up = r * cr + u * sr, u * cr - r * sr
                on, up = f * cp - up * sp, f * sp + up * cp
                to_x, to_z = x + on * sy + side * cy, z - on * cy + side * sy
                p, q = int(math.floor((to_x - at_x) / cell)), int(math.floor((to_z - at_z) / cell))
                if not (0 <= p < H.shape[0] and 0 <= q < H.shape[1]) or who[p, q] < 0:
                    continue                                    # the rock is known only roughly: only the corals' own shapes count as holding it
                gap = y + up - H[p, q]
                near = max(0.0, 1.0 - max(gap, 0.0) / (0.05 * L))
                if gap < 0.13 * L:
                    bare -= k // 5 != row
                    row = k // 5
                if s < 0.45:
                    front += near
                else:
                    back += near
            high = wall = 0.0
            for m in range(16):
                t = m * math.pi / 8
                for far in (0.55, 0.9):
                    h = _high(H, at_x, at_z, cell, x + far * L * math.cos(t), z + far * L * math.sin(t))
                    high += min(max(h - y, -0.2), 0.2) / 32
                    wall += min(max(h - y, 0.0), 0.12) / 32
            p, q = int(math.floor((x - at_x) / cell)), int(math.floor((z - at_z) / cell))
            out[n] = (x, y, z, yaw, pitch, roll, min(front / 3, 1.0) * min(back / 2, 1.0) * min(1.0, 0.22 * (9 - bare)), wall, -high, float(who[p, q]))
            n += 1


@fast
def spare(H, at_x, at_z, cell, way, L, U, out):
    """For each row (x, y, z, yaw, pitch, roll) of a way: metres between the body and what is under it (under 0: in it)."""
    for n in range(len(way)):
        x, y, z, yaw, pitch, roll = way[n]
        out[n] = y - _rest(H, at_x, at_z, cell, x, z, yaw, L, pitch, roll, U)


@fast
def hidden(H, at_x, at_z, cell, eye, p, out):
    """Whether a coral or the rock of the patch stands between the eye and each of p."""
    for n in range(len(p)):
        dx, dy, dz = eye[0] - p[n, 0], eye[1] - p[n, 1], eye[2] - p[n, 2]
        far = math.sqrt(dx * dx + dy * dy + dz * dz)
        out[n] = False
        d = 0.02
        while d < min(far, 2.0):
            if _high(H, at_x, at_z, cell, p[n, 0] + dx * d / far, p[n, 2] + dz * d / far) > p[n, 1] + dy * d / far + 0.004:
                out[n] = True
                break
            d += cell


# what the loop below keeps of each fish: how long it has sat still (0..1), its head, tail beat and breath; what it is told: to, hid, abed, length, still
SETTLED, TURNED, BEAT, BREATH, TO, HID, ABED, LONG, STILL = range(9)
HEAD = 1 / 0.157                        # curvature at the neck for a radian of the head, with -0.37 of it behind to keep the tail still


@fast
def part_round(i, active, flown, pos, base, yaw, L, dt, most):
    """Those that drift into one that sits go round it: eased aside and up, the more the nearer, by ``most`` metres a second at most.
    A cloud's fish keep off their nearest neighbour only, which is hardly ever this one."""
    for a in range(len(pos)):
        if not active[a] or flown[a]:
            continue
        for h in i:
            x, y, z = pos[a, 0] - pos[h, 0], pos[a, 1] - pos[h, 1], pos[a, 2] - pos[h, 2]
            r = 1.7 * (0.17 * L[h] + 0.20 * min(L[a], 0.3) + 0.008)
            if abs(x) > r + 0.3 * L[h] or abs(z) > r + 0.3 * L[h] or abs(y) > r:
                continue
            sx, sz = math.sin(yaw[h]), -math.cos(yaw[h])
            along = min(max(x * sx + z * sz, -0.3 * L[h]), 0.3 * L[h])
            x, z = x - along * sx, z - along * sz
            d = math.sqrt(x * x + y * y + z * z) + 1e-6
            if d < r:
                q = 1 - d / r
                push = most * dt * q * q * (3 - 2 * q)
                up = max(y / d, 0.0) + 0.35
                s = push / math.sqrt((x * x + z * z) / (d * d) + up * up)
                for c, by in ((0, s * x / d), (1, s * up), (2, s * z / d)):
                    base[a, c] += by
                    pos[a, c] += by


@fast
def pose(M, D, i, dt, height, w, k, ax, az, angle, pos, base, yaw, pitch, roll, v, phase, amp, pect, pamp, K, bend, f_high):
    """What is drawn of each fish now, from where it should be (``D``: x y z yaw pitch roll v fold amp k0 k1 k2) and the water."""
    for n in range(len(i)):
        m, d, a, L = M[n], D[n], i[n], M[n, LONG]
        m[SETTLED] += ((1.0 if m[STILL] else 0.0) - m[SETTLED]) * 0.07
        m[TURNED] += (m[TO] - m[TURNED]) * 0.16
        # the water: it leans with it, braces its fins, and its tail gives
        push = 0.5 * height * w * math.sin(k * (ax * d[0] + az * d[2]) - angle)
        sy, cy = math.sin(d[3]), math.cos(d[3])
        ahead, across = push * (ax * sy - az * cy), push * (ax * cy + az * sy)
        m[BREATH] = (m[BREATH] + dt * (3.2 if m[ABED] else 5.2)) % (2 * math.pi)           # GUESS: 0.8 breaths a second, half that asleep
        calm = m[SETTLED] * (0.5 if m[HID] else 1.0)
        fold = d[7] + calm * (0.9 * ahead + 0.035 * math.sin(m[BREATH] + 1.0))
        turn = HEAD * m[TURNED] * m[SETTLED]
        m[BEAT] = (m[BEAT] + dt * (min(d[6] / (0.62 * L), f_high[a]) if d[6] > 0.2 * L else (2.6 if d[8] > 0 else 0.0))) % 1.0
        for c in range(3):
            pos[a, c] = base[a, c] = d[c]
        yaw[a], v[a], phase[a], amp[a] = d[3], d[6], m[BEAT], d[8]
        pitch[a] = d[4] + calm * (0.10 * ahead + 0.004 * math.sin(m[BREATH]))
        roll[a] = d[5] + calm * 0.35 * across
        pect[a], pamp[a] = 0.25 if fold >= 0 else 0.75, min(abs(fold), 1.0)
        K[a, 0], K[a, 1], K[a, 2] = d[9] + turn, d[10] - 0.37 * turn, d[11] + calm * 2.2 * across
        bend[a] = 0.357 * (K[a, 0] + K[a, 1] + K[a, 2])
