"""Night: who goes in when it gets dark, where each of them sleeps, and who comes out (aquarium/scene/day.yaml, animals).

Every animal has its own darkness at which it turns in, and turns out again in the morning. Its bed is a spot by the
rock that it can swim to: most beds are where no window sees them, so the reef empties by swimming, and nobody has to
be hidden. Snappers and sweetlips do not sleep: at night they live by other numbers.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import yaml

from aquarium.service.protocol import heading
from aquarium.service.world.brain import MOVE, SLEEP, TRAVEL
from aquarium.service.world.terrain import SURFACE_Y

DAY = Path(__file__).resolve().parents[2] / "scene" / "day.yaml"
HURRY_S = 60.0                      # after the light has jumped (somebody moved the slider) nobody takes their time
TRIES = 16                          # legs of a journey; then the nearest rock will have to do
# how much a bed out of sight, a bed in a hole and a bed near home are worth, and how much the choice is chance
TASTE = {"coral": (0.35, 0.5, 0.5, 0.45), "ledge": (3.0, 0.8, 0.3, 0.2), "home": (0, 0, 1, 0.2)}


class Night:
    def __init__(self, w, seed: int, level: float = 0.0):
        spec = yaml.safe_load(DAY.read_text())
        self.w, self.rng = w, np.random.default_rng([seed, 3])
        self.visits, n = spec["visits"], w.cast.n
        self.level, self.hurry_until = level, -1.0
        self.at = np.full(n, np.inf)                        # how dark it is when each turns in
        self.sleeps, self.dark, self.back = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
        self.hub, self.via, self.bed, self.yaw = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3)), np.zeros(n)
        self.tries = np.zeros(n, int)
        self.hides = np.zeros(n, bool)                      # sleeps out of sight, or tries again
        self.by_night: dict[int, dict] = {}                 # species id -> its settings at night
        for name, h in spec["animals"].items():
            s = w.cast.by_name[name]
            for i in (w.brain.groups[g] for g in np.unique(w.cast.group[w.cast.slots(name)])):
                i = i[w.animals.active[i]]                  # not those that only visit
                if not len(i):
                    continue
                self.at[i] = self.rng.uniform(h["from"], h["to"], len(i))
                if "as" in h:
                    self.by_night[s["id"]] = {**{k: v for k, v in s.items() if k != "under"}, **h["as"]}
                else:
                    self.sleeps[i], self.hides[i] = True, h["in"] == "ledge"
                    self._make_beds(i, h["in"])
        self.own = self.bed.copy(), self.yaw.copy()         # bed and yaw may turn out another, for that night
        self.dark = self.at <= level
        k = np.flatnonzero(self.abed)
        w.animals.place(k, self.bed[k], self.yaw[k])
        for i in k:
            w.brain._hold(i, self.bed[i], self.rng.uniform(5, 60), self.yaw[i], SLEEP)

    @property
    def abed(self) -> np.ndarray:
        """Asleep, or on the way there."""
        return self.dark & self.sleeps

    def set(self, level: float) -> None:
        if abs(level - self.level) > 0.1:
            self.hurry_until = self.w.t + HURRY_S
        self.level = level

    def habits(self, i: int) -> dict:
        sp = self.w.cast.sp[i]
        return self.by_night[sp] if self.dark[i] and sp in self.by_night else self.w.cast.species[sp]

    def step(self) -> None:
        """Whose time has come? A little slack, so that nobody dithers on the threshold."""
        now = np.where(self.dark, self.at <= self.level + 0.03, self.at <= self.level)
        k = np.flatnonzero(now != self.dark)
        if len(k):
            b, t = self.w.brain, self.w.t
            self.dark, self.tries[k] = now, 0
            self.bed[k], self.yaw[k] = self.own[0][k], self.own[1][k]
            self.back[k], b.has_then[k], b.leader[k] = ~now[k], False, -1
            wait = np.minimum(self.rng.exponential(6, len(k)), 25) if t < self.hurry_until else self.rng.uniform(0, 100, len(k))
            going = b.mode[k] == SLEEP                      # a sleeper stays until then, the others until they next decide
            b.until[k] = np.where(going, t + wait, np.minimum(b.until[k], t + wait))

    # ------------------------------------------------------------------ to bed and back
    def leads(self, i: int) -> bool:
        """Decide for an animal whose night it is, or that is still on its way home from it."""
        w, a, b = self.w, self.w.animals, self.w.brain
        L, here = a.L[i], a.base[i].copy()
        if self.dark[i] and self.sleeps[i]:
            if self.hides[i] and b.mode[i] == SLEEP and np.linalg.norm(self.bed[i] - self.own[0][i]) > 0.01:
                self.bed[i], self.yaw[i], self.tries[i] = self.own[0][i], self.own[1][i], 0      # it had given up: on, after a rest
            if np.linalg.norm(here - self.bed[i]) < 0.03 + 0.35 * L or self.tries[i] > TRIES:
                if self.tries[i] > TRIES:
                    self.bed[i], self.yaw[i], self.tries[i] = w.terrain.to_height(here[None], _off(L))[0], a.yaw[i], 0
                b._hold(i, self.bed[i], self.rng.uniform(20, 60), self.yaw[i], SLEEP, reach=0.3)
            else:
                self._leg(i, (self.hub[i], self.via[i], self.bed[i]))
            return True
        if not self.back[i]:
            return False
        home = b._spot(i) if w.cast.species[w.cast.sp[i]]["controller"] == "hover" else b.home[i]
        if self.tries[i] > TRIES or w.terrain.clear(here, home[None], 0.25 * L, 10)[0]:
            self.back[i] = False
            b._go(i, b._inside(i, home), self._pace(i), MOVE)
        else:
            self._leg(i, (self.via[i], self.hub[i], home))
        return True

    def _pace(self, i) -> float:
        fast = 2.0 if self.w.t < self.hurry_until else 1.0
        return fast * self.w.cast.species[self.w.cast.sp[i]]["cruise"] * self.w.animals.L[i] * self.rng.uniform(0.8, 1.25)

    def _leg(self, i, way) -> None:
        """To the furthest point of the way with a clear run from here; or somewhere near from which there is one."""
        a, b, clear = self.w.animals, self.w.brain, self.w.terrain.clear
        L, here, way = a.L[i], a.base[i].copy(), np.array(way)
        self.tries[i] += 1
        k = np.flatnonzero(clear(here, way, 0.25 * L, 10) & (np.linalg.norm(way - here, axis=1) > 0.02 + 0.25 * L))
        if len(k):
            slow = 0.5 if k[-1] == len(way) - 1 and np.linalg.norm(way[-1] - here) < 1.0 else 1.0       # not past it
            return b._go(i, way[k[-1]], slow * self._pace(i), TRAVEL)
        c = here + self.rng.uniform(-1, 1, (24, 3)) * [0.8, 0.6, 0.8] + [0, 0.2, 0]
        c = c[clear(here, c, 0.25 * L) & (c[:, 1] < a.y_most[i] - 0.2) & (c[:, 2] < a.z_most[i] - 0.1)]
        k = np.flatnonzero(clear(c[:, None], way, 0.25 * L).any(1)) if len(c) else ()
        b._go(i, c[k[0]] if len(k) else way[self.rng.integers(2)], self._pace(i), TRAVEL)

    # ------------------------------------------------------------------ where they sleep
    def _make_beds(self, i: np.ndarray, kind: str) -> None:
        """A bed for each of a group, with a way to it by one corner (via) from open water over their home (hub)."""
        w, a, rng, terrain = self.w, self.w.animals, self.rng, self.w.terrain
        L, home = float(a.L[i].max()), w.brain.home[i]
        centre = np.median(home, axis=0)
        hub = terrain.to_height(centre[None], 0.3 + 0.5 * L, 8)[0]
        self.hub[i] = self.via[i] = hub
        hidden, holes, near, luck = TASTE[kind]
        reach = np.ptp(home, axis=0) / 2 + (0.15 if kind == "home" else 1.1 + 2 * L)
        p = centre + rng.uniform(-1, 1, (500 + 12 * len(i), 3)) * reach
        p = terrain.to_height(p, _off(L), 8)
        d, n = terrain.sample(p)
        ok = (abs(d - _off(L)) < 0.02) & (p[:, 2] < a.z_most[i].min() - 0.1) & (np.abs(p - centre) < 1.3 * reach).all(1)
        ok &= ~((n[:, 1] > 0.85) & (p[:, 1] < -0.75)) | (kind == "home")           # not out on the sand
        p, n = p[ok], n[ok]
        # lying whichever way leaves nose and tail the most room
        yaw = rng.uniform(-np.pi, np.pi, (len(p), 8))
        ends = np.stack([terrain.sample(p[:, None] + e * L * heading(yaw, np.zeros_like(yaw)))[0] for e in (0.47, -0.45)]).min(0)
        best = ends.argmax(1)
        yaw, ok = yaw[np.arange(len(p)), best], ends.max(1) > 0.01 + 0.06 * L
        p, n, yaw = p[ok], n[ok], yaw[ok]
        # corners to go round
        vias = np.vstack([hub[None], hub + rng.uniform(-1, 1, (40, 3)) * np.maximum(reach, 0.3)])
        vias = vias[(terrain.sample(vias)[0] > 0.12 + 0.4 * L) & (vias[:, 1] < SURFACE_Y - 1.2) & (vias[:, 2] < a.z_most[i].min())]
        vias = np.vstack([hub[None], vias[terrain.clear(hub, vias, 0.4 * L, 10)]][:20])
        far = np.stack([np.where(terrain.clear(v, p, 0.25 * L, 10), np.linalg.norm(p - v, axis=1), np.inf) for v in vias])
        far += np.linalg.norm(vias - hub, axis=1)[:, None]
        ok = np.isfinite(far.min(0))
        if not ok.any():                                    # nowhere to go: by the rock at home
            self.bed[i], self.yaw[i] = terrain.to_height(home, _off(L), 8), a.yaw[i]
            return
        p, n, yaw, via = p[ok], n[ok], yaw[ok], vias[far.argmin(0)[ok]]
        roof = sum(np.clip(1 - terrain.sample(p + up)[0] / 0.35, 0, 1) for up in (0.3 * n, [0, 0.3, 0])) / 2
        # they stop a little short of it
        seen = w.windows.shows(p, terrain) | w.windows.shows(p + 0.35 * L * n, terrain)
        worth = -hidden * seen + holes * roof
        free = np.zeros(len(p))
        for j in rng.permutation(i):
            m = np.argmax(worth - near * np.linalg.norm(p - w.brain.home[j], axis=1) + luck * rng.normal(size=len(p)) - free)
            self.bed[j], self.yaw[j], self.via[j] = p[m], yaw[m], via[m]
            free += 5.0 * (np.linalg.norm(p - p[m], axis=1) < 0.8 * L)


def _off(L: float) -> float:
    """How far from the rock a sleeper's middle is: as near as animals.py lets it lie without a push."""
    return 0.32 * L + 0.015
