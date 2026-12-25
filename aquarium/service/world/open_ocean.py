"""The open ocean: a very large school of sardines and a few sharks in water without a floor, on aquarium/service/world/base.py.

The school (open_ocean_school.py) and the sharks (aquarium/tools/open_ocean_sharks.py) each live by their own rules; here they only meet: the fish see
the sharks as bodies, the sharks see where the fish are. Behind each window's glass a cabin stands in the water (`cabins`): a thing to swim
round, near by as likely as not. Nothing here knows what is seen from it, what the school's shape is or when anything happens.
Numbers: aquarium/scene/open-ocean.json. What a fish's record means: aquarium/handover/platform/open-ocean-draw.md.
"""
from __future__ import annotations

import numpy as np

from aquarium.service.world import base, flow
from aquarium.service.world.open_ocean_school import School
from aquarium.tools.open_ocean_fish import overhead
from aquarium.tools.open_ocean_sharks import Sharks

VIEW = "open-ocean"
EVENTS = base.events(VIEW)
SHADE = 24                                      # ticks between two looks at how much light the fish above keep off each one


CABIN = 1.2                                     # m from a window's glass to the back of the cabin that somebody looks out of: the eye is in it


def cabins(views) -> np.ndarray:
    """(m, 8), a cabin behind each window's glass (open_ocean_school._off): they stand in this water, and whatever lives there swims round them."""
    rows = set()
    for v in views or ():
        ll, lr, ul = (np.array(v[k], float) for k in ("ll", "lr", "ul"))
        right, up, mid = lr - ll, ul - ll, (lr + ul) / 2
        wide, tall = np.linalg.norm(right), np.linalg.norm(up)
        c, s = right[0] / wide, -right[2] / wide
        mid = mid + np.array([s, 0, c]) * CABIN / 2
        rows.add(tuple(round(float(x), 4) for x in (*mid, c, s, wide / 2, tall / 2, CABIN / 2)))
    return np.array(sorted(rows)).reshape(-1, 8)


class Cast(base.Cast):
    view = VIEW


class World(base.World):
    Cast = Cast

    def build(self):
        fish, w = self.cast.slots("sardine"), self.scene["water"]
        self.water = flow.Flow(w, self.seed)
        self.cabins = cabins(self.views)
        self.school = School({**self.scene["school"], "count": fish.stop - fish.start}, np.random.default_rng([self.seed, 7]), surface=w["surface"],
                             lengths=self.cast.length[fish], cabins=self.cabins)
        s = self.cast.slots("shark")
        self.sharks = Sharks(s.stop - s.start, np.random.default_rng([self.seed, 8]), surface=w["surface"], water=self.school.row["water"],
                             seed=self.seed, cabins=self.cabins, **self.scene.get("sharks", {}))
        self.sizes = self.school.L * self.scene["school"].get("drawn", 1) ** .5     # the light that a fish keeps off goes with its size squared; `drawn`: how many Unreal draws for each
        self.shade = overhead(self.school.p, self.sizes).astype(np.float32)
        self.shaded = self.shade.copy()
        self.about = self.school.middle[None]
        self._met = self._rushes = self._bumped = 0

    def live(self):
        self.sharks.step(self.dt, self.school, self.water.at_time(self.t))
        self.school.step(self.dt, self.sharks.hunters(), self.water.velocity(self.about, self.t)[0])
        if self.tick % SHADE == 0:
            self.shade = overhead(self.school.p, self.sizes).astype(np.float32)
            self.about = self.school.middle[None]                                  # where the water that carries them is asked for
        if self.tick % 4 == 0:
            self.shaded += (self.shade - self.shaded) * .16
        self.touch("shark", self.school.touched - self._met)                       # fish times ticks that a shark's skin has met
        self._met = self.school.touched
        now = self.sharks.touched + self.school.met
        self.touch("cabin", now - self._bumped)                       # animals times ticks that their skin was against a cabin's
        self._bumped = now
        rushes = sum(a.rushes for a in self.sharks.all)
        if rushes > self._rushes:
            who = next(k for k, a in enumerate(self.sharks.all) if a.rush and a.hunger > .9)
            self.note("shark_rush", self.cast.slots("shark").start + who)
        self._rushes = rushes

    def write(self, records):
        self.school.write(records["sardine"], self.shaded)
        if self.sharks.all:
            r = [a.record() for a in self.sharks.all]
            base.write_bodies(records["shark"], np.array([a.pos for a in self.sharks.all]), np.array([a.A for a in self.sharks.all]),
                              **{k: np.array([q[k] for q in r]) for k in ("phase", "amp", "bend")})

    def surge(self):
        return self.water.params(self.t, self.sent_at)

    def ask(self, species, what):
        """An animal is put in mind of it, no more: a shark is hungry now; one fish shies."""
        if species == "shark":
            calm = [a for a in self.sharks.all if not a.rush]
            if calm:
                a = max(calm, key=lambda a: a.hunger)
                a.hunger = max(a.hunger, 1.05)
            return bool(calm)
        self.school.startle(int(self.rng.integers(self.school.n)), .9)
        return True

    def doing(self):
        first = self.cast.slots("shark").start
        return {first + k: "rush" if a.rush else "hungry" for k, a in enumerate(self.sharks.all) if a.keen}

    def stats(self):
        r = self.school.report()
        return {"school": {k: r[k] for k in ("order", "turning", "nearest", "lit", "fear", "middle", "size", "farthest", "ms")}}


def _school_there(world, seen, tally):
    """For the counter: is the school itself in the picture, not a straggler: a tenth of its fish and more."""
    n = world.school.n
    here = {s: int((ids < n).sum()) > .1 * n for s, ids in seen.items()}
    for s, yes in here.items():
        tally["the school in " + s.removesuffix("-screen")] += yes
    tally["the school in no TV"] += not any(here.values())


SEEN = {"also": _school_there}
