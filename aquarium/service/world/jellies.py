"""The jellyfish: forty moon jellies and eight crystal jellies in one dark water behind the screens, and the specks that show it moving
(aquarium/handover/jellies-contract.md; why it moves as it does: research_notes/Aquarium views/jellies-motion.md and jellies-deformation.md).

Room metres and seconds, the scene's axes: x right, y up, glass at z = 0, water behind it. A bell is M meridians, each a chain of N stiff pieces
bending in its own plane, held as its joint angles, so it can never stretch. A muscle pulls the joints toward a closed shape; past it the margin is only
springy, and the water bends it. Each stroke sheds a ring of turning water, which carries the strands, the specks and the other rings. Nothing is
keyframed, and an animal turns only by an uneven beat: the inside of the turn fires first and pulls less, so the jet leaves aslant.
Bell lengths are in open bell radii and its time in beats of its size; everything else in metres and seconds.

numba compiles all this the first time, which takes two minutes; do it before a start: ``python -m aquarium.service.world.jellies``.
"""
from __future__ import annotations

import json
import math
from collections import namedtuple
from pathlib import Path

import numba
import numpy as np

from aquarium.service import protocol as P
from aquarium.service import shapes

SCENE = Path(__file__).resolve().parents[2] / "scene" / "jellies.json"
DT = 1 / 60
EVENTS = ("near", "gather")

# all compiled code is in this one file, so numba itself sees when it is out of date: a folder of its own, whatever changes in the reef's
_was, numba.config.CACHE_DIR = numba.config.CACHE_DIR, str(Path(__file__).resolve().parent / "__pycache__" / "jellies")
fast = numba.njit(cache=True, error_model="numpy", fastmath=True)

M, N = 16, 10                                   # meridians, pieces in each
RINGS, RING = 6, 9                              # an animal's vortex rings (0 forming at the rim, 1 under the bell, the rest shed): x y z, axis, radius, circulation, core
TENT, TENT_N, ARM, ARM_N = 24, 14, 4, 16        # the rim's strands and the mouth's arms, and points in each
STRANDS, PTS = TENT + ARM, TENT * TENT_N + ARM * ARM_N
TEX = 576                                       # texels in a row of the message
SPECK_ROW = 64                                  # the first row of specks
WEAK = 1.0e-4                                   # a ring of less than this (m2/s) moves nothing one could see: under 0.1 cm/s
SLIP = 0.6                                      # a strand takes this much of a ring's water
NU, LIFE = 1.0e-6, 7.0                          # water's viscosity; seconds for a shed ring to lose most of its strength
DS = 1.12 / N                                   # a piece's length in open radii
MID = 0.2                                       # the animal's middle, in diameters below the crown

# ------------------------------------------------------------------ the two bells
_U, _J = (np.arange(N) + 0.5) / N, np.arange(N) / N         # where each piece and each joint is
_AREA = np.maximum(_J + 0.5 / N, 0.12)


def _bell(open_, shut, muscle, thick, at=(0, .2, .5, .8, 1)):
    """The slopes (degrees) open and shut at five places from crown to rim, where there is muscle, and how thick it is:
    (rest, pull, muscle, stiffness at rest, what the muscle adds, area) at each joint."""
    rest = np.diff(np.radians(np.interp(_U, at, open_)), prepend=0.0)
    pull = np.diff(np.radians(np.interp(_U, at, shut)), prepend=0.0) - rest
    m, t = np.interp(_J, *muscle), np.interp(_J, *thick)
    return np.stack([rest, pull, m, 2.6 * t ** 3 * _AREA + 0.012, 5.0 * _AREA * m, _AREA])


BELL = np.stack([
    _bell((2, 10, 24, 36, 40), (7, 27, 60, 88, 92), ((0, .6, .8, 1), (1, 1, 0, 0)), ((0, .3, .6, .8, 1), (1, .9, .55, .2, .13))),
    _bell((3, 12, 27, 62, 98), (3, 12, 27, 82, 180), ((0, .5, .7, .9, 1), (0, .05, 1, 1, .6)), ((0, .4, .6, .8, 1), (1, .9, .55, .32, .2)))])
WIDE = np.array([np.cos(np.cumsum(b[0])).sum() * DS for b in BELL])      # the rim's radius at rest
# springiness at rest, muscle, neighbours' hold, water carried, half Cd; the pull's rise, hold and fall in beats, how much later it reaches the rim;
# jet, its refill share, mass, stray drag, the push of the ring held under the bell; for turning: how far below the middle the slanting jet
# pushes, the stray drag on turning, how uneven the hardest turn's beat is, and which way
# the jet slants: square to the mouth (0: the moon's rim drops as it closes) or to where the rim is most open (1: the crystal's folds in and up)
SPREAD = np.interp(_J, (0, .25, .6, .85, 1), (0, .4, 1, 1, .6))
SPREAD /= SPREAD.sum()                          # where along a meridian an odd shape's bend is
TUNE = np.array([[10.0, 20.0, 0.05, 0.20, 0.9, 0.22, 0.04, 0.34, 0.28, 13.0, 0.20, 2.6, 0.35, 0.8, 3.0, 0.35, 0.95, 0.0],
                 [10.0, 20.0, 0.05, 0.20, 0.9, 0.08, 0.16, 0.16, 0.08, 4.0, 0.20, 2.6, 0.35, 0.4, 4.0, 0.35, 0.85, 1.0]])

# everything an animal is, one row each
Jelly = namedtuple("Jelly", "kind D rate phase tempo stroke S q w shape soft pos vel R om rings prev X V seg curl bend root way uw rowa rowb ca cb "
                            "since period wander band zone style rest near push dent crowd rs beats light wet gap held bias")
# strength, wave, uneven, lead, sink (S); how strongly it keeps its height, its circling (rad/s), its own cycle (rad/s) and where it is in it,
# how much it swims upright (style)
F = np.float32
W_ = 24                                         # strands worked on side by side
Sea = namedtuple("Sea", "xs deep slope size flow phase")     # size: half length, floor, height, greatest depth. flow: loop, gathering, its middle, its reach, eddies


@fast
def sc(a):
    """Sine and cosine of a single, for angles up to a turn and a half either way of nothing: plain sums, so that many go at once."""
    h = a * F(0.5)
    x = h * h
    s = h * (F(1) - x * F(1 / 6) * (F(1) - x * F(1 / 20) * (F(1) - x * F(1 / 42) * (F(1) - x * F(1 / 72)))))
    c = F(1) - x * F(1 / 2) * (F(1) - x * F(1 / 12) * (F(1) - x * F(1 / 30) * (F(1) - x * F(1 / 56) * (F(1) - x * F(1 / 90)))))
    return F(2) * s * c, c * c - s * s


@fast
def rnd(rs, i):
    """0..1, from the animal's own stream (xorshift)."""
    x = rs[i]
    x ^= x << np.uint64(13)
    x ^= x >> np.uint64(7)
    x ^= x << np.uint64(17)
    rs[i] = x
    return (x >> np.uint64(11)) * (1.0 / 9007199254740992.0)


@fast
def gauss(rs, i):
    return math.sqrt(-2 * math.log(rnd(rs, i) + 1e-300)) * math.cos(2 * math.pi * rnd(rs, i))


@fast
def deep(x, sea):
    """The water's depth behind the wall at x, and its slope there."""
    f = (x - sea.xs[0]) / (sea.xs[1] - sea.xs[0])
    k = min(max(int(f), 0), len(sea.xs) - 2)
    f = min(max(f - k, 0.0), 1.0)
    return sea.deep[k] + f * (sea.deep[k + 1] - sea.deep[k]), sea.slope[k] + f * (sea.slope[k + 1] - sea.slope[k])


@fast
def current(x, y, z, sea):
    """The water's own movement: one slow loop seen from above (along the glass one way, back the other), a wandering patch that draws in above and
    sinks. Neither gathers nor thins the water anywhere, so the specks stay even."""
    X, y0, H = sea.size[0], sea.size[1], sea.size[2]
    A, U, xc, reach = sea.flow[0], sea.flow[1], sea.flow[2], sea.flow[3]
    d, dd = deep(x, sea)
    s = min(max(-z / d, 0.0), 1.0)
    t = min(max(x / X, -1.0), 1.0)
    end = 1 - t ** 8
    c = math.pi * math.cos(math.pi * s)
    u = -A * c / d * end
    w = A * (c * s * dd / d * end + math.sin(math.pi * s) * 8 * t ** 7 / X)
    a = math.pi * min(max((y - y0) / H, 0.0), 1.0)
    g = (x - xc) / reach
    f = 2.3316 * math.exp(-g * g)
    u += U * g * f * math.cos(a)
    v = -U * f * (1 - 2 * g * g) / reach * H / math.pi * math.sin(a)
    return u, v, w


# slow swirls that the whole water has: wave length (m), seconds a turn, speed (m/s), the way it runs, the way it pushes (square to that, so it gathers nothing)
EDDY = np.array([[.62, 23., .009, .8, .6, 0., -.6, .8, 0.], [.37, 15., .007, 0., .9, .436, 1., 0., 0.], [.45, 19., .007, .2, -.98, 0., .7, .143, .7],
                 [.24, 11., .004, -.6, .7, .39, .76, .65, 0.], [.95, 31., .008, 0., .28, .96, 0., .96, -.28]])


@fast
def water(x, y, z, sea):
    """All of it at a point: the slow current and the swirls."""
    u, v, w = current(x, y, z, sea)
    for e in range(len(EDDY)):
        E = EDDY[e]
        s = sea.flow[4] * E[2] * math.sin(2 * math.pi / E[0] * (x * E[3] + y * E[4] + z * E[5]) - sea.phase[e])
        u += s * E[6]; v += s * E[7]; w += s * E[8]
    return u, v, w


# ------------------------------------------------------------------ the rings of turning water
@fast
def ellip(m1):
    """K and E, complete elliptic integrals, of 1 - m1 (Abramowitz and Stegun 17.3.33, 17.3.35)."""
    L = -math.log(m1)
    K = 1.3862944 + m1 * (0.1119723 + m1 * 0.0725296) + (0.5 + m1 * (0.1213478 + m1 * 0.0288729)) * L
    E = 1.0 + m1 * (0.4630151 + m1 * 0.1077812) + m1 * (0.2452727 + m1 * 0.0412496) * L
    return K, E


@fast
def ring_flow(r, z, a, G, core):
    """(outward, along the axis) speed at radius r, height z of a ring of radius a, circulation G, smoothing core: exact for the smoothed filament."""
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
def add_ring(px, py, pz, ux, uy, uz, R, reach):
    """The same for many points in one loop, eight at a time (the logarithm is a fraction, good to 1e-4), eased to nothing at its reach."""
    c0, c1, c2, n0, n1, n2 = R[0], R[1], R[2], R[3], R[4], R[5]
    a, G, e2 = R[6], R[7], R[8] * R[8]
    f1, f2, f0 = np.float32(1), np.float32(2), np.float32(0)
    g = np.float32(G / (2 * math.pi))
    far = np.float32(3 / reach)
    for i in range(px.shape[0]):
        d0, d1, d2 = px[i] - c0, py[i] - c1, pz[i] - c2
        z = d0 * n0 + d1 * n1 + d2 * n2
        r0, r1, r2 = d0 - z * n0, d1 - z * n1, d2 - z * n2
        rr = r0 * r0 + r1 * r1 + r2 * r2 + np.float32(1e-9)
        fade = max(min(np.float32(3) - far * np.sqrt(rr + z * z), f1), f0)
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
        c = fade * g / np.sqrt(A2)
        E = E / B2
        up = c * (K + (a * a - rr - zz) * E)
        o = c * z / rr * ((rr + a * a + zz) * E - K)
        ux[i] += o * r0 + up * n0
        uy[i] += o * r1 + up * n1
        uz[i] += o * r2 + up * n2


@fast
def rings_step(rings, turn, dt, sea):
    """The shed rings (of a quarter of the animals) ride the water, their own push and each other's: four points of each are carried, and a circle is fitted back."""
    A = rings.shape[0]
    p = np.empty((4, 3)); f = np.empty(3)
    live = np.empty((A * RINGS, RING)); who = np.empty(A * RINGS, np.int64)
    n_ = 0
    for i in range(A):
        for k in range(RINGS):
            if rings[i, k, 7] > WEAK:
                live[n_] = rings[i, k]; who[n_] = i * RINGS + k; n_ += 1
    near = np.empty(A * RINGS, np.int64)
    for i in range(turn, A, 4):
        for k in range(2, RINGS):
            g = rings[i, k]
            if g[7] < WEAK:
                g[7] = 0.0
                continue
            n = g[3:6].copy()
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
            c_ = 0
            for b in range(n_):
                if who[b] != i * RINGS + k:
                    dx, dy, dz = live[b, 0] - g[0], live[b, 1] - g[1], live[b, 2] - g[2]
                    if dx * dx + dy * dy + dz * dz < 9 * live[b, 6] * live[b, 6]:
                        near[c_] = b; c_ += 1
            u0, u1, u2 = water(g[0], g[1], g[2], sea)
            for a in range(4):
                v0, v1, v2 = u0 + own * n[0], u1 + own * n[1], u2 + own * n[2]
                for b in range(c_):
                    x, y, z = at(p[a, 0], p[a, 1], p[a, 2], live[near[b]])
                    v0 += x; v1 += y; v2 += z
                p[a, 0] += v0 * dt; p[a, 1] += v1 * dt; p[a, 2] += v2 * dt
            x, y = p[0] - p[2], p[1] - p[3]
            c = (p[0] + p[1] + p[2] + p[3]) * 0.25
            nn = np.cross(x, y)
            a0 = g[6]
            if nn @ nn < 1e-6 * a0 ** 4:                            # torn apart by the others: gone
                g[7] = 0.0
                continue
            nn /= math.sqrt(nn @ nn)
            g[0:3] = c
            g[3:6] = nn
            g[6] = min(max(0.25 * (math.sqrt(x @ x) + math.sqrt(y @ y)), 0.8 * a0), 1.2 * a0)
            g[7] *= math.exp(-dt / LIFE * (1 + 2 * g[8] / a0))
            g[8] = math.sqrt(g[8] * g[8] + dt * (4 * NU + 0.010 * a0 * a0))


# ------------------------------------------------------------------ the bell and the body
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
def bell_step(q, w, B, bias, phase, S, dent, U, om, flow, h, sub, C):
    """One update of one bell, its sixteen meridians side by side. q, w [N, M]: joint angles and their speeds. S: strength; wave, the beats the signal
    takes to get half way round; uneven, how much harder the far side pulls; lead, the meridian (radians) that fires first. dent: how far a neighbour
    presses in, along the body's two sides. bias [N, M]: how each joint of this one rests otherwise than its kind's. U [3]: the body's speed (side, along the axis, other side), om [2]: its turning, in radii a beat.
    flow [N, 2]: water at the pieces (outward, along the axis), the same all round. Returns forces on the body."""
    F1 = Fx = Fz = Tx = Tz = Dax = Dto = Dla = F(0)
    A = np.empty((N * N, M), F); Jm = np.empty((N * N, M), F)
    b = np.empty((N, M), F); y = np.empty((N, M), F); inv = np.empty((N, M), F); old = np.empty((N, M), F)
    ca = np.empty((N, M), F); sa = np.empty((N, M), F); px = np.empty((N + 1, M), F); py = np.empty((N + 1, M), F)
    act = np.empty((N, M), F); hard = np.empty(M, F); press = np.empty(M, F)
    cphi = np.empty(M, F); sphi = np.empty(M, F); side = np.empty(M, F); turn = np.empty(M, F)
    a = np.empty(M, F); mx = np.empty(M, F); my = np.empty(M, F); vn = np.empty(M, F); G = np.empty(M, F); e = np.empty(M, F); t = np.empty(M, F)
    hs, ds, dphi = F(h / sub), F(DS), F(2 * math.pi / M / sub)
    for m in range(M):
        phi = m * 2 * math.pi / M
        cphi[m] = math.cos(phi); sphi[m] = math.sin(phi)
        d = abs((phi - S[3] + math.pi) % (2 * math.pi) - math.pi) / math.pi
        hard[m] = S[0] * (1 - S[2] * math.cos(phi - S[3]))           # a turn: the inside fires first, the outside strokes harder
        press[m] = max(dent[0] * cphi[m] + dent[1] * sphi[m], 0.0)
        side[m] = U[0] * cphi[m] + U[2] * sphi[m]                   # what the body's own motion does at this meridian
        turn[m] = om[0] * sphi[m] + om[1] * cphi[m]                 # speed along the axis per radius out
        for j in range(N):
            act[j, m] = pull(phase - C[8] * j / N - S[1] * d, C) if B[2, j] > 0 else 0.0
    u1, mass, drag = F(U[1]), F(C[3]), F(C[4])
    for s in range(sub):
        A[:] = F(0); b[:] = F(0); a[:] = F(0); px[0] = F(0); py[0] = F(0)
        for j in range(N):
            for m in range(M):
                old[j, m] = q[j, m]
                a[m] += q[j, m]
                sn, c = sc(a[m])
                sa[j, m] = sn; ca[j, m] = c
                px[j + 1, m] = px[j, m] + ds * c; py[j + 1, m] = py[j, m] - ds * sn
        for i in range(N):
            f0, f1 = F(flow[i, 0]), F(flow[i, 1])
            for m in range(M):
                mx[m] = F(0.5) * (px[i, m] + px[i + 1, m]); my[m] = F(0.5) * (py[i, m] + py[i + 1, m]); vn[m] = F(0)
            for j in range(i + 1):
                ij = i * N + j
                for m in range(M):
                    Jm[ij, m] = sa[i, m] * (my[m] - py[j, m]) - ca[i, m] * (mx[m] - px[j, m])
                    vn[m] += Jm[ij, m] * w[j, m]
            for m in range(M):
                c, sn = ca[i, m], sa[i, m]
                own = (side[m] - f0) * sn + (u1 + turn[m] * mx[m] - f1) * c
                rel = vn[m] + own
                area = max(mx[m], F(0.05)) * ds
                g = drag * area * (abs(rel) + F(0.25))
                G[m] = mass * area + hs * g
                t[m] = mass * area * vn[m] - hs * g * own
                f = -g * (rel + f0 * sn + f1 * c) * dphi            # on the body, in still water: what its own rings push is added whole, in body_step
                F1 += f * c; Dax += g * c * c * dphi
                Fx += f * sn * cphi[m]; Fz += f * sn * sphi[m]
                Dla += F(0.5) * g * sn * sn * dphi
                Tx += f * c * mx[m] * sphi[m]; Tz += f * c * mx[m] * cphi[m]
                Dto += F(0.5) * g * c * c * mx[m] * mx[m] * dphi
            for j in range(i + 1):
                ij = i * N + j
                for m in range(M):
                    b[j, m] += Jm[ij, m] * t[m]
                    e[m] = Jm[ij, m] * G[m]
                for k in range(j + 1):
                    jk, ik = j * N + k, i * N + k
                    for m in range(M):
                        A[jk, m] += e[m] * Jm[ik, m]
        for j in range(N):
            kp, km, hoop, b0, b1, jj = F(C[0] * B[3, j]), F(C[1] * B[4, j] * B[2, j]), F(C[2] * B[5, j]), F(B[0, j]), F(B[1, j]), j * N + j
            for m in range(M):
                ka = km * act[j, m]
                k_ = ka + kp + F(2) * hoop                          # neighbours hold each other
                own, le, ri = bias[j, m], (m - 1) % M, (m + 1) % M
                want = kp * (b0 + own + press[m] * b1) + ka * (b0 + own + hard[m] * b1) + hoop * (old[j, le] - bias[j, le] + old[j, ri] - bias[j, ri] + F(2) * own)
                b[j, m] += hs * (want - k_ * q[j, m])
                A[jj, m] += hs * (hs + F(0.05)) * k_ + F(1e-5)
        for j in range(N):                                          # Cholesky, N x N, a meridian in each lane
            jj = j * N + j
            for k in range(j):
                jk = j * N + k
                for m in range(M):
                    A[jj, m] -= A[jk, m] * A[jk, m]
            for m in range(M):
                inv[j, m] = F(1) / np.sqrt(max(A[jj, m], F(1e-9)))
            for i in range(j + 1, N):
                ij = i * N + j
                for k in range(j):
                    ik, jk = i * N + k, j * N + k
                    for m in range(M):
                        A[ij, m] -= A[ik, m] * A[jk, m]
                for m in range(M):
                    A[ij, m] *= inv[j, m]
        for j in range(N):
            for k in range(j):
                jk = j * N + k
                for m in range(M):
                    b[j, m] -= A[jk, m] * y[k, m]
            for m in range(M):
                y[j, m] = b[j, m] * inv[j, m]
        for j in range(N - 1, -1, -1):
            for k in range(j + 1, N):
                kj = k * N + j
                for m in range(M):
                    y[j, m] -= A[kj, m] * w[k, m]
            for m in range(M):
                w[j, m] = y[j, m] * inv[j, m]
                q[j, m] += hs * w[j, m]
    return F1, Fx, Fz, Tx, Tz, Dax, Dla, Dto


@fast
def outline(q, soft, ease):
    """The bell's shape [M, N + 1, (radius, height)] from its joints. ease: how often the bend is evened out along each whole meridian, over the crown and
    down the other side, because the pieces meet at small corners."""
    a = np.empty((2 * N, M), F); b = np.empty((2 * N, M), F); x = np.zeros(M, F); y = np.zeros(M, F)
    for m in range(M):
        t = F(0)
        for j in range(N):
            t += q[j, m]
            a[N + j, m] = t; a[N - 1 - j, (m + M // 2) % M] = -t
    for _ in range(ease):
        b[:] = a
        for j in range(1, 2 * N - 1):
            for m in range(M):
                a[j, m] = F(0.25) * (b[j - 1, m] + b[j + 1, m]) + F(0.5) * b[j, m]
    soft[:, 0] = 0.0
    for j in range(N):
        for m in range(M):
            s, c = sc(a[N + j, m])
            x[m] += F(DS) * c; y[m] -= F(DS) * s
            soft[m, j + 1, 0] = x[m]; soft[m, j + 1, 1] = y[m]


@fast
def body_step(i, J, B, C, dt, sub, h, beat):
    """One animal: the water at its bell, the bell, what that does to the body, and the rings. J.prev: last volume, whether closing, rings let go."""
    rad = 0.5 * J.D[i]
    T = 1.0 / J.rate[i]
    ax = J.R[i, 1]
    S, shape, rings, prev = J.S[i], J.shape[i], J.rings[i], J.prev[i]
    flow = np.zeros((N, 2)); mid = np.zeros((N, 2))
    for j in range(N):
        for m in range(M):
            mid[j, 0] += 0.5 * (shape[m, j, 0] + shape[m, j + 1, 0]) / M
            mid[j, 1] += 0.5 * (shape[m, j, 1] + shape[m, j + 1, 1]) / M
    for k in range(1, RINGS):                   # not the one still forming: its push is the jet's, below
        g = rings[k]
        if abs(g[7]) < 1e-9:
            continue
        z0 = (g[0] - J.pos[i, 0]) * ax[0] + (g[1] - J.pos[i, 1]) * ax[1] + (g[2] - J.pos[i, 2]) * ax[2]
        way = g[3] * ax[0] + g[4] * ax[1] + g[5] * ax[2]
        for j in range(N):
            o, u = ring_flow(mid[j, 0] * rad, (mid[j, 1] * rad - z0) * way, g[6], g[7], g[8])
            flow[j, 0] += o * T / rad
            flow[j, 1] += u * way * T / rad
    U = np.empty(3)
    for c in range(3):
        U[c] = (J.vel[i] @ J.R[i, c]) * T / rad
    omb = np.empty(2)
    omb[0], omb[1] = J.om[i, 0] * T, J.om[i, 1] * T
    F1, Fx, Fz, Tx, Tz, Da, Dl, Dt = bell_step(J.q[i], J.w[i], B, J.bias[i], J.phase[i], S, J.dent[i], U, omb, flow, h, sub, C)
    outline(J.q[i], shape, 0)
    V = rim = low = tx = tz = 0.0               # volume under the bell; the rim's radius and height, and how the mouth slants
    for m in range(M):
        for j in range(N):
            r = 0.5 * (shape[m, j, 0] + shape[m, j + 1, 0])
            V += r * r * (shape[m, j, 1] - shape[m, j + 1, 1]) * math.pi / M
        rim += shape[m, N, 0] / M
        low += shape[m, N, 1] / M
        phi = m * 2 * math.pi / M
        t = shape[m, N, 1] + C[17] * (shape[m, N, 0] - shape[m, N, 1])
        tx += t * math.cos(phi) * 2 / M
        tz += t * math.sin(phi) * 2 / M
    Q = (prev[0] - V) / h if prev[0] > 0 else 0.0
    prev[0] = V
    jet = C[9] * Q * abs(Q) / (math.pi * rim * rim)
    if jet < 0:
        jet *= C[10]                            # refilling is drawn from all round, not from below
    else:                                       # pressed out of the mouth: aslant in a turn, which swings the crown over to the inside
        Fx -= jet * tx; Fz -= jet * tz
        Tz -= jet * tx * C[14]; Tx -= jet * tz * C[14]
    mass = C[11]                                # bell and the water that goes with it, in radii cubed
    U1 = (U[1] * mass + h * (F1 + Da * U[1] + jet + C[13] * rings[1, 7] * T / (rad * rad) - S[4] * ax[1])) / (mass + h * (Da + C[12] * abs(U[1])))
    U0 = (U[0] * mass + h * (Fx + Dl * U[0] - S[4] * J.R[i, 0, 1])) / (mass + h * (Dl + 0.8))
    U2 = (U[2] * mass + h * (Fz + Dl * U[2] - S[4] * J.R[i, 2, 1])) / (mass + h * (Dl + 0.8))
    inertia = 0.7
    omb[0] = (omb[0] * inertia + h * (Tx + Dt * omb[0])) / (inertia + h * (Dt + C[15]))
    omb[1] = (omb[1] * inertia + h * (Tz + Dt * omb[1])) / (inertia + h * (Dt + C[15]))
    for c in range(3):
        J.vel[i, c] = (U0 * J.R[i, 0, c] + U1 * J.R[i, 1, c] + U2 * J.R[i, 2, c]) * rad / T
    J.om[i, 0], J.om[i, 1] = omb[0] / T, omb[1] / T
    # turn: om[1] tips the axis away from +side (speed along the axis per radius out along R0), om[0] along R2
    e = J.R[i, 1] - dt * (J.om[i, 1] * J.R[i, 0] + J.om[i, 0] * J.R[i, 2])
    e /= math.sqrt(e @ e)
    f = J.R[i, 0] - (J.R[i, 0] @ e) * e
    f /= math.sqrt(f @ f)
    J.R[i, 1] = e; J.R[i, 0] = f; J.R[i, 2] = np.cross(e, f) * -1.0

    # ---- the rings: 0 grows at the rim while closing, 1 under the bell while opening
    n = e - 0.7 * (tx * J.R[i, 0] + tz * J.R[i, 2])
    n /= math.sqrt(n @ n)
    closing = beat < 0.65 and (Q > 0.10 or (prev[1] > 0.5 and Q > -0.05))      # once begun, until the bell really turns: one ring a beat
    speed = Q / (math.pi * rim * rim) * rad / T                     # mean speed through the mouth, m/s
    A, O = rings[0], rings[1]
    if closing:
        # a short stroke's ring: diameter x speed / pi from starting at rest, and half the speed squared as it goes on
        # (slug model with Krueger's 2005 over-pressure), a third stronger here so that it reads
        A[7] += dt * 0.5 * speed * abs(speed)
        A[7] = max(A[7], 0.42 * 2 * rim * rad * speed)
        A[6] = 1.04 * rim * rad
        A[8] = 0.26 * rad
        d = (low - 0.10) * rad
        for c in range(3):
            A[c] = J.pos[i, c] + d * e[c]
            A[3 + c] = -n[c]
        prev[1] = 1.0
        O[7] *= math.exp(-dt / (0.35 * T))                          # the ring under the bell is pushed out with it and cancels
    elif prev[1] > 0.5:                                             # let it go: the oldest slot takes it
        k = 2 + int(prev[2]) % (RINGS - 2)
        prev[2] += 1
        rings[k] = A
        A[7] = 0.0
        prev[1] = 0.0
    if not closing:
        grow = max(-speed, 0.0) * 2 * rim * rad * 0.9
        if grow > O[7]:
            O[7] += (grow - O[7]) * min(1.0, dt / (0.12 * T))
        else:
            O[7] *= math.exp(-dt / (0.9 * T))
        O[6] = 0.66 * rim * rad
        O[8] = 0.22 * rad
        d = (low + 0.10) * rad
        for c in range(3):
            O[c] = J.pos[i, c] + d * e[c]
            O[3 + c] = n[c]


# ------------------------------------------------------------------ the strands
_m = np.r_[np.arange(TENT) * M / TENT, (np.arange(ARM) + 0.5) * M / ARM]                       # where each strand is, in meridians
_f = _m % 1
ROOT_AT = np.stack([(_m.astype(np.int64) + k) % M for k in (-1, 0, 1, 2)], 1)                    # the four meridians round it, and what each counts
ROOT_OF = np.stack([.5 * _f * (-1 + _f * (2 - _f)), 1 + .5 * _f * _f * (3 * _f - 5), .5 * _f * (1 + _f * (4 - 3 * _f)), .5 * _f * _f * (_f - 1)], 1)
ROOT_CS = np.stack([np.cos(_m * 2 * np.pi / M), np.sin(_m * 2 * np.pi / M)], 1)


@fast
def roots(i, J):
    """Where each strand starts (on the rim as it is drawn, or at the mouth), and the way it leaves: half the way the rim points, half straight back."""
    rad = 0.5 * J.D[i]
    shape, R = J.soft[i], J.R[i]
    for s in range(STRANDS):
        r = y = r0 = y0 = 0.0
        k = N if s < TENT else 1
        for c in range(4):
            m, f = ROOT_AT[s, c], ROOT_OF[s, c]
            r += f * shape[m, k, 0]; y += f * shape[m, k, 1]; r0 += f * shape[m, k - 1, 0]; y0 += f * shape[m, k - 1, 1]
        tr, ty = r - r0, y - y0
        if s >= TENT:                                               # from the mouth, under the gel
            r, y, tr, ty = (0.10, y - 0.40, 0.25, -1.0) if J.kind[i] == 0 else (0.17, y - 0.34, 0.12, -1.0)
        else:
            ty -= 1.1 * math.sqrt(tr * tr + ty * ty)
        l = 1 / (math.sqrt(tr * tr + ty * ty) + 1e-9)
        for c in range(3):
            o = ROOT_CS[s, 0] * R[0, c] + ROOT_CS[s, 1] * R[2, c]
            J.root[i, s, c] = J.pos[i, c] + rad * (r * o + y * R[1, c])
            J.way[i, s, c] = (tr * o + ty * R[1, c]) * l


@fast
def strands_step(i, J, dt, root, way, clock, roof):
    """Strands of one animal, side by side, carried by the water J.uw, then pulled back to length from the tip up (so the drag on the tail straightens
    what is above it) and from the root down. roof [N + 1, 2]: the bell's outline (radius, height), which none may pass from below."""
    axis, pos, rad = J.R[i, 1], J.pos[i], 0.5 * J.D[i]
    ac, al, dt_, per = F(1 - math.exp(-dt / 0.06)), F(1 - math.exp(-dt / 0.12)), F(dt), F(1 / dt)
    cs, sn, sink = F(math.cos(0.7)), F(math.sin(0.7)), F(0.006)
    a0, a1, a2, c0, c1, c2 = F(axis[0]), F(axis[1]), F(axis[2]), F(pos[0]), F(pos[1]), F(pos[2])
    rim, low = roof[N, 0], roof[N, 1]
    low_, rim2, one, half, tiny = F(low * rad), F((rim * rad) ** 2), F(1), F(0.5), F(1e-12)
    # everything in one array, W_ strands to a line and Q lines to a thing, so that the compiler sees nothing overlaps:
    # where they were, where they are now, their speed, the water; then lines of their own for the way on, the curl, the length
    Q = 18 * W_
    T = np.empty(13 * Q, F)
    o0, o1, o2, p0, p1, p2, v0, v1, v2, u0, u1, u2, z = 0, Q, 2 * Q, 3 * Q, 4 * Q, 5 * Q, 6 * Q, 7 * Q, 8 * Q, 9 * Q, 10 * Q, 11 * Q, 12 * Q
    w0, w1, w2, z0, z1, L, hit = z, z + W_, z + 2 * W_, z + 3 * W_, z + 4 * W_, z + 5 * W_, z + 6 * W_
    for arms in range(2):
        first, S, n = (0, TENT, TENT_N) if arms == 0 else (TENT, ARM, ARM_N)
        base = arms * TENT * TENT_N
        for c in range(3):
            for j in range(n):
                k, q = j * W_, base + j * S
                for s in range(S):
                    T[c * Q + k + s] = J.X[i, c, q + s]; T[v0 + c * Q + k + s] = J.V[i, c, q + s]; T[u0 + c * Q + k + s] = J.uw[i, c, q + s]
            for s in range(S):
                T[c * Q + n * W_ + s] = T[c * Q + (n - 1) * W_ + s]
                T[p0 + c * Q + s] = root[first + s, c]; T[w0 + c * W_ + s] = way[first + s, c]
        for s in range(S):
            g = 1.7 * (first + s) + 0.35 * clock
            T[z0 + s] = J.curl[i, first + s] * math.cos(g); T[z1 + s] = J.curl[i, first + s] * math.sin(g); T[L + s] = J.seg[i, first + s]
        for j in range(1, n):
            k = j * W_
            for s in range(S):
                q = k + s
                t0, t1, t2 = T[o0 + q + W_] - T[o0 + q - W_], T[o1 + q + W_] - T[o1 + q - W_], T[o2 + q + W_] - T[o2 + q - W_]
                l = one / (t0 * t0 + t1 * t1 + t2 * t2 + tiny)
                e0, e1, e2 = T[u0 + q] - T[v0 + q], T[u1 + q] - sink - T[v1 + q], T[u2 + q] - T[v2 + q]
                m = (e0 * t0 + e1 * t1 + e2 * t2) * l * (al - ac)
                T[p0 + q] = T[o0 + q] + dt_ * (T[v0 + q] + ac * e0 + m * t0)
                T[p1 + q] = T[o1 + q] + dt_ * (T[v1 + q] + ac * e1 + m * t1)
                T[p2 + q] = T[o2 + q] + dt_ * (T[v2 + q] + ac * e2 + m * t2)
        for sweep in range(2):
            for j in range(n - 1, 1, -1):               # from the tip up, each end giving half
                k = j * W_
                for s in range(S):
                    q = k + s
                    d0, d1, d2 = T[p0 + q] - T[p0 + q - W_], T[p1 + q] - T[p1 + q - W_], T[p2 + q] - T[p2 + q - W_]
                    g = half - half * T[L + s] / np.sqrt(d0 * d0 + d1 * d1 + d2 * d2 + tiny)
                    T[p0 + q] -= g * d0; T[p1 + q] -= g * d1; T[p2 + q] -= g * d2
                    T[p0 + q - W_] += g * d0; T[p1 + q - W_] += g * d1; T[p2 + q - W_] += g * d2
        stiff, fade, floor, keep = (J.bend[i, first], 0.60, 0.04, F(0)) if arms == 0 else (J.bend[i, first], 0.75, 0.022, F(0.04))
        for j in range(1, n):                           # from the root down: straight on from the piece before, as stiff as it is there
            b = F(stiff + floor)
            stiff *= fade
            k = j * W_
            some = F(0)
            for s in range(S):
                q = k + s
                x0, x1, x2, y0, y1 = T[w0 + s], T[w1 + s], T[w2 + s], T[z0 + s], T[z1 + s]
                y0, y1 = y0 * cs - y1 * sn, y0 * sn + y1 * cs   # its own curl: a bend whose side goes slowly round along the strand and with time
                h = one / np.sqrt(x0 * x0 + x1 * x1 + F(1e-6))
                f0, f1 = -x1 * h, x0 * h                # one way square to it; the other is their product
                # the arms keep together, trailing behind the mouth
                x0, x1, x2 = (x0 + y0 * f0 - y1 * x2 * f1 - keep * a0, x1 + y0 * f1 + y1 * x2 * f0 - keep * a1, x2 + y1 * (x0 * f1 - x1 * f0) - keep * a2)
                # with some of the way it pointed before: a slack piece, pushed together to nothing, would else come out pointing anywhere
                d0 = T[p0 + q] - T[p0 + q - W_] + F(1.5) * (T[o0 + q] - T[o0 + q - W_])
                d1 = T[p1 + q] - T[p1 + q - W_] + F(1.5) * (T[o1 + q] - T[o1 + q - W_])
                d2 = T[p2 + q] - T[p2 + q - W_] + F(1.5) * (T[o2 + q] - T[o2 + q - W_])
                l = (one - b) / np.sqrt(d0 * d0 + d1 * d1 + d2 * d2 + tiny)
                d0 = d0 * l + b * x0; d1 = d1 * l + b * x1; d2 = d2 * l + b * x2
                l = one / np.sqrt(d0 * d0 + d1 * d1 + d2 * d2 + tiny)
                x0, x1, x2 = d0 * l, d1 * l, d2 * l
                T[w0 + s] = x0; T[w1 + s] = x1; T[w2 + s] = x2; T[z0 + s] = y0; T[z1 + s] = y1
                g = T[L + s]
                x0, x1, x2 = T[p0 + q - W_] + g * x0, T[p1 + q - W_] + g * x1, T[p2 + q - W_] + g * x2
                T[p0 + q] = x0; T[p1 + q] = x1; T[p2 + q] = min(x2, F(-0.004))      # nor through the glass
                d0, d1, d2 = x0 - c0, x1 - c1, x2 - c2
                y = d0 * a0 + d1 * a1 + d2 * a2
                g = one if (y > low_) & (d0 * d0 + d1 * d1 + d2 * d2 - y * y < rim2) else F(0)
                T[hit + s] = g
                some += g
            if some > 0:                                # never up through the bell
                for s in range(S):
                    if T[hit + s] > 0:
                        under(T, k + s, p0, p1, p2, w0 + s, w1 + s, w2 + s, T[L + s], roof, rim, rad, axis, pos, arms)
        for c in range(3):
            for j in range(n):
                k, q = j * W_, base + j * S
                for s in range(S):
                    J.V[i, c, q + s] = (T[p0 + c * Q + k + s] - T[c * Q + k + s]) * per
                    J.X[i, c, q + s] = T[p0 + c * Q + k + s]


@fast
def under(T, q, p0, p1, p2, w0, w1, w2, L, roof, rim, rad, axis, pos, arms):
    """One point that may have come up through the bell is put back below it."""
    d0, d1, d2 = T[p0 + q] - pos[0], T[p1 + q] - pos[1], T[p2 + q] - pos[2]
    y = d0 * axis[0] + d1 * axis[1] + d2 * axis[2]
    r = math.sqrt(max(d0 * d0 + d1 * d1 + d2 * d2 - y * y, 0.0)) / rad
    m = 1
    while m < N and roof[m, 0] < r:
        m += 1
    top = roof[m - 1, 1] + (roof[m, 1] - roof[m - 1, 1]) * (r - roof[m - 1, 0]) / max(roof[m, 0] - roof[m - 1, 0], 1e-3)
    gel = 0.30 * max(1 - (r / rim) ** 2.4, 0.0) ** 0.8 if arms else 0.0
    over = y - (top - 0.07 - gel) * rad
    if over > 0:
        a0, a1, a2 = T[p0 + q - W_], T[p1 + q - W_], T[p2 + q - W_]
        d0, d1, d2 = T[p0 + q] - over * axis[0] - a0, T[p1 + q] - over * axis[1] - a1, T[p2 + q] - over * axis[2] - a2
        l = 1 / math.sqrt(d0 * d0 + d1 * d1 + d2 * d2 + 1e-12)
        T[w0] = d0 * l; T[w1] = d1 * l; T[w2] = d2 * l
        T[p0 + q] = a0 + L * d0 * l; T[p1 + q] = a1 + L * d1 * l; T[p2 + q] = min(a2 + L * d2 * l, -0.004)


@fast
def strands_water(i, J, sea):
    """The water at every point of its strands: the sea's own at the bell and a length below it, blended between, and the rings within reach."""
    X, uw, D, R = J.X[i], J.uw[i], J.D[i], J.R[i]
    p0, p1, p2 = J.pos[i, 0], J.pos[i, 1], J.pos[i, 2]
    a = current(p0, p1, p2, sea)
    b = current(p0 - D * R[1, 0], p1 - D * R[1, 1], p2 - D * R[1, 2], sea)
    f = np.empty(12, np.float32)
    f[0], f[1], f[2], f[3], f[4], f[5] = p0, p1, p2, -R[1, 0] / D, -R[1, 1] / D, -R[1, 2] / D
    for c in range(3):
        f[6 + c] = a[c]; f[9 + c] = b[c] - a[c]
    for j in range(PTS):
        t = min(max((X[0, j] - f[0]) * f[3] + (X[1, j] - f[1]) * f[4] + (X[2, j] - f[2]) * f[5], np.float32(0)), np.float32(1.5))
        uw[0, j] = f[6] + t * f[9]; uw[1, j] = f[7] + t * f[10]; uw[2, j] = f[8] + t * f[11]
    turn = F(2 * math.pi)
    for e in range(len(EDDY)):
        E = EDDY[e]
        k = 1 / E[0]
        k0, k1, k2, k3, a0, a1, a2 = F(k * E[3]), F(k * E[4]), F(k * E[5]), F(-sea.phase[e] / (2 * math.pi)), F(sea.flow[4] * E[2] * E[6]), F(sea.flow[4] * E[2] * E[7]), F(sea.flow[4] * E[2] * E[8])
        for j in range(PTS):
            q = X[0, j] * k0 + X[1, j] * k1 + X[2, j] * k2 + k3
            s, _ = sc((q - np.floor(q + F(0.5))) * turn)
            uw[0, j] += a0 * s; uw[1, j] += a1 * s; uw[2, j] += a2 * s
    g = np.empty(RING, np.float32)
    A_ = TENT * TENT_N
    c0, c1, c2 = p0 - 0.6 * D * R[1, 0], p1 - 0.6 * D * R[1, 1], p2 - 0.6 * D * R[1, 2]
    for b_ in range(len(J.D)):
        for k in range(RINGS):
            o = J.rings[b_, k]
            if o[7] < WEAK:
                continue
            if b_ != i:
                dx, dy, dz = o[0] - c0, o[1] - c1, o[2] - c2
                far = 1.3 * D + o[6]
                if dx * dx + dy * dy + dz * dz > far * far:
                    continue
            for c in range(RING):
                g[c] = o[c]
            g[7] *= SLIP
            add_ring(X[0, :A_], X[1, :A_], X[2, :A_], uw[0, :A_], uw[1, :A_], uw[2, :A_], g, 6 * o[6])
            g[7] *= 0.35                                            # the arms are broad and slow: they hardly notice the beat
            add_ring(X[0, A_:], X[1, A_:], X[2, A_:], uw[0, A_:], uw[1, A_:], uw[2, A_:], g, 6 * o[6])


# ------------------------------------------------------------------ what each one does
@fast
def plan(i, J, C, sea, t):
    """Once a beat, as it begins: where it would go, and so how this beat goes. Everything it wants it gets only through the beat."""
    X, y0, H = sea.size[0], sea.size[1], sea.size[2]
    D, st = J.D[i], J.style[i]
    x, y, z = J.pos[i, 0], J.pos[i, 1], J.pos[i, 2]
    e = J.R[i, 1]
    d0, d1, d2 = J.wander[i, 0], J.wander[i, 1] + st[4], J.wander[i, 2]
    d1 += st[0] * min(max((J.band[i] - y) / 0.13, -2.0), 2.0)
    full, _ = deep(x, sea)
    zone = -(0.52 * D + 0.07) if J.near[i] > t else -J.zone[i] * full
    d2 += min(max((zone - z) / 0.30, -1.0), 1.0) * (2.2 if J.near[i] > t else 0.7)
    # the edges, felt from where it will be in ten seconds: turn away by swimming
    a, l = 0.10, 0.17 + 0.5 * D
    x1, y1, z1 = x + a * e[0], y + a * e[1], z + a * e[2]
    d1 += 4 * min(max(1 - (y1 - y0) / l, 0.0), 1.2) - 4 * min(max(1 - (y0 + H - y1) / l, 0.0), 1.2)
    l = 0.10 + 0.5 * D if J.near[i] > t else 0.20 + 0.5 * D
    d2 += 4 * min(max(1 - (z1 + full) / l, 0.0), 1.2) - 4 * min(max(1 - -z1 / l, 0.0), 1.2)
    l = 0.30 + 0.5 * D
    d0 += 4 * min(max(1 - (x1 + X) / l, 0.0), 1.2) - 4 * min(max(1 - (X - x1) / l, 0.0), 1.2)
    l = math.sqrt(d0 * d0 + d1 * d1 + d2 * d2) + 1e-6
    s0 = (d0 * J.R[i, 0, 0] + d1 * J.R[i, 0, 1] + d2 * J.R[i, 0, 2]) / l
    s1 = (d0 * e[0] + d1 * e[1] + d2 * e[2]) / l
    s2 = (d0 * J.R[i, 2, 0] + d1 * J.R[i, 2, 1] + d2 * J.R[i, 2, 2]) / l
    off = math.atan2(math.sqrt(s0 * s0 + s2 * s2), s1)
    hard = min(off / 0.7, 1.0)
    S = J.S[i]
    if hard > 0.15 and (off < 2.5 or S[2] < 0.3):                    # what is right behind it, it goes on turning to by the way it began
        S[3] = math.atan2(s2, s0)
    crystal = J.kind[i] == 1
    S[0] = J.stroke[i] * (0.86 + 0.28 * rnd(J.rs, i) if not crystal else 0.62 + 0.45 * rnd(J.rs, i)) * (1 + 0.12 * hard)
    S[1] = 0.05 + 0.13 * hard
    S[2] = 0.06 + C[16] * (0.9 + 0.1 * rnd(J.rs, i)) * hard
    J.tempo[i] = (0.88 + 0.24 * rnd(J.rs, i)) * (1 + 0.22 * math.sin(st[2] * t + st[3])) * (1 - 0.2 * J.crowd[i]) * (1.12 if J.near[i] > t else 1.0)
    # after it, a glide: long or hardly any, and none while it has to turn; now and then one rests, open, and sinks
    J.held[i] = 0.0
    g = rnd(J.rs, i)
    J.gap[i] = (0.2 + 0.8 * g if rnd(J.rs, i) < 0.4 else 1.5 + 4.0 * g) * (1 - 0.85 * hard) * (0.25 if crystal else math.sqrt(D / 0.15)) * (0.2 if J.near[i] > t else 1.0)
    if J.near[i] < t and hard < 0.6 and y > y0 + 0.45 * H and rnd(J.rs, i) < 0.02:
        J.gap[i] = 10 + 10 * g
        J.rest[i] = t + J.gap[i] + 1 / J.rate[i]
    J.beats[i] += 1


@fast
def contacts(J, sea):
    """Bells that touch press apart at 2 cm/s at most and dent; the same keeps one that did not turn in time in the water."""
    A = len(J.D)
    J.push[:] = 0; J.crowd[:] = 0
    want = np.zeros((A, 3))
    X, y0, H = sea.size[0], sea.size[1], sea.size[2]
    c = np.empty((A, 3))
    for i in range(A):
        for k in range(3):
            c[i, k] = J.pos[i, k] - MID * J.D[i] * J.R[i, 1, k]
    for i in range(A):
        for j in range(i):
            d0, d1, d2 = c[i, 0] - c[j, 0], c[i, 1] - c[j, 1], c[i, 2] - c[j, 2]
            mean = 0.5 * (J.D[i] + J.D[j])
            r = d0 * d0 + d1 * d1 + d2 * d2
            if r > 2.25 * mean * mean:
                continue
            r = math.sqrt(r) + 1e-6
            near = 1 - r / (1.5 * mean)
            J.crowd[i] = min(J.crowd[i] + near, 1.0); J.crowd[j] = min(J.crowd[j] + near, 1.0)
            touch = 1 - r / (0.75 * mean)
            if touch > 0:
                v = 0.02 * min(3 * touch, 1.0) / r
                si = J.D[j] ** 2 / (J.D[i] ** 2 + J.D[j] ** 2)       # the smaller gives way more
                for k, d in ((0, d0), (1, d1), (2, d2)):
                    J.push[i, k] += 2 * v * si * d; J.push[j, k] -= 2 * v * (1 - si) * d
                    want[i, k] -= min(1.2 * touch, 0.5) * d / r; want[j, k] += min(1.2 * touch, 0.5) * d / r
    for i in range(A):
        l = math.sqrt(J.push[i] @ J.push[i])
        if l > 0.02:
            J.push[i] *= 0.02 / l
        r = 0.5 * J.D[i]
        full, _ = deep(c[i, 0], sea)
        for k, lo, hi in ((0, -X, X), (1, y0, y0 + H), (2, -full, 9.0)):
            J.push[i, k] += 0.03 * (min(max(1 - (c[i, k] - lo) / r, 0.0), 1.0) - min(max(1 - (hi - c[i, k]) / r, 0.0), 1.0))
        glass = min(max((r + 0.015 + c[i, 2]) / 0.03, 0.0), 1.0)    # the water between a bell and the glass gives, but not all of it
        J.push[i, 2] -= 0.05 * glass * glass
        want[i, 2] += 0.4 * glass
        for k in range(2):
            J.dent[i, k] += (want[i] @ J.R[i, 2 * k] - J.dent[i, k]) * 0.06


@fast
def update(i, J, bells, tune, sea, dt, ns, sub, t):
    """One animal, dt on: what it is drawn as goes from rowa to rowb over that time."""
    J.ca[i] = J.cb[i]; J.rowa[i] = J.rowb[i]
    k = math.exp(-dt / 12)                                          # heading memory
    s = math.sqrt(1 - k * k)
    for c in range(3):
        J.wander[i, c] = J.wander[i, c] * k + s * gauss(J.rs, i) * 0.9
    a = J.style[i, 1] * dt                                          # a few go round and round
    J.wander[i, 0], J.wander[i, 2] = J.wander[i, 0] - a * J.wander[i, 2], J.wander[i, 2] + a * J.wander[i, 0]
    h = dt * J.rate[i]
    p = J.phase[i]
    beat = p - math.floor(p)
    if beat > 0.97 and J.held[i] < J.gap[i]:                        # open and still: it glides
        J.held[i] += dt
    else:
        J.phase[i] += h * J.tempo[i]
        if math.floor(J.phase[i]) > math.floor(p):
            plan(i, J, tune[J.kind[i]], sea, t)
    J.S[i, 4] = 0.16 if J.rest[i] < t else 0.25
    body_step(i, J, bells[J.kind[i]], tune[J.kind[i]], dt, sub, h, beat)
    u = water(J.pos[i, 0], J.pos[i, 1], J.pos[i, 2], sea)
    for c in range(3):
        J.pos[i, c] += (J.vel[i, c] + u[c] + J.push[i, c]) * dt
    outline(J.q[i], J.soft[i], 3)
    root, way = J.root[i].copy(), J.way[i].copy()
    roots(i, J)
    roof = np.zeros((N + 1, 2))
    for j in range(N + 1):
        for m in range(M):
            roof[j, 0] += J.soft[i, m, j, 0] / M; roof[j, 1] += J.soft[i, m, j, 1] / M
    J.wet[i] += 1
    if ns > 1 or dt > 0.05 or J.wet[i] % 2 == 0:              # the far ones' water every other time
        strands_water(i, J, sea)
    for k_ in range(1, ns + 1):
        f = k_ / ns
        strands_step(i, J, dt / ns, root + f * (J.root[i] - root), way + f * (J.way[i] - way), t, roof)
    row(i, J, roof, t)


@fast
def row(i, J, roof, t):
    """Its row of the message: centimetres in Unreal's axes (-z, x, y) from its middle."""
    out, R, D = J.rowb[i], J.R[i], J.D[i]
    rad = 0.5 * D
    for c in range(3):
        J.cb[i, c] = J.pos[i, c] - MID * D * R[1, c]
    o0, o1, o2 = J.cb[i, 0], J.cb[i, 1], J.cb[i, 2]
    for m in range(M):
        phi = m * 2 * math.pi / M
        cp, sp = 100 * rad * math.cos(phi), 100 * rad * math.sin(phi)
        for j in range(N + 1):
            x, y = J.soft[i, m, j, 0], 100 * rad * (J.soft[i, m, j, 1] + 2 * MID)
            q = m * (N + 1) + j
            out[q, 0] = -(x * (cp * R[0, 2] + sp * R[2, 2]) + y * R[1, 2])
            out[q, 1] = x * (cp * R[0, 0] + sp * R[2, 0]) + y * R[1, 0]
            out[q, 2] = x * (cp * R[0, 1] + sp * R[2, 1]) + y * R[1, 1]
    q = M * (N + 1)
    for S, n, at_ in ((TENT, TENT_N, 0), (ARM, ARM_N, TENT * TENT_N)):
        for s in range(S):
            for j in range(n):
                k = at_ + j * S + s
                out[q, 0] = -100 * (J.X[i, 2, k] - o2); out[q, 1] = 100 * (J.X[i, 0, k] - o0); out[q, 2] = 100 * (J.X[i, 1, k] - o1)
                q += 1
    out[0, 3] = 100 * rad * WIDE[J.kind[i]]
    out[1, 3], out[2, 3], out[3, 3] = -100 * R[1, 2], 100 * R[1, 0], 100 * R[1, 1]
    q = min(max((t - J.light[i]) / 3.0, 0.0), 1.0)
    out[4, 3] = 100 * q * q * (3 - 2 * q)
    out[5, 3] = 100 * min(max(1 - roof[N, 0] / WIDE[J.kind[i]], 0.0), 1.0)
    out[6, 3] = 0.5 * t + 1.7 * i                                   # radians; wrapped only as it is sent (fill)


@fast
def in_view(x, y, z, m, wins):
    """Whether a point is within m metres of any window's view. wins: eye x y z, left, right, bottom, top."""
    for k in range(len(wins)):
        w = wins[k]
        s = (w[2] - z) / w[2]
        if w[0] + (w[3] - w[0]) * s - m < x < w[0] + (w[4] - w[0]) * s + m and w[1] + (w[5] - w[1]) * s - m < y < w[1] + (w[6] - w[1]) * s + m:
            return True
    return False


@fast
def group_step(tick, t, J, bells, tune, sea, wins):
    """One tick. Each animal is worked out every second tick (every fourth where no window sees it) and drawn between the two states."""
    rings_step(J.rings, tick % 4, 4 * DT, sea)
    if tick % 2 == 0:
        contacts(J, sea)
    for i in range(len(J.D)):
        if tick < J.since[i] + J.period[i]:
            continue
        long = 2.6                       # how far its strands reach
        seen = in_view(J.cb[i, 0], J.cb[i, 1], J.cb[i, 2], long * J.D[i] + 0.05, wins)
        p = 2 if seen or (tick // 2 + i // 2) % 2 else 4
        J.since[i] = tick; J.period[i] = p
        update(i, J, bells, tune, sea, p * DT, 2 if seen and J.cb[i, 2] > -0.5 else 1, 2, t)


# ------------------------------------------------------------------ the specks, and what is sent
@fast
def specks_step(tick, p, v, own, near, hold, of, J, sea, wins):
    """Specks ride the sea, the rings and the water that each moving bell pushes aside. Each stays in one window's view: one that drifts out of it comes
    in on the other side, unseen (hold). A quarter of them get their speed worked out on each tick."""
    n = p.shape[1]
    a, b = n * (tick % 4) // 4, n * (tick % 4 + 1) // 4
    x, y, z, vx, vy, vz = p[0, a:b], p[1, a:b], p[2, a:b], v[0, a:b], v[1, a:b], v[2, a:b]
    for i in range(tick % 32, n, 32):                               # the sea hardly changes on the way they go in half a second
        own[0, i], own[1, i], own[2, i] = water(p[0, i], p[1, i], p[2, i], sea)
    for c in range(3):
        for i in range(a, b):
            v[c, i] = own[c, i]
    g = np.empty(RING, np.float32); gr = np.zeros((6, b - a), np.float32)
    for k in range(len(J.D)):
        e, D = J.R[k, 1], J.D[k]
        for j in range(RINGS):
            o = J.rings[k, j]
            if o[7] < WEAK or not in_view(o[0], o[1], o[2], 4 * o[6], wins):
                continue
            for c in range(RING):
                g[c] = o[c]
            reach = 4.0 * g[6]
            m = 0
            for i in range(b - a):
                d0, d1, d2 = x[i] - g[0], y[i] - g[1], z[i] - g[2]
                near[m] = i
                m += d0 * d0 + d1 * d1 + d2 * d2 < reach * reach
            for i in range(m):
                q = near[i]
                gr[0, i] = x[q]; gr[1, i] = y[q]; gr[2, i] = z[q]; gr[3, i] = 0; gr[4, i] = 0; gr[5, i] = 0
            add_ring(gr[0, :m], gr[1, :m], gr[2, :m], gr[3, :m], gr[4, :m], gr[5, :m], g, reach)
            for i in range(m):
                q = near[i]
                vx[q] += gr[3, i]; vy[q] += gr[4, i]; vz[q] += gr[5, i]
        r = np.float32(0.42 * D)
        c0, c1, c2 = np.float32(J.pos[k, 0] - 0.12 * D * e[0]), np.float32(J.pos[k, 1] - 0.12 * D * e[1]), np.float32(J.pos[k, 2] - 0.12 * D * e[2])
        if not in_view(c0, c1, c2, 3 * r, wins):
            continue
        u0, u1, u2 = J.vel[k, 0], J.vel[k, 1], J.vel[k, 2]
        for i in range(b - a):
            d0, d1, d2 = x[i] - c0, y[i] - c1, z[i] - c2
            r2 = d0 * d0 + d1 * d1 + d2 * d2
            if r2 > 9 * r * r:
                continue
            l = math.sqrt(r2) + 1e-9
            s = 0.35 * (r / max(l, r)) ** 3
            m_ = (u0 * d0 + u1 * d1 + u2 * d2) / (l * l)
            for c, d, u in ((0, d0, u0), (1, d1, u1), (2, d2, u2)):
                v[c, a + i] += s * (3 * m_ * d - u) if l > r else 2 * s * u
    back = sea.size[3]
    for i in range(n):
        p[0, i] += DT * v[0, i]; p[1, i] += DT * v[1, i]; p[2, i] += DT * v[2, i]
        hold[i] = max(hold[i] - 1, 0)
        if p[2, i] > -0.02:
            p[2, i] = -back; hold[i] = 5
        elif p[2, i] < -back:
            p[2, i] = -0.02; hold[i] = 5
        w = wins[of[i]]
        s = (w[2] - p[2, i]) / w[2]
        for c, lo, hi in ((0, w[3], w[4]), (1, w[5], w[6])):
            lo, hi = w[c] + (lo - w[c]) * s - 0.04, w[c] + (hi - w[c]) * s + 0.04
            if p[c, i] < lo:
                p[c, i] += hi - lo; hold[i] = 5
            elif p[c, i] > hi:
                p[c, i] -= hi - lo; hold[i] = 5
        if hold[i] == 5:                                            # where it has got to is other water
            own[0, i], own[1, i], own[2, i] = water(p[0, i], p[1, i], p[2, i], sea)
            v[0, i] = own[0, i]; v[1, i] = own[1, i]; v[2, i] = own[2, i]


@fast
def fill(tick, J, out, middle, p, v, hold, bright, back, specks):
    """What is drawn on this tick: every animal between its two states, and the specks."""
    for i in range(len(J.D)):
        f = min((tick - J.since[i] + 1) / J.period[i], 1.0)
        f_ = np.float32(f)
        for c in range(3):
            middle[i, c] = J.ca[i, c] + f * (J.cb[i, c] - J.ca[i, c])
        a, b, o = J.rowa[i].reshape(4 * TEX), J.rowb[i].reshape(4 * TEX), out[i].reshape(4 * TEX)
        for q in range(4 * TEX):
            o[q] = a[q] + f_ * (b[q] - a[q])
        o[27] = o[27] % F(40 * math.pi)                # so any twentieth of it still joins up
    for i in range(p.shape[1]):
        o = specks[i // TEX, i % TEX]
        z = -p[2, i]
        o[0] = 100 * z; o[1] = 100 * p[0, i]; o[2] = 100 * p[1, i]
        near, far = min(max((z - 0.02) / 0.08, 0.0), 1.0), min(max((back - z) / 0.25, 0.0), 1.0)      # those that come and go front or back do it dark
        sp = math.sqrt(v[0, i] ** 2 + v[1, i] ** 2 + v[2, i] ** 2)
        o[3] = 0.0 if hold[i] else min(100 * bright[i] * near * far * (1 + 0.5 * min(max(sp / 0.03 - 1, 0.0), 1.5)), 100.0)


numba.config.CACHE_DIR = _was


# ------------------------------------------------------------------ the scene switch's interface
class Cast:
    def __init__(self, seed: int, path: Path = SCENE):
        self.scene = json.loads(Path(path).read_text())
        self.species = sorted(self.scene["species"], key=lambda s: s["id"])
        self.first, n = {}, 0
        for s in self.species:
            if s["count"] > s["capacity"]:
                raise ValueError(f"{s['name']}: count {s['count']} is over its capacity {s['capacity']}")
            self.first[s["id"]] = n
            n += s["count"]
        if n > SPECK_ROW:
            raise ValueError(f"{n} jellies: the message has {SPECK_ROW} rows for them")
        self.n = n
        self.kind = np.concatenate([np.full(s["count"], s["id"]) for s in self.species])
        self.seed = np.random.default_rng([seed, 1]).integers(1, 2**32, n, dtype=np.uint32)

    def roster(self) -> np.ndarray:
        r = np.zeros(self.n, P.ROST)
        for i in range(self.n):                                   # the variant is the animal's row in the points
            r[i] = (i, self.kind[i], i, 1.0, (255, 255, 255, 255), self.seed[i])
        return r

    def control_list(self) -> list[dict]:
        return [{k: s[k] for k in ("id", "name", "mesh", "capacity", "wpo_cm")} for s in self.species]


def _windows(views) -> np.ndarray:
    """Eye x y z, left, right, bottom, top of each different window; one plain 75-inch pane without any."""
    out = {}
    for v in views or [{"eye": [0, -.2, 2.0], "ll": [-.825, -.464, 0], "lr": [.825, -.464, 0], "ul": [-.825, .464, 0]}]:
        e = v.get("eye") or [(v["ll"][0] + v["lr"][0]) / 2, -.2, 2.0]
        w = (*e, v["ll"][0], v["lr"][0], v["ll"][1], v["ul"][1])
        out[tuple(round(c, 2) for c in w)] = w
    return np.array([out[k] for k in sorted(out, key=lambda k: k[3])], float)


class World:
    dt = DT

    def __init__(self, scene_dir=None, seed: int = 0, views: list[dict] | None = None, night: float = 0.0, scene: Path = SCENE):
        self.cast = Cast(seed, scene)
        self.wins = _windows(views)
        self.rng = r = np.random.default_rng([seed, 2])
        self.tick, self.t, self.night = 0, 0.0, float(night)
        self.sea = self._sea(self.cast.scene["water"])
        self.J = self._animals(r)
        self.next_near, self.gather_until, self.history = float(r.uniform(20, 60)), -1.0, []
        self._specks(self.cast.scene["specks"], r)
        self.out = np.zeros((self.cast.n, TEX, 4), np.float32)
        self.middle = np.zeros((self.cast.n, 3))
        self.jumped = True
        for _ in range(240):                                      # the strands and the beats find themselves
            self._move()
        self.J.light[:] = self.t + r.uniform(0, 2.5, self.cast.n)   # they come up out of the dark, not all at once
        self._programme()
        self._fill()

    def _sea(self, s) -> Sea:
        """The water: as long as what the windows see, and behind a wide wall between two of them, where nobody looks, a narrower passage."""
        wins, back = self.wins, s["depth"]
        at_ = [(w[0] + (w[k] - w[0]) * (1 + 0.55 * back / w[2])) for w in wins for k in (3, 4)]
        X = max(abs(min(at_)), abs(max(at_)))
        xs = np.linspace(-X, X, 257)
        seen = np.zeros(len(xs), bool)
        for w in wins:
            f = 1 + back / w[2]
            seen |= (xs > min(w[3], w[0] + (w[3] - w[0]) * f) - .1) & (xs < max(w[4], w[0] + (w[4] - w[0]) * f) + .1)
        seen[:np.argmax(seen)] = True
        seen[len(seen) - np.argmax(seen[::-1]):] = True
        d = np.where(seen, back, s["passage"])
        k = np.exp(-(np.arange(-60, 61) * (xs[1] - xs[0]) / 0.16) ** 2)
        d = np.convolve(np.pad(d, 60, mode="edge"), k / k.sum(), "valid")
        r = self.rng
        self.ways = r.uniform(0, 2 * np.pi, 12)
        sea = Sea(xs, d, np.gradient(d, xs), np.array([X, s["floor"], s["top"] - s["floor"], back]), np.zeros(5), np.zeros(len(EDDY)))
        self.way = float(r.choice([-1.0, 1.0]))                   # which way round the loop goes: it never turns
        self._weather(sea)
        return sea

    def _weather(self, sea) -> None:
        """The slow changes of the water, with periods that do not divide into each other."""
        s, t, w = self.cast.scene["water"], self.t, self.ways
        def wave(k, period):
            return math.sin(2 * math.pi * t / period + w[k])
        sea.flow[0] = self.way * s["loop"] * s["depth"] / math.pi * (1 + 0.17 * wave(0, 1190) + 0.08 * wave(1, 431))
        want = s["gather"] * (0.5 + 0.5 * wave(2, 1510)) if t > getattr(self, "gather_until", -1) else s["gather"]
        sea.flow[1] += (want - sea.flow[1]) * (1.0 if t == 0 else 1 / 40)      # asked for once a second: an event swells over a minute
        sea.flow[2] = s["wander"] * (0.8 * wave(3, 3370) + 0.3 * wave(4, 977))
        sea.flow[3], sea.flow[4] = s["reach"], s["eddies"]

    def _odd(self, kind, r):
        """No bell is a neat dome: each is flatter or deeper than its kind, sags to one side, is wavy and has a notch, all of it its own."""
        A = len(kind)
        deep, part = r.uniform(-.35, .18, A), np.where(kind == 0, 1.0, .35)
        return dict(deep=deep * part, size=r.uniform(.4, 1.0, (A, 3)) * (.34, .28, .20) * part[:, None], at=r.uniform(0, 2 * np.pi, (A, 3)), turn=r.normal(0, .025, (A, 3)),
                    notch=r.uniform(0, .55, A) * part, where=r.uniform(0, M, A), sag=r.uniform(.1, .4, A) * part)

    def _shapes(self) -> None:
        """How each bell rests now: its own oddness goes slowly round it, and the side that is lowest sags."""
        J, o, phi = self.J, self.odd, np.arange(M) * 2 * np.pi / M
        k = np.arange(1, 4)
        lean = ((o["size"] * (1 + .35 * np.sin(.11 * self.t * o["turn"] / .025 + 2 * o["at"])))[:, None] * np.cos(phi[None, :, None] * k + o["at"][:, None] + o["turn"][:, None] * self.t)).sum(2)
        lean -= o["sag"][:, None] * (np.cos(phi) * J.R[:, 0, 1:2] + np.sin(phi) * J.R[:, 2, 1:2])       # + bends the rim down and in
        d = (phi / (2 * np.pi) * M - o["where"][:, None] + M / 2) % M - M / 2
        lean += o["notch"][:, None] * np.exp(-(d / .9) ** 2)
        J.bias[:] = SPREAD[:, None] * lean[:, None] + (o["deep"][:, None] * BELL[J.kind, 0])[:, :, None]

    def _animals(self, r) -> Jelly:
        A, sp, sea = self.cast.n, {s["id"]: s for s in self.cast.species}, self.sea
        X, y0, H, _ = sea.size
        kind = self.cast.kind.astype(np.int64)
        D = np.zeros(A)
        for s in sp.values():                                     # one of every size from the smallest to the largest, most near the middle
            n = s["count"]
            z = np.sort(r.normal(0, 1, (400, n)), 1).mean(0)
            d = np.clip(s["size"][1] * np.exp(s["spread"] * z + r.normal(0, .02, n)), s["size"][0], s["size"][2])
            if n > 3:
                d[-1], d[0] = s["size"][2], s["size"][0]
            D[kind == s["id"]] = r.permutation(d)
        by = lambda key: np.array([sp[k][key] for k in kind], float)
        rate = by("rate") * (D / by("size_at")) ** -0.5 * r.uniform(.88, 1.12, A)
        pos = np.zeros((A, 3))
        for i in range(A):                                        # each where it is furthest, for its size, from those before it
            t = np.stack([r.uniform(-X + .2, X - .2, 60), r.normal(y0 + .60 * H, .20 * H, 60).clip(y0 + .15 * H, y0 + .85 * H), r.uniform(.12, .88, 60)], 1)
            t[:, 2] = -t[:, 2] * np.interp(t[:, 0], sea.xs, sea.deep)
            t = t[t[:, 2] < -.5 * D[i] - .06]
            gap = np.min(np.linalg.norm(t[:, None] - pos[None, :i], axis=2) / (.5 * (D[i] + D[None, :i])), 1) if i else np.zeros(len(t))
            pos[i] = t[int(np.argmax(np.minimum(gap, 1.6) + r.uniform(0, .3, len(t))))]
        ax = r.normal(0, .8, (A, 3)) + (0, .6, 0)
        ax /= np.linalg.norm(ax, axis=1, keepdims=True)
        side = np.cross(ax, np.where(np.abs(ax[:, 2:]) < .9, [[0, 0, 1.0]], [[1.0, 0, 0]]))
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        rest = BELL[kind, 0]
        a = np.cumsum(rest, 1)
        shape = np.zeros((A, M, N + 1, 2))
        shape[:, :, 1:, 0], shape[:, :, 1:, 1] = np.cumsum(DS * np.cos(a), 1)[:, None], -np.cumsum(DS * np.sin(a), 1)[:, None]
        rim = np.arange(STRANDS) < TENT
        long = np.where(rim, r.uniform(0, 1, (A, STRANDS)) * np.ptp([s["strands"] for s in sp.values()], 1)[kind][:, None] + np.array([s["strands"][0] for s in sp.values()])[kind][:, None],
                        r.uniform(0, 1, (A, STRANDS)) * np.ptp([s["arms"] for s in sp.values()], 1)[kind][:, None] + np.array([s["arms"][0] for s in sp.values()])[kind][:, None])
        S = np.zeros((A, 5))
        S[:, 1], S[:, 2], S[:, 3] = .06, .08, r.uniform(0, 2 * np.pi, A)
        stroke = by("stroke") * r.uniform(.93, 1.07, A)
        S[:, 0] = stroke
        style = np.zeros((A, 5))
        keeps = r.uniform(0, 1, A) < .7
        style[:, 0] = np.where(keeps, 1.0, .35)
        style[:, 1] = np.where(r.uniform(0, 1, A) < .12, r.choice([-1, 1], A) * r.uniform(.18, .3, A), 0)
        style[:, 2], style[:, 3] = 2 * np.pi / r.uniform(50, 100, A), r.uniform(0, 2 * np.pi, A)
        style[:, 4] = r.uniform(.1, .8, A)
        band = np.where(keeps, r.normal(y0 + .64 * H, .05 * H, A), r.uniform(y0 + .22 * H, y0 + .82 * H, A))
        rings = np.zeros((A, RINGS, RING))
        rings[:, :, 6], rings[:, :, 8], rings[:, :, 4] = .05, .02, 1
        f32 = lambda *s: np.zeros((A, *s), np.float32)
        J = Jelly(kind=kind, D=D, rate=rate, phase=r.uniform(0, 1, A), tempo=np.ones(A), stroke=stroke, S=S, q=np.repeat(rest[:, :, None], M, 2).astype(np.float32),
                  w=np.zeros((A, N, M), np.float32), shape=shape, soft=shape.copy(), pos=pos, vel=np.zeros((A, 3)), R=np.stack([side, ax, -np.cross(ax, side)], 1).copy(),
                  om=np.zeros((A, 2)), rings=rings, prev=np.zeros((A, 3)), X=f32(3, PTS), V=f32(3, PTS),
                  seg=long * D[:, None] / np.where(rim, TENT_N - 1, ARM_N - 1), curl=np.where(rim, np.where(kind[:, None] == 0, .06, r.uniform(.02, .2, (A, STRANDS))), r.uniform(.02, .07, (A, STRANDS))),
                  bend=np.where(rim, .7, .45) * np.ones((A, 1)), root=np.zeros((A, STRANDS, 3)), way=np.zeros((A, STRANDS, 3)), uw=f32(3, PTS),
                  rowa=f32(TEX, 4), rowb=f32(TEX, 4), ca=pos.copy(), cb=pos.copy(), since=np.arange(A) % 2, period=np.ones(A, np.int64), wander=r.normal(0, .9, (A, 3)),
                  band=band, zone=r.uniform(.15, .85, A), style=style, rest=np.zeros(A), near=np.zeros(A), push=np.zeros((A, 3)), dent=np.zeros((A, 2)), crowd=np.zeros(A),
                  rs=r.integers(1, 2**63, A, dtype=np.uint64), beats=np.zeros(A, np.int64), light=np.full(A, 1e9), wet=np.arange(A) // 2, gap=np.zeros(A), held=np.zeros(A), bias=f32(N, M))
        self.J, self.odd = J, self._odd(kind, r)
        self._shapes()
        J.q[:] += J.bias
        for i in range(A):
            outline(J.q[i], J.soft[i], 3)
            roots(i, J)
            for s in range(STRANDS):                              # side by side: point 0 of all of them, then point 1
                k = np.arange(TENT_N) * TENT + s if s < TENT else TENT * TENT_N + np.arange(ARM_N) * ARM + s - TENT
                J.X[i][:, k] = J.root[i, s][:, None] - J.R[i, 1][:, None] * J.seg[i, s] * np.arange(len(k))
            row(i, J, J.soft[i].mean(0), 0.0)
        J.ca[:], J.rowa[:] = J.cb, J.rowb
        return J

    def _specks(self, s, r) -> None:
        n, back = s["count"], self.sea.size[3]
        if n > (80 - SPECK_ROW) * TEX:
            raise ValueError(f"{n} specks do not fit in the message")
        self.of = np.arange(n) % len(self.wins)
        w = self.wins[self.of]
        far = r.uniform(0, 1, n)                                  # even in the water: the view widens with depth
        E = w[:, 2]
        z = np.cbrt(E ** 3 + far * ((E + back) ** 3 - E ** 3)) - E
        f = 1 + z / E
        self.p = np.stack([w[:, c] + (w[:, lo] - w[:, c] + r.uniform(0, 1, n) * (w[:, hi] - w[:, lo])) * f for c, lo, hi in ((0, 3, 4), (1, 5, 6))] + [-z]).astype(np.float32)
        self.own = np.array([water(*q, self.sea) for q in self.p.T.astype(float)], np.float32).T.copy()
        self.v, self.hold, self.near = np.zeros_like(self.p), np.zeros(n, np.int64), np.zeros(n + 1, np.int64)
        self.bright = np.clip(s["dim"] * r.lognormal(0, .7, n), .02, .6).astype(np.float32)
        big = r.choice(n, s["bright"], replace=False)             # a few large and bright
        self.bright[big] = r.uniform(.65, 1.0, len(big))
        self.speck_rows = np.zeros((-(-n // TEX), TEX, 4), np.float32)

    # ------------------------------------------------------------------------------------------------ the interface

    def _move(self) -> None:
        self.tick += 1
        self.t = self.tick * DT
        if self.tick % 60 == 0:
            self._weather(self.sea)
        if self.tick % 60 == 45:
            self._shapes()
        self.sea.phase[:] = (2 * np.pi * self.t / EDDY[:, 1] + self.ways[5:5 + len(EDDY)]) % (2 * np.pi)
        group_step(self.tick, self.t, self.J, BELL, TUNE, self.sea, self.wins)
        specks_step(self.tick, self.p, self.v, self.own, self.near, self.hold, self.of, self.J, self.sea, self.wins)

    def _fill(self) -> None:
        was = self.out[:, 6, 3].copy()
        fill(self.tick, self.J, self.out, self.middle, self.p, self.v, self.hold, self.bright, self.sea.size[3], self.speck_rows)
        self.wrapped = self.out[:, 6, 3] < was - 60               # the ruffles' phase began again: that one row is not to be blended

    def step(self) -> None:
        self._move()
        if self.tick % 60 == 30:
            self._programme()
        self._fill()

    def _programme(self) -> None:
        """Now and then a big one comes to the glass."""
        if self.t > self.next_near:
            self.next_near = self.t + (self.rng.uniform(80, 200) if self._near() else 15)

    def _near(self) -> bool:
        """The big one that the water will carry past a window, if there is one: it swims to the glass on the way."""
        J, best, who = self.J, 0.0, -1
        if (J.near > self.t).sum() >= 2:
            return False
        along = -np.sign(self.sea.flow[0])                        # which way the water goes along the glass
        for i in np.flatnonzero((J.D > .19) & (J.near < self.t) & (J.rest < self.t)):
            x, y, z = J.pos[i]
            if -z > .5 * np.interp(x, self.sea.xs, self.sea.deep):
                continue                                          # the back half of the water goes the other way
            for w in self.wins:
                there = ((w[3] + w[4]) / 2 - x) * along / .026    # seconds until the water has it before the window's middle
                swim = max(-z - J.D[i] / 2 - .05, 0) / .007       # and until it is at the glass
                if 20 < there < 130 and abs(there - swim) < 50 and -.42 < y < .45:
                    score = J.D[i] * (1 - abs(there - swim) / 70) * self.rng.uniform(.8, 1)
                    if score > best:
                        best, who = score, int(i)
        if who < 0:
            return False
        J.near[who] = self.t + self.rng.uniform(100, 170)
        self.history.append((round(self.t, 1), "near", who))
        return True

    def event(self, name: str) -> bool:
        """`near`: a big one comes to the glass. `gather`: the patch that draws them together swells now, for five minutes."""
        if name not in EVENTS:
            raise ValueError(f"no event {name!r}: one of {', '.join(EVENTS)}")
        if name == "near":
            return self._near()
        self.gather_until = self.t + 300
        self.history.append((round(self.t, 1), "gather", -1))
        return True

    def set_night(self, level: float) -> None:
        self.night = float(level)                                 # it is always night here

    def message(self, seq: int, time: float, epoch: int = 1) -> bytes:
        n = self.cast.n
        rec = np.zeros(n, P.REC)
        rec["p"] = P.unreal_pos(self.middle)
        rec["q"][:, 3] = 32767
        rec["phase"] = (self.J.phase % 1 * 65536).astype(np.int64) & 0xFFFF
        rec["amp"] = np.rint(np.clip(self.out[:, 5, 3], 0, 100) * 2.55)
        rec["flags"] = P.TELEPORT if self.jumped else 0
        first = self.cast.first
        state = P.pack_state([(s["id"], first[s["id"]], rec[first[s["id"]]:first[s["id"]] + s["count"]]) for s in self.cast.species], (0.0,) * 8,
                             seq=seq, time=time, epoch=epoch)
        flag = 1 if self.jumped else 0
        rows = [(i, flag | int(self.wrapped[i]), 128.0, self.out[i]) for i in range(n)] + [(SPECK_ROW + k, flag, self.speck_range, r) for k, r in enumerate(self.speck_rows)]
        self.jumped = False
        return state + shapes.pack_shapes(rows, seq=seq, time=time, epoch=epoch)

    @property
    def speck_range(self) -> float:
        return 100.0 * max(self.sea.size[0] + 1.0, self.sea.size[3] + .1)

    def in_view(self, margin: float = 0.0) -> list[int]:
        """How many bells each window sees, from left to right."""
        return [sum(in_view(*c, margin * d, self.wins[k:k + 1]) for c, d in zip(self.middle, self.J.D)) for k in range(len(self.wins))]

    def species(self) -> list[dict]:
        return self.cast.control_list()

    def report(self) -> dict:
        J = self.J
        return {"active": self.cast.n, "in_view": self.in_view(), "on": [f"near_{i}" for i in np.flatnonzero(J.near > self.t)], "resting": int((J.rest > self.t).sum()),
                "gather_cm_s": round(100 * float(self.sea.flow[1]), 2), "night": self.night, "events": self.history[-5:], "next_s": {"near": round(self.next_near - self.t)}}

    status = report


if __name__ == "__main__":                      # compile it all into the cache that the service reads
    from aquarium.service.world.jellies import World as W
    w = W(None, 1)
    w.step()
    print(len(w.message(0, 0.0)), "bytes a message")
