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

from aquarium.service.world import company
from aquarium.service.world.animals import wrap
from aquarium.service.world.company import ALERT, CALM, ESCAPE, REST  # noqa: F401

NEAR, WITH, FAR = 12, 7, 4          # neighbours known; those a fish swims with; and mates further off, which keep it from splitting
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
        self.back_at = np.full(n, np.inf)
        self.shy = np.zeros(n)                              # after a fright a cloud keeps low for a minute
        self.shelter = np.zeros((n, 3))
        self.due = np.zeros(n, bool)                        # who decides on this tick
        self.sits = cast.column("controller") == "perch"     # flown, but the others keep off them as off anybody
        self.members = [np.flatnonzero(cast.group == g) for g in range(cast.group.max() + 1)]

    # ------------------------------------------------------------------ every tick
    def step(self) -> None:
        w, a, dt = self.w, self.w.animals, self.w.dt
        k = np.flatnonzero(self.bolt_at <= w.t)
        if len(k):
            self.bolt_at[k] = np.inf
            self.start(k, self.bolt_way[k])
        company.settle(dt, w.tick, SAFE, REST_S, a.active, a.flown, a.asleep, a.steered, a.alarm, self.dose, self.shy, self.since,
                       a.state, self.close, self.due)       # those of a big school have their own (shoal.py)
        live, m = np.flatnonzero(a.active & (~a.flown | self.sits)), np.flatnonzero(self.due)
        if len(live) <= NEAR or not len(m):
            return
        company.nearest(m, live[np.argsort(a.pos[live, 0])], a.pos, w.near, w.near_d)
        self._look_out(m)
        self._overhead(m)
        self._copy(m)
        self._space(m[~a.steered[m]])

    def _look_out(self, m) -> None:
        """How near the nearest hunter is, for each of m, and whether that is near enough."""
        w, a = self.w, self.w.animals
        h = np.flatnonzero(a.active & (self.menace > 0))
        if not len(h):
            self.close[m] = self.gap[m] = np.inf
            return
        bolt = np.empty(len(m), bool)
        company.look_out(m, h, a.pos, a.yaw, a.pitch, a.L, self.react, self.menace, self.mild, FAR_OFF, a.alarm,
                         self.hunter, self.close, self.gap, self.away, bolt)
        self.start(m[bolt])

    def _overhead(self, m) -> None:
        """A boat above: those near enough for its size, or later its noise, are uneasy; the nearest bolt, away from it and down."""
        boat = self.w.boat
        if not boat.loud:
            return
        a = self.w.animals
        gap = boat.off(a.pos[m])
        near = np.sqrt((gap ** 2).sum(1)) / np.maximum(self.react[m] * boat.loud, 1e-6)
        a.alarm[m] = np.maximum(a.alarm[m], np.where(near < FAR_OFF, 0.8 * boat.loud * np.exp(-near), 0))
        k = near < 1
        self.start(m[k], np.arctan2(gap[k, 0], -gap[k, 2]))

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
        self._round_the_moray(m, turn, pace, up)
        turn, pace, up = turn * a.v[m] / a.L[m], 1 + pace, 0.35 * up
        k = np.flatnonzero((a.alarm[m] > 0.15) & (self.ell[m] > 0))
        if len(k):
            t, ahead, dy = self._company(m[k], None, 0.0)
            turn[k] += t
            pace[k] += 0.5 * ahead + 0.8 * a.alarm[m[k]]
        a.social_turn[m], a.social_pace[m], a.social_pitch[m] = turn, pace, up

    def _press(self, m):
        """Personal space, from the nearest one only: turn off it, brake or push on, up or down. In units of v / L."""
        w, a, out = self.w, self.w.animals, np.empty((3, len(m)))
        company.press(m, w.near[m, 0], w.near_d[m, 0], w.cast.group, a.pos, a.yaw, a.alarm, self.sep, a.L, w.brain.client, *out)
        return out

    def _round_the_moray(self, m, turn, pace, up) -> None:
        """Nobody swims into the moray: off its head and neck, out into the water it looks at, slower while it is ahead. Adds to all three."""
        mo, a = getattr(self.w, "moray", None), self.w.animals
        if mo is None or not mo.n or mo.gone:
            return
        o = mo.head - a.pos[m]
        q = np.flatnonzero((o * o).sum(1) < (0.35 + 1.5 * a.L[m]) ** 2)
        if not len(q):
            return
        m, o = m[q], o[q]
        L, yaw = a.L[m], a.yaw[m]
        ahead = o[:, 0] * np.sin(yaw) - o[:, 2] * np.cos(yaw)
        side = o[:, 0] * np.cos(yaw) + o[:, 2] * np.sin(yaw)                     # to its right
        beyond = ahead - np.clip(ahead, -0.45 * L, 0.45 * L + np.minimum(1.2 * a.v[m], 0.3 + L))        # the body, and where it is about to be
        p = 1 - np.sqrt(beyond ** 2 + side ** 2 + o[:, 1] ** 2) / (0.10 + 0.35 * L)
        k = p > 0
        q, p, L, yaw, ahead, side, dy = q[k], p[k], L[k], yaw[k], ahead[k], side[k], o[k, 1]
        f = mo.facing
        away = f[0] * np.cos(yaw) + f[2] * np.sin(yaw) - 6 * side                # the way out, unless it is by on the other side already
        turn[q] += 3 * p * np.sign(away) * np.where(ahead > -0.2 * L, 1.0, 0.0)
        pace[q] -= 0.5 * p * (ahead > 0.3 * L)
        up[q] += np.where(dy > 0.05, -1.0, 1.0) * p

    def _company(self, m, mates, align):
        """(turn rate, how far ahead the others are, how far above) of fish m's own kind. ``mates``: the whole group, for the
        ones further off; without, the group as cast."""
        w, a, cast = self.w, self.w.animals, self.w.cast
        if mates is None:
            far = np.empty((len(m), FAR), int)
            for g in np.unique(cast.group[m]):
                k = cast.group[m] == g
                far[k] = w.rng.choice(self.members[g], (int(k.sum()), FAR))
        else:
            far = mates[w.rng.integers(len(mates), size=(len(m), FAR))]
        out = np.empty((3, len(m)))
        company.company(m, w.near[m], far, (far != m[:, None]) & a.active[far], WITH, align, cast.group, a.pos, a.yaw, a.v,
                        a.alarm, self.ell, *out)
        return out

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
