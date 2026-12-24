"""What each resident does next. An animal is asked once, when it arrives or when its time is up; between times its body
carries on (animals.py). So nothing here happens in unison: everyone has their own clock.

Hoverers have a place over the coral: anthias, chromis and dascyllus swim about theirs and strike at plankton, snappers hold it
facing the current; they move over, and dive for cover. Residents potter in straight bouts and sharp turns about their home, feed off the rock and
rest. The cleaner works her station, the clownfish their anemone. At night most of them sleep (night.py).
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.protocol import heading
from aquarium.service.world.school import SAFE
from aquarium.service.world.water import Drift

HOLD, PICK, MOVE, DIVE, HIDE, TO_FEED, FEED, TO_CLIENT, POSE, TRAVEL, SLEEP, ROAM = range(12)
# an outing: one that lives by the corals goes further off for a while. How often, how long, how many times its range and how much
# higher over the bottom are guesses
OUTING_EVERY_S, OUTING_S, OUTING_REACH, OUTING_RISE_M = 100.0, (20.0, 40.0), 2.5, 0.6


class Brain:
    def __init__(self, w):
        self.w, n, rng = w, w.cast.n, w.rng
        w.brain = self                                      # features.py fills in its tables while it is being made
        self.mode = np.zeros(n, np.int8)
        self.until = np.full(n, np.inf)
        self.alarm, self.leader = np.zeros(n, bool), np.full(n, -1)
        self.host = np.full(n, -1)                          # which anemone it lives in (anemones.py)
        self.home, self.then, self.has_then = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros(n, bool)
        self.offset, self.rise = rng.normal(0, 0.45, n), rng.uniform(0.0, 1.0, n)
        self.bites = np.zeros(n, int)
        self.bold = rng.uniform(0.0, 0.4, n)
        self.guest_until = np.full(n, np.inf)               # a visitor that has stopped to feed goes at this time
        self.abroad = np.full(n, -np.inf)                   # on an outing, away from its corals, until then
        self.next_out = rng.exponential(OUTING_EVERY_S, n)
        self.cover, self.peek = np.zeros((n, 3)), np.zeros(n, bool)     # where it dives to; on its way out again
        self.shift: dict[int, tuple] = {}                   # a group that has slid off: (until when, which way, its middle)
        self.client = -1                                    # who is at the cleaning station, or on the way
        self.groups = [np.flatnonzero(w.cast.group == g) for g in range(w.cast.group.max() + 1)]
        self.places: dict[int, np.ndarray] = {}             # a hovering group's spots over the coral, and which are taken
        self.taken: dict[int, np.ndarray] = {}
        self.place = np.zeros(n, int)
        self.lift = [Drift(rng, rng.uniform(240, 420)) for _ in self.groups]
        self.mood = [Drift(rng, rng.uniform(70, 150)) for _ in self.groups]
        self.ease, self.middle = np.full(len(self.groups), 0.6), np.zeros((len(self.groups), 3))     # how bold each cloud is
        self._settle_everyone()

    # ------------------------------------------------------------------ at the start
    def _settle_everyone(self) -> None:
        w, a, rng = self.w, self.w.animals, self.w.rng
        at, used = 0, []
        for s in w.cast.species:
            groups = range(at, at + len(s["shares"]))
            at += len(s["shares"])
            if s["controller"] in ("visitor", "perch"):      # perch: hawkfish.py places and moves them
                continue
            big = s["length"] > 0.2                         # the big ones share the reef out between them
            homes = w.terrain.homes(s["home"], len(groups), w.windows.sees, 1.5 if big else 0.9, used if big else [])
            for n, (g, home) in enumerate(zip(groups, homes)):
                i = self.groups[g]
                if n in s.get("visiting_groups", ()) or not len(i):
                    continue
                self._settle(s, g, i, home)
                if big:
                    used.append(home["pos"])
        w.features.begin()
        k = np.flatnonzero(a.active)
        self.until[k] = rng.uniform(0, 4, len(k))

    def _settle(self, s, g, i, home) -> None:
        w, a, rng = self.w, self.w.animals, self.w.rng
        lo, hi = s["height"]
        L = float(np.median(a.L[i]))
        if (own := w.features.settle(s, g, i)) is not None:                      # by a coral of its own
            self.home[i], self.middle[g], at = own, own.mean(0), own
        elif s["controller"] == "pair":
            if (at := w.butterflies.settle(i)) is None:     # no corals for them here: there are none
                return
            self.home[i], self.middle[g] = at, at.mean(0)
        elif s["controller"] == "hover":
            reach = float(np.clip(1.15 * home["radius"], 0.65 * s["range"], s["range"]))
            m = int(len(i) * 1.25) + 1
            self.places[g] = w.terrain.cloud(rng, home["pos"], reach, m, lo + 0.25 * L, hi, s["spacing"] * L,
                                               under="under" in s)
            self.place[i] = rng.permutation(m)[: len(i)]
            self.taken[g] = np.isin(np.arange(m), self.place[i])
            at = self.places[g][self.place[i]]
            self.home[i], self.middle[g] = at, at.mean(0)
        elif s["controller"] == "anemone":
            self.home[i], self.host[i] = home["pos"], w.anemones.nearest(home["pos"])
            middle, wide = self._crown(i[0], s)
            at = middle + self._dome(wide, len(i))
        else:
            down = 0.3 + 0.5 * L if "under" in s else 0.0
            self.home[i] = w.terrain.to_height(home["pos"][None] - [0, down, 0], 0.3 + 0.6 * L, 8)[0]
            at = self.home[i] + rng.normal(0, 0.35 + 0.8 * L, (len(i), 3)) * [1, 0.2, 1]
            at = w.terrain.to_height(at, lo + 0.6 * L, 8)
        at[:, 2] = np.minimum(at[:, 2], a.z_most[i] - 0.05)
        a.place(i, at, self._upstream() + self.offset[i])
        self.mode[i] = HOLD

    # ------------------------------------------------------------------ the one entry
    def decide(self, i: int) -> None:
        s = self.w.night.habits(i)
        if self.guest_until[i] < self.w.t:
            self.guest_until[i] = np.inf
            self.until[i] = np.inf
            self.alarm[i] = False
            for p in self.w.passes:
                p.rejoin(self.w, i) if i in p.i else None
            return
        if self.alarm[i]:
            self.alarm[i] = False
            if self.mode[i] != SLEEP:
                return self._flee(i, s)
        if i == self.client and not self.has_then[i]:
            return self._be_cleaned(i, s)
        if self.has_then[i]:                                # over the top of something, now down the other side
            self.has_then[i] = False
            return self._go(i, self.then[i], self.w.animals.pace[i], self.mode[i])
        if self.w.night.leads(i):
            return
        if self._on_an_outing(i, s):
            return self._bout(i, s)
        if self.w.features.decide(i, s):
            return
        {"hover": self._hover, "cleaner": self._cleaner, "anemone": self._anemone, "pair": self.w.butterflies.decide}.get(s["controller"], self._resident)(i, s)

    # ------------------------------------------------------------------ acts
    def _hold(self, i, at, secs, face, mode=HOLD, tilt=0.0, reach=0.3) -> None:
        a = self.w.animals
        a.roam[i] = 0.0
        a.wake(i)
        a.go[i], a.dive[i], a.asleep[i] = False, False, mode == SLEEP
        a.aim[i], a.face[i], a.tilt[i], a.reach[i] = at, face, tilt, reach
        a.keep[i] = mode in (FEED, POSE, SLEEP)
        self.mode[i], self.until[i] = mode, self.w.t + secs

    def _roam(self, i, about, metres, secs) -> None:
        """Swim about a place, up to so far from it."""
        a = self.w.animals
        a.go[i] = a.dive[i] = a.asleep[i] = a.keep[i] = False
        a.aim[i], a.roam[i] = about, metres
        self.mode[i], self.until[i] = ROAM, self.w.t + secs

    def _go(self, i, to, pace, mode, dive=False) -> None:
        a = self.w.animals
        a.go[i], a.dive[i], a.aim[i], a.pace[i], a.tilt[i] = True, dive, to, pace, 0.0
        self.mode[i], a.asleep[i] = mode, False
        a.wake(i)
        self.until[i] = self.w.t + 0.8 + 1.6 * float(np.linalg.norm(to - a.base[i])) / pace

    def _way(self, i, to, pace, mode) -> bool:
        """There directly, or over the top of what is between; False if neither is clear."""
        a, terrain = self.w.animals, self.w.terrain
        room, here = 0.3 * a.L[i], a.base[i].copy()
        if terrain.clear(here, to[None], room)[0]:
            self._go(i, to, pace, mode)
            return True
        for up in (0.35, 0.8, 1.3):
            over = (here + to) / 2 + [0, up, 0]
            if over[1] < terrain.surface_y - 0.6 and terrain.clear(here, over[None], room)[0] and terrain.clear(over, to[None], room)[0]:
                self._go(i, over, pace, mode)
                self.then[i], self.has_then[i] = to, True
                return True
        return False

    def _upstream(self) -> float:
        c = self.w.water.current
        return math.atan2(-c[0], c[2])

    # ------------------------------------------------------------------ hoverers
    def _spot(self, i) -> np.ndarray:
        """Its place in the cloud as the cloud is now: higher when all is calm, down on the coral when it is not."""
        w, g = self.w, self.w.cast.group[i]
        s = w.cast.species[w.cast.sp[i]]
        if "under" in s:
            until, way, middle = self.shift.get(g, (0, 0, 0))
            return self.home[i] if until < w.t else middle + 0.8 * (self.home[i] - middle) + way
        ease, middle = self.ease[g], w.features.middle(i, self.middle[g])
        lift = (0.35 + 0.9 * self.lift[g](w.t)) * self.rise[i] ** 2 * 0.65 * s["height"][1] * ease
        at = middle + (self.home[i] - middle) * [0.78 + 0.34 * ease, 1, 0.78 + 0.34 * ease] + [0, lift, 0]
        d, n = w.terrain.sample(at)
        low = 0.5 * w.animals.L[i] + s["height"][0] * 0.5
        return at + n * (max(low, d * (1 - 0.33 * w.school.shy[i])) - d)

    def clouds(self) -> None:
        """Every half second: plankton eaters rise and spread while all is calm, a minute or so of it, and draw in at once, down
        and together, when some of them are uneasy (Hobson)."""
        w, a = self.w, self.w.animals
        w.features.watch()
        for g in self.places:
            i = self.groups[g]
            bold = max(0.0, 1 - 3.0 * float(a.alarm[i].mean()) - 0.7 * float(w.school.shy[i].mean()))
            was = self.ease[g]
            self.ease[g] += (bold - was) * (0.25 if bold < was else 0.012)
            if bold < was - 0.25 and "under" not in w.cast.species[w.cast.sp[i[0]]]:
                k = i[(self.mode[i] == ROAM) | (self.mode[i] == HOLD)]             # they need not think about it for long
                self.until[k] = np.minimum(self.until[k], w.t + w.rng.uniform(0, 1.5, len(k)))

    def _hover(self, i, s) -> None:
        w, a, rng = self.w, self.w.animals, self.w.rng
        L, m, spot = a.L[i], self.mode[i], self._spot(i)
        if m == DIVE:
            return self._hide(i)
        if m == HIDE:
            if w.school.close[i] < SAFE:
                self.until[i] = w.t + (w.features.hiding(i, still=True) or rng.uniform(0.5, 2.5))
                return
            self.peek[i] = True                             # out to the edge, a look round, and then up
            return self._go(i, a.base[i] + 0.4 * (spot - a.base[i]), L * rng.uniform(0.9, 1.6), MOVE)
        if self.peek[i]:
            self.peek[i] = False
            return self._hold(i, a.base[i].copy(), rng.uniform(1.0, 5.0), a.yaw[i] + rng.normal(0, 0.8))
        away = float(np.linalg.norm(spot - a.base[i]))
        busy = 1 + 0.45 * self.mood[w.cast.group[i]](w.t)
        r = rng.random()
        if m in (HOLD, ROAM) and away < 6 * L:
            if m == ROAM and r < (0.19 if w.cast.variant[i] or s["name"] == "dascyllus" else 0.02) * busy:
                return self._chase(i, s)
            if r > 0.85:                                    # somewhere else in the cloud
                g = w.cast.group[i]
                free = np.flatnonzero(~self.taken[g])
                free = free[rng.integers(len(free), size=4)]
                to = free[np.argmin(((self.places[g][free] - self.home[i]) ** 2).sum(1))]
                self.taken[g][self.place[i]], self.taken[g][to] = False, True
                self.place[i], self.home[i] = to, self.places[g][to]
                spot = self._spot(i)
                away = float(np.linalg.norm(spot - a.base[i]))
        roams = w.features.roam(i, s.get("roam", 0.0))
        if away > max(2.5 * L, 1.6 * roams) and w.terrain.clear(a.base[i], spot[None], 0.3 * L)[0]:
            if away > 6 * L or rng.random() < 0.4:
                return self._go(i, spot, s["cruise"] * L * rng.uniform(0.6, 1.1), MOVE)
        if roams:
            return self._roam(i, spot, roams, rng.uniform(4, 12) / busy)
        self.offset[i] = 0.55 * self.offset[i] + rng.normal(0, 0.42)
        lo, hi = s["rest"]
        rest = (lo + (hi - lo) * rng.beta(1.2, 2.2)) / busy
        self._hold(i, spot, rest, self._upstream() + self.offset[i])

    def _chase(self, i, s) -> None:
        """At the nearest neighbour, which makes off a fifth faster; both are soon back where they belong."""
        w, a, rng = self.w, self.w.animals, self.w.rng
        j = w.near[i, 0]
        if w.cast.group[j] == w.cast.group[i] and self.mode[j] in (HOLD, MOVE, ROAM) and w.near_d[i, 0] < 8 * a.L[i]:
            gone = a.base[j] - a.base[i]
            gone = a.base[j] + gone / (np.linalg.norm(gone) + 1e-6) * rng.uniform(2, 5) * a.L[i]
            d, n = w.terrain.sample(gone)
            gone = gone + n * max(0.0, 0.5 * a.L[i] - d)
            self._go(j, gone, 4.8 * a.L[j], PICK)
            return self._go(i, a.base[j].copy(), 4.0 * a.L[i], PICK)
        self._roam(i, self._spot(i), s["roam"], rng.uniform(1, 4))

    # ------------------------------------------------------------------ residents
    def _resident(self, i, s) -> None:
        w, a, rng, m = self.w, self.w.animals, self.w.rng, self.mode[i]
        L = a.L[i]
        if m == FEED or m == TO_FEED:
            return self._bite(i, s)
        if m == DIVE:
            return self._hold(i, a.base[i], rng.uniform(0.6, 2.5), a.yaw[i], HIDE)
        if self.leader[i] >= 0:
            j, self.leader[i] = self.leader[i], -1
            side = rng.choice([-1, 1]) * (0.5 * s["spacing"] + 0.5)
            to = a.aim[j] + L * np.array([side * math.cos(a.yaw[j]), rng.uniform(-0.3, 0.3), side * math.sin(a.yaw[j])]) * 1.0
            to = w.terrain.to_height(to[None], max(0.45 * L, s["height"][0]), 2)[0] if w.terrain.sample(to)[0] < 0.5 * L else to
            if self._way(i, self._inside(i, to), s["cruise"] * L * rng.uniform(1.0, 1.35), MOVE):
                return
        if m == MOVE:
            r = rng.random()
            if r < s["p_graze"] and self._to_feed(i, s):
                return
            if r < s["p_graze"] + s["p_rest"]:
                lo, hi = s["rest"]
                look = a.yaw[i] + rng.normal(0, 0.35)
                if hi > 10:                                 # one that stays a while lies along the reef, not nose to it
                    look = math.copysign(math.pi / 2, math.sin(a.yaw[i])) + rng.normal(0, 0.5)
                return self._hold(i, a.base[i] + 0.4 * L * heading(a.yaw[i], np.array(0.0)), rng.uniform(lo, hi), look)
        if m == HOLD and L > 0.25 and rng.random() < 0.35:                       # only a look about
            return self._hold(i, a.aim[i].copy(), rng.uniform(*s["rest"]) * 0.5, a.face[i] + rng.normal(0, 0.35))
        self._bout(i, s)

    def _inside(self, i, p):
        a, p = self.w.animals, self.w.features.keep_off(i, p)
        return np.array([p[0], min(p[1], a.y_most[i] - 0.2), min(p[2], a.z_most[i] - 0.1)])

    def _on_an_outing(self, i, s) -> bool:
        """Now and then one that swims about its corals goes further off for a while, over the sand and through the open water,
        and whoever keeps it company goes along."""
        w, t = self.w, self.w.t
        if self.abroad[i] > t:
            return True
        if t < self.next_out[i] or s["controller"] != "resident" or not np.isinf(self.guest_until[i]) or w.night.dark[i]:
            return False
        till = t + w.rng.uniform(*OUTING_S)
        for j in self.groups[w.cast.group[i]]:
            if j == i or (self.mode[j] in (HOLD, MOVE, ROAM) and w.rng.random() < s["together"]):
                self.abroad[j], self.next_out[j] = till, till + w.rng.exponential(OUTING_EVERY_S)
        return True

    def _bout(self, i, s) -> None:
        """The next straight run: onward if there is room and home is near, home if it is not."""
        w, a, rng = self.w, self.w.animals, self.w.rng
        L, here, home = a.L[i], a.base[i].copy(), self.home[i]
        reach = s["range"] if np.isinf(self.guest_until[i]) else 1.0
        abroad = self.abroad[i] > w.t
        reach *= OUTING_REACH if abroad else 1.0
        out = float(np.hypot(here[0] - home[0], here[2] - home[2])) / reach
        homeward = math.atan2(home[0] - here[0], here[2] - home[2])
        m = 10
        yaw = np.where(rng.random(m) < min(0.95, 0.15 + 0.7 * out * out), homeward + rng.normal(0, 0.6, m),
                       a.yaw[i] + rng.normal(0, 0.35 if abroad else 0.95, m))       # on an outing it holds its course
        far = np.clip((1.6 if abroad else 1.0) * s["bout"] * rng.lognormal(0, 0.45, m), 2 * L, 3 * s["bout"])
        to = here + far[:, None] * np.c_[np.sin(yaw), rng.uniform(-0.25, 0.25, m), -np.cos(yaw)]
        lo, hi = s["height"]
        hi += OUTING_RISE_M if abroad else 0.0
        d, _ = w.terrain.sample(to)
        to = w.terrain.to_height(to, np.clip(d, lo + 0.3 * L, rng.uniform(lo, hi, m) + 0.4 * L), 4)
        ok = w.terrain.clear(here, to, 0.25 * L) & (to[:, 2] < a.z_most[i] - 0.1) & (to[:, 1] < 1.9)
        ok &= np.hypot(to[:, 0] - home[0], to[:, 2] - home[2]) < max(1.15, out) * reach
        ok &= np.linalg.norm(to - here, axis=1) > 1.5 * L
        ok &= ("under" not in s) | (to[:, 1] < home[1] + 0.25)
        ok &= w.windows.sees(to, -0.2) | (rng.random(m) < 0.25)
        k = np.flatnonzero(ok)
        pace = s["cruise"] * L * rng.uniform(0.75, 1.2)
        if len(k):
            self._go(i, to[k[0]], pace, MOVE)
        elif not self._way(i, home, pace, MOVE):
            self._hold(i, here, rng.uniform(0.5, 1.5), a.yaw[i] + rng.uniform(-1.5, 1.5))
            return
        if np.linalg.norm(a.aim[i] - here) > 3 * L:
            for j in self.groups[w.cast.group[i]]:
                if j != i and self.mode[j] in (HOLD, MOVE, ROAM) and rng.random() < s["together"] and self.leader[i] != j:
                    self.leader[j] = i
                    self.until[j] = min(self.until[j], w.t + rng.uniform(0.25, 1.4))

    def _to_feed(self, i, s) -> bool:
        """Find a mouthful of turf near by, and the pose that puts the mouth on it."""
        w, a, rng = self.w, self.w.animals, self.w.rng
        L = a.L[i]
        seed = a.base[i] + rng.normal(0, 0.25, 3) * [1, 0.3, 1] + 0.5 * L * heading(a.yaw[i], np.array(0.0))
        rock = w.terrain.to_height(seed[None], 0.0, 6)[0]
        d, n = w.terrain.sample(rock)
        if abs(d) > 0.05 or np.linalg.norm(rock - a.base[i]) > 0.9 + L or n[1] < -0.2:
            return False
        wall = math.hypot(n[0], n[2])
        face = math.atan2(-n[0], n[2]) + rng.normal(0, 0.4) if wall > 0.35 else a.yaw[i] + rng.normal(0, 0.5)
        tilt = -min(a.pitch_most[i] + 0.35, rng.uniform(0.5, 0.95) * max(0.0, n[1]) + 0.1)
        at = self._inside(i, rock + 0.04 * L * n - 0.47 * L * heading(np.array(face), np.array(tilt)))
        if w.terrain.sample(at)[0] < 0.2 * L or not w.terrain.clear(a.base[i], at[None], 0.15 * L)[0]:
            return False
        self._go(i, at, 0.9 * L, TO_FEED)
        a.face[i], a.tilt[i] = face, tilt
        self.then[i], self.bites[i] = at, rng.integers(3, 11)
        return True

    def _bite(self, i, s) -> None:
        a, rng = self.w.animals, self.w.rng
        L, face, tilt = a.L[i], a.face[i], a.tilt[i]
        if self.mode[i] == TO_FEED:
            return self._hold(i, self.then[i], rng.uniform(0.5, 1.0), face, FEED, tilt, reach=1.1)
        self.bites[i] -= 1
        if self.bites[i] <= 0:
            return self._bout(i, s)
        back = rng.uniform(0.12, 0.3) * L * (self.bites[i] % 2)
        at = self.then[i] - back * heading(np.array(face), np.array(tilt))
        self._hold(i, at, rng.uniform(0.3, 0.75), face + rng.normal(0, 0.06), FEED, tilt, reach=1.1)

    def graze_with(self, i, at, until) -> None:
        """A visitor drops out of its shoal to feed about ``at`` for a while."""
        a, rng = self.w.animals, self.w.rng
        self.home[i], self.guest_until[i] = at, until
        a.steered[i], self.alarm[i] = False, False
        self._go(i, a.base[i] + 1.5 * a.L[i] * heading(a.yaw[i], np.array(-0.2)), a.pace[i] * 0.8, MOVE)
        self.until[i] = self.w.t + rng.uniform(0.1, 1.2)

    # ------------------------------------------------------------------ the station
    def call_client(self) -> bool:
        """Somebody near the station comes to be cleaned."""
        w, a, rng = self.w, self.w.animals, self.w.rng
        crew = w.cast.slots("cleaner_wrasse")
        if self.client >= 0 or not a.active[crew].any() or w.night.abed[crew].any():
            return False
        st = self.home[crew[0]]
        k = np.flatnonzero(a.active & ~a.steered & ~w.night.abed & np.isinf(self.guest_until)
                           & np.isin(w.cast.sp, [w.cast.by_name[s]["id"] for s in (
                               "surgeonfish", "angelfish", "sweetlips", "parrotfish", "grouper", "bannerfish", "snapper", "butterflyfish")]))
        k = k[np.isin(self.mode[k], (HOLD, MOVE, ROAM))]
        k = sorted(k, key=lambda j: np.linalg.norm(a.base[j] - st) * rng.uniform(0.5, 1.5))
        for j in k[:16]:
            at = w.terrain.to_height((st + rng.normal(0, 0.15, 3))[None], 0.5 * a.L[j] + 0.12, 8)[0]
            if self._way(j, self._inside(j, at), w.cast.species[w.cast.sp[j]]["cruise"] * a.L[j], TO_CLIENT):
                self.client, self.leader[j] = int(j), -1
                return True
        return False

    def _be_cleaned(self, i, s) -> None:
        a, rng = self.w.animals, self.w.rng
        station = self.home[self.w.cast.slots("cleaner_wrasse")[0]]
        if self.mode[i] != TO_CLIENT or np.linalg.norm(a.base[i] - station) > 1.2:        # done, or it never got there
            self.client = -1
            return self._bout(i, s) if "bout" in s else self._hover(i, s)
        # surgeonfish stand on their heads for it, the rest tip up
        tilt = -rng.uniform(0.75, 1.05) if s["name"] == "surgeonfish" else rng.uniform(0.25, 0.6)
        self._hold(i, a.base[i].copy(), rng.uniform(14, 36), a.yaw[i] + rng.normal(0, 0.4), POSE, tilt, reach=0.3)

    def _cleaner(self, i, s) -> None:
        w, a, rng = self.w, self.w.animals, self.w.rng
        L, c = a.L[i], self.client
        if self.mode[i] == DIVE:
            return self._hold(i, a.base[i], rng.uniform(0.6, 2), a.yaw[i], HIDE)
        if c >= 0 and self.mode[c] == POSE and np.linalg.norm(a.base[c] - a.base[i]) < 1.5:
            # along her client's flank, a nip, and on
            if self.mode[i] == MOVE and rng.random() < 0.7:
                gone = a.base[c] - a.base[i]
                return self._hold(i, a.base[i], rng.uniform(0.3, 1.1), math.atan2(gone[0], -gone[2]))
            l, side = a.L[c], rng.choice([-1.0, 1.0])
            nose, yaw = heading(a.yaw[c], a.pitch[c]), a.yaw[c]
            to = a.base[c] + nose * l * rng.uniform(-0.35, 0.42) + side * (0.11 * l + 0.45 * L) * np.array(
                [math.cos(yaw), 0, math.sin(yaw)]) + [0, rng.uniform(-0.12, 0.16) * l, 0]
        elif self.mode[i] == MOVE and rng.random() < 0.45:
            return self._hold(i, a.base[i], rng.uniform(*s["rest"]), a.yaw[i] + rng.normal(0, 0.8))
        else:                                               # the bobbing dance that says she is open
            up = 0.14 if a.base[i][1] < self.home[i][1] else -0.10
            to = self.home[i] + [rng.normal(0, 0.14), up + rng.normal(0, 0.04), rng.normal(0, 0.14)]
        d, n = w.terrain.sample(to)
        self._go(i, self._inside(i, to + n * max(0.0, 0.4 * L - d)), s["cruise"] * L * rng.uniform(0.7, 1.4), MOVE)

    # ------------------------------------------------------------------ the anemone
    def _dome(self, r, n):
        rng = self.w.rng
        a, h = rng.uniform(0, 2 * math.pi, n), rng.uniform(0.04, 0.10 + 0.6 * r, n)
        out = r * np.sqrt(rng.random(n)) * 1.05
        return np.c_[out * np.cos(a), h, out * np.sin(a)]

    def _crown(self, i, s):
        """(where the middle of its anemone is, how far it goes from there): both shrink when that one closes."""
        k = self.host[i]
        return self.w.anemones.bed(k) if k >= 0 else (self.home[i], s["range"])

    def _anemone(self, i, s) -> None:
        w, a, rng = self.w, self.w.animals, self.w.rng
        L, (home, wide) = a.L[i], self._crown(i, s)
        if self.mode[i] == DIVE:
            return self._hold(i, a.base[i], rng.uniform(1.0, 4.0), a.yaw[i], HIDE)
        if self.mode[i] != ROAM or rng.random() < 0.6:      # waggling about in it, never still
            if self.host[i] >= 0:
                return self._roam(i, w.anemones.lie(self.host[i], rng), 0.4 * s["roam"], rng.uniform(2, 7))
            return self._roam(i, home + self._dome(s["range"] * 0.6, 1)[0] + [0, 0.5 * L, 0], s["roam"], rng.uniform(2, 7))
        to = home + self._dome(wide * 0.8, 1)[0]
        pace = s["cruise"] * L * rng.uniform(0.8, 1.6)
        if rng.random() < 0.1:                              # out to see somebody off, or for a morsel
            to, pace = to + rng.uniform(0.15, 0.35) * np.array([rng.normal(0, 1), 0.7, rng.normal(0, 1)]), 3.5 * L
        d, n = w.terrain.sample(to)
        self._go(i, self._inside(i, to + n * max(0.0, 0.4 * L - d)), pace, MOVE)

    # ------------------------------------------------------------------ fright
    def hiding(self, k: np.ndarray) -> np.ndarray:
        return (self.mode[k] == DIVE) | (self.mode[k] == HIDE)

    def frightened(self, k: np.ndarray, away: np.ndarray, dart: np.ndarray) -> None:
        """These have just bolted (school.py): when the start is over they make for cover, each as its kind does."""
        w, a, rng = self.w, self.w.animals, self.w.rng
        if self.client in k:
            self.client = -1
        self.has_then[k], self.peek[k], self.alarm[k] = False, False, True
        self.until[k] = w.t + np.where(dart, 0.2, 0.0) + rng.uniform(0, 0.2, len(k))
        here, L = a.base[k], a.L[k]                         # into the coral, by the shortest way
        to = w.terrain.to_height(here + rng.normal(0, 0.06, (len(k), 3)), 0.4 * L + 0.01, 4) - here
        self.cover[k] = w.features.cover(k, here + to * np.minimum(1.0, 0.9 / (np.linalg.norm(to, axis=1) + 1e-6))[:, None])
        for g in np.unique(w.cast.group[k[~dart]]):         # snappers: the whole shoal a little further off, closer together
            i = self.groups[g]
            if len(i) > 4 and self.shift.get(g, (0,))[0] < w.t:
                way = away[w.cast.group[k] == g].mean(0) * [1, 0, 1] + rng.normal(0, 0.05, 3) * [1, 0, 1]
                way *= 0.8 / (np.linalg.norm(way) + 1e-6)
                middle = self.home[i].mean(0)
                room = w.terrain.sample(middle + 0.8 * (self.home[i] - middle) + way)[0].min()
                self.shift[g] = w.t + rng.uniform(20, 40), way if room > 0.4 * a.L[i].max() else 0 * way, middle
                self.until[i], self.alarm[i] = np.minimum(self.until[i], w.t + rng.uniform(0, 0.8, len(i))), True

    def _hide(self, i) -> None:
        """24 s in the middle, 11% less for each mate that hides near by (Ashabranner 2026, a damselfish), small ones first."""
        w, a = self.w, self.w.animals
        mates = w.near[i, :6]
        company = min(4, int(((self.mode[mates] == HIDE) & (w.cast.group[mates] == w.cast.group[i])).sum()))
        size = a.L[i] / w.cast.species[w.cast.sp[i]]["length"]
        secs = min(60.0, max(4.0, size ** 2 * w.rng.lognormal(math.log(24) - 0.12 * company, 0.8)))
        self._hold(i, a.base[i].copy(), w.features.hiding(i) or secs, a.yaw[i], HIDE)

    def _flee(self, i, s) -> None:
        w, a, rng = self.w, self.w.animals, self.w.rng
        L, here, dash = a.L[i], a.base[i], s["dash"] * a.L[i]
        if s["name"] == "snapper" and s["controller"] == "hover":
            return self._go(i, self._spot(i), 0.4 * dash, MOVE)
        if s["controller"] == "anemone":
            middle, wide = self._crown(i, s)
            to = middle + self._dome(0.5 * wide, 1)[0]
        elif s["controller"] == "resident":
            away = w.school.away[i] * [1, 0.2, 1] + rng.normal(0, 0.25, 3)
            to = here + away / (np.linalg.norm(away) + 1e-6) * rng.uniform(0.4, 0.8) * (1 + L)
            d, n = w.terrain.sample(to)
            to = to + n * (max(0.45 * L, 0.5 * s["height"][1]) - d) * (1 if d < 0.45 * L else 0.5)
        else:
            to = self.cover[i]
        self._go(i, self._inside(i, to), dash * rng.uniform(0.6, 1.0), DIVE, dive=True)
