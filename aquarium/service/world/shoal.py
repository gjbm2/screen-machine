"""A big school: hundreds or thousands of fish that come through as one river, or hang in the open and go round and round.

They are animals of the world like the rest (rows of ``Animals``, marked ``flown``), but what moves them is shoal_core.py: no fish here has
a brain of its own. The school's volume follows from how many they are and the room that each one wants; its way through the tank is a
Route like any visitor's. They come in at one end as the river does, so many a second, and leave as each is out of sight.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world import shoal_core as core
from aquarium.service.world.streams import KINDS, STEP, Route

APART = 1.25                # body lengths to the nearest, at ease: anchovies at sea 1.2 +- 0.3 (Graves 1977)
CLOSE = 0.70                # and in fear (Sosna 2019; bait balls)
PER_FISH = 1.35             # room for one, in cubes of that
SPACING = 1.52              # what the core calls spacing, for the nearest to end up at 1
FLAT, LONG = 0.50, 9.0      # height and length of a river over its half width
GATE = 2.6                  # metres of the way before the picture begins
THINK_S = 1 / 15
FLEE_M = 2.3                # from a shark's body
BOXES = 60000


def girth(n: int, apart_m: float, high: float = 0.85) -> tuple[float, float, float]:
    """(half width, half height, length) of a river of n fish. With no more than ``high`` of water above and below its middle it is
    wider instead, up to half as wide again, and longer for the rest."""
    room = n * PER_FISH * apart_m ** 3
    a = (room / (math.pi * FLAT * LONG * 0.8)) ** (1 / 3)
    b = min(FLAT * a, high)
    a *= min(FLAT * a / b, 1.5)
    return a, b, room / (math.pi * a * b * 0.8)


class Shoal:
    """One visit of a big school. What Pass has and the programme asks for, this has too."""

    def __init__(self, w, kind: str, slots: np.ndarray, route: Route, mood: str | None = None, count: int | None = None):
        rng, a, spec = w.rng, w.animals, w.cast.by_name[KINDS[kind]["species"]]
        self.w, self.kind, self.k, self.route, self.mood = w, kind, KINDS[kind], route, mood
        self.i = np.sort(rng.permutation(slots)[: min(count or len(slots), len(slots))])
        n = self.n = len(self.i)
        self.L = a.L[self.i].copy()
        self.size = float(np.median(self.L))
        self.apart = APART * self.size
        self.pace = spec["cruise"] * self.size * rng.uniform(0.92, 1.12) * self.k.get("pace", 1.0)
        self.quick = float(a.f_high[self.i].min())
        self.y_most, self.z_most = min(float(a.y_most[self.i].min()), w.terrain.surface_y - 0.3), float(a.z_most[self.i].min())
        self.tube = np.array(girth(n, self.apart, route.room * min(max(self.y_most - float(np.median(route.p[:, 1])), 0.3), 0.85)))
        # how thick it is along its length: a full front that comes to a ragged point, bulges and thin places, a trailing tail
        m = 48
        x = np.linspace(0, 1, m)
        lumps = sum(rng.uniform(0.10, 0.22) * np.sin(2 * math.pi * (f * x + rng.random())) for f in (1.3, 2.4, 4.1))
        self.bulge = np.clip((0.95 + lumps) * np.minimum(1, 0.35 + 6 * x) * np.minimum(1, 0.25 + 2.2 * (1 - x)), 0.22, 1.35)
        cut = np.cumsum(self.bulge ** 2)
        self.behind = np.sort(np.interp(rng.random(n) * cut[-1], np.r_[0, cut], np.linspace(0, 1, m + 1))) * self.tube[2]
        self.p, self.h, self.want = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3))
        self.v, self.want_v = np.full(n, self.pace), np.full(n, self.pace)
        self.own = np.clip(rng.normal(1, 0.08, n), 0.8, 1.2) * self.pace
        self.seed, self.phase = rng.uniform(0, 2 * math.pi, n), rng.random(n)
        self.s, self.round = np.zeros(n), np.zeros(n, bool)
        self.alarm, self.wait, self.rest, self.roll, self.beat = (np.zeros(n) for _ in range(5))
        self.rest[:] = 9.0
        self.side, self.room = rng.choice([-1.0, 1.0], n), np.zeros(n)
        self.start, self.order, self.key = np.zeros(BOXES, np.int64), np.zeros(n, np.int64), np.zeros(n, np.int64)
        self.head, self.come, self.live = 0.4, 0, np.zeros(0, np.int64)
        # the stop on the way: a drum about its place
        self.centre = route.at(np.array([route.stop]))[0][0] if route.stop is not None else None
        self.paused, self.leave_at = False, None
        self.stay = rng.uniform(*self.k["pause"][2]) if mood else 0.0
        self.drum = self._drum(rng.choice([-1.0, 1.0]))
        self.next_wave = w.t + 6
        self.due = w.t + self.stay + 1.6 * (route.length + self.tube[2]) / self.pace

    def _drum(self, way: float) -> np.ndarray:
        """Middle, radius, half width, half height, way round. Wider than it is high; the room it takes is theirs."""
        room = self.n * PER_FISH * self.apart ** 3
        r = (room / (2 * math.pi ** 2 * 1.9 * 0.65)) ** (1 / 3)
        high = min(0.65 * r, 0.8)
        return np.r_[self.centre if self.centre is not None else np.zeros(3), 1.9 * r, r * min(1.5, 0.65 * r / high), high, way]

    # ------------------------------------------------------------------ what the programme asks of a visit
    def going(self, w) -> bool:
        return self.come == self.n and len(self.live) <= 0.08 * self.n

    def leave(self, w, at: float) -> None:
        self.leave_at = at
        self.due = max(self.due, at + 1.6 * (self.route.length - (self.route.stop or 0) + self.tube[2]) / self.pace)

    def rejoin(self, w, i) -> None:
        pass

    def wave(self, near=None, strength: float = 0.42) -> None:
        """Somebody shies, for no cause that can be seen, and it runs from fish to fish: 0.42 lights up a few metres, 1 all of them."""
        if len(self.live):
            p = self.p[self.live]
            j = self.live[np.argmin(((p - near) ** 2).sum(1))] if near is not None else self.w.rng.choice(self.live)
            if self.alarm[j] == 0:
                self.alarm[j], self.rest[j] = strength, 0.0

    def steer(self, w) -> bool:
        """Called every other tick: who comes in, who has gone. False when the last has."""
        self._enter()
        a, live = w.animals, self.live
        if len(live):
            gone = live[(self.s[live] > self.route.length - 0.3) & ~self.round[live]] if w.t < self.due else live
            gone = gone[~w.windows.sees(self.p[gone], 0.6 * self.L[gone])]
            if len(gone):
                a.active[self.i[gone]] = a.flown[self.i[gone]] = False
                self.live = np.setdiff1d(live, gone)
        if self.mood:
            self._stop()
        if w.t > self.next_wave:                            # now and then a shiver of light with no visible cause
            self.wave(strength=float(w.rng.choice([0.40, 0.50, 0.62], p=[0.6, 0.3, 0.1])))
            self.next_wave = w.t + w.rng.gamma(2.0, 4.5)
        return self.come < self.n or len(self.live) > 0

    def _enter(self) -> None:
        w, rng = self.w, self.w.rng
        m = int(np.searchsorted(self.behind, self.head - 0.35))
        if m <= self.come:
            return
        k = np.arange(self.come, m)
        self.come = m
        self.s[k] = 0.35 + rng.uniform(-0.05, 0.05, len(k))
        c, t, side = self.route.at(self.s[k])
        x = np.clip(self.behind[k] / self.tube[2], 0, 0.999)
        g = self.bulge[(x * len(self.bulge)).astype(int)]
        r, b = np.sqrt(rng.random(len(k))) * 0.9 * g, rng.uniform(0, 2 * math.pi, len(k))
        lat, up = r * np.cos(b) * self.tube[0], r * np.sin(b) * self.tube[1]
        p = c + np.c_[side[:, 0] * lat, up, side[:, 1] * lat]
        p[:, 1], p[:, 2] = np.minimum(p[:, 1], self.y_most), np.minimum(p[:, 2], self.z_most)
        tight = w.terrain.distance(p) < 0.05 + 0.6 * self.L[k]
        p[tight] = w.terrain.to_height(p[tight], 0.05 + 0.6 * self.L[k[tight]], 8)
        shown = w.windows.sees(p, 0.6 * self.L[k])          # a bulge that would show: on the line itself, which does not
        p[shown] = c[shown]
        self.p[k], self.h[k], self.want[k] = p, t, t
        self.room[k] = 0.0
        w.animals.place(self.i[k], p, np.arctan2(t[:, 0], -t[:, 2]), self.pace)
        w.animals.steered[self.i[k]] = w.animals.flown[self.i[k]] = True
        w.school.forget(self.i[k])
        self.live = np.r_[self.live, k]

    def _stop(self) -> None:
        """Each that gets there goes round; when it is time, each that comes by the way out takes it."""
        w, live = self.w, self.live
        if not len(live):
            return
        if self.leave_at is None and self.round[live].mean() > 0.6:
            self.paused = True
            self.leave(w, w.t + self.stay)
        off = np.hypot(*(self.p[live] - self.centre)[:, [0, 2]].T)
        if self.leave_at is None or w.t < self.leave_at:
            self.round[live[(self.s[live] > self.route.stop - self.drum[3]) & (off < self.drum[3] + self.drum[4])]] = True
            # its middle wanders a little, all the time
            self.drum[0] = self.centre[0] + 0.35 * math.sin(0.05 * w.t)
            self.drum[2] = self.centre[2] + 0.35 * math.sin(0.037 * w.t + 1)
        elif self.round[live].any():
            self.paused = False
            k = live[self.round[live]]
            _, out, _ = self.route.at(np.full(1, self.route.stop + self.drum[3]))
            to = self.p[k] - self.drum[:3]
            ahead = (self.h[k] * out).sum(1) > 0.75
            out_side = (to * out).sum(1) > 0
            free = k[(ahead & out_side) | (w.t > self.leave_at + 40)]
            self.round[free], self.s[free] = False, self.route.stop
            self.head = max(float(self.s[live].max()), self.head)

    # ------------------------------------------------------------------ every tick, after the other animals have moved
    def step(self) -> None:
        w, a, T, live = self.w, self.w.animals, self.w.terrain, self.live
        dt = w.dt
        self.head += self.pace * dt
        if not len(live):
            return
        threat = self._threats()
        fear = 0.35 if core.closest(live, self.p, threat) < 3.0 else 0.0                  # they draw in a little when something is about
        spacing = SPACING * self.size * (APART + (CLOSE - APART) * fear)
        cell = core.REACH * spacing
        every = 4 if len(live) <= 1500 else 6
        lo, dim, wide = core.grid(live, self.p, cell, self.start, self.order, self.key)
        core.think(live, w.tick % every, every, every * dt, w.t, self.p, self.h, self.v, self.want, self.want_v, self.own, self.seed,
                   self.s, self.round, self.alarm, self.rest, self.side, self.room, self.L, spacing, self.route.p, self.route.t, STEP,
                   self.route.length, self.head, self.tube, self.tube[2], self.drum, threat, self.bulge, T.arrays, self.z_most, self.y_most, self.start, self.order, lo, dim, wide, cell)
        core.move(live, self.i, dt, self.p, self.h, self.v, self.want, self.want_v, self.seed, self.alarm, self.wait, self.side, self.rest,
                  self.roll, self.beat, self.phase, self.room, 4.0, self.quick, self.L, T.arrays,
                  self.z_most, self.y_most, a.pos, a.base, a.yaw, a.pitch, a.roll, a.v, a.phase, a.amp, a.bend, a.pect, a.pamp, a.bends.K)

    def _threats(self) -> np.ndarray:
        w, a = self.w, self.w.animals
        h = np.flatnonzero(a.active & (w.school.menace > 0) & ~a.flown)
        near = [j for j in h if w.school.menace[j] >= 0.3 and a.L[j] > 2 * self.size]
        if not near:
            return w.boat.threat()
        near = np.array(near)
        c = np.cos(a.pitch[near])
        nose = np.c_[np.sin(a.yaw[near]) * c, np.sin(a.pitch[near]), -np.cos(a.yaw[near]) * c]
        much = np.clip(w.school.menace[near], 0.3, 1)
        return np.r_[w.boat.threat(), np.c_[a.pos[near], nose, 0.45 * a.L[near], FLEE_M * np.sqrt(much) * np.clip(a.L[near] / 1.45, 0.5, 1) ** 0.5,
                                             np.clip(a.v[near] - 0.6, 0, 1.5)]]


def warm(w) -> None:
    """Compile the loops now, or have them read from the cache: not while the first big school waits to come in."""
    a, n = w.animals, 2
    one, three, whole = (lambda: np.zeros(n)), (lambda: np.zeros((n, 3))), (lambda: np.arange(n))
    p, h, want, way = three() + [[0, 1, -5], [0.3, 1, -5]], three() + [0, 0, -1], three() + [0, 0, -1], np.zeros((8, 3)) + [0, 0, -1]
    start, order, key, v, room, L = np.zeros(BOXES, np.int64), whole(), whole(), one() + 0.5, one(), one() + 0.25
    lo, dim, wide = core.grid(whole(), p, 0.5, start, order, key)
    core.closest(whole(), p, np.zeros((0, 9)))
    core.think(whole(), 0, 4, 4 * w.dt, 0.0, p, h, v, want, one() + 0.5, one() + 0.5, one(), one(), np.zeros(n, bool), one(), one(), one() + 1, room, L,
               0.3, way * np.arange(8)[:, None], way, STEP, 0.7, 0.4, np.ones(3), 1.0, np.ones(7), np.zeros((0, 9)), np.ones(4), w.terrain.arrays, -0.5, 2.0,
               start, order, lo, dim, wide, 0.5)
    pose = [getattr(a, k)[:n].copy() for k in ("pos", "base", "yaw", "pitch", "roll", "v", "phase", "amp", "bend", "pect", "pamp")]
    core.move(whole(), whole(), w.dt, p, h, v, want, one() + 0.5, one(), one(), one(), one() + 1, one(), one(), one(), one(), room, 4.0, 6.0, L,
              w.terrain.arrays, -0.5, 2.0, *pose, a.bends.K[:n].copy())
