"""The sea anemones: when each opens and closes, and what touches it.

An anemone does not move about, so it is no animal of ``animals.py``: only a row in the STATE message (docs/AQUARIUM.md section 3), in
which the swim's fields mean other things. The shape itself, and the tentacles in the water, are Unreal's (Shaders/anemone_move.hlsl).

Openness is what it is doing (``act``: a slow close and a slow opening, each in its own time) times how far it opens at this hour.
Causes: its own rhythm, one of them at a time in turn; night, by part, each in its own time; a fish that brushes it (the tentacles there
draw in, the rest does not care); a shark close by. Clownfish are its own: they part the tentacles and lie in them.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P

# id (above every animal's), mesh, how many colour forms, how far it shuts at night, how much of its width the crown stands up when open, shut,
# and how much of it the foot sits below the rock's face (a bubble-tip's column is down in a crevice)
SORTS = {
    "magnifica": dict(id=60, mesh="/Game/Aquarium/Fish/anemone_magnifica", colours=3, night=0.55, top=(0.42, 0.40), sunk=0.0),
    "quadricolor": dict(id=61, mesh="/Game/Aquarium/Fish/anemone_quadricolor", colours=2, night=0.35, top=(0.34, 0.16), sunk=0.08),
}
CAPACITY = 12                           # of each sort
CLOCK_S = 40.0                          # one turn of the tentacles' own slow clock
TURN_S = (80.0, 170.0)                  # from one's closing to the next one's, whichever it is: no two at once
SITTERS = 2                             # at most so many sit partly shut


def quat(m: np.ndarray) -> np.ndarray:
    """x y z w of a rotation matrix (columns: where the axes go)."""
    k = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0], [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0],
                  [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0],
                  [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], np.trace(m)]]) / 3
    return np.linalg.eigh(k, UPLO="L")[1][:, 3]


class Anemones:
    @classmethod
    def load(cls, scene_dir, seed: int, night: float = 0.0) -> "Anemones":
        """Those the reef builder placed; none in a scene without them, and everything here is then empty."""
        try:
            features = json.loads((Path(scene_dir) / "reef.json").read_text())["features"]
        except (OSError, KeyError, TypeError, ValueError):
            features = []
        return cls(features, seed, night)

    def __init__(self, features: list[dict], seed: int, night: float = 0.0):
        rng = self.rng = np.random.default_rng([seed, 7])
        found = [f for f in features if f["kind"] == "anemone" and f.get("sort") in SORTS]
        found = [f for s in SORTS for f in [g for g in found if g["sort"] == s][:CAPACITY]]
        n = self.n = len(found)
        self.sort = [f["sort"] for f in found]
        self.foot = np.array([f["pos"] for f in found], float).reshape(n, 3)
        up = np.array([f.get("normal") or (0, 1, 0) for f in found], float).reshape(n, 3)
        self.up = up / np.linalg.norm(up, axis=1, keepdims=True)
        self.R = np.array([f["radius"] for f in found], float) * rng.uniform(0.90, 1.07, n)
        self.foot -= self.up * (2 * self.R * [SORTS[s]["sunk"] for s in self.sort])[:, None]
        self.seed = rng.integers(1, 2**32, n, dtype=np.uint32)
        # its own axes in the world: two across and the normal; which way round it stands is chance
        spin, a = rng.uniform(0, 2 * math.pi, n), np.cross(self.up, [0.0, 0.0, 1.0])
        a /= np.linalg.norm(a, axis=1, keepdims=True) + 1e-9
        b = np.cross(self.up, a)
        self.x = a * np.cos(spin)[:, None] + b * np.sin(spin)[:, None]
        self.y = np.cross(self.x, self.up)                  # so that x, y, up turn the way Unreal's X, Y, Z do
        self.q = np.array([quat(np.stack([P.C @ self.x[i], P.C @ self.y[i], P.C @ self.up[i]], 1)) for i in range(n)]).reshape(n, 4)
        self.colour = np.zeros(n, int)
        for s, kind in SORTS.items():                       # neighbours differ
            k = [i for i in range(n) if self.sort[i] == s]
            self.colour[k] = (np.arange(len(k)) + rng.integers(9)) % kind["colours"]
        self.top = np.array([SORTS[s]["top"] for s in self.sort], float).reshape(n, 2)
        self.shuts = np.array([SORTS[s]["night"] for s in self.sort], float)
        # the act: from a value and a speed to a goal in so many seconds
        self.t = 0.0
        self.act, self.speed, self.goal = np.ones(n), np.zeros(n), np.ones(n)
        self.start, self.takes, self.was = np.zeros(n), np.ones(n), np.c_[np.ones(n), np.zeros(n)]
        self.reopen = np.full(n, np.inf)                    # when it opens again
        self.last = rng.uniform(-900, 0, n)                 # when it last shut
        self.next = rng.uniform(25, 60)
        self.breath = rng.uniform(0, 2 * math.pi, (n, 2)), 2 * math.pi / rng.uniform(70, 160, (n, 2))
        self.full = rng.uniform(0.80, 1.0, n)               # how far this one opens when nothing is the matter
        self.sits = np.zeros(n, bool)                       # partly shut, for minutes
        self.nerve = rng.uniform(0.8, 1.3, n)               # metres to a shark at which it shuts
        self.later = rng.uniform(0.0, 0.45, n)              # how dark it must be before this one minds
        self.dark = np.clip((night - self.later) / 0.5, 0, 1)
        self.clock, self.pace = rng.random(n), rng.uniform(0.85, 1.2, n) / CLOCK_S
        if self.n > 3:                                      # one has sat partly shut for a while when the world begins
            i = rng.integers(self.n)
            self.sits[i], self.act[i], self.goal[i], self.was[i, 0], self.reopen[i] = True, 0.5, 0.5, 0.5, rng.uniform(60, 300)
        # one place that is touched, one where a clownfish lies: x y in its own axes (1 = the rim), strength
        self.touch, self.nest = np.zeros((n, 3)), np.zeros((n, 3))
        self.knock = np.zeros(n)                            # what felt() has asked for and not had yet
        self.pressed, self.guest, self.at = np.zeros(n), np.full(n, -1), np.zeros((n, 2))
        self.turn = 0
        self.open = self._open()

    # ------------------------------------------------------------------ what the brain asks
    def nearest(self, pos: np.ndarray) -> int:
        """The anemone whose foot is nearest that place; -1 without any."""
        return int(np.argmin(((self.foot - pos) ** 2).sum(1))) if self.n else -1

    def bed(self, i: int) -> tuple[np.ndarray, float]:
        """(the middle of the crown as it is now, how wide it is): where a clownfish lives, wherever that has got to."""
        o = self.open[i]
        high = self.top[i, 1] + (self.top[i, 0] - self.top[i, 1]) * o
        return self.foot[i] + self.up[i] * (2 * self.R[i] * high), self.R[i] * (0.45 + 0.55 * o)

    def lie(self, i: int, rng) -> np.ndarray:
        """A place among the tentacles; over what is left of them when it has shut."""
        middle, wide = self.bed(i)
        a, r, o = rng.uniform(0, 2 * math.pi), 0.75 * wide * math.sqrt(rng.random()), self.open[i]
        up = 2 * self.R[i] * rng.uniform(0.05 - 0.13 * o, 0.12 - 0.09 * o)
        return middle + (self.x[i] * math.cos(a) + self.y[i] * math.sin(a)) * r + self.up[i] * up

    def felt(self, i: int, at: np.ndarray, strength: float = 0.9) -> None:
        """Something touches it there (world metres): the tentacles round that place draw in at once, the rest does not care."""
        d = np.asarray(at, float) - self.foot[i]
        xy = np.array([d @ self.x[i], d @ self.y[i]]) / self.R[i]
        if self.touch[i, 2] < 0.06:                         # the place may only change while nothing shows there
            self.touch[i, :2] = xy / max(1.0, float(np.hypot(*xy)))
        self.knock[i] = max(self.knock[i], strength)

    # ------------------------------------------------------------------ causes
    def shut(self, i: int, to: float, takes: float, stays: float) -> None:
        if to >= self.goal[i] and self.goal[i] < 1:         # already on its way further than that
            self.reopen[i] = max(self.reopen[i], self.t + takes + stays)
            return
        self._go(i, to, takes)
        self.last[i], self.reopen[i] = self.t, self.t + takes + stays

    def _go(self, i, to, takes) -> None:
        self.was[i], self.start[i], self.goal[i], self.takes[i] = (self.act[i], self.speed[i]), self.t, to, takes

    def _rhythm(self) -> None:
        rng = self.rng
        for i in np.flatnonzero(self.reopen <= self.t):
            self.reopen[i], self.sits[i] = np.inf, False
            self._go(i, 1.0, rng.uniform(100, 220))
        if self.t >= self.next:
            self.next = self.t + rng.uniform(*TURN_S)
            still = np.flatnonzero(self.goal == 1.0)
            if len(still) > 0.5 * self.n:                   # the one that has been open longest, as a rule
                i = still[np.argmin(self.last[still] + rng.uniform(0, 240, len(still)))]
                self.sits[i] = self.sits.sum() < min(SITTERS, self.n / 3) and rng.random() < 0.6
                if self.sits[i]:
                    self.shut(i, rng.uniform(0.35, 0.65), rng.uniform(40, 80), rng.uniform(240, 540))
                else:
                    self.shut(i, rng.uniform(0.0, 0.12), rng.uniform(35, 75), rng.uniform(40, 120))

    def look(self, pos: np.ndarray, length: np.ndarray, own: np.ndarray, sharks: np.ndarray) -> None:
        """One anemone a tick, in turn, finds out who is in its tentacles. pos (m, 3): the animals, far away if they are not about;
        own: these are clownfish; sharks (k, 3): where one is."""
        if not self.n:
            return
        i = self.turn = (self.turn + 1) % self.n
        size, up = 2 * self.R[i], self.up[i]
        if len(sharks) and self.goal[i] > 0.3 and np.linalg.norm(self.foot[i] + up * self.R[i] - sharks, axis=1).min() < self.nerve[i]:
            self.shut(i, self.rng.uniform(0.0, 0.2), self.rng.uniform(5, 9), self.rng.uniform(50, 120))
        d = pos - (self.foot[i] + up * self.R[i])
        k = np.flatnonzero(np.einsum("ij,ij->i", d, d) < (1.6 * self.R[i] + 0.15) ** 2)
        d, k_own, reach = d[k] + up * self.R[i], own[k], 0.35 * length[k] / size
        h, xy = d @ up / size, np.stack([d @ self.x[i], d @ self.y[i]], -1) / self.R[i]
        r = np.hypot(xy[:, 0], xy[:, 1])
        o = self.open[i]
        inside = (r < 0.35 + 0.65 * o + reach) & (h > 0.12) & (h < self.top[i, 1] + (self.top[i, 0] - self.top[i, 1]) * o + 0.06 + reach)
        j = np.flatnonzero(inside & ~k_own)
        self.pressed[i] = 0
        if len(j):
            j = j[np.argmin(r[j])]
            self.pressed[i] = min(1.0, 0.65 + 0.5 * length[k[j]] / size)
            if self.touch[i, 2] < 0.06:                     # its place may only change while nothing shows there
                self.touch[i, :2] = xy[j] / max(1.0, r[j])
        j = np.flatnonzero(inside & k_own)
        g = self.guest[i]
        if not len(j):
            g = -1
        elif g not in k[j]:                                 # whoever lies deepest; the last one's hollow has to fill first
            g = k[j[np.argmin(h[j])]] if self.nest[i, 2] < 0.08 else -1
        self.guest[i] = g
        if g >= 0:
            m = int(np.flatnonzero(k == g)[0])
            self.at[i] = xy[m] / max(1.0, r[m])
            if self.nest[i, 2] < 0.08:
                self.nest[i, :2] = self.at[i]

    # ------------------------------------------------------------------ a tick
    def live(self, w) -> None:
        """One tick of the world (settled.py)."""
        if not self.n:
            return
        if w.tick % 2:
            self.step(2 * w.dt, w.night.level)              # 30 a second: Unreal draws what is between
        else:
            a = w.animals
            about = np.flatnonzero(a.active)
            self.look(a.pos[about], a.L[about], w.guests[about], a.pos[w.sharks[a.active[w.sharks]]])

    def spots(self) -> np.ndarray:
        return np.c_[self.foot + self.up * 0.8 * self.R[:, None], 1.25 * self.R]

    def step(self, dt: float, night: float) -> None:
        if not self.n:
            return
        self.t += dt
        self._rhythm()
        x = np.clip((self.t - self.start) / self.takes, 0, 1)       # a quintic from this value and speed to rest at the goal
        a, v, T = self.was[:, 0], self.was[:, 1] * self.takes, self.takes
        c = self.goal - a
        c3, c4, c5 = 10 * c - 6 * v, -15 * c + 8 * v, 6 * c - 3 * v
        self.act = np.clip(a + x * (v + x * x * (c3 + x * (c4 + x * c5))), 0, 1)
        self.speed = np.where(x < 1, (v + x * x * (3 * c3 + x * (4 * c4 + x * 5 * c5))) / T, 0)
        self.dark += (np.clip((night - self.later) / 0.5, 0, 1) - self.dark) * (dt / 45.0)
        self.clock = (self.clock + self.pace * dt) % 1.0
        pressed = np.maximum(self.pressed, self.knock)
        self.knock[self.touch[:, 2] > 0.8 * self.knock] = 0
        up = pressed > self.touch[:, 2]
        self.touch[:, 2] += (pressed - self.touch[:, 2]) * np.where(up, dt / 0.12, dt / 5.0)       # in at once, out by degrees
        here = self.guest >= 0
        self.nest[:, 2] += (here - self.nest[:, 2]) * np.where(here, dt / 0.35, dt / 0.6)
        self.nest[:, :2] += (self.at - self.nest[:, :2]) * (here[:, None] * dt / 0.2)
        self.open = self._open()

    def _open(self) -> np.ndarray:
        p, w = self.breath
        breath = 0.05 * (1 + np.sin(p + w * self.t).mean(1))
        return np.clip(self.act * self.full * (1 - breath) * (1 - self.shuts * self.dark), 0, 1)

    # ------------------------------------------------------------------ the messages
    def rows(self, first: int) -> np.ndarray:
        """ROSTER rows; slots count on from the cast's."""
        r = np.zeros(self.n, P.ROST)
        r["slot"], r["species"] = first + np.arange(self.n), [SORTS[s]["id"] for s in self.sort]
        r["variant"], r["scale"], r["tint"], r["seed"] = self.colour, 2 * self.R, 255, self.seed
        return r

    def groups(self, first: int) -> list[tuple[int, int, np.ndarray]]:
        r = np.zeros(self.n, P.REC)
        r["p"], r["q"] = P.unreal_pos(self.foot), np.rint(self.q * 32767)
        r["phase"] = np.rint(self.open * 32767)                     # half a turn: it never wraps
        r["pect"] = np.floor(self.clock * 65536).astype(np.int64) & 0xFFFF
        r["amp"] = np.rint(np.clip(self.touch[:, 2], 0, 1) * 255)
        r["bend"] = np.rint(np.arctan2(self.touch[:, 1], self.touch[:, 0]) / math.pi * 127)
        r["pamp"] = np.rint(np.clip(np.hypot(self.touch[:, 0], self.touch[:, 1]), 0, 1) * 255)
        if "k" in P.REC.names:
            r["k"] = np.rint(np.clip(self.nest, -1, 1) * 127)
        out, at = [], 0
        for s, kind in SORTS.items():
            m = self.sort.count(s)
            if m:
                out.append((kind["id"], first + at, r[at:at + m]))
            at += m
        return out

    def who(self) -> list[dict]:
        """For the tools that play the world back in an Unreal of their own (unreal_run.record_fish), in the order of ``groups``."""
        return [{"mesh": SORTS[s]["mesh"], "scale": 2 * float(self.R[i]), "variant": int(self.colour[i]), "seed": (int(self.seed[i]) % 4096) / 4096}
                for i, s in enumerate(self.sort)]

    def control_list(self) -> list[dict]:
        """Only the sorts there are: a build without their meshes is not asked for them."""
        return [{"id": k["id"], "name": f"anemone {s}", "mesh": k["mesh"], "capacity": CAPACITY, "wpo_cm": 60} for s, k in SORTS.items() if s in self.sort]
