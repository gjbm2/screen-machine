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
from aquarium.service.world.shoal import Shoal

ID, MESH = 70, "/Game/Aquarium/Mesh/boat"
LENGTH_M, KEEL_M, BEAM_M = 5.6, 0.62, 0.95          # the beam is half of it
ROOM_M, TOUCH_M, PRESS_M_S = 0.35, 0.03, 1.3          # the water it wants about it; the least to the wood; how hard it presses a fish off
DEPTH_M = (6.0, 6.6)                # behind the glass: at 8 m the water has taken all but a quarter of its contrast
STAYS_S = (150.0, 420.0)
RPS_MOST = 12.0                     # the propeller's; the record's amp is the share of it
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
            self.v += (0.03 * math.cos(0.1 * (self.until - w.t)) - self.v) * dt / 3        # to and fro by 30 cm: 3 cm/s one way took it out of sight in four minutes
            if w.t > self.until:
                self.state = LEAVING
        else:
            self.on += dt
            up = lambda a, b: min(max((self.on - a) / b, 0.0), 1.0)
            self.rps = 8.0 * up(0, 0.6) + 4.0 * up(0.6, 1.6)             # it draws hardest while the boat still stands
            self.v += (WAY_M_S * up(1.0, 3.0) - self.v) * dt / 2.6
            if self.pos[0] * self.side > 0 and abs(self.pos[0]) > self._edge(w, float(self.pos[2]), self.side):
                self.state, self.rps = AWAY, 0.0
        if self.state != LEAVING:
            self.yaw += dt * math.radians(0.5) * math.sin(0.21 * w.t)
        self.pos += self.v * dt * P.heading(self.yaw, 0.0)
        self._solid(w, dt)

    def wood(self, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """For points d (n, 3) from its middle: the way out of it across its length, and how far off the wood they are that way (inside: less than 0).
        The hull is taken a little fuller than it is: half an ellipse in section, a point at the bow, a transom and the rudder at the stern."""
        nose = P.heading(self.yaw, 0.0)
        along = d @ nose
        full = np.where(along > 0, 1 - np.clip(along / 3.1, 0, 1) ** 3, np.clip((along + 3.15) / 0.5, 0, 1))
        out = d - along[:, None] * nose
        out[:, 1] = np.minimum(out[:, 1], -0.05)                          # never up
        r = np.linalg.norm(out, axis=1)
        out /= r[:, None]
        return out, np.where(full > 0, r - full / np.sqrt((np.hypot(out[:, 0], out[:, 2]) / BEAM_M) ** 2 + (out[:, 1] / KEEL_M) ** 2), np.inf)

    def _solid(self, w, dt: float) -> None:
        """Nothing swims through it. What comes within ROOM_M of the wood, nose and tail counted, is pressed off it, the harder the nearer; what
        would touch it is put beside it. It has to be told to a fish's own place (base) and to a big school's (p): pos is made from them each tick."""
        a = w.animals
        i = np.flatnonzero(a.active & (a.pos[:, 1] > self.surface_y - 1.6))
        i = i[((a.pos[i] - self.pos) ** 2).sum(1) < (0.5 * LENGTH_M + 1.6) ** 2]
        if not len(i):
            return
        out, gap = self.wood(a.pos[i] - self.pos)
        body = P.heading(a.yaw[i], a.pitch[i])
        gap = gap - a.L[i] * (0.10 + 0.5 * np.abs((body * out).sum(1)))
        by = np.maximum(PRESS_M_S * np.clip(1 - gap / ROOM_M, 0, 1) * dt, TOUCH_M - gap) * np.isfinite(gap)
        k = by > 0
        i, move = i[k], by[k, None] * out[k]
        a.pos[i] += move
        a.base[i] += move
        for s in w.passes:
            if isinstance(s, Shoal) and len(s.live):
                s.p[s.live] = a.pos[s.i[s.live]]

    def threat(self) -> np.ndarray:
        """What a big school parts for (shoal.py _threats): its body, and how much room they give it, more when the engine runs."""
        if self.state == AWAY:
            return np.zeros((0, 9))
        return np.r_[self.pos - [0, 0.3, 0], P.heading(self.yaw, 0.0), 0.5 * LENGTH_M, 0.9 + 0.9 * self.rps / RPS_MOST, 0.0][None]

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
