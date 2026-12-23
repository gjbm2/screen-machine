"""Prototype, second half: the bodies, the shed rings, the strands. See bell.py."""
import math

import numba
import numpy as np

from bell import (ARM, ARM_N, DS, M, N, PTS, RING, RINGS, TENT, TENT_N, add_ring, at, bell_step, fast, REST, TUNE, ring_flow)

NU = 1.0e-6
LIFE = 7.0                                      # seconds for a shed ring to lose most of its strength


@fast
def rows(a, k):
    return a[k]


@fast
def body_step(i, S, dt, q, w, shape, pos, vel, R, om, phase, rate, D, turn, rings, prev, C):
    """One animal: water at its bell, the bell, what it does to the body, and the rings. S: per-animal numbers
    [strength, wave, uneven, lead, sink]. rings [RINGS, RING]; prev [3]: last volume, whether closing, seconds since a ring was let go."""
    rad = 0.5 * D[i]
    T = 1.0 / rate[i]
    ax = R[i, 1]
    flow = np.zeros((N, 2))
    # the water at the pieces from its own rings, as if all round alike
    mid = np.zeros((N, 2))
    for j in range(N):
        for m in range(M):
            mid[j, 0] += 0.5 * (shape[i, m, j, 0] + shape[i, m, j + 1, 0]) / M
            mid[j, 1] += 0.5 * (shape[i, m, j, 1] + shape[i, m, j + 1, 1]) / M
    for k in range(1, RINGS):                   # not the one still forming: its push is the jet's, below
        g = rings[i, k]
        if abs(g[7]) < 1e-9:
            continue
        z0 = (g[0] - pos[i, 0]) * ax[0] + (g[1] - pos[i, 1]) * ax[1] + (g[2] - pos[i, 2]) * ax[2]
        way = g[3] * ax[0] + g[4] * ax[1] + g[5] * ax[2]
        for j in range(N):
            o, u = ring_flow(mid[j, 0] * rad, (mid[j, 1] * rad - z0) * way, g[6], g[7], g[8])
            flow[j, 0] += o * T / rad
            flow[j, 1] += u * way * T / rad
    U = np.empty(3)
    for c in range(3):
        U[c] = (vel[i] @ R[i, c]) * T / rad
    omb = np.empty(2)
    omb[0], omb[1] = om[i, 0] * T, om[i, 1] * T
    h = dt * rate[i]
    phase[i] += h
    F1, Fx, Fz, Tx, Tz, Da, Dl, Dt = bell_step(q[i], w[i], phase[i], S[i, 3], S[i, 1], S[i, 0], S[i, 2], U, omb, flow, h, 3, shape[i], C)
    # volume under the bell, and how fast it is pressed out
    V = 0.0
    rim = 0.0; low = 0.0
    tx = tz = 0.0
    for m in range(M):
        for j in range(N):
            r = 0.5 * (shape[i, m, j, 0] + shape[i, m, j + 1, 0])
            V += r * r * (shape[i, m, j, 1] - shape[i, m, j + 1, 1]) * math.pi / M
        rim += shape[i, m, N, 0] / M
        low += shape[i, m, N, 1] / M
        phi = m * 2 * math.pi / M
        tx += shape[i, m, N, 1] * math.cos(phi) * 2 / M              # the tilt of the rim's plane
        tz += shape[i, m, N, 1] * math.sin(phi) * 2 / M
    Q = (prev[i, 0] - V) / h if prev[i, 0] > 0 else 0.0
    prev[i, 0] = V
    jet = C[9] * Q * abs(Q) / (math.pi * rim * rim)
    if jet < 0:
        jet *= C[10]                            # refilling is drawn from all round, not from below
    mass = C[11]                                # bell and the water that goes with it, in radii cubed
    U1 = (U[1] * mass + h * (F1 + Da * U[1] + jet + C[13] * rings[i, 1, 7] * T / (rad * rad) - S[i, 4])) / (mass + h * (Da + C[12] * abs(U[1])))
    U0 = (U[0] * mass + h * (Fx + Dl * U[0])) / (mass + h * (Dl + 0.8))
    U2 = (U[2] * mass + h * (Fz + Dl * U[2])) / (mass + h * (Dl + 0.8))
    inertia = 1.1
    omb[0] = (omb[0] * inertia + h * (Tx + Dt * omb[0])) / (inertia + h * (Dt + 1.6))
    omb[1] = (omb[1] * inertia + h * (Tz + Dt * omb[1])) / (inertia + h * (Dt + 1.6))
    for c in range(3):
        vel[i, c] = (U0 * R[i, 0, c] + U1 * R[i, 1, c] + U2 * R[i, 2, c]) * rad / T
        pos[i, c] += vel[i, c] * dt
    om[i, 0], om[i, 1] = omb[0] / T, omb[1] / T
    # turn: om[1] tips the axis away from +side (speed along the axis per radius out along R0), om[0] along R2
    e = R[i, 1] - dt * (om[i, 1] * R[i, 0] + om[i, 0] * R[i, 2])
    e /= math.sqrt(e @ e)
    f = R[i, 0] - (R[i, 0] @ e) * e
    f /= math.sqrt(f @ f)
    R[i, 1] = e; R[i, 0] = f; R[i, 2] = np.cross(e, f) * -1.0

    # ---- the rings: 0 grows at the rim while closing, 1 under the bell while opening
    n = e - 0.7 * (tx * R[i, 0] + tz * R[i, 2])
    n /= math.sqrt(n @ n)
    rim_v = 0.0
    for m in range(M):
        a = 0.0; s = 0.0
        for j in range(N):
            a += q[i, m, j]
            s += w[i, m, j]
        rim_v += s / M
    beat = phase[i] - math.floor(phase[i])
    closing = beat < 0.5 and (Q > 0.10 or (prev[i, 1] > 0.5 and Q > -0.05))      # once begun, until the bell really turns: one ring a beat
    speed = Q / (math.pi * rim * rim) * rad / T                     # mean speed through the mouth, m/s
    A, B = rings[i, 0], rings[i, 1]
    prev[i, 2] += dt
    if closing:
        # a short stroke's ring: diameter x speed / pi from starting at rest, and half the speed squared as it goes on
        # (slug model with Krueger's 2005 over-pressure), a third stronger here so that it reads
        A[7] += dt * 0.5 * speed * abs(speed)
        A[7] = max(A[7], 0.42 * 2 * rim * rad * speed)
        A[6] = 1.04 * rim * rad
        A[8] = 0.20 * rad
        d = (low - 0.10) * rad
        for c in range(3):
            A[c] = pos[i, c] + d * e[c]
            A[3 + c] = -n[c]
        prev[i, 1] = 1.0
        B[7] *= math.exp(-dt / (0.35 * T))                          # the ring under the bell is pushed out with it and cancels
    elif prev[i, 1] > 0.5:
        # let it go: the oldest slot takes it
        k = 2 + int(prev[i, 3]) % (RINGS - 2)
        prev[i, 3] += 1
        rings[i, k] = A
        A[7] = 0.0
        prev[i, 1] = 0.0
        prev[i, 2] = 0.0
    if not closing:
        grow = max(-speed, 0.0) * 2 * rim * rad * 0.9
        if grow > B[7]:
            B[7] += (grow - B[7]) * min(1.0, dt / (0.12 * T))
        else:
            B[7] *= math.exp(-dt / (0.9 * T))
        B[6] = 0.66 * rim * rad
        B[8] = 0.22 * rad
        d = (low + 0.10) * rad
        for c in range(3):
            B[c] = pos[i, c] + d * e[c]
            B[3 + c] = n[c]


@fast
def rings_step(rings, dt, drift):
    """The shed rings ride their own and each other's water: four points of each are carried, and a circle is fitted back."""
    A = rings.shape[0]
    new = rings.copy()
    p = np.empty((4, 3)); f = np.empty(3)
    for i in range(A):
        for k in range(2, RINGS):
            g = rings[i, k]
            if g[7] < 1e-7:
                new[i, k, 7] = 0.0
                continue
            n = g[3:6]
            f[:] = 0.0
            f[0 if abs(n[0]) < 0.8 else 2] = 1.0
            s = f @ n
            for c in range(3):
                f[c] -= s * n[c]
            f /= math.sqrt(f @ f)
            t = np.cross(n, f)
            for a in range(4):
                sg = 1.0 if a < 2 else -1.0
                d = f if a % 2 == 0 else t
                for c in range(3):
                    p[a, c] = g[c] + sg * g[6] * d[c]
            own = g[7] / (4 * math.pi * g[6]) * (math.log(8 * g[6] / g[8]) - 0.5)
            for a in range(4):
                v0, v1, v2 = drift[0] + own * n[0], drift[1] + own * n[1], drift[2] + own * n[2]
                for b in range(A):
                    for l in range(RINGS):
                        o = rings[b, l]
                        if (b == i and l == k) or abs(o[7]) < 1e-7:
                            continue
                        dx, dy, dz = o[0] - g[0], o[1] - g[1], o[2] - g[2]
                        if dx * dx + dy * dy + dz * dz > 16 * o[6] * o[6]:
                            continue
                        x, y, z = at(p[a, 0], p[a, 1], p[a, 2], o)
                        v0 += x; v1 += y; v2 += z
                p[a, 0] += v0 * dt; p[a, 1] += v1 * dt; p[a, 2] += v2 * dt
            x, y = p[0] - p[2], p[1] - p[3]
            c = (p[0] + p[1] + p[2] + p[3]) * 0.25
            nn = np.cross(x, y)
            nn /= math.sqrt(nn @ nn)
            new[i, k, 0:3] = c
            new[i, k, 3:6] = nn
            new[i, k, 6] = min(0.25 * (math.sqrt(x @ x) + math.sqrt(y @ y)), 1.6 * g[6])
            new[i, k, 7] = g[7] * math.exp(-dt / LIFE * (1 + 0.5 * (g[8] / g[6]) * 4))
            new[i, k, 8] = math.sqrt(g[8] * g[8] + dt * (4 * NU + 0.010 * g[6] * g[6]))
    rings[:, 2:] = new[:, 2:]


@fast
def cubic(a, b, c, d, f):
    return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))


@fast
def roots(i, shape, pos, R, D, root, way):
    """Where each strand starts, and the way it leaves."""
    rad = 0.5 * D[i]
    for s in range(TENT + ARM):
        if s < TENT:
            m = (s + 0.35 * ((s * 7) % 3 - 1)) * M / TENT
            k = N
        else:
            m = ((s - TENT) + 0.5) * M / ARM
            k = 1
        b = int(math.floor(m)); fr = m - b
        v = np.empty(4)
        for c in range(2):
            v[c] = cubic(shape[i, (b - 1) % M, k, c], shape[i, b % M, k, c], shape[i, (b + 1) % M, k, c], shape[i, (b + 2) % M, k, c], fr)
            v[2 + c] = cubic(shape[i, (b - 1) % M, k - 1, c], shape[i, b % M, k - 1, c], shape[i, (b + 1) % M, k - 1, c], shape[i, (b + 2) % M, k - 1, c], fr)
        phi = m * 2 * math.pi / M
        cp, sp = math.cos(phi), math.sin(phi)
        r, y = v[0], v[1]
        tr, ty = v[0] - v[2], v[1] - v[3]
        if s >= TENT:
            r = 0.10; y -= 0.40; tr = 0.30; ty = -1.0                       # from the mouth, under the gel
        l = math.sqrt(tr * tr + ty * ty) + 1e-9
        tr /= l; ty /= l
        for c in range(3):
            o = cp * R[i, 0, c] + sp * R[i, 2, c]
            root[s, c] = pos[i, c] + rad * (r * o + y * R[i, 1, c])
            way[s, c] = tr * o + ty * R[i, 1, c]


@fast
def strands_step(i, dt, X, V, seg, bend, curl, clock, root, way, uw, sink, tau):
    """Strands of one animal. X, V [3, PTS] float32; uw [3, PTS] the water there. Carried by the water, then pulled back to
    length from the tip up (so the drag on the tail straightens what is above it) and from the root down."""
    k = 0
    ac, al = 1 - math.exp(-dt / tau), 1 - math.exp(-dt / (2 * tau))
    P = np.empty((32, 3)); O = np.empty((32, 3))
    for s in range(TENT + ARM):
        n = TENT_N if s < TENT else ARM_N
        L = seg[s]
        st = bend[s]
        for j in range(n):
            for c in range(3):
                O[j, c] = X[c, k + j]
        for c in range(3):
            P[0, c] = root[s, c]
        for j in range(1, n):
            a, b = max(j - 1, 0), min(j + 1, n - 1)
            t0, t1, t2 = O[b, 0] - O[a, 0], O[b, 1] - O[a, 1], O[b, 2] - O[a, 2]
            l = math.sqrt(t0 * t0 + t1 * t1 + t2 * t2) + 1e-9
            t0 /= l; t1 /= l; t2 /= l
            e0, e1, e2 = uw[0, k + j] - V[0, k + j], uw[1, k + j] - sink - V[1, k + j], uw[2, k + j] - V[2, k + j]
            m = e0 * t0 + e1 * t1 + e2 * t2
            P[j, 0] = O[j, 0] + dt * (V[0, k + j] + ac * (e0 - m * t0) + al * m * t0)
            P[j, 1] = O[j, 1] + dt * (V[1, k + j] + ac * (e1 - m * t1) + al * m * t1)
            P[j, 2] = O[j, 2] + dt * (V[2, k + j] + ac * (e2 - m * t2) + al * m * t2)
        for sweep in range(2):
            for j in range(n - 1, 1, -1):               # from the tip up, each end giving half
                d0, d1, d2 = P[j, 0] - P[j - 1, 0], P[j, 1] - P[j - 1, 1], P[j, 2] - P[j - 1, 2]
                l = math.sqrt(d0 * d0 + d1 * d1 + d2 * d2) + 1e-9
                g = 0.5 * (l - L) / l
                P[j, 0] -= g * d0; P[j, 1] -= g * d1; P[j, 2] -= g * d2
                P[j - 1, 0] += g * d0; P[j - 1, 1] += g * d1; P[j - 1, 2] += g * d2
        w0, w1, w2 = way[s, 0], way[s, 1], way[s, 2]
        for j in range(1, n):                           # from the root down: straight on from the piece before, as stiff as it is there
            b = st * math.exp(-(j - 1) / 2.0) + (0.03 if s < TENT else 0.16)
            # its own curl: a bend whose side goes slowly round along the strand and with time
            z0 = curl[s] * math.cos(0.55 * j + 1.7 * s + 0.35 * clock); z1 = curl[s] * math.sin(0.55 * j + 1.7 * s + 0.35 * clock)
            h = 1.0 / math.sqrt(w0 * w0 + w1 * w1 + 1e-6)
            f0, f1 = -w1 * h, w0 * h                    # one way square to it; the other is their product
            g0, g1, g2 = -w2 * f1, w2 * f0, w0 * f1 - w1 * f0
            w0, w1, w2 = w0 + z0 * f0 + z1 * g0, w1 + z0 * f1 + z1 * g1, w2 + z1 * g2
            d0, d1, d2 = P[j, 0] - P[j - 1, 0], P[j, 1] - P[j - 1, 1], P[j, 2] - P[j - 1, 2]
            l = L / (math.sqrt(d0 * d0 + d1 * d1 + d2 * d2) + 1e-9)
            d0 = d0 * l * (1 - b) + b * L * w0; d1 = d1 * l * (1 - b) + b * L * w1; d2 = d2 * l * (1 - b) + b * L * w2
            l = 1 / (math.sqrt(d0 * d0 + d1 * d1 + d2 * d2) + 1e-9)
            w0, w1, w2 = d0 * l, d1 * l, d2 * l
            P[j, 0] = P[j - 1, 0] + L * w0; P[j, 1] = P[j - 1, 1] + L * w1; P[j, 2] = P[j - 1, 2] + L * w2
        for j in range(n):
            for c in range(3):
                V[c, k + j] = (P[j, c] - O[j, c]) / dt
                X[c, k + j] = P[j, c]
        k += n


@fast
def under(X, V, shape, pos, R, rad, dt):
    """No arm goes through its own bell: a point inside the bell's width is kept below the under sheet."""
    for k in range(TENT * TENT_N + 1, PTS):
        h = r2 = 0.0
        s0 = X[0, k] - pos[0]; s1 = X[1, k] - pos[1]; s2 = X[2, k] - pos[2]
        h = (s0 * R[1, 0] + s1 * R[1, 1] + s2 * R[1, 2]) / rad
        r2 = (s0 * s0 + s1 * s1 + s2 * s2) / (rad * rad) - h * h
        r = math.sqrt(max(r2, 0.0))
        a = (s0 * R[0, 0] + s1 * R[0, 1] + s2 * R[0, 2]); b = (s0 * R[2, 0] + s1 * R[2, 1] + s2 * R[2, 2])
        m = int(math.floor(math.atan2(b, a) / (2 * math.pi) * M + 0.5)) % M
        for j in range(N):
            if shape[m, j + 1, 0] >= r:
                f = (r - shape[m, j, 0]) / max(shape[m, j + 1, 0] - shape[m, j, 0], 1e-6)
                f = min(max(f, 0.0), 1.0)
                u = (j + f) / N
                y = shape[m, j, 1] + f * (shape[m, j + 1, 1] - shape[m, j, 1]) - 0.30 * max(1 - u ** 2.4, 0.0) ** 0.8 - 0.10
                if h > y:
                    p = (h - y) * rad * 0.35
                    for c in range(3):
                        X[c, k] -= p * R[1, c]
                        V[c, k] -= 0.5 * p * R[1, c] / dt * 0.2
                break


@fast
def step(dt, A, S, q, w, shape, pos, vel, R, om, phase, rate, D, rings, prev, X, V, seg, bend, curl, uw, drift, C):
    turn = 0.0
    for i in range(A):
        body_step(i, S, dt, q, w, shape, pos, vel, R, om, phase, rate, D, turn, rings, prev, C)
        for c in range(3):
            pos[i, c] += drift[c] * dt
    rings_step(rings, dt, drift)
    root = np.empty((TENT + ARM, 3)); way = np.empty((TENT + ARM, 3))
    g = np.empty(RING, np.float32)
    for i in range(A):
        roots(i, shape, pos, R, D, root, way)
        for c in range(3):
            uw[i, c, :] = drift[c]
        for b in range(A):
            for k in range(RINGS):
                o = rings[b, k]
                if o[7] < 1e-7:
                    continue
                if b != i:
                    dx, dy, dz = o[0] - pos[i, 0], o[1] - pos[i, 1], o[2] - pos[i, 2]
                    if dx * dx + dy * dy + dz * dz > 6.25 * D[i] * D[i]:
                        continue
                for c in range(RING):
                    g[c] = o[c]
                add_ring(X[i, 0], X[i, 1], X[i, 2], uw[i, 0], uw[i, 1], uw[i, 2], g)
        strands_step(i, dt, X[i], V[i], seg[i], bend[i], curl[i], phase[i] / rate[i], root, way, uw[i], 0.002, 0.06)
        under(X[i], V[i], shape[i], pos[i], R[i], 0.5 * D[i], dt)


class World:
    def __init__(self, A, seed=1, D=(0.12, 0.2), spread=(0.0, 0.0, 0.0)):
        r = np.random.default_rng(seed)
        self.A = A
        self.D = r.uniform(*D, A)
        self.rate = 0.50 * (self.D / 0.16) ** -0.5 * r.uniform(0.9, 1.1, A)
        self.phase = r.uniform(0, 1, A)
        self.S = np.zeros((A, 5))
        self.S[:, 0] = r.uniform(0.9, 1.1, A)
        self.S[:, 1] = 0.06; self.S[:, 2] = 0.08
        self.S[:, 3] = r.uniform(0, 2 * np.pi, A); self.S[:, 4] = 0.05
        self.q = np.tile(REST, (A, M, 1)); self.w = np.zeros((A, M, N))
        self.shape = np.zeros((A, M, N + 1, 2))
        a = np.cumsum(REST)
        self.shape[:, :, 1:, 0] = np.cumsum(DS * np.cos(a)); self.shape[:, :, 1:, 1] = -np.cumsum(DS * np.sin(a))
        self.pos = r.uniform(-1, 1, (A, 3)) * np.asarray(spread); self.vel = np.zeros((A, 3))
        ax = r.normal(0, 0.35, (A, 3)); ax[:, 1] = 1
        ax /= np.linalg.norm(ax, axis=1, keepdims=True)
        f = np.cross(ax, [0, 0, 1.0]); f /= np.linalg.norm(f, axis=1, keepdims=True)
        self.R = np.stack([f, ax, -np.cross(ax, f)], 1)
        self.om = np.zeros((A, 2)); self.rings = np.zeros((A, RINGS, RING)); self.prev = np.zeros((A, 4))
        self.rings[:, :, 6] = 0.05; self.rings[:, :, 8] = 0.02; self.rings[:, :, 4] = 1
        ns = TENT + ARM
        long = np.where(np.arange(ns) < TENT, r.uniform(0.8, 2.6, (A, ns)), r.uniform(1.8, 2.8, (A, ns)))
        self.seg = long * self.D[:, None] / np.where(np.arange(ns) < TENT, TENT_N - 1, ARM_N - 1)
        self.bend = np.where(np.arange(ns) < TENT, 0.75, 0.35) * np.ones((A, 1))
        self.curl = np.where(np.arange(ns) < TENT, r.uniform(0.0, 0.5, (A, ns)), r.uniform(0.5, 0.9, (A, ns)))
        self.X = np.zeros((A, 3, PTS), np.float32); self.V = np.zeros_like(self.X); self.uw = np.zeros_like(self.X)
        root, way = np.empty((ns, 3)), np.empty((ns, 3))
        for i in range(A):
            roots(i, self.shape, self.pos, self.R, self.D, root, way)
            k = 0
            for s in range(ns):
                n = TENT_N if s < TENT else ARM_N
                self.X[i, :, k:k + n] = root[s][:, None] - self.R[i, 1][:, None] * self.seg[i, s] * np.arange(n)
                k += n
        self.drift = np.zeros(3)
        self.C = TUNE.copy()

    def step(self, dt=1 / 60):
        step(dt, self.A, self.S, self.q, self.w, self.shape, self.pos, self.vel, self.R, self.om, self.phase, self.rate, self.D,
             self.rings, self.prev, self.X, self.V, self.seg, self.bend, self.curl, self.uw, self.drift, self.C)
