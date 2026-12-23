"""The sums over neighbours of school.py, one fish at a time, compiled (compiled.py). The rule itself is explained there."""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world.compiled import fast, part, rock

CALM, ALERT, ESCAPE, REST = range(4)
CLOSER = 0.30                       # how much an alarmed group closes up (Sosna 2019: 1.23 to 0.68 lengths)


@fast
def settle(dt, tick, safe, rest_s, active, flown, asleep, steered, alarm, dose, shy, since, state, close, due):
    """Every tick: fear fades, the four states follow it, and whose turn it is to look about: a quarter of the visitors, those in
    flight twice as often, an eighth of the rest."""
    fade, forget, bold = math.exp(-dt / 4), math.exp(-dt), math.exp(-dt / 40)
    for i in range(len(active)):
        since[i] += dt
        alarm[i] *= fade
        dose[i] *= forget
        shy[i] *= bold
        st = state[i]
        if st == ESCAPE and since[i] > 0.5 and close[i] > safe:
            st = REST
        if st == REST and since[i] > rest_s:
            st = CALM
        if st == CALM and alarm[i] > 0.1:
            st = ALERT
        if st == ALERT and alarm[i] <= 0.1:
            st = CALM
        state[i] = st
        n = i + tick
        due[i] = active[i] and not flown[i] and not asleep[i] and (n % 8 == 0 or (steered[i] and (n % 4 == 0 or (st == ESCAPE and n % 2 == 0))))


@fast
def look_out(m, h, pos, yaw, pitch, L, react, menace, mild, stalk, far_off, alarm, hunter, close, gap, away, bolt):
    """How near the nearest hunter h is, in each fish's own measure, for each of m; ``bolt[q]``: near enough to flee."""
    for q in range(len(m)):
        i = m[q]
        best, who, bx, by, bz, bd, nx, ny, nz = np.inf, h[0], 1.0, 0.0, 0.0, np.inf, 0.0, 0.0, 0.0
        for j in h:
            if j == i:
                continue
            c = math.cos(pitch[j])
            sx, sy, sz = math.sin(yaw[j]) * c, math.sin(pitch[j]), -math.cos(yaw[j]) * c
            x, y, z = pos[i, 0] - pos[j, 0], pos[i, 1] - pos[j, 1], pos[i, 2] - pos[j, 2]
            along = min(max(x * sx + y * sy + z * sz, -0.4 * L[j]), 0.5 * L[j])     # from its body, not its middle
            x, y, z = x - along * sx, y - along * sy, z - along * sz
            d = math.sqrt(x * x + y * y + z * z) + 1e-6
            near = d / max(react[i] * menace[j], 1e-6)
            if near < best:
                best, who, bx, by, bz, bd, nx, ny, nz = near, j, x / d, y / d, z / d, d, sx, sy, sz
        hunter[i], close[i], gap[i], away[i, 0], away[i, 1], away[i, 2] = who, best, bd, bx, by, bz
        if best < far_off:
            alarm[i] = max(alarm[i], min(0.3 if mild[who] else 1.0, 0.8 * math.exp(-best)))
        if stalk[who] > 0:
            alarm[i] = max(alarm[i], min(max(1.3 - bd / 3.5, 0.0), 0.75))
        # one that is coming is noticed sooner than one that leaves (Hein 2018)
        bolt[q] = best < 1 + 0.3 * (bx * nx + by * ny + bz * nz) and not mild[who]


@fast
def company(m, near, far, far_ok, most, align, group, pos, yaw, v, alarm, ell, turn, ahead, up):
    """For each fish m[q], of its own kind among ``near`` (nearest first, ``most`` of them at most) and ``far`` (further off,
    attraction only): the turn rate asked, how far ahead they are (-0.8..1.2), how far above."""
    for q in range(len(m)):
        i = m[q]
        sy, cy = math.sin(yaw[i]), math.cos(yaw[i])
        tight = (1 - CLOSER * alarm[i]) * ell[i]
        total = pull = total_near = turned = front_ = above = 0.0
        met = count = 0
        for n in range(near.shape[1] + far.shape[1]):
            close = n < near.shape[1]
            if close:
                j = near[q, n]
                if group[j] != group[i] or met == most:
                    continue
                met += 1
            else:
                j = far[q, n - near.shape[1]]
                if not far_ok[q, n - near.shape[1]]:
                    continue
            dx, dz = pos[j, 0] - pos[i, 0], pos[j, 2] - pos[i, 2]
            d = math.sqrt(dx * dx + dz * dz) + 1e-6
            front, right = (dx * sy - dz * cy) / d, (dx * cy + dz * sy) / d
            f = 1 + front
            total += f
            pull += f * min(d / tight, 4.0) * right
            front_ += f * min(max(d * front / (4 * ell[i]), -1.0), 1.0)
            above += pos[j, 1] - pos[i, 1]
            count += 1
            if close:
                total_near += f
                turned += f * math.sin(yaw[j] - yaw[i])
        total += 1e-6
        turn[q] = v[i] / ell[i] * (pull / total + align * turned / (total_near + 1e-6))
        ahead[q] = min(max(front_ / total, -0.8), 1.2)
        up[q] = above / (count + 1e-6)


@fast
def press(m, near, near_d, group, pos, yaw, alarm, sep, L, client, turn, pace, up):
    """Personal space, from the nearest one only: turn off it, brake or push on, up or down. In units of v / L."""
    for q in range(len(m)):
        i = m[q]
        j = near[q]
        turn[q] = pace[q] = up[q] = 0.0
        if client >= 0 and (i == client or j == client):    # the cleaner and her client
            continue
        close = 1 - CLOSER * alarm[i] if group[j] == group[i] else 1.0
        p = 1 - near_d[q] / (sep[i] * (L[i] + L[j]) * close)
        if p <= 0:
            continue
        dy = pos[j, 1] - pos[i, 1]
        th = math.atan2(pos[j, 0] - pos[i, 0], pos[i, 2] - pos[j, 2]) - yaw[i]
        s = math.sin(th)
        turn[q] = -2 * p * math.copysign(math.sqrt(abs(s)), s)
        pace[q] = -0.5 * p * math.cos(th)
        up[q] = 0.0 if dy == 0 else math.copysign(0.8 * p, -dy)


@fast
def nearest(m, live, pos, near, near_d):
    """The nearest of the ``live`` ones to each fish m[q], in order, into rows m of ``near`` and ``near_d``. ``live`` is in the order
    of x: from its own place in that each looks to both sides, until the difference in x alone is more than the last one's distance."""
    k, n = near.shape[1], len(live)
    p = np.empty((n, 3))
    for a in range(n):
        p[a] = pos[live[a]]
    best, who = np.empty(k), np.empty(k, np.int64)
    for i in m:
        x, y, z = pos[i, 0], pos[i, 1], pos[i, 2]
        best[:], who[:] = np.inf, live[0]
        hi = np.searchsorted(p[:, 0], x)
        lo = hi - 1
        while lo >= 0 or hi < n:
            left = x - p[lo, 0] if lo >= 0 else np.inf
            right = p[hi, 0] - x if hi < n else np.inf
            if left < right:
                a, dx, lo = lo, left, lo - 1
            else:
                a, dx, hi = hi, right, hi + 1
            d = dx * dx
            if d >= best[k - 1]:
                break
            if live[a] == i:
                continue
            dy, dz = p[a, 1] - y, p[a, 2] - z
            d += dy * dy + dz * dz
            if d < best[k - 1]:
                c = k - 1
                while c > 0 and best[c - 1] > d:
                    best[c], who[c] = best[c - 1], who[c - 1]
                    c -= 1
                best[c], who[c] = d, live[a]
        for c in range(k):
            near[i, c], near_d[i, c] = who[c], math.sqrt(best[c])


# ------------------------------------------------------------------ a visit's way through the tank (streams.py)
@part
def _on(s, points, ways, step, length):
    """The point and the direction s metres along a route; beyond an end, straight on."""
    q = min(max(s / step, 0.0), len(points) - 1.001)
    i = int(q)
    f, over = q - i, s - min(max(s, 0.0), length)
    tx, ty, tz = ways[i, 0], ways[i, 1], ways[i, 2]
    return (points[i, 0] * (1 - f) + points[i + 1, 0] * f + tx * over, points[i, 1] * (1 - f) + points[i + 1, 1] * f + ty * over,
            points[i, 2] * (1 - f) + points[i + 1, 2] * f + tz * over, tx, ty, tz, i)


@fast
def on(s, points, ways, sides, step, length, at, way, side):
    for q in range(len(s)):
        at[q, 0], at[q, 1], at[q, 2], way[q, 0], way[q, 1], way[q, 2], i = _on(s[q], points, ways, step, length)
        side[q, 0], side[q, 1] = sides[i, 0], sides[i, 1]


@fast
def progress(m, k, s, points, ways, step, length, pos, yaw, pitch, v, least, secs):
    """How far along the route s[k] each fish m is now: by dead reckoning, then the nearest point near there; at ``least`` so much
    further, or an animal could circle one point of the route for good."""
    for q in range(len(m)):
        i, was = m[q], s[k[q]]
        _, _, _, tx, ty, tz, _ = _on(was, points, ways, step, length)
        c = math.cos(pitch[i])
        nose = c * math.sin(yaw[i]) * tx + math.sin(pitch[i]) * ty - c * math.cos(yaw[i]) * tz
        now = was + max(v[i] * secs * nose, 0.0)
        cx, cy, cz, tx, ty, tz, _ = _on(now, points, ways, step, length)
        off = (pos[i, 0] - cx) * tx + (pos[i, 1] - cy) * ty + (pos[i, 2] - cz) * tz
        s[k[q]] = max(now + min(max(off, -0.2), 0.2), was + least)


@fast
def steer(m, rate, tilt, most, pos, yaw, pitch, v, L, z_most, y_most, pitch_most, reef, rate_goal,
          pitch_goal):
    """What the fish m want, as far as the rock, the glass and the surface ahead of them allow it."""
    for q in range(len(m)):
        i = m[q]
        c, sy, cy = math.cos(pitch[i]), math.sin(yaw[i]), math.cos(yaw[i])
        nx, ny, nz = c * sy, math.sin(pitch[i]), -c * cy
        far = 0.7 * v[i] + 0.6 * L[i]
        z = pos[i, 2] + nz * far
        d, wx, wy, wz = rock(pos[i, 0] + nx * far, pos[i, 1] + ny * far, z, reef)
        if z_most[i] - z < d:
            d, wx, wy, wz = z_most[i] - z, 0.0, 0.0, -1.0
        near = min(max(1 - d / (0.25 + 0.7 * L[i]), 0.0), 1.3)
        right = wx * cy + wz * sy
        side = min(max(2 * right, -1.0), 1.0)
        if abs(right) < 0.3:                                # neither side is better: the one it leans to
            side += near * max(-(wx * nx + wy * ny + wz * nz), 0.0) * (-1 if right < 0 else 1)
        turn = rate[q] * (1 - 0.7 * min(near, 1.0)) + near * most[q] * side
        up = tilt[q] + 0.6 * near * wy - 0.8 * min(max(1 - (y_most[i] - pos[i, 1]) / 0.25, 0.0), 1.0)
        rate_goal[i] = min(max(turn, -most[q]), most[q])
        pitch_goal[i] = min(max(up, -pitch_most[i]), pitch_most[i])
