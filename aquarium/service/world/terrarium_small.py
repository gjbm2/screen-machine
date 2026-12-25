"""The terrarium's two animals that neither swim nor walk: the emerald tree boa and the dart frogs. Used by aquarium/service/world/terrarium.py;
their numbers are the rows `boa` and `frog` of aquarium/scene/terrarium.json. Nothing here sets where a body goes: muscles push, weight pulls, things are in the way.

The boa. Its coil lies over the branch (`drape`) and does not change by day (six minutes of zoo film: not at all), so it is one fixed centre line. The front
30 cm, neck and head, are a chain of points with their weight, each joint with muscles that bend it toward the curve the snake wants, with a limit to their
strength (`STRONG`) and a tone that holds up what is in front of it. The points keep their distance, rub along the coil and the branch, and lie on them when
the muscles let go. What it wants: to lie; to lift its head and look, the head turning now and then; to hang its head over the pool (mostly at night); and to
flick its tongue.

The frogs. A small body on springy legs. A hop is one push of the legs over their own length (about 50 ms), then flight under its weight, then legs that take
the landing up; the toes hold on. The body's axes follow by turning moments: to the way it jumps, and to the ground it lands on. It hops to another place that it can
see and that its jump reaches, sits long, shuffles round, and gets out of a turtle's way. One that falls in the water kicks its way to the shore.

Frames: the world's (metres; x right, y up, the glass at the tank's greatest z).
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world import solids as SO

fast = SO.fast_for(__file__, "solids.py")
G = 9.81


def _unit(v):
    return v / max(float(np.linalg.norm(v)), 1e-12)


# ---------------------------------------------------------------------------------------------------------------- the boa

NODES, STEP = 13, .026                          # the front part: points, metres between them
HEAD_KG = .060                                  # the head and the first of the neck
STIFF, DAMP = 9000.0, 1500.0                    # N/m of bend; N s/m: a joint's own friction (muscle gives way slowly: it neither swings nor quivers)
STRONG = 120.0                                  # N: the most a joint's muscles give (about three times what holds the front 30 cm out level)
TONE = 4.0                                      # a second: how fast the tone that holds the weight comes and goes
TIGHT, SOFT_SKIN = 3e4, 900.0                   # N/m: against being stretched; against being pressed on something
SUBS = 4
POINTS = 64                                     # of the whole snake, tail to snout, as it is sent


def fat(k):
    """How thick it is along itself, 0 the tail's tip .. 1 the snout, of its thickest: thickest past the middle, a thin neck."""
    return np.interp(k, [0, .12, .35, .75, .90, .965, 1.0], [.18, .62, .95, 1.0, .72, .50, .56])


def drape(top, along, front, branch, tube, long, head_to=.9, straight=0.0):
    """How it lies at rest: loops within loops, as a rope is coiled flat, and that flat coil hung over the branch like a cloth: over its top, then straight down at
    each side. Each loop keeps the next at the distance of their two half thicknesses. The head is in the middle, on top. -> points STEP apart, tail first.
    `straight`: the coil is wound as a racetrack, round at its two ends along the branch and with straight runs this long (m, each side of the middle) across
    it, so that its loops go over the branch and hang down both sides (the photographs: a saddle, not a disc on top)."""
    total, r, phi, s, h = long, .034, 0.0, .040, .002                      # wound from the head outward
    flat = [(0.0, r)]
    while s < total:
        k = 1 - s / total
        turn = (2 * math.pi * r + 4 * straight) / total                     # the loop outside this one is a turn nearer the tail
        a = phi + head_to
        sp = math.hypot(r * math.sin(a), r * math.cos(a) + straight * 4 * math.cos(a) / math.cosh(4 * math.sin(a)) ** 2)
        d = h / max(sp, 1e-4)
        r += d * tube * (fat(k) + fat(max(k - turn, 0))) * 1.07 / (2 * math.pi)
        phi += d
        s += h
        flat.append((phi, r))
    phi, r = np.array(flat).T
    r = r * (1 + .02 * np.sin(1.0 * phi + 1) * np.clip(phi / 6, 0, 1))
    phi = phi + head_to
    x, w = r * np.cos(phi), r * np.sin(phi) + straight * np.tanh(4 * np.sin(phi)) + .022     # along the branch; across it, + toward the front
    q = branch + tube
    a = np.clip(w / q, -math.pi / 2, math.pi / 2)
    out, up = q * np.sin(a), q * np.cos(a) - np.maximum(np.abs(w) - q * math.pi / 2, 0)
    P = np.asarray(top) + np.outer(x, along) + np.outer(out, front) + np.outer(up - branch, (0, 1, 0))
    tip = _unit(P[0] - P[4])                                                # and the head straight on
    P = np.concatenate([(P[0] + np.outer(np.arange(20, 0, -1) * .002, tip)), P])[::-1]
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    at = np.arange(int(d[-1] / STEP), -1, -1) * -STEP + d[-1]
    return np.stack([np.interp(at, d, P[:, c]) for c in range(3)], 1)


@fast
def _chain(P, V, B, tone, held, girth, coils, coil_r, room, S, dt, kg):
    """One tick of the front part. P, V (N, 3); B (N, 3) the bends it wants; tone (N, 3) kept: it goes, slowly, to what
    holds the weight of all that is in front of each joint (`held` 1), or to nothing (0: it lies). The first two points lie in the coil. All pushes (bend, tone,
    weight, length, what it lies on) are taken at the end of each part of the tick (one band matrix, solved whole), so nothing quivers."""
    N, W = len(P), 9
    M = 3 * (N - 2)
    h = dt / SUBS
    A, F = np.empty((M, W)), np.empty(M)                           # A[i, j]: row i, column i - j
    f = np.zeros(3)
    for _ in range(SUBS):
        A[:] = 0.0
        for i in range(2, N):
            for c in range(3):
                k = 3 * (i - 2) + c
                A[k, 0] = kg[i] / h + 3.0 * kg[i]
                F[k] = kg[i] * V[i, c] / h - (G * kg[i] if c == 1 else 0.0)
        bend = DAMP + STIFF * h
        mx = mz = w = px = pz = 0.0
        for i in range(N - 2, 0, -1):                              # the weight's turning moment at each joint, and the muscles' answer to it
            w += kg[i + 1]
            px, pz = px + kg[i + 1] * P[i + 1, 0], pz + kg[i + 1] * P[i + 1, 2]
            mx, mz = G * (px - w * P[i, 0]), G * (pz - w * P[i, 2])         # (r x up) is (-z, 0, x)
            ex, ey, ez = P[i + 1, 0] - P[i, 0], P[i + 1, 1] - P[i, 1], P[i + 1, 2] - P[i, 2]
            q = -held / (STEP * STEP)
            f[0], f[1], f[2] = q * -mx * ey, q * (mx * ex + mz * ez), q * -mz * ey          # M x link, M = (-mz, 0, mx)
            for c in range(3):
                tone[i, c] += (f[c] - tone[i, c]) * TONE * h
        for i in range(1, N - 1):
            q = 0.0
            for c in range(3):
                e = P[i - 1, c] - 2 * P[i, c] + P[i + 1, c] - B[i, c]
                f[c] = STIFF * e + tone[i, c]
                q += f[c] * f[c]
            q = math.sqrt(q)
            if q > STRONG:
                for c in range(3):
                    f[c] *= STRONG / q
            for a in range(3):
                ia, wa = i - 3 + a, -2.0 if a == 1 else 1.0
                if ia < 0:
                    continue
                for c in range(3):
                    F[3 * ia + c] -= wa * f[c]
                    for b in range(a + 1):
                        ib = i - 3 + b
                        if ib >= 0:
                            A[3 * ia + c, 3 * (a - b)] += bend * wa * (-2.0 if b == 1 else 1.0)
        for i in range(1, N - 1):                                  # its length
            f[0], f[1], f[2] = P[i + 1, 0] - P[i, 0], P[i + 1, 1] - P[i, 1], P[i + 1, 2] - P[i, 2]
            L = math.sqrt(f[0] ** 2 + f[1] ** 2 + f[2] ** 2)
            pull = TIGHT * (L - STEP)
            o, u = 3 * (i - 1), 3 * (i - 2)
            for c in range(3):
                F[o + c] -= pull * f[c] / L
                if u >= 0:
                    F[u + c] += pull * f[c] / L
                for d in range(3):
                    k = TIGHT * h * f[c] * f[d] / (L * L)
                    if d <= c:
                        A[o + c, c - d] += k
                        if u >= 0:
                            A[u + c, c - d] += k
                    if u >= 0:
                        A[o + c, 3 + c - d] -= k
        for i in range(2, N):                                      # what it lies on: the coil, the branch
            best, bx, by, bz = 1e9, 0.0, 1.0, 0.0
            for k in range(len(coils) - 1):
                if i < 5 and k > len(coils) - 8:                   # its own neighbours along the body
                    continue
                ax, ay, az = coils[k, 0], coils[k, 1], coils[k, 2]
                ex, ey, ez = coils[k + 1, 0] - ax, coils[k + 1, 1] - ay, coils[k + 1, 2] - az
                qx, qy, qz = P[i, 0] - ax, P[i, 1] - ay, P[i, 2] - az
                t = min(max((qx * ex + qy * ey + qz * ez) / (ex * ex + ey * ey + ez * ez + 1e-12), 0.0), 1.0)
                qx, qy, qz = qx - t * ex, qy - t * ey, qz - t * ez
                d = math.sqrt(qx * qx + qy * qy + qz * qz)
                if d - coil_r[k] < best:
                    best, bx, by, bz = d - coil_r[k], qx / (d + 1e-9), qy / (d + 1e-9), qz / (d + 1e-9)
            for k in range(2, i - 4):                              # and its own front part, where it folds back on itself
                qx, qy, qz = P[i, 0] - P[k, 0], P[i, 1] - P[k, 1], P[i, 2] - P[k, 2]
                d = math.sqrt(qx * qx + qy * qy + qz * qz)
                if d - girth[k] < best:
                    best, bx, by, bz = d - girth[k], qx / (d + 1e-9), qy / (d + 1e-9), qz / (d + 1e-9)
            g, nx, ny, nz, _, _ = SO.nearest_of(P[i, 0], P[i, 1], P[i, 2], room, S, True)
            if g < best:
                best, bx, by, bz = g, nx, ny, nz
            deep = girth[i] - best
            if deep > 0:
                push = min(SOFT_SKIN * deep, 25.0)
                vn = V[i, 0] * bx + V[i, 1] * by + V[i, 2] * bz
                v = math.sqrt(max(V[i, 0] ** 2 + V[i, 1] ** 2 + V[i, 2] ** 2 - vn * vn, 0.0))
                rub = .5 * push / max(v, .004)                     # scales on scales
                f[0], f[1], f[2] = bx, by, bz
                o = 3 * (i - 2)
                for c in range(3):
                    F[o + c] += push * f[c]
                    A[o + c, 0] += rub
                    for d in range(c + 1):
                        A[o + c, c - d] += (SOFT_SKIN * h + 15.0 - rub) * f[c] * f[d]
        for i in range(M):                                         # A = L L', then F -> the new speeds
            for j in range(max(0, i - W + 1), i + 1):
                q = A[i, i - j]
                for k in range(max(0, i - W + 1), j):
                    q -= A[i, i - k] * A[j, j - k]
                A[i, i - j] = math.sqrt(max(q, 1e-9)) if i == j else q / A[j, 0]
            q = F[i]
            for k in range(max(0, i - W + 1), i):
                q -= A[i, i - k] * F[k]
            F[i] = q / A[i, 0]
        for i in range(M - 1, -1, -1):
            q = F[i]
            for k in range(i + 1, min(M, i + W)):
                q -= A[k, k - i] * F[k]
            F[i] = q / A[i, 0]
        for i in range(2, N):
            for c in range(3):
                V[i, c] = F[3 * (i - 2) + c]
                P[i, c] += V[i, c] * h


class Boa:
    """row: the scene's. at(p): a place of the scene's file (u, h, d) -> the world. `out`: the level way from the branch to the open pool."""

    def __init__(self, row: dict, at, room: int, S, rng, night=0.0):
        self.u, self.room, self.rng, self.night = row["urges"], room, rng, float(night)
        b = row["body"]
        mid, along = at(b["at"]), at(b["along_to"]) - at(b["at"])
        self.along, self.tube = _unit(along), b["tube"]
        out = np.array([0.0, 0, 1.0])
        self.out = _unit(out - (out @ self.along) * self.along)
        front = _unit(np.array([self.out[0], 0, self.out[2]]))
        P = drape(mid, self.along, front, b["branch"], b["tube"], b["long"], straight=b.get("straight", 0.0))
        self.length = STEP * (len(P) - 1)
        thick = self.tube * fat(np.arange(len(P)) / (len(P) - 1))
        self.fixed, self.fixed_r = P[:-NODES], thick[:-NODES]                                                    # what lies, by day and by night
        self.girth = thick[-NODES:]
        self.kg = 1050 * math.pi * self.girth ** 2 * STEP
        self.kg[-1] = HEAD_KG
        P = P[-NODES - 1:]
        self.rest = np.array([_unit(b - a) for a, b in zip(P[:-1], P[1:])])                                      # the way each piece lies, (NODES, 3): from the coil's last point on
        self.P = np.array(P[1:])
        self.V, self.tone = np.zeros((NODES, 3)), np.zeros((NODES, 3))
        self.T = self.rest.copy()                                                                                # the line it means to lie in now
        self.S = S
        self.does, self.until, self.t = "lies", rng.uniform(*self.u["look"]["every_s"]) * .4, 0.0
        self.gaze, self.next_gaze = self.out.copy(), 0.0
        self.tongue, self.flicks, self.next_flick = 0.0, 0, rng.uniform(*self.u["flick"]["every_s"]) * .5
        self.breath, self.quiet = 0.0, 0.0
        self.said: list[str] = []

    def want(self, what: str) -> bool:
        """Asked from outside: "look", "flick" or "hang"."""
        if what == "flick":
            self.flicks = max(self.flicks, 2)
            return True
        if self.does != "lies":
            return False
        self._go("looks" if what == "look" else "hangs")
        return True

    def _go(self, does):
        r, u = self.rng, self.u
        self.does = does
        self.until = self.t + {"lies": lambda: r.uniform(*u["look"]["every_s"]) / (1 + u["look"]["at_night"] * self.night),
                               "looks": lambda: r.uniform(*u["look"]["for_s"]), "hangs": lambda: r.uniform(*u["hang"]["for_s"])}[does]()
        self.next_gaze = self.t
        self.said.append({"looks": "boa lifts its head", "hangs": "boa hangs its head over the pool", "lies": "boa lies down again"}[does])

    def tick(self, dt):
        self.t += dt
        r, u = self.rng, self.u
        if self.t > self.until:
            if self.does == "lies":
                self._go("hangs" if r.uniform() < u["hang"]["share"][0] + (u["hang"]["share"][1] - u["hang"]["share"][0]) * self.night else "looks")
            else:
                self._go("lies")
        if self.does != "lies" and self.t > self.next_gaze:
            self.next_gaze = self.t + r.uniform(*u["look"]["turns_s"])
            a = r.uniform(-1.25, 1.25)
            self.gaze = _unit(math.cos(a) * self.out + math.sin(a) * self.along + np.array([0, r.uniform(-.30, .15), 0]))
        if not (self.quiet > 2 and self.does == "lies"):          # lying, and nothing moves any more: it is left as it lies until it wants something
            self._bends(dt)
        # the tongue: out, waved up and down two or three times, in again: under a second
        if self.t > self.next_flick:
            self.flicks = max(self.flicks, int(r.integers(1, 4)))
            busy = 1.0 if self.does == "lies" else u["flick"]["awake"]
            self.next_flick = self.t + r.uniform(*u["flick"]["every_s"]) / busy
        if self.flicks:
            was = self.tongue
            self.tongue += dt / .75
            if was == 0.0:
                self.said.append("boa flicks its tongue")
            if self.tongue >= 1:
                self.tongue, self.flicks = 0.0, self.flicks - 1
        self.breath = (self.breath + dt / 9.0) % 1.0

    def _bends(self, dt):
        # the line it means to lie in
        s = np.arange(NODES) / (NODES - 1)
        up = np.array([0, 1.0, 0])
        if self.does == "lies":
            goal = self.rest
        else:
            first = self.rest[1]
            keys = [first, _unit(up + .5 * first), _unit(up * .9 + .5 * self.gaze), _unit(self.gaze + .25 * up), self.gaze] if self.does == "looks" else \
                   [first, _unit(self.out + .45 * up + .3 * first), _unit(self.out - .5 * up), _unit(-up + .35 * self.out), _unit(self.gaze - .35 * up)]
            goal = np.stack([np.interp(s, [0, .22, .5, .78, 1], [k[c] for k in keys]) for c in range(3)], 1)
            goal /= np.linalg.norm(goal, axis=1)[:, None]
            goal[:2] = self.rest[:2]                                                                             # these lie in the coil
        turn = self.u["look"]["turn_rad_s"] * dt
        cos = np.clip((goal * self.T).sum(1), -1, 1)[:, None]                                                    # each piece turns toward it the short way round
        far = np.arccos(cos)
        side = goal - cos * self.T + (cos < -.98) * .1 * up
        side -= (side * self.T).sum(1, keepdims=True) * self.T
        side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
        by = np.minimum(turn, far * (1 - math.exp(-dt / .8)))
        self.T = np.cos(by) * self.T + np.sin(by) * side
        self.T /= np.linalg.norm(self.T, axis=1)[:, None]
        B = np.zeros((NODES, 3))
        B[1:-1] = (self.T[2:] - self.T[1:-1]) * STEP
        self.quiet = self.quiet + dt if self.does == "lies" and np.abs(self.V).max() < .004 and far.max() < .03 else 0.0
        if self.quiet > 2:
            self.V[:] = 0.0
        else:
            _chain(self.P, self.V, B, self.tone, float(self.does != "lies" or far.max() > .25), self.girth, self.fixed, self.fixed_r, self.room, self.S, dt, self.kg)

    @property
    def out_tongue(self) -> float:
        return math.sin(math.pi * self.tongue) ** .6 if self.tongue > 0 else 0.0

    def head(self):
        """Where its head is, and its axes (right, up, tail)."""
        f = _unit(self.P[-1] - self.P[-3])
        r = _unit(np.cross(f, (0, 1, 0)) if abs(f[1]) < .98 else np.cross(f, self.out))
        return self.P[-1], np.stack([r, np.cross(r, f), -f], 1)

    def line(self, n=POINTS):
        """The whole snake, tail to snout: points and how thick (its half width) at each."""
        Q = np.concatenate([self.fixed, self.P])
        k = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
        s = np.linspace(0, k[-1], n)
        return np.stack([np.interp(s, k, Q[:, c]) for c in range(3)], 1), self.tube * fat(s / k[-1])


# ---------------------------------------------------------------------------------------------------------------- the frogs

SIT, PUSH, FLY = 0, 1, 2
LEGS, TALL = .026, .012                         # metres a push lasts over; the middle of a sitting frog over what it sits on
SOFT, HOLD = 55.0, 6.0                          # radians a second: the legs' spring on landing; toes' hold, in weights
FSUBS = 8
BELLY = .19                                     # body lengths: the belly's lowest under the frog's middle (terrarium_frog.py: _H .16 at its fullest, 1.18 fuller below)
SHOVE = 120.0                                   # radians a second: a turtle's shell against a frog moves it as one body moves another (a stiff, dead touch)


@fast
def _frogs(X, V, R, W, state, aim, run, face, under, room, wl, S, dt, idle, ground, belly):
    """One tick of all frogs. aim (n, 3): the push's speed at its end; run (n,): how far the push has got; face (n, 3) the way it means to look;
    under (n, 3): the ground's way out where it is; `ground`: the set without the turtles (its legs stand only on that); belly (n,): how far its legs
    fold before its belly meets the ground, metres; -> state in place.
    (Mend, 25 Dec: the legs pushed off whatever was nearest, and a turtle's shell close over a frog pushed it 9.3 mm into the ground. Now the legs
    stand on the set, a shell shoves the frog as a body would, and the belly takes what is left of a hard landing.)"""
    h = dt / FSUBS
    for i in range(len(X)):
        # one that sits still, facing the way it means to, stays as it is
        far = -(R[i, 0, 2] * face[i, 0] + R[i, 2, 2] * face[i, 2]) / math.sqrt(max((R[i, 0, 2] ** 2 + R[i, 2, 2] ** 2) * (face[i, 0] ** 2 + face[i, 2] ** 2), 1e-12))
        quiet = state[i] == SIT and V[i, 0] ** 2 + V[i, 1] ** 2 + V[i, 2] ** 2 < 4e-5 and W[i, 0] ** 2 + W[i, 1] ** 2 + W[i, 2] ** 2 < 4e-4 and far > .93      # (on a slope the two never quite meet)
        idle[i] = idle[i] + dt if quiet else 0.0
        if idle[i] > .5:
            continue
        for _ in range(FSUBS):
            gap, nx, ny, nz, _, _ = SO.nearest_of(X[i, 0], X[i, 1], X[i, 2], room, ground, True)
            fx, fy, fz = 0.0, -G, 0.0
            tg, tx, ty, tz, tk, tj = SO.nearest_of(X[i, 0], X[i, 1], X[i, 2], room, S, True)
            if tk == SO.STEM and tg < .6 * TALL:                    # a turtle's shell against it: pushed out of the way with the shell's own speed
                ux = V[i, 0] - S.m_v[tj, 0]
                uy = V[i, 1] - S.m_v[tj, 1]
                uz = V[i, 2] - S.m_v[tj, 2]
                k = SHOVE * SHOVE * (.6 * TALL - tg) - 2 * SHOVE * min(ux * tx + uy * ty + uz * tz, 0.0)
                fx, fy, fz = fx + k * tx, fy + k * ty, fz + k * tz
            wet = min(max((wl - X[i, 1]) / .012 + .5, 0.0), 1.0)
            if wet > 0:                                            # afloat: it weighs next to nothing, and the water slows it
                fy += G * 1.04 * wet
                v = math.sqrt(V[i, 0] ** 2 + V[i, 1] ** 2 + V[i, 2] ** 2)
                k = (3.0 + 14.0 * v) * wet
                fx, fy, fz = fx - k * V[i, 0], fy - k * V[i, 1], fz - k * V[i, 2]
            tx, ty, tz = 0.0, 1.0, 0.0                             # the way its back means to face
            gx, gy, gz = face[i, 0], face[i, 1], face[i, 2]
            hard, slow = 0.0, 3.0
            if state[i] == PUSH:
                v0 = math.sqrt(aim[i, 0] ** 2 + aim[i, 1] ** 2 + aim[i, 2] ** 2)
                a = v0 * v0 / (2 * LEGS)
                fx, fy, fz = a * aim[i, 0] / v0, a * aim[i, 1] / v0, a * aim[i, 2] / v0
                run[i] += h * math.sqrt(V[i, 0] ** 2 + V[i, 1] ** 2 + V[i, 2] ** 2)
                gx, gy, gz = aim[i, 0] / v0, aim[i, 1] / v0, aim[i, 2] / v0
                hard, slow = 900.0, 50.0
                if run[i] >= LEGS or V[i, 0] * aim[i, 0] + V[i, 1] * aim[i, 1] + V[i, 2] * aim[i, 2] >= v0 * v0:
                    state[i] = FLY
                    run[i] = 0.0
            elif gap < TALL + .004:                                # its legs are on something
                deep = TALL - gap
                vn = V[i, 0] * nx + V[i, 1] * ny + V[i, 2] * nz
                if deep > belly[i] and vn < 0:                     # folded right up, its belly is on the ground: that takes the rest of the fall, dead
                    V[i, 0] -= vn * nx
                    V[i, 1] -= vn * ny
                    V[i, 2] -= vn * nz
                    vn = 0.0
                firm = 1.0 + min((max(deep, 0.0) / .006) ** 2, 9.0)   # folded past half its stance the legs are bent right up and hold (world round 5: a hard landing put it 10 mm into the ground)
                push = SOFT * SOFT * deep * firm - 2 * SOFT * math.sqrt(firm) * vn          # the legs' spring; the toes hold on as well
                grip = HOLD * G * max(1 - 2 * wet, 0.0)            # toes hold on land; under water it floats up off the bottom (24 Dec: two frogs sat down there for good)
                push = max(push, -grip) if state[i] == SIT else max(push, 0.0)
                fx, fy, fz = fx + push * nx, fy + push * ny, fz + push * nz
                ux, uy, uz = V[i, 0] - vn * nx, V[i, 1] - vn * ny, V[i, 2] - vn * nz
                gn = fx * nx + fy * ny + fz * nz
                sx, sy, sz = fx - gn * nx, fy - gn * ny, fz - gn * nz                       # what pulls it along the ground, and its slide: friction and toes stop both
                ax, ay, az = -sx - ux / h, -sy - uy / h, -sz - uz / h
                m = math.sqrt(ax * ax + ay * ay + az * az)
                k = min(1.0, (.9 * max(push, 0.0) + grip) / (m + 1e-9))
                fx, fy, fz = fx + k * ax, fy + k * ay, fz + k * az
                if deep > belly[i]:                                # and bears whatever still presses it in (a shell on top of it)
                    gn = fx * nx + fy * ny + fz * nz
                    if gn < 0:
                        fx, fy, fz = fx - gn * nx, fy - gn * ny, fz - gn * nz
                tx, ty, tz = nx, ny, nz
                hard, slow = 700.0, 45.0
                if state[i] == FLY and wet < .5 and V[i, 0] ** 2 + V[i, 1] ** 2 + V[i, 2] ** 2 < .04:
                    state[i] = SIT
                under[i, 0], under[i, 1], under[i, 2] = nx, ny, nz
            elif state[i] == SIT:
                state[i] = FLY
            elif V[i, 1] < 0 and wet == 0:                         # it stretches its feet forward to the ground
                hard, slow = 60.0, 10.0
            if wet > .3:
                hard, slow = 60.0, 12.0
            for c, f in ((0, fx), (1, fy), (2, fz)):
                V[i, c] += f * h
                X[i, c] += V[i, c] * h
            # its axes: turned by moments toward what it means to face, right side to the ground
            if hard > 0:
                if state[i] != PUSH:
                    k = gx * tx + gy * ty + gz * tz
                    gx, gy, gz = gx - k * tx, gy - k * ty, gz - k * tz
                    k = math.sqrt(gx * gx + gy * gy + gz * gz) + 1e-9
                    gx, gy, gz = gx / k, gy / k, gz / k
                Fx, Fy, Fz = -R[i, 0, 2], -R[i, 1, 2], -R[i, 2, 2]
                Ux, Uy, Uz = R[i, 0, 1], R[i, 1, 1], R[i, 2, 1]
                qx, qy, qz = Fy * gz - Fz * gy, Fz * gx - Fx * gz, Fx * gy - Fy * gx
                if state[i] == SIT:                                # it shuffles round on its feet, not at once
                    m = math.sqrt(qx * qx + qy * qy + qz * qz) + 1e-9
                    k = min(m, .10) / m
                    qx, qy, qz = qx * k, qy * k, qz * k
                if state[i] != PUSH:
                    qx, qy, qz = qx + Uy * tz - Uz * ty, qy + Uz * tx - Ux * tz, qz + Ux * ty - Uy * tx
                W[i, 0] += (hard * qx - slow * W[i, 0]) * h
                W[i, 1] += (hard * qy - slow * W[i, 1]) * h
                W[i, 2] += (hard * qz - slow * W[i, 2]) * h
            else:
                for c in range(3):
                    W[i, c] *= 1 - .5 * h
            for c in range(3):
                a, b, d = R[i, 0, c], R[i, 1, c], R[i, 2, c]
                R[i, 0, c] += h * (W[i, 1] * d - W[i, 2] * b)
                R[i, 1, c] += h * (W[i, 2] * a - W[i, 0] * d)
                R[i, 2, c] += h * (W[i, 0] * b - W[i, 1] * a)
            m = 1 / math.sqrt(R[i, 0, 2] ** 2 + R[i, 1, 2] ** 2 + R[i, 2, 2] ** 2)
            for c in range(3):
                R[i, c, 2] *= m
            k = R[i, 0, 1] * R[i, 0, 2] + R[i, 1, 1] * R[i, 1, 2] + R[i, 2, 1] * R[i, 2, 2]
            for c in range(3):
                R[i, c, 1] -= k * R[i, c, 2]
            m = 1 / math.sqrt(R[i, 0, 1] ** 2 + R[i, 1, 1] ** 2 + R[i, 2, 1] ** 2)
            for c in range(3):
                R[i, c, 1] *= m
            R[i, 0, 0] = R[i, 1, 1] * R[i, 2, 2] - R[i, 2, 1] * R[i, 1, 2]
            R[i, 1, 0] = R[i, 2, 1] * R[i, 0, 2] - R[i, 0, 1] * R[i, 2, 2]
            R[i, 2, 0] = R[i, 0, 1] * R[i, 1, 2] - R[i, 1, 1] * R[i, 0, 2]


class Frogs:
    """`box`: the tank's (x0, x1, y0, water, z0, z1)."""

    def __init__(self, row: dict, L, room: int, S, box, rng, seats=None):
        self.u, self.L, self.room, self.S, self.wl, self.rng, self.box = row["urges"], np.asarray(L, float), room, S, box[3], rng, box
        self.ground = S._replace(m_a=S.m_a[:0], m_b=S.m_b[:0], m_r=S.m_r[:0], m_v=S.m_v[:0], m_room=S.m_room[:0])      # what its legs stand on: the set, not the turtles
        self.belly = TALL - BELLY * self.L
        n = self.n = len(self.L)
        self.places, self.ways = self._seats(row["lives"])
        low = np.flatnonzero((self.places[:, 1] < self.wl + .07) & (self.ways[:, 1] > .85))
        self.shore = low if len(low) else np.arange(len(self.places))
        first = seats if seats is not None else self._apart(n)
        self.X = self.places[first] + self.ways[first] * TALL
        self.V, self.W = np.zeros((n, 3)), np.zeros((n, 3))
        a = rng.uniform(-np.pi, np.pi, n)
        self.face = np.stack([np.sin(a), 0 * a, -np.cos(a)], 1)
        self.R = np.stack([np.stack([np.cos(a), 0 * a, np.sin(a)], 1), np.tile([0., 1, 0], (n, 1)), -self.face], 2)
        self.state, self.aim, self.run, self.under = np.zeros(n, np.int64), np.zeros((n, 3)), np.zeros(n), self.ways[first].copy()
        self.ticks = 0
        self.t, self.next = 0.0, np.array([rng.uniform(*self.u["hop"]["every_s"]) for _ in range(n)]) * rng.uniform(.1, 1, n)
        self.turn = rng.uniform(5, 40, n)
        self.left = np.zeros(n, int)                               # hops still to come in this run of hops
        self.goal: list = [None] * n
        self.throat, self.calls = rng.uniform(0, 1, n), np.ones(n)
        self.crouch, self.reach = np.zeros(n), np.zeros(n)
        self.dry, self.kick, self.idle, self.used = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
        self.said: list = []

    def _seats(self, lives, n=9000):
        """Places a frog could sit: dry, not too steep, with air over them."""
        b, rng = self.box, np.random.default_rng(3)
        lo, hi = lives["above_water_m"]
        P = np.stack([rng.uniform(b[0] + .05, b[1] - .05, n), rng.uniform(self.wl + lo, self.wl + hi, n), rng.uniform(b[4] + .05, b[5] - .04, n)], 1)
        room = np.full(n, self.room)
        for _ in range(4):                                         # onto the nearest skin
            gap, way, kind, _ = SO.nearest_many(np.ascontiguousarray(P), room, self.ground, True)
            P = P - gap[:, None] * way
        gap, way, kind, _ = SO.nearest_many(np.ascontiguousarray(P), room, self.ground, True)
        over = SO.nearest_many(np.ascontiguousarray(P + way * .05), room, self.ground, True)[0]
        ok = (np.abs(gap) < .002) & (way[:, 1] > lives["flat"]) & (P[:, 1] > self.wl + lo) & (P[:, 1] < self.wl + hi) & (over > .035)
        for a in np.arange(4) * np.pi / 2:                          # broad enough to land on: the ground goes on round it
            Q = P + way * .004 + .016 * np.array([math.cos(a), 0, math.sin(a)])
            ok &= SO.nearest_many(np.ascontiguousarray(Q), room, self.ground, True)[0] < .010
        ok &= (P[:, 0] > b[0] + .04) & (P[:, 0] < b[1] - .04) & (P[:, 2] > b[4] + .04) & (P[:, 2] < b[5] - .03)
        return P[ok][:1200], way[ok][:1200]

    def _apart(self, n):
        out = [int(self.rng.integers(len(self.places)))]
        while len(out) < n:
            d = np.min([np.linalg.norm(self.places - self.places[k], axis=1) for k in out], 0)
            out.append(int(self.rng.choice(len(d), p=(d > .25 * d.max()) / (d > .25 * d.max()).sum())))
        return out

    def _throw(self, i, k, steep):
        """The push that would carry it to place k: a throw at this angle over the level, or None if it is too far."""
        d = self.places[k] + self.ways[k] * TALL - self.X[i]
        flat = math.hypot(d[0], d[2])
        if flat < 1e-3:
            return None
        c, s = math.cos(steep), math.sin(steep)
        q = 2 * c * c * (flat * s / c - d[1])
        if q <= 0:
            return None
        v = math.sqrt(G * flat * flat / q)
        return np.array([c * d[0] / flat, s, c * d[2] / flat]) * v, flat / (v * c)

    def _clear(self, i, v, T):
        t = np.linspace(.12, .9, 9)[:, None] * T
        P = self.X[i] + v * t - np.array([0, .5 * G, 0]) * t * t
        return SO.nearest_many(np.ascontiguousarray(P), np.full(9, self.room), self.S, True)[0].min() > .016 and P[:, 1].min() > min(self.wl + .012, self.X[i, 1] + .004)      # from the water's edge it may start low

    def _choose(self, i, away=None, far=1.0):
        """Another place its jump reaches, with nothing in the way."""
        u = self.u["hop"]
        d = np.linalg.norm(self.places - self.X[i], axis=1)
        ok = (d > u["reach_m"][0]) & (d < u["reach_m"][1] * far)
        if away is not None:
            ok &= np.linalg.norm(self.places - away, axis=1) > .20
        for j in range(self.n):
            if j != i:
                ok &= np.linalg.norm(self.places - self.X[j], axis=1) > .08
        who = np.flatnonzero(ok)
        if not len(who):
            return False
        for k in self.rng.permutation(who)[:12]:
            got = self._throw(i, k, self.rng.uniform(.75, 1.05))
            if got and np.linalg.norm(got[0]) < u["most_ms"] and self._clear(i, *got):
                self.goal[i] = got[0]
                self.face[i] = _unit(got[0] * [1, 0, 1])
                self.dry[i] = 0.0
                return True
        return False

    def hop(self, i=None) -> bool:
        i = int(self.rng.integers(self.n)) if i is None else i
        if self.state[i] == SIT and self.goal[i] is None and self._choose(i):
            self.left[i] = int(self.rng.integers(0, 3))
            return True
        return False

    def tick(self, dt, turtles=None, night=0.0):
        """turtles (m, 3): where they are, in this tank."""
        self.t += dt
        self.ticks += 1
        r, u = self.rng, self.u
        for i in range(self.n):
            wet = self.X[i, 1] < self.wl + .002
            if wet:                                                # in the water: kicks for the shore, one every third of a second
                self.kick[i] -= dt
                k = self.shore[int(np.argmin(np.linalg.norm((self.places[self.shore] - self.X[i]) * [1, 0, 1], axis=1)))]      # where it can walk out
                to = self.places[k] + self.ways[k] * .02 - self.X[i]
                self.face[i] = _unit(to * [1, 0, 1])
                self.state[i] = FLY
                if self.kick[i] < 0:
                    self.kick[i] = r.uniform(.33, .50)
                if self.kick[i] > .28:                             # the hind legs' stroke: a push of up to a fifth of a second
                    self.V[i] += _unit(to) * 3.0 * dt
                    self.reach[i] = 1.0
                self.goal[i] = None
                continue
            if self.state[i] != SIT:
                continue
            if turtles is not None and len(turtles) and self.goal[i] is None and (self.ticks + i) % 8 == 0:      # it looks round 7 times a second
                far = np.linalg.norm(turtles - self.X[i], axis=1)
                if far.min() < u["yields_m"] and self.t > self.used[i] and r.uniform() < 24 * dt:
                    if self._choose(i, away=turtles[int(np.argmin(far))], far=1.4):
                        self.used[i] = self.t + r.uniform(20, 60)          # and has got used to it for a while
                        self.said.append(("frog gives way", i))
            if self.goal[i] is None and self.t > self.next[i]:
                self.next[i] = self.t + r.uniform(*u["hop"]["every_s"]) * (1 + 3 * night)
                if self._choose(i):
                    self.left[i] = int(r.integers(0, 3))
            if self.goal[i] is None and self.t > self.turn[i]:
                self.turn[i] = self.t + r.uniform(*u["shuffle"]["every_s"])
                a = r.uniform(-1.2, 1.2)
                c, s = math.cos(a), math.sin(a)
                self.face[i] = self.face[i] @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
            if self.goal[i] is not None:                           # it turns to it, crouches, and goes
                self.dry[i] += dt
                lined = -self.R[i, :, 2] @ self.face[i]
                self.crouch[i] = min(self.crouch[i] + dt / .25, 1.0) if lined > .93 or self.dry[i] > 2 else self.crouch[i]
                if self.crouch[i] >= 1:
                    self.state[i], self.aim[i], self.run[i] = PUSH, self.goal[i], 0.0
                    self.goal[i] = None
                    self.said.append(("frog hops", i))
                    if self.left[i] > 0:
                        self.left[i] -= 1
                        self.next[i] = self.t + r.uniform(.8, 2.5)
        _frogs(self.X, self.V, self.R, self.W, self.state, self.aim, self.run, self.face, self.under, self.room, self.wl, self.S, dt, self.idle, self.ground, self.belly)
        if (self.idle < .5).any() or self.reach.max() > 1e-3 or self.crouch.max() > 1e-3 or any(g is not None for g in self.goal):
            out = np.where(self.state == PUSH, 1.0, np.where(self.state == FLY, .75, 0.0))
            self.reach += (out - self.reach) * np.where(out > self.reach, min(dt / .025, 1), min(dt / .10, 1))
            self.crouch = np.where(self.state == SIT, self.crouch * np.where([g is not None for g in self.goal], 1.0, 1 - min(dt / .3, 1)), 0.0)
        for i in range(self.n):                                    # the throat: quick shallow breaths in runs, with stops
            self.calls[i] = r.uniform(0, 1) < .75 if r.uniform() < dt / 6 else self.calls[i]
        self.throat = (self.throat + dt * 2.4) % 1.0
