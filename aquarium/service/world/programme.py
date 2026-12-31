"""When things happen. Every kind has its own random clock; nothing follows a timetable.

Fusiliers belong to the reef's edge and stream along it all day, in hundreds (the owner, 24 Dec: large schools are what he wants to see).
They neither wait for other visitors nor keep them away. Those are rare, come one at a time, and leave a quiet minute after them.
"""
from __future__ import annotations

import logging
import math

import numpy as np

from aquarium.service.world import EVENTS
from aquarium.service.world.shoal import Shoal
from aquarium.service.world.streams import KINDS, Pass, planning

GAPS_MIN = {                # minutes between, shortest and longest; big_school and near_school have none of their own: they are there to be asked for
    "fusiliers": (1.5, 3.5), "surgeonfish": (12, 25), "trevally": (18, 45), "shark": (35, 80), "eagle_ray": (35, 80),
    "cleaning": (2.5, 7), "startle": (10, 22), "boat": (90, 240),
}
FIRST_MIN = {"fusiliers": (0.1, 0.4), "surgeonfish": (4, 12), "trevally": (9, 25), "shark": (12, 40), "eagle_ray": (12, 40),
             "cleaning": (0.8, 3), "startle": (6, 14), "boat": (30, 120)}
SIZES = {"fusiliers": (250, 1000), "drift": (60, 220), "trevally": (16, 80)}   # fewest and most: as many of 250 to 500 as of 500 to 1,000
DRIFT_SHARE = 0.35          # of the schools' visits, how many are a smaller one that feeds in the open water close behind the glass
RIVER, FAR, FAR_SHARE = 120, 200, 0.35                      # fish from which they come as a river; as a far school, and how often
FULL_AT = 0.5               # by this much darkness things happen as often as at night (day.yaml, visits)
QUIET_S = 60.0
ALWAYS_ABOUT = "fusiliers", "river", "far school", "drift"            # these and the others take no notice of each other's clocks
log = logging.getLogger("aquarium.world")


class Ways:
    """A way through the tank for every kind of visitor, worked out beforehand and a little at a time: the first drawn that there is
    room for."""
    DRAWS = 16

    def __init__(self, w, clocks: dict):
        self.w, self.clocks, self.rng = w, clocks, np.random.default_rng(w.rng.integers(2**32))
        self.ready: dict[str, tuple] = {}                   # kind -> (route, mood)
        self.none: dict[str, tuple] = {}                    # kind -> (how often no way was found, running; why)
        self.key, self.work = None, None

    def job(self, kind: str) -> tuple:
        mood, chance, _ = KINDS[kind].get("pause", (None, 0, 0))
        return kind, mood if self.rng.random() < chance else None

    def step(self) -> None:
        """One small piece of the work."""
        if self.work is None:
            wanted = sorted((k for k in KINDS if k not in self.ready), key=lambda k: (self.none.get(k, (0,))[0], self.clocks.get(k, 0)))
            if not wanted:
                return
            self.key = wanted[0]
            self.work = self._find(self.job(self.key), self.DRAWS)
        try:
            next(self.work)
        except StopIteration as done:
            self.work = None
            self._done(self.key, done.value)

    def _done(self, key: str, found) -> None:
        if not isinstance(found, str):
            self.ready[key] = found
            self.none.pop(key, None)
            return
        times = self.none.get(key, (0,))[0] + 1             # the others go first, then it is tried again
        self.none[key] = times, found
        if times == 1:
            log.warning("no clear way through the tank for %s: %s", key, found)

    def _find(self, job, draws: int):
        w, (kind, mood) = self.w, job
        size, why = float(w.animals.L[w.cast.slots(KINDS[kind]["species"])].max()), "rock"
        for _ in range(draws):
            route = yield from planning(self.rng, kind, w.terrain, w.windows, size, mood)
            if not isinstance(route, str):
                return route, mood
            why = route
            yield
        return why

    def take(self, key: str, wait: bool):
        """The one that is ready, or None. By hand (not ``wait``), at once."""
        if key not in self.ready:
            if wait:
                return None
            work = self._find(self.job(key), 6)
            while True:
                try:
                    next(work)
                except StopIteration as done:
                    self._done(key, done.value)
                    break
        if self.key == key:
            self.work = None
        return self.ready.pop(key, None)

    def missing(self) -> dict:
        """The kinds that have had no way three times running, and why."""
        return {k: {"tries": n, "why": why} for k, (n, why) in self.none.items() if n >= 3}


class Programme:
    def __init__(self, world):
        self.w, self.rng = world, world.rng
        self.next = {k: 60 * self.rng.uniform(*FIRST_MIN[k]) for k in GAPS_MIN if k != "boat" or world.boat.there}      # no boat: no dice for it
        self.quiet_from, self.at = -QUIET_S, world.t
        self.history: list[tuple[float, str]] = []
        self.ways = Ways(world, self.next)

    def step(self) -> None:
        w = self.w
        dt, self.at, dark = w.t - self.at, w.t, min(1.0, w.night.level / FULL_AT)
        if dark:                                            # the clocks run faster or slower than by day
            for name in self.next:
                self.next[name] += dt * dark * (1 - w.night.visits[name])
        if any(not p.going(w) for p in w.passes if p.kind not in ALWAYS_ABOUT) or w.boat.headline:
            self.quiet_from = w.t
        for name in self.next:
            if w.t < self.next[name]:
                continue
            if (name in KINDS and name not in ALWAYS_ABOUT or name == "boat") and w.t < self.quiet_from + QUIET_S:
                self.next[name] = self.quiet_from + QUIET_S + self.rng.uniform(1, 60)
            elif not self.start(name):
                self.next[name] = w.t + self.rng.uniform(5, 30)

    def start(self, name: str, by_hand: bool = False) -> bool:
        """Now, if there is anyone to do it. By hand, without waiting for a way that is still being worked out."""
        if name == "cleaning":
            done = self.w.brain.call_client()
        elif name == "startle":
            done = self._startle()
        elif name == "boat":
            done = self.w.boat.call(self.w)
        else:
            kind = "drift" if name == "near_school" or name == "fusiliers" and self.rng.random() < DRIFT_SHARE else name
            count = SIZES["fusiliers"][1] if name == "big_school" else self._size(kind)
            done = self._visit(self._as(kind, count), count, wait=not by_hand)
        if done:
            self.history = [*self.history[-199:], (round(self.w.t, 1), name)]
            if name in GAPS_MIN:
                self.next[name] = self.w.t + 60 * self.rng.uniform(*GAPS_MIN[name])
        return bool(done)

    def _size(self, name: str) -> int | None:
        return round(math.exp(self.rng.uniform(*np.log(SIZES[name])))) if name in SIZES else None

    def _as(self, name: str, count: int | None) -> str:
        """The way in which so many come."""
        if name == "big_school":
            return "river"
        if name != "fusiliers" or count <= RIVER:
            return name
        return "far school" if count > FAR and self.rng.random() < FAR_SHARE else "river"

    def _visit(self, kind: str, count: int | None = None, wait: bool = False):
        w, species = self.w, KINDS[kind]["species"]
        slots = w.cast.slots(species)
        slots = slots[~w.animals.active[slots]]
        if any(p.k["species"] == species for p in w.passes) or not len(slots):
            return None
        found = self.ways.take(kind, wait)
        if not found:
            return None
        w.passes.append((Shoal if KINDS[kind].get("big") else Pass)(w, kind, slots, *found, count=count))
        return w.passes[-1]

    def _startle(self) -> bool:
        """Something unseen: one shoal dives into the coral, the fright running through it from one end."""
        w, a = self.w, self.w.animals
        big = [g for s, g in ((s, g) for s in ("anthias", "chromis") for g in np.unique(w.cast.group[w.cast.slots(s)]))
               if not w.features.owns(g)]                   # those with a coral of their own go in for what can be seen
        k = w.brain.groups[self.rng.choice(big)]
        k = k[a.active[k] & (self.rng.random(len(k)) < 0.9)]
        k = k[~w.night.abed[k]]
        if len(k) < 8:
            return False
        off = a.base[k] - a.base[self.rng.choice(k)]
        w.school.fright(k, np.linalg.norm(off, axis=1) / 3.5 + self.rng.uniform(0.02, 0.22, len(k)), np.arctan2(off[:, 0], -off[:, 2]))
        return True
