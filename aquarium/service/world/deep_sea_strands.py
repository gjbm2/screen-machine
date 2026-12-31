"""The deep sea's siphonophores: limp strings of points that their own swimming bells draw through the water.

They are not bodies with a frame, so swim.py is not for them: a chain of points, each with its mass and the water it carries, that keeps its length,
bends a little stiffly, and is dragged by the water it moves through, more across itself than along (that is how a drawn thread follows its own path).
What moves it: the bells at its front push it along itself, each jet a pulse; the front few bells squirt aside to steer; a small gas float (the small
kind) holds its head up. Then the current and its eddies. The rest of the string goes where it is drawn and carried: the long one's coils are the
way its front has been.

A chain's urges, each with its own clock: the small kind (`fish`) hangs with its threads out, swims a stretch, and bolts from a touch; the long kind
(`rope`) swims along slow bends of ever-changing radius, and drifts. Neither knows of a TV.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world import solids as SO
from aquarium.service.world import swim as W
from aquarium.service.world.flow import at as water_at

fast = SO.fast_for(__file__, "solids.py", "flow.py")
part = SO.part

HANG, SWIM, BOLT = 0, 1, 2
APART = 8
(MODE, LEFT, DX, DY, DZ, BEND, BEND_LEFT, PULSE, HZ, THRUST, SPREAD, DRAWN, HOME, PACE, FELT, FX, FY, FZ, SIZE, PUSH, NCOL) = range(21)
# numbers of a kind: columns of K
(BELLS, RADIUS, MASS, C_ALONG, C_ACROSS, EI_BELLS, EI_STEM, FLOAT, V_SWIM, V_BOLT, DRAW, LET, ALIVE, STEEP, SPREAD_S, SUB, FULL, MOST_BEND, NK) = range(19)


@part
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@part
def _keep(P, first, n, long, w, lam, d, cp):
    """Move the points back so that every link has its length: the links' pulls found all at once (a tridiagonal system), three times over."""
    for _ in range(3):
        for j in range(n - 1):
            a = first + j
            m = 0.0
            for i in range(3):
                d[j, i] = P[a + 1, i] - P[a, i]
                m += d[j, i] ** 2
            m = max(math.sqrt(m), 1e-9)
            for i in range(3):
                d[j, i] /= m
            lam[j] = m - long
        for j in range(n - 1):                                              # (2w) l_j - w c_j l_(j-1) - w c_(j+1) l_(j+1) = how much too long it is
            below = -w * (d[j, 0] * d[j - 1, 0] + d[j, 1] * d[j - 1, 1] + d[j, 2] * d[j - 1, 2]) if j else 0.0
            above = -w * (d[j, 0] * d[j + 1, 0] + d[j, 1] * d[j + 1, 1] + d[j, 2] * d[j + 1, 2]) if j < n - 2 else 0.0
            den = 2.0 * w * 1.0001 - (below * cp[j - 1] if j else 0.0)
            cp[j] = above / den
            lam[j] = (lam[j] - (below * lam[j - 1] if j else 0.0)) / den
        for j in range(n - 3, -1, -1):
            lam[j] -= cp[j] * lam[j + 1]
        for j in range(n - 1):
            a = first + j
            for i in range(3):
                P[a, i] += w * lam[j] * d[j, i]
                P[a + 1, i] -= w * lam[j] * d[j, i]


@fast
def _urges(dt, N, K, kind, P, V, first, count, U, G, H, yband, zfar, sea_face, news):
    """What each means to do. H (kinds, 10): the clocks: hang least most, swim least most, bolt least most, bends' radius least most, how often a bend is changed."""
    for c in range(N.shape[0]):
        S, u, k, h = N[c], U[c], K[kind[c]], H[kind[c]]
        a, b = first[c], first[c] + int(k[BELLS]) - 1
        S[LEFT] -= dt
        S[BEND_LEFT] -= dt
        if S[FELT] > 0 and k[ALIVE] > 0 and S[MODE] != BOLT:                # touched: off, away from it
            S[MODE], S[LEFT] = BOLT, h[4] + u[0] * (h[5] - h[4])
            m = math.sqrt(S[FX] ** 2 + S[FY] ** 2 + S[FZ] ** 2) + 1e-9
            S[DX], S[DY], S[DZ] = S[FX] / m + .3 * G[c, 0], S[FY] / m + .3 * G[c, 1], S[FZ] / m + .3 * G[c, 2]
            news[2] += 1
        S[FELT] = 0.0
        x, y, z = P[a, 0], P[a, 1], P[a, 2]
        if S[LEFT] <= 0:
            if S[MODE] == HANG:
                S[MODE], S[LEFT] = SWIM, h[2] + u[0] * (h[3] - h[2])
                an = 2 * math.pi * u[1]
                S[DX], S[DZ] = math.cos(an), math.sin(an)
                up = _clip(1.4 * (.5 - (y - yband[0]) / (yband[1] - yband[0])) + .5 * G[c, 1], -1.0, 1.0)
                S[DY] = k[STEEP] * up
                news[1] += 1
            else:
                S[MODE], S[LEFT] = HANG, h[0] + u[0] * (h[1] - h[0])
                news[0] += 1
        # the way it means to go now
        if S[MODE] == SWIM and k[ALIVE] == 0:                               # the rope: bends of one radius after another
            if S[BEND_LEFT] <= 0:
                S[BEND_LEFT] = h[8] * (.4 + 1.2 * u[2])
                S[BEND] = (1.0 if u[3] < .5 else -1.0) / (h[6] + u[4] * (h[7] - h[6]))
            an = S[BEND] * k[V_SWIM] * dt
            cs, sn = math.cos(an), math.sin(an)
            S[DX], S[DZ] = cs * S[DX] - sn * S[DZ], sn * S[DX] + cs * S[DZ]
            S[DY] += (k[STEEP] * _clip((S[HOME] - y) / .5, -1.0, 1.0) - S[DY]) * min(dt / 12.0, 1.0)
        if S[MODE] != HANG:
            if z < zfar and S[DZ] < .3:                                     # beyond the lamps' reach: round, back toward them
                S[DZ] += dt / 6.0
            if z > sea_face - .45 and S[DZ] > -.2:                          # the glass ahead, which its bells feel in the water they throw
                S[DZ] -= dt / 1.5 * (1 + 2 * _clip((z - sea_face + .45) / .45, 0.0, 1.0))
        S[HOME] += .01 * math.sqrt(dt) * G[c, 0]
        S[HOME] = _clip(S[HOME], .7 * yband[0], .7 * yband[1])


@fast
def _step(dt, t, N, K, kind, P, V, first, count, F, S, room, balls, ball_v, back, gear, sea_face, deepest):
    """One tick of every chain. balls (m, 4): other animals as balls, x y z r; back (m, 3): the newtons they get from the strings. gear: a box round the set."""
    most = 0
    for c in range(N.shape[0]):
        most = max(most, count[c])
    lam, d, cp, T, A, was = np.empty(most), np.empty((most, 3)), np.empty(most), np.empty((most, 3)), np.empty((most, 3)), np.empty((most, 3))
    U = np.empty((most, 3))
    back[:] = 0.0
    for c in range(N.shape[0]):
        s, k = N[c], K[kind[c]]
        a, n, sub = first[c], count[c], int(k[SUB])
        h = dt / sub
        bells = int(k[BELLS])
        lo, hi = np.full(3, 1e9), np.full(3, -1e9)
        for j in range(a, a + n):
            for i in range(3):
                lo[i], hi[i] = min(lo[i], P[j, i]), max(hi[i], P[j, i])
        # how hard its bells work, how drawn up it is, how far its threads are out
        on = 0.0 if s[MODE] == HANG else 1.0
        pace = k[V_BOLT] if s[MODE] == BOLT else k[V_SWIM] * s[PACE]
        s[THRUST] += (on - s[THRUST]) * min(dt / (.15 if s[MODE] == BOLT else 1.2), 1.0)
        s[DRAWN] += ((k[DRAW] if on else k[LET]) - s[DRAWN]) * min(dt / (.4 if s[MODE] == BOLT else 6.0), 1.0)
        s[SPREAD] += ((0.0 if on else 1.0) - s[SPREAD]) * min(dt / (.5 if s[MODE] == BOLT else k[SPREAD_S]), 1.0)
        s[PULSE] += dt * s[HZ] * (1.8 if s[MODE] == BOLT else 1.0) * (.15 + .85 * s[THRUST])
        long = s[SIZE] * s[DRAWN] / (n - 1)
        m = k[MASS] * s[SIZE] / (n - 1)                                     # a point's mass, the water it carries too
        whole = .5 * W.RHO * (k[C_ALONG] * math.pi * 2 * k[RADIUS] * s[SIZE] + .6 * math.pi * k[RADIUS] ** 2)       # what it meets going along itself, over v squared
        push = whole * pace * pace * s[PUSH]
        for j in range(0, n + APART - 1, APART):                            # the water at every eighth point, once a tick, and evenly between: its eddies are metres wide
            e = min(j, n - 1)
            U[e, 0], U[e, 1], U[e, 2] = water_at(P[a + e, 0], P[a + e, 1], P[a + e, 2], t, 0, F)
            b = j - APART
            for q in range(b + 1, e):
                f = (q - b) / (e - b)
                for i in range(3):
                    U[q, i] = U[b, i] + f * (U[e, i] - U[b, i])
        for _ in range(sub):
            for j in range(n):                                             # the way it lies at each point: head to tail
                p, q = a + max(j - 1, 0), a + min(j + 1, n - 1)
                mm = 0.0
                for i in range(3):
                    T[j, i] = P[q, i] - P[p, i]
                    mm += T[j, i] ** 2
                mm = max(math.sqrt(mm), 1e-9)
                for i in range(3):
                    T[j, i] /= mm
                    A[j, i] = 0.0
            # it bends a little stiffly: more among its bells
            for j in range(1, n - 1):
                ei = (k[EI_BELLS] if j < bells else k[EI_STEM]) / long ** 3
                for i in range(3):
                    f = -ei * (P[a + j - 1, i] - 2 * P[a + j, i] + P[a + j + 1, i])
                    A[j - 1, i] += f
                    A[j, i] -= 2 * f
                    A[j + 1, i] += f
            # its bells: each throws its water back along the string there, the same way or each in its own time (a bolt: all together)
            if s[THRUST] > .01:
                for j in range(1, bells):
                    own = 0.0 if s[MODE] == BOLT else j * .381966
                    ph = (s[PULSE] + own) % 1.0
                    jet = 2.9 * math.sin(math.pi * ph / .55) if ph < .55 else 0.0
                    f = push * s[THRUST] * jet / (bells - 1)
                    for i in range(3):
                        A[j, i] -= f * T[j, i]
                # the front bells squirt aside: they swing the head toward the way it means to go
                mm = math.sqrt(s[DX] ** 2 + s[DY] ** 2 + s[DZ] ** 2) + 1e-9
                wx, wy, wz = s[DX] / mm, s[DY] / mm, s[DZ] / mm
                on_ = -(wx * T[1, 0] + wy * T[1, 1] + wz * T[1, 2])
                sx, sy, sz = wx + on_ * T[1, 0], wy + on_ * T[1, 1], wz + on_ * T[1, 2]
                if on_ < 0:                                                 # it faces away from it: as hard as it can
                    mm = max(math.sqrt(sx * sx + sy * sy + sz * sz), .15)
                    sx, sy, sz = sx / mm, sy / mm, sz / mm
                for j in range(3):
                    A[j, 0] += k[MOST_BEND] * push * s[THRUST] * sx
                    A[j, 1] += k[MOST_BEND] * push * s[THRUST] * sy
                    A[j, 2] += k[MOST_BEND] * push * s[THRUST] * sz
            if k[FLOAT] > 0:                                                # its float; the rest of it a little heavier than the water by as much
                gas = .5 * _clip((s[HOME] - P[a, 1]) / .4, -1.0, 1.0)           # it lets gas out or makes more, as these do, until it hangs at its own depth
                A[0, 1] += k[FLOAT] * (1 + gas)
                for j in range(bells, n):
                    A[j, 1] -= k[FLOAT] / (n - bells)
            for j in range(n):
                q = a + j
                ux, uy, uz = U[j, 0], U[j, 1], U[j, 2]
                # what it meets: along itself skin only, across itself its whole width; taken with the step (it can only slow it)
                vx, vy, vz = V[q, 0] + h * A[j, 0] / m - ux, V[q, 1] + h * A[j, 1] / m - uy, V[q, 2] + h * A[j, 2] / m - uz
                on_ = vx * T[j, 0] + vy * T[j, 1] + vz * T[j, 2]
                ax, ay, az = vx - on_ * T[j, 0], vy - on_ * T[j, 1], vz - on_ * T[j, 2]
                across, size = math.sqrt(ax * ax + ay * ay + az * az), math.sqrt(vx * vx + vy * vy + vz * vz)
                ds = s[SIZE] / (n - 1)
                ca = 1 / (1 + h * (.5 * W.RHO * k[C_ACROSS] * 2 * k[RADIUS] * ds * (across + .004)) / m)
                cl = 1 / (1 + h * (.5 * W.RHO * k[C_ALONG] * math.pi * 2 * k[RADIUS] * ds * (size + .002)) / m)
                V[q, 0], V[q, 1], V[q, 2] = ux + ax * ca + on_ * cl * T[j, 0], uy + ay * ca + on_ * cl * T[j, 1], uz + az * ca + on_ * cl * T[j, 2]
            # what it touches: the glass and the set, and other animals: a stiff damped push, felt
            hit = 1600.0
            for j in range(n):
                q = a + j
                near = hi[2] > sea_face - .05 and P[q, 2] > sea_face - .05
                for i in range(3):
                    if P[q, i] < gear[0, i] or P[q, i] > gear[1, i]:
                        break
                else:
                    near = True
                if near:
                    g, nx, ny, nz, what, _i = SO.nearest_of(P[q, 0], P[q, 1], P[q, 2], room, S, 0)
                    g -= k[RADIUS]
                    if g < 0 and what != SO.STEM:
                        deepest[c] = max(deepest[c], -g)
                        v = V[q, 0] * nx + V[q, 1] * ny + V[q, 2] * nz
                        f = max(-hit * g - 56.0 * v, 0.0) * h
                        V[q, 0] += f * nx
                        V[q, 1] += f * ny
                        V[q, 2] += f * nz
                        s[FELT], s[FX], s[FY], s[FZ] = 1.0, nx, ny, nz
            for o in range(balls.shape[0]):
                reach = balls[o, 3] + k[RADIUS]
                if (balls[o, 0] < lo[0] - reach or balls[o, 0] > hi[0] + reach or balls[o, 1] < lo[1] - reach or balls[o, 1] > hi[1] + reach
                        or balls[o, 2] < lo[2] - reach or balls[o, 2] > hi[2] + reach):
                    continue
                for j in range(n):
                    q = a + j
                    dx, dy, dz = P[q, 0] - balls[o, 0], P[q, 1] - balls[o, 1], P[q, 2] - balls[o, 2]
                    r2 = dx * dx + dy * dy + dz * dz
                    if r2 >= reach * reach:
                        continue
                    r = max(math.sqrt(r2), 1e-6)
                    dx, dy, dz = dx / r, dy / r, dz / r
                    v = (V[q, 0] - ball_v[o, 0]) * dx + (V[q, 1] - ball_v[o, 1]) * dy + (V[q, 2] - ball_v[o, 2]) * dz
                    f = min(max(400.0 * (reach - r) - 24.0 * v, 0.0), 6.0) * h
                    V[q, 0] += f * dx
                    V[q, 1] += f * dy
                    V[q, 2] += f * dz
                    back[o, 0] -= f * m / dt * dx
                    back[o, 1] -= f * m / dt * dy
                    back[o, 2] -= f * m / dt * dz
                    s[FELT], s[FX], s[FY], s[FZ] = 1.0, dx, dy, dz
            for j in range(n):
                q = a + j
                for i in range(3):
                    was[j, i] = P[q, i]
                    P[q, i] += h * V[q, i]
            _keep(P, a, n, long, 1.0, lam, d, cp)
            for j in range(n):
                q = a + j
                for i in range(3):
                    V[q, i] = (P[q, i] - was[j, i]) / h


@fast
def _axes(P, V, first, count, kind, K, R):
    """Each front's axes, columns right, up, tail: the way its bells lie, right side as level as that allows."""
    for c in range(first.shape[0]):
        a, b = first[c], first[c] + int(K[kind[c], BELLS]) - 1
        z = P[b] - P[a]
        z /= max(math.sqrt((z ** 2).sum()), 1e-9)
        x, y = np.empty(3), np.empty(3)
        ux, uy, uz = (0.0, 1.0, 0.0) if abs(z[1]) < .9 else (R[c, 0, 1], R[c, 1, 1], R[c, 2, 1])       # pointing up it keeps the side it had
        if abs(ux * z[0] + uy * z[1] + uz * z[2]) > .99:                                             # that side lies along it (one that begins upright): any other will do
            ux, uy, uz = 0.0, 0.0, 1.0
        x[0], x[1], x[2] = uy * z[2] - uz * z[1], uz * z[0] - ux * z[2], ux * z[1] - uy * z[0]
        x /= max(math.sqrt((x ** 2).sum()), 1e-9)
        y[0], y[1], y[2] = z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]
        for i in range(3):
            R[c, i, 0], R[c, i, 1], R[c, i, 2] = x[i], y[i], z[i]


@fast
def _capsules(P, first, count, every, start, S, V):
    """The strings as moving capsules for the other animals to feel: every `every` links one."""
    j = start
    for c in range(first.shape[0]):
        a, e, n = first[c], every[c], count[c]
        for q in range(0, n - 1, e):
            b = min(q + e, n - 1)
            for i in range(3):
                S.m_a[j, i], S.m_b[j, i], S.m_v[j, i] = P[a + q, i], P[a + b, i], .5 * (V[a + q, i] + V[a + b, i])
            j += 1
    return j


class Strands:
    """Every siphonophore of the scene. `rows`: their species' rows, `lengths` one for each animal, in order."""

    def __init__(self, rows: list[dict], lengths, yband, zfar, region_x, rng):
        self.rng, self.rows = rng, rows
        self.kind = np.concatenate([np.full(r["count"], i, np.int64) for i, r in enumerate(rows)] or [np.zeros(0, np.int64)])
        L = np.asarray(lengths, float)
        n = self.n = len(L)
        K = self.K = np.zeros((max(len(rows), 1), NK))
        H = self.H = np.zeros((max(len(rows), 1), 9))
        for i, r in enumerate(rows):
            q, h = r["strand"], r["habits"]
            rad = q["radius_m"]
            alive = 1.0 if "fish_for_s" in h else 0.0
            K[i] = [q["bells"], rad, 1.7 * W.RHO * np.pi * rad ** 2, .035 if alive else .05, 1.2, 2.0e-6 if alive else 4e-4, 4e-8 if alive else 2.5e-5, q["float_n"], q["swim_m_s"], q["bolt_m_s"],
                    q["stretch"][0], q["stretch"][1], alive, h["steep"], h["spread_s"], 6 if alive else 1, 0, .16 if alive else .22]
            H[i] = [*h.get("fish_for_s", h.get("drift_for_s")), *h["swim_for_s"], *h.get("bolt_for_s", (0, 0)), *h.get("curl_m", (1, 1)), h.get("curl_every_s", 1e9)]
        self.count = np.array([rows[k]["strand"]["points"] for k in self.kind], np.int64)
        self.first = np.concatenate([[0], np.cumsum(self.count)])[:-1].astype(np.int64)
        E = int(self.count.sum())
        self.P, self.V = np.zeros((E, 3)), np.zeros((E, 3))
        self.yband, self.zfar = np.array(yband, float), float(zfar)
        N = self.N = np.zeros((n, NCOL))
        self.R = np.tile(np.eye(3), (n, 1, 1))
        N[:, SIZE], N[:, PULSE], N[:, PACE] = L, rng.uniform(0, 1, n), np.exp(rng.normal(0, .12, n))
        N[:, PUSH] = 1.0
        for c in range(n):
            r, k = rows[self.kind[c]], K[self.kind[c]]
            N[c, HZ] = rng.uniform(*r["strand"]["pulse_hz"])
            x, y, z = rng.uniform(-region_x, region_x), rng.uniform(.6 * yband[0], .6 * yband[1]), rng.uniform(zfar + 1.5, -1.0)
            a = rng.uniform(0, 2 * np.pi)
            N[c, DX], N[c, DZ], N[c, HOME] = np.cos(a), np.sin(a), y
            m = int(self.count[c])
            if k[ALIVE]:                                                    # hanging, threads out
                N[c, MODE], N[c, LEFT], N[c, SPREAD], N[c, DRAWN] = HANG, rng.uniform(0, r["habits"]["fish_for_s"][1]), 1.0, k[LET]
                line = np.stack([np.full(m, x), y - np.linspace(0, L[c] * k[LET], m), np.full(m, z)], 1)
            else:                                                           # along bends such as it swims: what a rope looks like that has swum for an hour
                N[c, MODE], N[c, LEFT], N[c, DRAWN] = SWIM, rng.uniform(10, r["habits"]["swim_for_s"][1]), 1.0
                ds, line, an, at_ = L[c] / (m - 1), np.empty((m, 3)), a + np.pi, np.array([x, y, min(z, -2.2)])
                left = 0.0
                for j in range(m):
                    line[j] = at_
                    if left <= 0:
                        curl, left = rng.choice([-1, 1]) / rng.uniform(*r["habits"]["curl_m"]), rng.uniform(.5, 2.2)
                    out = at_[2] + .5 * np.sin(an) > -.7 or at_[2] + .5 * np.sin(an) < zfar
                    an += ds * (curl if not out else np.copysign(2.2, curl))
                    left -= ds
                    at_ = at_ + ds * np.array([np.cos(an), .12 * np.sin(j * ds * 1.7 + a), np.sin(an)])
                line[:, 2] = np.clip(line[:, 2], zfar - 1, -.5)
            self.P[self.first[c]:self.first[c] + m] = line
        for c in range(n):                                                  # and its links their length
            m, k = int(self.count[c]), K[self.kind[c]]
            for _ in range(30):
                _fit(self.P, int(self.first[c]), m, N[c, SIZE] * N[c, DRAWN] / (m - 1))
        self.every = np.array([10 if K[k, ALIVE] == 0 else 10 for k in self.kind], np.int64)
        self.capsules = int(sum(-(-(m - 1) // e) for m, e in zip(self.count, self.every)))
        self.radii = np.concatenate([np.full(-(-(int(m) - 1) // int(e)), K[k, RADIUS]) for m, e, k in zip(self.count, self.every, self.kind)] or [np.zeros(0)])
        self.deepest, self.news = np.zeros(n), np.zeros(3, np.int64)
        self._front()

    def _front(self):
        _axes(self.P, self.V, self.first, self.count, self.kind, self.K, self.R)

    def live(self, dt, t, F, S, room, balls, ball_v, back, gear, sea_face):
        if not self.n:
            back[:] = 0.0
            return
        _urges(dt, self.N, self.K, self.kind, self.P, self.V, self.first, self.count, self.rng.random((self.n, 5)), self.rng.standard_normal((self.n, 3)), self.H, self.yband,
               self.zfar, sea_face, self.news)
        _step(dt, t, self.N, self.K, self.kind, self.P, self.V, self.first, self.count, F, S, room, balls, ball_v, back, gear, sea_face, self.deepest)
        self._front()

    def tell(self, S, start) -> int:
        return _capsules(self.P, self.first, self.count, self.every, start, S, self.V)

    def points(self, c) -> np.ndarray:
        return self.P[self.first[c]:self.first[c] + self.count[c]]

    def ask(self, kind, what) -> bool:
        who = np.flatnonzero(self.kind == kind)
        if not len(who):
            return False
        i = int(self.rng.choice(who))
        h = self.H[kind]
        if what == "bolt" and self.K[kind, ALIVE]:
            self.N[i, FELT], self.N[i, FX], self.N[i, FY], self.N[i, FZ] = 1.0, *self.rng.normal(size=3)
            return True
        if what in ("swim", "fish"):
            self.N[i, MODE], self.N[i, LEFT] = (SWIM, h[3]) if what == "swim" else (HANG, h[1])
            return True
        return False

    def record(self, who) -> dict:
        """phase: its bells' beat (turns; bell j of the small kind is j x 0.382 turns behind but in a bolt, when amp is over .9); amp: how hard they
        work (.6 swimming, 1 bolting); pamp: how far its threads are out (0..1); bend: how drawn up it is (-1 as short as it gets .. 1 let down)."""
        N, k = self.N[who], self.K[self.kind[who]]
        return dict(phase=N[:, PULSE], amp=N[:, THRUST] * np.where(N[:, MODE] == BOLT, 1.0, .6), pamp=N[:, SPREAD],
                    bend=2 * (N[:, DRAWN] - k[:, DRAW]) / np.maximum(k[:, LET] - k[:, DRAW], 1e-6) - 1)


@fast
def _fit(P, first, n, long):
    _keep(P, first, n, long, 1.0, np.empty(n), np.empty((n, 3)), np.empty(n))
