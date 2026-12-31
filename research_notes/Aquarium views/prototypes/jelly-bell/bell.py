"""Prototype: a jellyfish bell that is half muscle and half water, its strands, and the vortex rings it sheds.

The bell is M meridians. Each is a chain of N stiff pieces bending in its own plane (a flat elastic rod, held as its joint
angles, so it can never stretch). A muscle pulls the joints toward a closed shape as far as FLEX of the way to the rim; past
that there is only a thin springy margin, which the water bends. Each step is linearly implicit, so it cannot blow up.
Bell lengths are in open bell radii and its time in beats; the strands, the rings and the tank are in metres and seconds.
Equations and sources: ../../jellies-deformation.md. Not production code.
"""
import math

import numba
import numpy as np

fast = numba.njit(cache=True, error_model="numpy", fastmath=True)
M, N = 16, 10                                   # meridians, pieces in each
RINGS = 6                                       # an animal's own vortex rings: 0 forming at the rim, 1 under the bell, the rest shed
TENT, TENT_N = 24, 14
ARM, ARM_N = 4, 16
PTS = TENT * TENT_N + ARM * ARM_N
RING = 9                                        # x y z, axis x y z, radius, circulation, core
FLEX = 0.83                                     # where the passive margin starts (Villanueva 2014)
DS = 1.12 / N                                   # a piece's length in open radii

U_ = (np.arange(N) + 0.5) / N
J_ = np.arange(N) / N                           # where each joint is
OPEN = np.radians(np.interp(U_, [0, .2, .5, .8, 1], [2, 10, 24, 36, 40]))
SHUT = np.radians(np.interp(U_, [0, .2, .5, .8, 1], [7, 27, 60, 88, 92]))
REST = np.diff(OPEN, prepend=0.0)
PULL = np.diff(SHUT, prepend=0.0) - REST        # what full contraction adds at each joint
MUSCLE = np.interp(J_, [0, .6, .8, 1], [1, 1, 0, 0])
THICK = np.interp(J_, [0, .3, .6, .8, 1], [1, .9, .55, .2, .13])
AREA = np.maximum((J_ + 0.5 / N), 0.12)
PASSIVE = 2.6 * THICK ** 3 * AREA + 0.012       # joint stiffness at rest
ACTIVE = 5.0 * AREA * MUSCLE                    # and what the working muscle adds
# what was tuned by eye against the film: springiness at rest, muscle, neighbours' hold, water carried, half Cd, then the pull's
# rise, hold and fall in beats, how much later the pull reaches the rim, and for the
# body: jet, its refill share, mass, stray drag, and the push of the ring held under the bell
TUNE = np.array([10.0, 20.0, 0.05, 0.20, 0.9, 0.06, 0.14, 0.14, 0.15, 5.0, 0.20, 2.6, 0.35, 0.8])


@fast
def pull(p, C):
    """How hard the muscle works, 0..1, at a point p (0..1) of the beat: up fast, let go, then nothing (the bell opens itself)."""
    p -= math.floor(p)
    if p < C[5]:
        q = p / C[5]
        return q * q * (3 - 2 * q)
    p -= C[5] + C[6]
    if p < 0:
        return 1.0
    if p < C[7]:
        q = p / C[7]
        return 1 - q * q * (3 - 2 * q)
    return 0.0


@fast
def bell_step(q, w, phase, lead, wave, strength, uneven, U, om, flow, h, sub, out, C):
    """One frame of one bell. q, w [M, N]: joint angles and their speeds. lead: the meridian (radians) that fires first;
    wave: beats the nerve signal takes to get half way round; uneven: how much harder the far side pulls.
    U [3]: the body's speed (side, along the axis, other side), om [2]: its turning, in radii a beat. flow [N, 2]: water at the
    pieces (outward, along the axis), the same all round. out [M, N+1, 2] gets the shape. Returns forces on the body."""
    F1 = Fx = Fz = Tx = Tz = Dax = Dto = Dla = 0.0
    dphi = 2 * math.pi / M
    A = np.empty((N, N)); b = np.empty(N); y = np.empty(N)
    th = np.empty(N); px = np.empty(N + 1); py = np.empty(N + 1); Jm = np.zeros((N, N))
    old = q.copy()
    hs = h / sub
    for s in range(sub):
        old[:] = q
        for m in range(M):
            phi = m * dphi
            d = abs((phi - lead + math.pi) % (2 * math.pi) - math.pi) / math.pi
            hard = strength * (1 - uneven * math.cos(phi - lead))    # a turn: the inside fires first, the outside strokes harder
            cphi, sphi = math.cos(phi), math.sin(phi)
            a = 0.0
            px[0] = 0.0; py[0] = 0.0
            for j in range(N):
                a += q[m, j]; th[j] = a
                px[j + 1] = px[j] + DS * math.cos(a); py[j + 1] = py[j] - DS * math.sin(a)
            for j in range(N):
                b[j] = 0.0
                for k in range(N):
                    A[j, k] = 0.0
            # what the body's own motion does at this meridian
            side = U[0] * cphi + U[2] * sphi
            turn = om[0] * sphi + om[1] * cphi                      # speed along the axis per radius out
            for i in range(N):
                c, sn = math.cos(th[i]), math.sin(th[i])
                mx, my = 0.5 * (px[i] + px[i + 1]), 0.5 * (py[i] + py[i + 1])
                vn = 0.0
                for j in range(i + 1):
                    Jm[i, j] = -(c * (mx - px[j]) - sn * (my - py[j]))
                    vn += Jm[i, j] * w[m, j]
                own = (side - flow[i, 0]) * sn + (U[1] + turn * mx - flow[i, 1]) * c
                rel = vn + own
                area = max(mx, 0.05) * DS
                g = C[4] * area * (abs(rel) + 0.25)
                mass = C[3] * area
                for j in range(i + 1):
                    b[j] += Jm[i, j] * (mass * vn - hs * g * own)
                    for k in range(j + 1):
                        A[j, k] += Jm[i, j] * Jm[i, k] * (mass + hs * g)
                # and on the body
                f = -g * (rel + flow[i, 0] * sn + flow[i, 1] * c) * dphi / sub    # still water: what its own rings push is added whole, in world.py
                F1 += f * c; Dax += g * c * c * dphi / sub
                Fx += f * sn * cphi; Fz += f * sn * sphi
                Dla += 0.5 * g * sn * sn * dphi / sub
                Tx += f * c * mx * sphi; Tz += f * c * mx * cphi
                Dto += 0.5 * g * c * c * mx * mx * dphi / sub
            left, right = (m - 1) % M, (m + 1) % M
            for j in range(N):
                act = pull(phase - C[8] * J_[j] - wave * d, C) * MUSCLE[j]
                ka, kp = C[1] * ACTIVE[j] * act, C[0] * PASSIVE[j]
                hoop = C[2] * AREA[j]                               # neighbours hold each other
                k = ka + kp + 2 * hoop
                want = kp * REST[j] + ka * (REST[j] + hard * PULL[j]) + hoop * (old[left, j] + old[right, j])
                b[j] += hs * (want - k * q[m, j])
                A[j, j] += hs * hs * k + hs * 0.05 * k + 1e-5
            # Cholesky, N x N
            for j in range(N):
                t = A[j, j]
                for k in range(j):
                    t -= A[j, k] * A[j, k]
                A[j, j] = math.sqrt(max(t, 1e-9))
                for i in range(j + 1, N):
                    t = A[i, j]
                    for k in range(j):
                        t -= A[i, k] * A[j, k]
                    A[i, j] = t / A[j, j]
            for j in range(N):
                t = b[j]
                for k in range(j):
                    t -= A[j, k] * y[k]
                y[j] = t / A[j, j]
            for j in range(N - 1, -1, -1):
                t = y[j]
                for k in range(j + 1, N):
                    t -= A[k, j] * w[m, k]
                w[m, j] = t / A[j, j]
                q[m, j] += hs * w[m, j]
    for m in range(M):
        a = 0.0
        out[m, 0, 0] = 0.0; out[m, 0, 1] = 0.0
        for j in range(N):
            a += q[m, j]
            out[m, j + 1, 0] = out[m, j, 0] + DS * math.cos(a)
            out[m, j + 1, 1] = out[m, j, 1] - DS * math.sin(a)
    return F1, Fx, Fz, Tx, Tz, Dax, Dla, Dto


@fast
def ellip(m1):
    """K and E, complete elliptic integrals, of 1 - m1 (Abramowitz and Stegun 17.3.33, 17.3.35: good to 5e-5)."""
    L = -math.log(m1)
    K = 1.3862944 + m1 * (0.1119723 + m1 * 0.0725296) + (0.5 + m1 * (0.1213478 + m1 * 0.0288729)) * L
    E = 1.0 + m1 * (0.4630151 + m1 * 0.1077812) + m1 * (0.2452727 + m1 * 0.0412496) * L
    return K, E


@fast
def ring_flow(r, z, a, G, core):
    """(outward, along the axis) speed at radius r, height z of a ring of radius a, circulation G, smoothing core: exact for
    the Rosenhead-Moore kernel, because the smoothing only adds core^2 to the height^2 in both elliptic moduli."""
    zz = z * z + core * core
    A2 = (r + a) * (r + a) + zz
    B2 = (r - a) * (r - a) + zz
    K, E = ellip(B2 / A2)
    c = G / (2 * math.pi * math.sqrt(A2))
    up = c * (K + (a * a - r * r - zz) / B2 * E)
    out = c * z / max(r, 1e-6) * ((r * r + a * a + zz) / B2 * E - K) if r > 1e-6 else 0.0
    return out, up


@fast
def at(p0, p1, p2, R):
    """One ring's water at a point."""
    d0, d1, d2 = p0 - R[0], p1 - R[1], p2 - R[2]
    z = d0 * R[3] + d1 * R[4] + d2 * R[5]
    r0, r1, r2 = d0 - z * R[3], d1 - z * R[4], d2 - z * R[5]
    r = math.sqrt(r0 * r0 + r1 * r1 + r2 * r2) + 1e-9
    o, u = ring_flow(r, z, R[6], R[7], R[8])
    o /= r
    return o * r0 + u * R[3], o * r1 + u * R[4], o * r2 + u * R[5]


@fast
def add_ring(px, py, pz, ux, uy, uz, R):
    """The same for many points in one array loop, which the compiler turns into eight at a time: the logarithm is
    replaced by a fraction, good to 1e-4 here."""
    c0, c1, c2, n0, n1, n2 = R[0], R[1], R[2], R[3], R[4], R[5]
    a, G, e2 = R[6], R[7], R[8] * R[8]
    f1, f2 = np.float32(1), np.float32(2)
    g = np.float32(G / (2 * math.pi))
    for i in range(px.shape[0]):
        d0, d1, d2 = px[i] - c0, py[i] - c1, pz[i] - c2
        z = d0 * n0 + d1 * n1 + d2 * n2
        r0, r1, r2 = d0 - z * n0, d1 - z * n1, d2 - z * n2
        rr = r0 * r0 + r1 * r1 + r2 * r2 + np.float32(1e-9)
        r = np.sqrt(rr)
        zz = z * z + e2
        A2 = (r + a) * (r + a) + zz
        B2 = (r - a) * (r - a) + zz
        m1 = B2 / A2
        t = np.sqrt(np.sqrt(np.sqrt(m1)))
        t = (f1 - t) / (f1 + t)
        t2 = t * t
        L = np.float32(16) * t * (f1 + t2 * (np.float32(1 / 3) + t2 * (np.float32(0.2) + t2 * np.float32(1 / 7))))
        K = np.float32(1.3862944) + m1 * (np.float32(0.1119723) + m1 * np.float32(0.0725296)) + (np.float32(0.5) + m1 * (np.float32(0.1213478) + m1 * np.float32(0.0288729))) * L
        E = f1 + m1 * (np.float32(0.4630151) + m1 * np.float32(0.1077812)) + m1 * (np.float32(0.2452727) + m1 * np.float32(0.0412496)) * L
        c = g / np.sqrt(A2)
        E = E / B2
        up = c * (K + (a * a - rr - zz) * E)
        o = c * z / rr * ((rr + a * a + zz) * E - K)
        ux[i] += o * r0 + up * n0
        uy[i] += o * r1 + up * n1
        uz[i] += o * r2 + up * n2


@fast
def frame_of(ax):
    """Two directions square to the axis."""
    f = np.array([1.0, 0.0, 0.0]) if abs(ax[0]) < 0.8 else np.array([0.0, 0.0, 1.0])
    f = f - (f @ ax) * ax
    f /= math.sqrt(f @ f)
    return f, np.cross(ax, f)
