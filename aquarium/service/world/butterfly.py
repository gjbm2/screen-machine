"""Butterflyfish: pairs that live on coral polyps (Chaetodon austriacus), each on its own stretch of reef.

A pair has the branching and table corals that lie nearer to the middle of its ground than to a neighbour's. Each fish of it decides for itself: down to
a coral, a look, a run of nips here and there on it, and on to the next that has been left alone longest, by itself or with its mate. The mate finishes its
mouthful and comes after, or the one ahead waits and looks back. Where two pairs' grounds meet and both are there, they square up: a stare
with the tail up, a turn or two round one another, or a short chase home. Nothing here has a time of its own but an animal's
appetite; the windows are asked once, at the start, where the pairs settle.

Known, with sources, and guessed: aquarium/handover/small-animals.md. Mouths are on the corals' own meshes: scene/coral_mouths.json (tools/coral_mouths.py).
A scene without corals to live by has no butterflyfish.
"""
from __future__ import annotations

import json
import logging
import math
from pathlib import Path

import numpy as np

from aquarium.service.protocol import heading
from aquarium.service.world import brain
from aquarium.service.world.school import ESCAPE, SAFE

MOUTHS = Path(__file__).resolve().parents[2] / "scene" / "coral_mouths.json"
TASTE = {"staghorn": 1.0, "bushy": 1.0, "table": 1.0, "pocillopora": 0.9, "plate": 0.5, "finger": 0.3}    # Acropora, Pocillopora, Stylophora above all
NEAREST_M, FURTHEST_M = 1.1, 4.0            # behind the glass: where a pair's middle may be
PLENTY = 14                                 # corals a pair needs within reach
GROUND_M, APART_M, SHARED_M = 2.0, 1.7, 0.45        # GUESS: how far a ground goes from its middle; middles apart; how far over the border corals are tried
ROVES = 0.22                                # GUESS: how often one goes for a coral well away, and the pair is off together
AGAIN_S = 300.0                             # GUESS: a coral that was picked at is as good as new after this
WITH_M, LOST_M = 0.7, 1.4                   # GUESS: mates this near are together; further apart than this, one goes to the other
BITES = 1, 4.8                              # a run of nips on one spot: at least, and the mean of the rest
NOTICE_M, COOL_S = 1.1, (50.0, 160.0)      # GUESS: neighbours take each other on from here, and then leave it for so long
FREE, TO_CORAL, LOOK, WAIT, JOIN, OUT, MEET = range(7)
log = logging.getLogger("aquarium.world")


class Butterflies:
    def __init__(self, w, scene_dir, seed: int):
        self.w, self.i = w, w.cast.slots("butterflyfish")
        n = w.cast.n
        self.rng = np.random.default_rng([seed, 17])
        self.pair = np.full(n, -1)                          # whose ground; -1: not here
        self.mate, self.doing = np.full(n, -1), np.zeros(n, np.int8)
        self.goal, self.mouth = np.zeros((n, 3)), np.full(n, -1)
        self.follow = np.zeros(n, bool)                     # its mate is off to somewhere: go too
        self.waits, self.apart = np.zeros(n, int), np.zeros(n)       # waits in a row; since when it has been without its mate
        self.middle = np.zeros((0, 3))
        self.menus: list[dict] = []
        self.meetings: list[dict] = []
        self.cool = np.zeros((0, 0))
        self.met: list[tuple] = []                          # (when, what) of the last meetings, for whoever asks
        self._grounds(scene_dir)

    # ------------------------------------------------------------------ at the start
    def _grounds(self, scene_dir) -> None:
        w, c = self.w, self.w.features.c
        groups = np.unique(w.cast.group[self.i])
        if not c.n:
            return
        rng, L = self.rng, 1.05 * float(w.animals.L[self.i].max())
        heads = c.of(*TASTE)
        heads = heads[(c.at[heads, 2] > -FURTHEST_M - GROUND_M) & (c.at[heads, 2] < -0.6)]
        menu = self._menu(scene_dir, heads, L)
        good = np.array([h for h in heads if (menu["head"] == h).sum() >= 3], int)
        self.body = good                                    # what they swim round
        self.at, self.r2 = c.at[good] + c.up[good] * 0.42 * c.H[good, None], np.stack([c.R[good], 0.6 * c.H[good], c.R[good]], 1)
        if len(good) < 4:
            return
        taste = np.array([TASTE[k] for k in c.kind[good]]) * np.minimum(c.R[good], 0.3)
        f = w.features
        z = -c.top[good, 2]
        start = np.flatnonzero(f.seen[good] & (f.side[good] >= 0) & (z > NEAREST_M) & (z < FURTHEST_M))
        near = np.linalg.norm(c.top[good][:, None] - c.top[good], axis=-1)
        worth = ((near[start] < 1.1) * f.seen[good] * taste).sum(1) / (0.6 + z[start]) ** 2 * ((near[start] < GROUND_M).sum(1) >= PLENTY) * rng.uniform(0.85, 1.15, len(start))
        middle, had = [], np.zeros(len(w.windows.sides))
        for _ in groups:
            v = worth * 0.4 ** had[f.side[good[start]]]
            for m in middle:
                off = np.linalg.norm(c.top[good[start]] - m, axis=1)
                v = np.where(off < APART_M, 0.0, v * np.where((off < 2.8) & (len(middle) > 1), 2.0, 1.0))        # the third beside one of the others
            if not len(v) or v.max() <= 0:
                break
            m = int(np.argmax(v))
            middle.append(c.top[good[start[m]]])
            had[f.side[good[start[m]]]] += 1
        self.middle = np.array(middle).reshape(-1, 3)
        for p, m in enumerate(self.middle):
            off = np.linalg.norm(c.top[good] - m, axis=1)
            others = np.array([np.linalg.norm(c.top[good] - q, axis=1) for k, q in enumerate(self.middle) if k != p]).reshape(-1, len(good))
            own = good[(off < GROUND_M) & (off < (others.min(0) if len(others) else np.inf) + SHARED_M)]
            k = np.isin(menu["head"], own)
            mine = {name: a[k] for name, a in menu.items()}
            mine["heads"], mine["of"] = np.unique(mine["head"], return_inverse=True)
            mine["taste"] = np.array([TASTE[x] for x in c.kind[mine["heads"]]])
            mine["eaten"] = np.full(len(mine["heads"]), -np.inf)
            mine["top"] = c.top[mine["heads"]]
            self.menus.append(mine)
            i = np.flatnonzero(w.cast.group == groups[p])
            self.pair[i] = p
            if len(i) == 2:
                self.mate[i] = i[::-1]
        self.cool = np.zeros((len(self.middle),) * 2)
        self.home = {p: w.terrain.to_height((m + [0, 0.25, 0])[None], 0.35, 8)[0] for p, m in enumerate(self.middle)}
        log.info("butterflyfish: %d pairs, corals each %s", len(self.middle), [len(m["heads"]) for m in self.menus])

    def _menu(self, scene_dir, heads, L: float) -> dict:
        """Mouthfuls: the head it is on, where the mouth goes, which way the body lies, and where to stand before it."""
        w, c, rng = self.w, self.w.features.c, self.rng
        put = _placed(scene_dir, c)
        rows = [np.zeros((0, 12))]
        for h in heads:
            p, out = put(h) if put else (None, None)
            if p is None:                                   # no mesh known: a dome
                u = rng.normal(size=(60, 3)); u[:, 1] = np.abs(u[:, 1]) + 0.1
                u /= np.linalg.norm(u, axis=1, keepdims=True)
                p, out = c.at[h] + c.up[h] * 0.42 * c.H[h] + u * [c.R[h], 0.58 * c.H[h], c.R[h]], u
            wall = np.hypot(out[:, 0], out[:, 2])
            face = np.where(wall > 0.25, np.arctan2(-out[:, 0], out[:, 2]), rng.uniform(-math.pi, math.pi, len(p))) + rng.uniform(-0.7, 0.7, len(p))
            tilt = -np.clip(np.arcsin(np.clip(out[:, 1], -1, 1)) * 0.85 + rng.normal(0, 0.12, len(p)), -0.30, 1.05)
            rows.append(np.c_[np.full(len(p), h), p, face, tilt, out, np.zeros((len(p), 3))])
        t = np.concatenate(rows)
        p, face, tilt = t[:, 1:4], t[:, 4], t[:, 5]
        nose = heading(face, tilt)
        at = p - 0.47 * L * nose
        stand = at - 0.65 * L * nose + [0, 0.03, 0]
        far = w.terrain.distance
        ok = (far(p) > 0.004) & (far(at) > 0.23 * L) & (far(at - 0.45 * L * nose) > 0.13 * L) & (far(stand) > 0.36 * L)
        ok &= (stand[:, 2] < -0.32 - 0.6 * L) & (stand[:, 1] < w.terrain.surface_y - 0.5)
        ok &= ~(w.features._lived_in(p, 0.03) | w.features._stung(at, 0.5 * L))
        t[:, 9:12] = stand
        t, at = t[ok], at[ok]
        # the body beside its coral, not in the next one
        middle, r = c.at[heads] + c.up[heads] * 0.42 * c.H[heads, None], np.stack([c.R[heads], 0.6 * c.H[heads], c.R[heads]], 1)
        clear = np.ones(len(t), bool)
        for q in (at, t[:, 9:12]):
            for s in range(0, len(t), 400):
                e = ((q[s:s + 400, None] - middle) / (r + 0.25 * L))
                inside = (e * e).sum(-1) < 1
                inside[t[s:s + 400, 0][:, None] == heads] = False
                clear[s:s + 400] &= ~inside.any(1)
        t = t[clear]
        t = t[rng.permutation(len(t))]
        keep = np.zeros(len(t), bool)
        for h in np.unique(t[:, 0]):
            k, got = np.flatnonzero(t[:, 0] == h), []
            for m in k:
                if len(got) < 16 and all(np.linalg.norm(t[m, 1:4] - t[g, 1:4]) > 0.035 for g in got):
                    got.append(m)
            keep[got] = True
        t = t[keep]
        return dict(head=t[:, 0].astype(int), mouth=t[:, 1:4], face=t[:, 4], tilt=t[:, 5], stand=t[:, 9:12],
                    body=t[:, 1:4] - 0.47 * self.w.animals.L[self.i].max() * heading(t[:, 4], t[:, 5]))      # its middle, while it eats there

    def settle(self, i: np.ndarray) -> np.ndarray | None:
        """Where the fish of one group begin; None: there is no ground for them, and they are not there."""
        p = self.pair[i[0]]
        if p < 0:
            return None
        turn = self.rng.uniform(0, math.pi)
        apart = (np.arange(len(i)) - 0.5 * (len(i) - 1))[:, None] * [0.34 * math.cos(turn), 0.05, 0.34 * math.sin(turn)]
        return self.w.terrain.to_height(self.home[p] + apart, 0.3, 6)

    # ------------------------------------------------------------------ small helps
    def _nobody(self, i: int, a_: np.ndarray, b_: np.ndarray, pace: float) -> bool:
        """Whether the straight way from a_ to b_ keeps clear of those near by: who holds still, and of its own kind who swims."""
        a, w = self.w.animals, self.w
        k = w.near[i, :8]
        k = k[(w.near_d[i, :8] < 1.5) & ~a.go[k]]
        way = b_ - a_
        far = float(way @ way) + 1e-9
        if len(k):
            t = np.clip((a.base[k] - a_) @ way / far, 0, 1)
            off = np.linalg.norm(a.base[k] - a_ - t[:, None] * way, axis=1)
            if ((off < 0.24 * a.L[i] + 0.47 * a.L[k]) & (t >= 0.02)).any():
                return False
        k = self.i[a.active[self.i] & a.go[self.i] & (self.i != i)]
        if len(k):
            far = math.sqrt(far)
            t = np.linspace(0.1, 1.0, 10)[:, None] * far / pace             # where each of us will be
            theirs = self.goal[k] - a.base[k]
            gone = np.minimum(1.0, a.pace[k] * t / (np.linalg.norm(theirs, axis=1) + 1e-6))
            off = a_ + (t * pace / far)[..., None] * way - a.base[k] - gone[..., None] * theirs
            if (np.linalg.norm(off, axis=2) < 0.95 * a.L[i]).any():
                return False
        return True

    def _taken(self, i: int, menu: dict, m: int) -> bool:
        """Whether one of its own kind is at that mouthful, or going to one where the two would touch."""
        a, L = self.w.animals, self.w.animals.L[i]
        for j in self.i:
            if j == i or not a.active[j]:
                continue
            n, other = self.mouth[j], self.menus[self.pair[j]]
            spots = [a.base[j]] if n < 0 else [other["body"][n], other["stand"][n]]
            for at in spots:
                if np.linalg.norm(menu["body"][m] - at) < 1.1 * L or np.linalg.norm(menu["stand"][m] - at) < 1.0 * L:
                    return True
        return False

    def _free(self, a: np.ndarray, b: np.ndarray, but: int = -1) -> bool:
        """No branches on the straight way from a to b, except those of coral ``but``; ways that begin or end among some do."""
        q = a + (b - a) * np.linspace(0.15, 0.85, 7)[:, None]
        e = (q[:, None] - self.at) / self.r2
        hit = ((e * e).sum(-1) < 0.95).any(0)
        return not hit[self.body != but].any()

    def _swim(self, i: int, to: np.ndarray, pace: float, doing: int, but: int = -1) -> bool:
        w, b, a = self.w, self.w.brain, self.w.animals
        here, room = a.base[i].copy(), 0.32 * a.L[i]
        for up in (None, 0.2, 0.4, 0.75):
            if up is None:
                if not (w.terrain.clear(here, to[None], room)[0] and self._free(here, to, but) and self._nobody(i, here, to, pace)):
                    continue
                b._go(i, to.copy(), pace, brain.MOVE)
            else:
                over = 0.55 * here + 0.45 * to
                over[1] = max(here[1], to[1]) + up
                if not (over[1] < w.terrain.surface_y - 0.5 and w.terrain.clear(here, over[None], room)[0] and w.terrain.clear(over, to[None], room)[0]
                        and self._free(here, over) and self._free(over, to, but) and self._nobody(i, over, to, pace)):
                    continue
                b._go(i, over, pace, brain.MOVE)
                b.then[i], b.has_then[i] = to, True
            a.keep[i] = False
            self.goal[i], self.doing[i] = to, doing
            return True
        return False

    def _still(self, i: int, secs: float, face: float, doing: int, tilt: float = 0.0) -> None:
        """On the spot, looking at something."""
        a = self.w.animals
        self.w.brain._hold(i, a.base[i].copy(), secs, face, brain.HOLD, tilt)
        a.keep[i] = True
        self.goal[i], self.doing[i] = a.aim[i], doing

    def _towards(self, i: int, p) -> float:
        d = p - self.w.animals.base[i]
        return math.atan2(d[0], -d[2])

    def _company(self, i: int) -> int:
        """Its mate, if that one is up and about."""
        j, b = self.mate[i], self.w.brain
        return j if j >= 0 and self.w.animals.active[j] and not self.w.night.dark[j] and b.mode[j] not in (brain.DIVE, brain.HIDE, brain.SLEEP) else -1

    # ------------------------------------------------------------------ one animal's next thing (brain.decide)
    def decide(self, i: int, s: dict) -> None:
        w, b, a, rng = self.w, self.w.brain, self.w.animals, self.rng
        mode, L, doing, menu = b.mode[i], a.L[i], self.doing[i], self.menus[self.pair[i]]
        if doing == MEET:                                   # step() has it
            b.until[i] = w.t + 0.5
            return
        if mode == brain.DIVE:
            self.doing[i], self.mouth[i] = FREE, -1
            return b._hold(i, a.base[i].copy(), min(25.0, rng.lognormal(math.log(6), 0.6)), a.yaw[i], brain.HIDE)
        if mode == brain.HIDE:
            if w.school.close[i] < SAFE:
                b.until[i] = w.t + rng.uniform(1.0, 3.0)
                return
            self._still(i, rng.uniform(0.8, 3.0), a.yaw[i] + rng.normal(0, 0.8), LOOK)
            return
        if np.abs(a.aim[i] - self.goal[i]).max() > 0.02 and mode != brain.FEED:     # somebody else has sent it on: a damsel, the cleaner, the night
            if self.mouth[i] >= 0:
                menu["eaten"][menu["of"][self.mouth[i]]] = w.t
            doing = self.doing[i] = FREE
            self.mouth[i] = -1
        m = self.mouth[i]
        if m >= 0 and mode == brain.TO_FEED:                # there: mouth on it
            b._hold(i, b.then[i], rng.uniform(0.3, 0.7), menu["face"][m], brain.FEED, menu["tilt"][m], reach=1.0)
            self.goal[i] = b.then[i]
            return
        if m >= 0 and mode == brain.FEED:
            return self._nip(i, m, menu, s)
        if m >= 0 and doing in (TO_CORAL, LOOK) and np.linalg.norm(a.base[i] - menu["stand"][m]) < 0.6 * L + 0.05:
            if doing == TO_CORAL and rng.random() < 0.6:    # it looks the polyps over first (Tricas: search, inspect, bite)
                return self._still(i, rng.uniform(0.5, 1.9), menu["face"][m] + rng.normal(0, 0.10), LOOK, 0.6 * menu["tilt"][m])
            at = menu["mouth"][m] - 0.47 * L * heading(np.array(menu["face"][m]), np.array(menu["tilt"][m]))
            if w.terrain.clear(a.base[i], at[None], 0.15 * L)[0] and self._nobody(i, a.base[i], at, L):
                b._go(i, at, rng.uniform(0.8, 1.2) * L, brain.TO_FEED)
                a.face[i], a.tilt[i] = menu["face"][m], menu["tilt"][m]
                b.then[i], self.goal[i], b.bites[i] = at, at, BITES[0] + rng.poisson(BITES[1])
                return
        self.mouth[i] = -1
        self._next(i, s, doing)

    def _nip(self, i, m, menu, s) -> None:
        """A nip, a little back, the next beside it."""
        b, a, rng, L = self.w.brain, self.w.animals, self.rng, self.w.animals.L[i]
        b.bites[i] -= 1
        if b.bites[i] > 0:
            nose = heading(np.array(menu["face"][m]), np.array(menu["tilt"][m]))
            off = b.bites[i] % 2                            # back, and in again a finger's breadth away
            aside = rng.normal(0, 0.05, 3) * L * (1 - off)
            if rng.random() < 0.3 and not off:
                a.flick(i, rng.choice([-1.0, 1.0]))
            face = menu["face"][m] + rng.normal(0, 0.09)
            b._hold(i, b.then[i] - (0.03 + rng.uniform(0.09, 0.22) * off) * L * nose + aside, rng.uniform(0.35, 0.95), face, brain.FEED,
                    menu["tilt"][m] + rng.normal(0, 0.05), reach=1.0)
            return
        h = menu["of"][m]
        menu["eaten"][h] = self.w.t
        self.mouth[i] = -1
        j = self._company(i)
        gone = j >= 0 and np.linalg.norm(a.base[i] - a.base[j]) > LOST_M
        if not gone and rng.random() < 0.55 * min(1.0, self.w.features.c.R[menu["heads"][h]] / 0.15):     # another spot on the same coral
            k = np.flatnonzero(menu["of"] == h)
            d = np.linalg.norm(menu["mouth"][k] - menu["mouth"][m], axis=1)
            k = k[(d > 0.03) & (d < 0.30)]
            if len(k) and self._feed_at(i, rng.permutation(k)[:4], s, rng.uniform(0.7, 1.0)):
                return
        self._next(i, s, FREE)

    def _next(self, i, s, doing) -> None:
        """Where to now: on to another coral, or to its mate, or a wait for it."""
        w, a, rng, L = self.w, self.w.animals, self.rng, self.w.animals.L[i]
        j, cruise, menu = self._company(i), s["cruise"] * L, self.menus[self.pair[i]]
        if j >= 0:
            far = float(np.linalg.norm(a.base[i] - a.base[j]))
            going, self.follow[i] = self.follow[i], False
            if going and self._join(i, j, max(far, 0.4), cruise):
                return
            if far < WITH_M:
                if doing == JOIN and w.t - self.apart[i] > 15 and rng.random() < 0.6:      # they have been apart: the tail goes up for a moment
                    self.apart[i] = self.apart[j] = w.t
                    return self._still(i, rng.uniform(0.9, 1.8), a.yaw[i] + rng.normal(0, 0.3), WAIT, -rng.uniform(0.30, 0.55))
                self.apart[i], self.waits[i] = w.t, 0
            elif far > LOST_M or rng.random() < 0.45:
                coming = self.doing[j] == JOIN or (self.mouth[j] < 0 and np.linalg.norm(a.aim[j] - a.base[i]) < far - 0.2)
                if self.waits[i] < (3 if coming else 1 + (far < LOST_M)) and doing != JOIN:
                    self.waits[i] += 1                      # it waits, and looks back
                    return self._still(i, rng.uniform(1.2, 3.4), self._towards(i, a.base[j]) + rng.normal(0, 0.25), WAIT)
                if self._join(i, j, far, cruise):
                    self.waits[i] = 0
                    return
        fresh = np.clip((w.t - menu["eaten"]) / AGAIN_S, 0.02, 1.0)
        d = np.linalg.norm(menu["top"] - a.base[i], axis=1)
        roves = rng.random() < ROVES and (j < 0 or np.linalg.norm(a.base[i] - a.base[j]) < WITH_M)
        worth = menu["taste"] * fresh / (0.35 + (np.abs(d - 1.4) if roves else d)) * rng.uniform(0.4, 1.6, len(d))
        if j >= 0 and not roves:
            worth *= np.exp(-np.linalg.norm(menu["top"] - a.base[j], axis=1) / 1.3)
        for h in np.argsort(-worth)[:4]:
            k = np.flatnonzero(menu["of"] == h)
            k = k[np.argsort(np.linalg.norm(menu["stand"][k] - a.base[i], axis=1) + rng.uniform(0, 0.25, len(k)))][:3]
            if self._feed_at(i, k, s, rng.uniform(0.75, 1.15)):
                self._tell(i, j, roves)
                return
        # shut in: a little way up and out, and look again
        for _ in range(6):
            to = a.base[i] + np.array([rng.normal(0, 0.25), rng.uniform(0.05, 0.35), rng.normal(0, 0.25)])
            if to[2] < a.z_most[i] - 0.05 and self._swim(i, w.brain._inside(i, to), cruise, OUT):
                return
        if rng.random() < 0.3 and w.brain._way(i, self.home[self.pair[i]], cruise, brain.MOVE):
            self.goal[i], self.doing[i] = (w.brain.then[i] if w.brain.has_then[i] else a.aim[i]), OUT
            return
        self._still(i, rng.uniform(0.6, 1.6), a.yaw[i] + rng.uniform(-1.2, 1.2), OUT)

    def _feed_at(self, i, k, s, pace) -> bool:
        """To the first of the mouthfuls k that has a clear way and nobody of its own at it."""
        a, menu, L = self.w.animals, self.menus[self.pair[i]], self.w.animals.L[i]
        for m in k:
            if self._taken(i, menu, m):
                continue
            if self._swim(i, menu["stand"][m], s["cruise"] * L * pace, TO_CORAL, menu["head"][m]):
                self.mouth[i] = m
                return True
        return False

    def _tell(self, i, j, far: bool = False) -> None:
        """It leaves; its mate has seen that, and comes when it has finished what it is at."""
        if j < 0 or self.doing[j] == MEET or np.linalg.norm(self.goal[i] - self.w.animals.base[j]) < WITH_M:
            return
        b, w = self.w.brain, self.w
        if b.mode[j] == brain.FEED:
            b.bites[j] = min(b.bites[j], 1 if far else 1 + self.rng.integers(3))
        elif self.doing[j] in (WAIT, LOOK) and b.mode[j] == brain.HOLD:
            b.until[j] = min(b.until[j], w.t + self.rng.uniform(0.3, 1.4))
        if far:                                             # and this time it comes along
            self.follow[j] = True

    def _join(self, i, j, far, cruise) -> bool:
        """After its mate, faster than it ever goes alone, to a place beside it."""
        a, rng, L = self.w.animals, self.rng, self.w.animals.L[i]
        ahead = self.goal[j] if self.doing[j] in (TO_CORAL, JOIN) else a.base[j]
        for _ in range(5):
            turn = rng.uniform(0, 2 * math.pi)
            to = ahead + np.array([math.cos(turn), rng.uniform(0.0, 0.6), math.sin(turn)]) * rng.uniform(1.6, 2.8) * L
            to = self.w.brain._inside(i, self.w.terrain.to_height(to[None], max(0.4 * L, float(self.w.terrain.distance(to))), 3)[0])
            if self._swim(i, to, cruise * min(1.9, 1.15 + 0.45 * far), JOIN):
                return True
        return False

    # ------------------------------------------------------------------ two pairs
    def step(self) -> None:
        """Every third tick. Nothing to do as a rule: a look twice a second whether neighbours have come face to face."""
        w = self.w
        for m in self.meetings:
            self._meet(m)
        if any(m["over"] for m in self.meetings):
            self.meetings = [m for m in self.meetings if not m["over"]]
        if w.tick % 30 != 3 or len(self.menus) < 2:
            return
        a, b, i = w.animals, w.brain, self.i
        d = np.linalg.norm(a.base[i][:, None] - a.base[i], axis=-1)
        for m, n in np.argwhere((d < NOTICE_M) & (self.pair[i][:, None] < self.pair[i])):
            p, q = i[m], i[n]
            P, Q = self.pair[p], self.pair[q]
            if P < 0 or self.cool[P, Q] > w.t or not (self._calm(p) and self._calm(q)) or not w.terrain.clear(a.base[p], a.base[q][None], 0.03)[0]:
                continue
            middle = 0.5 * (a.base[p] + a.base[q])
            side = np.linalg.norm(middle - self.middle[P]) - np.linalg.norm(middle - self.middle[Q])       # under 0: on P's ground
            owner, guest = (p, q) if side < 0 else (q, p)
            self.cool[P, Q] = np.inf
            meeting = dict(owner=owner, guest=guest, pairs=(P, Q), act="stare", since=w.t, over=False, middle=middle, deep=abs(side),
                           way=float(self.rng.choice([-1, 1])), long=self.rng.uniform(0.9, 2.4), turned=0.0)
            for k, other in ((owner, guest), (guest, owner)):
                b.has_then[k], self.mouth[k] = False, -1
                near = d[m, n] < 0.45
                self._still(k, 30.0, self._towards(k, a.base[other]) + (0.0 if near else 0.15), MEET, -self.rng.uniform(0.15, 0.55) * near)
            self.meetings.append(meeting)
            return

    def _calm(self, i) -> bool:
        w, b, a = self.w, self.w.brain, self.w.animals
        return bool(a.active[i] and not w.night.dark[i] and not b.alarm[i] and a.state[i] < ESCAPE and i != b.client and self.doing[i] != MEET
                    and b.mode[i] in (brain.HOLD, brain.MOVE, brain.FEED, brain.TO_FEED) and np.isinf(b.guest_until[i]) and w.school.close[i] > SAFE)

    def _meet(self, m) -> None:
        w, a, b, rng = self.w, self.w.animals, self.w.brain, self.rng
        two = m["owner"], m["guest"]
        for k in two:
            if self.doing[k] != MEET or a.state[k] == ESCAPE or b.mode[k] in (brain.DIVE, brain.HIDE) or w.night.dark[k]:
                return self._part(m)                        # something worse has come, or it is time for bed
        p, q = two
        t = w.t - m["since"]
        if m["act"] == "stare" and t > m["long"]:
            room = self._ring(m)
            if room and (m["deep"] < 0.5 or rng.random() < 0.3):
                m.update(act="circle", since=w.t, long=rng.uniform(1.0, 2.2) * 2 * math.pi)
                for k in two:
                    a.go[k], a.keep[k], a.steered[k], a.roam[k] = False, False, True, 0.0
                    a.social_turn[k] = a.social_pitch[k] = 0.0
                    a.social_pace[k], b.until[k] = 1.0, np.inf
                m["was"] = [self._bearing(k, m) for k in two]
            else:
                self._chase(m)
        elif m["act"] == "circle":
            c, R = m["middle"], 1.25 * 0.5 * (a.L[p] + a.L[q])
            now = [self._bearing(k, m) for k in two]
            m["turned"] += 0.5 * sum(abs(_wrap(x - y)) for x, y in zip(now, m["was"]))
            m["was"] = now
            behind = _wrap((now[1] - now[0]) * m["way"] - math.pi)              # how much the second is ahead of its place opposite the first
            for k, lead in ((p, -behind), (q, behind)):
                off = a.base[k] - c
                r = math.hypot(off[0], off[2])
                tangent = self._bearing(k, m) + m["way"] * (math.pi / 2 + np.clip(1.2 * (r - R) / R, -1.0, 1.1))
                pace = 1.7 * a.L[k] * (1 - 0.30 * np.clip(lead, -1, 1))
                a.rate_goal[k] = np.clip(m["way"] * pace / R + 3.0 * _wrap(tangent - a.yaw[k]), -a.turn[k], a.turn[k])
                a.pace[k], a.pitch_goal[k] = pace, np.clip(1.6 * (c[1] - a.base[k][1]), -0.35, 0.35) - 0.12
            if m["turned"] > m["long"] or t > 14:
                for k in two:
                    self._loose(k)
                self._chase(m) if rng.random() < 0.5 else self._part(m)
        elif m["act"] == "chase":
            gone = a.base[q] - a.base[p]
            far = float(np.linalg.norm(gone))
            over = np.linalg.norm(a.base[q] - self.middle[self.pair[p]]) - np.linalg.norm(a.base[q] - self.middle[self.pair[q]])
            if t > m["long"] or far > 1.1 or (over > 0.5 and t > 0.8):
                return self._part(m)
            to = a.base[q] - gone / (far + 1e-6) * 0.6 * a.L[p]
            if w.terrain.distance(to) > 0.3 * a.L[p]:
                a.aim[p] = self.goal[p] = to                # the next kick goes there
            b.until[p] = w.t + 0.5

    def _bearing(self, k, m) -> float:
        off = self.w.animals.base[k] - m["middle"]
        return math.atan2(off[0], -off[2])

    def _ring(self, m) -> bool:
        """Whether there is room to go round one another here; a little higher, if that is what it takes."""
        w, a = self.w, self.w.animals
        c = w.terrain.to_height(m["middle"][None], max(0.38, float(w.terrain.distance(m["middle"]))), 4)[0]
        turn = np.arange(8) * math.pi / 4
        ring = c + 0.22 * np.stack([np.sin(turn), 0 * turn, np.cos(turn)], -1)
        e = (ring[:, None] - self.at) / (self.r2 + 0.02)
        far = np.linalg.norm(a.base[[m["owner"], m["guest"]]] - c, axis=1).max()
        if w.terrain.distance(ring).min() < 0.10 or ring[:, 2].max() > a.z_most[m["owner"]] or ((e * e).sum(-1) < 1).any() or far > 0.7:
            return False
        m["middle"] = c
        return True

    def _chase(self, m) -> None:
        """The guest makes off to its own ground, the owner after it for a metre or so."""
        a, rng, (p, q) = self.w.animals, self.rng, (m["owner"], m["guest"])
        menu = self.menus[self.pair[q]]
        away = a.base[q] - a.base[p]
        home = self.home[self.pair[q]] - a.base[q]
        way = _unit(_unit(away) + 1.2 * _unit(home))
        d = menu["stand"] - a.base[q]
        far = np.linalg.norm(d, axis=1)
        k = np.flatnonzero((far > 0.6) & (far < 1.9))
        for g in k[np.argsort(-(d[k] @ way) / far[k] + rng.uniform(0, 0.3, len(k)))][:8]:
            if self._swim(q, menu["stand"][g] + [0, 0.05, 0], 4.0 * a.L[q], MEET):
                break
        else:
            return self._part(m)
        a.dive[q] = False
        self.w.brain.until[q] = max(self.w.brain.until[q], self.w.t + 1.0)
        if self._swim(p, a.base[q] - _unit(away) * 0.6 * a.L[p], 3.6 * a.L[p], MEET):
            self.w.brain.has_then[p] = False
            m.update(act="chase", since=self.w.t, long=rng.uniform(1.3, 2.8), chased=True)
        else:
            self._part(m)

    def _loose(self, k) -> None:
        a = self.w.animals
        a.steered[k], a.rate_goal[k], a.pitch_goal[k] = False, 0.0, 0.0

    def _part(self, m) -> None:
        w, a, b, rng = self.w, self.w.animals, self.w.brain, self.rng
        m["over"] = True
        P, Q = m["pairs"]
        self.cool[P, Q] = w.t + rng.uniform(*COOL_S)
        self.met = self.met[-49:] + [(round(w.t, 1), "chase" if m.get("chased") else "circle" if m["turned"] > 1 else "stare")]
        for k in (m["owner"], m["guest"]):
            was, self.doing[k] = a.steered[k], FREE
            self._loose(k)
            self.mouth[k] = -1
            if was and a.state[k] == ESCAPE:                # frightened in the middle of it: now it hides like anybody
                b.frightened(np.array([k]), w.school.away[[k]], np.array([True]))
            elif b.mode[k] not in (brain.DIVE, brain.HIDE) and not b.alarm[k]:
                if not a.go[k]:                             # a look after the other before it goes back to its corals
                    b._hold(k, a.base[k].copy(), rng.uniform(0.3, 1.2), a.yaw[k], brain.HOLD)
                b.until[k] = min(b.until[k], w.t + rng.uniform(0.3, 1.2))
                self.goal[k] = b.then[k] if b.has_then[k] else a.aim[k]


def _wrap(x: float) -> float:
    return (x + math.pi) % (2 * math.pi) - math.pi


def _unit(v):
    return v / (np.linalg.norm(v) + 1e-9)


def _placed(scene_dir, c):
    """h -> (points on coral h's own mesh, the way out of it), in the world; None for one whose mesh is not in the table."""
    try:
        table = {k: np.array(v, float) for k, v in json.loads(MOUTHS.read_text()).items()}
        objects = [o for o in json.loads((Path(scene_dir) / "reef.json").read_text())["objects"]
                   if o.get("role") == "coral" and all(k in o for k in ("at", "up", "radius", "height"))]
    except (OSError, KeyError, TypeError, ValueError):
        return None
    where = {tuple(np.round(o["at"], 4)): o for o in objects}

    def put(h):
        o = where.get(tuple(np.round(c.at[h], 4)))
        m = table.get(o.get("asset")) if o else None
        if m is None or "unreal" not in o:
            return None, None
        turn = _rotation(o["unreal"]["rotator_deg"])
        return m[:, :3] @ turn.T * o["unreal"]["scale"] + o["at"], m[:, 3:] @ turn.T
    return put


def _rotation(deg: dict) -> np.ndarray:
    """An Unreal rotator, as it turns a mesh in the world's own axes (x right, y up, z towards us)."""
    r, p, y = (math.radians(deg[k]) for k in ("roll", "pitch", "yaw"))
    sr, cr, sp, cp, sy, cy = math.sin(r), math.cos(r), math.sin(p), math.cos(p), math.sin(y), math.cos(y)
    unreal = np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
                       [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T
    axes = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], float)
    return axes.T @ unreal @ axes
