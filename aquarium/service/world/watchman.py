"""The watchman goby and its pistol shrimp: a burrow in open sand near the glass, one keeping watch, the other clearing out sand.

Neither swims the reef, so they are no animals of ``animals.py``: only rows in the STATE message (docs/AQUARIUM.md section 3), like the anemones.
Goby 65 (M_Fish: the record means what it means for a fish); shrimp 66 (M_Pistol), whose variant 1 is the burrow itself (M_Burrow):

| | shrimp | burrow |
|---|---|---|
| phase, amp | the gait; how far it steps | the pushed heap: how far out (0.5 = 60 mesh cm from 20 inside), how high |
| pect, pamp | the swimming legs; 1 = hands down before it, as a shovel | the plug that shuts it at night (0.5 = shut); how far the heap has slumped |
| k, bend | where the left and right feeler point, the tail curled under; how steeply the feelers rise | the heap aside, the spoil's place out and aside; its height |

What moves them: danger near the goby (its size, how it hunts, how fast it comes), the shrimp's own rate of digging, hunger, dusk and dawn. The shrimp
knows of the world only through the goby: one feeler lies on it, and a flick of its tail sends it in. No clock but their own, and nobody asks
where the windows are, except once, at the start, for the place and which way the mouth faces.

What is known, what is a guess, and the sources: aquarium/handover/small-animals.md.
"""
from __future__ import annotations

import json
import logging
import math
import os
import struct
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P

GOBY, SHRIMP = 65, 66
MESH = {GOBY: "/Game/Aquarium/Fish/watchman_goby", SHRIMP: "/Game/Aquarium/Fish/pistol_shrimp"}
BURROWS = 2                             # always so many rows; a burrow without a place is hidden
GOBY_M, SHRIMP_M, BURROW_M = 0.080, 0.037, 0.26         # the last as in tools/assets_watchman.py
WAVE = {"kind": "body", "half_amp": [0.0, -0.03, 0.13], "wavelengths_bl": 0.95}         # of the goby, for its material
TAU = 2 * math.pi

NEAR_M, FAR_M = 1.1, 3.0                # from the glass
ANGLE = math.radians(42), math.radians(56)      # between the way out and the way to the eye: the pair is seen from the side, the hole still open to view
RIPPLE_M = 0.018                        # as much from trough to crest within 15 cm, and no more
CLEAR_M = 0.15                          # free of rubble round the mouth
APART_M = 0.35                          # and so far from where somebody else lives

# the goby (its own frame of the burrow: x out of the mouth, y right, z up)
WATCH = 0.036, -0.0135, -0.17           # where its middle is, and its heading, on watch: the tail at the mouth, the way beside it left free
PEEP_X, HALF_X, DEEP_X = -0.027, 0.006, -0.105
HIDDEN_X = -0.088                       # further in than this it is out of sight
REST_PITCH = 0.13
WARY_M, BOLT_M = 1.3, 0.55              # GUESS: a hunter of menace 1 this near the goby: flicks; in
BIG_M, BIG_BOLT_M = 0.24, 0.09          # GUESS: and any other animal over 9 cm, from its body
HUNT_S = 90.0                           # hunger: about so long between mouthfuls of sand
LOOK_S = 7.0                            # and between small shifts of where it looks
IN_S, IN_SPREAD = 60.0, 0.6             # after a fright: half are out sooner than this (lognormal)
FLICK_HZ, FLICK_S = 8.0, 0.34

# the shrimp
SHOVES = 0.011, 0.024                   # metres a shove
DIG_S = 6.0, 26.0                       # from one outing to the next
LAG_S = 12.0, 50.0                      # after the goby is back on watch
S_DEEP, S_HIDDEN = -0.100, -0.082
STRIDE_M = 0.16 / 0.68 * SHRIMP_M       # the way walked in one turn of the gait (Shaders/pistol_move.hlsl)
REACH = 0.985 * SHRIMP_M                # from its middle to the heap before its hands
FEELER = 0.445 * SHRIMP_M, 0.034 * SHRIMP_M             # the root of a feeler: before its middle, beside it
FEEL_M = 0.047                          # as far out as it rests on the goby

log = logging.getLogger("aquarium.world")


def smooth(x: float) -> float:
    x = 0.0 if x < 0 else 1.0 if x > 1 else x
    return x * x * (3 - 2 * x)


def turn(a: float) -> float:
    return (a + math.pi) % TAU - math.pi


class Glide:
    """A value on its way: from where it is and as fast as it goes to rest at a goal, without a jerk (a quintic)."""
    __slots__ = ("x", "v", "a", "v0", "goal", "t", "T")

    def __init__(self, x: float):
        self.x = self.a = self.goal = x
        self.v = self.v0 = self.t = 0.0
        self.T = 0.0

    def to(self, goal: float, T: float) -> None:
        self.a, self.v0, self.goal, self.t, self.T = self.x, self.v, goal, 0.0, max(T, 1e-3)

    def step(self, dt: float) -> float:
        if self.T:
            self.t += dt
            T, s = self.T, self.t / self.T
            if s >= 1:
                self.x, self.v, self.T = self.goal, 0.0, 0.0
            else:
                c, w = self.goal - self.a, self.v0 * T
                c3, c4, c5 = 10 * c - 6 * w, -15 * c + 8 * w, 6 * c - 3 * w
                self.x = self.a + s * (w + s * s * (c3 + s * (c4 + s * c5)))
                self.v = (w + s * s * (3 * c3 + s * (4 * c4 + s * 5 * c5))) / T
        return self.x


# ---------------------------------------------------------------------------------------------------- the ground
def floor(x: float) -> float:
    """The sand's height down the middle of the way (from the mesh: tools/assets_watchman.ground_at, hole_at)."""
    return 0.0006 - 0.20 * max(-x - 0.030, 0.0) + 0.0020 * smooth((x + 0.006) / 0.014) + 0.0009 * smooth((x - 0.055) / 0.02)


def tiles(scene_dir) -> tuple[list[Path], dict]:
    """(the sand that is drawn, near the glass; reef.json). The distance grid is 12 cm to a cell, which leaves it 3 cm out."""
    scene_dir = Path(scene_dir)
    try:
        made = json.loads((scene_dir / "reef.json").read_text())
        near = {Path(o["asset"]).name: o["asset"] for o in made["objects"] if o.get("role") == "sand" and o["asset"].endswith(("_0.glb", "_1.glb"))}
        folder = Path(next(iter(near.values()))).parent
    except (OSError, KeyError, TypeError, ValueError, StopIteration):
        return [], {}
    for up in [scene_dir, *scene_dir.parents[:4]]:              # <workspace>/scene, or the published slot's own
        if (up / "assets" / folder).is_dir():
            return [up / "assets" / folder / n for n in sorted(near.keys() & set(os.listdir(up / "assets" / folder)))], made
    return [], made


def points(path: Path, lo=(-np.inf,) * 3, hi=(np.inf,) * 3) -> np.ndarray:
    """The places of a glTF binary's first mesh; none, and the file not read, when it lies outside that box."""
    with open(path, "rb") as f:
        n = struct.unpack("<I", f.read(20)[12:16])[0]
        js = json.loads(f.read(n))
        a = js["accessors"][js["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
        if (np.array(a["min"]) > hi).any() or (np.array(a["max"]) < lo).any():
            return np.zeros((0, 3))
        f.seek(28 + n + js["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0))
        p = np.frombuffer(f.read(12 * a["count"]), "<f4").reshape(-1, 3).astype(float)
    return p[((p >= lo) & (p <= hi)).all(1)]


def sites(scene_dir, windows, terrain, rng, taken=()) -> list[tuple[np.ndarray, np.ndarray]]:
    """At most one a window: (the mouth, the axes there as rows: out, right, up). Open sand with as little ripple as there is, near the glass,
    nothing before it."""
    files, made = tiles(scene_dir)
    if not files:
        return []
    sand = np.concatenate([points(f, (-9, -9, -FAR_M - 0.4), (9, 9, -NEAR_M + 0.3)) for f in files])
    sand = sand[np.argsort(sand[:, 0])]
    things = [(np.array(o["unreal"]["location_cm"], float)[[1, 2, 0]] * [0.01, 0.01, -0.01], o.get("radius", 0.0)) for o in made["objects"] if o.get("role") not in ("sand", "rock")]
    things += [(np.array(f["pos"], float), 1.5 * f.get("radius", 0.2)) for f in made["features"] if f["kind"] == "anemone"]
    at, wide = np.array([t[0] for t in things]).reshape(-1, 3), np.array([t[1] for t in things])
    out = []
    for e, planes in windows.sides:
        p = sand[(sand[:, 2] < -NEAR_M) & (sand[:, 2] > -FAR_M)]
        inside = (p - e) @ planes.T                             # from each edge of the picture: some water below it and beside
        flat = np.abs(planes[:, 1]) > np.abs(planes[:, 0])
        p = p[(inside[:, flat].min(1) > 0.035) & (inside[:, ~flat].min(1) > 0.24)] if len(p) else p
        p = p[np.unique(np.round(p[:, [0, 2]] / 0.035), axis=0, return_index=True)[1]] if len(p) else p
        p = p[windows.shows(p + [0, 0.02, 0], terrain)] if len(p) else p
        p = p[terrain.distance(p + [0, 0.25, 0]) > 0.16] if len(p) else p
        ranked = []
        for q in p:
            near = sand[slice(*np.searchsorted(sand[:, 0], (q[0] - 0.15, q[0] + 0.15)))]
            near = near[((near - q)[:, [0, 2]] ** 2).sum(1) < 0.15 ** 2]
            if len(near) < 25:
                continue
            c = near.mean(0)
            w, v = np.linalg.eigh(np.cov((near - c).T))
            up = v[:, 0] if v[1, 0] > 0 else -v[:, 0]
            rough = np.ptp((near - c) @ up)
            if up[1] > 0.945 and rough < RIPPLE_M and 0.3 * w[1] > w[0]:         # 19 degrees
                ranked.append((-q[2] + 60 * rough + rng.uniform(0, 0.1), len(ranked), q, c, up, near))
        for _, _, q, c, up, near in sorted(ranked):
            if any(np.linalg.norm(q - o) < 1.0 for o, _ in out) or any(np.linalg.norm(q - o) < r + APART_M for *o, r in taken):
                continue
            eye = e - q
            eye -= up * (eye @ up)
            eye /= np.linalg.norm(eye)
            a, side = rng.uniform(*ANGLE), np.cross(eye, up)
            f = eye * math.cos(a) + side * math.sin(a)
            if eye @ np.cross(f, up) < 0:                       # the viewer on its right, where the shrimp comes and goes
                f = eye * math.cos(a) - side * math.sin(a)
            r = np.cross(f, up)
            # no ripple comes through the way: the mound lies on top of them
            d = near - q
            on = (np.abs(d @ f) < 0.13) & (np.abs(d @ r) < 0.07)
            mouth = q + up * (((near - q) @ up)[on].max() - 0.0022)
            d = at - mouth
            x, y, h = d @ f, d @ r, d @ up
            by = np.hypot(np.maximum(np.abs(x) - 0.07, 0), y) - wide
            fore, beside = d @ eye, np.abs(d @ np.cross(eye, up)) - wide
            if ((by < CLEAR_M) & (np.abs(h) < 0.4 + wide)).any() or ((fore > 0.1) & (fore < 1.0) & (beside < 0.10) & (h > -0.03) & (h < 0.3)).any():
                continue
            if windows.shows(mouth + np.array([-0.05 * f + 0.045 * up, 0.075 * f + 0.02 * up, 0.03 * f + 0.015 * up]), terrain).all():
                out.append((mouth, np.stack([f, r, up])))
                break
    return out


# ---------------------------------------------------------------------------------------------------- one pair
ON, FLED, SHUT = range(3)               # on watch or on its way there; in for a fright; in for the night


class Pair:
    def __init__(self, mouth, axes, rng, night: float):
        self.mouth, self.axes, self.rng, self.t = np.asarray(mouth, float), np.asarray(axes, float), rng, 0.0
        m = np.stack([P.C @ a for a in self.axes], 1)
        self.quat = _quat(m)
        self.plain = [tuple(a) for a in (*self.axes.tolist(), self.mouth.tolist())]
        self.at = self.mouth + self.axes[2] * 0.02
        self.nerve = rng.uniform(0.85, 1.2)
        self.dusk = rng.uniform(0.30, 0.55)                     # how dark it is when they go in
        self.gx, self.gy, self.gyaw, self.gpitch = Glide(WATCH[0]), Glide(WATCH[1]), Glide(WATCH[2]), Glide(REST_PITCH)
        self.gk = [0.0, 0.0, 0.0]                               # the bend of its back
        self.gphase, self.gamp, self.gpect, self.gpamp = rng.random(), 0.0, rng.random(), 0.0
        self.flick_t, self.flicks = -9.0, 0
        self.level, self.level_t = 0.0, -9.0                    # the danger, and when it last was one
        self.state, self.plan, self.until = ON, [], 0.0
        self.eat, self.shift = rng.exponential(HUNT_S), rng.exponential(LOOK_S)
        self.settled = True                                     # it has got to its post
        self.lean = [Drift3(rng) for _ in range(2)]
        # the shrimp
        self.sx, self.sy, self.syaw = Glide(S_DEEP), Glide(0.006), Glide(0.0)
        self.push, self.curl = Glide(1.0), Glide(0.0)
        self.sphase, self.samp, self.sbeat = rng.random(), 0.0, rng.random()
        self.feel, self.rise = [0.0, 0.0], 0.05
        self.moves: list = []                                   # what is left of this outing: (how, value, seconds)
        self.wait = rng.uniform(2, 10)
        self.out = False
        self.way = 0.1
        # the sand
        self.heap = [-0.05, 0.006, 0.0, 0.0]                    # out, aside, height, slump
        self.high = Glide(0.0)
        self.spoil = [0.090, 0.016, 0.5]                        # what lies at the end of the way
        self.carried = False
        self.plug = Glide(0.0)
        if night > self.dusk:
            self.state, self.until = SHUT, 0.0
            self.plug = Glide(1.0)
            self._in(DEEP_X)

    # ------------------------------------------------------------------ the goby
    def _in(self, x: float) -> None:
        for g, v in ((self.gx, x), (self.gy, -0.004), (self.gyaw, 0.0), (self.gpitch, 0.0)):
            g.x = g.goal = v
            g.v = g.T = 0.0

    def danger(self, level: float) -> None:
        """How bad what is near is: 1 = it says so with its tail, 2 = in."""
        self.level = level
        if level >= 1:
            self.level_t = self.t
        if self.state != ON:
            return
        if level >= 2:
            self.flee(True)
        elif level >= 1 and self.t > self.flick_t + FLICK_S + self.next_flick:
            self._flick()

    next_flick = 0.0

    def _flick(self) -> None:
        if self.gx.x < HALF_X - 0.01 or self.gx.T and abs(self.gyaw.goal - self.gyaw.x) > 0.8:
            return
        self.flick_t, self.next_flick = self.t, self.rng.uniform(0.7, 3.0) / max(self.level, 0.5)
        self.recall = self.t + self.rng.uniform(0.07, 0.14)     # the feeler has felt it

    recall = math.inf

    def flee(self, fright: bool, night: bool = False) -> None:
        """Round, away from the shrimp's side, and in head first; at dusk the same, unhurried."""
        rng = self.rng
        self.state = SHUT if night else FLED
        if self.gx.x < 0.018:                                   # not all of it is out: it draws back
            T = 0.22 if fright else 0.9
            self.plan = []
            self.gx.to(DEEP_X, T * 1.6)
            self.gyaw.to(0.0, T)
        else:
            T = rng.uniform(0.15, 0.19) if fright else rng.uniform(0.9, 1.3)
            self.gyaw.to(-math.pi, T)
            self.gpitch.to(0.02, T)
            self.gk = [0.0, 0.0, 0.0]
            self.gx.to(max(self.gx.x - 0.002, 0.026), 0.8 * T)
            self.gy.to(self.gy.x - 0.004, 0.8 * T)
            self.plan = [(self.t + 0.62 * T, "dive", 0.42 if fright else 1.7)]
            if fright:
                self.gy.to(self.gy.x - 0.004, 0.8 * T)
        self.recall = self.t if fright else self.recall
        near = rng.lognormal(math.log(IN_S), IN_SPREAD)
        self.until = self.t + min(max(near, 15.0), 420.0) if fright else self.t + rng.uniform(20, 70)

    def _goby(self, dt: float, night: float) -> None:
        t, rng = self.t, self.rng
        while self.plan and self.plan[0][0] <= t:
            _, what, v = self.plan.pop(0)
            if what == "dive":
                self.gx.to(DEEP_X, v)
                self.gy.to(-0.0065, 0.5 * v)
                self.gpitch.to(-0.10, 0.5 * v)
            elif what == "x":
                T = max(0.32, abs(v - self.gx.x) / 0.055)
                self.gx.to(v, T)
                k = smooth((v + 0.02) / (WATCH[0] + 0.02))
                self.gy.to(-0.004 + (WATCH[1] + 0.004) * k + rng.normal(0, 0.0008), T)
                self.gyaw.to(WATCH[2] * k + rng.normal(0, 0.05) * k, 1.15 * T)
                self.gpitch.to(REST_PITCH * smooth((v + 0.03) / 0.05), T)
            elif what == "watch":
                self.settled = True
                self.wait = rng.uniform(*LAG_S)
            elif what == "up":
                self.gpitch.to(REST_PITCH, 0.45)
                self.gx.to(WATCH[0] + rng.normal(0, 0.002), 0.9)
        if self.state == ON:
            if night > self.dusk:
                if not self.out and self.settled:               # the shrimp is in already
                    self.flee(False, night=True)
                    self.plan.append((t + rng.uniform(25, 70), "shut", 0))
                self.recall = min(self.recall, t + 1.0) if self.out else self.recall
            elif self.settled and not self.plan and not self.gx.T:
                self._idle(dt)
        elif self.state == FLED:
            # not while anything stirs outside; the shrimp has made room for it inside
            if t > self.until and self.level < 0.7 and t > self.level_t + 6 and night < self.dusk and self.sx.x < S_HIDDEN and self.gx.T == 0:
                self._come_out()
            elif night > self.dusk and self.gx.T == 0 and self.plug.goal == 0 and t > self.until:
                self.state = SHUT
        if self.state == SHUT and self.gx.T == 0 and not self.plan:
            if night > self.dusk and self.plug.goal == 0:
                self.plug.to(1.0, rng.uniform(60, 100))
            elif night < self.dusk - 0.06 and self.plug.goal == 1:
                self.plug.to(0.0, rng.uniform(40, 70))
                self.until = t + self.plug.T + rng.uniform(10, 60)
            elif self.plug.goal == 0 and not self.plug.T and t > self.until:
                self.state = FLED
        # its back: what a turn takes, the shift of its tail with the water, the flick
        x, y, yaw, pitch = self.gx.step(dt), self.gy.step(dt), self.gyaw.step(dt), self.gpitch.step(dt)
        rate = self.gyaw.v
        want = max(-1.0, min(1.0, 0.055 * rate))
        lazy = self.lean[0](t) if self.state == ON else 0.0
        s = (t - self.flick_t) / FLICK_S
        beat = math.sin(TAU * FLICK_HZ * (t - self.flick_t)) * math.sin(math.pi * s) if 0 < s < 1 else 0.0
        goal = (0.8 * want, want + 0.10 * lazy + 0.18 * beat, 0.8 * want + 0.26 * lazy + 0.75 * beat)
        a = min(1.0, dt / 0.022)
        self.gk = [k + (g - k) * a for k, g in zip(self.gk, goal)]
        speed = math.hypot(self.gx.v, self.gy.v)
        self.gamp += (min(1.0, speed / 0.16) - self.gamp) * min(1.0, dt / 0.04)
        self.gphase = (self.gphase + dt * min(3.0 + 30 * speed, 16.0)) % 1.0
        self.gpamp += ((0.45 if self.gx.T or self.gyaw.T else 0.07) - self.gpamp) * min(1.0, dt / 0.15)
        self.gpect = (self.gpect + dt * (3.2 if self.gx.T else 0.45)) % 1.0

    def _come_out(self) -> None:
        """Its head first, for a while; then half of it; then to its post."""
        rng, t = self.rng, self.t
        self._in(DEEP_X)                                        # it has turned round inside
        a = t + rng.uniform(4, 14)
        b = a + rng.uniform(3, 11)
        self.plan = [(t, "x", PEEP_X + rng.uniform(-0.003, 0.003)), (a, "x", HALF_X + rng.uniform(-0.006, 0.006)), (b, "x", WATCH[0] + rng.normal(0, 0.002)), (b + 1.2, "watch", 0)]
        self.state, self.settled = ON, False

    def _idle(self, dt: float) -> None:
        rng = self.rng
        self.eat -= dt
        self.shift -= dt
        if self.shift < 0:                                      # it looks another way, a hop on its fins
            self.shift = rng.exponential(LOOK_S) + 1.0
            self.gyaw.to(max(-0.42, min(-0.06, WATCH[2] + rng.normal(0, 0.10))), rng.uniform(0.28, 0.5))
            if rng.random() < 0.35:
                self.gx.to(WATCH[0] + rng.normal(0, 0.0028), 0.5)
                self.gy.to(WATCH[1] + rng.normal(0, 0.0009), 0.5)
        elif self.eat < 0 and self.level < 0.5:                 # a mouthful of sand, sifted
            self.eat = rng.exponential(HUNT_S) + 10
            self.gx.to(WATCH[0] + rng.uniform(0.008, 0.016), 0.42)
            self.gpitch.to(-0.20, 0.42)
            self.plan = [(self.t + 0.42 + rng.uniform(0.25, 0.6), "up", 0)]

    # ------------------------------------------------------------------ the shrimp
    def lane(self, x: float) -> float:
        """How far to the right of the middle its way runs."""
        return 0.0075 + 0.0070 * smooth((x + 0.006) / 0.042) + self.way * max(x - 0.012, 0.0)

    def _outing(self) -> None:
        rng = self.rng
        self.way = rng.uniform(0.0, 0.22)
        end = rng.uniform(0.030, 0.050)
        x = S_DEEP + 0.016                                      # in the dark, where nobody sees it take up its load
        self.sx = Glide(x)
        self.moves = []
        self.moves.append(("push", 1.0, 0.0))
        while x < end - 0.004:
            d = min(rng.uniform(*SHOVES), end - x)
            d = d if end - x - d > 0.006 else end - x
            x += d
            self.moves.append(("x", x, max(0.42, d / rng.uniform(0.026, 0.038))))
            self.moves.append(("hold", 0, rng.uniform(0.03, 0.30)))
        self.moves += [("drop", 0, 0.35), ("hold", 0, rng.uniform(0.3, 1.2))]
        if rng.random() < 0.45:                                 # it stays to pick over the sand
            self.moves += [("hold", 0, rng.uniform(1.5, 6.0))]
        for part in (0.55, 0.0):
            self.moves.append(("x", S_DEEP + (x - S_DEEP) * part, rng.uniform(0.9, 1.3)))
            self.moves.append(("hold", 0, rng.uniform(0.0, 0.12)))
        self.heap = [self.sx.x + REACH, self.lane(self.sx.x), 0.0, 0.0]
        self.high = Glide(rng.uniform(0.0045, 0.0068))
        self.carried, self.out, self.busy = True, True, 0.0

    busy = 0.0

    def _shrimp(self, dt: float) -> None:
        t, rng = self.t, self.rng
        if self.out and t >= self.recall:                       # the tail has flicked: in, backwards, at once
            d = self.sx.x - S_DEEP
            hurry = 0.16 + d / 0.42
            self.moves = []
            self.sx.to(S_DEEP, hurry)
            self.curl.to(0.45, 0.09)
            self.push.to(0.55, 0.12)
            self.recall, self.busy = math.inf, hurry
            if self.carried:
                self._drop()
            self.moves = [("curl", 0.0, 0.3)]
        elif t >= self.recall:
            self.recall = math.inf
        if self.out:
            self.busy -= dt
            while self.busy <= 0:
                if not self.moves:
                    self.out = False
                    self.wait = rng.uniform(*DIG_S) + (rng.uniform(25, 90) if rng.random() < 0.12 else 0.0)
                    break
                how, v, T = self.moves.pop(0)
                if how == "x":
                    self.sx.to(v, T)
                elif how == "push":
                    self.push.to(v, max(T, 0.2))
                elif how == "drop":
                    self._drop()
                    self.push.to(0.25, 0.45)
                elif how == "curl":
                    self.curl.to(v, T)
                self.busy = T
        else:
            self.wait -= dt
            calm = self.state == ON and self.settled and self.level < 0.8 and t > self.level_t + 3 and abs(self.gyaw.x) < 0.6 and self.gx.x > 0.025
            if self.wait <= 0 and calm and not self.high.T and self.plug.goal == 0:
                self._outing()
        self.spoil[2] += (0.35 - self.spoil[2]) * dt / 240.0    # the water levels it by and by
        if not self.out and not self.sx.T:                      # it is deep in the hole; what it left outside settles
            if self.heap[3] < 1.0 or self.high.T:
                self.heap[3] = min(1.0, self.heap[3] + dt / 1.5)
                self.high.step(dt)
            return
        x, v = self.sx.step(dt), self.sx.v
        y = self.lane(x)
        self.sy.v = (y - self.sy.x) / dt
        self.sy.x = y
        self.syaw.x = math.atan((self.lane(x + 0.004) - self.lane(x - 0.004)) / 0.008)
        self.push.step(dt)
        self.curl.step(dt)
        fast = abs(v) > 0.11
        self.samp += ((0.0 if fast else min(1.0, abs(v) / 0.007)) - self.samp) * min(1.0, dt / 0.07)
        self.sphase = (self.sphase + v * dt / STRIDE_M * (0.0 if fast else 1.0)) % 1.0
        self.sbeat = (self.sbeat + dt * (1.9 + 25 * min(abs(v), 0.05))) % 1.0
        # the sand goes with its hands until it lets go
        if self.carried:
            c, s = math.cos(self.syaw.x), math.sin(self.syaw.x)
            self.heap[0], self.heap[1] = x + REACH * c, y + REACH * s
        else:
            self.heap[3] = min(1.0, self.heap[3] + dt / 1.5)
        self.high.step(dt)
        self._feelers(dt, x, y)

    def _drop(self) -> None:
        """It lets go: the heap slumps into what lies there already."""
        self.carried = False
        self.high.to(0.0, 2.4)
        near = smooth((self.heap[0] - 0.045) / 0.03)
        self.spoil[2] = min(1.0, self.spoil[2] + 0.16 * near)

    ahead = 0.010

    def _feelers(self, dt: float, x: float, y: float) -> None:
        """The left one on the goby wherever it is within reach; the right one feels about. In the hole both lie forward."""
        c, s = math.cos(self.syaw.x), math.sin(self.syaw.x)
        rx, ry = x + FEELER[0] * c + FEELER[1] * s, y + FEELER[0] * s - FEELER[1] * c
        free = smooth((x + 0.030) / 0.030)
        gc, gs, gx, gy = math.cos(self.gyaw.x), math.sin(self.gyaw.x), self.gx.x, self.gy.x
        u, v = (rx - gx) * gc + (ry - gy) * gs, (ry - gy) * gc - (rx - gx) * gs
        far = math.sqrt(max(FEEL_M ** 2 - (v - 0.005) ** 2, 1e-6))              # along the flank, so that the end of the feeler lies on it:
        u = min(u + far, 0.008) if u < self.ahead else max(u - far, -0.036)     # forward, or back once the shrimp is level with its head
        tx, ty = gx + u * gc - 0.004 * gs, gy + u * gs + 0.004 * gc
        there = math.hypot(tx - rx, ty - ry)
        tap = 0.05 * math.sin(TAU * 1.3 * self.t) * max(0.0, self.lean[1](0.7 * self.t))
        on = free if there < 0.054 and gx > -0.03 else 0.0
        yaw = turn(math.atan2(ty - ry, tx - rx) - self.syaw.x) + tap
        left = on * yaw + (free - on) * (-0.5 + 0.25 * self.lean[0](1.3 * self.t)) - 0.06 * (1 - free)
        right = free * (0.75 + 0.45 * self.lean[1](1.7 * self.t)) + 0.06 * (1 - free)
        a = min(1.0, dt / 0.16)
        self.feel[0] += (left - self.feel[0]) * a
        self.feel[1] += (right - self.feel[1]) * a
        self.ahead = 0.002 if left < -1.5 else 0.010
        self.rise += (0.02 + 0.05 * free - self.rise) * a

    # ------------------------------------------------------------------ a tick
    def step(self, dt: float, night: float) -> None:
        self.t += dt
        self._goby(dt, night)
        self._shrimp(dt)
        self.plug.step(dt)

    def world(self, x: float, y: float, z: float) -> np.ndarray:
        return self.mouth + self.axes[0] * x + self.axes[1] * y + self.axes[2] * z

    def goby_height(self) -> float:
        """Its middle: on the two pelvic fins and the tail's lower edge, or in the hole, whichever holds it up."""
        p, x = self.gpitch.x, self.gx.x
        s = math.sin(p)
        up = max(0.0134 - 0.0176 * s, 0.0058 + 0.040 * s) + 0.0030 - 0.0004
        lift = 0.0035 * min(1.0, abs(self.gyaw.v) / 9.0)        # off its fins in a turn
        k = smooth((x + 0.012) / 0.030)
        return (up + lift) * k + (0.0116 - 0.20 * max(-x - 0.030, 0.0)) * (1 - k)

    def rows(self) -> list[tuple]:
        """(goby, shrimp, burrow), each: hidden, place in this frame, heading, pitch, phase, amp, pect, pamp, bend, k."""
        x, y = self.gx.x, self.gy.x
        goby = (x < HIDDEN_X, x, y, self.goby_height(), self.gyaw.x, self.gpitch.x, self.gphase, 0.85 * self.gamp, self.gpect, self.gpamp, 0.0, self.gk)
        x, y = self.sx.x, self.sy.x
        z = 0.165 * SHRIMP_M + floor(x - 0.002)
        shrimp = (x < S_HIDDEN, x, y, z, self.syaw.x, math.atan((floor(x + 0.006) - floor(x - 0.010)) / 0.016), self.sphase, self.samp, self.sbeat, self.push.x,
                  self.rise, (self.feel[0] / math.pi, self.feel[1] / math.pi, self.curl.x))
        cm = 100 / BURROW_M
        h, q = self.heap, self.spoil
        sand = (False, 0.0, 0.0, 0.0, 0.0, 0.0, min(max((h[0] * cm + 20) / 120, 0.0), 0.5), self.high.x * cm / 6, 0.5 * self.plug.x, h[3],
                q[2], (h[1] * cm / 20, q[0] * cm / 50, q[1] * cm / 20))
        return [goby, shrimp, sand]


class Drift3:
    """A slow wander between -1 and 1."""

    def __init__(self, rng):
        self.w, self.p = [TAU / k for k in rng.uniform((3.1, 5.7, 11.0), (4.3, 8.0, 17.0))], rng.uniform(0, TAU, 3).tolist()

    def __call__(self, t: float) -> float:
        w, p = self.w, self.p
        return 0.4 * math.sin(w[0] * t + p[0]) + 0.35 * math.sin(w[1] * t + p[1]) + 0.25 * math.sin(w[2] * t + p[2])


def _quat(m: np.ndarray) -> tuple:
    """x y z w of a rotation matrix."""
    from aquarium.service.world.anemones import quat
    return tuple(float(v) for v in quat(m))


def _posed(q: tuple, yaw: float, pitch: float) -> tuple:
    """The burrow's attitude, then a heading (+ to the right) and a pitch (+ nose up) in it."""
    sy, cy, sp, cp = math.sin(yaw / 2), math.cos(yaw / 2), math.sin(-pitch / 2), math.cos(pitch / 2)
    bx, by, bz, bw = -sy * sp, cy * sp, sy * cp, cy * cp        # about z, after about y
    ax, ay, az, aw = q
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


RECORD = struct.Struct("<3f4h2H2BbB4b")                          # protocol.REC, the quick way
NOBODY = RECORD.pack(0, 0, 0, 0, 0, 0, 32767, 0, 0, 0, 0, 0, P.HIDDEN, 0, 0, 0, 0)


def _u8(v: float) -> int:
    return 0 if v <= 0 else 255 if v >= 1 else int(v * 255 + 0.5)


def _i8(v: float) -> int:
    return 127 if v >= 1 else -127 if v <= -1 else round(v * 127)


# ---------------------------------------------------------------------------------------------------- all of them
class Watchmen:
    @classmethod
    def load(cls, scene_dir, seed: int, night: float = 0.0, windows=None, terrain=None, taken=()) -> "Watchmen":
        """Without ``windows`` nobody is placed: enough for the roster, which is the same wherever they live. A scene whose sand is not to
        be found has none at all."""
        if not tiles(scene_dir)[0]:
            return cls([], seed, night, there=False)
        rng = np.random.default_rng([seed, 23])
        found = sites(scene_dir, windows, terrain, rng, taken)[:BURROWS] if windows is not None else []
        if windows is not None:
            log.info("watchman gobies: %d burrows at %s", len(found), [np.round(m, 2).tolist() for m, _ in found])
        return cls(found, seed, night)

    def __init__(self, places, seed: int, night: float = 0.0, there: bool = True):
        self.n = BURROWS if there else 0
        rng = np.random.default_rng([seed, 24])
        self.scale = GOBY_M * rng.uniform(0.92, 1.08, BURROWS), SHRIMP_M * rng.uniform(0.95, 1.05, BURROWS)
        self.seed = rng.integers(1, 2**32, 3 * BURROWS, dtype=np.uint32)
        self.pairs = [Pair(m, a, np.random.default_rng([seed, 25, i]), night) for i, (m, a) in enumerate(places)] if there else []
        self.at = [p.at.tolist() for p in self.pairs]
        self.last: list = [None] * BURROWS                      # who was near at the last look, and how far
        self.fresh = True

    # ------------------------------------------------------------------ what is about
    def live(self, w, dt: float) -> None:
        """A step of dt seconds of the world (settled.py). Its turn is the odd ticks."""
        if not self.pairs:
            return
        if w.tick % 6 == 3:
            a = w.animals
            self.look(w.tick // 6 % 2, a.pos, a.L, w.school.menace, a.flown & ~w.school.sits, a.active, 12 * w.dt)
        self.step(dt, w.night.level)

    def spots(self) -> np.ndarray:
        """The mouth of each burrow, and the sand before it on which the two are about."""
        return np.array([[*p.world(0.03, 0.0, 0.02), 0.15] for p in self.pairs]).reshape(-1, 4)

    def look(self, i: int, pos: np.ndarray, length: np.ndarray, menace: np.ndarray, crowd: np.ndarray, active: np.ndarray, dt: float) -> None:
        """What pair i has about it. Of every slot of the cast: place, length, menace (school.py), whether it belongs to a big school passing by,
        whether it is there at all. dt: since this pair's last look."""
        if i >= len(self.pairs):
            return
        p, (x, y, z), was = self.pairs[i], self.at[i], self.last[i]
        k = np.flatnonzero(np.abs(pos[:, 0] - x) < 1.7)
        k = k[active[k] & ((menace[k] > 0) | (length[k] > 0.09))]
        far = np.sqrt((pos[k, 0] - x) ** 2 + (pos[k, 1] - y) ** 2 + (pos[k, 2] - z) ** 2)
        k, far = k[far < 1.7], far[far < 1.7]
        self.last[i] = k, far
        if not len(k):
            p.danger(0.0)
            return
        come = np.zeros(len(k))                                 # how fast each comes on; nothing for one that was not here before
        if was is not None and len(was[0]):
            j = np.minimum(np.searchsorted(was[0], k), len(was[0]) - 1)
            come = np.where(was[0][j] == k, np.clip((was[1][j] - far) / dt, 0, 3), 0.0)
        m, L = np.sqrt(np.maximum(menace[k], 0)), np.maximum(length[k] - 0.15, 0)
        gap = np.maximum(far - 0.35 * length[k], 0.01)
        # what comes on fast counts from further off; a big school going by counts for less
        keen = (1 + 0.9 * np.clip(come - 0.15, 0, 1.5)) * p.nerve * np.where(crowd[k], 0.6, 1.0)
        near = np.where(m > 0, WARY_M * m, BIG_M + 0.4 * L) * keen
        bolt = np.where(m > 0, BOLT_M * m, BIG_BOLT_M + 0.15 * L) * keen
        p.danger(float(np.where(gap < bolt, 2.0, np.where(gap < near, 1 + 0.9 * (near - gap) / (near - bolt), near / gap)).max()))

    def step(self, dt: float, night: float) -> None:
        for p in self.pairs:
            p.step(dt, night)

    # ------------------------------------------------------------------ the messages
    def rows(self, first: int) -> np.ndarray:
        """ROSTER rows; ``first``: the next free slot. Gobies, then shrimps, then burrows."""
        n = self.n
        r = np.zeros(3 * n, P.ROST)
        if n:
            r["slot"], r["species"] = first + np.arange(3 * n), np.repeat([GOBY, SHRIMP, SHRIMP], n)
            r["variant"], r["scale"] = np.repeat([0, 0, 1], n), np.r_[self.scale[0], self.scale[1], np.full(n, BURROW_M)]
            r["tint"], r["seed"] = 255, self.seed
        return r

    def groups(self, first: int) -> list[tuple[int, int, np.ndarray]]:
        n = self.n
        if not n:
            return []
        raw = bytearray(NOBODY * (3 * n))
        for i, p in enumerate(self.pairs):
            for j, (hidden, x, y, z, yaw, pitch, phase, amp, pect, pamp, bend, k) in enumerate(p.rows()):
                if hidden:
                    continue
                (ax, ay, az), (bx, by, bz), (cx, cy, cz), (mx, my, mz) = p.plain
                q = _posed(p.quat, yaw, pitch) if j < 2 else p.quat
                RECORD.pack_into(raw, 32 * (j * n + i), -100 * (mz + x * az + y * bz + z * cz), 100 * (mx + x * ax + y * bx + z * cx), 100 * (my + x * ay + y * by + z * cy),
                                 round(q[0] * 32767), round(q[1] * 32767), round(q[2] * 32767), round(q[3] * 32767), int(phase * 65536) & 0xFFFF, int(pect * 65536) & 0xFFFF,
                                 _u8(amp), _u8(pamp), _i8(bend), P.TELEPORT if self.fresh else 0, _i8(k[0]), _i8(k[1]), _i8(k[2]), 0)
        r = np.frombuffer(raw, P.REC)
        self.fresh = False
        return [(GOBY, first, r[:n]), (SHRIMP, first + n, r[n:])]

    def who(self) -> list[dict]:
        """For the tools that play the world back in an Unreal of their own (unreal_run.record_fish), in the order of ``groups``."""
        r = self.rows(0)
        return [{"mesh": MESH[int(q["species"])], "scale": float(q["scale"]), "variant": int(q["variant"]), "seed": (int(q["seed"]) % 4096) / 4096} for q in r]

    def control_list(self) -> list[dict]:
        if not self.n:
            return []
        return [{"id": GOBY, "name": "watchman goby", "mesh": MESH[GOBY], "capacity": BURROWS, "wpo_cm": 12},
                {"id": SHRIMP, "name": "pistol shrimp", "mesh": MESH[SHRIMP], "capacity": 2 * BURROWS, "wpo_cm": 20}]

    def report(self) -> list[str]:
        return ["shut" if p.state == SHUT else "in" if p.state == FLED or p.gx.x < HIDDEN_X else "both out" if p.out else "on watch" for p in self.pairs]


def unreal_meshes(fish: Path):
    """(mesh, its file, its material, the material's numbers) of those tools/assets_watchman.py has made: for unreal_run.prepare."""
    for folder, name, parent, vectors in (("watchman_goby", "watchman_goby", "M_Fish", {"Wave": (*WAVE["half_amp"], 1 / WAVE["wavelengths_bl"])}),
                                          ("pistol_shrimp", "pistol_shrimp", "M_Pistol", {}), ("pistol_shrimp", "pistol_shrimp_v1", "M_Burrow", {})):
        f = fish / folder / f"{name}.glb"
        if f.exists():
            yield name, f, parent, vectors
