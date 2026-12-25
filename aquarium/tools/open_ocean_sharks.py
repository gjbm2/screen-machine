"""The open ocean's sharks: the big tank's swimming bodies (bigtank_shark_swim.SwimShark, Water), with urges of their own for open water.

    sharks = Sharks(3, rng, surface=2.2, water=ROW["water"])
    sharks.step(dt, school)                  # steps at 60 a second
    school.step(dt, sharks.hunters())        # (m, 10): what the fish see of them
    sharks.all[0].body(points), .record()    # as every shark of the big tank

Each cruises where its whim takes it, content to have the fish in sight: not in among them, not far off. Hunger grows in it, by its own measure and
faster where the fish are thick before it. A hungry one likes the water where the fish are thick, and goes there; when they are close ahead of its snout
it rushes, two or three times as fast, straight on through, and that spends its hunger in a few seconds. Then it cruises again. It looks at the
turns it could make and takes the one whose water it likes best; nothing tells it a way or a time, and the fish are not told that it comes.
The body swims by its own movement (swim.py).
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from numba import njit

from aquarium.service.world.open_ocean_school import _off
from aquarium.tools import bigtank_shark as F
from aquarium.tools import bigtank_shark_swim as S

# A bronze whaler (the sardine run's shark): the blacktip's outline, larger and slower in the beat. A kind of our own name, nothing of theirs changed
WHALER = "whaler"
F.KINDS.setdefault(WHALER, replace(F.KINDS["blacktip"], metres=2.3, speed=.95, hertz=.62))
for table in (S.HEAVY, S.SWING, S.DRAG, S.LEAST):
    table.setdefault(WHALER, table["blacktip"])

LOOKS = 12                                    # steps between two looks at where to go
HUNGRY_S = (110.0, 300.0)                     # s from fed to hungry, each time another; with fish thick before it up to a third sooner
RUSH, SPENT_S = (2.3, 3.0), (2.6, 4.2)        # times its cruising speed; how long until that has spent its hunger
CONTENT = (1.5, 4.5)                          # m from the nearest fish, between which it is content
AHEAD, TURNS = np.arange(.75, 9.1, .75), np.linspace(-1, 1, 15)
FAR = np.array([-1e3, 1e3, -1e3])
# A cabin in the water (open_ocean_school._off): m from its skin that the middle of the body would keep, at least and rather, on the way it means to go. No wide berth: it may
# slide by a hand's breadth off. HULL: points all over its own skin (body lengths; right, up, tail; snout, fins and tail in), for how near it really is
LEAST, RATHER = .55, .85
HULL = np.array([(0.172, -0.105, -0.02), (-0.172, -0.105, -0.02), (0, 0.172, 0.055), (0, 0, -0.38), (0, 0.115, 0.621), (-0.002, -0.043, 0.133),
                 (0.001, 0.085, -0.114), (0.007, -0.024, 0.397), (0.151, -0.094, -0.047), (-0.15, -0.093, -0.049), (0, 0.163, 0.062), (-0.001, -0.044,
                 -0.219), (0, -0.122, 0.524), (0.002, 0.043, 0.258), (-0.002, 0.016, 0.527), (-0.057, 0.044, 0.046), (0.058, 0.059, -0.002), (0.076,
                 -0.031, -0.123), (-0.074, -0.028, -0.122), (0.033, 0.033, -0.284), (-0.047, 0.046, -0.197), (0.053, 0.042, -0.188), (-0.065, 0.042,
                 -0.053), (0.048, -0.022, 0.053), (-0.048, -0.014, -0.295), (0.056, -0.071, 0.2), (-0.038, 0.028, 0.177), (-0.056, -0.071, 0.2), (0,
                 0.061, 0.342), (-0.001, 0.119, -0.012), (-0.004, -0.052, 0.476), (0.04, 0.007, 0.181), (0, 0.025, 0.454)])


@njit(cache=True, fastmath=True)
def _shut(pos, yaw, climb, speed, w, cabins):
    """How much a cabin is in the way of this turn: the water its body needs, looked at every .3 m of the way."""
    cost, far = 0.0, 4.0 + 1.4 * speed
    for c in cabins:
        if (c[0] - pos[0]) ** 2 + (c[1] - pos[1]) ** 2 + (c[2] - pos[2]) ** 2 > (far + 2.0) ** 2:
            continue
        x, y, z, a, d = pos[0], pos[1], pos[2], yaw, 0.0
        while d < far:
            a += .15 * w / speed
            x, y, z, d = x + .3 * np.sin(a), y + .3 * climb / speed, z - .3 * np.cos(a), d + .3
            a += .15 * w / speed
            gap = _off(x, y, z, c)[0]
            cost += 1.0 * max(RATHER - gap, 0.0) + 40.0 * max(LEAST - gap, 0.0)
    return cost


@njit(cache=True, fastmath=True)
def _look(pos, yaw, climb, speed, most, whim, last, fish, others, keen, near, off, water, cabins, ahead, turns):
    """(turn as a share of its hardest, the height it makes for): of the turns it could make, the water that it likes best."""
    best, take = 1e18, 0.0
    for share in turns:
        w = share * most
        cost = 1.6 * (share - whim) ** 2 + .8 * (share - last) ** 2 + _shut(pos, yaw, climb, speed, w, cabins)
        for t in ahead:
            if abs(w) < 1e-3:
                x, z = pos[0] + speed * np.sin(yaw) * t, pos[2] - speed * np.cos(yaw) * t
            else:
                x, z = pos[0] + speed / w * (np.cos(yaw) - np.cos(yaw + w * t)), pos[2] + speed / w * (np.sin(yaw) - np.sin(yaw + w * t))
            y = pos[1] + climb * t
            d2, thick = 1e9, 0.0
            for f in fish:
                q = (f[0] - x) ** 2 + (f[1] - y) ** 2 + (f[2] - z) ** 2
                d2 = min(d2, q)
                thick += np.exp(-q / 1.5)
            d = np.sqrt(d2)
            if keen:
                cost += .30 * d - .03 * min(thick, 12.0)
            else:
                cost += .22 * max(d - off, 0.0) + .9 * max(near - d, 0.0)
            # the house's wall, the edge of the water it knows, another shark's way
            cost += 6 * max(z + 1.7, 0.0) + .35 * (max(water[0] - 3 - x, 0.0) + max(x - water[1] - 3, 0.0) + max(water[2] - 3 - z, 0.0))
            for o in others:
                gap = (o[0] + o[3] * t - x) ** 2 + .7 * (o[1] - y) ** 2 + (o[2] + o[4] * t - z) ** 2
                cost += 5.0 * max(1 - gap / 9.0, 0.0)
        if cost < best:
            best, take = cost, share
    return take


class Shark(S.SwimShark):
    ahead = None                              # its look at the way ahead is `_look`: open water, no bed, no set

    def begin(self, rng, band, water, hungry, content, cabins):
        self.cabins, self.touched = cabins, 0
        self.rng, self.band, self.water, self.hungry = rng, band, np.asarray(water, float), hungry
        self.hunger, self.grows, self.rush, self.spends, self.rushes = float(rng.uniform(0, .9)), 1 / rng.uniform(*hungry), 0.0, 0.0, 0
        self.level, self.level_until = rng.uniform(*band), rng.uniform(10, 60)
        self.whim, self.fish, self.others = 0.0, np.zeros((0, 3)), np.zeros((0, 5))
        self.smell, self.near, self.off = 0.0, content[0] * rng.uniform(.8, 1.5), content[1] * rng.uniform(.7, 1.3)

    def think(self, others=()):
        dt = 1 / 60
        if self.count % LOOKS == 0:                                   # how thick the fish are right before its snout, 0..1
            to = self.fish - self.pos
            far = np.linalg.norm(to, axis=1) + 1e-6
            self.smell = min(float((np.exp(-((far - 1.6) / 1.2) ** 2) * (to @ -self.A[:, 2] / far > .85)).sum()) / 8, 1.0) if len(far) else 0.0
        if self.rush:                                                 # it is at it, and that spends it
            self.hunger -= dt * self.spends
            if self.hunger <= 0:
                self.hunger, self.rush, self.grows = 0.0, 0.0, 1 / self.rng.uniform(*self.hungry)
        else:
            self.hunger = min(self.hunger + dt * self.grows * (1 + .5 * self.smell), 1.2)
            if self.hunger > 1 and self.smell > .35:
                self.rush, self.spends = float(self.rng.uniform(*RUSH)), self.hunger / float(self.rng.uniform(*SPENT_S))
                self.rushes += 1
        self.keen = self.hunger > 1 or self.rush > 0
        if self.t > self.level_until:                                 # it likes one depth for a while, then another
            self.level, self.level_until = self.rng.uniform(*self.band), self.t + self.rng.uniform(20, 90)
        if self.count % LOOKS == 0:
            dt = LOOKS / 60
            self.whim += (S.HAND * self.sense - self.whim) * dt / S.WHIM_S + S.WHIM * math.sqrt(2 * dt / S.WHIM_S) * self.rng.standard_normal()
            climb = self.speed * math.sin(self.pitch)
            self.chosen = float(_look(self.pos, float(self.yaw), climb, float(self.speed), float(self.most), S.clip(self.whim, -1, 1), float(self.chosen),
                                      self.fish, self.others, self.keen, self.near, self.off, self.water, self.cabins, AHEAD, TURNS))
        high = self.level
        if self.keen and len(self.fish):                              # it goes for the height of the fish before it
            to = self.fish - self.pos
            w = np.exp(-(to ** 2).sum(1) / 18) * (1 + np.clip(to @ -self.A[:, 2] / 3, -.9, 1))
            if w.sum() > 1e-6:
                high = float(w @ self.fish[:, 1] / w.sum())
        for c in self.cabins:                                         # over or under a cabin it stays on its own side of it
            flat, tall = math.hypot(self.pos[0] - c[0], self.pos[2] - c[2]), c[6] + LEAST
            if flat < 2.2 and abs(self.pos[1] - c[1]) > c[6]:
                high = max(high, c[1] + tall) if self.pos[1] > c[1] else min(high, c[1] - tall)
        self.base = self.k.speed * (self.rush or (1.25 if self.keen else 1.0))
        return self.yaw + self.chosen * self.most / .8, high


    def feel(self):
        """How near its own skin is to a cabin's. Closing on one, it wants to get clear, as from another animal; within S.BUMP the water between them presses, and
        then the two skins themselves (S.Water.step): a force on its body, last and rare."""
        for c in self.cabins:
            if _off(*self.pos, c)[0] > 1.7 + .5 * self.speed:
                continue
            gap, *way = min(_off(*p, c) for p in self.body(HULL))
            closing = max(self.speed * float(self.A[:, 2] @ way), 0.0)      # its tail's way against the way out: how fast it nears it
            if gap < .15 + .9 * closing:
                self.nudge(np.array(way) * min(1.0, closing * 2) * S.CLEAR_FULL)
            if gap < S.BUMP:
                self.bump(way, gap)
                self.touched += gap < 0


class Sharks:
    def __init__(self, n=3, rng=0, surface=2.2, water=(-9, 9, -15, -3.6), depth=(1.0, 5.2), seed=0, hungry=None, content=None, cabins=None):
        """hungry: s from fed to hungry; content: m from the nearest fish between which a shark that is not hungry is content (None: HUNGRY_S, CONTENT).
        cabins: what stands in the water besides the animals (open_ocean_school._off)."""
        cabins = np.zeros((0, 8)) if cabins is None else np.ascontiguousarray(cabins, float).reshape(-1, 8)
        rng = np.random.default_rng(rng)
        mid = np.array([(water[0] + water[1]) / 2, 0, (water[2] + water[3]) / 2])
        self.all = []
        for k in range(n):
            a = 2 * math.pi * (k + rng.random()) / n
            at = mid + [1.1 * (water[1] - mid[0]) * math.sin(a), surface - rng.uniform(*depth), 1.0 * (water[3] - mid[2]) * math.cos(a)]
            at[2] = min(at[2], -3.0)
            s = Shark(at, float(rng.uniform(0, 2 * math.pi)), WHALER, sense=float(rng.choice([-1, 1])))
            s.begin(np.random.default_rng([seed, k, 5]), (surface - depth[1], surface - depth[0]), water, hungry or HUNGRY_S, content or CONTENT, cabins)
            self.all.append(s)
        self.water = S.Water(self.all, {"floor": -1e3, "surface": surface, "room": {"x": (-1e3, 1e3), "z": -1e3}}, seed)
        self.girth = F.KINDS[WHALER].metres * .10

    def step(self, dt, school=None, flow=None):
        """flow: the water's velocity at places (n, 3), or None: still."""
        fish = school.p[::max(school.n // 220, 1)].astype(float) if school is not None else np.zeros((0, 3))
        rows = np.array([[*s.pos, -s.A[0, 2] * s.speed, -s.A[2, 2] * s.speed] for s in self.all])
        for k, s in enumerate(self.all):
            s.fish, s.others = fish, np.delete(rows, k, 0)
            s.feel()
            s.step(dt)
        self.water.flow = flow
        self.water.step(dt)
        self.water.flow = None                                        # a function of this moment: a world that is kept must not hold it

    @property
    def touched(self):
        """Shark times ticks that its skin was against a cabin's."""
        return sum(s.touched for s in self.all)

    def hunters(self):
        return np.array([[*(s.pos + s.A[:, 2] * .12 * s.bl), *-s.A[:, 2], .46 * s.bl, self.girth, s.speed, 1.0] for s in self.all])
