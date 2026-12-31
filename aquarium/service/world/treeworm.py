"""Christmas tree worms: which corals carry them, what sends each one in, and how it dares to come out again.

A worm never leaves its tube, so it is no animal of ``animals.py``: like the anemones it is only a row in the STATE message
(docs/AQUARIUM.md section 3), in which ``phase`` is how far it has gone in. The shape is Unreal's (Shaders/worm_move.hlsl).

Nothing here is timed for the viewer. At the start the groups get their corals, among those a window really shows. After that a worm goes in
because a fish comes over it: near, or between it and the sun. Each has its own nerve and its own delay, so neighbours do not go together; and
its own patience: how long one hides is mostly a matter of which worm it is. What it comes out to look at may send it straight back.
Numbers with their sources, and which are guesses: aquarium/handover/small-animals.md.
"""
from __future__ import annotations

import json
import logging
import math
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P
from aquarium.service.world.anemones import quat
from aquarium.service.world.compiled import fast
from aquarium.service.world.terrain import SAND_Y, Terrain

ID, MESH = 64, "/Game/Aquarium/Fish/tree_worm"
CAPACITY = 160
KINDS = "massive", "brain", "encrusting"
SKINS = Path(__file__).resolve().parents[2] / "scene" / "boulder_skins.npz"        # the corals' true surfaces (tools/boulder_skins.py)
# metres behind the glass, from and to; the most worms on one coral there, and on how many corals
RINGS = ((0.9, 2.0, 30, 6), (2.0, 2.7, 22, 6), (2.7, 3.4, 11, 6), (3.4, 4.0, 7, 6))
PER_M2 = 420.0                          # GUESS: worms on a square metre of the coral that is in sight, before their own room limits it
HIGH_M = 0.021, 0.20, 0.014, 0.028      # a crown's height: middle, spread (log), least, most
SHARE = (.17, .17, .16, .13, .11, .08, .11, .07)           # the colour forms (worm_move.hlsl, skin), over the whole reef: GUESS
SUN = (0.4997, 0.86603, 0.01745)        # if the scene does not say
IN_S = (0.07, 0.13)                     # 2 cm at 272 +- 135 mm/s (a fan worm, high-speed film)
LATE_S = (0.0, 0.10)                    # GUESS: from the stimulus to the start, on top of the 1/30 s between two looks
SPONTANEOUS_S = 1500.0                  # GUESS: once in so long it goes in for a reason of its own
log = logging.getLogger("aquarium.world")


def turned(rotator: dict) -> np.ndarray:
    """An object's rotation in the world's frame, from reef.json's Unreal rotator."""
    r, p, y = (math.radians(rotator[k]) for k in ("roll", "pitch", "yaw"))
    sr, cr, sp, cp, sy, cy = math.sin(r), math.cos(r), math.sin(p), math.cos(p), math.sin(y), math.cos(y)
    m = np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
                  [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T
    return P.C.T @ m @ P.C


class Grid:
    """The distance grid alone, without its slopes: what choosing the places asks of the Terrain, for a process that has none (runner.py)."""

    def __init__(self, scene_dir):
        with np.load(Path(scene_dir) / "reef_sdf.npz") as z:
            d = np.ascontiguousarray(z["dist"], np.float32)
            self.arrays = np.zeros((1, 4), np.float32), d.reshape(-1), np.array(z["origin"], float).reshape(3), float(z["cell"]), d.shape, SAND_Y

    distance = Terrain.distance


class Reef:
    """The corals, and the true surface of those that can carry worms."""

    def __init__(self, scene_dir):
        try:
            made = json.loads((Path(scene_dir) / "reef.json").read_text())
            self.corals = [o for o in made["objects"] if o.get("role") == "coral" and all(k in o for k in ("at", "up", "radius", "height", "unreal"))]
            with np.load(SKINS) as z:
                self.skins = {k: z[k] for k in z.files}
        except (OSError, KeyError, TypeError, ValueError):
            made, self.corals, self.skins = {}, [], {}
        self.sun = np.array((made.get("sun") or {}).get("to_sun", SUN), float)
        self.at, self.up = (np.array([o[k] for o in self.corals], float).reshape(-1, 3) for k in ("at", "up"))
        self.R, self.H = (np.array([o[k] for o in self.corals], float) for k in ("radius", "height"))
        self.hosts = [i for i, o in enumerate(self.corals) if o["kind"] in KINDS and Path(o["asset"]).stem + ".at" in self.skins]
        self._known: dict = {}

    def skin(self, i: int):
        """(points on coral i, the way out there, whether the water is open there), world."""
        if i not in self._known:
            o = self.corals[i]
            name, m = Path(o["asset"]).stem, turned(o["unreal"]["rotator_deg"])
            n = self.skins[name + ".way"].astype(float) @ m.T
            self._known[i] = (self.skins[name + ".at"].astype(float) @ m.T * o["unreal"]["scale"] + self.at[i],
                              n / np.linalg.norm(n, axis=1, keepdims=True), self.skins[name + ".free"])
        return self._known[i]

    def clear(self, i: int, p: np.ndarray, room: float) -> np.ndarray:
        """Which of p, by coral i, keep room from every other coral: from the skin of those we have, from an ellipsoid round the rest."""
        ok = np.ones(len(p), bool)
        near = np.linalg.norm(self.at - self.at[i], axis=1) < self.R[i] + self.H[i] + self.R + self.H + room
        for j in np.flatnonzero(near):
            if j == i:
                continue
            d = p - self.at[j]
            along = d @ self.up[j]
            beside = np.linalg.norm(d - along[:, None] * self.up[j], axis=1)
            ok &= np.hypot(beside / (self.R[j] + room), (along - 0.45 * self.H[j]) / (0.60 * self.H[j] + room)) > 1
        return ok

    def shows(self, i: int, p: np.ndarray, windows) -> np.ndarray:
        """Which of p, on coral i, a window sees past the other corals: the animals' grid has only a small ball for a fan or a plate."""
        ok = np.zeros(len(p), bool)
        middle = self.at + 0.45 * self.H[:, None] * self.up
        for e, planes in windows.sides:
            k = np.flatnonzero(((p - e) @ planes.T > 0).all(1) & ~ok)
            if not len(k):
                continue
            d = p[k] - e
            to = self.at[i] - e
            far = np.linalg.norm(to)
            along = (middle - e) @ to / far                 # those near the line of sight and before the coral
            aside = np.linalg.norm(middle - e - along[:, None] * to / far, axis=1)
            size = np.maximum(self.R, 0.6 * self.H)
            j = np.flatnonzero((along > 0.5) & (along < far + self.R[i]) & (aside < size + self.R[i] + self.H[i]) & (np.arange(len(self.R)) != i))
            clear = np.ones(len(k), bool)
            for c in j:                                     # a line and an ellipsoid, in the space where that is a unit ball
                up, a, b = self.up[c], 1 / (0.95 * self.R[c]), 1 / (0.57 * self.H[c])
                squash = lambda v: v * a + np.outer(v @ up, up) * (b - a)      # noqa: E731, B023
                o, v = squash((e - middle[c])[None])[0], squash(d)
                vv, ov = np.einsum("ij,ij->i", v, v), v @ o
                t = np.clip(-ov / vv, 0, 1)
                clear &= o @ o + 2 * t * ov + t * t * vv > 1
            ok[k] = clear
        return ok


class Treeworms:
    @classmethod
    def load(cls, scene_dir, seed: int, night: float = 0.0, windows=None, terrain=None, anemones=None, taken=()) -> "Treeworms":
        """None in a scene without boulder corals of known surface; everything here is then empty. taken: rows of (x, y, z, metres) where
        somebody else lives."""
        reef = Reef(scene_dir)
        try:
            terrain = terrain or (Grid(scene_dir) if reef.hosts else None)
        except (OSError, KeyError, ValueError):
            pass
        return cls(reef, seed, night, windows, terrain, anemones, taken)

    def __init__(self, reef: Reef, seed: int, night: float = 0.0, windows=None, terrain=None, anemones=None, taken=()):
        rng = self.rng = np.random.default_rng([seed, 64])
        self.sun = reef.sun
        found = self._settle(reef, windows, terrain, anemones, taken) if windows is not None and terrain is not None else []
        n = self.n = len(found)
        self.host = np.array([f[0] for f in found], int)
        self.foot, self.up = (np.array([f[k] for f in found], float).reshape(n, 3) for k in (1, 2))
        self.H = np.array([f[3] for f in found], float)
        self.form = np.array([f[4] for f in found], int)
        self.seed = rng.integers(1, 2**32, n, dtype=np.uint32)
        spin, a = rng.uniform(0, 2 * math.pi, n), np.cross(self.up, [0.0, 0.0, 1.0])
        a = np.where(np.linalg.norm(a, axis=1, keepdims=True) < 1e-3, [1.0, 0.0, 0.0], a)
        a /= np.linalg.norm(a, axis=1, keepdims=True) + 1e-12
        b = np.cross(self.up, a)
        x = a * np.cos(spin)[:, None] + b * np.sin(spin)[:, None]
        y = np.cross(x, self.up)                            # so that x, y, up turn the way Unreal's X, Y, Z do
        q = np.array([quat(np.stack([P.C @ x[i], P.C @ y[i], P.C @ self.up[i]], 1)) for i in range(n)]).reshape(n, 4)
        self.rec = np.zeros(n, P.REC)
        self.rec["p"], self.rec["q"] = P.unreal_pos(self.foot), np.rint(q * 32767)
        self.eyes = np.ascontiguousarray(self.foot + self.up * 0.6 * self.H[:, None])      # its eyes are on the feathers
        # the groups, one after another in all these arrays: (middle, radius), and where each begins
        first = np.flatnonzero(np.r_[True, np.diff(self.host) != 0]) if n else np.zeros(0, int)
        self.begin = np.r_[first, n].astype(np.int64)
        balls = [self.eyes[a:b] for a, b in zip(self.begin[:-1], self.begin[1:])]
        self.balls = np.array([[*e.mean(0), np.linalg.norm(e - e.mean(0), axis=1).max()] for e in balls]).reshape(-1, 4)
        off = np.linalg.norm(self.foot[:, None] - self.foot, axis=-1)
        self.company = (off < 0.20).sum(1) - 1              # neighbours within 20 cm
        self.beside = [np.flatnonzero((off[i] < 0.75 * (self.H[i] + self.H)) & (off[i] > 0)) for i in range(n)]    # so near that one feels the other go
        # its character
        self.nerve = rng.lognormal(0.0, 0.32, n)            # how strong a stimulus it takes
        self.patience = 10 ** (rng.normal(1.28, 0.20, n) + 0.018 * self.company)       # seconds in the tube, its own middle
        self.later = rng.uniform(0.3, 1.9, n)               # how dark it is when it stays in; over 1: it never does
        self.rest = rng.uniform(0.0, 0.05, n)               # nobody stands out quite as far as it could
        # the act: from a value and a speed to a goal in so many seconds; then the next of its plan
        self.t, self.night = 0.0, night
        self.hid, self.speed = self.rest.copy(), np.zeros(n)
        self.was, self.v0, self.goal, self.start, self.takes = self.hid.copy(), np.zeros(n), self.rest.copy(), np.zeros(n), np.ones(n)
        self.moves = np.zeros(n, bool)
        self.phase = np.zeros(n, np.uint16)                 # as the record has it
        self.due = np.full(n, np.inf)                       # when its next step begins
        self.plan: list[list] = [[] for _ in range(n)]      # (goal, seconds it takes, seconds it waits then)
        self.weary = np.zeros(n)                            # alarms that came to nothing: each makes the next count for less
        self.strong, self.dread = np.zeros(n), np.zeros(n)
        self.alarms = 0
        a = np.zeros(1)                                     # compiled now, not in the running tank, worms or none
        _look(self.eyes, self.balls, self.begin, self.sun, 1.0, np.full((1, 3), 1e3), a, a, a + 0.1, a, a, a > 1, a < 1, self.strong)
        _move(0.0, self.moves, self.start, self.takes, self.was, self.v0, self.goal, self.hid, self.speed, self.phase)
        for i in np.flatnonzero((rng.random(n) < 0.05) | self._abed()):       # the world does not begin with it
            self.hid[i] = self.was[i] = self.goal[i] = 1.0
            self.plan[i], self.due[i] = self._way_out(i), rng.uniform(1, 40)
        self.phase[:] = self.rec["phase"] = np.rint(self.hid * 32767)

    # ------------------------------------------------------------------ where they live
    def _settle(self, reef: Reef, windows, terrain, anemones, taken) -> list[tuple]:
        rng, out = self.rng, []
        if not reef.hosts:
            return out
        hosts = np.array(reef.hosts)
        crown = reef.at[hosts] + reef.up[hosts] * reef.H[hosts, None]
        z = -crown[:, 2]
        hosts, crown, z = (x[(z > RINGS[0][0]) & (z < RINGS[-1][1] + 0.3) & (reef.R[hosts] > 0.075) & windows.sees(crown, 0.35)] for x in (hosts, crown, z))
        eyes = np.array([e for e, _ in windows.sides])
        # the largest eight of each window in each ring are looked at closely: the start of the world waits for this
        side = np.argmin([np.linalg.norm(crown - e, axis=1) for e in eyes], axis=0)
        ring = np.minimum(np.searchsorted([b for _, b, _, _ in RINGS], z), len(RINGS) - 1)
        first = np.argsort(-np.minimum(reef.R[hosts], 0.35) - reef.H[hosts] * 0.1)
        kept = np.sort([m for g in range(len(RINGS)) for e in range(len(eyes)) for m in [m for m in first if ring[m] == g and side[m] == e][:8]]).astype(int)
        hosts, z = hosts[kept], z[kept]
        tried = []
        for i, dep in zip(hosts, z):
            p, way, free = reef.skin(i)
            k = np.flatnonzero(free & ((p - reef.at[i]) @ reef.up[i] > 0.30 * reef.H[i]) & (way[:, 1] > -0.25) & (way @ reef.up[i] > -0.1) & (p[:, 2] < -0.5))
            many_were = max(len(p) / max(1, len(k) // 500), 1)
            k = k[::max(1, len(k) // 500)]                  # points enough, and a third of the time
            k = k[windows.shows(p[k] + way[k] * 0.03, terrain)]
            k = k[reef.shows(i, p[k] + way[k] * 0.015, windows)] if len(k) else k
            k = k[terrain.distance(p[k] + way[k] * 0.07) > 0.045]
            k = k[reef.clear(i, p[k] + way[k] * 0.015, 0.02)]
            k = k[reef.clear(i, p[k] + way[k] * 0.035, 0.02)]
            if anemones is not None and anemones.n:
                k = k[(np.linalg.norm(p[k][:, None] - anemones.foot, axis=-1) > 1.1 * anemones.R + 0.04).all(1)]
            for *q, r in taken:
                k = k[np.linalg.norm(p[k] - q, axis=1) > r + 0.02]
            d = eyes[None] - p[k][:, None]                  # turned to an eye, not edge on
            far = np.linalg.norm(d, axis=-1)
            k = k[(np.einsum("nek,nk->ne", d, way[k]) / far).max(1) > 0.05] if len(k) else k
            if len(k) < 20:
                continue
            area = 4.2 * reef.R[i] * (reef.R[i] + reef.H[i]) * len(k) / many_were                 # square metres of it in sight, about
            tried.append((i, dep, k, area, int(np.argmin(far.min(0)))))
        many = {}
        for ring, (a, b, most, corals) in enumerate(RINGS):
            here = [t for t in tried if a <= t[1] < b or (ring == len(RINGS) - 1 and t[1] >= b)]
            worth = [min(t[3], 0.12) * rng.uniform(0.7, 1.3) for t in here]
            for q in np.argsort(worth)[::-1]:               # larvae settle where others have: a coral has many or none
                i, dep, k, area, side = here[q]
                if many.get((ring, side), 0) >= math.ceil(corals / len(eyes)) or len(out) >= CAPACITY:
                    continue
                want = min(most, int(PER_M2 * area * rng.uniform(0.8, 1.2)), CAPACITY - len(out))
                group = self._group(reef, i, k, want) if want >= 3 else []
                if len(group) >= 3:
                    out += group
                    many[ring, side] = many.get((ring, side), 0) + 1
        log.info("christmas tree worms: %d on %d corals", len(out), len({f[0] for f in out}))
        return out

    def _group(self, reef, i, k, want) -> list[tuple]:
        """Up to want worms on coral i, thickest round one to three spots of it, none touching another."""
        rng, (p, way, _) = self.rng, reef.skin(i)
        spots = p[rng.choice(k, 1 + (want > 7) + (want > 18))]
        near = np.linalg.norm(p[k][:, None] - spots, axis=-1).min(1)
        chance = np.exp(-0.5 * (near / (0.035 + 0.20 * reef.R[i])) ** 2) + 0.04
        order = k[np.argsort(-np.log(rng.random(len(k))) / chance)]                 # drawn one after another by that chance
        mine = rng.dirichlet(np.array(SHARE) * 7.0)                                   # every coral its own mixture of colours
        got = []
        for m in order:
            if len(got) == want:
                break
            high = float(np.clip(HIGH_M[0] * math.exp(rng.normal(0, HIGH_M[1])), *HIGH_M[2:]))
            if any(np.linalg.norm(p[m] - g[1]) < 0.66 * (high + g[3]) for g in got):
                continue
            up = way[m] + [0, 0.20, 0] + rng.normal(0, 0.10, 3)
            up /= np.linalg.norm(up)
            crown = p[m] + up * 0.75 * high                 # in a hollow the feathers would be in the coral
            if up @ way[m] < 0.8 or ((p - crown) ** 2).sum(1).min() < (0.62 * high) ** 2:
                continue
            got.append((i, p[m], up, high, int(rng.choice(len(SHARE), p=mine))))
        return got

    # ------------------------------------------------------------------ in and out
    def _go(self, i, to, takes) -> None:
        self.was[i], self.v0[i], self.goal[i], self.takes[i], self.start[i] = self.hid[i], self.speed[i], to, takes, self.t
        self.moves[i] = True

    def _way_out(self, i) -> list:
        """A closed brush first; a wait; as like as not back a little; half open; then out."""
        rng, slow = self.rng, float(np.clip((self.patience[i] / 25) ** 0.4, 0.7, 1.7))
        steps = [(rng.uniform(0.40, 0.52), slow * rng.uniform(1.2, 3.0), slow * rng.exponential(2.5))]
        while rng.random() < 0.35 and len(steps) < 4:       # thinks better of it
            steps += [(rng.uniform(0.60, 0.80), rng.uniform(0.25, 0.6), slow * rng.uniform(1, 5)), (rng.uniform(0.36, 0.50), slow * rng.uniform(1.5, 3.5), slow * rng.exponential(2.0))]
        steps.append((rng.uniform(0.17, 0.30), slow * rng.uniform(2.0, 4.5), slow * rng.exponential(1.2)))
        return steps + [(self.rest[i], slow * rng.uniform(4, 10), np.inf)]

    def _abed(self) -> np.ndarray:
        return self.night > self.later

    def frighten(self, i: int, much: float) -> None:
        """Worm i goes in: all the way if the reason is strong, else it only flinches."""
        rng = self.rng
        late, takes = rng.uniform(*LATE_S), rng.uniform(*IN_S)
        if much < 1.3 and self.hid[i] < 0.3 and rng.random() < 0.6:
            self.plan[i] = [(rng.uniform(0.22, 0.42), takes, rng.uniform(1.0, 5.0)), (self.rest[i], rng.uniform(1.5, 5.0), np.inf)]
        else:
            wait = self.patience[i] * 10 ** rng.normal(0, 0.17) * (1.0 - 0.35 * self.weary[i])
            self.plan[i] = [(1.0, takes, wait), *self._way_out(i)]
        self.due[i] = self.t + late
        self.weary[i] += 0.22 * (1 - self.weary[i])
        self.alarms += 1
        for j in self.beside[i]:                            # it feels its neighbour's feathers go
            if self.hid[j] < 0.5 and self.due[j] > self.t + 1.0 and rng.random() < 0.22:
                self.plan[j] = [(rng.uniform(0.3, 1.0), rng.uniform(*IN_S), rng.uniform(2, 12)), *self._way_out(j)[-2:]]
                self.due[j] = self.t + late + rng.uniform(0.05, 0.25)

    def live(self, w) -> None:
        """One tick of the world (settled.py)."""
        if not self.n:
            return
        if w.tick % 2:                                      # on the tick on which the anemones do not look
            a = w.animals
            self.look(a.pos, a.yaw, a.pitch, a.L, a.v, w.school.menace, a.flown & ~w.school.sits & (a.alarm < 0.5), a.active & ~a.asleep & (a.L > 0.06))
        self.step(w.dt, w.night.level)

    def spots(self) -> np.ndarray:
        return np.c_[self.eyes, 0.7 * self.H]

    def look(self, pos, yaw, pitch, length, speed, menace, calm, about=None) -> None:
        """What comes near, or between a worm and the sun. pos (m, 3), and of each its heading, length, speed (m/s), how much of a hunter it is
        (school.py) and whether it is one of a big school passing at its ease; about: who counts at all, everybody without it."""
        if not self.n:
            return
        if len(pos):
            _look(self.eyes, self.balls, self.begin, self.sun, 1.0 - self.night, np.ascontiguousarray(pos), yaw, pitch, length, speed, menace, calm,
                  np.ones(len(pos), bool) if about is None else about, self.strong)
        else:
            self.strong[:] = 0
        self.dread *= 1 - 1 / 90
        self.weary *= 1 - 1 / 7200                          # GUESS: it forgets in some minutes
        if self.strong.max(initial=0.0) <= 0.3:             # nobody is that nervous
            return
        # worn down by false alarms it minds less; with its nose just out again, more. In its tube it knows nothing
        shaky = (self.hid > 0.12) & (self.hid < 0.7)
        much = self.strong / (self.nerve * (1 + 0.9 * self.weary) * np.where(shaky, 0.75, 1.0))
        # a fish that stays is no news: it is how much nearer it comes that counts
        for i in np.flatnonzero((much > 1) & (much > 1.15 * self.dread) & (self.hid < 0.65)):
            self.dread[i] = much[i]
            if self.goal[i] < 0.9 and not (self.plan[i] and self.plan[i][0][0] == 1.0):
                self.frighten(int(i), float(much[i]))

    def step(self, dt: float, night: float) -> None:
        if not self.n:
            return
        self.t += dt
        self.night = night
        rng = self.rng
        chance = rng.random(), rng.random()
        if chance[0] < self.n * dt / SPONTANEOUS_S:
            i = int(rng.integers(self.n))
            if self.hid[i] < 0.2 and np.isinf(self.due[i]):
                self.plan[i], self.due[i] = [(1.0, rng.uniform(0.1, 0.4), rng.uniform(3, 25)), *self._way_out(i)], self.t
        if chance[1] < self.n * dt / 60.0:               # one after another they notice the hour
            i = int(rng.integers(self.n))
            if night > self.later[i] and np.isinf(self.due[i]) and self.hid[i] < 0.5:
                self.plan[i], self.due[i] = [(1.0, rng.uniform(1.5, 4.0), 60.0), *self._way_out(i)], self.t
        for i in np.flatnonzero(self.due <= self.t) if self.due.min() <= self.t else ():
            if self.hid[i] > 0.95 and night > self.later[i]:
                self.due[i] = self.t + rng.uniform(30, 90)  # not at this hour
                continue
            goal, takes, wait = self.plan[i].pop(0)
            self._go(i, goal, takes)
            self.due[i] = self.t + takes + wait if self.plan[i] else np.inf
        if self.moves.any():
            _move(self.t, self.moves, self.start, self.takes, self.was, self.v0, self.goal, self.hid, self.speed, self.phase)
            self.rec["phase"] = self.phase

    # ------------------------------------------------------------------ the messages
    def rows(self, first: int) -> np.ndarray:
        """ROSTER rows; slots count on from whoever comes before."""
        r = np.zeros(self.n, P.ROST)
        r["slot"], r["species"], r["variant"], r["scale"] = first + np.arange(self.n), ID, self.form, self.H
        r["tint"], r["seed"] = 255, self.seed
        return r

    def groups(self, first: int) -> list[tuple[int, int, np.ndarray]]:
        """phase: how far each has gone in; half a turn = all the way, so it never wraps. The rest stands still."""
        return [(ID, first, self.rec)] if self.n else []

    def who(self) -> list[dict]:
        """For the tools that play the world back in an Unreal of their own (unreal_run.record_fish), in the order of ``groups``."""
        return [{"mesh": MESH, "scale": float(self.H[i]), "variant": int(self.form[i]), "seed": (int(self.seed[i]) % 4096) / 4096} for i in range(self.n)]

    def control_list(self) -> list[dict]:
        """Nothing without any: a build without the mesh is not asked for it."""
        return [{"id": ID, "name": "christmas tree worm", "mesh": MESH, "capacity": CAPACITY, "wpo_cm": 6}] if self.n else []


@fast
def _look(eyes, balls, begin, sun, light, pos, yaw, pitch, length, speed, menace, calm, about, strong):
    """The strongest stimulus at each worm: 1 is what an average one goes in for."""
    for i in range(len(eyes)):
        strong[i] = 0.0
    for j in range(len(pos)):
        if not about[j]:
            continue
        L, c = length[j], math.cos(pitch[j])
        ax, ay, az = math.sin(yaw[j]) * c, math.sin(pitch[j]), -math.cos(yaw[j]) * c        # along the body, to the nose
        # how near its body may pass, by size, by speed and by what it is
        reach = 0.02 + 0.55 * L * min((L / 0.3) ** 0.9, 1.2) * (0.45 + 0.55 * min(speed[j] / 0.4, 1.0)) * (1 + 0.6 * menace[j])
        if calm[j]:
            reach *= 0.35
        far = 0.47 * L + max(3.4 * reach, min(4.3 * L, 1.3))                                # beyond that it is less than 0.3 to anybody
        for g in range(len(balls)):
          bx, by, bz = balls[g, 0] - pos[j, 0], balls[g, 1] - pos[j, 1], balls[g, 2] - pos[j, 2]
          if bx * bx + by * by + bz * bz > (far + balls[g, 3]) ** 2:
            continue
          for i in range(begin[g], begin[g + 1]):
            dx, dy, dz = eyes[i, 0] - pos[j, 0], eyes[i, 1] - pos[j, 1], eyes[i, 2] - pos[j, 2]
            r2 = dx * dx + dy * dy + dz * dz
            if r2 > far * far:
                continue
            s = min(max(dx * ax + dy * ay + dz * az, -0.45 * L), 0.45 * L)
            ex, ey, ez = dx - s * ax, dy - s * ay, dz - s * az
            d = max(math.sqrt(ex * ex + ey * ey + ez * ez) - 0.15 * L, 0.004)
            much = min(reach / d, 3.0)
            if not calm[j] and speed[j] > 0.06 and light > 0:                               # its shadow: soft at a distance, as the sun is under waves
                up = -(ex * sun[0] + ey * sun[1] + ez * sun[2])
                if 0.02 < up < 1.3:
                    aside = math.sqrt(max(ex * ex + ey * ey + ez * ez - up * up, 0.0))
                    edge = 0.10 * up + 0.01
                    dark = min(0.30 * L / (2 * edge), 1.6) * min(max((0.17 * L + edge - aside) / (2 * edge), 0.0), 1.0)
                    much = max(much, 1.35 * light * dark)
            if much > strong[i]:
                strong[i] = much


@fast
def _move(t, moves, start, takes, was, v0, goal, hid, speed, phase):
    """Each that is on its way: a quintic from the value and the speed it began with to rest at the goal."""
    for k in range(len(moves)):
        if not moves[k]:
            continue
        x, a, T = min((t - start[k]) / takes[k], 1.0), was[k], takes[k]
        v, c = v0[k] * T, goal[k] - a
        c3, c4, c5 = 10 * c - 6 * v, -15 * c + 8 * v, 6 * c - 3 * v
        hid[k] = min(max(a + x * (v + x * x * (c3 + x * (c4 + x * c5))), 0.0), 1.0)
        speed[k] = (v + x * x * (3 * c3 + x * (4 * c4 + x * 5 * c5))) / T if x < 1 else 0.0
        moves[k] = x < 1
        phase[k] = int(hid[k] * 32767 + 0.5)
