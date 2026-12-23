"""Moon jellies as soft glowing sheets, light only ever added. The moving bell, arms and water rings come from bell.py and world.py.
glow.py still OUT.png T [scene]   |   glow.py film OUT.mp4 SECONDS [scene] [fps]"""
import math, subprocess, sys, time
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter, zoom
from bell import ARM, ARM_N, M, N, TENT, TENT_N, fast
from world import World
from film import particles_step

TAU = 2 * math.pi
import os
ZOOM = float(os.environ.get('ZOOM', 1)); PARTS = os.environ.get('PARTS', 'skin,under,fringe,arms')


def bases(nu, nphi):
    """Cage to surface, smooth across the crown and right round. Rows: surface; columns: cage."""
    u = (np.arange(nu) + 0.5) / nu
    Bu = CubicSpline(np.arange(-N, N + 1) / N, np.eye(2 * N + 1))(u)
    Bp = CubicSpline(np.arange(M + 1) / M, np.vstack([np.eye(M), np.eye(M)[:1]]), bc_type="periodic")(np.arange(nphi) / nphi)
    return u.astype(np.float32), Bu.astype(np.float32), Bp.astype(np.float32)


def canals(nu, nphi, rng):
    """The moon jelly's drawing on its under sheet, as brightness: branching canals, fine muscle streaks, ring canal, four horseshoes."""
    u = ((np.arange(nu) + 0.5) / nu)[:, None]
    tex = np.zeros((nu, nphi), np.float32)
    phi = np.arange(nphi) / nphi * TAU
    def trace(p0, u0, u1, p1, amp, wid):
        i0, i1 = int(u0 * nu), int(min(u1, 1) * nu)
        a, b = rng.uniform(0, TAU, 2)
        for i in range(i0, i1):
            t = (i / nu - u0) / (u1 - u0)
            p = p0 + (p1 - p0) * (1 - (1 - t) ** 2) + 0.008 * math.sin(7 * t + a) + 0.0016 * math.sin(19 * t + b)
            s = wid / max(i / nu, 0.05)
            k = int(3 * s / TAU * nphi) + 2
            c = int(p / TAU * nphi)
            j = np.arange(c - k, c + k + 1)
            tex[i, j % nphi] += amp * np.exp(-((j / nphi * TAU - p) / s) ** 2)
    for k in range(16):
        p = TAU * (k + 0.5) / 16 + rng.normal(0, 0.02)
        if k % 2:                                                   # straight ones between the branched ones
            trace(p, 0.42, 1, p + rng.normal(0, 0.02), 0.7, 0.0035)
            continue
        trace(p, 0.40, 0.99, p, 1.0, 0.0045)
        for sgn in (-1, 1):
            s1 = rng.uniform(0.44, 0.54); e1 = p + sgn * rng.uniform(0.09, 0.13)
            trace(p, s1, 0.99, e1, 0.8, 0.0038)
            for g in (-1, 1):
                s2 = rng.uniform(0.62, 0.76)
                q = p + (e1 - p) * (1 - (1 - (s2 - s1) / (0.99 - s1)) ** 2)
                trace(q, s2, 0.99, q + g * rng.uniform(0.03, 0.055), 0.55, 0.003)
    n = np.zeros(nphi)
    for f, a in ((180, 1), (260, .8), (410, .6)):
        n += a * np.cos(f * phi + 2.5 * np.sin(3 * phi + rng.uniform(0, 6)) + rng.uniform(0, 6))
    streak = (0.5 + 0.5 * np.tanh(n)) * np.clip((u - 0.45) / 0.2, 0, 1) * np.clip((0.96 - u) / 0.1, 0, 1)
    tex += 0.10 * streak.astype(np.float32)
    tex += 0.7 * np.exp(-((u - 0.985) / 0.007) ** 2)
    x, y = u * np.cos(phi), u * np.sin(phi)
    gon = np.zeros((nu, nphi), np.float32)
    for k in range(4):
        a = TAU * k / 4 + rng.normal(0, 0.05)
        cx, cy = 0.235 * math.cos(a), 0.235 * math.sin(a)
        dx, dy = x - cx, y - cy
        lx, ly = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
        ly = ly * rng.uniform(0.92, 1.08)
        r, th = np.hypot(lx, ly), np.arctan2(ly, lx)                # th 0 points outward; the opening is toward the middle
        rad = 0.108 * (1 + 0.05 * np.cos(3 * th + rng.uniform(0, 6)))
        shut = np.clip((2.35 - np.abs(th)) / 0.35, 0, 1)
        gon += shut * (np.exp(-((r - rad) / 0.020) ** 2) + 0.35 * np.exp(-((r - rad) / 0.045) ** 2)) * (1 + 0.07 * np.cos(23 * th + 2 * np.sin(5 * th)))
        gon += 0.18 * np.clip((rad - r) / 0.03, 0, 1)
    return tex, gon


@fast
def normals(P, Q):
    nu, nv = P.shape[0], P.shape[1]
    for i in range(nu):
        a, b = max(i - 1, 0), min(i + 1, nu - 1)
        for j in range(nv):
            c, d = (j - 1) % nv, (j + 1) % nv
            ux, uy, uz = P[b, j, 0] - P[a, j, 0], P[b, j, 1] - P[a, j, 1], P[b, j, 2] - P[a, j, 2]
            vx, vy, vz = P[i, d, 0] - P[i, c, 0], P[i, d, 1] - P[i, c, 1], P[i, d, 2] - P[i, c, 2]
            Q[i, j, 0] = (uy * vz - uz * vy) / (2 * (b - a))
            Q[i, j, 1] = (uz * vx - ux * vz) / (2 * (b - a))
            Q[i, j, 2] = (ux * vy - uy * vx) / (2 * (b - a))


@fast
def splat(img, P, Q, E, cam, cap, light, lit, dim):
    """E [nu, nv, 3]: light given off by a unit of area. Drawn edge on it adds up by itself, no further than 1/cap."""
    H, W = img.shape[0], img.shape[1]
    ex, ey, ez, f = cam[0], cam[1], cam[2], cam[3]
    for i in range(P.shape[0]):
        for j in range(P.shape[1]):
            d = ez - P[i, j, 2]
            if d < 0.05:
                continue
            s = f / d
            x, y = W * 0.5 + (P[i, j, 0] - ex) * s - 0.5, H * 0.5 - (P[i, j, 1] - ey) * s - 0.5
            if not (x >= 0 and y >= 0 and x < W - 1 and y < H - 1):
                continue
            q0, q1, q2 = Q[i, j, 0], Q[i, j, 1], Q[i, j, 2]
            A = math.sqrt(q0 * q0 + q1 * q1 + q2 * q2) + 1e-20
            v0, v1, v2 = ex - P[i, j, 0], ey - P[i, j, 1], d
            face = abs(q0 * v0 + q1 * v1 + q2 * v2) / (A * math.sqrt(v0 * v0 + v1 * v1 + v2 * v2))
            sh = (q0 * light[0] + q1 * light[1] + q2 * light[2]) / A
            g = A * s * s * face / max(face, cap) * (1 + lit * sh) * dim
            ix, iy = int(x), int(y)
            fx, fy = x - ix, y - iy
            for c in range(3):
                e = E[i, j, c] * g
                img[iy, ix, c] += e * (1 - fx) * (1 - fy); img[iy, ix + 1, c] += e * fx * (1 - fy)
                img[iy + 1, ix, c] += e * (1 - fx) * fy; img[iy + 1, ix + 1, c] += e * fx * fy


@fast
def thread(img, X, n, cam, c0, c1, wid):
    """A fine strand X [n, 3] through its points, never thinner than a pixel: dimmed instead. wid in metres."""
    H, W = img.shape[0], img.shape[1]
    for k in range(n - 1):
        a, b, c, d = max(k - 1, 0), k, k + 1, min(k + 2, n - 1)
        z = cam[2] - X[b, 2]
        if z < 0.05:
            continue
        s = cam[3] / z
        L = math.sqrt((X[c, 0] - X[b, 0]) ** 2 + (X[c, 1] - X[b, 1]) ** 2 + (X[c, 2] - X[b, 2]) ** 2) * s
        m = int(L / 0.5) + 1
        w = wid * s
        r = max(w, 0.65)
        for h in range(m):
            t = h / m
            q = (k + t) / (n - 1)
            p0 = p1 = 0.0
            for e in range(2):
                v = X[b, e] + 0.5 * t * (X[c, e] - X[a, e] + t * (2 * X[a, e] - 5 * X[b, e] + 4 * X[c, e] - X[d, e] + t * (3 * (X[b, e] - X[c, e]) + X[d, e] - X[a, e])))
                if e == 0: p0 = v
                else: p1 = v
            x, y = W * 0.5 + (p0 - cam[0]) * s - 0.5, H * 0.5 - (p1 - cam[1]) * s - 0.5
            if not (x >= 3 and y >= 3 and x < W - 4 and y < H - 4):
                continue
            g = w / (r * r) * L / m * 0.6
            R = int(2 * r) + 1
            for iy in range(int(y) - R, int(y) + R + 2):
                for ix in range(int(x) - R, int(x) + R + 2):
                    if 0 <= ix < W and 0 <= iy < H:
                        e = g * math.exp(-((ix - x) ** 2 + (iy - y) ** 2) / (r * r))
                        for o in range(3):
                            img[iy, ix, o] += e * (c0[o] * (1 - q) + c1[o] * q)


@fast
def ribbon(X, n, B0, half, seed, clock, ns, nv, P):
    """A frilled arm round its simulated spine: flat in the middle, its edges longer than its spine and so ruffled."""
    T = np.zeros((n, 3)); B = np.zeros((n, 3))
    for k in range(n):
        a, b = max(k - 1, 0), min(k + 1, n - 1)
        t = X[b] - X[a]
        T[k] = t / (math.sqrt(t[0] ** 2 + t[1] ** 2 + t[2] ** 2) + 1e-12)
    b = B0.copy()
    for k in range(n):
        b = b - (b[0] * T[k, 0] + b[1] * T[k, 1] + b[2] * T[k, 2]) * T[k]
        b = b / (math.sqrt(b[0] ** 2 + b[1] ** 2 + b[2] ** 2) + 1e-12)
        B[k] = b
    for i in range(ns):
        s = i / (ns - 1)
        x = s * (n - 1); k = min(int(x), n - 2); t = x - k
        a, d = max(k - 1, 0), min(k + 2, n - 1)
        w = half * (0.35 + 0.65 * math.sin(math.pi * min(1.0, 0.12 + 1.1 * s) ** 0.75)) * (1 - 0.75 * s * s)
        for j in range(nv):
            v = 2 * j / (nv - 1) - 1
            sg = 1.0 if v > 0 else 2.3
            e = abs(v) ** 1.6 * min(1.0, 0.15 + 3.5 * s)
            ph = seed + sg
            am = 0.75 + 0.35 * math.sin(5.3 * s + 2.2 * ph)
            fr = e * w * am * (0.46 * math.sin(31 * s + 2.4 * math.sin(6 * s + ph) + ph - 0.5 * clock) + 0.15 * math.sin(77 * s + 2.1 * ph + 3 * math.sin(4 * s + ph) + 0.35 * clock))
            al = e * w * 0.05 * math.cos(31 * s + 2.4 * math.sin(6 * s + ph) + ph - 0.5 * clock)
            up = fr + 0.45 * w * v * v
            nn0 = nn1 = nn2 = 0.0
            b0, b1, b2 = B[k, 0] + t * (B[k + 1, 0] - B[k, 0]), B[k, 1] + t * (B[k + 1, 1] - B[k, 1]), B[k, 2] + t * (B[k + 1, 2] - B[k, 2])
            t0, t1, t2 = T[k, 0] + t * (T[k + 1, 0] - T[k, 0]), T[k, 1] + t * (T[k + 1, 1] - T[k, 1]), T[k, 2] + t * (T[k + 1, 2] - T[k, 2])
            nn0, nn1, nn2 = b1 * t2 - b2 * t1, b2 * t0 - b0 * t2, b0 * t1 - b1 * t0
            for c in range(3):
                q = X[k, c] + 0.5 * t * (X[k + 1, c] - X[a, c] + t * (2 * X[a, c] - 5 * X[k, c] + 4 * X[k + 1, c] - X[d, c] + t * (3 * (X[k, c] - X[k + 1, c]) + X[d, c] - X[a, c])))
                P[i, j, c] = q + v * w * (b0, b1, b2)[c] + up * (nn0, nn1, nn2)[c] + al * (t0, t1, t2)[c]


def relax(sh):
    """The bell's pieces meet at small corners; ease the bend along each whole meridian, over the crown and down the other side."""
    d = np.diff(sh, axis=1)
    ang = np.arctan2(-d[:, :, 1], d[:, :, 0])                       # how steeply each piece goes down
    a = np.concatenate([-np.roll(ang, M // 2, 0)[:, ::-1], ang], 1)
    for _ in range(3):
        b = a.copy(); b[:, 1:-1] = 0.25 * a[:, :-2] + 0.5 * a[:, 1:-1] + 0.25 * a[:, 2:]; b[:, [0, -1]] = a[:, [0, -1]]; a = b
    ang = a[:, N:]; L = np.hypot(d[:, :, 0], d[:, :, 1])
    out = np.zeros_like(sh)
    out[:, 1:, 0] = np.cumsum(L * np.cos(ang), 1); out[:, 1:, 1] = -np.cumsum(L * np.sin(ang), 1)
    return out


class Moon:
    """How one animal is drawn: fixed samples on its skin, so nothing can swim or sparkle."""
    def __init__(self, i, D, px, seed):
        self.i, self.rad = i, D / 2
        r = 0.5 * D * px
        self.nu, self.nphi = max(int(r * 1.12 / 0.78), 40), max(int(TAU * r / 0.82) // 4 * 4, 160)
        self.rng = np.random.default_rng(seed)
        self.u, self.Bu, self.Bp = bases(self.nu, self.nphi)
        self.tex, self.gon = canals(self.nu, self.nphi, self.rng)
        self.phi = (np.arange(self.nphi) / self.nphi * TAU).astype(np.float32)
        u = self.u[:, None]
        self.th = (0.30 * np.clip(1 - u ** 2.4, 0, 1) ** 0.8 + 0.012).astype(np.float32)
        low = sum(a * np.cos(k * self.phi + self.rng.uniform(0, TAU)) for k, a in ((2, .5), (3, .6), (5, .35)))
        self.low = low.astype(np.float32)
        lob = 0.5 + 0.5 * np.cos(8 * self.phi); self.lobes = (1 - lob ** 12 * 1.3 + 0.18 * np.cos(16 * self.phi)).astype(np.float32)
        self.P = np.zeros((self.nu, self.nphi, 3), np.float32); self.Q = np.zeros_like(self.P); self.P2 = np.zeros_like(self.P); self.Q2 = np.zeros_like(self.P)
        self.fr = self.rng.uniform(0.35, 1.25, 460)
        self.aseed = self.rng.uniform(0, 6, 4)

    def surface(self, w):
        i = self.i
        sh = w.shape[i]
        sh = relax(sh)
        r = np.empty((2 * N + 1, M), np.float32); y = np.empty_like(r)
        r[N:], y[N:] = sh[:, :, 0].T, sh[:, :, 1].T
        r[:N], y[:N] = -np.roll(sh[:, 1:, 0], M // 2, 0).T[::-1], np.roll(sh[:, 1:, 1], M // 2, 0).T[::-1]
        r, y = self.Bu @ r @ self.Bp.T, self.Bu @ y @ self.Bp.T
        spare = np.clip(1 - r[-1] / 0.92, 0, 0.6)
        u6 = self.u[:, None] ** 5
        r = r * (1 + u6 * ((0.02 + 0.20 * spare) * self.low * 0.6 + (0.03 + 0.10 * spare) * (self.lobes - 0.9)))
        y = y - u6 * (0.02 + 0.12 * spare) * (self.lobes - 0.9) + u6 * 0.05 * np.roll(self.low, self.nphi // 7) * (0.4 + 2 * spare)
        c, s = np.cos(self.phi), np.sin(self.phi)
        R = w.R[i].astype(np.float32); pos = w.pos[i].astype(np.float32); rad = np.float32(self.rad)
        for k in range(3):
            self.P[:, :, k] = pos[k] + rad * (r * c * R[0, k] + r * s * R[2, k] + y * R[1, k])
            ri = r * (1 - 0.55 * self.th); yi = y - self.th
            self.P2[:, :, k] = pos[k] + rad * (ri * c * R[0, k] + ri * s * R[2, k] + yi * R[1, k])
        normals(self.P, self.Q)

    def draw(self, img, w, cam, pal, light, dim):
        self.surface(w)
        P, Q, u, i = self.P, self.Q, self.u[:, None], self.i
        if not hasattr(self, "E1"):                                 # what the skin gives off never changes: worked out once
            gel = self.th * 2.2 + 0.05
            self.E1 = np.zeros_like(P); self.E2 = np.zeros_like(P)
            for k in range(3):
                self.E1[:, :, k] = pal["gel"][k] * gel + pal["edge"][k] * (0.10 + 0.5 * u ** 14)
                self.E2[:, :, k] = pal["gel"][k] * 0.22 + pal["line"][k] * self.tex + pal["gon"][k] * self.gon
            self.tex = self.gon = None
        way = 1.0 if (Q[self.nu // 3, 0] @ w.R[i, 1]) > 0 else -1.0
        if 'skin' in PARTS: splat(img, P, Q, self.E1, cam, 0.20, light * way, 0.45, dim)
        normals(self.P2, self.Q2)
        if 'under' in PARTS: splat(img, self.P2, self.Q2, self.E2, cam, 0.28, light * way, 0.2, dim)
        # fringe: 24 simulated strands, and the ones between them
        X = w.X[i].T.astype(np.float64)
        rel = X[:TENT * TENT_N].reshape(TENT, TENT_N, 3)
        rel = rel - rel[:, :1]
        nf = len(self.fr) if 'fringe' in PARTS else 0
        for k in range(nf):
            t = (k + 0.4 * math.sin(k * 2.4)) / nf
            m = t * TENT; a = int(m) % TENT; f = m - int(m)
            g = rel[a] * (1 - f) + rel[(a + 1) % TENT] * f
            root = P[self.nu - 1, int(t * self.nphi) % self.nphi]
            thread(img, root + g * self.fr[k], TENT_N, cam, pal["fringe"] * dim, pal["fringe"] * dim * 0.15, 0.0004 * self.rad / 0.08)
        k0 = TENT * TENT_N
        for a in range(ARM if 'arms' in PARTS else 0):
            S = X[k0 + a * ARM_N:k0 + (a + 1) * ARM_N]
            ph = (a + 0.5) * TAU / ARM
            B0 = -math.sin(ph) * w.R[i, 0] + math.cos(ph) * w.R[i, 2]
            half = 0.27 * self.rad
            L = np.linalg.norm(np.diff(S, axis=0), axis=1).sum()
            px = cam[3] / max(cam[2] - S[:, 2].max(), 0.05)
            ns, nv = max(int(L * px / 0.45), 30), max(int(3.2 * half * px / 0.5), 12)
            AP = np.zeros((ns, nv, 3), np.float32); AQ = np.zeros_like(AP)
            ribbon(S, ARM_N, B0, half, self.aseed[a], w.phase[i] / w.rate[i], ns, nv, AP)
            normals_open(AP, AQ)
            v = np.linspace(-1, 1, nv); s = np.linspace(0, 1, ns)[:, None]
            br = (0.30 + 0.9 * np.exp(-(v / 0.13) ** 2) + 0.9 * np.abs(v) ** 9) * np.clip(1.15 - 0.75 * s, 0, 1) * np.clip(s / 0.05, 0, 1)
            E = (br[:, :, None] * pal["arm"] * dim).astype(np.float32)
            splat(img, AP, AQ, E, cam, 0.25, light, 0.0, 1.0)


@fast
def normals_open(P, Q):
    nu, nv = P.shape[0], P.shape[1]
    for i in range(nu):
        a, b = max(i - 1, 0), min(i + 1, nu - 1)
        for j in range(nv):
            c, d = max(j - 1, 0), min(j + 1, nv - 1)
            ux, uy, uz = (P[b, j, 0] - P[a, j, 0]) / (b - a), (P[b, j, 1] - P[a, j, 1]) / (b - a), (P[b, j, 2] - P[a, j, 2]) / (b - a)
            vx, vy, vz = (P[i, d, 0] - P[i, c, 0]) / (d - c), (P[i, d, 1] - P[i, c, 1]) / (d - c), (P[i, d, 2] - P[i, c, 2]) / (d - c)
            Q[i, j, 0] = uy * vz - uz * vy; Q[i, j, 1] = uz * vx - ux * vz; Q[i, j, 2] = ux * vy - uy * vx


PAL = {k: np.array(v) for k, v in dict(gel=(.0030, .0105, .072), edge=(.018, .040, .17), line=(.045, .09, .30), gon=(.26, .32, .55),
                                      fringe=(.042, .085, .30), arm=(.022, .05, .20)).items()}
LIGHT = np.array([-0.35, 0.90, 0.25]); LIGHT /= np.linalg.norm(LIGHT)


@fast
def dust(img, P, size, cam):
    H, W = img.shape[0], img.shape[1]
    for i in range(P.shape[1]):
        d = cam[2] - P[2, i]
        if d < 0.12:
            continue
        s = cam[3] / d
        x, y = W * 0.5 + (P[0, i] - cam[0]) * s, H * 0.5 - (P[1, i] - cam[1]) * s
        r = max(size[i] * s, 0.8)
        g = min(1.0, (size[i] * s / 0.8) ** 2) * 0.55
        k = int(2 * r) + 1
        for b in range(max(int(y) - k, 0), min(int(y) + k + 2, H)):
            for a in range(max(int(x) - k, 0), min(int(x) + k + 2, W)):
                e = g * math.exp(-((a - x) ** 2 + (b - y) ** 2) / (r * r))
                img[b, a, 0] += 0.10 * e; img[b, a, 1] += 0.20 * e; img[b, a, 2] += 0.75 * e


def finish(img):
    small = zoom(img, (0.25, 0.25, 1), order=1)
    glow = 0.10 * gaussian_filter(small, (2.5, 2.5, 0)) + 0.05 * gaussian_filter(small, (12, 12, 0))
    big = np.stack([zoom(glow[:, :, c], (img.shape[0] / small.shape[0], img.shape[1] / small.shape[1]), order=1) for c in range(3)], 2)
    v = img + big + np.array([.00015, .0003, .0028], np.float32)
    spill = np.clip(v[:, :, 2:] - 0.8, 0, None)                     # what is too bright for blue goes toward white
    v = v + spill * np.array([.35, .40, 0], np.float32)
    v = 1 - np.exp(-1.25 * v)
    noise = np.random.default_rng(1).uniform(-0.5, 0.5, v.shape[:2])[:, :, None]
    return np.clip(np.clip(v, 0, 1) ** (1 / 2.2) * 255 + noise + 0.5, 0, 255).astype(np.uint8)


def scene(name, W, H):
    if name == "one":
        w = World(1, seed=4, D=(0.16, 0.16)); w.rate[:] = 0.45
        place = [((0, 0, 0), (-0.42, 0.88, 0.22))]; cam = [0.0, -0.05, 0.55, 1.75 * H * ZOOM]
    else:
        w = World(5, seed=6, D=(0.15, 0.15)); w.D[:] = (.19, .15, .13, .17, .12); w.rate[:] = 0.42 * (w.D / .15) ** -.5 * (1, 1.08, .93, .9, 1.1)
        place = [((-.17, -.06, .10), (-.45, .85, .25)), ((.16, .05, -.05), (.35, .75, .55)), ((.02, .12, -.40), (-.2, .9, -.35)), ((.33, -.16, -.55), (.6, .7, .2)), ((-.42, .16, -.75), (.1, .95, .3))]
        cam = [0.0, -0.02, 1.0, 1.45 * H]
    ratio = w.D / 0.16 if name == "one" else w.D / (0.5 * 0.30)
    r = np.random.default_rng(8)
    ns = TENT + ARM
    ln = np.where(np.arange(ns) < TENT, r.uniform(.16, .24, (w.A, ns)), r.uniform(.75, 1.05, (w.A, ns)))
    w.seg = ln * w.D[:, None] / np.where(np.arange(ns) < TENT, TENT_N - 1, ARM_N - 1)
    w.curl = np.where(np.arange(ns) < TENT, .06, r.uniform(.03, .12, (w.A, ns)))
    w.phase[:] = np.linspace(0, 2.7, w.A) % 1
    for i, (p, a) in enumerate(place):
        a = np.array(a) / np.linalg.norm(a); g = np.cross(a, [0, 0, 1.0]); g /= np.linalg.norm(g)
        w.pos[i] = p; w.R[i] = np.stack([g, a, -np.cross(a, g)])
        for c in range(3): w.X[i, c] = w.pos[i, c]
        k = 0
        for s in range(ns):
            n = TENT_N if s < TENT else ARM_N
            for j in range(n): w.X[i, :, k + j] = w.pos[i] - a * (0.3 * w.D[i] + w.seg[i, s] * j)
            k += n
    w.V[:] = 0
    return w, np.array(cam, float)


def main():
    kind, out, T = sys.argv[1], sys.argv[2], float(sys.argv[3])
    name = sys.argv[4] if len(sys.argv) > 4 else "one"
    fps = int(sys.argv[5]) if len(sys.argv) > 5 else 60
    W, H = [int(v) for v in (sys.argv[6] if len(sys.argv) > 6 else "1280x960").split("x")]
    w, cam = scene(name, W, H)
    skins = [Moon(i, w.D[i], cam[3] / max(cam[2] - w.pos[i, 2] - 0.02, 0.2), 10 + i) for i in range(w.A)]
    r = np.random.default_rng(3); n = 2600
    half = np.array([.75 * W / H, .75, .6]) * (0.5 if name == "one" else 0.8)
    mid = np.array([cam[0], cam[1], -0.15 if name == "one" else -0.3])
    S = (mid[:, None] + r.uniform(-1, 1, (3, n)) * half[:, None]).astype(np.float32)
    size = 0.00022 * r.lognormal(0, 0.55, n); U = np.zeros_like(S); G = np.ones(n, np.float32); near = np.zeros(n, np.int64); gr = np.zeros((6, n), np.float32)
    box = np.stack([mid - half, mid + half])
    def tick():
        w.step()
        if name == "one": cam[:2] += (w.pos[0, :2] + (0.0, -0.05) - cam[:2]) * 0.008
        particles_step(S, U, G, 1 / 60, w.A, w.pos, w.vel, w.R[:, 1], w.D, w.shape, w.rings, box, near, gr)
    cam0 = cam.copy(); p0 = w.pos.copy(); R0 = w.R.copy()
    for _ in range(300):                                            # let the strands and the beat settle, in place
        tick(); w.pos[:] = p0 + (w.pos - p0) * 0.9; cam[:] = cam0
    def frame():
        img = np.zeros((H, W, 3), np.float32)
        dust(img, S, size, cam)
        for i in np.argsort(w.pos[:, 2]):
            skins[i].draw(img, w, cam, PAL, LIGHT, math.exp(-1.6 * max(0.12 - w.pos[i, 2], 0)))
        return finish(img)
    if kind == "still":
        from PIL import Image
        ts = [T] if T >= 0 else [k * 0.3 for k in range(8)]
        k = 0; tiles = []
        for t in ts:
            while k < int(t * 60): tick(); k += 1
            a = time.perf_counter(); tiles.append(frame()); print(f"{t:.2f} s: drawn in {time.perf_counter() - a:.2f} s", flush=True)
        if len(tiles) > 1:
            tiles = [t[::2, ::2] for t in tiles]
            im = np.vstack([np.hstack(tiles[:4]), np.hstack(tiles[4:])])
        else: im = tiles[0]
        Image.fromarray(im).save(out)
    else:
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-threads", "2", "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
        a = time.perf_counter()
        part, of = [int(v) for v in os.environ.get("PART", "0/1").split("/")]
        n = int(T * fps)
        for k in range(n * (part + 1) // of):
            for _ in range(60 // fps): tick()
            if k < n * part // of: continue
            enc.stdin.write(frame().tobytes())
        enc.stdin.close(); enc.wait(); print(f"{T} s in {time.perf_counter() - a:.0f} s, finite {np.isfinite(w.X).all()}")


if __name__ == "__main__":
    main()
