"""The mantas' tails: limp cords towed through the water. All mantas in one call.

A tail knows three things: where its root is, which way the body's end points, and how the water around it moves. It never hears what the animal
wants. It is a chain of LINKS links of fixed length. Water resists a thin cord moving sideways far more than one sliding along itself, so each
part goes roughly where the part ahead of it went; but the pull of all that hangs behind it draws it straight, so a wingbeat dies out on its way
down the tail, and a turn does not. Nothing here says so: it is what these drags do.

What is known of the real thing (24 Dec). Myliobatid rays have muscle round the tail's base only, almost none at its end, and past the base a
fused, passively stiff rod; swimming, the tail lies level straight behind the body, does not sag, and moves little (Chaumel and Lauder,
https://www.biorxiv.org/content/10.1101/2024.10.08.616864v1.full: cownose rays; no manta was cut open). A manta's is the shortest of them, about
0.9 body lengths (Chaumel, White and Lauder 2025). Film of two reef mantas side on in the Okinawa tank: through a whole stroke the tail stays a
nearly straight line, and its slope changes by a few degrees. Nobody has measured a tail's stiffness or its lag: GRISTLE is a guess, by the film.

On the wire: the drawn curve as M.TAIL_SEGS equal arcs one after the other, each its curvature to the right and upwards in the frame the last one
ended in, 1 = M.TAIL_K a body length (bigtank_manta.tail and bigtank_manta_move.hlsl draw it). Two bytes a number, 127ths and 127ths of those
(wire()): in single bytes the drawn tip shivered 2 to 3 mm a frame while the chain's own went smoothly.
"""
from __future__ import annotations

import numpy as np
from numba import njit

from aquarium.tools import bigtank_manta as M

M_LEN = M.TAIL_LEN
ROOT_Y = .010                                 # the tail's line at its root, above the body's middle, body lengths (bigtank_manta.shape)
LINKS = 2 * M.TAIL_SEGS                       # links of the chain, two to a drawn arc
WATER, TISSUE = 1025.0, 1.06                  # kg/m3, and the tail's density against it
SIDE = 1.1                                    # the drag of a cylinder across the stream, on its diameter (Reynolds 200 to 10,000)
SKIN = .05                                    # and along it: pi times a skin friction of .016
ONE_K = 3.0                                   # what 1 means to a material from before the arcs (Towed.step)
HEAVY = .01                                   # its weight in water against the water it displaces: it does not sag (GUESS)
GRISTLE = 1e6                                 # N/m2: bending stiffness as if it were one solid round rod (GUESS). By the fourth power of its thickness it holds the first tenth
                                              # to the body's own line and is next to nothing at the tip
JUMP = .4                                     # metres in one step: the animal was put somewhere else, and its tail with it


def thickness(t):
    """The drawn tail's diameter in body lengths, t from root 0 to tip 1 (bigtank_manta.shape)."""
    return 2 * (.0042 * (1 - t) ** .9 + .0005 + .007 * np.exp(-t / .035))


_mid = (np.arange(LINKS) + .5) / LINKS                                                        # the links' middles
WIDE = thickness(np.linspace(0, 1, 40 * LINKS).reshape(LINKS, 40)).mean(1)                     # each link's mean diameter
FOURTH = np.array([(thickness(np.clip(np.linspace(j - .5, j + .5, 41) / LINKS, 0, 1)) ** 4).mean() for j in range(LINKS)])      # at each joint, the root's first


@njit(cache=True, fastmath=True)
def _solve(L, b, n, w):
    """L x = b for a symmetric positive matrix kept as its lower band (row i, column i - w + k), in place."""
    for i in range(n):
        for j in range(max(0, i - w), i + 1):
            s = L[i, j - i + w]
            for k in range(max(0, i - w, j - w), j):
                s -= L[i, k - i + w] * L[j, k - j + w]
            L[i, j - i + w] = np.sqrt(s) if i == j else s / L[j, w]
    for i in range(n):
        for k in range(max(0, i - w), i):
            b[i] -= L[i, k - i + w] * b[k]
        b[i] /= L[i, w]
    for i in range(n - 1, -1, -1):
        for k in range(i + 1, min(n, i + w + 1)):
            b[i] -= L[k, i - k + w] * b[k]
        b[i] /= L[i, w]


@njit(cache=True, fastmath=True)
def _tow(X, V, pull, stir, root, A, flow, bl, dt, wide, fourth, gristle):
    """One step of every tail. X, V (tails, nodes, 3): places and velocities, changed; pull: each link's tension, changed; stir (tails, half links, 3):
    the sideways momentum of the water beside each half link, changed: the tail slides on out of it, so each half link comes into the water
    the one ahead of it stirred, and a tail that follows its own path stirs none; root: where each root is now; A: body axes (columns right, up, tail); flow: the water's velocity at each node. Backward Euler, everything stiff inside the solve, so any
    step is stable; then every link gets its exact length back."""
    n = X.shape[1] - 1
    W = 8                                                                      # the band: a joint's bending joins three nodes
    band, rhs = np.empty((3 * n, W + 1)), np.empty(3 * n)
    t, was, came = np.empty((n, 3)), np.empty((n + 1, 3)), np.empty((2 * n, 3))
    for q in range(X.shape[0]):
        h = M_LEN * bl[q] / n
        was[:] = X[q]
        for i in range(n):
            t[i] = X[q, i + 1] - X[q, i]
            t[i] /= np.sqrt((t[i] ** 2).sum())
        v0 = (root[q] - X[q, 0]) / dt
        band[:] = 0.0
        came[:] = stir[q]
        for k in range(1, 2 * n):
            slip = 0.0
            for c in range(3):
                slip -= (V[q, (k + 1) // 2, c] - flow[q, (k + 1) // 2, c]) * t[k // 2, c]
            slip = min(max(slip, 0.0) * dt / (.5 * h), 1.0)
            for c in range(3):
                came[k, c] += slip * (stir[q, k - 1, c] - stir[q, k, c])
        # each node: the half links on both sides of it, their mass, the water that must move with them sideways, and their drag
        for i in range(1, n + 1):
            for c in range(3):
                rhs[3 * (i - 1) + c] = 0.0
            for l in (i - 1, i):
                if l >= n:
                    continue
                d, half = wide[l] * bl[q], .5 * h
                along = 0.0
                for c in range(3):
                    along += (V[q, i, c] - flow[q, i, c]) * t[l, c]
                side = 0.0
                for c in range(3):
                    side += (V[q, i, c] - flow[q, i, c] - along * t[l, c]) ** 2
                side = np.sqrt(side)
                speed = np.sqrt(along * along + side * side)
                area = .25 * np.pi * d * d
                m, more = WATER * TISSUE * area * half, WATER * area * half
                cs, ct = .5 * WATER * d * half * (SIDE * side + SKIN * speed + .02), .5 * WATER * d * half * (SKIN * speed + .001)
                for a in range(3):
                    rhs[3 * (i - 1) + a] += m * V[q, i, a] + came[l + i, a]        # (link l's half at this node: 2 l + 1 before it, 2 l behind it)
                    for b in range(3):
                        tt = t[l, a] * t[l, b]
                        one = 1.0 if a == b else 0.0
                        drag = more * (one - tt) + dt * (cs * (one - tt) + ct * tt)
                        if b <= a:
                            band[3 * (i - 1) + a, b - a + W] += m * one + drag
                        rhs[3 * (i - 1) + a] += drag * flow[q, i, b]
                rhs[3 * (i - 1) + 1] -= dt * m * HEAVY * 9.81
        # the links: as good as unstretchable along themselves; across, the tension of the last step draws them straight
        for l in range(n):
            i, j = 3 * (l - 1), 3 * l                                          # the node before (the root has none of its own) and the one behind
            hard, soft = 1e6 * WATER * (.02 * bl[q]) ** 2 * h, dt * dt * max(pull[q, l], 0.0) / h
            for a in range(3):
                for b in range(3):
                    tt = t[l, a] * t[l, b]
                    k = hard * tt + soft * ((1.0 if a == b else 0.0) - tt)
                    if b <= a:
                        band[j + a, b - a + W] += k
                        if l > 0:
                            band[i + a, b - a + W] += k
                    if l > 0:
                        band[j + a, i + b - j - a + W] -= k
                    else:
                        rhs[j + a] += k * v0[b]
        # bending: joint i lies between nodes i - 1 and i + 1; the root's joint has the body's own line before it
        for i in range(n):
            k = gristle * np.pi / 64 * fourth[i] * bl[q] ** 4 / h ** 3 * dt
            w = (1.0, -2.0, 1.0)
            for a in range(3):
                rest = 0.0                                                     # what the joint's bend would be next step if no free node moved
                for e in range(3):
                    p = i - 1 + e
                    if p < 0:
                        rest += w[e] * (root[q, a] - h * A[q, a, 2])
                    elif p == 0:
                        rest += w[e] * root[q, a]
                    else:
                        rest += w[e] * X[q, p, a]
                for e in range(3):
                    p = i - 1 + e
                    if p < 1:
                        continue
                    rhs[3 * (p - 1) + a] -= k * w[e] * rest
                    for f in range(e + 1):
                        o = i - 1 + f
                        if o >= 1:
                            band[3 * (p - 1) + a, 3 * (o - p) + W] += k * dt * w[e] * w[f]
        _solve(band, rhs, 3 * n, W)
        X[q, 0], V[q, 0] = root[q], v0
        for i in range(1, n + 1):
            stretch = 0.0
            for c in range(3):
                stretch += (rhs[3 * (i - 1) + c] - (rhs[3 * (i - 2) + c] if i > 1 else v0[c])) * t[i - 1, c]
            pull[q, i - 1] = 1e6 * WATER * (.02 * bl[q]) ** 2 * h * stretch / dt
            far = 0.0
            for c in range(3):
                X[q, i, c] = was[i, c] + dt * rhs[3 * (i - 1) + c] - X[q, i - 1, c]
                far += X[q, i, c] ** 2
            far = h / np.sqrt(far)
            for c in range(3):
                X[q, i, c] = X[q, i - 1, c] + X[q, i, c] * far
                V[q, i, c] = (X[q, i, c] - was[i, c]) / dt
        for k in range(2 * n):
            l, i, along = k // 2, (k + 1) // 2, 0.0
            more = WATER * .25 * np.pi * (wide[l] * bl[q]) ** 2 * .5 * h
            for c in range(3):
                along += (V[q, i, c] - flow[q, i, c]) * t[l, c]
            for c in range(3):
                stir[q, k, c] = more * (V[q, i, c] - flow[q, i, c] - along * t[l, c])


@njit(cache=True, fastmath=True)
def _arcs(X, A, bl, out, full, length, most):
    """Each chain as the wire has it: out (tails, arcs, 2), curvature to the right and upwards, 1 = `full` a body length, in the wire's own steps. Every arc is
    aimed from where the rounded ones before it really point, so the rounding does not add up along the tail."""
    segs = out.shape[1]
    per = (X.shape[1] - 1) // segs
    h = length / segs
    F, d, e = np.empty((3, 3)), np.empty(3), np.empty(3)
    for q in range(X.shape[0]):
        F[:] = np.eye(3)                                                       # columns: right, up and along, of where the last arc ended, in the body's frame
        for j in range(segs):
            i = (j + 1) * per
            if i < X.shape[1] - 1:
                g = X[q, i + 1] - X[q, i - 1]
            else:
                g = 1.5 * (X[q, i] - X[q, i - 1]) - .5 * (X[q, i - 1] - X[q, i - 2])
            for c in range(3):
                d[c] = g[0] * A[q, 0, c] + g[1] * A[q, 1, c] + g[2] * A[q, 2, c]
            d /= np.sqrt((d ** 2).sum())
            r = np.hypot(d[0], d[1])
            if np.arctan2(r, d[2]) > most:                                     # never folded further round than this from straight behind
                k = np.sin(most) / max(r, 1e-9)
                d[0], d[1], d[2] = d[0] * k, d[1] * k, np.cos(most)
            for c in range(3):
                e[c] = d[0] * F[0, c] + d[1] * F[1, c] + d[2] * F[2, c]
            r = np.hypot(e[0], e[1])
            k = np.arctan2(r, e[2]) / h / full / max(r, 1e-12)
            for c in range(2):
                out[q, j, c] = np.rint(min(max(e[c] * k, -1.0), 1.0) * 16129) / 16129
            kx, ky = out[q, j, 0] * full, out[q, j, 1] * full
            k = np.hypot(kx, ky)
            if k > 1e-9:
                ex, ey, sn, cs = kx / k, ky / k, np.sin(k * h), np.cos(k * h)
                for c in range(3):
                    side, on = F[c, 0] * ex + F[c, 1] * ey, F[c, 2]
                    turn = side * (cs - 1) - on * sn
                    F[c, 0] += ex * turn
                    F[c, 1] += ey * turn
                    F[c, 2] = on * cs + side * sn


def wire(x):
    """A tail_x (TAIL_SEGS, 2) as the record's own numbers, each -1..1 for a byte: every arc's right and up in 127ths, then what is left of each in
    127ths of a 127th. The material adds them up: x[i] + x[i + 12] / 127 (aq_bigtank.manta)."""
    v = np.clip(np.asarray(x, float).ravel(), -1, 1) * 127
    big = np.rint(v)
    return np.concatenate([big / 127, v - big])


class Towed:
    """The tails of these mantas. After each of their steps (when the water has answered, for those that swim by their own wings): step(dt).
    It gives each one `tail_x`, the arcs of the wire, and `tail_k`, one arc whose tip points the same way: what a material from before
    the arcs reads. flow: the water's velocity at places (n by 3), or None for still water (bigtank_shark_swim.current)."""

    def __init__(self, animals, flow=None, gristle=GRISTLE):
        n = len(animals)
        self.animals, self.flow, self.gristle = list(animals), flow, float(gristle)
        self.bl = np.array([a.bl for a in animals], float)
        self.X, self.V, self.pull, self.stir = np.zeros((n, LINKS + 1, 3)), np.zeros((n, LINKS + 1, 3)), np.zeros((n, LINKS)), np.zeros((n, 2 * LINKS, 3))
        self.water, self.out = np.zeros((n, LINKS + 1, 3)), np.zeros((n, M.TAIL_SEGS, 2))
        self.root, self.A, self.new = np.zeros((n, 3)), np.zeros((n, 3, 3)), True

    def step(self, dt):
        for q, a in enumerate(self.animals):
            self.A[q] = a.A
            self.root[q] = a.pos + a.A[:, 1] * (a.heave + ROOT_Y * a.bl) + a.A[:, 2] * (M.TAIL_Z * a.bl)
        gone = np.abs(self.root - self.X[:, 0]).max(1) > JUMP
        if self.new or gone.any():
            for q in np.flatnonzero(gone | self.new):                          # straight behind, going as the body goes
                a = self.animals[q]
                self.X[q] = self.root[q] + np.outer(np.linspace(0, M_LEN * a.bl, LINKS + 1), a.A[:, 2])
                self.V[q], self.pull[q], self.stir[q] = -a.A[:, 2] * a.speed, 0.0, 0.0
            self.new = False
        if self.flow is not None:
            self.water[:] = self.flow(self.X.reshape(-1, 3)).reshape(self.X.shape)
        _tow(self.X, self.V, self.pull, self.stir, self.root, self.A, self.water, self.bl, dt, WIDE, FOURTH, self.gristle)
        _arcs(self.X, self.A, self.bl, self.out, M.TAIL_K, M.TAIL_LEN, M.TAIL_MOST)
        for q, a in enumerate(self.animals):
            a.tail_x = self.out[q].copy()
            x, y, z = (self.X[q, -1] - self.X[q, 0]) @ self.A[q]
            r = max(np.hypot(x, y), 1e-9)
            a.tail_k = np.rint(min(2 * np.arctan2(r, z), M.TAIL_MOST) / M.TAIL_LEN / ONE_K * np.array([x, y]) / r * 127) / 127

