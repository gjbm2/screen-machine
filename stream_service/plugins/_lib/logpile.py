"""A pile of logs as rigid bodies: where each comes to rest, and how it gets there.

For the log fire (plugins/sources/log_fire.py): the logs thin as they burn, one is spent and gone, a new one goes on,
and what is left has to sink, tip, roll and come to rest as wood does, never hang in the air.  Host side, numpy only,
a handful of bodies; it costs nothing while the pile is still (it sleeps).

Each log is a cylinder with flat ends: a centre, an orientation (so it can roll as well as tip), a length and a
radius that the fire takes down as it burns.  The method is position-based rigid-body dynamics (Mueller et al. 2020,
"Detailed Rigid Body Simulation with Extended Position Based Dynamics"), in the form that vectorises:

  * a step: gravity, then every contact found once, then a few rounds in which each contact pushes its two bodies
    apart
    along its normal and friction holds what it can (Coulomb: at most MU times the push), each body taking the
    depth-weighted mean of what its contacts ask (the mean cannot overshoot, so a resting pile never jitters);
  * velocities are what the step moved (so nothing bounces: logs thud);
  * stiction: a body at rest, whose centre is over what it touches (so it can rest there: a log leaning past its
    balance cannot), and that the step moved less than STICK of a free fall, goes back exactly where it was.  That is static and rolling friction's threshold in one rule (a log holds on a slope of some 15
    degrees and rolls off a steeper one), and it is what makes a stable pile perfectly still;
  * sleep: when every body has stuck for a while nothing is computed until something changes (wake()).

Contacts, found once a step.  Each log carries NS rings along it (its two rims among them).  Against the floor or
the fireback a ring touches at its lowest point, which is known exactly.  Against another log a ring's deepest
point is the one facing that log's axis, tested against the log's exact shape (a cylinder with flat ends); and
where two logs cross between rings, the nearest points of their two axes give the contact exactly.  (Points fixed
round each ring, as first written, left a log 2-4 mm low: its true lowest point fell between them.)

A pose is the scene's own: [end x, y, z, axis x, y, z, length, radius], radius 0 = no log.

Where it runs.  A step is about a millisecond of small numpy calls, and two or three times that when the machine
is busy: inside the renderer's frame that showed (a log put on held 186 of the next 481 frames at 60 a second).
So the scene asks for its pile with make_pile(): the same Pile, in a process of its own (PileProc), sent what the
fire does and each frame's time, and read back a frame later.  Run in the scene's own process it is the fallback,
and what the tests and tools use (SM_PILE_INPROC=1).
"""
from __future__ import annotations

import copy
import json
import os
import select
import subprocess
import sys
import time

import numpy as np

_I1, _I2 = [1, 2, 0], [2, 0, 1]


def _cross(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return a[..., _I1] * b[..., _I2] - a[..., _I2] * b[..., _I1]

G_ACC = 9.81
NS = 11                         # rings along a log (the two rims among them)
MU = 0.6                        # friction, log on log and log on hearth (charred wood on charred wood, ash)
STICK = 0.25                    # stiction: a resting body moved less than this share of a free fall stays put
BAL = 0.008                     # m: a log is held up when its centre lies over what it touches, to this much
MASS_R = 0.7                    # a log weighs, to the solver, as if no thinner than this share of the thickest
K_STACK = 20.0                  # per metre: the lower a log lies the heavier the solver takes it (see _substep)
ROLL_RES = 0.25                 # rolling resistance, as a share of the weight
REST_V = 0.03                   # m/s: "at rest" for stiction
SLEEP_S = 0.3                   # all stuck this long: asleep
WIN_S, WIN_MOVE = 0.25, 5e-4    # a log that has got nowhere (this far, m) in this long, and rests on something, is held
HOLD_AFTER, HOLD_GROW = 2.5, 6.0    # ... and after this long awake "nowhere" grows (x1 + this per second): friction wins
HANG = 6e-4                     # m: further than this from everything = it is in the air
SUNK = 2.5e-3                   # m: deeper than this in something = not at rest yet (it is still being pushed out)
MAX_PUSH = 0.006                # m: the most one round pushes two bodies apart (a log put on inside another eases out)
LOWER_V = 0.35                  # m/s: a held log (being put on) comes down this fast until it touches
WAKE_DR = 2.5e-4                # m: radii have changed this much since the pile last moved: look again
DENSITY = 450.0                 # kg/m3 (only the ratios between logs matter)
# A new log is put on by a hand (owner, 21 Dec: "why not have a hand _place_ the log rather than dropping it?").
# Lowered level and let go at its first touch, a log could land on one edge, tip and roll off the fire.  So the
# hand first tries the place on a copy of the pile, then brings the log down as it will lie and sets it there.
CARRY_V = 1.5                   # m/s: how fast, on average, the hand brings a log to where it will lie ...
CARRY_MIN_S = 0.8               # s: ... never quicker than this (it slows as it sets the log down) ...
CARRY_MAX_S = 1.3               # s: ... nor slower (a hand does not dawdle over a fire)
GONE = 0.30                     # m: a tried log this far from where it was put down has rolled away: look no longer
PLACE_S = 2.5                   # s of this machine's time: with a place found, no more tries after this
TRIAL_S = 3.0                   # s: a try is watched this long at most
NEAR = 0.15                     # m: a log that comes to rest this near where it was put down was put down well
SHOVE = 0.03                    # m: ... unless it got there by pushing another log this far out of its way


def _qmul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    aw, ax, ay, az = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    bw, bx, by, bz = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw], -1)


def _qrot(q: np.ndarray) -> np.ndarray:
    """Rotation matrices [..., 3, 3] of unit quaternions [..., 4] (w, x, y, z)."""
    w, x, y, z = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    m = np.empty(q.shape[:-1] + (3, 3))
    m[..., 0, 0] = 1 - 2 * (y * y + z * z); m[..., 0, 1] = 2 * (x * y - w * z); m[..., 0, 2] = 2 * (x * z + w * y)
    m[..., 1, 0] = 2 * (x * y + w * z); m[..., 1, 1] = 1 - 2 * (x * x + z * z); m[..., 1, 2] = 2 * (y * z - w * x)
    m[..., 2, 0] = 2 * (x * z - w * y); m[..., 2, 1] = 2 * (y * z + w * x); m[..., 2, 2] = 1 - 2 * (x * x + y * y)
    return m


def _over(c: np.ndarray, pts: np.ndarray, tol: float) -> bool:
    """Is the point c (x, z) over the patch its contacts span (their convex hull, on plan), to within tol?"""
    d = pts - c
    r = np.hypot(d[:, 0], d[:, 1])
    if r.min() < tol:
        return True
    if len(pts) == 1:
        return False
    a = np.sort(np.arctan2(d[:, 1], d[:, 0]))
    if len(pts) > 2 and max(float(np.diff(a).max()), float(a[0] + 2 * np.pi - a[-1])) < np.pi:
        return True                                      # contacts all round it: inside
    i, j = np.triu_indices(len(pts), 1)
    e = d[j] - d[i]
    t = np.clip(-(d[i] * e).sum(1) / np.maximum((e * e).sum(1), 1e-12), 0.0, 1.0)
    return bool(np.hypot(*(d[i] + t[:, None] * e).T).min() < tol)


def _q_from_axis(w: np.ndarray) -> np.ndarray:
    """The shortest turn that takes the body's own axis (1, 0, 0) to the unit vector w."""
    w = np.asarray(w, np.float64)
    w = w / np.linalg.norm(w)
    c = float(w[0])
    if c < -0.999999:
        return np.array([0.0, 0.0, 1.0, 0.0])
    v = np.cross((1.0, 0.0, 0.0), w)
    q = np.array([1.0 + c, v[0], v[1], v[2]])
    return q / np.linalg.norm(q)


def _slerp(a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    d = float(a @ b)
    if d < 0.0:
        b, d = -b, -d
    if d > 0.9995:
        q = a + t * (b - a)
    else:
        th = np.arccos(d)
        q = (np.sin((1.0 - t) * th) * a + np.sin(t * th) * b) / np.sin(th)
    return q / np.linalg.norm(q)


class Pile:
    def __init__(self, n: int, h: float = 1.0 / 120.0, rounds: int = 4, back_z: float | None = None,
                 mu: float = MU, planes: list | None = None, bars: list | None = None,
                 feed: float | None = None) -> None:
        self.n, self.h, self.rounds, self.back_z, self.mu = n, h, rounds, back_z, mu
        self.feed = feed                                 # a closed fire: the way its door faces (radians round y)
        self.x = np.zeros((n, 3)); self.q = np.tile([1.0, 0.0, 0.0, 0.0], (n, 1))
        self.v = np.zeros((n, 3)); self.w = np.zeros((n, 3))
        self.L = np.zeros(n); self.R = np.zeros(n)
        self.R0 = np.zeros(n)                            # each log's radius when the pile last woke
        self.alive = np.zeros(n, bool); self.held = np.zeros(n, bool)
        self.carry: dict = {}                            # slot -> the hand's path: from, to, how long, how far along
        self._trying = False                             # (this pile is a copy a place is being tried on)
        self.awake = False
        self.still_t = 0.0
        self.acc = 0.0                                   # time owed to the next whole step
        self.dr = 0.0                                    # the most any radius has changed since it last woke
        self.win_t, self.win_e = 0.0, np.zeros((n, 2, 3))    # the window: its age, and where the logs' ends were
        self.frozen = np.zeros(n, bool)                  # held by friction until the pile next wakes
        self.awake_t = 0.0
        self.ts = np.linspace(-0.5, 0.5, NS)             # where the rings are along a log (x its length)
        self.planes = [(np.array([0.0, 1.0, 0.0]), 0.0)]                 # the hearth floor ...
        if back_z is not None:
            self.planes.append((np.array([0.0, 0.0, 1.0]), float(back_z)))   # ... and the fireback
        for nx, ny, nz, off in planes or []:             # ... and any other wall: its unit normal (into the hearth)
            self.planes.append((np.array([nx, ny, nz], float), float(off)))    # and how far along it the wall stands
        # ... and ironwork that holds logs up or in: round bars that never move (fire-dogs, a grate's rails), each
        # (x0, y0, z0, x1, y1, z1, radius).  A log lies across them, and a piece too short to reach falls between.
        self.bars = []
        for b in bars or []:
            p0, p1 = np.array(b[0:3], float), np.array(b[3:6], float)
            ln = float(np.linalg.norm(p1 - p0))
            if ln > 1e-6:
                self.bars.append((p0, (p1 - p0) / ln, ln, float(b[6])))
        self.pairs = np.array([(a, b) for a in range(n) for b in range(a + 1, n)], int).reshape(-1, 2)

    # ---------------------------------------------------------------- the pile's logs
    def put(self, j: int, pose, held: bool = False) -> None:
        """A log in slot j, lying as `pose`.  `held`: it is being put on: lowered until it touches, then let go."""
        g = np.asarray(pose, np.float64)
        w = g[3:6] / np.linalg.norm(g[3:6])
        self.L[j], self.R[j] = float(g[6]), float(g[7])
        self.x[j] = g[0:3] + 0.5 * self.L[j] * w
        self.q[j] = _q_from_axis(w)
        self.v[j] = 0.0; self.w[j] = 0.0
        self.alive[j], self.held[j] = self.R[j] > 0, bool(held)
        self.carry.pop(j, None)
        self.wake()

    def lay(self, j: int, pose, lift: float = 0.0) -> None:
        """Put a log on.  With no `lift` (a pile being built): lying as `pose`, lifted clear of everything under it,
        lowered until it touches and let go.  With `lift` (a log put on a burning fire) a hand does it.  First,
        where: tried on copies of the pile (_place: brought to `pose` and let go: does it stay?  If it rolls away,
        the same nearer the middle of the pile).  Then it is brought in from the room: from `lift` above its place,
        and from in front and to one side of it, held at an angle, quickly at first and slowing, turning as it comes
        to lie as it will, to just above its place, and lowered the last of the way until it touches: let go
        there, it beds down as it did in the try.  While it is in the hand it touches nothing.  If no try comes to
        rest it is brought to `pose` all the same."""
        if lift <= 0 or self._trying:
            self._drop(j, pose, lift)
            return
        g = self._place(j, pose, lift)
        self._bring(j, pose if g is None else g, lift)

    def _bring(self, j: int, pose, lift: float) -> None:
        """The hand starts to bring log j, to put it down at `pose`."""
        g0 = np.asarray(pose, np.float64)
        self._drop(j, pose, 0.0)                         # where it is let go from: just clear of what is under it
        x1, q1 = self.x[j].copy(), self.q[j].copy()
        u = [float(abs(np.sin(float(np.sum(g0 * k)) * 12.9898) * 43758.5453) % 1.0) for k in (1.0, 1.7, 2.3)]
        side = 1.0 if u[0] < 0.5 else -1.0               # which hand: no two logs come the same way
        x0 = x1 + lift * np.array([side * (0.25 + 0.30 * u[1]), 1.0, 0.30])
        ax = np.array([0.35 * side, 1.0, 0.45 * (2.0 * u[2] - 1.0)]); ax /= np.linalg.norm(ax)
        an = side * (0.55 + 0.55 * u[1])                 # held askew, half a radian to one: turned as it is set down
        xT = x0.copy()                                   # (the time it takes is the path from above's: below)
        if self.feed is not None:                        # a closed fire (a stove, a hanging one): in at its door,
            f = float(self.feed)                         # brought up from below in front, then in, held near level
            x0 = x1 + np.array([1.2 * np.sin(f) + 0.12 * side * u[1], -0.45, 1.2 * np.cos(f)])
            ax, an = np.array([0.0, 1.0, 0.0]), side * (0.08 + 0.12 * u[1])
        q0 = _qmul(np.concatenate([[np.cos(0.5 * an)], np.sin(0.5 * an) * ax]), q1)
        self.x[j], self.q[j] = x0, q0
        self.carry[j] = {"x0": x0, "q0": q0, "x1": x1, "q1": q1, "t": 0.0, "door": self.feed is not None,
                         "T": float(np.clip(np.linalg.norm(x1 - xT) / CARRY_V, CARRY_MIN_S, CARRY_MAX_S))}

    def _place(self, j: int, pose, lift: float):
        """Where to put a log asked for at `pose` -> the pose to bring it to, found by tries on copies of the pile:
        brought to `pose` and let go, then the same at the middle of the pile, between, and a little beyond.  The
        first that comes to rest near where it was put without pushing the rest about; else the one that comes to
        rest nearest the middle of the pile having pushed the others least (one that rolled off the fire is the
        last choice).  A try is the whole of what will happen, so the pile itself then does what the try did.
        None if none came to rest."""
        g = np.asarray(pose, np.float64).copy()
        w = g[3:6] / np.linalg.norm(g[3:6])
        c0 = g[[0, 2]] + 0.5 * g[6] * w[[0, 2]]
        others = self.alive.copy(); others[j] = False
        mid = self.x[others][:, [0, 2]].mean(0) if others.any() else c0
        steps = (0.0, 1.0, 0.5, 1.4, 0.75) if others.any() else (0.0,)   # as asked; at the middle; between; beyond
        best = None
        t0 = time.perf_counter()
        for f in steps:
            if best is not None and best[1] < 0.5 and time.perf_counter() - t0 > PLACE_S:
                break
            c = g.copy(); c[[0, 2]] += f * (mid - c0)
            r = self._try(j, c, lift)
            if r is None:
                continue
            rest, went, push, on, perched = r
            # a good place: it knocks nothing about, it is not balanced along the crest of one log, and it stays
            # about where it was put or rolls no further than up against the pile
            if push < SHOVE and not perched and (went < NEAR or (on and went < GONE)):
                return c
            d = (float(np.hypot(*(rest[[0, 2]] - mid))) + 2.0 * push + (0.5 if perched else 0.0)
                 + (1.0 if went > GONE or not (on or went < NEAR) else 0.0))
            if best is None or d < best[1]:
                best = (c, d)
        return None if best is None else best[0]

    def _try(self, j: int, pose, lift: float):
        """On a copy of the pile, the whole of putting a log down at `pose` (brought, lowered, let go) -> where it
        comes to rest (its centre), how far that is from where it was let go, how far it pushed any other log, and
        what it rests on (out, below); or None if it has not come to rest TRIAL_S after it was let go."""
        sb = copy.deepcopy(self)
        sb._trying = True
        sb._bring(j, pose, lift)
        at, was = sb.carry[j]["x1"][[0, 2]].copy(), sb.x.copy()
        oth = sb.alive.copy(); oth[j] = False
        t, end = 0.0, sb.carry[j]["T"] + TRIAL_S           # (the way there too: the pile's own timers run on over it)
        went = lambda: float(np.hypot(*(sb.x[j, [0, 2]] - at)))  # noqa: E731
        push = lambda: float(np.linalg.norm(sb.x[oth] - was[oth], axis=1).max()) if oth.any() else 0.0  # noqa: E731

        def out():
            """... and what it rests on: on = it touches another log; perched = it touches nothing but one log
            that lies the way it does (balanced along its crest: the first thing to move tips it off)."""
            ax = _qrot(sb.q)[:, :, 0]
            A, B, _, _, D = sb._near(sb.x, ax)
            near = D < 0.004
            k = set(B[near & (A == j)].tolist()) | set(A[near & (B == j)].tolist())
            logs = [i for i in k if i >= 0 and i != j]
            perched = len(k) == 1 and len(logs) == 1 and abs(float(ax[j] @ ax[logs[0]])) > 0.9
            return sb.x[j].copy(), went(), push(), bool(logs), perched
        while t < end:
            sb.step(1.0 / 60.0); t += 1.0 / 60.0         # (as the scene steps it)
            if j in sb.carry or sb.held[j]:
                continue
            if not sb.awake:
                return out()
            if went() > GONE:                            # it has rolled away: this is not the place
                return out()
        if not np.isfinite(sb.x[j]).all() or np.linalg.norm(sb.v[j]) > 2.0 * REST_V:
            return None
        return out()

    def _carry_step(self, h: float) -> None:
        """The hand moves each log it is bringing one step of h along its path.  At the end the log is just clear of
        what is under it: from there it is lowered until it touches (as any held log is) and let go."""
        for j in list(self.carry):
            c = self.carry[j]
            c["t"] += h
            s = min(c["t"] / c["T"], 1.0)
            e = s * s * (3.0 - 2.0 * s)                  # it turns smoothly ...
            ey = 1.0 - (1.0 - s) ** 3                    # ... and comes quickly at first, slowing to set it down;
            ex = 1.0 - (1.0 - s) ** 6                    # it is over its place well before it is down on it
            if c.get("door"):                            # (at a door: up to its height first, then in, slowly)
                ex, ey = s * s * (3.0 - 2.0 * s), 1.0 - (1.0 - s) ** 6
            x = c["x0"] + ex * (c["x1"] - c["x0"])
            x[1] = c["x0"][1] + ey * (c["x1"][1] - c["x0"][1])
            self.x[j] = x
            self.q[j] = _slerp(c["q0"], c["q1"], 1.0 - (1.0 - e) ** 2)   # (as it will lie before it is down)
            self.v[j] = 0.0; self.w[j] = 0.0
            if s >= 1.0:
                del self.carry[j]

    def _drop(self, j: int, pose, lift: float = 0.0) -> None:
        """Lying as `pose` but lifted clear of everything under it (and `lift` more), held: lowered until it touches
        and let go (it finds its own rest from there)."""
        g = np.asarray(pose, np.float64).copy()
        w = g[3:6] / np.linalg.norm(g[3:6])
        g[1] += max(float(g[7]) - min(g[1], g[1] + g[6] * w[1]), 0.0) + 0.002         # not through the floor
        for _ in range(80):
            self.put(j, g, held=True)
            if self.gaps()[j] > 0.002:
                break
            g[1] += 0.01
        if lift > 0:
            g[1] += lift
            self.put(j, g, held=True)

    def close(self) -> None:
        pass

    def remove(self, j: int) -> None:
        self.carry.pop(j, None)
        if self.alive[j]:
            self.alive[j] = self.held[j] = False
            self.R[j] = 0.0
            self.wake()

    def set_radius(self, j: int, r: float) -> None:
        """The log has burnt thinner (or a new one swollen: never).  It wakes the pile once it adds up to something."""
        if not self.alive[j]:
            return
        self.dr = max(self.dr, abs(float(r) - self.R0[j]))
        self.R[j] = float(r)
        if self.dr > WAKE_DR:
            self.wake()

    def _ends(self) -> np.ndarray:
        half = 0.5 * self.L[:, None] * _qrot(self.q)[:, :, 0]
        return np.stack([self.x - half, self.x + half], 1)

    def wake(self) -> None:
        self.awake = True
        self.still_t = 0.0
        self.win_t, self.win_e = 0.0, self._ends()
        self.frozen[:] = False
        self.awake_t = 0.0
        self.dr = 0.0
        self.R0[:] = self.R

    def poses(self) -> np.ndarray:
        """[n, 8]: end, axis, length, radius (0 where there is no log)."""
        ax = _qrot(self.q)[:, :, 0]
        out = np.zeros((self.n, 8))
        out[:, 0:3] = self.x - 0.5 * self.L[:, None] * ax
        out[:, 3:6] = ax
        out[:, 6] = self.L
        out[:, 7] = np.where(self.alive, self.R, 0.0)
        out[~self.alive] = 0.0
        return out

    # ---------------------------------------------------------------- contacts
    def _near(self, x, ax):
        """Every place a log is near the floor, the fireback or another log: (body a, the other body b or -1, the
        point, the unit normal out of the other, the signed distance: negative = inside)."""
        n, live = self.n, self.alive
        L, R = self.L, self.R
        c = x[:, None, :] + (self.ts[None, :] * L[:, None])[:, :, None] * ax[:, None, :]        # ring centres [n, NS, 3]
        A, B, PW, N, D = [], [], [], [], []
        ia = np.repeat(np.arange(n), NS)
        for nrm, off in self.planes:
            dn = -(nrm[None, :] - (ax @ nrm)[:, None] * ax)                              # down the plane, in the ring
            ln = np.linalg.norm(dn, axis=1)
            dn = np.where(ln[:, None] > 1e-6, dn / np.maximum(ln, 1e-9)[:, None], 0.0)   # (a log on end: its centre)
            p = c + (R[:, None] * dn)[:, None, :]
            A.append(ia); B.append(np.full(n * NS, -1)); PW.append(p.reshape(-1, 3))
            N.append(np.broadcast_to(nrm, (n * NS, 3))); D.append((p @ nrm - off).reshape(-1))
            # a flat end also bears on its far rim (a log stood on end rests on the whole face, not one point)
            p = (c[:, [0, -1], :] - (R[:, None] * dn)[:, None, :]).reshape(-1, 3)
            A.append(np.repeat(np.arange(n), 2)); B.append(np.full(n * 2, -1)); PW.append(p)
            N.append(np.broadcast_to(nrm, (n * 2, 3))); D.append(p @ nrm - off)
        for p0, d0, l0, r0 in self.bars:
            # a ring against a bar: the ring's point that faces the bar's axis, and how far that is from the bar
            rel = c - p0
            foot = p0 + np.clip(rel @ d0, 0.0, l0)[..., None] * d0
            d = foot - c
            d = d - (d * ax[:, None, :]).sum(-1, keepdims=True) * ax[:, None, :]
            p = c + R[:, None, None] * d / np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-9)
            q = p - p0
            rad = q - np.clip(q @ d0, 0.0, l0)[..., None] * d0
            rho = np.linalg.norm(rad, axis=-1)
            A.append(ia); B.append(np.full(n * NS, -1)); PW.append(p.reshape(-1, 3))
            N.append((rad / np.maximum(rho, 1e-9)[..., None]).reshape(-1, 3)); D.append((rho - r0).reshape(-1))
            # where the log crosses the bar between two rings: the nearest points of the two axes (as for two logs)
            d1 = ax * L[:, None]
            p1 = x - 0.5 * d1
            r = p1 - p0
            a_, e_ = np.maximum((d1 * d1).sum(1), 1e-12), l0 * l0
            b_, c_, f_ = d1 @ (d0 * l0), (d1 * r).sum(1), r @ (d0 * l0)
            den = a_ * e_ - b_ * b_
            s_ = np.where(den > 1e-12, (b_ * f_ - c_ * e_) / np.maximum(den, 1e-12), 0.5)
            t_ = (b_ * s_ + f_) / e_
            c1, c2 = p1 + s_[:, None] * d1, p0 + t_[:, None] * (d0 * l0)
            dv = c1 - c2
            dist = np.linalg.norm(dv, axis=1)
            ok = live & (s_ > 0.02) & (s_ < 0.98) & (t_ > 0.0) & (t_ < 1.0) & (dist > 1e-5)
            if ok.any():
                nn = dv[ok] / dist[ok, None]
                A.append(np.nonzero(ok)[0]); B.append(np.full(int(ok.sum()), -1)); PW.append(c2[ok] + nn * r0); N.append(nn)
                D.append(dist[ok] - R[ok] - r0)
        if live.sum() > 1:
            # a's rings against b: the ring's point that faces b's axis, in b's exact shape
            rel = c[:, :, None, :] - x[None, None, :, :]                                 # [a, r, b, 3]
            t = np.clip((rel * ax[None, None, :, :]).sum(-1), -0.5 * L, 0.5 * L)
            d = t[..., None] * ax[None, None, :, :] - rel                                 # ring centre -> b's axis
            d = d - (d * ax[:, None, None, :]).sum(-1, keepdims=True) * ax[:, None, None, :]
            ld = np.linalg.norm(d, axis=-1, keepdims=True)
            p = c[:, :, None, :] + R[:, None, None, None] * d / np.maximum(ld, 1e-9)
            q = p - x[None, None, :, :]
            sb = (q * ax[None, None, :, :]).sum(-1)
            rad = q - sb[..., None] * ax[None, None, :, :]
            rho = np.linalg.norm(rad, axis=-1)
            dx, dy = rho - R[None, None, :], np.abs(sb) - 0.5 * L[None, None, :]
            sd = np.minimum(np.maximum(dx, dy), 0.0) + np.hypot(np.maximum(dx, 0.0), np.maximum(dy, 0.0))
            side = dx > dy
            nb = np.where(side[..., None], rad / np.maximum(rho, 1e-9)[..., None],
                          np.where(sb >= 0, 1.0, -1.0)[..., None] * ax[None, None, :, :])
            m = np.broadcast_to(live[:, None, None] & live[None, None, :] & ~np.eye(n, dtype=bool)[:, None, :],
                                sd.shape).reshape(-1)
            aa = np.broadcast_to(np.arange(n)[:, None, None], sd.shape).reshape(-1)
            bb = np.broadcast_to(np.arange(n)[None, None, :], sd.shape).reshape(-1)
            A.append(aa[m]); B.append(bb[m]); PW.append(p.reshape(-1, 3)[m]); N.append(nb.reshape(-1, 3)[m])
            D.append(sd.reshape(-1)[m])
            # where two cross between rings: the nearest points of the two axes (Ericson, Real-Time Collision
            # Detection 5.1.9), used when it falls within both logs' lengths
            pa, pb = self.pairs[:, 0], self.pairs[:, 1]
            d1, d2 = ax[pa] * L[pa, None], ax[pb] * L[pb, None]
            p1, p2 = x[pa] - 0.5 * d1, x[pb] - 0.5 * d2
            r = p1 - p2
            a_, e_ = np.maximum((d1 * d1).sum(1), 1e-12), np.maximum((d2 * d2).sum(1), 1e-12)
            b_, c_, f_ = (d1 * d2).sum(1), (d1 * r).sum(1), (d2 * r).sum(1)
            den = a_ * e_ - b_ * b_
            s_ = np.where(den > 1e-12, (b_ * f_ - c_ * e_) / np.maximum(den, 1e-12), 0.5)
            t_ = (b_ * s_ + f_) / e_
            c1, c2 = p1 + s_[:, None] * d1, p2 + t_[:, None] * d2
            dv = c1 - c2
            dist = np.linalg.norm(dv, axis=1)
            ok = live[pa] & live[pb] & (s_ > 0.02) & (s_ < 0.98) & (t_ > 0.02) & (t_ < 0.98) & (dist > 1e-5)
            if ok.any():
                nn = dv[ok] / dist[ok, None]
                A.append(pa[ok]); B.append(pb[ok]); PW.append(c2[ok] + nn * R[pb[ok], None]); N.append(nn)
                D.append(dist[ok] - R[pa[ok]] - R[pb[ok]])
        A, B, PW, N, D = np.concatenate(A), np.concatenate(B), np.concatenate(PW), np.concatenate(N), np.concatenate(D)
        m = live[A]
        return A[m], B[m], PW[m], N[m], D[m]

    # ---------------------------------------------------------------- one step
    def _substep(self) -> bool:
        """One step of h.  True when something moved (or is held)."""
        h, n = self.h, self.n
        live = self.alive
        dyn = live & ~self.held & ~self.frozen
        x0, q0, v0, w0 = self.x.copy(), self.q.copy(), self.v.copy(), self.w.copy()
        self.v[self.frozen] = 0.0; self.w[self.frozen] = 0.0
        self.v[dyn, 1] -= G_ACC * h
        self.v[self.held] = (0.0, -LOWER_V, 0.0); self.w[self.held] = 0.0
        for j in self.carry:                             # (being brought: the hand moves it, _carry_step)
            self.v[j] = 0.0
        self.v[~live] = 0.0; self.w[~live] = 0.0
        self.x += self.v * h
        wq = np.concatenate([np.zeros((n, 1)), self.w], 1)
        self.q += 0.5 * h * _qmul(wq, self.q)
        self.q /= np.linalg.norm(self.q, axis=1, keepdims=True)
        # Masses, as the solver takes them.  A thin stick under a thick log is the case position-based solvers do
        # worst (the light one takes nearly all the push and is driven into the floor, 12-15 mm in the first trial):
        # so no log counts as thinner than MASS_R of the thickest, and the lower a log lies the heavier it counts
        # (stack-height mass scaling, Macklin et al. 2014, "Unified Particle Physics", 7.1): what is underneath
        # holds up what is on top.
        Rs, Ls = np.maximum(self.R, 1e-4), np.maximum(self.L, 1e-3)
        Rs = np.maximum(Rs, MASS_R * float(Rs[live].max()) if live.any() else 0.0)
        m = DENSITY * np.pi * Rs ** 2 * Ls * np.exp(-K_STACK * np.clip(self.x[:, 1], 0.0, 0.5))
        im = np.where(dyn, 1.0 / m, 0.0)
        it = 1.0 / (m * (3.0 * Rs ** 2 + Ls ** 2) / 12.0)
        ib = np.stack([2.0 / (m * Rs ** 2), it, it], 1) * dyn[:, None]
        Rm = _qrot(self.q)
        Iw = (Rm * ib[:, None, :]) @ Rm.transpose(0, 2, 1)                                # inverse inertia, world
        A, B, PW, N, D = self._near(self.x, Rm[:, :, 0])
        hit = D < 0
        if self.carry:                                   # a log in the hand touches nothing: it is brought over the
            cj = np.zeros(n, bool); cj[list(self.carry)] = True      # grate's sides and front, and set down from above
            hit &= ~cj[A] & ~((B >= 0) & cj[np.where(B >= 0, B, 0)])
        touched = np.zeros(n, bool)
        held_up = np.zeros(n, bool)                      # its centre is over what it touches: it can rest there
        dX = np.zeros((n, 3)); dF = np.zeros((n, 3))
        if hit.any():
            A, B, PW, N, D0 = A[hit], B[hit], PW[hit], N[hit], -D[hit]
            hasb = B >= 0
            Bi = np.where(hasb, B, 0)
            touched[A] = True
            touched[B[hasb]] = True
            for j in np.nonzero(touched & dyn)[0]:
                held_up[j] = _over(self.x[j, [0, 2]], PW[(A == j) | (hasb & (B == j))][:, [0, 2]], BAL)
            let = np.unique(np.concatenate([A[self.held[A]], Bi[hasb & self.held[Bi]]]))
            self.held[let] = False                        # a held log has touched: it is let go, where it is
            for j in let:
                self.carry.pop(int(j), None)
            C = A.size
            hb = hasb.astype(float)
            Sa = np.zeros((n, C)); Sa[A, np.arange(C)] = 1.0
            Sb = np.zeros((n, C)); Sb[Bi, np.arange(C)] = hb
            ra, rb = PW - self.x[A], PW - self.x[Bi]
            IA, IB = Iw[A], Iw[Bi] * hb[:, None, None]
            ima, imb = im[A], im[Bi] * hb

            def wgen(u):                                 # how easily a push along u at the contact moves the two bodies
                ca, cb = _cross(ra, u), _cross(rb, u)
                return (ima + imb + (ca * (IA @ ca[:, :, None])[:, :, 0]).sum(1)
                        + (cb * (IB @ cb[:, :, None])[:, :, 0]).sum(1))

            wn = np.maximum(wgen(N), 1e-12)
            # what the step's own motion slid each contact's two sides past each other
            fp = self.w * h
            s0 = (self.x - x0)[A] + _cross(fp[A], ra) - ((self.x - x0)[Bi] + _cross(fp[Bi], rb)) * hb[:, None]
            wgt = D0 + 1e-4
            Wb = np.maximum(Sa @ wgt + Sb @ wgt, 1e-12)
            lam_n = np.zeros(C); lam_t = np.zeros(C)
            for _ in range(self.rounds):
                u = dX[A] + _cross(dF[A], ra) - (dX[Bi] + _cross(dF[Bi], rb)) * hb[:, None]
                depth = np.clip(D0 - (u * N).sum(1), 0.0, MAX_PUSH)
                ln = depth / wn
                lam_n += ln
                slip = s0 + u
                slip = slip - (slip * N).sum(1)[:, None] * N
                sl = np.linalg.norm(slip, axis=1)
                t = slip / np.maximum(sl, 1e-12)[:, None]
                lt = np.minimum(sl / np.maximum(wgen(t), 1e-12), np.maximum(self.mu * lam_n - lam_t, 0.0))
                lam_t += lt
                imp = (N * ln[:, None] - t * lt[:, None]) * wgt[:, None]
                ta = (IA @ _cross(ra, imp)[:, :, None])[:, :, 0]
                tb = (IB @ _cross(rb, imp)[:, :, None])[:, :, 0]
                dX += (Sa @ (imp * ima[:, None]) - Sb @ (imp * imb[:, None])) / Wb[:, None]
                dF += (Sa @ ta - Sb @ tb) / Wb[:, None]
            self.x += dX
            self.q += 0.5 * _qmul(np.concatenate([np.zeros((n, 1)), dF], 1), self.q)
            self.q /= np.linalg.norm(self.q, axis=1, keepdims=True)
        # what the step moved is the velocity
        dyn = live & ~self.held & ~self.frozen
        self.v = (self.x - x0) / h
        dq = _qmul(self.q, q0 * np.array([1.0, -1.0, -1.0, -1.0]))
        self.w = 2.0 * dq[:, 1:4] / h * np.where(dq[:, 0:1] < 0, -1.0, 1.0)
        # ... less what the push out of a contact added: nothing bounces (a log thuds), and one put on inside
        # another eases out, it is not thrown
        up = (self.v - v0)[:, 1] > G_ACC * h
        self.v[touched & up & (self.v[:, 1] > 0), 1] = 0.0
        # Logs are not true cylinders (bark, knots, a split face) and the hearth is ash and cinders: rolling is
        # resisted like sliding, by a share of the weight.  A log sent rolling slows at ROLL_RES x g and stops.
        # A log whose centre is over what it touches loses its small turns and level travel the same way (that
        # stills a pile's last wobbles); one that is past its balance is left to gravity: it tips and falls.
        axn = _qrot(self.q)[:, :, 0]
        on, off = touched & held_up, touched & ~held_up
        wm = np.linalg.norm(self.w, axis=1)
        keep = np.maximum(1.0 - ROLL_RES * G_ACC * h / (1.5 * Rs * np.maximum(wm, 1e-9)), 0.0)
        self.w[on] *= keep[on, None]
        vh = np.hypot(self.v[:, 0], self.v[:, 2])
        keepv = np.maximum(1.0 - ROLL_RES * G_ACC * h / np.maximum(vh, 1e-9), 0.0)
        self.v[on, 0] *= keepv[on]; self.v[on, 2] *= keepv[on]
        wpar = (self.w * axn).sum(1)
        keepr = np.maximum(1.0 - ROLL_RES * G_ACC * h / (1.5 * Rs * np.maximum(np.abs(wpar), 1e-9)), 0.0)
        self.w[off] -= ((1.0 - keepr) * wpar)[off, None] * axn[off]
        sp = np.linalg.norm(self.v, axis=1)
        fast = sp > 4.0
        self.v[fast] *= (4.0 / sp[fast])[:, None]
        self.v[self.held] = 0.0; self.w[self.held] = 0.0
        # stiction
        reach = np.maximum(self.R, 0.5 * self.L)
        rest0 = (np.linalg.norm(v0, axis=1) < REST_V) & (np.linalg.norm(w0, axis=1) * reach < REST_V)
        fall = STICK * G_ACC * h * h
        small = (np.linalg.norm(self.x - x0, axis=1) < fall) & (np.linalg.norm(self.w, axis=1) * h * reach < fall)
        stuck = dyn & touched & held_up & rest0 & small
        self.x[stuck] = x0[stuck]; self.q[stuck] = q0[stuck]
        self.v[stuck] = 0.0; self.w[stuck] = 0.0
        return bool((dyn & ~stuck).any() or self.held.any())

    def step(self, dt: float, max_steps: int = 4) -> bool:
        """Advance by dt (whole steps of h; time left over is owed to the next call).  True while anything moves."""
        if not self.awake:
            self.acc = 0.0
            return False
        self.acc = min(self.acc + dt, max_steps * self.h)
        moved = False
        while self.acc >= self.h - 1e-12:
            self.acc -= self.h
            if self.carry:
                self._carry_step(self.h)
            if self._substep():
                moved = True
                self.still_t = 0.0
            else:
                self.still_t += self.h
        # The second way to rest.  Logs bearing on each other can be left trading a fraction of a millimetre for
        # ever (the solver's last error, passed round), and that can walk one slowly across the hearth.  A log that
        # rests on something and has got nowhere in a quarter of a second is held where it is, as friction holds
        # it; the longer the pile has been awake the more "nowhere" covers, so every pile comes to rest.  A held
        # log whose support has since gone is let go again.
        self.win_t += dt
        self.awake_t += dt
        if self.win_t >= WIN_S:
            e = self._ends()
            g = self.gaps()
            went = np.abs(e - self.win_e).reshape(self.n, -1).max(1)
            grow = 1.0 + HOLD_GROW * max(self.awake_t - HOLD_AFTER, 0.0)
            self.frozen = self.alive & ~self.held & (g < HANG) & (self.frozen | ((went < WIN_MOVE * grow)
                                                                                 & (g > -SUNK * grow)))
            self.win_t, self.win_e = 0.0, e
            if not (self.alive & ~self.frozen).any():
                self.still_t = SLEEP_S
        if self.still_t >= SLEEP_S:
            self.awake = False
            self.v[:] = 0.0; self.w[:] = 0.0
        return moved

    def settle(self, max_t: float = 6.0) -> float:
        """Run until the pile sleeps (setting up, or a test).  Returns the time it took."""
        t = 0.0
        self.wake()
        while self.awake and t < max_t:
            self.step(self.h, 1)
            t += self.h
        return t

    # ---------------------------------------------------------------- what the pile is like (for tests and rules)
    def gaps(self) -> np.ndarray:
        """Per log, the least distance from it to the floor, the fireback or another log: about 0 = it rests on
        something, more = it hangs in the air, well below 0 = it is inside something.  inf where there is no log."""
        A, B, _p, _n, D = self._near(self.x, _qrot(self.q)[:, :, 0])
        g = np.full(self.n, np.inf)
        np.minimum.at(g, A, D)
        np.minimum.at(g, B[B >= 0], D[B >= 0])
        return g

    def top(self) -> float:
        """The height of the pile's highest point."""
        if not self.alive.any():
            return 0.0
        ax = _qrot(self.q)[:, :, 0]
        ends = self.x[:, 1][:, None] + np.array([-0.5, 0.5])[None, :] * (self.L * ax[:, 1])[:, None]
        rise = self.R * np.sqrt(np.maximum(1.0 - ax[:, 1] ** 2, 0.0))
        return float((ends.max(1) + rise)[self.alive].max())


def where_to_lay(poses: np.ndarray, rng, length: float, radius: float) -> np.ndarray:
    """Where a hand puts the next log on a pile (poses [n, 8]): across two that lie side by side, so it is held up
    on both and the fire can breathe under it; failing that, leaning over the biggest one; on a bare hearth, in
    the middle.  -> a pose, level, at floor height (Pile.lay lifts it clear and lowers it on).  Where it comes to
    rest from there is the pile's business."""
    live = np.asarray(poses, np.float64)
    live = live[live[:, 7] > 0]
    lying = live[np.abs(live[:, 4]) < 0.35] if len(live) else live
    c = lying[:, 0:3] + 0.5 * lying[:, 6:7] * lying[:, 3:6] if len(lying) else np.zeros((0, 3))
    call = live[:, 0:3] + 0.5 * live[:, 6:7] * live[:, 3:6] if len(live) else np.zeros((0, 3))
    best, at, way = -1e9, np.zeros(2), None
    for a in range(len(lying)):
        for b in range(a + 1, len(lying)):
            d = c[b, [0, 2]] - c[a, [0, 2]]
            span = float(np.linalg.norm(d))
            if not 0.06 < span < length - 0.10:
                continue                                 # one on the other already, or too far apart to bridge
            u = d / span
            ha, hb = c[a, 1] + lying[a, 7], c[b, 1] + lying[b, 7]
            mid = 0.5 * (c[a, [0, 2]] + c[b, [0, 2]])
            along = max(abs(float(u @ lying[a, [3, 5]])), abs(float(u @ lying[b, [3, 5]])))
            # is something on them there already?  (another log's middle near where this one would lie, and no lower)
            taken = 0.0
            for k in range(len(live)):
                rel = call[k, [0, 2]] - mid
                off = float(np.linalg.norm(rel - np.clip(rel @ u, -0.5 * length, 0.5 * length) * u))
                if off < 0.09 and call[k, 1] > min(ha, hb) + 0.5 * live[k, 7]:
                    taken = 1.0
            score = (-2.0 * float(np.linalg.norm(mid * (1.0, 1.6))) - 4.0 * abs(ha - hb) - 0.6 * max(along - 0.5, 0.0)
                     + 2.0 * min(lying[a, 7], lying[b, 7]) - 3.0 * taken + float(rng.uniform(0.0, 0.03)))
            if score > best:
                best, at, way = score, mid, u
    if way is None and len(lying):                       # one to lean on: across its middle, a little to one side
        k = int(np.argmax(lying[:, 7] ** 2 * lying[:, 6] - 0.02 * np.linalg.norm(c[:, [0, 2]], axis=1)))
        ax = lying[k, [3, 5]] / max(float(np.linalg.norm(lying[k, [3, 5]])), 1e-9)
        way = np.array([-ax[1], ax[0]]) * (1.0 if c[k, 2] < 0 else -1.0)      # square to it, towards the middle
        at = c[k, [0, 2]] + 0.16 * length * way
    elif way is None:
        way = np.array([1.0, 0.0])
    t = float(rng.uniform(-0.2, 0.2))                    # a hand is not a set square
    way = np.array([way[0] * np.cos(t) - way[1] * np.sin(t), way[0] * np.sin(t) + way[1] * np.cos(t)])
    at = at + rng.uniform(-0.015, 0.015, 2)
    at = np.array([np.clip(at[0], -0.14, 0.14), np.clip(at[1], -0.10, 0.10)])
    return np.array([at[0] - 0.5 * length * way[0], radius, at[1] - 0.5 * length * way[1], way[0], 0.0, way[1],
                     length, radius])


# ------------------------------------------------------------------ the pile in a process of its own
_LAY, _REMOVE, _RADIUS, _STEP, _SETTLE, _QUIT, _PUT = 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0
_CMD = 13                       # a command: op, its number, slot, a pose (8), a value (lift, radius or seconds), 0
_MAGIC = 7731.0


def _state(p: Pile, done: float) -> bytes:
    """What the scene reads back: [magic, the last command done, awake, top] + poses + held + gaps."""
    return np.concatenate([[_MAGIC, done, float(p.awake), p.top()], p.poses().reshape(-1), p.held.astype(float),
                           np.where(p.alive, p.gaps(), 0.0)]).astype(np.float64).tobytes()


def _serve(n: int, kw: dict) -> None:
    """The child: commands in on stdin, the pile's state out on stdout after each batch.  It sleeps in the read
    while there is nothing to do, and ends when its parent goes (stdin closes)."""
    p = Pile(n, **kw)
    buf, size = b"", _CMD * 8
    while True:
        data = os.read(0, 1 << 16)
        if not data:
            return
        buf += data
        k = len(buf) // size
        cmds, buf = np.frombuffer(buf[:k * size], np.float64).reshape(k, _CMD), buf[k * size:]
        dt, done = 0.0, 0.0
        for c in cmds:
            op, done, j = c[0], c[1], int(c[2])
            if op == _STEP:
                dt += c[11]                              # (a backlog of frames is one step of their sum)
                continue
            if dt > 0:
                p.step(dt)
                dt = 0.0
            if op == _LAY:
                p.lay(j, c[3:11], lift=float(c[11]))
            elif op == _PUT:
                p.put(j, c[3:11])
            elif op == _REMOVE:
                p.remove(j)
            elif op == _RADIUS:
                p.set_radius(j, float(c[11]))
            elif op == _SETTLE:
                p.settle(float(c[11]))
            elif op == _QUIT:
                return
        if dt > 0:
            p.step(dt)
        os.write(1, _state(p, done))


class PileProc:
    """A Pile in a process of its own, with the part of Pile's surface the scene uses.  What it reads back is a
    frame old.  If the process cannot be started or dies, the pile carries on in this one from where it was."""

    def __init__(self, n: int, **kw) -> None:
        self.n, self.kw = n, kw
        self._seq = self._done = 0.0
        self._changed = 0.0                              # the last command that changed which logs there are
        self._awake = False
        self._top = 0.0
        self._poses = np.zeros((n, 8)); self._held = np.zeros(n, bool); self._gaps = np.zeros(n)
        self._buf, self._size = b"", (4 + 10 * n) * 8
        self._local: Pile | None = None
        # (-P: this file's folder, full of the scenes' own modules, stays off the child's import path)
        self._p = subprocess.Popen([sys.executable, "-P", os.path.abspath(__file__), "--serve", str(n), json.dumps(kw)],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
        os.set_blocking(self._p.stdout.fileno(), False)
        os.set_blocking(self._p.stdin.fileno(), False)

    # -- the wire
    def _fall_back(self) -> None:
        """The process has gone: the same pile, here, from where it was."""
        if self._local is not None:
            return
        self._local = Pile(self.n, **self.kw)
        for j in range(self.n):
            if self._poses[j, 7] > 0:
                self._local.put(j, self._poses[j], held=bool(self._held[j]))
        self.close()

    def _send(self, op: float, j: int = 0, pose=None, value: float = 0.0) -> bool:
        c = np.zeros(_CMD)
        self._seq += 1.0
        c[0], c[1], c[2], c[11] = op, self._seq, j, value
        if pose is not None:
            c[3:11] = np.asarray(pose, np.float64)[:8]
        try:
            self._p.stdin.write(c.tobytes())
            return True
        except BlockingIOError:                          # it is far behind (a frame's time can be dropped: no more)
            if op != _STEP:
                self._fall_back()
            return False
        except (OSError, ValueError):
            self._fall_back()
            return False

    def _poll(self) -> None:
        if self._local is not None:
            return
        try:
            while True:
                d = os.read(self._p.stdout.fileno(), 1 << 16)
                if not d:
                    self._fall_back()                    # (end of file: it has gone)
                    return
                self._buf += d
        except BlockingIOError:
            pass
        except OSError:
            self._fall_back()
            return
        k = len(self._buf) // self._size
        if k:
            r = np.frombuffer(self._buf[(k - 1) * self._size:k * self._size], np.float64)
            self._buf = self._buf[k * self._size:]
            if r[0] == _MAGIC and r[1] >= self._changed:    # (older than a put or a remove: what is here is newer)
                n = self.n
                self._done, self._awake, self._top = float(r[1]), bool(r[2]), float(r[3])
                self._poses = r[4:4 + 8 * n].reshape(n, 8).copy()
                self._held = r[4 + 8 * n:4 + 9 * n] > 0.5
                self._gaps = r[4 + 9 * n:4 + 10 * n].copy()

    def _wait(self, timeout: float = 30.0) -> None:
        end = time.monotonic() + timeout
        while self._local is None and self._done < self._seq:
            if time.monotonic() > end or self._p.poll() is not None:
                self._fall_back()
                return
            select.select([self._p.stdout], [], [], 0.05)
            self._poll()

    # -- Pile's surface
    @property
    def awake(self) -> bool:
        if self._local is not None:
            return self._local.awake
        self._poll()
        return self._done < self._seq or self._awake

    @property
    def alive(self) -> np.ndarray:
        return self._local.alive if self._local is not None else self._poses[:, 7] > 0

    @property
    def held(self) -> np.ndarray:
        return self._local.held if self._local is not None else self._held

    def lay(self, j: int, pose, lift: float = 0.0) -> None:
        if self._local is not None or not self._send(_LAY, j, pose, lift):
            self._local.lay(j, pose, lift)
        else:
            self._changed = self._seq                    # (where it is held is the child's to say: not shown till then)

    def put(self, j: int, pose, held: bool = False) -> None:
        if self._local is not None or not self._send(_PUT, j, pose):
            self._local.put(j, pose)
        else:
            self._changed = self._seq
            self._poses[j] = np.asarray(pose, np.float64)[:8]
            self._held[j] = False

    def remove(self, j: int) -> None:
        if self._local is not None or not self._send(_REMOVE, j):
            self._local.remove(j)
        else:
            self._changed = self._seq
            self._poses[j] = 0.0

    def set_radius(self, j: int, r: float) -> None:
        if self._local is not None or not self._send(_RADIUS, j, None, r):
            self._local.set_radius(j, r)

    def step(self, dt: float, max_steps: int = 4) -> bool:
        if self._local is not None:
            return self._local.step(dt, max_steps)
        self._send(_STEP, 0, None, dt)
        if self._local is not None:
            return self._local.step(dt, max_steps)
        return True

    def settle(self, max_t: float = 6.0) -> float:
        """Run until the pile sleeps, and wait for it (setting up)."""
        if self._local is None and self._send(_SETTLE, 0, None, max_t):
            self._wait()
            return 0.0
        return self._local.settle(max_t)

    def poses(self) -> np.ndarray:
        if self._local is not None:
            return self._local.poses()
        self._poll()
        return self._poses.copy()

    def gaps(self) -> np.ndarray:
        if self._local is not None:
            return self._local.gaps()
        self._poll()
        return np.where(self._poses[:, 7] > 0, self._gaps, np.inf)

    def top(self) -> float:
        return self._local.top() if self._local is not None else self._top

    def close(self) -> None:
        p, self._p = getattr(self, "_p", None), None
        if p is None:
            return
        try:
            p.stdin.close()                              # (end of its input: it ends)
            p.stdout.close()
            p.wait(timeout=1.0)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass

    def __del__(self) -> None:
        self.close()


def make_pile(n: int, **kw):
    """The scene's pile: in a process of its own, or in this one if that cannot be had (or SM_PILE_INPROC=1)."""
    if not os.environ.get("SM_PILE_INPROC"):
        try:
            return PileProc(n, **kw)
        except Exception:
            pass
    return Pile(n, **kw)


if __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[1] == "--serve":
    _serve(int(sys.argv[2]), json.loads(sys.argv[3]))
