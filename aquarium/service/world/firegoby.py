"""Fire gobies (Nemateleotris magnifica): two pairs, each hanging over its own hole in the sand by a rock's foot.

They are no animals of ``animals.py``: four fish that never leave a hand's breadth of water keep their own few numbers here, and only read where
the others are. A pair hovers head to the current and a little nose up, snaps at what drifts by and flicks the tall first dorsal fin. Something large that
comes near makes them sink towards the hole; nearer still, they are in it, head first. The bolder one shows its head first, comes out by
degrees and rises over half a minute; the other follows when the mouth is free. In the dark both are in the hole.

The hole is a mesh, sent as variant 1 of the same species (tools/assets_firegoby.py). Where nobody sees it, inside, a fish turns round.
The fin: ``bend`` of the STATE record, 0 up to 1 folded back (Shaders/fish_move.hlsl, Crest), which other fish leave unread.

Known: hovers over a burrow within half a metre of the bottom, facing the current, on zooplankton, pairs, darts in when alarmed, flicks the fin
(FishBase 6629; Fishes of Australia 2943; Australian Museum). Every distance and time below is a GUESS unless it says otherwise.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P

ID, NAME, MESH, CAPACITY = 62, "fire goby", "/Game/Aquarium/Fish/fire_goby", 6
PAIRS = 2
HOLE_M = 0.17                           # across the heap round the hole
LENGTH = 0.066, 0.078                   # adults are 6 to 8 cm, 9 at most (FishBase)
GRID_M = 0.004                          # the sand's mesh lies up to 1.5 cm below the distance grid's and 0.4 above it (eleven places on the reef of 24 Dec)
DEEP = 0.135                            # how far down the hole the middle of a hidden fish is
NEAR_M, FAR_M = 1.1, 4.0                # from the glass
HIGH_M = 0.12, 0.19                     # over the hole when all is well: a hand's breadth
REACT_M = 1.1                           # to a charging hunter; to one that cruises by, CRUISE of it (features.py says the same of damselfish)
CRUISE, CHARGE_M_S = 0.6, 1.2
WARY = 2.3                              # reaction distances at which they begin to sink
BIG = 0.12                              # metres long: what is smaller frightens nobody
CREST = (28.56, 9.77, 8.40, 1.50)       # the tall fin's base on the mesh, cm, and how far it folds, rad
TOP_M_S, PUSH = 1.15, 32.0              # into the hole: about 16 body lengths a second, as small fish start
HOVER, DIVE, IN, OUT = range(4)
TAU = 2 * math.pi
RECORD = struct.Struct("<3f4h2H2BbB3bB")               # protocol.REC, for a few rows


def unreal_meshes(fish: Path):
    """(mesh, its file, its material's numbers, its textures' size) for unreal_run.prepare. Crest: tools/assets_firegoby.py prints it."""
    for name, vectors, top in (("fire_goby", {"Wave": (0.025, -0.065, 0.14, 1 / 0.93), "Crest": CREST}, 512),
                               ("fire_goby_v1", {"Sheen": (0.0, 0.0, 0.0, 1.33)}, 512)):       # no guanine, no light through it; the fin's darkening undone
        f = fish / "fire_goby" / f"{name}.glb"
        if f.exists():
            yield name, f, vectors, top


def wrap(a: float) -> float:
    return (a + math.pi) % TAU - math.pi


def byte(x: float, full: int) -> int:
    return round(full * min(1.0, max(0.0, x)))


def ease(x: float) -> float:
    x = 0.0 if x < 0 else 1.0 if x > 1 else x
    return x * x * (3 - 2 * x)


class Hole:
    """A mouth in the sand: where it is, which way it opens, and what is coming."""

    def __init__(self, at, up, out: float, scale: float):
        self.at, self.up = np.array(at, float), np.array(up, float)
        self.out = out                                      # heading of its low side, away from the rock
        self.scale = scale
        s, c = math.sin(out), -math.cos(out)
        self.mouth = tuple(self.at + [0, 0.10 * scale, 0])
        self.axis = (0.5 * s, 0.866, 0.5 * c)               # out of the hole: up, and to the low side
        self.near = 9.0                                     # to what frightens them most, in reaction distances
        self.what = -1
        self.calm = 99.0                                    # seconds since anything was near
        self.push = (0.0, 0.0, 0.0)
        self.used: dict[int, list] = {}                     # who has scared them: [how often lately, when]


class Goby:
    def __init__(self, rng, hole: int, side: int):
        u = rng.uniform
        self.hole, self.side, self.mate = hole, side, None
        self.L = u(*LENGTH)
        self.bold = u(0, 1)
        self.high, self.lean = u(*HIGH_M), math.radians(u(14, 27))
        self.across, self.along = side * u(0.045, 0.068), side * u(-0.045, 0.045)
        self.tempo, self.eager = u(0.85, 1.15), u(0.75, 1.3)
        self.nerve = u(0.85, 1.15)
        self.dusk = u(0.34, 0.55)                           # how dark it is when it goes in
        self.w = [TAU / u(5, 9), TAU / u(8, 15), TAU / u(11, 19), TAU / u(4, 7), TAU / u(17, 31)]
        self.ph = [u(0, TAU) for _ in range(5)]
        self.seed = int(rng.integers(1, 2**32))
        # state
        self.state, self.ease_in = HOVER, 1.0               # ease_in: how sure of itself, 0 just over the hole to 1 at its height
        self.x, self.y, self.z = 0.0, 0.0, 0.0
        self.vx = self.vy = self.vz = 0.0
        self.yaw = self.rate = self.pitch = self.tip = self.roll = 0.0
        self.phase, self.pect, self.amp, self.pamp = rng.random(), rng.random(), 0.2, 0.5
        self.fold, self.flick, self.flick_T, self.flick_A = 0.1, 9.0, 0.3, 0.7
        self.next_flick, self.flicks = u(0.5, 4), 0
        self.next_bite, self.bite, self.to = u(1, 6), -1.0, (0.0, 0.0, 0.0)
        self.beat = 3.0                                     # of the tail, a second
        self.scare = -1.0                                   # seconds until it bolts; below 0: no reason
        self.c = [0.0, 0.0, 0.0]                            # the spine
        self.t = 0.0                                        # in this state
        self.path = None
        self.s = self.vs = 0.0                              # along the hole's axis, metres out of the mouth
        self.stage, self.until, self.wait = 0, 0.0, 0.0
        self.hidden = self.new = self.bolts = False
        self.face = self.look = 0.0                         # where the stream comes from, as it has it; which way it looks out of the hole
        self.goal_yaw, self.side_in = None, 1.0             # how far it turns to go in, and to which side
        self.asleep = False


class FireGobies:
    @classmethod
    def load(cls, scene_dir, seed: int, night: float = 0.0, w=None, taken=()) -> "FireGobies":
        """w: the World, on whose reef they find their places. Without it (runner.py, which only wants to know who there is) the same six rows and nobody in them.
        A scene whose reef.json has no rubble has no sand for them: then there are none at all. taken: rows of (x, y, z, metres) where somebody else lives."""
        try:
            objects = json.loads((Path(scene_dir) / "reef.json").read_text())["objects"]
            rubble = np.array([o["unreal"]["location_cm"] for o in objects if o.get("role") == "rubble"], float).reshape(-1, 3) / 100
        except (OSError, KeyError, TypeError, ValueError):
            rubble = np.zeros((0, 3))
        if not len(rubble):
            return cls([], seed, night, 0)
        rubble = np.c_[rubble[:, 1], rubble[:, 2], -rubble[:, 0]]
        me = cls(places(w, rubble, np.random.default_rng([seed, 23]), taken) if w is not None else [], seed, night)
        if hasattr(w, "cast"):
            me.watch(w.animals.L, w.school.menace, w.cast.column("controller") == "visitor")
        return me

    def __init__(self, places: list[tuple], seed: int, night: float = 0.0, pairs: int = PAIRS):
        """places: (foot on the sand, normal, heading of the open side). Who they are depends on the seed alone, not on the places found."""
        rng = self.rng = np.random.default_rng([seed, 24])
        self.scales = [float(HOLE_M * rng.uniform(0.94, 1.08)) for _ in range(pairs)]
        self.all = [Goby(rng, h, s) for h in range(pairs) for s in (-1, 1)]
        self.holes = [Hole(*q, scale) for q, scale in zip(places, self.scales)]
        self.fish = self.all[:2 * len(self.holes)]
        self.n = 3 * pairs                                  # rows in the messages; those without a place are sent hidden
        self.t, self.tick, self.turn, self.frights = 0.0, 0, 0, 0
        self.big = self.small = np.zeros(0, int)
        self.sea = None                                     # the swell they hang in, once they live in a world
        for g, m in zip(self.all[::2], self.all[1::2]):
            g.mate, m.mate = m, g
            if abs(g.bold - m.bold) < 0.15:
                g.bold += 0.2
            if abs(g.high - m.high) < 0.03:                 # one a little over the other
                g.high = min(HIGH_M[1], max(g.high, m.high) + 0.03)
                m.high = g.high - 0.03
        for g in self.fish:
            g.yaw = g.face = rng.uniform(-math.pi, math.pi)
            if night > g.dusk:
                self._hide(g, True)
            else:
                g.x, g.y, g.z = self._post(g, self.holes[g.hole], g.yaw)
        nobody = np.zeros(self.n, P.REC)
        nobody["flags"], nobody["q"][:, 3] = P.HIDDEN, 32767
        self.buffer = bytearray(nobody.tobytes())
        if self.holes:                                      # these never move
            at = 32 * len(self.all)
            self.buffer[at:at + 32 * len(self.holes)] = self._holes().tobytes()

    # ------------------------------------------------------------------ what comes near
    def live(self, w, dt: float) -> None:
        """A step of dt seconds of the world (settled.py)."""
        self.sea = w.water
        self.turn |= dt > 0.03                              # at 30 a second it looks at every step
        self.look(w.animals)
        self.step(dt, w.night.level, w.water)

    def spots(self) -> np.ndarray:
        return np.array([[*h.at, 0.15] for h in self.holes]).reshape(-1, 4)

    def watch(self, L: np.ndarray, menace: np.ndarray, schools: np.ndarray) -> None:
        """Whom they mind: hunters, and residents bigger than a hand. The big schools stream by and are no reason; the small fish they make room for."""
        self.big, self.small = np.flatnonzero((L >= BIG) & ((menace > 0) | ~schools)), np.flatnonzero((L < BIG) & ~schools)
        size, m = L[self.big], menace[self.big]
        self.half, self.half_small = 0.38 * size, 0.17 + 0.3 * L[self.small]
        self.hunts, self.cruise = m > 0, np.maximum(REACT_M * CRUISE * m, 0.05 + 0.4 * size)
        self.charge, self.plain = REACT_M * m, 0.12 + 0.8 * size

    def look(self, a) -> None:
        """On every other tick one hole finds out what is near it. a: Animals, only read."""
        self.turn += 1
        if self.turn & 1 or not self.holes or not len(self.big):
            return
        k = (self.turn >> 1) % (2 * len(self.holes))
        hole = self.holes[k >> 1]
        if k & 1:
            return self._crowd(hole, a)
        b, at = self.big, hole.at
        d = a.pos[b]
        d[:, 0] -= at[0]
        d[:, 1] -= at[1] + 0.14
        d[:, 2] -= at[2]
        far = np.sqrt(np.einsum("ij,ij->i", d, d)) - self.half
        far[~a.active[b]] = 99.0
        v = a.v[b]
        reach = np.where(self.hunts, np.where(v > CHARGE_M_S, self.charge, self.cruise), self.plain * np.minimum(np.maximum(v / 0.35, 0.45), 1.3))
        for who, (times, when) in hole.used.items():        # one that has done nothing the last times is let nearer
            j = np.searchsorted(b, who)
            reach[j] *= 0.72 ** (times * math.exp(-(self.t - when) / 500))
        u = far / reach
        j = int(u.argmin())
        hole.near, hole.what = max(float(u[j]), 0.0), int(b[j])

    def _crowd(self, hole: Hole, a) -> None:
        """A small fish that comes among them: they make room."""
        b, at = self.small, hole.at
        if not len(b):
            return
        d = a.pos[b]
        d[:, 0] -= at[0]
        d[:, 1] -= at[1] + 0.17
        d[:, 2] -= at[2]
        r = np.einsum("ij,ij->i", d, d)
        j = int(r.argmin())
        far = math.sqrt(r[j]) + 1e-6
        k = -max(0.0, self.half_small[j] - far) * 0.8 / far if a.active[b[j]] else 0.0
        hole.push = float(d[j, 0]) * k, float(d[j, 1]) * k * 0.5, float(d[j, 2]) * k

    # ------------------------------------------------------------------ a tick
    def step(self, dt: float, night: float, water) -> None:
        self.t += dt
        cx, cz = float(water.current[0]), float(water.current[2])
        flow = math.hypot(cx, cz)
        self.tick += 1
        every = max(1, round(0.05 / dt))                    # quiet ones make up their minds some twenty times a second
        if self.tick == 1 and flow > 0.012:                 # they begin head to the stream, not on their way round to it through each other
            for g in self.fish:
                if g.state == HOVER:
                    g.yaw = g.face = math.atan2(-cx, cz)
                    g.x, g.y, g.z = self._post(g, self.holes[g.hole], g.yaw)
        for h, hole in enumerate(self.holes):
            hole.calm = 0.0 if hole.near < WARY else hole.calm + dt
            pair = self.fish[2 * h:2 * h + 2]
            if hole.near < 1:
                self._fright(hole, pair)
            for g in pair:
                g.t += dt
                if g.state == HOVER and g.bite < 0 and g.scare < 0 and (self.tick + 2 * g.hole + (g.side > 0)) % every:
                    self._coast(g, dt)
                    self._fins(g, hole, dt)
                    continue
                dark = night > (g.dusk if not g.asleep else g.dusk - 0.08)
                if g.state == HOVER:
                    self._hover(g, hole, dt if g.bite >= 0 or g.scare >= 0 else every * dt, dt, cx, cz, flow, dark)
                elif g.state == DIVE:
                    self._dive(g, hole, dt)
                elif g.state == OUT:
                    self._out(g, hole, dt, dark)
                else:
                    self._inside(g, hole, dt, dark)
                self._fins(g, hole, dt)

    def _fright(self, hole: Hole, pair) -> None:
        first = True
        for g in sorted(pair, key=lambda g: g.nerve):
            if g.scare < 0 and (g.state == HOVER or g.state == OUT and g.s > -0.6 * g.L):
                g.scare = self.rng.uniform(0.02, 0.06) + (0 if first else self.rng.uniform(0.10, 0.22))      # the mate sees it go
                if first and self.t - hole.used.get(hole.what, (0, -9e9))[1] > 5:
                    self.frights += 1
                    was = hole.used.get(hole.what, (0, self.t))
                    hole.used[hole.what] = [was[0] * math.exp(-(self.t - was[1]) / 500) + 1, self.t]
                    if len(hole.used) > 12:
                        hole.used.pop(min(hole.used, key=lambda k: hole.used[k][1]))
                first = False

    # ------------------------------------------------------------------ over the hole
    def _post(self, g: Goby, hole: Hole, yaw: float) -> tuple[float, float, float]:
        """Its place in the water: behind the hole as the current runs and a little to its own side, the lower the less sure it is."""
        e = ease(g.ease_in)
        s, c, t = math.sin(yaw), math.cos(yaw), self.t
        w = [math.sin(g.w[k] * t + g.ph[k]) for k in (0, 1, 2)]
        across = g.across * (0.75 + 0.25 * e) + 0.012 * e * w[1]
        along = -0.035 + g.along * e + 0.016 * e * w[2]
        high = 0.075 + 0.012 * (g.side > 0) + (g.high - 0.075) * e + 0.010 * w[0] * e
        px, py, pz = hole.push
        o = 0.02
        return (hole.mouth[0] + s * along + c * across + math.sin(hole.out) * o + px, hole.mouth[1] + high + py,
                hole.mouth[2] - c * along + s * across - math.cos(hole.out) * o + pz)

    def _coast(self, g: Goby, dt) -> None:
        g.x, g.y, g.z = g.x + g.vx * dt, g.y + g.vy * dt, g.z + g.vz * dt
        g.yaw, g.pitch = wrap(g.yaw + g.rate * dt), g.pitch + g.tip * dt
        g.phase, g.pect = g.phase + g.beat * dt, g.pect + g.tempo * 4.6 * dt

    def _hover(self, g: Goby, hole: Hole, dt, tick, cx, cz, flow, dark) -> None:
        rng = self.rng
        if g.scare >= 0:
            g.scare -= dt
            if g.scare < 0:
                return self._go_in(g, hole, True)
        worry = min(1.0, max(0.0, (WARY - hole.near) / (WARY - 1)))
        if dark:
            g.ease_in = max(0.0, g.ease_in - dt / 14)
            m = g.mate
            if g.ease_in == 0 and not (m.state == HOVER and m.ease_in < 0.5 and m.bold < g.bold) and m.state not in (DIVE, OUT):
                g.wait -= dt
                if g.wait <= 0:
                    return self._go_in(g, hole, False)
        elif worry > 0:
            g.ease_in += (min(g.ease_in, 1 - 0.95 * worry) - g.ease_in) * dt / 0.45
        else:
            g.ease_in = min(1.0, g.ease_in + dt * g.eager / 38)
            g.wait = 2 + 14 * g.bold
        # which way: up the stream, each a little otherwise, and slowly looking about
        look = 0.20 * math.sin(g.w[3] * self.t + g.ph[3]) + 0.22 * math.sin(g.w[4] * self.t + g.ph[4])
        if flow > 0.012:                                    # at slack water it stays as it is; the tide's turn takes it a few seconds
            g.face = wrap(g.face + max(-0.5, min(0.5, wrap(math.atan2(-cx, cz) - g.face))) * dt * 1.6)
        yaw = g.face + look
        lean = g.lean + 0.10 * math.sin(g.w[1] * self.t + g.ph[2])
        x, y, z = self._post(g, hole, g.face)
        stiff, top, quick = 2.4, 1.4, 3.6
        # a bite: at something a few centimetres off, and back by degrees
        if g.bite >= 0:
            g.bite += dt
            bx, by, bz, far = g.to
            if g.bite < 0.26:
                x, y, z = x + bx, y + by, z + bz
                stiff, top, quick = 13.0, 7.0, 15.0
                yaw, lean = math.atan2(bx, -bz), math.asin(max(-0.9, min(0.9, by / far)))
            elif g.bite > 1.1:
                g.bite = -1.0
            else:
                stiff = 1.7
        elif self.t > g.next_bite and g.ease_in > 0.55 and worry < 0.3 and not dark:
            far, a, b = rng.uniform(0.018, 0.055), yaw + rng.normal(0, 0.55), math.radians(rng.uniform(-15, 50))
            to = far * math.sin(a) * math.cos(b), far * math.sin(b), -far * math.cos(a) * math.cos(b), far
            m = g.mate
            clear = m.state != HOVER or math.dist((x + to[0], y + to[1], z + to[2]), (m.x, m.y, m.z)) > 1.0 * g.L
            if clear and self._free(hole, x + to[0], z + to[2]):
                g.bite, g.to = 0.0, to
            g.next_bite = self.t + min(16.0, rng.exponential(3.6 / g.eager)) + 0.7
        # room for the mate
        m = g.mate
        if m.state != IN:
            dx, dy, dz = g.x - m.x, g.y - m.y, g.z - m.z
            r = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6
            if r < 1.15 * g.L:
                k = (1.15 * g.L - r) / r
                x, y, z = x + dx * k, y + dy * k, z + dz * k
        ax, ay, az = (stiff * stiff * (q - p) - 2 * stiff * v for q, p, v in ((x, g.x, g.vx), (y, g.y, g.vy), (z, g.z, g.vz)))
        a = math.sqrt(ax * ax + ay * ay + az * az)
        if a > top:
            ax, ay, az = ax * top / a, ay * top / a, az * top / a
        g.vx, g.vy, g.vz = g.vx + ax * dt, g.vy + ay * dt, g.vz + az * dt
        g.x, g.y, g.z = g.x + g.vx * tick, g.y + g.vy * tick, g.z + g.vz * tick
        self._turn(g, yaw, lean + max(-0.25, min(0.35, 2.2 * g.vy)), quick, dt, tick)
        rel = math.sqrt((g.vx - cx * 0.6) ** 2 + g.vy ** 2 + (g.vz - cz * 0.6) ** 2) / g.L
        amp = min(0.75, 0.16 + 0.12 * rel + 0.03 * a)
        g.amp += (amp - g.amp) * dt / 0.10
        g.pamp += (0.62 - g.pamp) * dt / 0.2
        g.beat = g.tempo * (2.2 + 1.5 * rel + 0.5 * min(a, 7.0))
        g.phase += tick * g.beat
        g.pect += tick * g.tempo * 4.6
        sway = 0.10 * math.sin(g.w[2] * self.t + g.ph[1])
        self._bend(g, (0.05 * g.rate + 0.4 * sway, 0.08 * g.rate + sway, 0.05 * g.rate + sway), dt / 0.06)

    def _free(self, hole: Hole, x, z) -> bool:
        return math.hypot(x - hole.at[0], z - hole.at[2]) < 0.15

    def _turn(self, g: Goby, yaw, pitch, quick, dt, tick=None) -> None:
        tick = tick or dt
        a = quick * quick * wrap(yaw - g.yaw) - 2 * quick * g.rate
        a = max(-160.0, min(160.0, a))
        g.rate = max(-14.0, min(14.0, g.rate + a * dt))
        g.yaw = wrap(g.yaw + g.rate * tick)
        g.tip += (quick * quick * (pitch - g.pitch) - 2 * quick * g.tip) * dt
        g.pitch += g.tip * tick
        g.roll += (0.05 * g.rate - g.roll) * dt / 0.12

    def _bend(self, g: Goby, to, k) -> None:
        k = min(1.0, k)
        for i in range(3):
            g.c[i] += (max(-0.9, min(0.9, to[i])) - g.c[i]) * k

    # ------------------------------------------------------------------ into it
    def _go_in(self, g: Goby, hole: Hole, bolts: bool) -> None:
        """Head first: a curve from here to the mouth, then straight down the hole."""
        p0, m, ax = np.array([g.x, g.y, g.z]), np.array(hole.mouth), np.array(hole.axis)
        far = float(np.linalg.norm(m - p0))
        t = np.linspace(0, 1, 17)[:, None]
        t0, t1 = (m + ax * 0.045 - p0) * 0.9, -ax * max(0.05, 0.9 * far)
        way = (2 * t**3 - 3 * t**2 + 1) * p0 + (t**3 - 2 * t**2 + t) * t0 + (3 * t**2 - 2 * t**3) * m + (t**3 - t**2) * t1
        way = np.vstack([way, m - ax * 0.5 * DEEP, m - ax * DEEP, m - ax * 2 * DEEP])
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]
        g.path = s.tolist(), way.tolist(), float(s[-2]), float(s[-4])       # .., to its place, to the mouth
        g.state, g.t, g.s, g.vs, g.bolts, g.scare, g.bite = DIVE, 0.0, 0.0, 0.0, bolts, -1.0, -1.0
        g.from_ = g.yaw, g.pitch, g.rate, g.vx, g.vy, g.vz
        g.k, g.roll_in, g.goal_yaw = 0, g.roll, None

    def _at(self, g: Goby, s):
        S, W = g.path[0], g.path[1]
        while g.k < len(S) - 2 and S[g.k + 1] <= s:
            g.k += 1
        k = g.k
        f = (s - S[k]) / (S[k + 1] - S[k])
        a, b = W[k], W[k + 1]
        return a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2])

    def _dive(self, g: Goby, hole: Hole, dt) -> None:
        S, W, end, mouth = g.path
        bolts = g.bolts
        T, top, push = (0.075, TOP_M_S, PUSH) if bolts else (0.9, 0.13, 0.35)
        lag = 0.022 if bolts else 0.35                      # it bends first, and goes when that opens
        brake = math.sqrt(max(0.0, 2 * (push * 0.9) * (end - g.s)))
        if g.t > lag:
            g.vs = min(g.vs + push * dt, top, brake + 0.02)
        g.s = min(g.s + g.vs * dt, end)
        x, y, z = self._at(g, g.s)
        y0, p0, r0, vx, vy, vz = g.from_
        tau = 0.05 if bolts else 0.3                        # what it was doing runs out
        run = tau * (1 - math.exp(-g.t / tau)) * max(0.0, 1 - g.s / mouth)
        was = g.x, g.y, g.z
        g.x, g.y, g.z = x + vx * run, y + vy * run, z + vz * run
        g.vx, g.vy, g.vz = ((q - p) / dt for q, p in zip((g.x, g.y, g.z), was))
        k = 0
        ahead = min(g.s + 0.45 * g.L, end)
        while k < len(S) - 2 and S[k + 1] <= ahead:
            k += 1
        a, b = W[k], W[k + 1]
        ax, ay, az = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        flat = math.hypot(ax, az)
        yaw, pitch = math.atan2(ax, -az), math.atan2(ay, flat)
        if flat < 0.12 * abs(ay):                           # straight down says nothing of which way
            yaw = hole.out + math.pi
        u = ease(g.t / T)
        turn = wrap(yaw - y0)
        if g.t < dt * 1.5:
            g.side_in = 1.0 if turn > 0 else -1.0
        if abs(turn) > 2.6 and turn * g.side_in < 0:        # it keeps to the side it began to
            turn += TAU * g.side_in
        g.goal_yaw = turn if g.goal_yaw is None else g.goal_yaw + max(-0.2, min(0.2, turn - g.goal_yaw))
        old = g.yaw
        g.yaw = wrap(y0 + g.goal_yaw * u)
        g.rate = wrap(g.yaw - old) / dt
        g.pitch = p0 + (pitch - p0) * u
        g.tip = 0.0
        g.roll = g.roll_in * (1 - u)
        hard = min(1.0, (abs(g.goal_yaw) + abs(pitch - p0)) / 1.8) * (0.55 if bolts else 0.10)
        c = g.side_in * hard * math.sin(math.pi * min(1.0, g.t / (1.5 * T)))
        self._bend(g, (0.8 * c, c, 0.7 * c), dt / (0.012 if bolts else 0.1))
        amp = (0.95 if g.s < mouth else 0.4) if bolts else 0.3
        g.amp += (amp - g.amp) * min(1.0, dt / 0.03)
        g.pamp += (0.0 - g.pamp) * min(1.0, dt / (0.03 if bolts else 0.3))
        g.phase += dt * (17 if bolts else 4)
        g.pect += dt * 4
        if g.s > end - 0.004:
            self._hide(g, not bolts)

    def _hide(self, g: Goby, asleep: bool) -> None:
        r, shy = self.rng, 1.35 - 0.7 * g.bold
        g.state, g.t, g.hidden, g.asleep, g.s, g.vs, g.scare = IN, 0.0, True, asleep, -DEEP, 0.0, -1.0
        g.until = float(np.clip(shy * 24 * math.exp(r.normal(0, 0.5)), 9, 150))       # an hour's quiet would be odd, so would a second's
        g.ease_in, g.bite, g.c = 0.0, -1.0, [0.0, 0.0, 0.0]

    def _inside(self, g: Goby, hole: Hole, dt, dark) -> None:
        if dark:
            g.asleep = True
            return
        if g.asleep:                                        # morning: in its own time
            g.asleep, g.t, g.until = False, 0.0, self.rng.uniform(8, 60) + 40 * (1 - g.bold)
        m = g.mate
        if g.t < g.until or hole.calm < 5 + 6 * (1 - g.bold):
            return
        if m.state == IN and m.bold > g.bold and not m.asleep or m.state in (OUT, DIVE) or m.state == HOVER and (m.t < 2.5 + 9 * (1 - g.bold) or m.ease_in < 0.08):
            return                                          # after the other, and not two in one mouth
        r = self.rng
        g.state, g.t, g.stage, g.until, g.hidden, g.new = OUT, 0.0, 0, r.uniform(4, 12) * (1.5 - 0.8 * g.bold), False, True
        g.s, g.vs = -DEEP, 0.0
        g.look = r.uniform(-0.6, 0.6)
        g.yaw, g.pitch, g.rate, g.tip, g.roll = hole.out, 1.05, 0.0, 0.0, 0.0
        g.pamp, g.amp, g.fold = 0.1, 0.1, 1.0
        self._along(g, hole)

    # ------------------------------------------------------------------ out of it by degrees
    def _along(self, g: Goby, hole: Hole) -> None:
        g.x, g.y, g.z = (m + a * g.s for m, a in zip(hole.mouth, hole.axis))

    def _out(self, g: Goby, hole: Hole, dt, dark) -> None:
        """Head up the hole: the head, half of it, all of it, waiting between; at any of these it may drop back."""
        steps = 0.008 + 0.35 * (0.075 - g.L), 0.036, 0.074
        goal, quick = steps[g.stage], 2.6
        if g.scare >= 0:
            g.scare -= dt
            if g.scare < 0:
                g.stage = -1
        if dark and g.stage >= 0:
            g.stage = -1
        if g.stage < 0:
            goal, quick = -DEEP, 16.0 if not dark else 2.0
        a = quick * quick * (goal - g.s) - 2 * quick * g.vs
        a = max(-14.0, min(0.6 if quick < 5 else 14.0, a))
        g.vs += a * dt
        g.s += g.vs * dt
        self._along(g, hole)
        ax = hole.axis
        g.vx, g.vy, g.vz = (q * g.vs for q in ax)
        free = ease((g.s + 0.01) / 0.07)                    # how far it can turn: not at all while the hole holds it
        look = math.sin(1.1 * g.t + g.look) * 0.5 + math.sin(0.43 * g.t + 2 * g.look) * 0.5
        self._turn(g, hole.out + (0.10 + 0.35 * free) * look, 1.05 - 0.25 * free, 4.0, dt)
        g.amp += (min(0.6, 0.10 + 3 * abs(g.vs)) - g.amp) * dt / 0.1
        g.pamp += (0.35 + 0.3 * free - g.pamp) * dt / 0.2
        g.phase += dt * (1.6 + 20 * abs(g.vs))
        g.pect += dt * 3.6
        self._bend(g, (0.05 * g.rate, 0.07 * g.rate, 0.04 * g.rate), dt / 0.08)
        if g.stage < 0:
            if g.s < -DEEP + 0.004:
                self._hide(g, dark)
        elif g.t > g.until and g.s > goal - 0.004:
            if hole.calm < 3:
                g.until = g.t + 2
            elif g.stage == 2:
                g.state, g.t, g.ease_in = HOVER, 0.0, 0.0
            else:
                g.stage += 1
                g.until = g.t + self.rng.uniform(1.2, 5.0) * (1.4 - 0.7 * g.bold) * (g.stage < 2)

    # ------------------------------------------------------------------ the tall fin
    def _fins(self, g: Goby, hole: Hole, dt) -> None:
        if g.state == HOVER:
            rest = 0.10 + 0.07 * math.sin(g.w[4] * self.t + g.ph[0])
            stir = hole.near < WARY
            g.flick += dt
            if g.flick > g.flick_T:
                g.next_flick -= dt * (2.2 if stir else 1.0)
                if g.next_flick <= 0:
                    if g.flicks <= 0:
                        g.flicks = 1 + int(self.rng.random() * 3.3)
                    g.flicks -= 1
                    g.flick, g.flick_T, g.flick_A = 0.0, self.rng.uniform(0.26, 0.40), self.rng.uniform(0.45, 0.85)
                    g.next_flick = self.rng.uniform(0.03, 0.25) if g.flicks else 0.8 + min(9.0, self.rng.exponential(3.0))
            pulse = 0.0
            if g.flick < g.flick_T:                         # down in a third of it, up in the rest
                pulse = g.flick_A * 0.5 * (1 - math.cos(TAU * (g.flick / g.flick_T) ** 0.65))
            to, tau = rest + pulse, 0.022 if pulse else 0.12
        elif g.state == OUT:
            to, tau = 1.0 - 0.85 * ease((g.s - 0.02) / 0.05), 0.15
        else:
            to, tau = 1.0, 0.022 if g.state == DIVE and g.bolts else 0.25
        g.fold += (to - g.fold) * min(1.0, dt / tau)

    # ------------------------------------------------------------------ the messages
    def _holes(self) -> np.ndarray:
        n = len(self.holes)
        up, yaw = np.array([h.up for h in self.holes]), np.array([h.out + math.pi for h in self.holes])
        nose, right = np.stack([np.sin(yaw), -np.cos(yaw)], 1), np.stack([np.cos(yaw), np.sin(yaw)], 1)
        flat = up[:, [0, 2]] / up[:, 1:2]
        z = np.zeros(n)
        return P.records(np.array([h.at for h in self.holes]), yaw, np.arctan(-(flat * nose).sum(1)), np.arctan((flat * right).sum(1)), z, z, z, z, z,
                         np.zeros((n, 3)), z.astype(np.uint8))

    def rows(self, first: int) -> np.ndarray:
        """ROSTER rows, the fish and then the holes; slots count on from ``first``."""
        r = np.zeros(self.n, P.ROST)
        k = len(self.all)
        r["slot"], r["species"], r["tint"] = first + np.arange(self.n), ID, 255
        r["variant"][k:] = 1
        r["scale"] = [g.L for g in self.all] + self.scales
        r["seed"] = [g.seed for g in self.all] + [977 * (i + 1) for i in range(len(self.scales))]
        return r

    def groups(self, first: int, water=None) -> list[tuple[int, int, np.ndarray]]:
        if not self.n:
            return []
        water = water or self.sea
        for i, g in enumerate(self.fish):
            x, y, z = g.x, g.y, g.z
            if water is not None:                           # the swell carries them a little, less and less towards the hole
                h = min(1.0, max(0.0, (y - self.holes[g.hole].mouth[1] - 0.05) / 0.15))
                sway = 0.09 * h * h * (3 - 2 * h) * water.height * math.cos(water.k * (water.dir[0] * x + water.dir[1] * z) - water.angle)
                x, z = x + sway * water.dir[0], z + sway * water.dir[1]
            sp, cp, sy, cy = math.sin(g.pitch / 2), math.cos(g.pitch / 2), math.sin(g.yaw / 2), math.cos(g.yaw / 2)
            sr, cr = math.sin(g.roll / 2), math.cos(g.roll / 2)
            q = cr * sp * sy - sr * cp * cy, -cr * sp * cy - sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy      # protocol.unreal_quat
            RECORD.pack_into(self.buffer, 32 * i, -100 * z, 100 * x, 100 * y, *(round(32767 * c) for c in q), int(g.phase % 1 * 65536) & 65535, int(g.pect % 1 * 65536) & 65535,
                                   byte(g.amp, 255), byte(g.pamp, 255), byte(g.fold, 127), g.hidden + 2 * g.new, *(round(127 * c) for c in g.c), 0)
            g.new = False
        return [(ID, first, np.frombuffer(bytes(self.buffer), P.REC))]

    def who(self) -> list[dict]:
        """As Anemones.who."""
        return [{"mesh": MESH, "scale": g.L, "variant": 0, "seed": (g.seed % 4096) / 4096} for g in self.all] + [
            {"mesh": MESH, "scale": scale, "variant": 1, "seed": 0.5} for scale in self.scales]

    def control_list(self) -> list[dict]:
        return [{"id": ID, "name": NAME, "mesh": MESH, "capacity": CAPACITY, "wpo_cm": 8}] if self.n else []


# ---------------------------------------------------------------------------------------------------- where a hole may be

def places(w, rubble: np.ndarray, rng, taken=()) -> list[tuple]:
    """Holes in the sand by a rock's foot, one in each window as far as there are such, 1.1 to 4 m behind the glass. The reef builder lays rubble on sand
    and nowhere else: where some lies about at the same height, it is sand."""
    terrain, n = w.terrain, 6000
    eyes = [(np.asarray(e), np.asarray(planes)) for e, planes in w.windows.sides]
    rubble = rubble[(rubble[:, 2] > -FAR_M - 0.6) & (rubble[:, 2] < -NEAR_M + 0.6)]
    if not len(rubble):
        return []
    p = rubble[rng.integers(len(rubble), size=n)] + np.c_[rng.uniform(-0.25, 0.25, n), np.full(n, 0.25), rng.uniform(-0.25, 0.25, n)]
    p = p[(p[:, 2] > -FAR_M) & (p[:, 2] < -NEAR_M)]
    p = p[w.windows.sees(p, -0.13)]
    for _ in range(9):                                      # straight down on to it
        p[:, 1] -= np.clip(terrain.distance(p), -0.1, 0.3)
    d, up = terrain.sample(p)
    flat = (np.abs(d) < 0.006) & (up[:, 1] > 0.95)
    p, up = p[flat], up[flat]
    if not len(p):
        return []
    # room to hover and to go in and out
    ring = np.array([[0.15 * math.sin(a), h, 0.15 * math.cos(a)] for a in np.arange(0, 6.2, TAU / 8) for h in (0.10, 0.20, 0.30)] + [[0, 0.40, 0]])
    keep = (terrain.distance(p[:, None] + ring) > 0.065).all(1)
    an = getattr(w, "anemones", None)
    if an is not None and an.n:
        keep &= (np.linalg.norm(p[:, None] - an.foot, axis=-1) > 1.3 * an.R + 0.35).all(1)
    for *q, r in taken:
        keep &= np.linalg.norm(p - q, axis=1) > r + 0.35
    p, up = p[keep], up[keep]
    seen = w.windows.shows(p + [0, 0.035, 0], terrain) & w.windows.shows(p + [0, 0.2, 0], terrain)
    p, up = p[seen], up[seen]
    keep = np.zeros(len(p), bool)                          # three bits of rubble about it, and none in its mouth
    for i in range(0, len(p), 500):
        q = p[i:i + 500, None] - rubble
        flat = np.hypot(q[..., 0], q[..., 2])
        keep[i:i + 500] = (((flat < 0.4) & (np.abs(q[..., 1]) < 0.06)).sum(1) >= 3) & (flat.min(1) > 0.055)
    p, up = p[keep], up[keep]
    if not len(p):
        return []
    # by a rock: over open sand the way to anything is the height itself
    side, out = terrain.sample(p + [0, 0.40, 0])
    foot = np.clip((0.40 - side) / 0.12, 0, 1) - np.clip((0.22 - side) / 0.1, 0, 1)      # beside it, not under it
    inside = np.stack([((p + [0, 0.1, 0] - e) @ planes.T).min(1) for e, planes in eyes])
    window = inside.argmax(0)
    out_way = np.where(np.hypot(out[:, 0], out[:, 2]) > 0.15, np.arctan2(out[:, 0], -out[:, 2]), rng.uniform(-math.pi, math.pi, len(p)))
    to_eye = np.array([e for e, _ in eyes])[window] - p
    shown = np.cos(out_way - np.arctan2(to_eye[:, 0], -to_eye[:, 2]))                   # of all these, one whose mouth can be seen into
    worth = 1.6 * foot + 1.5 * np.minimum(shown, 0.7) + 1.2 * np.clip((3.2 - (-p[:, 2])) / 2, 0, 1) + 0.25 * rng.random(len(p)) + 0.5 * np.clip(inside.max(0) / 0.4, 0, 1)
    holes: list[tuple] = []
    have: list[int] = []
    for _ in range(PAIRS):
        v = worth - np.array([10.0 * have.count(m) for m in range(len(eyes))])[window]
        for h in holes:
            v = np.where(np.linalg.norm(p - h[0], axis=1) < 1.2, -np.inf, v)
        k = int(np.argmax(v))
        if not np.isfinite(v[k]):
            break
        have.append(int(window[k]))
        holes.append((p[k] - [0, GRID_M, 0], up[k], float(out_way[k]) + rng.normal(0, 0.15)))
    return holes
