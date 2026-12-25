"""The planted view's tetras: up to two hundred small fish that sit, kick and glide, on swim.py. Every number is in aquarium/scene/planted.json.

A tetra does not cruise and does not row: it gives one to three hard beats of the tail, bent toward where it wants to go, and glides until the water has
stopped it, in under a second (Calovi 2018); then it sits, its small side fins fluttering. So it is neither a swim.Motor (a cruiser) nor a body of fins.py
(one that rows): a hundred and twenty of those would cost three times what a whole world may (wip/planted/world.md). What is here:

  the body     swim.Spine's wave and bend on six pieces, one step a tick, in a Swim of its own beside the discus's: nothing else moves it;
  the skin     at Reynolds numbers of 300 to 3000 friction goes as speed to the 1.5 (Blasius), not as its square. That is what stops a glide. swim.py has
               no such drag, so it is given as a push along each piece;
  the kick     `_reflex`: tail and bend come up at once, fall quiet after it, and stay exactly still while it sits, so nothing chatters;
  the choice   `_choose`: along the tank, the way most of its mates face (by chance `follow`), else the way it faces or the other; back to the middle
               of its mates when it is far from them, or to cover; not at a wall, a root or a big fish. So the shoal bunches, drifts and thins by itself. A way is a heading and a slope: never a place, never a speed;
  the touch    `_contact`: springs at its snout, middle and tail against the set, the glass, the big fish and each other. What is left when choosing failed.
               Each piece feels every solid it is in, not only the nearest: in the crook of a bent root a body is pushed out of both pieces at once
               (run 5: with the nearest alone a neon's tail was driven 18 mm into a knee, pushed out of one piece into the other).

An alarm (a big fish close by, or a shadow) makes it kick soon, hard and often and want the others nearer; it fades by itself.
"""
from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np

from aquarium.service.world import fins as FN
from aquarium.service.world import solids as SO
from aquarium.service.world import swim as W

fast = SO.fast_for(__file__, "solids.py")

LAMINAR = 1.33                   # the friction coefficient of a flat skin at these sizes is this over the root of the Reynolds number (Blasius)
NU = 1.0e-6                      # water's kinematic viscosity, m2/s
FRONT, REAR = 1, 4               # the pieces its back and belly fins tip it at
SUBSTEPS = 1                     # of a tick, each 1/60 s: seven to a beat of the tail. Compared with two and four (wip/planted/world.md)
DICE = 8                         # random numbers a choice takes
FAN = np.array([0.0, .45, -.45, .9, -.9, 1.4, -1.4, 2.0, -2.0, 2.6, -2.6, math.pi])     # other ways it may take, the nearest to its first wish first


class Ways(NamedTuple):          # a kind's numbers, a value a fish: what a choice reads
    lo: np.ndarray               # its heights, metres of the world
    hi: np.ndarray
    clear: np.ndarray            # clear water it wants ahead
    alone: np.ndarray            # its third nearest further than this: back to them
    alone_alarmed: np.ndarray
    cover: np.ndarray            # further than this from the set: back to it (0: it does not mind)
    about: np.ndarray            # the chance that it turns round
    stray: np.ndarray
    fear: np.ndarray
    follow: np.ndarray           # the chance that a kick goes the way most of its mates face (a shoal bunches and drifts by this, and thins between)
    mates: np.ndarray            # metres: who counts as its mates


class Mind(NamedTuple):
    head: np.ndarray             # where this kick goes: its heading and its slope
    slope: np.ndarray
    hard: np.ndarray             # 0..1
    bend: np.ndarray             # how far it bends for it: settled when it begins, as a flick is. Steered through the kick, it answered its own beat's wobble
    until: np.ndarray            # the kick lasts to then
    next: np.ndarray             # and the next begins
    alarm: np.ndarray


class Now(NamedTuple):
    yaw: np.ndarray              # as it feels it: evened out over a beat
    pitch: np.ndarray
    rate: np.ndarray
    kick: np.ndarray             # 0..1: how far its muscles are in it
    amp: np.ndarray
    bend: np.ndarray
    phase: np.ndarray
    couple: np.ndarray
    pect: np.ndarray


@SO.part
def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


@SO.part
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@fast
def _choose(who, dice, t, X, yaw, room, L, V, M, S, big):
    """Where the kick goes that each of `who` begins now."""
    n = X.shape[0]
    for a in range(who.shape[0]):
        i = who[a]
        d = dice[a]
        up = (d[0] + d[1] + d[2] - 1.5) * 2 * V.stray[i]                                        # about even round its middle, never far out
        hard = .3 + .7 * d[4] * d[4]
        x, y, z, k = X[i, 0], X[i, 1], X[i, 2], room[i]
        # its three nearest: are they far? And its mates: where they are, and which way they face
        f0, f1, f2, j0, j1, j2 = 9.0, 9.0, 9.0, -1, -1, -1
        face, many, cx, cy, cz = 0.0, 0, 0.0, 0.0, 0.0
        for j in range(n):
            if j == i or room[j] != k:
                continue
            q = math.sqrt((X[j, 0] - x) ** 2 + (X[j, 1] - y) ** 2 + (X[j, 2] - z) ** 2)
            if q < V.mates[i]:
                face += 1.0 if math.sin(yaw[j]) >= 0 else -1.0
                many += 1
                cx, cy, cz = cx + X[j, 0], cy + X[j, 1], cz + X[j, 2]
            if q < f0:
                f0, f1, f2, j0, j1, j2 = q, f0, f1, j, j0, j1
            elif q < f1:
                f1, f2, j1, j2 = q, f1, j, j1
            elif q < f2:
                f2, j2 = q, j
        right = 1.0 if math.sin(yaw[i]) >= 0 else -1.0                                          # along the tank, the way it faces; now and then the other
        if many > 0 and face != 0.0 and d[7] < V.follow[i]:                                    # with its mates: their way
            right = 1.0 if face > 0 else -1.0
        elif d[3] < V.about[i]:
            right = -right
        head = right * math.pi / 2 + up
        want_up = 0.0
        alone = V.alone[i] + (V.alone_alarmed[i] - V.alone[i]) * M.alarm[i]
        if j2 >= 0 and f2 > alone:                                                              # back to them: to the middle of its mates, or of its three nearest
            if many >= 3:
                mx, my, mz = cx / many - x, cy / many - y, cz / many - z
            else:
                mx, my, mz = (X[j0, 0] + X[j1, 0] + X[j2, 0]) / 3 - x, (X[j0, 1] + X[j1, 1] + X[j2, 1]) / 3 - y, (X[j0, 2] + X[j1, 2] + X[j2, 2]) / 3 - z
            head, want_up, hard = math.atan2(mx, -mz) + up, my, max(hard, .4)
        elif V.cover[i] > 0:
            g, gx, gy, gz, _, _ = SO.nearest_of(x, y, z, k, S, 1)
            if g > V.cover[i]:
                head, want_up = math.atan2(-gx, gz) + 1.4 * up, -gy * g
        # its heights
        rise = _clip((V.lo[i] - y) / .08, 0.0, 1.0) - _clip((y - V.hi[i]) / .08, 0.0, 1.0)
        slope = _clip(.35 * rise + 1.5 * want_up + .24 * (d[5] - .5), -.45, .45)
        # a big fish close by: off, and hard
        gb, bx, by, bz, _, _ = SO.nearest_of(x, y, z, k, big, 1)
        if gb < V.fear[i]:
            head, hard, slope = math.atan2(bx, -bz) + 1.5 * up, max(hard, .75), _clip(.6 * by, -.45, .45)
        hard = max(hard, .8 * M.alarm[i])
        # is there room that way? The gentlest change of its wish that has it; if none has, the way with most
        reach = V.clear[i] + (1.0 + 1.6 * hard) * L[i]
        best, most, way, tilt = 9.0, -1.0, head, slope
        flip = 1.0 if d[6] > .5 else -1.0
        for c in range(FAN.shape[0]):
            for b in range(3):
                h, s = head + flip * FAN[c], slope if b == 0 else _clip(slope + (.45 if b == 1 else -.45), -.7, .7)
                nx, ny, nz = math.sin(h) * math.cos(s), math.sin(s), -math.cos(h) * math.cos(s)
                far = min(SO.ahead(x, y, z, nx, ny, nz, reach, .3 * L[i], k, S), SO.ahead(x, y, z, nx, ny, nz, reach, .3 * L[i], k, big))
                cost = abs(FAN[c]) + (.5 if b else 0.0)
                if far >= .98 * reach:
                    if cost < best:
                        best, way, tilt = cost, h, s
                elif best > 8.0 and far - .02 * cost > most:
                    most, way, tilt = far - .02 * cost, h, s
            if best < 8.0:
                break
        if best > 8.0:                                                                          # nowhere clear: a small one
            hard = min(hard, .3)
        M.head[i], M.slope[i], M.hard[i] = way, tilt, hard


@fast
def _reflex(dt, t, fresh, R, xi, L, K, M, N):
    """What each does with its tail, its body and its soft fins. K: hz, soften_s."""
    hz, soften = K[0], K[1]
    for i in range(L.shape[0]):
        kicking = t < M.until[i]
        N.kick[i] += ((1.0 if kicking else 0.0) - N.kick[i]) * min(dt / (.02 if kicking else soften), 1.0)
        if not kicking and N.kick[i] < .01:
            N.kick[i] = 0.0
        yaw, pitch = math.atan2(-R[i, 0, 2], R[i, 2, 2]), math.asin(_clip(-R[i, 1, 2], -1.0, 1.0))
        q = 1.0 if fresh else min(dt * hz, 1.0)                                                 # its heading over a beat; its tipping a tenth of a second late
        N.yaw[i] = _wrap(N.yaw[i] + _wrap(yaw - N.yaw[i]) * q)
        q = 1.0 if fresh else min(dt / .06, 1.0)
        N.pitch[i] += (pitch - N.pitch[i]) * q
        nose_up = R[i, 0, 0] * xi[i, 3] + R[i, 1, 0] * xi[i, 4] + R[i, 2, 0] * xi[i, 5]
        N.rate[i] += (nose_up - N.rate[i]) * q
        on = N.kick[i]
        N.phase[i] = (N.phase[i] + hz * on * dt) % 1.0
        N.amp[i] = on * (.4 + .6 * M.hard[i])
        bend = M.bend[i] if kicking else 0.0
        N.bend[i] += _clip((bend - N.bend[i]) * min(dt / .025, 1.0) if kicking else -N.bend[i] * min(dt / soften, 1.0), -30 * dt, 30 * dt)
        if not kicking and abs(N.bend[i]) < .004:
            N.bend[i] = 0.0
        to = M.slope[i] if kicking or t < M.until[i] + .5 else 0.0                              # up or down in the glide; then level
        ask = _clip(40.0 * (to - N.pitch[i]) - 11.0 * N.rate[i], -60.0, 60.0)
        N.couple[i] += (ask - N.couple[i]) * min(dt / .05, 1.0)
        N.pect[i] = (N.pect[i] + (6.0 + 5.0 * on) * dt) % 1.0


@fast
def _skin(first, per, ns, R, xi, pr, pt, lam, water, couple, turns, L, push):
    """The laminar friction along each piece, and the press of its soft fins: newtons on the pieces, world."""
    push[:] = 0.0
    for i in range(R.shape[0]):
        for a in range(ns):
            e = first + i * per + a
            rx = R[i, 0, 0] * pr[e, 0] + R[i, 0, 1] * pr[e, 1] + R[i, 0, 2] * pr[e, 2]
            ry = R[i, 1, 0] * pr[e, 0] + R[i, 1, 1] * pr[e, 1] + R[i, 1, 2] * pr[e, 2]
            rz = R[i, 2, 0] * pr[e, 0] + R[i, 2, 1] * pr[e, 1] + R[i, 2, 2] * pr[e, 2]
            tx = R[i, 0, 0] * pt[e, 0] + R[i, 0, 1] * pt[e, 1] + R[i, 0, 2] * pt[e, 2]
            ty = R[i, 1, 0] * pt[e, 0] + R[i, 1, 1] * pt[e, 1] + R[i, 1, 2] * pt[e, 2]
            tz = R[i, 2, 0] * pt[e, 0] + R[i, 2, 1] * pt[e, 1] + R[i, 2, 2] * pt[e, 2]
            v = ((xi[i, 0] + xi[i, 4] * rz - xi[i, 5] * ry - water[i, 0]) * tx + (xi[i, 1] + xi[i, 5] * rx - xi[i, 3] * rz - water[i, 1]) * ty
                 + (xi[i, 2] + xi[i, 3] * ry - xi[i, 4] * rx - water[i, 2]) * tz)
            f = -lam[i, a] * math.sqrt(abs(v)) * v
            push[e, 0], push[e, 1], push[e, 2] = f * tx, f * ty, f * tz
        f = couple[i] * turns[i] / (.5625 * L[i])                                               # the two pieces are that far apart: the couple tips it, and pushes nowhere
        for q in range(3):
            push[first + i * per + FRONT, q] += f * R[i, q, 1]
            push[first + i * per + REAR, q] -= f * R[i, q, 1]


@fast
def _contact(dt, first, per, X, R, xi, room, L, mass, wide, high, pr, S, big, bv, stiff, push, now, counts, deepest, safe, asked, slims):
    """Springs, stiff and damped, at every station of a tetra's body, each as thick as the body is there (slims): against the set and the glass (0), a big fish (1),
    another tetra (2). Run 5: felt only at its snout, middle and tail (0.06, 0.44, 1.0 of its length), a root a centimetre thick lay through the body between
    two of them with neither spring touched (test_planted: a cardinal's middle 2.8 mm in a thin root for a second).
    safe, asked: how far from the set it was when that was last asked, and where: until it has gone that far there is nothing to ask."""
    n = X.shape[0]
    P, piece = np.empty((3, 3)), (0, 2, 5)                                                     # tetra against tetra: three pieces each
    feel = np.zeros((6, 6))                                                                     # what one piece touches: set or fish, gap, the way out, which fish
    for i in range(n):
        hit0 = hit1 = False
        k = room[i]
        gap = safe[i] - math.sqrt((X[i, 0] - asked[i, 0]) ** 2 + (X[i, 1] - asked[i, 1]) ** 2 + (X[i, 2] - asked[i, 2]) ** 2)
        if gap < .85 * L[i]:
            gap, _, _, _, _, _ = SO.nearest(X[i, 0], X[i, 1], X[i, 2], k, S)
            safe[i], asked[i, 0], asked[i, 1], asked[i, 2] = gap, X[i, 0], X[i, 1], X[i, 2]
        gab, _, _, _, _, _ = SO.nearest_of(X[i, 0], X[i, 1], X[i, 2], k, big, 1)
        if min(gap, gab) < .85 * L[i]:
            for a in range(per):
                e = first + i * per + a
                rx = R[i, 0, 0] * pr[e, 0] + R[i, 0, 1] * pr[e, 1] + R[i, 0, 2] * pr[e, 2]
                ry = R[i, 1, 0] * pr[e, 0] + R[i, 1, 1] * pr[e, 1] + R[i, 1, 2] * pr[e, 2]
                rz = R[i, 2, 0] * pr[e, 0] + R[i, 2, 1] * pr[e, 1] + R[i, 2, 2] * pr[e, 2]
                slim = slims[a]
                px, py, pz = X[i, 0] + rx, X[i, 1] + ry, X[i, 2] + rz
                m_ = 0
                if gap <= .85 * L[i]:                                                           # the set: the nearest thing, and every other solid it is also in
                    d, ax, ay, az, _, j0 = SO.nearest(px, py, pz, k, S)                         # (in a root's crook, the two pieces of a knee: one spring each)
                    feel[m_, 0], feel[m_, 1], feel[m_, 2], feel[m_, 3], feel[m_, 4] = 0.0, d, ax, ay, az
                    m_ += 1
                    for j in range(S.c.shape[0]):
                        if m_ >= feel.shape[0] - 1:
                            break
                        if j == j0 or S.room[j] != k:
                            continue
                        qx, qy, qz = px - S.c[j, 0], py - S.c[j, 1], pz - S.c[j, 2]
                        if qx * qx + qy * qy + qz * qz > (S.big[j] + .3 * L[i]) ** 2:
                            continue
                        d, ax, ay, az = SO._shape(px, py, pz, j, S)
                        if d < .3 * L[i]:
                            feel[m_, 0], feel[m_, 1], feel[m_, 2], feel[m_, 3], feel[m_, 4] = 0.0, d, ax, ay, az
                            m_ += 1
                if gab <= .85 * L[i]:
                    d, ax, ay, az, _, j = SO.nearest_of(px, py, pz, k, big, 1)
                    feel[m_, 0], feel[m_, 1], feel[m_, 2], feel[m_, 3], feel[m_, 4], feel[m_, 5] = 1.0, d, ax, ay, az, j
                    m_ += 1
                for c_ in range(m_):
                    g, d, ax, ay, az = int(feel[c_, 0]), feel[c_, 1], feel[c_, 2], feel[c_, 3], feel[c_, 4]
                    if g == 0:
                        ux = uy = uz = 0.0
                    else:
                        j = int(feel[c_, 5])
                        ux, uy, uz = bv[j, 0], bv[j, 1], bv[j, 2]
                    side, up = ax * R[i, 0, 0] + ay * R[i, 1, 0] + az * R[i, 2, 0], ax * R[i, 0, 1] + ay * R[i, 1, 1] + az * R[i, 2, 1]
                    past = slim * math.sqrt((side * wide[i]) ** 2 + (up * high[i]) ** 2) + .02 * L[i] - d
                    if past <= 0:
                        continue
                    v = ((xi[i, 0] + xi[i, 4] * rz - xi[i, 5] * ry - ux) * ax + (xi[i, 1] + xi[i, 5] * rx - xi[i, 3] * rz - uy) * ay
                         + (xi[i, 2] + xi[i, 3] * ry - xi[i, 4] * rx - uz) * az)
                    m = .4 * mass[i]
                    kk, cc = m * stiff * stiff, 2 * m * stiff
                    f = max((kk * past - (cc + kk * dt) * v) / (1 + (cc + kk * dt) * dt / m), 0.0)
                    push[e, 0] += f * ax
                    push[e, 1] += f * ay
                    push[e, 2] += f * az
                    if g == 0:
                        hit0, deepest[0] = True, max(deepest[0], past - .02 * L[i])
                    else:
                        hit1, deepest[1] = True, max(deepest[1], past - .02 * L[i])
        for q, hit in ((0, hit0), (1, hit1)):
            if hit:
                if now[i, q] > 15:                                                              # a touch is over when it has been clear a quarter of a second
                    counts[q] += 1
                now[i, q] = 0
            elif now[i, q] < 100:
                now[i, q] += 1
    for i in range(n):                                                                          # each other: two short lines
        for j in range(i + 1, n):
            if room[i] != room[j]:
                continue
            dx, dy, dz, far = X[i, 0] - X[j, 0], X[i, 1] - X[j, 1], X[i, 2] - X[j, 2], .85 * (L[i] + L[j])
            if dx * dx + dy * dy + dz * dz > far * far:
                continue
            best, bi, bj = 9.0, 0, 0
            for a in range(3):
                ea = first + i * per + piece[a]
                for q in range(3):
                    P[a, q] = X[i, q] + R[i, q, 0] * pr[ea, 0] + R[i, q, 1] * pr[ea, 1] + R[i, q, 2] * pr[ea, 2]
            hx = hy = hz = 0.0
            for b in range(3):
                eb = first + j * per + piece[b]
                qx = X[j, 0] + R[j, 0, 0] * pr[eb, 0] + R[j, 0, 1] * pr[eb, 1] + R[j, 0, 2] * pr[eb, 2]
                qy = X[j, 1] + R[j, 1, 0] * pr[eb, 0] + R[j, 1, 1] * pr[eb, 1] + R[j, 1, 2] * pr[eb, 2]
                qz = X[j, 2] + R[j, 2, 0] * pr[eb, 0] + R[j, 2, 1] * pr[eb, 1] + R[j, 2, 2] * pr[eb, 2]
                for a in range(3):
                    d = math.sqrt((P[a, 0] - qx) ** 2 + (P[a, 1] - qy) ** 2 + (P[a, 2] - qz) ** 2)
                    if d < best:
                        best, bi, bj, hx, hy, hz = d, a, b, P[a, 0] - qx, P[a, 1] - qy, P[a, 2] - qz
            past = .8 * (high[i] + high[j]) - best
            if past <= 0 or best < 1e-6:
                continue
            ax, ay, az = hx / best, hy / best, hz / best
            v = (xi[i, 0] - xi[j, 0]) * ax + (xi[i, 1] - xi[j, 1]) * ay + (xi[i, 2] - xi[j, 2]) * az
            m = .4 * mass[i] * mass[j] / (mass[i] + mass[j])
            kk, cc = m * stiff * stiff, 2 * m * stiff
            f = max((kk * past - (cc + kk * dt) * v) / (1 + (cc + kk * dt) * dt / m), 0.0)
            ea, eb = first + i * per + piece[bi], first + j * per + piece[bj]
            push[ea, 0], push[ea, 1], push[ea, 2] = push[ea, 0] + f * ax, push[ea, 1] + f * ay, push[ea, 2] + f * az
            push[eb, 0], push[eb, 1], push[eb, 2] = push[eb, 0] - f * ax, push[eb, 1] - f * ay, push[eb, 2] - f * az
            deepest[2] = max(deepest[2], past)


@fast
def _notice(t, step, part, X, room, fear, M, big, seen):
    """Which of them has just noticed a big fish too near: every fourth of them a tick, by turns."""
    m = 0
    for i in range(part, X.shape[0], step):
        if fear[i] > 0 and t > M.until[i] + .25:
            g, _, _, _, _, _ = SO.nearest_of(X[i, 0], X[i, 1], X[i, 2], room[i], big, 1)
            if g < .7 * fear[i]:
                seen[m] = i
                m += 1
    return m


# ------------------------------------------------------------------------------------------------------------------ all of them

class Tetras:
    """`rows`: the scene's kinds of tetra; `lengths` (n,) metres; `room` (n,) which tank each lives in; `S` the solids.Set of the tanks; `begins`: a place
    and a heading for each, or None: they are dealt."""

    def __init__(self, rows, lengths, room, S: SO.Set, origin, seed: int, night=0.0, big=None, begins=None):
        self.rows, self.S, self.seed = rows, S, seed
        self.L = L = np.ascontiguousarray(lengths, float)
        n = self.n = len(L)
        self.room = np.ascontiguousarray(room, np.int64)
        self.rng = np.random.default_rng([seed, 83])
        self.kind = np.repeat(np.arange(len(rows)), [r["count"] for r in rows])
        self.origin = np.asarray(origin, float)
        b = rows[0]["body"]
        self.sta = np.array(b["stations"], float)
        ns = self.ns = len(self.sta)
        self.p = W.Pieces(np.repeat(np.arange(n), ns))
        self.spine = sp = FN.Coarse(self.p, slice(0, n * ns), n, L, b["swing"], b["pivot"], b["wave"], self.sta, b["depth"], b["wide"], b["tall"], drag=b["drag"],
                                    tail_from=b["tail_from"])
        sp.amp[:] = 0.0
        sp.shape()
        self.high, self.wide = .5 * max(b["tall"]) * L, .5 * max(b["wide"]) * L
        girth = np.maximum(np.array(b["wide"], float) / max(b["wide"]), np.array(b["tall"], float) / max(b["tall"]))
        self.slims = np.maximum(girth, np.where(np.arange(ns) == ns - 1, .6, .5))      # what each station keeps off: its own girth; the snout and the tail tip as before
        self.bend_most = float(b["bend_most"])
        tall, wide, deep = (np.array(b[k], float) for k in ("tall", "wide", "depth"))
        wet = (np.pi * np.sqrt((tall ** 2 + wide ** 2) / 2) + 2 * np.maximum(deep - tall, 0)) * np.gradient(self.sta)
        self.lam = .5 * W.RHO * LAMINAR * math.sqrt(NU) * wet[None] * L[:, None] ** 1.5
        self.turns = np.bincount(self.p.owner, (self.p.mu + self.p.mb) * self.p.r[:, 2] ** 2, n)              # what tipping it moves: itself and the water it carries
        each = lambda f, w=float: np.concatenate([np.full(r["count"], f(r), w) for r in rows])                # noqa: E731
        y0, y1 = S.box[:, 2][self.room], S.box[:, 3][self.room]
        k = self.kick = rows[0]["kick"]
        self.day = np.stack([y0 + each(lambda r, q=q: r["keeps"]["band"][q]) * (y1 - y0) for q in (0, 1)], 1)
        self.dark = np.stack([y0 + each(lambda r, q=q: r["night"]["band"][q]) * (y1 - y0) for q in (0, 1)], 1)
        self.slower = each(lambda r: r["night"]["slower"])
        self.fades = each(lambda r: r["alarm"]["fade_s"])
        self.often = np.array([rows[q]["alarm"]["every_s"] for q in self.kind], float).reshape(-1, 2)
        self.V = Ways(self.day[:, 0].copy(), self.day[:, 1].copy(), each(lambda r: r["keeps"]["clear"]), each(lambda r: r["keeps"]["alone"]), each(lambda r: r["alarm"]["alone"]),
                      each(lambda r: r["keeps"].get("cover") or 0.0), np.full(n, float(k["about"])), np.full(n, float(k["stray"])),
                      each(lambda r: max((v for k, v in r["fears"].items() if k != "_src"), default=0.0)), each(lambda r: r["keeps"].get("follow", 0.0)),
                      each(lambda r: r["keeps"].get("mates", 0.0)))
        z = lambda: np.zeros(n)                                                                               # noqa: E731
        X, yaw = self.deal() if begins is None else begins
        self.M = Mind(yaw.copy(), z(), z(), z(), z(), self.rng.uniform(0, k["every_s"][1], n), z())
        self.N = Now(yaw.copy(), z(), z(), z(), z(), z(), self.rng.uniform(0, 1, n), z(), self.rng.uniform(0, 1, n))
        self.K = np.array([k["hz"], k["soften_s"]], float)
        c, s, o, one = np.cos(yaw), np.sin(yaw), np.zeros(n), np.ones(n)
        self.swim = W.Swim(self.p, X, np.stack([np.stack([c, o, -s], 1), np.stack([o, one, o], 1), np.stack([s, o, c], 1)], 1),
                           righting=sp.mass * W.G * float(b["upright"]) * L)
        self.X, self.R, self.xi = self.swim.X, self.swim.R, self.swim.xi
        self.big = big if big is not None else SO.make(rooms=[{} for _ in range(len(S.box))])
        self.big_v = np.zeros((len(self.big.c), 3))
        self.push, self.now, self.counts, self.deepest = np.zeros((n * ns, 3)), np.full((n, 2), 100, np.int64), np.zeros(3, np.int64), np.zeros(3)
        self._safe, self._asked = np.zeros(n), np.zeros((n, 3))
        self._seen, self._still = np.zeros(n, np.int64), np.zeros((n, 3))
        self._late: list[tuple] = []                              # (when, which): a shadow is seen a moment later by each
        self.substeps = SUBSTEPS
        self.t, self.tick, self.fresh, self.kicks = 0.0, 0, True, 0
        self.set_night(night)

    def deal(self):
        """A place in clear water for each: a loose cloud where the row says it begins, else anywhere at its heights; facing along the tank, either way."""
        n, rng = self.n, self.rng
        X = np.zeros((n, 3))
        for q, r in enumerate(self.rows):
            at, near = np.flatnonzero(self.kind == q), r["keeps"].get("begins")
            for i in at:
                b, o = self.S.box[self.room[i]], self.origin[self.room[i]]
                for _ in range(400):
                    if near:
                        p = o + np.array(near[:3]) + rng.normal(0, 1, 3) * near[3:]
                    else:
                        p = np.array([rng.uniform(b[0] + .05, b[1] - .05), 0.0, rng.uniform(b[4] + .05, b[5] - .05)])
                    p[1] = np.clip(p[1], *self.day[i]) if near else rng.uniform(*self.day[i])
                    mates = X[:i][self.room[:i] == self.room[i]]
                    if SO.nearest_many(p[None], self.room[i:i + 1], self.S)[0][0] > .03 and (not len(mates) or np.linalg.norm(mates - p, axis=1).min() > .035):
                        break
                X[i] = p
        yaw = rng.choice([-1.0, 1.0], n) * np.pi / 2 + rng.normal(0, .4, n)
        return X, yaw

    # -- what a world tells it

    def set_night(self, level: float) -> None:
        self.night = float(level)
        q = self.night
        self.V.lo[:], self.V.hi[:] = (self.day[:, c] * (1 - q) + self.dark[:, c] * q for c in (0, 1))

    def stir(self, who=None, how=1.0, late_s=.25) -> None:
        """Something frightens them, each a moment later than the last."""
        for i in range(self.n) if who is None else who:
            self._late.append((self.t + self.rng.exponential(late_s), int(i), float(how)))
        self._late.sort()

    def time_kicks(self, who) -> None:
        """How long the kick of each lasts from now, and its bend: a beat, more for a hard one, more for one that turns it far."""
        k, M = self.kick, self.M
        to = (M.head[who] - self.N.yaw[who] + np.pi) % (2 * np.pi) - np.pi
        beats = k["beats"][0] + k["beats"][1] * M.hard[who] ** 2 + k["beats_a_radian"] * np.abs(to)
        M.bend[who] = np.clip(k["curl"] * to / beats, -self.bend_most, self.bend_most)         # what a bend turns it goes with the beats it is held for
        M.until[who] = self.t + beats / k["hz"]

    # -- a tick

    def step(self, dt: float, water=None) -> None:
        """`water` (n, 3): the current at each."""
        self.t += dt
        self.tick += 1
        t, M, V, rng = self.t, self.M, self.V, self.rng
        there = self._still if water is None else np.ascontiguousarray(water, float)
        M.alarm[:] *= np.exp(-dt / self.fades)
        while self._late and self._late[0][0] <= t:
            _, i, how = self._late.pop(0)
            M.alarm[i] = max(M.alarm[i], how)
            M.next[i] = min(M.next[i], t)
        m = _notice(t, 4, self.tick % 4, self.X, self.room, V.fear, M, self.big, self._seen)
        if m:
            who = self._seen[:m]
            M.next[who], M.alarm[who] = t, np.maximum(M.alarm[who], .35)
        begin = np.flatnonzero((t >= M.next) & (t >= M.until))
        if len(begin):
            dice = rng.uniform(size=(len(begin), DICE))
            _choose(begin, dice, t, self.X, self.N.yaw, self.room, self.L, V, M, self.S, self.big)
            k, a = self.kick, M.alarm[begin]
            self.time_kicks(begin)
            calm = rng.uniform(*k["every_s"], len(begin)) * (1 + (self.slower[begin] - 1) * self.night)
            upset = self.often[begin, 0] + (self.often[begin, 1] - self.often[begin, 0]) * rng.uniform(size=len(begin))
            M.next[begin] = t + np.where(rng.uniform(size=len(begin)) < 2 * a - .3, upset, calm)
            self.kicks += len(begin)
        h, sp, N = dt / self.substeps, self.spine, self.N
        at = there[self.p.owner]
        for q in range(self.substeps):
            _reflex(h, t - dt + (q + 1) * h, self.fresh, self.R, self.xi, self.L, self.K, M, N)
            self.fresh = False
            sp.phase[:], sp.amp[:], sp.bend[:] = N.phase, N.amp, N.bend
            sp.shape()
            _skin(0, self.ns, self.ns, self.R, self.xi, self.p.r, self.p.t, self.lam, there, N.couple, self.turns, self.L, self.push)
            _contact(h, 0, self.ns, self.X, self.R, self.xi, self.room, self.L, sp.mass, self.wide, self.high, self.p.r, self.S, self.big, self.big_v, 90.0, self.push,
                     self.now, self.counts, self.deepest, self._safe, self._asked, self.slims)
            self.swim.step(h, water=lambda _: at, push=self.push)

    # -- for the wire, the films and the checks

    def state(self, who=slice(None)) -> dict:
        """pect, pamp: its side fins' flutter; it drives no push (they are a millimetre long: what they do for it is hold it where it is)."""
        N = self.N
        return {"phase": N.phase[who], "amp": N.amp[who], "bend": N.bend[who] / self.bend_most, "pect": N.pect[who], "pamp": .35 + .4 * N.kick[who]}

    def lines(self) -> np.ndarray:
        """(n, 17, 3): every body's middle line now in the world, snout to tail tip."""
        x, y, z, _, _ = self.spine.line()
        return np.einsum("bij,bkj->bki", self.R, np.stack([x, y, z], 2) * self.L[:, None, None]) + self.X[:, None, :]

    def controls(self) -> np.ndarray:
        N = self.N
        return np.stack([N.kick, N.amp, N.bend, N.couple], 1)
