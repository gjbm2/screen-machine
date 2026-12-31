"""The look round of animals that can stop, compiled: from where each would like to be and what is round it, one wanted velocity. Called by
life.py, which has the names, the units and the habits. It knows nothing of how a body moves, of any one scene, or of where a TV is.

It began as kelp.py's `_wants` and keeps its two cures: a thing does not press on an animal further out than the animal's own chosen place is
from it (or it could never settle there, but would be driven round and round it), and one that goes round a thing keeps to the side it has begun.
What is new is looking along the way: when the straight way is not clear it tries ways a little to either side, above and below, and slower ones,
and takes the gentlest that is. So it turns early and a little, and is not pushed off at the last moment.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit

from aquarium.service.world import solids as SO

fast = SO.fast_for(__file__, "solids.py")            # compiled again when solids.py changes
part = njit(error_model="numpy")

CALM_S = 1.2                 # seconds in which an alarm dies away to a third
SKIN = 0.05                  # lengths: nearer than this to another's skin nobody goes, whoever they are, but the one it means to touch
FAN = np.radians(np.array([25.0, 50.0, 80.0, 120.0]))      # the ways it tries, to either side
TILT = np.radians(35.0)      # and above and below
STICK = 0.25                 # how much better a way on the other side must be, before it changes sides

HANG, STAY = 0, 1            # columns of `flags`


@part
def clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@part
def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


@part
def thick(nx, ny, nz, fx, fy, fz, wide, high):
    """How far a body reaches from its middle line towards (nx, ny, nz): its nose is (fx, fy, fz), it is `wide` to its sides and `high` up and down."""
    h = math.sqrt(fx * fx + fz * fz)
    rx, rz = (-fz / h, fx / h) if h > 1e-6 else (1.0, 0.0)
    ux, uy, uz = -rz * fy, rz * fx - rx * fz, rx * fy                 # right x nose: its back
    a, b = nx * rx + nz * rz, nx * ux + ny * uy + nz * uz
    return math.sqrt((a * wide) ** 2 + (b * high) ** 2)


@part
def between(p, q, a, b, out):
    """How near two straight bodies come (p to q, a to b): the distance, and in `out` the way from the second's nearest point to the first's."""
    d1x, d1y, d1z = q[0] - p[0], q[1] - p[1], q[2] - p[2]
    d2x, d2y, d2z = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    rx, ry, rz = p[0] - a[0], p[1] - a[1], p[2] - a[2]
    aa, ee, f = d1x * d1x + d1y * d1y + d1z * d1z, d2x * d2x + d2y * d2y + d2z * d2z, d2x * rx + d2y * ry + d2z * rz
    c, bb = d1x * rx + d1y * ry + d1z * rz, d1x * d2x + d1y * d2y + d1z * d2z
    den = aa * ee - bb * bb
    s = clip((bb * f - c * ee) / den, 0.0, 1.0) if den > 1e-15 else 0.0
    t = (bb * s + f) / max(ee, 1e-12)
    if t < 0.0:
        t, s = 0.0, clip(-c / max(aa, 1e-12), 0.0, 1.0)
    elif t > 1.0:
        t, s = 1.0, clip((bb - c) / max(aa, 1e-12), 0.0, 1.0)
    out[0], out[1], out[2] = rx + d1x * s - d2x * t, ry + d1y * s - d2y * t, rz + d1z * s - d2z * t
    return math.sqrt(out[0] ** 2 + out[1] ** 2 + out[2] ** 2)


@part
def press(gap, room):
    """How hard something presses on it, 0 from `room` metres off, 2 at its skin and more inside."""
    s = clip(1 - gap / max(room, 1e-6), 0.0, 1.6)
    return s * s + s


@part
def danger(vx, vy, vz, speed, i, X, far, look, radius, room, S, vel, near_n, near_j, near_need, L, pivot, fwd, wide, high):
    """How bad it would be to go this way for the next `look` seconds or until it is there (`far`): 0 clear, about 1 and more for a touch."""
    ux, uy, uz = vx / speed, vy / speed, vz / speed
    reach = min(speed * look, far)
    bad = 0.0
    if radius > 0.0 and reach > 1e-4:
        free = SO.ahead(X[i, 0], X[i, 1], X[i, 2], ux, uy, uz, reach + pivot[i] * L[i], radius, room, S) - pivot[i] * L[i]      # its snout gets there first
        if free < reach:
            bad = 1.3 * (1 - max(free, 0.0) / reach) + .1
    for m in range(near_n):                                             # the others, each where it will be if it goes on as it is
        j = near_j[m]
        worst = 0.0
        for q in range(1, 4):
            tau = look * q / 3
            go = min(speed * tau, reach)
            dx = X[i, 0] + ux * (go + (pivot[i] - .3) * L[i]) - X[j, 0] - vel[j, 0] * tau
            dy = X[i, 1] + uy * (go + (pivot[i] - .3) * L[i]) - X[j, 1] - vel[j, 1] * tau
            dz = X[i, 2] + uz * (go + (pivot[i] - .3) * L[i]) - X[j, 2] - vel[j, 2] * tau
            along = clip(dx * fwd[j, 0] + dy * fwd[j, 1] + dz * fwd[j, 2], -(1 - pivot[j]) * L[j], pivot[j] * L[j])      # the nearest point of its body
            dx, dy, dz = dx - along * fwd[j, 0], dy - along * fwd[j, 1], dz - along * fwd[j, 2]
            d = max(math.sqrt(dx * dx + dy * dy + dz * dz), 1e-6)
            g = d - thick(dx / d, dy / d, dz / d, fwd[j, 0], fwd[j, 1], fwd[j, 2], wide[j], high[j]) - thick(dx / d, dy / d, dz / d, ux, uy, uz, wide[i], high[i])
            if g < near_need[m]:
                worst = max(worst, (1 - max(g, 0.0) / near_need[m]) * (1.25 - .25 * q))
        bad += worst
    return bad


@fast
def look(dt, part_, of, X, fwd, vel, flow, L, pivot, wide, high, rank, kind, room, hovers, spot, go, slack, avoid, after, clear, apart, ahead_s, pace, fastest, easy, slope, flee, pitch, face, S,
         want, head, tip, flags, alarm, scarer, gap, near, crowd_s, senior, close_s, junior, blocked, side):
    """One look round for every `of`-th animal, from number `part_`; dt seconds since each one's last. life.py says what the arrays are."""
    n = X.shape[0]
    hi, ti, hj, tj, vec = np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3)
    near_j, near_need = np.empty(n, np.int64), np.empty(n)
    calm = math.exp(-dt / CALM_S)
    for i in range(part_, n, of):
        Li, fx, fy, fz = L[i], fwd[i, 0], fwd[i, 1], fwd[i, 2]
        alarm[i] *= calm
        yaw = math.atan2(fx, -fz)
        # ---- where it would be
        tx, ty, tz = spot[i, 0] - X[i, 0], spot[i, 1] - X[i, 1], spot[i, 2] - X[i, 2]
        far = math.sqrt(tx * tx + ty * ty + tz * tz)
        if flags[i, HANG] and far > 1.7 * slack[i]:
            flags[i, HANG] = False
        elif not flags[i, HANG] and far < slack[i]:
            flags[i, HANG] = True
            head[i] = yaw                                               # it is there: it stays as it lies
        sp = 0.0 if flags[i, HANG] else min(go[i], 1.5 * far + .15 * go[i])
        if far < 2.5 * Li and alarm[i] < .3 and after[i] < 0:           # close by it goes over to its side fins, sooner if the place lies beside it: a tail only drives it round and round
            sp = min(sp, easy[i] + max(far - .5 * Li, 0.0) * (.15 + .85 * max(math.cos(wrap(math.atan2(tx, -tz) - yaw)), 0.0)))
        vx, vy, vz = tx / max(far, 1e-9) * sp, ty / max(far, 1e-9) * sp, tz / max(far, 1e-9) * sp
        out = math.sqrt(tx * tx + tz * tz)
        curving = sp > 0.0 and abs(ty) > 1.5 * Li and abs(ty) > 1.3 * slope[i] * out and alarm[i] < .3 and face[i] != face[i]
        if curving:                                                     # much height and little way: it comes down (or up) in a loose curve round the place, not like a lift
            to = yaw + clip(wrap(math.atan2(tx, -tz) - yaw), -.25, .25) * clip(out / Li - .5, 0.0, 1.0)
            vx, vy, vz = math.sin(to) * .7 * sp, math.copysign(.5 * sp, ty), -math.cos(to) * .7 * sp
        ax = ay = az = rush = 0.0
        # ---- the others: whom it fears, who is too near, and who will be
        gap[i], near[i] = 9.0, -1
        better, lesser, bgap, lgap, m = -1, -1, 9.0, 9.0, 0
        for c in range(3):
            hi[c], ti[c] = X[i, c] + fwd[i, c] * pivot[i] * Li, X[i, c] - fwd[i, c] * (1 - pivot[i]) * Li
        for j in range(n):
            if j == i or room[j] != room[i]:
                continue
            fear = flee[kind[i], kind[j]]
            dx, dy, dz = X[i, 0] - X[j, 0], X[i, 1] - X[j, 1], X[i, 2] - X[j, 2]
            quick = abs(vel[j, 0]) + abs(vel[j, 1]) + abs(vel[j, 2])
            reach = .7 * (Li + L[j]) + max(fear, apart[i] + ahead_s[i] * (go[i] + .5 * pace[i]), apart[i] + 1.5 * quick, 2.0 * Li)
            if dx * dx + dy * dy + dz * dz > reach * reach:
                continue
            for c in range(3):
                hj[c], tj[c] = X[j, c] + fwd[j, c] * pivot[j] * L[j], X[j, c] - fwd[j, c] * (1 - pivot[j]) * L[j]
            d = between(hi, ti, hj, tj, vec)
            if d < 1e-6:
                vec[0], vec[1], vec[2], d = 0.0, 1.0 if i % 2 else -1.0, 0.0, 1e-6
                ux, uy, uz = vec[0], vec[1], vec[2]
            else:
                ux, uy, uz = vec[0] / d, vec[1] / d, vec[2] / d
            g = d - thick(ux, uy, uz, fx, fy, fz, wide[i], high[i]) - thick(ux, uy, uz, fwd[j, 0], fwd[j, 1], fwd[j, 2], wide[j], high[j])
            if g < gap[i]:
                gap[i], near[i] = g, j
            if fear > 0.0 and g < fear and after[i] != j:               # it fears this one: off, and alarmed
                s = press(g, fear) * 1.2 * pace[i]
                ax, ay, az = ax + ux * s, ay + uy * s, az + uz * s
                scare = min(1.6 * (1 - max(g, 0.0) / fear), 1.0)
                if scare > alarm[i]:
                    alarm[i], scarer[i] = scare, j
            above = rank[j] > rank[i]
            if above and g < bgap:
                better, bgap = j, g
            elif not above and g < lgap:
                lesser, lgap = j, g
            if after[i] == j:                                           # it means to go at this one
                continue
            need = (apart[i] if above else .3 * apart[i]) + SKIN * min(Li, L[j])
            if g < need:                                                # too near already: it eases off, the lower of the two more
                s = press(g, need) * .6 * pace[i]
                ax, ay, az = ax + ux * s, ay + uy * s, az + uz * s
            elif above:                                                 # a better comes at it: it moves aside before that is there, as fast as that needs, also while it hangs
                rx, ry, rz = vel[i, 0] - vel[j, 0], vel[i, 1] - vel[j, 1], vel[i, 2] - vel[j, 2]
                v2, c = rx * rx + ry * ry + rz * rz, vec[0] * rx + vec[1] * ry + vec[2] * rz
                if c < 0.0 and vel[j, 0] ** 2 + vel[j, 1] ** 2 + vel[j, 2] ** 2 > max(.09 * pace[i] ** 2, .25 * v2):      # that one is coming, not it
                    when = min(-c / v2, max(ahead_s[i], 2.0))
                    px, py, pz = vec[0] + rx * when, vec[1] + ry * when, vec[2] + rz * when
                    pd = math.sqrt(px * px + py * py + pz * pz)
                    if pd < .1 * Li:                                    # right at it: across its way, to the side its back is on
                        px, py, pz = ry * fz - rz * fy, rz * fx - rx * fz, rx * fy - ry * fx
                        pd = math.sqrt(px * px + py * py + pz * pz)
                        if pd < .1 * math.sqrt(v2):
                            px, py, pz, pd = 0.0, 1.0, 0.0, 1.0
                        px, py, pz, pd = px / pd * 1e-3, py / pd * 1e-3, pz / pd * 1e-3, 1e-3
                    ox, oy, oz = px / pd, py / pd, pz / pd              # as wide as the two are that way, not as they look head on
                    miss = pd - thick(ox, oy, oz, fwd[j, 0], fwd[j, 1], fwd[j, 2], wide[j], high[j]) - thick(ox, oy, oz, fx, fy, fz, wide[i], high[i])
                    if miss < need:
                        s = min((need - miss) / max(.6 * when, .15), .6 * fastest[i])      # early, not just in time: its body takes a moment to answer
                        rush = max(rush, s)
                        ax, ay, az = ax + ox * s, ay + oy * s, az + oz * s
            near_j[m], near_need[m] = j, max(min(need, .8 * g), SKIN * min(Li, L[j]))
            m += 1
        crowd_s[i] = crowd_s[i] + dt if better >= 0 and bgap < apart[i] else max(crowd_s[i] - 2 * dt, 0.0)
        senior[i] = better
        close_s[i] = close_s[i] + dt if lesser >= 0 and lesser == junior[i] and lgap < 2.0 * Li else 0.0
        junior[i] = lesser
        if not hovers[i]:                                               # one that cannot stop is another part's to steer; it has its senses from here
            continue
        # ---- the set: not nearer than it likes, at its middle, its snout and its tail; but what its own place is beside does not press it off
        need = max(clear[i] * avoid[i], 0.0)
        own = here = 9.0
        keep = 0.0
        if need > 0.0:
            d, nx, ny, nz, _, _ = SO.nearest(spot[i, 0], spot[i, 1], spot[i, 2], room[i], S)
            own = d - thick(nx, ny, nz, fx, fy, fz, wide[i], high[i])
            keep = clip(.8 * own, .1 * need, need)
            for q in range(3):
                at, slim = (0.0, 1.0) if q == 0 else (pivot[i] * Li, .55) if q == 1 else (-.85 * (1 - pivot[i]) * Li, .4)
                d, nx, ny, nz, _, _ = SO.nearest(X[i, 0] + fx * at, X[i, 1] + fy * at, X[i, 2] + fz * at, room[i], S)
                g = d - slim * thick(nx, ny, nz, fx, fy, fz, wide[i], high[i])
                if q == 0:
                    here = d
                if g < keep:
                    s = press(g, keep) * .5 * pace[i]
                    ax, ay, az = ax + nx * s, ay + ny * s, az + nz * s
        # ---- the two together: what presses takes from the haste
        size = math.sqrt(ax * ax + ay * ay + az * az)
        if flags[i, HANG]:
            flags[i, STAY] = size < .4 * pace[i]
            back = .5 * max(far - .5 * slack[i], 0.0) / max(far, 1e-9)     # carried off a little, it leans back toward its place, as it lies
            wx, wy, wz = ax + tx * back, ay + ty * back, az + tz * back
        else:
            flags[i, STAY] = False
            ease = 1 / (1 + size / max(pace[i], 1e-9))
            wx, wy, wz = vx * ease + ax, vy * ease + ay, vz * ease + az
        speed = math.sqrt(wx * wx + wy * wy + wz * wz)
        most = fastest[i] if alarm[i] > .3 or after[i] >= 0 else max(1.25 * max(go[i], pace[i]), rush)
        if speed > most:
            wx, wy, wz, speed = wx * most / speed, wy * most / speed, wz * most / speed, most
        # ---- along the way: if it is not clear, the gentlest way that is
        if speed > .12 * pace[i]:
            ball = 0.0
            if need > 0.0:
                ball = max(min(.5 * (wide[i] + high[i]) + .5 * keep, .85 * here), .002)
            room_ = far if not flags[i, HANG] else speed * ahead_s[i]
            bad = danger(wx, wy, wz, speed, i, X, max(room_, .1 * Li), ahead_s[i], ball, room[i], S, vel, m, near_j, near_need, L, pivot, fwd, wide, high)
            if bad > .08:
                bx, by, bz, best, lean = wx, wy, wz, 3.0 * bad, 0.0
                way, rise = math.atan2(wx, -wz), math.asin(clip(wy / speed, -1.0, 1.0))
                for a in range(-FAN.shape[0], FAN.shape[0] + 1):
                    turn = 0.0 if a == 0 else math.copysign(FAN[abs(a) - 1], a)
                    for b in range(-1, 2):
                        for slow in range(1, 3):
                            if (a == 0 and b == 0 and slow == 1) or (slow == 2 and (b != 0 or abs(a) > 2)):
                                continue
                            sl, v = clip(rise + b * TILT, -1.3, 1.3), speed * (1.0 if slow == 1 else .4)
                            cx, cy, cz = math.sin(way + turn) * math.cos(sl) * v, math.sin(sl) * v, -math.cos(way + turn) * math.cos(sl) * v
                            off = .55 * abs(turn) + .5 * abs(sl - rise) + (.35 if slow == 2 else 0.0)
                            if turn * side[i] < 0:
                                off += STICK
                            if off >= best:
                                continue
                            cost = off + 3.0 * danger(cx, cy, cz, v, i, X, max(room_, .1 * Li), ahead_s[i], ball, room[i], S, vel, m, near_j, near_need, L, pivot, fwd, wide, high)
                            if cost < best:
                                bx, by, bz, best, lean = cx, cy, cz, cost, turn
                if best > 1.9:                                          # nothing is clear: it waits, but for what presses it
                    bx, by, bz = ax, ay, az
                wx, wy, wz = bx, by, bz
                side[i] = lean if lean != 0.0 else side[i]
            else:
                side[i] *= math.exp(-dt / 1.5)
        # ---- is it getting there
        if flags[i, HANG]:
            blocked[i] = 0.0
        else:
            gain = vel[i, 1] * math.copysign(3.0, ty) if curving else (vel[i, 0] * tx + vel[i, 1] * ty + vel[i, 2] * tz) / max(far, 1e-9)
            blocked[i] = blocked[i] + dt if gain < .2 * sp else max(blocked[i] - 2 * dt, 0.0)
        # ---- what it asks of its body: a velocity through the water, a heading, a nose angle
        f = min(dt / (.05 if alarm[i] > .3 or after[i] >= 0 else .14), 1.0)              # eased, so that a new choice is not a jerk
        want[i, 0] += (wx - flow[i, 0] - want[i, 0]) * f
        want[i, 1] += (wy - flow[i, 1] - want[i, 1]) * f
        want[i, 2] += (wz - flow[i, 2] - want[i, 2]) * f
        level = math.sqrt(wx * wx + wz * wz)
        if face[i] == face[i]:                                          # it looks at something: it goes any way with its nose on that
            head[i], tip[i] = face[i], pitch[i]
            flags[i, STAY] = True
        elif flags[i, HANG]:
            tip[i] = pitch[i]
        elif not curving and abs(wy) > 1.3 * slope[i] * level and speed > .15 * pace[i] and alarm[i] < .3:      # steeper than it can point itself: it rows up or down as it lies,
            flags[i, STAY] = True                                       # turning to the way only if there is some way to go
            if out > .7 * Li and level > .1 * pace[i]:
                head[i] = math.atan2(wx, -wz)
            elif abs(wrap(head[i] - yaw)) > .5:
                head[i] = yaw
            tip[i] = clip(.5 * math.atan2(wy, level), -.35, .35)
        elif level > .15 * pace[i]:
            to = math.atan2(wx, -wz)
            if abs(wrap(to - yaw)) > 2.0 and far < .6 * Li and alarm[i] < .3:      # a place close behind it: it backs, it does not turn round for it
                flags[i, STAY] = True
            else:
                head[i] = to
            tip[i] = clip(math.atan2(wy, level), -.7, .7)


@fast
def clear_way(p, to, radius, room, S):
    """Could a ball of `radius` go straight from `p` to each of the places `to` (m, 3)? True for each that can. A place nearer to something than
    that is reached as near as it allows."""
    out = np.zeros(to.shape[0], np.bool_)
    start = SO.nearest(p[0], p[1], p[2], room, S)[0]
    for k in range(to.shape[0]):
        dx, dy, dz = to[k, 0] - p[0], to[k, 1] - p[1], to[k, 2] - p[2]
        d = math.sqrt(dx * dx + dy * dy + dz * dz)
        if d < 1e-6:
            out[k] = True
            continue
        end = SO.nearest(to[k, 0], to[k, 1], to[k, 2], room, S)[0]
        r = min(radius, .9 * start, .9 * end)
        out[k] = r > 0 and SO.ahead(p[0], p[1], p[2], dx / d, dy / d, dz / d, d, r, room, S) > .98 * d
    return out


@fast
def skins(S, m, ways, at, out):
    """Where a line from outside to the middle of solid m, along each of `ways` (k, 3) unit, comes to its skin: the place and the way out there."""
    for k in range(ways.shape[0]):
        ux, uy, uz = ways[k, 0], ways[k, 1], ways[k, 2]
        s = 1.2 * S.big[m]
        for _ in range(60):
            x, y, z = S.c[m, 0] + ux * s, S.c[m, 1] + uy * s, S.c[m, 2] + uz * s
            g, nx, ny, nz = SO._shape(x, y, z, m, S)
            at[k, 0], at[k, 1], at[k, 2], out[k, 0], out[k, 1], out[k, 2] = x, y, z, nx, ny, nz
            if g < 1e-5:
                break
            s -= g


@fast
def floors(x, z, room, S):
    """The bed's height under each of many places."""
    out = np.empty(x.shape[0])
    for k in range(x.shape[0]):
        out[k] = max(SO.floor(x[k], z[k], room, S), S.box[room, 2])
    return out
