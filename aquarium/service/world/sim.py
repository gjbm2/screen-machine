"""The world: sixty fixed steps a second, no clock and no GPU. The same seed gives the same hour.

    world = World(scene_dir, seed);  world.step();  message = world.message(seq, time)
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from aquarium.service import protocol as P
from aquarium.service.world.animals import Animals
from aquarium.service.world.brain import Brain
from aquarium.service.world.cast import Cast
from aquarium.service.world.night import Night
from aquarium.service.world.programme import Programme
from aquarium.service.world.terrain import Terrain
from aquarium.service.world.water import Water
from aquarium.service.world.window import Windows

DT = 1.0 / 60
NEAR = 8                            # neighbours each animal knows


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
        self.fear, self.away = np.zeros(n), np.zeros((n, 3))
        self.near, self.near_d = np.zeros((n, NEAR), int), np.full((n, NEAR), np.inf)
        self.scare = np.array([s.get("scare", 0.0) for s in self.cast.species])[self.cast.sp]
        self.spacing = self.cast.column("spacing").astype(float)
        self.animals = Animals(self.cast, self.rng)
        self.passes: list = []
        self.brain = Brain(self)
        self.night = Night(self, seed, night)
        self.programme = Programme(self)
        for _ in range(20):                                 # nobody starts with a nose in the rock
            self.animals.move(self.water, self.terrain, 0.0, DT)

    def step(self) -> None:
        self.tick += 1
        self.t = self.tick * DT
        a, b = self.animals, self.brain
        self.water.move(self.t, DT)
        if self.tick % 6 == 0:
            self.programme.step()
            self.night.step()
            self._look_out()
        self._crowd()
        self.passes = [p for p in self.passes if p.steer(self)]
        ways = a.aim - a.base
        there = a.go & ((ways ** 2).sum(1) < (0.02 + 0.25 * a.L + 0.04 * a.v) ** 2)
        for i in np.flatnonzero(a.active & ~a.steered & (there | (b.until <= self.t))):
            b.decide(int(i))
        a.move(self.water, self.terrain, self.t, DT)

    def event(self, name: str) -> bool:
        return self.programme.start(name)

    def set_night(self, level: float) -> None:
        self.night.set(level)

    def _crowd(self) -> None:
        """Who is near whom, a quarter of the animals each tick, and a side step for those too close."""
        a = self.animals
        live = np.flatnonzero(a.active)
        mine = live[live % 4 == self.tick % 4]
        if len(live) <= NEAR or not len(mine):
            return
        tree = cKDTree(a.pos[live], balanced_tree=False, compact_nodes=False)
        d, j = tree.query(a.pos[mine], k=NEAR + 1)
        d, j = d[:, 1:], live[j[:, 1:]]
        self.near[mine], self.near_d[mine] = j, d
        L, l = a.L[mine][:, None], a.L[j]
        same = self.cast.group[mine][:, None] == self.cast.group[j]
        room = np.where(same, 0.45 * self.spacing[mine][:, None] * (L + l), 0.5 * (L + l))
        cleaning = (self.brain.client == j) | (self.brain.client == mine[:, None])
        press = np.clip(1 - d / room, 0, 1) * (2 * l / (L + l)) * ~cleaning
        off = (a.pos[mine][:, None] - a.pos[j]) / (d[..., None] + 1e-4)
        push = (off * press[..., None]).sum(1) * 2.0 * L
        push *= np.minimum(1, 1.8 * L[:, 0] / (np.sqrt((push ** 2).sum(1)) + 1e-9))[:, None]
        a.push[mine] = push * np.where(a.asleep[mine], 0, np.where(a.steered[mine], 0.5, 1))[:, None]

    def _look_out(self) -> None:
        """Fear, 0 to 1, of the hunters in the tank, and the way from the nearest; whoever has had enough bolts."""
        a, b = self.animals, self.brain
        hunters = np.flatnonzero(a.active & (self.scare > 0))
        self.fear *= 0.9
        if not len(hunters):
            return
        nose = P.heading(a.yaw[hunters], a.pitch[hunters])
        gap = a.pos[:, None] - a.pos[hunters]
        along = np.clip((gap * nose).sum(-1), -0.4 * a.L[hunters], 0.5 * a.L[hunters])
        gap = gap - along[..., None] * nose                                     # from its body, not its middle
        d = np.sqrt((gap ** 2).sum(-1))
        k = np.argmax(1 - d / self.scare[hunters], axis=1)
        rows = np.arange(a.n)
        near, reach = d[rows, k], self.scare[hunters][k]
        fear = np.clip(1.15 * (1 - near / reach), 0, 1) * (self.scare == 0) * np.clip(1.25 - 0.9 * a.L, 0.5, 1)
        self.fear = np.maximum(self.fear, fear)
        self.away = np.where((fear > 0)[:, None], gap[rows, k] / (near[:, None] + 1e-6), self.away)
        bolt = np.flatnonzero(a.active & ~a.steered & ~b.alarm & (fear > b.bold + 0.08) & ~a.asleep & ~np.isin(b.mode, (3, 4)))
        if len(bolt):
            b.alarm_in(bolt, self.rng.uniform(0.02, 0.25, len(bolt)))

    def message(self, seq: int, time: float, epoch: int = 1) -> bytes:
        a = self.animals
        rec = P.records(a.pos, a.yaw, a.pitch, a.roll, a.phase, a.pect, a.amp, a.pamp, a.bend, np.maximum(a.v, 0),
                        np.where(a.active, 0, P.HIDDEN) | np.where(a.teleported, P.TELEPORT, 0))
        a.teleported[:] = False
        first = self.cast.first
        groups = [(s["id"], first[s["id"]], rec[first[s["id"]]:first[s["id"]] + s["count"]]) for s in self.cast.species]
        return P.pack_state(groups, self.water.params(time), seq=seq, time=time, epoch=epoch)

    def report(self) -> dict:
        a = self.animals
        return {"in_view": int((a.active & self.windows.sees(a.pos, 0.0)).sum()), "active": int(a.active.sum()),
                "on": [p.kind for p in self.passes] + (["cleaning"] if self.brain.client >= 0 else []),
                "night": self.night.level, "asleep": int(a.asleep.sum()),
                "events": self.programme.history[-5:],
                "next_s": {k: round(v - self.t) for k, v in self.programme.next.items()}}
