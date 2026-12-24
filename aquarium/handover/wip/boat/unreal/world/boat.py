"""A small fishing boat, now and then. It glides in on the way it has left, lies there for some minutes, starts its engine and potters off.

This decides only where the boat is and how fast its propeller turns. What the water does about it, and how it rides, the plug-in works out
(SMWake.usf); what the fish make of the noise is theirs (school.py, _overhead). Its numbers under way are those of the offline film the owner approved
(aquarium/handover/wip/boat/sim.py).
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P

ID, MESH = 70, "/Game/Aquarium/Mesh/boat"
LENGTH_M, KEEL_M, BEAM_M = 5.6, 0.62, 0.95          # the beam is half of it
ROOM_M = 0.35
DEPTH_M = (6.0, 6.6)                # behind the glass: at 8 m the water has taken all but a quarter of its contrast
STAYS_S = (150.0, 420.0)
RPS_MOST = 9.0                      # the propeller's; the record's amp is the share of it
WAY_M_S, HEAD = 1.8, math.radians(84)          # its speed when it has got going; its course, a little into the scene
AWAY, COMING, LYING, LEAVING = range(4)


class Boat:
    def __init__(self, seed: int, surface_y: float = 0.0, there: bool = False):
        self.rng = rng = np.random.default_rng([seed, 60])          # dice of its own: the animals keep theirs
        self.surface_y, self.there = surface_y, there               # there: the build has its mesh
        self.state, self.side, self.stop, self.until = AWAY, 1.0, 0.0, 0.0
        self.pos, self.yaw, self.v, self.rps, self.on = np.zeros(3), 0.0, 0.0, 0.0, 0.0
        self.seed = int(rng.integers(1, 2**32))
        self.new = False

    @classmethod
    def load(cls, scene_dir, seed: int, surface_y: float = 0.0) -> "Boat":
        return cls(seed, surface_y, bool(scene_dir) and (Path(scene_dir) / "boat.json").exists())

    # ------------------------------------------------------------------ when, and where
    def call(self, w) -> bool:
        """One comes now, if it may: by day, in no more than a breeze, over water that is deep enough all the way."""
        if not self.there or self.state != AWAY or w.night.level > 0.15 or w.water.swell > 1.25:
            return False
        for _ in range(30):
            side, z = self.rng.choice([-1.0, 1.0]), -self.rng.uniform(*DEPTH_M)
            x = np.arange(-16, 16, 0.25)
            seen = np.logical_and(*(w.windows.sees(np.c_[x + o, np.full(len(x), self.surface_y - 0.3), np.full(len(x), z)], 0.0) for o in (-1.6, 1.6)))
            if not seen.any():
                continue
            stop = float(self.rng.choice(x[seen]))
            way = z - (x - stop) * side / math.tan(HEAD)         # its line: a little further off all the way
            if w.terrain.sample(np.c_[x, np.full(len(x), self.surface_y - KEEL_M), way])[0].min() < 0.35:
                continue
            self.side, self.stop = side, stop
            edge = self._edge(w, z, -side)
            self.pos[:] = -side * edge, self.surface_y, z - (-side * edge - stop) * side / math.tan(HEAD)
            self.yaw, self.v, self.rps, self.on = side * HEAD, 0.30, 0.0, 0.0
            self.state, self.new = COMING, True
            return True
        return False

    def _edge(self, w, z: float, way: float) -> float:
        """How far out to that side (metres from the middle) none of it is seen."""
        x = np.arange(0, 24, 0.25)
        p = np.c_[way * x, np.full(len(x), self.surface_y - 0.2), np.full(len(x), z)]
        seen = np.flatnonzero(w.windows.sees(p, 0.5 * LENGTH_M + 0.4))
        return float(x[min(seen[-1] + 1, len(x) - 1)]) if len(seen) else 12.0

    # ------------------------------------------------------------------ a tick
    def live(self, w) -> None:
        dt = w.dt
        if self.state == AWAY:
            return
        if self.state == COMING:                            # the engine was cut out of sight: it loses its way slowly
            left = (self.stop - self.pos[0]) * self.side
            want = min(0.30, 0.04 + 0.06 * max(left, 0.0))
            self.v += (want - self.v) * dt / 3
            if left < 0.1:
                self.state, self.until = LYING, w.t + self.rng.uniform(*STAYS_S)
        elif self.state == LYING:                           # it lies to the breeze: all but still, its head wandering
            self.v += (0.03 - self.v) * dt / 3
            if w.t > self.until:
                self.state = LEAVING
        else:
            self.on += dt
            up = lambda a, b: min(max((self.on - a) / b, 0.0), 1.0)
            self.rps = 4.0 * up(0, 1.0) + 5.0 * up(1.5, 4.0)
            self.v += (WAY_M_S * up(1.0, 3.0) - self.v) * dt / 2.6
            if self.pos[0] * self.side > 0 and abs(self.pos[0]) > self._edge(w, float(self.pos[2]), self.side):
                self.state, self.rps = AWAY, 0.0
        if self.state != LEAVING:
            self.yaw += dt * math.radians(0.5) * math.sin(0.21 * w.t)
        self.pos += self.v * dt * P.heading(self.yaw, 0.0)
        self._solid(w.animals, dt)

    def _solid(self, a, dt: float) -> None:
        """Nothing swims through it: what comes within ROOM_M of the wood is eased under it or aside, the harder the nearer, at a fish's own pace."""
        i = np.flatnonzero(a.active & (a.pos[:, 1] > self.surface_y - 1.6))
        d = a.pos[i] - self.pos
        nose = P.heading(self.yaw, 0.0)
        along = d @ nose
        full = np.sqrt(np.clip(1 - (along / (0.5 * LENGTH_M + 0.3)) ** 2, 0, 1))           # how much of its section is there
        out = d - along[:, None] * nose
        out[:, 1] = np.minimum(out[:, 1], -0.05)
        r = np.linalg.norm(out, axis=1)
        out /= r[:, None]
        wood = full / np.sqrt((np.hypot(out[:, 0], out[:, 2]) / BEAM_M) ** 2 + (out[:, 1] / KEEL_M) ** 2)          # its section: half an ellipse
        push = np.clip((wood - r) / ROOM_M + 1, 0, 2) * (full > 0)
        a.pos[i] += (0.45 * push ** 2 * dt)[:, None] * out

    @property
    def headline(self) -> bool:
        """On its way in or out: nothing else big begins. While it lies there the reef goes on."""
        return self.state in (COMING, LEAVING)

    @property
    def loud(self) -> float:
        """What a fish near the surface makes of it, 0..1: a shape overhead, then a noise."""
        return 0.0 if self.state == AWAY else 0.25 + 0.75 * self.rps / RPS_MOST

    def off(self, p: np.ndarray) -> np.ndarray:
        """From the nearest point of its keel to each of p (n, 3)."""
        nose = P.heading(self.yaw, 0.0)
        d = p - (self.pos - [0, 0.35, 0])
        return d - np.clip(d @ nose, -0.5 * LENGTH_M, 0.45 * LENGTH_M)[:, None] * nose

    # ------------------------------------------------------------------ the messages, and what else settled.py asks
    def spots(self) -> np.ndarray:
        return np.zeros((0, 4))                             # nobody lives where it floats

    def rows(self, first: int) -> np.ndarray:
        r = np.zeros(int(self.there), P.ROST)
        r["slot"], r["species"], r["scale"], r["tint"], r["seed"] = first, ID, LENGTH_M, 255, self.seed
        return r

    def groups(self, first: int) -> list[tuple[int, int, np.ndarray]]:
        if not self.there:
            return []
        one, zero = np.ones(1), np.zeros(1)
        flags = P.HIDDEN if self.state == AWAY else P.TELEPORT if self.new else 0
        self.new = False
        return [(ID, first, P.records(self.pos[None], one * self.yaw, zero, zero, zero, zero, one * self.rps / RPS_MOST, zero, zero, np.zeros((1, 3)),
                                      np.array([flags])))]

    def who(self) -> list[dict]:
        return [{"mesh": MESH, "scale": LENGTH_M, "variant": 0, "seed": 0.0}] if self.there else []

    def control_list(self) -> list[dict]:
        return [{"id": ID, "name": "boat", "mesh": MESH, "capacity": 1, "wpo_cm": 60}] if self.there else []
