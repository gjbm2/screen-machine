"""Company and danger: who is near whom, what a school asks of its fish, and what a hunter does to them.

One rule for every group, set by a length (``ell``) and two dials (``noise``, ``align``): a loose cloud, a school that
streams along, a mill. It is Gautrais 2012 in Filella 2018's form, with Katz 2011's speed changes and personal space from the
one nearest fish only (HoPE, Papadopoulou 2022). Danger is four states (StarEscape, Papadopoulou 2026): calm, alert, escape,
rest. Fish flee the hunter's body, turned towards its tail (Bartashevich 2024), and copy a neighbour that bolts (Rosenthal
2015); the hole round a shark, the split, the fountain and the closing up behind it come out of that. None is scripted.

This file never moves anybody: it asks for turns, speeds and pitches, and for a C-start (``Animals.escape``). Equations and
constants: research_notes/Aquarium animal motion/model.md sections 7 to 9; the dials are in species.json, "school".
"""
from __future__ import annotations

import math

import numpy as np
from scipy.spatial import cKDTree

from aquarium.service.protocol import heading
from aquarium.service.world.animals import wrap

CALM, ALERT, ESCAPE, REST = range(4)
NEAR, WITH, FAR = 12, 7, 4          # neighbours known; those a fish swims with; and mates further off, which keep it from splitting
CLOSER = 0.30                       # how much an alarmed group closes up (Sosna 2019: 1.23 to 0.68 lengths)
SEEN_S = (0.084, 0.584)             # how long ago a neighbour must have started for it to be copied (Rosenthal, shimmer)
FAR_OFF, SAFE = 3.0, 1.6            # reaction distances: alert within the first, fleeing until the second
REST_S = 2.5
SLOWER = 1.85                       # a hunter's speed over its prey's: marlin and sardines (Bartashevich 2024)
CHARGE_M_S = 1.2                    # a hunter faster than this is charging
MILD = ("eagle_ray", "grouper")     # nobody bolts from these; they step aside
SLIDE = ("snapper", "sweetlips", "grouper")         # these slide off, all together and without a start


class School:
    def __init__(self, w):
        self.w, a, cast, n = w, w.animals, w.cast, w.cast.n
        _stand_in(a)
        dials = [s["school"] for s in cast.species]
        col = lambda key, d=0.0: np.array([q.get(key, d) for q in dials], float)[cast.sp]        # noqa: E731
        typical = cast.column("length").astype(float)
        self.ell, self.sep, self.limit = col("ell") * typical, 0.5 * col("sep", 1.0), col("limit", 4.0)
        self.noise, self.align = col("noise"), col("align")
        rng = w.rng
        self.react = col("react") * np.clip(rng.normal(1, 0.1, n), 0.75, 1.25)      # the same fish tend to be the first (Marras 2013)
        self.menace = col("menace")                         # as a hunter, now: a charge is 1, a passing trevally less
        self.mild = np.isin(cast.sp, [cast.by_name[s]["id"] for s in MILD])
        self.slides = np.isin(cast.sp, [cast.by_name[s]["id"] for s in SLIDE])
        self.top = np.where(a.L < 0.10, 0.9, 1.4)           # out of a C-start: chromis, bluegill
        self.dash = cast.column("dash") * a.L
        self.since, self.began = np.full(n, 99.0), np.full(n, -9.0)
        self.close = np.full(n, np.inf)                     # to the nearest hunter's body, in reaction distances
        self.hunter, self.gap, self.away = np.zeros(n, int), np.full(n, np.inf), np.zeros((n, 3))
        self.dose, self.nerve = np.zeros(n), rng.random(n)
        self.bolt_at, self.bolt_way = np.full(n, np.inf), np.zeros(n)
        self.waved = np.full(n, -9.0)                       # when it last did the zigzag that runs through a school
        self.back_at = np.full(n, np.inf)
        self.shy = np.zeros(n)                              # after a fright a cloud keeps low for a minute
        self.shelter = np.zeros((n, 3))
        self.due = np.zeros(n, bool)                        # who decides on this tick
        self.members = [np.flatnonzero(cast.group == g) for g in range(cast.group.max() + 1)]
        self.order = np.arange(n)

    # ------------------------------------------------------------------ every tick
    def step(self) -> None:
        w, a, dt = self.w, self.w.animals, self.w.dt
        self.since += dt
        a.alarm *= math.exp(-dt / 4)
        self.dose *= math.exp(-dt)
        self.shy *= math.exp(-dt / 40)
        k = np.flatnonzero(self.bolt_at <= w.t)
        if len(k):
            self.bolt_at[k] = np.inf
            self.start(k, self.bolt_way[k])
        self.due[:] = False
        if w.tick % 2 == 0:                                 # the kicks have the even ticks
            return
        self._states()
        n = self.order + w.tick // 2
        self.due = a.active & ~a.asleep & np.where(a.steered, (n % 2 == 0) | (a.state == ESCAPE), n % 4 == 0)
        live, m = np.flatnonzero(a.active), np.flatnonzero(self.due)
        if len(live) <= NEAR or not len(m):
            return
        d, j = cKDTree(a.pos[live], balanced_tree=False, compact_nodes=False).query(a.pos[m], k=NEAR + 1)
        w.near[m], w.near_d[m] = live[j[:, 1:]], d[:, 1:]
        self._look_out(m)
        self._copy(m)
        self._space(m[~a.steered[m]])

    def _states(self) -> None:
        a, st = self.w.animals, self.w.animals.state
        st[(st == ESCAPE) & (self.since > 0.5) & (self.close > SAFE)] = REST
        st[(st == REST) & (self.since > REST_S)] = CALM
        st[(st == CALM) & (a.alarm > 0.1)] = ALERT
        st[(st == ALERT) & (a.alarm <= 0.1)] = CALM

    def _look_out(self, m) -> None:
        """How near the nearest hunter is, for each of m, and whether that is near enough."""
        w, a = self.w, self.w.animals
        h = np.flatnonzero(a.active & (self.menace > 0))
        if not len(h):
            self.close[m] = self.gap[m] = np.inf
            return
        nose, L = heading(a.yaw[h], a.pitch[h]), a.L[h]
        gap = a.pos[m][:, None] - a.pos[h]
        along = (gap * nose).sum(-1)
        gap = gap - np.minimum(np.maximum(along, -0.4 * L), 0.5 * L)[..., None] * nose      # from its body, not its middle
        d = np.sqrt((gap ** 2).sum(-1)) + 1e-6
        react = np.maximum(self.react[m][:, None] * self.menace[h], 1e-6)
        near = np.where(m[:, None] == h, np.inf, d / react)
        rows, k = np.arange(len(m)), np.argmin(near, axis=1)
        d, near, gap, k_ = d[rows, k], near[rows, k], gap[rows, k], h[k]
        self.hunter[m], self.close[m], self.gap[m], self.away[m] = k_, near, d, gap / d[:, None]
        mild = self.mild[k_]
        see = near < FAR_OFF
        a.alarm[m] = np.maximum(a.alarm[m], np.where(see, np.minimum(np.where(mild, 0.3, 1), 0.8 * np.exp(-near)), 0))
        ahead = (self.away[m] * nose[k]).sum(1)             # one that is coming is noticed sooner than one that leaves (Hein 2018)
        self.start(m[(near < 1 + 0.3 * ahead) & ~mild])

    def _copy(self, m) -> None:
        """A mate that has just bolted: the nearer, the more it counts; each has its own nerve (Rosenthal 2015)."""
        w, a = self.w, self.w.animals
        ran = np.flatnonzero((a.state == ESCAPE) & (self.since > SEEN_S[0]) & (self.since < SEEN_S[1]))
        if not len(ran):
            return
        m = m[(a.state[m] < ESCAPE) & (self.ell[m] > 0)]
        j = w.near[m, :WITH]
        ran = (a.state[j] == ESCAPE) & (self.since[j] > SEEN_S[0]) & (self.since[j] < SEEN_S[1])
        ran &= self.w.cast.group[j] == self.w.cast.group[m][:, None]
        k = ran.any(1)
        m, j, ran = m[k], j[k], ran[k]
        if not len(m):
            return
        d = np.maximum(4.5 * w.near_d[m, :WITH] / a.L[m][:, None], 1)
        link = 1 / (1 + np.exp(-0.302 + 1.421 * np.log(d) + 0.126 * np.arange(1, WITH + 1)))
        spread = np.where(self.close[m] < FAR_OFF, 3.0, 1.0)
        self.dose[m] += spread * (link * ran).sum(1) / link.sum(1) * np.where(a.steered[m], 4, 8) * w.dt / 0.5
        k = self.dose[m] > self.nerve[m]
        first = j[np.arange(len(m)), np.argmax(ran, axis=1)]
        self.start(m[k], a.yaw[first[k]])

    # ------------------------------------------------------------------ alone and in a cloud
    def _space(self, m) -> None:
        """Those with a place of their own: off the nearest one; and closer together when alarmed."""
        w, a = self.w, self.w.animals
        if not len(m):
            return
        turn, pace, up = self._press(m)
        turn, pace, up = turn * a.v[m] / a.L[m], 1 + pace, 0.35 * up
        k = np.flatnonzero((a.alarm[m] > 0.15) & (self.ell[m] > 0))
        if len(k):
            t, ahead, dy = self._company(m[k], None, 0.0)
            turn[k] += t
            pace[k] += 0.5 * ahead + 0.8 * a.alarm[m[k]]
        a.social_turn[m], a.social_pace[m], a.social_pitch[m] = turn, pace, up

    def _press(self, m):
        """Personal space, from the nearest one only: turn off it, brake or push on, up or down. In units of v / L."""
        w, a = self.w, self.w.animals
        j, d = w.near[m, 0], w.near_d[m, 0]
        close = np.where(self.w.cast.group[j] == self.w.cast.group[m], 1 - CLOSER * a.alarm[m], 1)
        press = np.maximum(1 - d / (self.sep[m] * (a.L[m] + a.L[j]) * close), 0)
        c = w.brain.client
        if c >= 0:                                          # the cleaner and her client
            press = np.where((j == c) | (m == c), 0, press)
        off = a.pos[j] - a.pos[m]
        th = np.arctan2(off[:, 0], -off[:, 2]) - a.yaw[m]
        s = np.sin(th)
        return -2 * press * np.sqrt(np.abs(s)) * np.sign(s), -0.5 * press * np.cos(th), -0.8 * press * np.sign(off[:, 1])

    def _company(self, m, mates, align):
        """(turn rate, how far ahead the others are, how far above) of fish m's own kind. ``mates``: the whole group, for the
        ones further off; without, the group as cast."""
        w, a, cast = self.w, self.w.animals, self.w.cast
        n = len(m)
        if mates is None:
            far = np.empty((n, FAR), int)
            for g in np.unique(cast.group[m]):
                k = cast.group[m] == g
                far[k] = w.rng.choice(self.members[g], (int(k.sum()), FAR))
        else:
            far = mates[w.rng.integers(len(mates), size=(n, FAR))]
        near = w.near[m]
        same = cast.group[near] == cast.group[m][:, None]
        same &= np.cumsum(same, axis=1) <= WITH
        j = np.concatenate([near, far], axis=1)
        ok = np.concatenate([same, (far != m[:, None]) & a.active[far]], axis=1)
        off = a.pos[j] - a.pos[m][:, None]
        dh = np.sqrt(off[..., 0] ** 2 + off[..., 2] ** 2) + 1e-6
        sy, cy = np.sin(a.yaw[m])[:, None], np.cos(a.yaw[m])[:, None]
        front, right = (off[..., 0] * sy - off[..., 2] * cy) / dh, (off[..., 0] * cy + off[..., 2] * sy) / dh
        f = (1 + front) * ok
        total = f.sum(1) + 1e-6
        ell = self.ell[m]
        tight = (1 - CLOSER * a.alarm[m]) * ell
        turn = (f * np.minimum(dh / tight[:, None], 4) * right).sum(1) / total
        fn = f[:, :NEAR]
        turn += align * (fn * np.sin(a.yaw[near] - a.yaw[m][:, None])).sum(1) / (fn.sum(1) + 1e-6)
        x = dh * front / (4 * ell[:, None])
        ahead = (f * np.minimum(np.maximum(x, -1), 1)).sum(1) / total
        return a.v[m] / ell * turn, np.minimum(np.maximum(ahead, -0.8), 1.2), (off[..., 1] * ok).sum(1) / (ok.sum(1) + 1e-6)

    # ------------------------------------------------------------------ in a school on its way
    def rule(self, m, mates, noise: float, align: float, v0: float):
        """(turn rate, speed factor, up) for fish of a visiting school. The noise is in the rate: on the heading it shakes them."""
        w, a = self.w, self.w.animals
        turn, ahead, dy = self._company(m, mates, align)
        t, p, u = self._press(m)
        ell = self.ell[m]
        turn += t * v0 / a.L[m] + noise * np.sqrt(v0 / ell) / math.sqrt(4 * w.dt) * w.rng.normal(size=len(m))
        return turn, 1 + 0.5 * ahead + p + 0.8 * a.alarm[m], 0.05 * dy / ell + u

    def flight(self, m, v0: float):
        """(who of m flees a hunter near by, turn rate asked, speed, pitch): straight away from its body, turned to its tail."""
        a = self.w.animals
        e = np.flatnonzero((a.state[m] == ESCAPE) & (self.close[m] < SAFE))
        k, h = m[e], self.hunter[m[e]]
        aim = self._aim(k, h)
        top = np.clip(a.v[h] / SLOWER, v0, self.dash[k])
        return (e, 10 * np.sin(np.clip(wrap(aim - a.yaw[k]), -1.5, 1.5)), top * np.clip(1.4 - self.close[k] / SAFE, 0.5, 1),
                np.clip(self.away[k, 1], -0.6, 0.6))

    def _aim(self, k, h):
        a, away = self.w.animals, self.away[k]
        off = np.arctan2(away[:, 0], -away[:, 2])
        lean = np.radians(np.where(a.v[h] > CHARGE_M_S, 45, 60))
        return off + lean * np.sign(np.sin(a.yaw[h] + math.pi - off))

    # ------------------------------------------------------------------ fright
    def start(self, k, way=None) -> None:
        """These bolt now: a C-start away from the hunter, or the ``way`` a neighbour went. Clouds and residents then hide."""
        w, a, rng = self.w, self.w.animals, self.w.rng
        way = None if way is None else np.broadcast_to(way, len(k))
        ok = (a.state[k] < ESCAPE) & a.active[k] & ~a.asleep[k] & (a.steered[k] | ~w.brain.hiding(k))
        k = k[ok]
        if not len(k):
            return
        near = self.close[k] < SAFE
        aim = np.where(near, self._aim(k, self.hunter[k]), a.yaw[k] if way is None else way[ok]) + rng.normal(0, 0.25, len(k))
        a.state[k], self.since[k], self.began[k], self.dose[k], self.nerve[k] = ESCAPE, 0.0, w.t, 0.0, rng.random(len(k))
        a.alarm[k], self.shy[k] = 1.0, 1.0
        school = a.steered[k]
        pitch = np.where(near, np.clip(self.away[k, 1], -0.6, 0.6), 0.0)
        top = self.top[k]
        hunter = a.v[self.hunter[k]] / SLOWER
        top = np.where(school, np.minimum(top, 1.3 * np.clip(np.where(near, hunter, 0), 0.5 * self.dash[k], self.dash[k])), top)
        dart = ~self.slides[k]
        if dart.any():
            a.escape(k[dart], aim[dart], pitch[dart], top[dart])
        if not school.all():
            w.brain.frightened(k[~school], self.away[k[~school]] * near[~school, None], dart[~school])

    def fright(self, k, delay, way) -> None:
        """Something unseen: these bolt, each after its own delay."""
        self.bolt_at[k], self.bolt_way[k] = self.w.t + delay, way

    def forget(self, k) -> None:
        """Newly come in."""
        a = self.w.animals
        a.state[k], a.alarm[k], self.dose[k], self.close[k], self.gap[k] = CALM, 0.0, 0.0, np.inf, np.inf
        self.w.near_d[k] = np.inf


def _stand_in(a):
    """Until animals.py has them."""
    n = a.n
    for name, v in dict(social_turn=0.0, social_pace=1.0, social_pitch=0.0, alarm=0.0, state=0).items():
        if not hasattr(a, name):
            setattr(a, name, np.full(n, v))
    if not hasattr(a, "kick"):
        a.kick = np.zeros(n)
    if not hasattr(a, "escape"):
        def escape(k, yaw, pitch, top):
            a.v[k] = np.maximum(a.v[k], top)
            a.rate[k] += np.clip(wrap(yaw - a.yaw[k]), -1.5, 1.5) / 0.15
        a.escape = escape
    if not hasattr(a, "turn_by"):
        def turn_by(k, angle):
            a.rate[k] += angle / 0.25
        a.turn_by = turn_by
