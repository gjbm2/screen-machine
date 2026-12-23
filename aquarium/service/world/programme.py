"""When things happen. Every kind has its own random clock with a long minimum gap; nothing follows a timetable.

One headline at a time and a quiet minute after it, so most of an hour is only the reef going about its day
(art-direction.md section 8).
"""
from __future__ import annotations

import logging

import numpy as np

from aquarium.service.world import EVENTS
from aquarium.service.world.streams import KINDS, Pass, plan

GAPS_MIN = {                # minutes between, shortest and longest
    "fusiliers": (4, 10), "surgeonfish": (12, 25), "trevally": (18, 45), "shark": (35, 80), "eagle_ray": (35, 80),
    "cleaning": (2.5, 7), "startle": (10, 22),
}
FIRST_MIN = {"fusiliers": (0.6, 2.0), "surgeonfish": (4, 12), "trevally": (9, 25), "shark": (12, 40), "eagle_ray": (12, 40),
             "cleaning": (0.8, 3), "startle": (6, 14)}
FULL_AT = 0.5               # by this much darkness things happen as often as at night (day.yaml, visits)
QUIET_S = 60.0
log = logging.getLogger("aquarium.world")


class Programme:
    def __init__(self, world):
        self.w, self.rng = world, world.rng
        self.next = {k: 60 * self.rng.uniform(*FIRST_MIN[k]) for k in EVENTS}
        self.quiet_from, self.at = -QUIET_S, world.t
        self.history: list[tuple[float, str]] = []

    def step(self) -> None:
        w = self.w
        dt, self.at, dark = w.t - self.at, w.t, min(1.0, w.night.level / FULL_AT)
        if dark:                                            # the clocks run faster or slower than by day
            for name in EVENTS:
                self.next[name] += dt * dark * (1 - w.night.visits[name])
        if any(not p.going(w) for p in w.passes):
            self.quiet_from = w.t
        for name in EVENTS:
            if w.t < self.next[name]:
                continue
            if name in KINDS and w.t < self.quiet_from + QUIET_S:
                self.next[name] = self.quiet_from + QUIET_S + self.rng.uniform(1, 60)
            elif not self.start(name):
                self.next[name] = w.t + self.rng.uniform(5, 30)

    def start(self, name: str) -> bool:
        """Now, if there is anyone to do it."""
        w = self.w
        done = self._visit(name) if name in KINDS else w.brain.call_client() if name == "cleaning" else self._startle()
        if done:
            self.history = [*self.history[-199:], (round(w.t, 1), name)]
            self.next[name] = w.t + 60 * self.rng.uniform(*GAPS_MIN[name])
        return done

    def _visit(self, kind: str) -> bool:
        w = self.w
        slots = w.cast.slots(KINDS[kind]["species"])
        slots = slots[~w.animals.active[slots]]
        if any(p.kind == kind for p in w.passes) or not len(slots):
            return False
        mood, chance, _ = KINDS[kind].get("pause", (None, 0, 0))
        for _ in range(12):
            stops = mood if self.rng.random() < chance else None
            route = plan(self.rng, kind, w.terrain, w.windows, float(w.animals.L[slots].max()), stops)
            if route:
                w.passes.append(Pass(w, kind, slots, route, stops))
                return True
        log.warning("no clear way through the tank for %s", kind)
        return False

    def _startle(self) -> bool:
        """Something unseen: one shoal dives into the coral, the fright running through it from one end."""
        w, a = self.w, self.w.animals
        big = [g for s, g in ((s, g) for s in ("anthias", "chromis") for g in np.unique(w.cast.group[w.cast.slots(s)]))]
        k = w.brain.groups[self.rng.choice(big)]
        k = k[a.active[k] & (self.rng.random(len(k)) < 0.9)]
        k = k[~w.night.abed[k]]
        if len(k) < 8:
            return False
        off = a.base[k] - a.base[self.rng.choice(k)]
        w.school.fright(k, np.linalg.norm(off, axis=1) / 3.5 + self.rng.uniform(0.02, 0.22, len(k)), np.arctan2(off[:, 0], -off[:, 2]))
        return True
