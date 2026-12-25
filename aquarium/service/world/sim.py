"""The world: sixty fixed steps a second, no clock and no GPU. The same seed gives the same hour.

    world = World(scene_dir, seed);  world.step();  message = world.message(seq, time)
"""
from __future__ import annotations

import numpy as np

from aquarium.service import protocol as P
from aquarium.service.world.animals import Animals
from aquarium.service.world.brain import Brain
from aquarium.service.world.butterfly import Butterflies
from aquarium.service.world.cast import Cast
from aquarium.service.world.compiled import records
from aquarium.service.world.hawkfish import Hawkfish
from aquarium.service.world.night import Night
from aquarium.service.world.programme import Programme
from aquarium.service.world.school import NEAR, School
from aquarium.service.world import settled, shoal, way
from aquarium.service.world.shoal import Shoal
from aquarium.service.world.terrain import Terrain
from aquarium.service.world.water import Water
from aquarium.service.world.window import Windows
from aquarium.service.world.features import Colonies, Features

DT = 1.0 / 60


class World:
    dt = DT

    def __init__(self, scene_dir, seed: int, views: list[dict] | None = None, terrain: Terrain | None = None,
                 night: float = 0.0):
        self.cast = Cast(seed)
        self.rng = np.random.default_rng([seed, 2])
        self.terrain = terrain or Terrain.load(scene_dir)
        self.windows = Windows(views)
        self.water = Water(self.rng)
        self.tick, self.t = 0, 0.0
        n = self.cast.n
        self.near, self.near_d = np.zeros((n, NEAR), int), np.full((n, NEAR), np.inf)
        self.animals = Animals(self.cast, self.rng, self.terrain.surface_y)
        self.passes: list = []
        self.school = School(self)
        self.settled = settled.load(scene_dir, seed, night, self.windows, self)
        self.anemones, self.gobies, self.moray, self.treeworms, self.watchmen, self.boat = self.settled
        self.spots = settled.spots(self.settled[1:])        # taken, besides the anemones' places
        self.guests = self.cast.column("controller") == "anemone"
        self.sharks = self.cast.slots("reef_shark")
        self.features = Features(self, Colonies.load(scene_dir), seed)
        self.butterflies = Butterflies(self, scene_dir, seed)
        self.brain = Brain(self)
        self.night = Night(self, seed, night)
        self.hawkfish = Hawkfish(self, scene_dir, seed)
        self.programme = Programme(self)
        self.warm()
        for _ in range(20):                                 # nobody starts with a nose in the rock
            self.animals.move(self.water, self.terrain, 0.0, DT)

    def warm(self) -> None:
        """What would hold up a running tank the first time: compiled now, or read (also after saved.py)."""
        shoal.warm(self)
        way.ready()

    def step(self) -> None:
        self.tick += 1
        self.t = self.tick * DT
        a, b = self.animals, self.brain
        self.water.move(self.t, DT)
        if self.tick % 6 == 0:
            self.programme.step()
            self.night.step()
        if self.tick % 3 == 1:
            self.programme.ways.step()
        self.school.step()
        if self.tick % 30 == 4:
            b.clouds()
        if self.tick % 3 == 0:
            self.butterflies.step()
        self.passes = [p for p in self.passes if p.steer(self)]
        ways = a.aim - a.base
        there = a.go & ((ways ** 2).sum(1) < (0.02 + 0.25 * a.L + 0.04 * a.v) ** 2)
        for i in np.flatnonzero(a.active & ~a.steered & (there | (b.until <= self.t))):
            b.decide(int(i))
        a.move(self.water, self.terrain, self.t, DT)
        self.hawkfish.step()
        for p in self.passes:
            if isinstance(p, Shoal):
                p.step()
        for s in self.settled:
            s.live(self)

    def event(self, name: str) -> bool:
        return bool(self.programme.start(name, by_hand=True))

    def set_night(self, level: float) -> None:
        self.night.set(level)

    def message(self, seq: int, time: float, epoch: int = 1) -> bytes:
        a = self.animals
        rec = records(a)
        a.teleported[:] = False
        first = self.cast.first
        groups = [(s["id"], first[s["id"]], rec[first[s["id"]]:first[s["id"]] + s["count"]]) for s in self.cast.species]
        groups += settled.groups(self.settled, self.cast.n)
        return P.pack_state(groups, self.water.params(time), seq=seq, time=time, epoch=epoch)

    def report(self) -> dict:
        a = self.animals
        return {"in_view": int((a.active & self.windows.sees(a.pos, 0.0)).sum()), "active": int(a.active.sum()),
                "on": [p.kind for p in self.passes] + (["cleaning"] if self.brain.client >= 0 else [])
                + (["boat"] if self.boat.state else []),
                "night": self.night.level, "asleep": int(a.asleep.sum()),
                "anemones_open": [round(float(o), 2) for o in self.anemones.open],
                "tree_worms": [self.treeworms.n, int((self.treeworms.hid > 0.5).sum())], "watchmen": self.watchmen.report(),
                "events": self.programme.history[-5:], "no_way": self.programme.ways.missing(),
                "next_s": {k: round(v - self.t) for k, v in self.programme.next.items()}}
