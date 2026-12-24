"""One laced moray (Gymnothorax favagineus) in the holes of the reef: head and a hand or two of neck out, breathing.

It does not swim about, so it is no animal of ``animals.py``: one row of its own in the STATE message, whose fields mean other things
(Shaders/moray_place.hlsl). The holes are gaps between the rock and the corals, looked for and proved on the meshes themselves by
``aquarium/tools/moray_holes.py`` and kept in ``aquarium/scene/moray.json``; one whose neighbours do not stand in this reef as they
did then is not used, and a reef without any has no moray.

Nothing is timed for the viewer. It lies in its hole and breathes; what goes by turns its head, less and less as it gets used to it; a hunter
sends it in, and it comes out by degrees when that has gone; hunger makes it reach out and look about; after a long stay, or too many
frights, it goes off through the reef to another hole; when it is dark it hunts, and is seldom at home.

Known: they keep to a few holes for days or months and leave them on some nights only (acoustic tracking of G. moringa and G. vicinus off
Belize, Copeia 2003: out on 62 and 36 % of nights); the mouth works because the gills are pumped by the jaws, the pouch behind the head
swelling in turn (G. funebris, SICB). No measured breathing rate was found: that, the distances and the times below are GUESSES by eye.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P
from aquarium.service.world.water import Drift

ID, MESH = 63, "/Game/Aquarium/Fish/moray"
HOLES = Path(__file__).resolve().parents[2] / "scene" / "moray.json"
# the body and its material (Shaders/moray_move.hlsl): lengths in hundredths of the mesh, which is the front FRONT_M of a moray 1.1 m long
FRONT_M = 0.60
HINGE = (10.0, -1.03, 23.3, -1.15)          # the corner of the mouth, the gill's opening: behind the snout, height
SKULL = (14.0, 24.0, 0.07, 0.30)            # stiff so far; bends over so much behind that; how the gill basket swells, how its opening widens
REACH = (-20.0, 90.0)                       # how far out: REACH[0] + 2 phase REACH[1]
RANGE = (0.9, 1.2, 0.8, 1.2)                # rad at a full byte: the neck's S, the head's turn, its nod, the body's turn inside the hole
JAW = (0.05, 0.19, 0.60)                    # rad: never quite shut; a breath's more; a gape's
# what it does. Metres and seconds; GUESS unless the note says otherwise
BEAT_HZ = 0.36                              # breaths a second, at rest
DREAD_M, SHY_M = 1.4, 0.32                  # a full hunter (menace 1) nearer than this sends it in; a big fish this near its nose makes it draw back
SEES_M = 2.2                                # nothing farther off matters to it
NOTICE_M = 0.80                             # what moves within this gets a look
STAY_S, GONE_S = (900.0, 3000.0), (50.0, 200.0)
HUNT_S = (900.0, 3600.0)                    # away at night
OUT, YAW, PITCH, ROLL, CURVE, TURN, NOD, GAPE = range(8)
RECORD = struct.Struct("<3f4h2H2BbB3bB")                   # protocol.REC, for one row
U = 100 / FRONT_M                           # metres to the mesh's hundredths


def spine(tip: float, bend, lean, n: int = 12):
    """(where the snout is from the lip: ahead, right, up; which way it points: yaw, pitch) as the shader has it, in the mesh's hundredths."""
    s0, s1 = SKULL[0], SKULL[1]
    neck = max(tip - s0, 6.0)

    def ways(s):
        x = min(max((tip - s - s0) / s1, 0.0), 1.0)
        turned = 1 - x * x * (3 - 2 * x)
        t = min(max(s / neck, 0.0), 1.0)
        i = min(max(-s / 22.0, 0.0), 1.0)
        i = i * i * (3 - 2 * i)
        return bend[0] * math.sin(6.2831853 * t) * t * (2 - t) + bend[1] * turned + lean[0] * i, bend[2] * turned + lean[1] * i
    y0, p0 = ways(0.0)
    ds, x, y, z = tip / n, 0.0, 0.0, 0.0
    for i in range(n):
        a, b = ways(ds * (i + 0.5))
        a, b = a - y0, b - p0
        x, y, z = x + ds * math.cos(b) * math.cos(a), y + ds * math.cos(b) * math.sin(a), z + ds * math.sin(b)
    a, b = ways(tip)
    return x, y, z, a - y0, b - p0


def quat(m) -> tuple:
    """x y z w of a rotation matrix given by its rows (nested lists): no array, as it is wanted at every step."""
    (a, b, c), (d, e, f), (g, h, i) = m
    if a + e + i > 0:
        s = 2 * math.sqrt(1 + a + e + i)
        return (h - f) / s, (c - g) / s, (d - b) / s, s / 4
    if a > e and a > i:
        s = 2 * math.sqrt(1 + a - e - i)
        return s / 4, (b + d) / s, (c + g) / s, (h - f) / s
    if e > i:
        s = 2 * math.sqrt(1 + e - a - i)
        return (b + d) / s, s / 4, (f + h) / s, (c - g) / s
    s = 2 * math.sqrt(1 + i - a - e)
    return (c + g) / s, (f + h) / s, s / 4, (d - b) / s


class Hole:
    """One way out of the rock. ``aim``: rows of (metres out, least and most yaw, least and most pitch), rad, that keep it off everything."""

    def __init__(self, h: dict):
        self.lip = np.array(h["lip"], float)
        f = np.array(h["way"], float)
        self.f = f / np.linalg.norm(f)
        r = np.cross(self.f, [0.0, 1.0, 0.0])
        self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.r, self.f)
        self.lean, self.most, self.inside = tuple(h.get("lean", (0.0, 0.0))), float(h["most"]), float(h.get("in", -0.11))
        self.rest = float(h.get("rest", 0.6 * self.most))
        self.aim, self.turn, self.nod = np.array(h["aim"], float), h.get("turn", (-0.9, 0.9)), h.get("nod", (-0.4, 0.4))
        self.table = self.aim.tolist()
        self.unreal = np.array([(-a[2], a[0], a[1]) for a in (self.f, self.r, self.u)]).T.tolist()        # Unreal's axes (P.C) by the hole's

    def limits(self, out: float):
        a = self.table
        if out <= a[0][0]:
            return a[0][1:]
        for p, q in zip(a[:-1], a[1:]):
            if out <= q[0]:
                k = (out - p[0]) / (q[0] - p[0])
                return [u + (v - u) * k for u, v in zip(p[1:], q[1:])]
        return a[-1][1:]


def standing(hole: dict, objects: dict) -> bool:
    """Whether everything that made this hole still stands where it did (reef.json), to the centimetre."""
    return all(any(abs(x - q[0]) + abs(y - q[1]) + abs(z - q[2]) < 0.01 for q in objects.get(name, ())) for name, x, y, z in hole["near"])


class Moray:
    @classmethod
    def load(cls, scene_dir, seed: int, night: float = 0.0, holes: Path = HOLES) -> "Moray":
        try:
            found = json.loads(Path(holes).read_text())["holes"]
            objects: dict = {}
            for o in json.loads((Path(scene_dir) / "reef.json").read_text())["objects"]:
                x, y, z = o["unreal"]["location_cm"]
                objects.setdefault(o["asset"].rsplit("/", 1)[-1], []).append((y / 100, z / 100, -x / 100))
            found = [h for h in found if standing(h, objects)]
        except (OSError, KeyError, TypeError, ValueError):
            found = []
        return cls(found, seed, night)

    def __init__(self, holes: list[dict], seed: int, night: float = 0.0):
        rng = self.rng = np.random.default_rng([seed, 63])
        self.holes = [Hole(h) for h in holes]
        self.n = 1 if holes else 0
        self.seed = int(rng.integers(1, 2**32))
        self.t, self.tick, self.jumped = 0.0, 0, True
        if not self.n:
            return
        self.liking = np.exp(np.array([h.lip[2] for h in self.holes]) / 0.7)        # a hole at the reef's edge, by the open water, before one far in
        self.at = int(self.liking.argmax())                 # where it likes it best; it moves house by itself
        self.h = self.holes[self.at]
        # each channel: value, speed, where it is going, how briskly (1/s), top speed
        self.x, self.v, self.goal = [0.0] * 8, [0.0] * 8, [0.0] * 8
        self.lag = [0.0] * 8
        self.brisk = [0.6, 1.1, 1.0, 0.7, 0.5, 2.6, 2.2, 3.0]
        self.top = [0.025, 0.35, 0.25, 0.2, 0.25, 1.6, 1.2, 2.0]
        sway = [Drift(rng, p) for p in (17.0, 23.0, 31.0, 26.0, 40.0)]
        self.sway = tuple(np.array([getattr(d, k) for d in sway]) for k in ("w", "p", "a"))
        self.beat = rng.random()
        self.hunger = rng.uniform(0.2, 0.8)
        self.fear, self.hold = 0.0, 0.0                     # how frightened, 0..1; when it dares again
        self.frights = 0.0                                  # how many lately
        self.mood, self.until = "rest", 0.0
        self.leaves = rng.uniform(0.2, 1.0) * STAY_S[1]
        self.gone = False
        self.back = 0.0                                     # when it is at a hole again
        self.used: dict[int, float] = {}                    # animals it has got used to: how much
        self.watch, self.look_at = -1, None
        self.post = [self.h.rest, 0.0, 0.0, 0.0]
        self.yawn, self.brink = 0.0, 0.0
        self.crowd = 0.0
        self._settle()
        self.x[OUT], self.x[YAW], self.x[PITCH], self.x[CURVE] = self.post      # it has lain there a while when the world begins
        self.lag[:] = self.x[:]
        if night > 0.55 and rng.random() < 0.7:
            self._go_off(HUNT_S)
            self.x[OUT] = self.lag[OUT] = self.h.inside
        self._place()
        self._where()

    def live(self, w, dt: float) -> None:
        """A step of dt seconds of the world (settled.py)."""
        if not self.n or self.gone:
            return self.step(dt, w.night.level)
        a, menace, water = w.animals, w.school.menace, w.water

        def about():
            o = a.pos - self.head
            i = np.flatnonzero((o[:, 0] ** 2 + o[:, 1] ** 2 + o[:, 2] ** 2 < SEES_M ** 2) & a.active)
            return a.pos[i], a.L[i], a.v[i], menace[i], i

        (x, z), r = water.dir, self.h.r                     # the surge, and how much of it goes across the hole
        self.step(dt, w.night.level, 3.5 * float(water.surge(self.h.lip[0], self.h.lip[2])) * float(x * r[0] + z * r[2]), about)

    def spots(self) -> np.ndarray:
        """All its ways out of the rock, not only the one it is at, and the water before each into which its neck reaches."""
        return np.array([[*(h.lip + out * h.f), 0.13] for h in self.holes for out in (0.05, 0.5 * h.most, h.most)]).reshape(-1, 4)

    # ------------------------------------------------------------------ what it decides
    def _settle(self) -> None:
        """A new way of lying at the mouth of the hole."""
        rng, h = self.rng, self.h
        self.mood, self.until = "rest", self.t + rng.uniform(35, 140)
        out = h.rest * rng.uniform(0.72, 1.12)
        lo, hi, dn, up = h.limits(out)
        self.post = [min(out, h.most), lo + (hi - lo) * rng.beta(2.5, 2.5), dn + (up - dn) * rng.beta(2.5, 2.5), rng.uniform(-0.45, 0.45)]

    def _search(self) -> None:
        """Hungry: far out, the head low, looking into this and that."""
        rng, h = self.rng, self.h
        self.mood, self.until = "search", self.t + rng.uniform(18, 50)
        self.post = [h.most * rng.uniform(0.85, 1.0), 0.0, 0.0, rng.uniform(-0.8, 0.8)]
        self._next_place()

    def _next_place(self) -> None:
        rng, h = self.rng, self.h
        lo, hi, dn, up = h.limits(self.post[0])
        self.post[1], self.post[2] = rng.uniform(lo, hi), dn + (up - dn) * rng.uniform(0, 0.6)
        self.brink = self.t + rng.uniform(4, 11)

    def _go_off(self, how_long) -> None:
        self.gone, self.back = True, self.t + self.rng.uniform(*how_long)

    def _arrive(self) -> None:
        """At another hole as a rule: one it likes, and the nearer, the likelier."""
        rng = self.rng
        far = np.array([np.linalg.norm(h.lip - self.h.lip) for h in self.holes])
        p = self.liking * np.exp(-far / 4.0) * np.where(np.arange(len(far)) == self.at, 0.15, 1.0)
        self.at = int(rng.choice(len(p), p=p / p.sum()))
        self.h, self.gone, self.jumped = self.holes[self.at], False, True
        self.leaves, self.frights = self.t + rng.uniform(*STAY_S), 0.0
        self.x[:], self.v[:] = [0.0] * 8, [0.0] * 8
        self.x[OUT] = self.lag[OUT] = self.h.inside
        self.lag[1:] = self.x[1:]
        self.fear, self.hold = 0.55, self.t + rng.uniform(1, 5)         # a strange hole: it looks out first
        self._settle()

    def frighten(self, much: float) -> None:
        if much > 0.5 and self.fear < 0.5:
            self.frights += 1
        self.fear = max(self.fear, much)
        self.hold = max(self.hold, self.t + self.rng.uniform(6, 22) * much)

    def look(self, pos: np.ndarray, length: np.ndarray, speed: np.ndarray, menace: np.ndarray, slots: np.ndarray) -> None:
        """Who is near, ten times a second. All (m, ...): the animals that are about; menace: school.py's, 0 for those that hunt nobody."""
        if not self.n or self.gone:
            return
        o = pos - self.head
        d = np.sqrt(np.einsum("ij,ij->i", o, o))
        near = np.flatnonzero(d < SEES_M)
        self.crowd, self.look_at = 0.0, None
        if not len(near):
            self.watch = -1
            return
        o, d, L, v, m = o[near], d[near], length[near], speed[near], menace[near]
        ahead = o @ self.h.f / np.maximum(d, 1e-6)
        body = np.maximum(d - 0.35 * L, 0.0)                # to the skin of it, not its middle
        # a hunter, and not one behind the rock
        bad = (m > 0) & (ahead > -0.35)
        if bad.any():
            close = body[bad] / (DREAD_M * np.sqrt(m[bad]) * np.where(m[bad] < 0.45, 0.45, 1.0))
            c = float(close.min())
            if c < 1:
                self.frighten(1.0 if c < 0.7 or m[bad][int(close.argmin())] > 0.8 else 0.7)
        # a big fish right on it; and anybody about to swim into its face
        big = (L > 0.26) & (body < SHY_M) & (ahead > -0.2)
        if big.any():
            self.crowd = max(self.crowd, float((1 - body[big] / SHY_M).max()))
        if (body < 0.075).any():
            self.crowd = max(self.crowd, 0.55)
        # what is worth a look: large, moving, near, not seen all day
        used = np.array([self.used.get(int(slots[k]), 0.0) for k in near])
        worth = np.sqrt(L) * (0.12 + np.minimum(v, 0.6)) / (d + 0.12) ** 1.6 * np.clip(ahead + 0.35, 0, 1) * (1 - used) * (d < NOTICE_M + 0.7 * L)
        k = int(worth.argmax())
        now = np.flatnonzero(slots[near] == self.watch)
        if len(now) and worth[now[0]] > 0.45 * worth[k]:
            k = int(now[0])
        if worth[k] > 0.10:
            self.watch, self.look_at = int(slots[near[k]]), pos[near[k]].copy()
            self.used[self.watch] = min(1.0, self.used.get(self.watch, 0.0) + 0.1 / 5.0)       # used to it in some seconds
        else:
            self.watch = -1

    def _mind(self, dt: float, night: float) -> None:
        """Ten times a second."""
        rng = self.rng
        self.hunger = min(1.0, self.hunger + dt / 5400)
        self.frights *= math.exp(-dt / 600)
        for k in [k for k, u in self.used.items() if u < 0.02]:
            del self.used[k]
        for k in self.used:
            self.used[k] -= dt / 75.0
        if self.gone:
            if self.t >= self.back:
                self._arrive()
            return
        if self.t > self.hold:
            self.fear = max(0.0, self.fear - dt / 24.0)
        leaving = self.t > self.leaves or self.frights > 3.5
        if leaving or (night > 0.6 and rng.random() < dt / 240):
            if self.x[OUT] < self.h.inside + 0.004 and self.v[OUT] > -0.002:
                hunts = night > 0.6
                self.hunger = 0.3 * self.hunger if hunts else self.hunger
                self._go_off(HUNT_S if hunts else GONE_S)
            else:
                self.leaves, self.mood = min(self.leaves, self.t), "leave"
            return
        self.mood = "rest" if self.mood == "leave" else self.mood
        if self.mood == "search":
            if self.t > self.until or self.fear > 0.1:
                self.hunger *= rng.uniform(0.3, 0.8)
                self._settle()
            elif self.t > self.brink:
                self._next_place()
        elif self.t > self.until:
            self._settle()
        elif self.fear < 0.05 and rng.random() < dt * (0.2 + self.hunger ** 2 + (0.6 if self.watch >= 0 else 0) * self.hunger) / 420:
            self._search()
        if self.yawn < self.t and rng.random() < dt / 260 and self.fear < 0.2:
            self.yawn = self.t + rng.uniform(1.8, 3.2)

    # ------------------------------------------------------------------ a tick
    def step(self, dt: float, night: float, swell: float = 0.0, animals=None) -> None:
        """swell: the water's push across the view now, -1..1. animals: a call that gives ``look`` its arguments, or None."""
        if not self.n:
            return
        self.t += dt
        self.tick += 1
        tenth, twentieth = max(1, round(0.1 / dt)), max(1, round(0.05 / dt))
        if self.tick % tenth == 0:
            if animals is not None and not self.gone:
                self._where()
                self.look(*animals())
            self._mind(tenth * dt, night)
        if self.gone:
            return
        if self.tick % twentieth == 0:
            self._goals(swell)                              # twenty times a second: what follows smooths them
        x, v, g, lag = self.x, self.v, self.goal, self.lag
        fast = self.goal[OUT] < x[OUT] - 0.004 and (self.fear > 0.5 or self.crowd > 0.3)
        for k in range(8):
            w, top = self.brisk[k], self.top[k]
            if k == OUT:
                if fast:
                    w, top = (9.0, 0.9) if self.fear > 0.8 else (4.5, 0.30)
                elif self.fear > 0.02:
                    w, top = 0.4, 0.014                     # and out again by degrees
            elif self.fear > 0.8 and k in (TURN, NOD, CURVE, YAW, PITCH):
                w, top = max(w, 3.5), top * 1.5
            lag[k] += (g[k] - lag[k]) * min(1.0, 2.2 * w * dt)          # the goal itself moves smoothly: no jerk
            a = w * w * (lag[k] - x[k]) - 2 * w * v[k]
            v[k] = min(max(v[k] + a * dt, -top), top)
            x[k] += v[k] * dt
        if x[OUT] < self.h.inside:                          # the end of the hole
            x[OUT], v[OUT] = self.h.inside, 0.0
        tau = 6.2831853 * self.beat                         # the mouth shuts faster than it opens
        self.beat = (self.beat + dt * BEAT_HZ * (1 + 0.8 * self.fear + (0.25 if self.mood == "search" else 0)) * (1 - 0.35 * math.cos(tau))) % 1.0
        self._place()

    def _goals(self, swell: float) -> None:
        h, g, t = self.h, self.goal, self.t
        w, p, a = self.sway
        s = (a * np.sin(w * t + p)).sum(1).tolist()
        out, yaw, pitch, curve = self.post
        if self.mood == "leave":
            out = h.inside
        elif self.fear > 0.02:                              # in altogether; then the nose; then the eyes; then as it lay
            out = h.inside + (out - h.inside) * max(0.0, 1 - self.fear * 1.35) if self.fear < 0.74 else h.inside
        out -= min(self.crowd, 0.8) * max(0.0, out - h.inside) * 0.55
        out += 0.012 * s[3] if out > 0.05 else 0.0
        g[OUT] = min(max(out, h.inside), h.most)
        lo, hi, dn, up = h.limits(max(self.x[OUT], g[OUT] if g[OUT] < self.x[OUT] else self.x[OUT]))
        free = min(1.0, max(0.0, self.x[OUT] / 0.10))       # within the hole there is no room to sway
        turn, nod = 0.22 * s[2], 0.10 * s[4]
        if self.look_at is not None and free > 0.3:
            o = self.look_at - self.head
            a, r, u = float(o @ h.f), float(o @ h.r), float(o @ h.u)
            ty, tp = math.atan2(r, a), math.atan2(u, math.hypot(a, r))
            yaw, pitch = yaw + 0.30 * (ty - yaw), pitch + 0.25 * (tp - pitch)
            turn, nod = ty - self.x[YAW], tp - self.x[PITCH]
        yaw += (0.13 * s[0] + 0.055 * swell)
        pitch += 0.06 * s[1]
        g[YAW], g[PITCH] = min(max(yaw, lo), hi) * free, min(max(pitch, dn), up) * free
        g[ROLL] = (0.10 * s[4] + 0.25 * self.x[TURN] * 0.5) * free
        g[TURN], g[NOD] = min(max(turn, h.turn[0]), h.turn[1]) * free, min(max(nod, h.nod[0]), h.nod[1]) * free
        most = max(0.15, 0.9 - abs(g[TURN]))                # both at once would fold the neck like a hose
        g[CURVE] = min(max(curve + 0.25 * s[1], -most), most) * free
        g[GAPE] = (0.62 if t < self.yawn else 0.06 + 0.05 * s[1]) * (1 - 0.7 * self.fear)

    def _place(self) -> None:
        """From the channels to the record's numbers, and where the head is. The bends go out in bytes: what that rounds off is given back in
        the aim, which has sixteen bits, so that the head moves without steps."""
        x, h = self.x, self.h
        tip = min(max(x[OUT] * U, REACH[0]), REACH[0] + 0.98 * REACH[1])
        neck = min(max((tip - SKULL[0]) / 14.0, 0.0), 1.0)                       # no neck out, no S in it: the skull does not bend
        want = [min(max(x[k] / r, -1), 1) for k, r in zip((CURVE, TURN, NOD), RANGE)]
        want[0] *= neck * neck * (3 - 2 * neck)
        self.k = [round(127 * a) for a in want]
        inside = [min(max(a / RANGE[3], -1), 1) for a in (h.lean[0] - x[YAW], h.lean[1] - x[PITCH])]      # in the rock it stays put
        self.b, self.a = round(127 * inside[0]), 128 + round(127 * inside[1])
        lean = self.b / 127 * RANGE[3], (self.a - 128) / 127.5 * RANGE[3]
        self.bent = [k / 127 * r for k, r in zip(self.k, RANGE)], lean
        a, b = spine(tip, [w * r for w, r in zip(want, RANGE)], lean, 4), spine(tip, *self.bent, 4)
        off = max(a[0], 4.0)
        yaw, pitch = x[YAW] + min(max((a[1] - b[1]) / off, -0.02), 0.02), x[PITCH] + min(max((a[2] - b[2]) / off, -0.02), 0.02)
        cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(x[ROLL]), math.sin(x[ROLL])
        # the instance's own axes in the hole's (ahead, right, up): nose, right side, back
        f = (cp * cy, cp * sy, sp)
        r0, u0 = (-sy, cy, 0.0), (-sp * cy, -sp * sy, cp)
        r = tuple(cr * p + sr * q for p, q in zip(r0, u0))
        u = tuple(cr * q - sr * p for p, q in zip(r0, u0))
        self.q = quat([[c[0] * w[0] + c[1] * w[1] + c[2] * w[2] for c in (f, r, u)] for w in h.unreal])
        self.tip, self.axes = tip, (f, r, u)

    def _where(self) -> None:
        """Where the snout is in the world, and which way it points: wanted when it looks about, not at every step."""
        h, (f, r, u), b, s = self.h, self.axes, spine(self.tip, *self.bent), 1 / U
        inhole = [s * (b[0] * f[m] + b[1] * r[m] + b[2] * u[m]) for m in range(3)]
        self.snout = h.lip + h.f * inhole[0] + h.r * inhole[1] + h.u * inhole[2]
        cb = math.cos(b[4])
        way = (cb * math.cos(b[3]), cb * math.sin(b[3]), math.sin(b[4]))
        way = [way[0] * f[m] + way[1] * r[m] + way[2] * u[m] for m in range(3)]
        self.facing = h.f * way[0] + h.r * way[1] + h.u * way[2]
        self.head = self.snout - self.facing * 0.05

    # ------------------------------------------------------------------ the messages, as the anemones do it
    def rows(self, first: int) -> np.ndarray:
        r = np.zeros(self.n, P.ROST)
        if self.n:
            r["slot"], r["species"], r["scale"], r["tint"], r["seed"] = first, ID, FRONT_M, 255, self.seed
        return r

    def groups(self, first: int) -> list[tuple[int, int, np.ndarray]]:
        if not self.n:
            return []
        x, y, z = self.h.lip.tolist()
        r = RECORD.pack(-100 * z, 100 * x, 100 * y, *(round(c * 32767) for c in self.q), round((self.tip - REACH[0]) / REACH[1] * 32768), int(self.beat * 65536) & 0xFFFF,
                        self.a, round(255 * min(max(self.x[GAPE], 0), 1)), self.b, (P.HIDDEN if self.gone else 0) | (P.TELEPORT if self.jumped else 0), *self.k, 0)
        self.jumped = False
        return [(ID, first, np.frombuffer(r, P.REC))]

    def who(self) -> list[dict]:
        return [{"mesh": MESH, "scale": FRONT_M, "variant": 0, "seed": (self.seed % 4096) / 4096}] * self.n

    def control_list(self) -> list[dict]:
        return [{"id": ID, "name": "moray", "mesh": MESH, "capacity": 1, "wpo_cm": 60}] * self.n
