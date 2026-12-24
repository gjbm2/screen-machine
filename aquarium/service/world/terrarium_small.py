"""The terrarium's two animals that neither swim nor walk: the emerald tree boa and the dart frogs. Used by aquarium/service/world/terrarium.py;
their numbers are the rows `boa` and `frog` of aquarium/scene/terrarium.json. Nothing here sets where a body goes: muscles push, weight pulls, things are in the way.

The boa. Its coil lies on the branch and does not change by day (six minutes of zoo film: not at all), so it is one fixed centre line. The front 30 cm,
neck and head, are a chain of points with their weight, each joint with muscles that bend it toward the curve the snake wants, with a limit to their strength
(`STRONG`), and a slow tone that builds up until the bend is held against the weight. The points keep their distance, rub along the coil and the branch, and
lie on them when the muscles let go. What it wants: to lie; to lift its head and look, the head turning now and then; to hang its head over the pool
(mostly at night); and to flick its tongue.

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
STIFF, DAMP = 1500.0, 3.0                       # N/m of bend; N s/m: a joint's own friction
STRONG = 45.0                                   # N: the most a joint's muscles give (about twice what holds the front 30 cm out level)
TONE = 2.5                                      # a second: how fast the tone builds up that holds the weight
SUBS = 24                                       # (a joint's friction is only steady while 6 DAMP / a point's weight x the step stays under one)
POINTS = 64                                     # of the whole snake, tail to snout, as it is sent


def coil(mid, along, big, tube, turns=(-.35, 1.9), n=220):
    """The part that lies: a spiral over the branch, each loop within and on the last, lower at each side by its own weight. -> points tail first."""
    along = _unit(np.asarray(along, float))
    side = _unit(np.cross((0, 1, 0), along))
    return np.array([_loop(mid, along, side, big, tube, t) for t in np.linspace(*turns, n)])


def _loop(mid, along, side, big, tube, t):
    r = max(big * (1 - .30 * t), .30 * big)
    off = r * math.sin(2 * math.pi * t)
    return np.asarray(mid) + along * r * math.cos(2 * math.pi * t) + side * off + np.array([0, tube * (1 + 1.35 * max(t, -.2)) - .45 * off * off / big, 0])


@fast
def _chain(P, V, B, tone, girth, coils, coil_r, room, S, dt, kg):
    """One tick of the front part. P, V (N, 3); B (N, 3) the bends it wants; tone (N, 3) kept."""
    N = len(P)
    h = dt / SUBS
    F = np.empty((N, 3))
    for s in range(SUBS):
        for i in range(N):
            F[i, 0], F[i, 1], F[i, 2] = -3.0 * kg[i] * V[i, 0], -G * kg[i] - 3.0 * kg[i] * V[i, 1], -3.0 * kg[i] * V[i, 2]
        for i in range(1, N - 1):
            q = 0.0
            f = np.zeros(3)
            for c in range(3):
                e = P[i - 1, c] - 2 * P[i, c] + P[i + 1, c] - B[i, c]
                tone[i, c] += STIFF * e * TONE * h
                f[c] = STIFF * e + tone[i, c] + DAMP * (V[i - 1, c] - 2 * V[i, c] + V[i + 1, c])
                q += f[c] * f[c]
            q = math.sqrt(q)
            if q > STRONG:
                for c in range(3):
                    f[c] *= STRONG / q
                    tone[i, c] *= STRONG / q
            for c in range(3):
                F[i - 1, c] -= f[c]
                F[i, c] += 2 * f[c]
                F[i + 1, c] -= f[c]
        for i in range(2, N):                                      # the first two lie in the coil
            for c in range(3):
                V[i, c] += F[i, c] / kg[i] * h
            if s % 6 == 0:                                         # what it lies on: the coil, the branch
                best, bx, by, bz = 1e9, 0.0, 1.0, 0.0
                for k in range(len(coils) - 1):
                    if i < 5 and k > len(coils) - 8:               # its own neighbours along the body
                        continue
                    ax, ay, az = coils[k, 0], coils[k, 1], coils[k, 2]
                    ex, ey, ez = coils[k + 1, 0] - ax, coils[k + 1, 1] - ay, coils[k + 1, 2] - az
                    qx, qy, qz = P[i, 0] - ax, P[i, 1] - ay, P[i, 2] - az
                    t = min(max((qx * ex + qy * ey + qz * ez) / (ex * ex + ey * ey + ez * ez + 1e-12), 0.0), 1.0)
                    qx, qy, qz = qx - t * ex, qy - t * ey, qz - t * ez
                    d = math.sqrt(qx * qx + qy * qy + qz * qz)
                    if d - coil_r[k] < best:
                        best, bx, by, bz = d - coil_r[k], qx / (d + 1e-9), qy / (d + 1e-9), qz / (d + 1e-9)
                g, nx, ny, nz, _, _ = SO.nearest_of(P[i, 0], P[i, 1], P[i, 2], room, S, True)
                if g < best:
                    best, bx, by, bz = g, nx, ny, nz
                deep = girth[i] - best
                if deep > 0:
                    vn = V[i, 0] * bx + V[i, 1] * by + V[i, 2] * bz
                    push = max(min(25.0 * deep, .15) - vn, 0.0)    # metres a second out of it; a soft body
                    V[i, 0] += push * bx
                    V[i, 1] += push * by
                    V[i, 2] += push * bz
                    vn += push
                    tx, ty, tz = V[i, 0] - vn * bx, V[i, 1] - vn * by, V[i, 2] - vn * bz
                    v = math.sqrt(tx * tx + ty * ty + tz * tz)
                    k = min(.5 * push / (v + 1e-9), 1.0)           # scales on scales
                    V[i, 0] -= k * tx
                    V[i, 1] -= k * ty
                    V[i, 2] -= k * tz
        for _ in range(6):                                         # a body neither stretches nor shortens: the points' speeds along it are evened out
            for i in range(1, N - 1):
                dx, dy, dz = P[i + 1, 0] - P[i, 0], P[i + 1, 1] - P[i, 1], P[i + 1, 2] - P[i, 2]
                L = math.sqrt(dx * dx + dy * dy + dz * dz)
                dx, dy, dz = dx / L, dy / L, dz / L
                r = (V[i + 1, 0] - V[i, 0]) * dx + (V[i + 1, 1] - V[i, 1]) * dy + (V[i + 1, 2] - V[i, 2]) * dz + (L - STEP) * 60.0
                wa, wb = (0.0 if i < 2 else 1 / kg[i]), 1 / kg[i + 1]
                j = r / (wa + wb)
                V[i, 0] += wa * j * dx
                V[i, 1] += wa * j * dy
                V[i, 2] += wa * j * dz
                V[i + 1, 0] -= wb * j * dx
                V[i + 1, 1] -= wb * j * dy
                V[i + 1, 2] -= wb * j * dz
        for i in range(2, N):
            for c in range(3):
                P[i, c] += V[i, c] * h


class Boa:
    """row: the scene's. at(p): a place of the scene's file (u, h, d) -> the world. `out`: the level way from the branch to the open pool."""

    def __init__(self, row: dict, at, room: int, S, rng, night=0.0):
        self.u, self.room, self.rng, self.night = row["urges"], room, rng, float(night)
        b = row["body"]
        mid, along = at(b["at"]), at(b["along_to"]) - at(b["at"])
        self.along, self.tube = _unit(along), b["tube"]
        self.side = _unit(np.cross((0, 1, 0), self.along))
        self.lies = coil(mid, along, b["coil"] / 2 - b["tube"], b["tube"])
        out = np.array([0.0, 0, 1.0])
        self.out = _unit(out - (out @ self.along) * self.along)
        long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(self.lies, axis=0), axis=1))]
        s = np.linspace(0, long[-1], int(long[-1] / STEP) + 1)
        self.fixed = np.stack([np.interp(s, long, self.lies[:, c]) for c in range(3)], 1)                       # evenly spaced
        self.length = float(long[-1]) + STEP * NODES
        k = np.arange(len(self.fixed)) / (len(self.fixed) + NODES)
        self.fixed_r = self.fat(k)
        kn = (len(self.fixed) + np.arange(NODES)) / (len(self.fixed) + NODES)
        self.girth = self.fat(kn)
        self.kg = 1050 * math.pi * self.girth ** 2 * STEP
        self.kg[-1] = HEAD_KG
        # at rest: the spiral goes on inward, and the head lies in the middle
        t, P = 1.9, [self.fixed[-1]]
        while len(P) < NODES + 1:
            t += .002
            q = _loop(mid, self.along, self.side, b["coil"] / 2 - b["tube"], b["tube"], t)
            if np.linalg.norm(q - P[-1]) >= STEP:
                P.append(q)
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

    def fat(self, k):
        """Half its thickness, 0 tail .. 1 snout: thickest past the middle, a thin neck."""
        return self.tube * np.interp(k, [0, .12, .35, .75, .90, .965, 1.0], [.18, .62, .95, 1.0, .72, .50, .56])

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
        # the line it means to lie in
        s = np.arange(NODES) / (NODES - 1)
        up = np.array([0, 1.0, 0])
        if self.does == "lies":
            goal = self.rest
        else:
            first = self.rest[0]
            keys = [first, _unit(up + .5 * first), _unit(up * .9 + .5 * self.gaze), _unit(self.gaze + .25 * up), self.gaze] if self.does == "looks" else \
                   [first, _unit(self.out + .45 * up + .3 * first), _unit(self.out - .5 * up), _unit(-up + .35 * self.out), _unit(self.gaze - .35 * up)]
            goal = np.stack([np.interp(s, [0, .22, .5, .78, 1], [k[c] for k in keys]) for c in range(3)], 1)
            goal /= np.linalg.norm(goal, axis=1)[:, None]
        turn = u["look"]["turn_rad_s"] * dt
        d = goal - self.T
        far = np.linalg.norm(d, axis=1)
        self.T += d * np.minimum(turn / np.maximum(far, 1e-9), 1 - math.exp(-dt / .8))[:, None]
        self.T /= np.linalg.norm(self.T, axis=1)[:, None]
        B = np.zeros((NODES, 3))
        B[1:-1] = (self.T[2:] - self.T[1:-1]) * STEP
        # lying, and nothing moves any more: it is left as it lies until it wants something
        self.quiet = self.quiet + dt if self.does == "lies" and np.abs(self.V).max() < .004 and far.max() < .03 else 0.0
        if self.quiet > 2:
            self.V[:] = 0.0
        else:
            _chain(self.P, self.V, B, self.tone, self.girth, self.fixed, self.fixed_r, self.room, self.S, dt, self.kg)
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
        return np.stack([np.interp(s, k, Q[:, c]) for c in range(3)], 1), self.fat(s / k[-1])


# ---------------------------------------------------------------------------------------------------------------- the frogs

SIT, PUSH, FLY = 0, 1, 2
LEGS, TALL = .026, .012                         # metres a push lasts over; the middle of a sitting frog over what it sits on
SOFT, HOLD = 55.0, 6.0                          # radians a second: the legs' spring on landing; toes' hold, in weights
FSUBS = 8


@fast
def _frogs(X, V, R, W, state, aim, run, face, under, room, wl, S, dt, idle):
    """One tick of all frogs. aim (n, 3): the push's speed at its end; run (n,): how far the push has got; face (n, 3) the way it means to look;
    under (n, 3): the ground's way out where it is; -> state in place."""
    h = dt / FSUBS
    for i in range(len(X)):
        # one that sits still, facing the way it means to, stays as it is
        far = -(R[i, 0, 2] * face[i, 0] + R[i, 2, 2] * face[i, 2]) / math.sqrt(max((R[i, 0, 2] ** 2 + R[i, 2, 2] ** 2) * (face[i, 0] ** 2 + face[i, 2] ** 2), 1e-12))
        quiet = state[i] == SIT and V[i, 0] ** 2 + V[i, 1] ** 2 + V[i, 2] ** 2 < 4e-6 and W[i, 0] ** 2 + W[i, 1] ** 2 + W[i, 2] ** 2 < 4e-4 and far > .995
        idle[i] = idle[i] + dt if quiet else 0.0
        if idle[i] > .5:
            continue
        for _ in range(FSUBS):
            gap, nx, ny, nz, _, _ = SO.nearest_of(X[i, 0], X[i, 1], X[i, 2], room, S, True)
            fx, fy, fz = 0.0, -G, 0.0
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
                push = SOFT * SOFT * deep - 2 * SOFT * vn          # the legs' spring; the toes hold on as well
                push = max(push, -HOLD * G) if state[i] == SIT else max(push, 0.0)
                fx, fy, fz = fx + push * nx, fy + push * ny, fz + push * nz
                ux, uy, uz = V[i, 0] - vn * nx, V[i, 1] - vn * ny, V[i, 2] - vn * nz
                gn = fx * nx + fy * ny + fz * nz
                sx, sy, sz = fx - gn * nx, fy - gn * ny, fz - gn * nz                       # what pulls it along the ground, and its slide: friction and toes stop both
                ax, ay, az = -sx - ux / h, -sy - uy / h, -sz - uz / h
                m = math.sqrt(ax * ax + ay * ay + az * az)
                k = min(1.0, (.9 * max(push, 0.0) + HOLD * G) / (m + 1e-9))
                fx, fy, fz = fx + k * ax, fy + k * ay, fz + k * az
                tx, ty, tz = nx, ny, nz
                hard, slow = 700.0, 45.0
                if state[i] == FLY and V[i, 0] ** 2 + V[i, 1] ** 2 + V[i, 2] ** 2 < .04:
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
            gap, way, kind, _ = SO.nearest_many(np.ascontiguousarray(P), room, self.S, True)
            P = P - gap[:, None] * way
        gap, way, kind, _ = SO.nearest_many(np.ascontiguousarray(P), room, self.S, True)
        over = SO.nearest_many(np.ascontiguousarray(P + way * .05), room, self.S, True)[0]
        ok = (np.abs(gap) < .002) & (way[:, 1] > lives["flat"]) & (P[:, 1] > self.wl + lo) & (P[:, 1] < self.wl + hi) & (over > .035)
        for a in np.arange(4) * np.pi / 2:                          # broad enough to land on: the ground goes on round it
            Q = P + way * .004 + .016 * np.array([math.cos(a), 0, math.sin(a)])
            ok &= SO.nearest_many(np.ascontiguousarray(Q), room, self.S, True)[0] < .010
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
        return SO.nearest_many(np.ascontiguousarray(P), np.full(9, self.room), self.S, True)[0].min() > .016 and P[:, 1].min() > self.wl + .012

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
            if turtles is not None and len(turtles) and self.goal[i] is None:
                far = np.linalg.norm(turtles - self.X[i], axis=1)
                if far.min() < u["yields_m"] and self.t > self.used[i] and r.uniform() < 3 * dt:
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
        _frogs(self.X, self.V, self.R, self.W, self.state, self.aim, self.run, self.face, self.under, self.room, self.wl, self.S, dt, self.idle)
        out = np.where(self.state == PUSH, 1.0, np.where(self.state == FLY, .75, 0.0))
        self.reach += (out - self.reach) * np.where(out > self.reach, min(dt / .025, 1), min(dt / .10, 1))
        self.crouch = np.where(self.state == SIT, self.crouch * np.where([g is not None for g in self.goal], 1.0, 1 - min(dt / .3, 1)), 0.0)
        for i in range(self.n):                                    # the throat: quick shallow breaths in runs, with stops
            self.calls[i] = r.uniform(0, 1) < .75 if r.uniform() < dt / 6 else self.calls[i]
        self.throat = (self.throat + dt * 2.4) % 1.0
