"""Comb jellies for the deep sea: bodies that eight rows of beating combs drive through the water, and nothing else.

One body: five slices of a lobed, slightly flat egg (mass, the water it carries, drag: aquarium/service/world/swim.py) and four places where the
combs push, one for each pair of rows, as the four balancers of a real one each work two rows. Every pair pushes along the body, a little askew. All
alike, it glides mouth first; one pair harder than its opposite, it turns, in many seconds. It feels which way is up and which way it lies; it does
not see. What it meets it feels only when it touches it: then the combs stop, the lobes fold, and it goes off the other way, faster.

The combs' push is the sum of thousands of small paddles; swim.py knows only the pieces of a shape, so the push goes in through `push`.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world import solids as SO
from aquarium.service.world import swim as W

fast = SO.fast_for(__file__, "solids.py", "swim.py")
part = SO.part

STA = np.array([-.40, -.22, 0.0, .22, .40])     # its slices, body lengths from its middle; the mouth is at -.5
NS = len(STA)
PER = NS + 4
SKEW = .10                                      # the rows run a little askew: it turns slowly about its own length as it goes
CROSS, FORM = 1.0, .55

(PHASE, BEAT, B0, WANT, LOBE, DX, DY, DZ, COURSE_LEFT, STOP_LEFT, SHOCK, LEAVE, OX, OY, OZ, V0, WAVE, HOME, LEN, POWER, TWIST, STOPS, NCOL) = np.cumsum(
    [0, 1, 4, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]).tolist()
# BEAT: the four pairs now (-1..2, 1 its easy pace); B0: the pace of all; WANT its wanted pace; D: the way it means its mouth to point; O: its own turning as it feels it


@part
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@fast
def _live(dt, N, X, R, xi, touched, away, start, r, push, U, G, C, yband, zfar, news):
    """One tick: its urges, its feelings, and what its combs push. U (n, 6): random numbers, 0..1; G (n, 3): noise. C: course every, steep, turn s,
    stop every, stop least, most, shrink s, leave s, leave pace, lobes s."""
    for f in range(N.shape[0]):
        S, u = N[f], U[f]
        # ---- a touch: it stops, folds up, and then goes the other way
        if touched[f] and S[SHOCK] <= 0 and S[LEAVE] < .5 * C[7]:
            S[SHOCK], S[LEAVE] = C[6], C[6] + C[7]
            g = .45
            S[DX], S[DY], S[DZ] = away[f, 0] + g * G[f, 0], .6 * away[f, 1] + g * .6 * G[f, 1], away[f, 2] + g * G[f, 2]
            S[COURSE_LEFT] = C[0] * (.4 + u[1])
            news[0] += 1
        S[SHOCK] -= dt
        S[LEAVE] -= dt
        S[COURSE_LEFT] -= dt
        S[STOP_LEFT] -= dt
        # ---- another course now and then: rather on than back, and back toward its own height and the lamps when it has strayed
        if S[COURSE_LEFT] <= 0:
            S[COURSE_LEFT] = C[0] * (.4 + 1.2 * u[1])
            dx, dz = S[DX] + .9 * G[f, 0], S[DZ] + .9 * G[f, 2]
            if X[f, 2] < zfar:
                dz = abs(dz) + .5
            m = max(math.sqrt(dx * dx + dz * dz), 1e-6)
            low, high = (X[f, 1] - yband[0]) / (yband[1] - yband[0]), 0.0
            high = _clip(1.6 * (.5 - low), -1.0, 1.0)
            S[DX], S[DY], S[DZ] = dx / m, C[1] * (.7 * high + .55 * G[f, 1]), dz / m
        if S[STOP_LEFT] <= 0 and u[2] < dt / C[3]:
            S[STOP_LEFT] = C[4] + u[3] * (C[5] - C[4])
            news[1] += 1
        m = max(math.sqrt(S[DX] ** 2 + S[DY] ** 2 + S[DZ] ** 2), 1e-6)
        dx, dy, dz = S[DX] / m, S[DY] / m, S[DZ] / m
        pace, lobe = 1.0, .62 + .12 * math.sin(2 * math.pi * .037 * S[PHASE] + 6 * S[TWIST])      # its lobes breathe a little as it goes
        if S[SHOCK] > 0:
            pace, lobe = 0.0, .0
        elif S[LEAVE] > 0:
            pace, lobe = C[8], .25
        elif S[STOP_LEFT] > 0:
            pace, lobe = .06, 1.0
        S[WANT] = pace
        S[B0] += _clip(pace - S[B0], -dt / .5, dt / 1.6)                    # they stop at once and pick up again row by row
        S[LOBE] += (lobe - S[LOBE]) * min(dt / (.35 if S[SHOCK] > 0 else C[9]), 1.0)
        # ---- how it lies, in its own axes, against how it means to; and its own turning, felt late
        nx, ny, nz = -R[f, 0, 2], -R[f, 1, 2], -R[f, 2, 2]
        ex, ey, ez = ny * dz - nz * dy, nz * dx - nx * dz, nx * dy - ny * dx
        if nx * dx + ny * dy + nz * dz < 0:                                 # it faces away: it turns as hard as it can, whichever way is nearer
            m = max(math.sqrt(ex * ex + ey * ey + ez * ez), .05)
            ex, ey, ez = ex / m, ey / m, ez / m
        k = min(dt / .5, 1.0)
        for i, ow in ((0, OX), (1, OY), (2, OZ)):
            raw = R[f, 0, i] * xi[f, 3] + R[f, 1, i] * xi[f, 4] + R[f, 2, i] * xi[f, 5]
            S[ow] += (raw - S[ow]) * k
        tx = (R[f, 0, 0] * ex + R[f, 1, 0] * ey + R[f, 2, 0] * ez) / C[2] - S[OX]
        ty = (R[f, 0, 1] * ex + R[f, 1, 1] * ey + R[f, 2, 1] * ez) / C[2] - S[OY]
        for q in range(4):
            e = start + f * PER + NS + q
            x, y = r[e, 0], r[e, 1]
            m = max(math.sqrt(x * x + y * y), 1e-6)
            want = S[B0] * (1 + _clip(9.0 * (-y * tx + x * ty) / m, -.85, .85))
            S[BEAT + q] += (want - S[BEAT + q]) * min(dt / .6, 1.0)
            F = S[POWER] * S[BEAT + q]
            sx, sy = -y / m * SKEW * S[TWIST] * F, x / m * SKEW * S[TWIST] * F
            for i in range(3):
                push[e, i] += -R[f, i, 2] * F + R[f, i, 0] * sx + R[f, i, 1] * sy
        S[PHASE] += S[WAVE] * dt * max(S[B0], .12)


class Combs:
    """`n` comb jellies: pieces `start` on, bodies `first` on of a world's Pieces and Swim."""

    def __init__(self, pieces: W.Pieces, start: int, first: int, lengths, row: dict, yband, zfar, rng):
        self.p, self.start, self.first, self.rng = pieces, start, first, rng
        L = self.L = np.asarray(lengths, float)
        n = self.n = len(L)
        self.who, self.at = slice(first, first + n), slice(start, start + n * PER)
        h, shape = row["habits"], row["shape"]
        self.C = np.array([h["course_every_s"], h["steep"], h["turn_s"], h["stop_every_s"], *h["stop_for_s"], h["shrink_s"], h["leave_s"], h["leave"], h["lobes_s"]], float)
        self.yband, self.zfar = np.array(yband, float), float(zfar)
        round_ = np.sqrt(1 - (STA / .5) ** 2 * .92)
        wide, thick = L[:, None] * shape["wide"] * round_, L[:, None] * shape["thick"] * round_
        ds = np.gradient(STA)[None] * L[:, None]
        body = W.RHO * np.pi / 4 * wide * thick * ds
        z4 = np.zeros((n, 4))
        put = lambda name, a, rest=z4: getattr(pieces, name).__setitem__(self.at, np.concatenate([a, rest], 1).ravel())      # noqa: E731
        lost = lambda m: np.concatenate([np.maximum(m[:, :-1] - m[:, 1:], 0), m[:, -1:]], 1)                              # noqa: E731
        carried = .6 * W.RHO * np.pi / 4                                                # an egg carries less water aside than a long body
        put("mu", body * 1.25, z4 + .002 * body.sum(1)[:, None])
        put("mn", carried * thick ** 2 * ds)                                            # n is its right, so what it pushes aside is as deep as it is thick
        put("mb", carried * wide ** 2 * ds)
        put("kn", .5 * W.RHO * CROSS * thick * ds)
        put("kb", .5 * W.RHO * CROSS * wide * ds)
        front = np.pi / 4 * L ** 2 * shape["wide"] * shape["thick"]
        put("kt", (.5 * W.RHO * FORM * front)[:, None] * ds / ds.sum(1)[:, None])
        put("sn", lost(carried * thick ** 2))
        put("sb", lost(carried * wide ** 2))
        put("iroll", body * (wide ** 2 + thick ** 2) / 16)
        put("kroll", .5 * W.RHO * .4 * (wide * thick) ** 2 / 32 * ds)
        r = np.zeros((n, PER, 3))
        r[:, :NS, 2] = L[:, None] * STA
        for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            r[:, NS + q, 0], r[:, NS + q, 1] = L * shape["wide"] / 2 * .72 * sx, L * shape["thick"] / 2 * .72 * sy
        pieces.r[self.at] = r.reshape(-1, 3)
        pieces.t[self.at], pieces.n[self.at], pieces.b[self.at] = (0, 0, 1), (1, 0, 0), (0, 1, 0)
        self.half = np.concatenate([np.minimum(wide, thick) / 2, z4], 1).ravel()
        self.tall = np.concatenate([thick / 2, z4], 1).ravel()
        N = self.N = np.zeros((n, NCOL))
        N[:, LEN], N[:, V0], N[:, WAVE] = L, rng.uniform(*h["speed_m_s"], n), rng.uniform(*h["wave_hz"], n)
        N[:, POWER] = .5 * W.RHO * FORM * front * N[:, V0] ** 2 / 4 * 1.35              # what four pairs must push to go at that speed (and their skew's share)
        N[:, B0] = N[:, BEAT:BEAT + 4] = 1.0
        N[:, LOBE], N[:, TWIST], N[:, PHASE] = .6, rng.choice([-1.0, 1.0], n) * rng.uniform(.4, 1, n), rng.uniform(0, 1, n)
        N[:, COURSE_LEFT] = rng.uniform(0, h["course_every_s"], n)
        a = rng.uniform(0, 2 * np.pi, n)
        N[:, DX], N[:, DY], N[:, DZ] = np.cos(a), h["steep"] * rng.uniform(-1, 1, n), np.sin(a)
        self.news = np.zeros(2, np.int64)

    def lies(self) -> np.ndarray:
        """The axes (columns right, up, tail) of bodies that already point the way they mean to go, rolled any way about it."""
        N, n = self.N, self.n
        d = N[:, [DX, DY, DZ]] / np.linalg.norm(N[:, [DX, DY, DZ]], axis=1)[:, None]
        tail = -d
        right = np.cross([0, 1.0, 0], tail)
        right /= np.maximum(np.linalg.norm(right, axis=1), 1e-6)[:, None]
        up = np.cross(tail, right)
        c, s = np.cos(a := self.rng.uniform(0, 2 * np.pi, n))[:, None], np.sin(a)[:, None]
        return np.stack([c * right + s * up, c * up - s * right, tail], 2)

    def live(self, dt, swim, touched, away, push):
        _live(dt, self.N, swim.X[self.who], swim.R[self.who], swim.xi[self.who], touched, away, self.start, self.p.r, push, self.rng.random((self.n, 6)),
              self.rng.standard_normal((self.n, 3)), self.C, self.yband, self.zfar, self.news)

    def ask(self, what) -> bool:
        if not self.n:
            return False
        i = int(self.rng.integers(self.n))
        if what == "shrink":
            self.N[i, SHOCK], self.N[i, LEAVE] = self.C[6], self.C[6] + self.C[7]
        elif what == "turn":
            self.N[i, COURSE_LEFT] = 0.0
        else:
            return False
        return True

    def record(self) -> dict:
        """phase: the bands that run down the comb rows (turns); amp: how hard the combs beat, of 2; pamp: how far the lobes are open (0 folded .. 1);
        x: the four pairs' own beat (-1..1 of 2): right-up, left-up, left-down, right-down, seen along the body from its tail."""
        N = self.N
        b = N[:, BEAT:BEAT + 4] / 2
        return dict(phase=N[:, PHASE], amp=np.abs(b).mean(1), pamp=N[:, LOBE], x=b)
