"""Trevally working a school of fusiliers: they circle it, a few of them charge through the middle, glide out, and go round again.

Only the hunters are told what to do here. The prey balls up because it is stalked, and the hole, the split, the fountain and the
closing up again are what the rules of school.py make of a fast body coming at it. Shape of an attack: lines of a few in file, at 1.85
times the speed that the prey flees at (Bartashevich 2024), at the middle of the school or at the fish that has strayed from it
(Demsar 2014), for a second or two, then a long glide; the next when the school is whole. They never catch one.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.protocol import heading
from aquarium.service.world.animals import wrap
from aquarium.service.world.school import ESCAPE

RUSH_M_S = 2.4                      # Caranx in a midwater attack; the prey then flees at 1.3
RUSH_S = (1.3, 1.9)
APART_S = 0.3                       # between those of one line
LAST_S = 170.0                      # whatever happens, it is over by then
STALK, RUSH, PASSING = 0.35, 1.0, 0.5       # how much the prey minds them: going round, charging, and just passing through


class Hunt:
    def __init__(self, w, hunters, prey):
        self.w, self.hunters, self.prey, rng = w, hunters, prey, w.rng
        n = w.cast.n
        self.go, self.stop, self.target = np.full(n, np.inf), np.full(n, -np.inf), np.zeros(n, int)
        self.past = np.zeros(n, bool)                       # it has gone by what it was after: straight on
        self.rounds, self.next, self.next_wave = int(rng.integers(2, 5)), np.inf, w.t
        self.ends, self.over, self.whole = w.t + LAST_S, False, None
        self.middle = self._middle(self._prey())
        w.school.menace[hunters.i] = w.school.stalk[hunters.i] = STALK
        prey.mood, prey.stay = "ball", LAST_S               # from the moment it stops
        if prey.paused:
            prey.leave(w, self.ends)

    def _prey(self):
        a, i = self.w.animals, self.prey.i
        return i[a.active[i] & a.steered[i]]

    def _middle(self, k):
        return np.median(self.w.animals.pos[k], axis=0) if len(k) else self.prey.centre.copy()

    def step(self) -> None:
        """Ten times a second: whose turn is it?"""
        w, a, S = self.w, self.w.animals, self.w.school
        h, k = self.hunters.i[a.active[self.hunters.i]], self._prey()
        if self.over:
            return
        if w.t > self.ends or len(k) < 8 or not len(h) or (self.rounds == 0 and w.t > self.next):
            return self._end()
        self.middle = self._middle(k)
        self.hunters.centre = self.middle
        rushing = (w.t >= self.go[h]) & (w.t < self.stop[h] + 0.4)
        S.menace[h] = np.where(rushing, RUSH, STALK)
        spread = np.percentile(np.linalg.norm(a.pos[k] - self.middle, axis=1), 80)
        if not (self.hunters.paused and self.prey.paused):
            self.whole = spread
            return
        if np.isinf(self.next):                             # here: once or twice round, first
            self.next = w.t + w.rng.uniform(5, 10)
        self._waves(h, k)
        if self.rounds and w.t > self.next and (spread < 1.35 * self.whole or w.t > self.next + 12):
            self._charge(h, k)

    def _waves(self, h, k) -> None:
        """Every three or four seconds the one nearest to a hunter shies, and it runs through the school (as sulphur mollies do)."""
        w, a = self.w, self.w.animals
        if w.t < self.next_wave:
            return
        self.next_wave = w.t + w.rng.uniform(2.6, 4.5)
        d = np.linalg.norm(a.pos[k][:, None] - a.pos[h], axis=-1).min(1)
        first = np.argmin(d)
        if d[first] < 3 and a.state[k[first]] < ESCAPE:
            w.school.wave(k[first:first + 1])

    def _charge(self, h, k) -> None:
        w, a, rng = self.w, self.w.animals, self.w.rng
        to = self.middle - a.pos[h]
        d = np.linalg.norm(to, axis=1)
        off = np.abs(wrap(np.arctan2(to[:, 0], -to[:, 2]) - a.yaw[h]))
        ready = np.flatnonzero((d > 1.4) & (d < 4.0) & (off < 1.9))
        ready = ready[w.terrain.clear(self.middle, a.pos[h[ready]], 0.25)] if len(ready) else ready
        if not len(ready):
            return
        lead = ready[np.argmin(off[ready] + 0.2 * d[ready])]
        line = ready[np.argsort(np.linalg.norm(a.pos[h[ready]] - a.pos[h[lead]], axis=1))][: rng.integers(2, 6)]
        if rng.random() < 0.4:                              # the one that has strayed
            target = k[np.argmax(np.where(np.isfinite(w.near_d[k, 0]), w.near_d[k, 0], 0))]
        else:
            target = k[np.argmin(np.linalg.norm(a.pos[k] - self.middle, axis=1))]
        i = h[line]
        self.go[i] = w.t + APART_S * np.arange(len(i)) * rng.uniform(0.7, 1.4)
        self.stop[i] = self.go[i] + rng.uniform(*RUSH_S, len(i)) + d[line] / RUSH_M_S * 0.4
        self.target[i], self.past[i] = target, False
        self.rounds -= 1
        self.next = float(self.stop[i].max()) + rng.uniform(13, 22)

    def drive(self, i, p, yaw, rate, pitch, pace) -> None:
        """Those that charge now steer for their fish, whatever the company does; once past it, straight on and out."""
        w, a = self.w, self.w.animals
        on = np.flatnonzero((w.t >= self.go[i]) & (w.t < self.stop[i]))
        if not len(on):
            return
        k, j = i[on], self.target[i[on]]
        to = a.pos[j] + 0.2 * a.v[j][:, None] * heading(a.yaw[j], a.pitch[j]) - p[on]
        flat = np.hypot(to[:, 0], to[:, 2])
        err = wrap(np.arctan2(to[:, 0], -to[:, 2]) - yaw[on])
        self.past[k] |= (np.abs(err) > 1.3) & (flat < 1.0)
        straight = self.past[k]
        rate[on] = np.where(straight, 0.0, 6 * np.sin(np.clip(err, -1.5, 1.5)))
        pitch[on] = np.where(straight, 0.0, np.clip(np.arctan2(to[:, 1], flat + 0.3), -0.45, 0.45))
        pace[on] = RUSH_M_S

    def _end(self) -> None:
        """The hunters lose interest; the school opens out, feeds a little, and goes on its way."""
        w, rng = self.w, self.w.rng
        self.over = True
        w.school.menace[self.hunters.i], w.school.stalk[self.hunters.i] = PASSING, 0.0
        self.hunters.leave(w, w.t + rng.uniform(0, 3))
        self.prey.mood = "feed"
        self.prey.leave(w, w.t + rng.uniform(10, 25))
