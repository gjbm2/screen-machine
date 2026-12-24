"""The corals as places: which animal lives in, feeds on or rests under which colony.

``reef.json`` gives every coral its foot (``at``), the way it grows (``up``), ``radius`` and ``height``. At the start each group that
lives by corals is given its own; after that this module only answers when the brain asks for one animal whose time is up. A scene
without those numbers has no colonies: every call here then says "nothing", and the animals live as they do without it.

- Owners (dascyllus, chromis): a cloud over one branching head, or a few; a fright sends all of them in among its branches, each to a
  place of its own, and they come out one at a time.
- Grazers (parrotfish): from boulder to boulder, head down for a run of bites on each; now and then a wrasse trails one.
- Lodgers (snapper, sweetlips, grouper): under the edge of a table coral; the grouper comes out for a look.
- Lookers (angelfish, bannerfish): round one coral, behind it and out again, stopping to look in; the angelfish picks at it.
- A dascyllus rushes at a grazer that comes to its coral. The cleaner's station is on a big coral in view. Nobody swims into an anemone.

What is known and what is a guess, with the sources: aquarium/handover/reef-life.md.
"""
from __future__ import annotations

import json
import logging
import math
from pathlib import Path

import numpy as np

from aquarium.service.protocol import heading
from aquarium.service.world import brain

BRANCHING, BOULDERS = ("staghorn", "bushy", "pocillopora", "finger"), ("massive", "brain", "encrusting")
OWNERS, GRAZERS, UNDER = ("dascyllus", "chromis"), ("parrotfish",), ("grouper", "snapper", "sweetlips")
LOOKERS = {"angelfish": ("sponge", "softtree", "leather", "fan", "massive", "goniopora"),       # it eats sponges and soft things
           "bannerfish": ("massive", "finger", "staghorn", "fan", "table", "fire")}
PECKED = "sponge", "softtree", "leather", "massive", "goniopora"
INTRUDERS = "parrotfish", "surgeonfish", "wrasse", "angelfish", "bannerfish", "butterflyfish"
FREE, OWNER, GRAZER, LODGER, SHOAL, LOOKER = range(6)
RUSH_S = (240.0, 600.0)                     # GUESS: a colony rushes at somebody no more often than this
AT_EASE = brain.HOLD, brain.ROAM
SPARE = 2                                   # places more than fish, always: the brain moves them about among the free ones
ROOM_M = {"dascyllus": 0.4, "chromis": 0.7}       # how far from the edge of the picture they get a coral, if that window has such
HEADS = {"dascyllus": 1, "chromis": 4}      # how many heads a group has at most
NEAREST_M, FURTHEST_M = 1.1, 6.0            # from the glass: an animal further off is too small to be seen with its coral
FIRST_OUT_S, ALL_OUT_S = (14.0, 26.0), (45.0, 100.0)        # after the danger has gone: until the first shows, and from first to last
AGAIN_S = 600.0                             # the grouper frightens the same colony no more often than this
WARY = 0.5, 1.3                             # GUESS: how near its corals a passing hunter may come, in reaction distances: each colony its own, new after each pass
CRUISING, CHARGE_M_S = 0.4, 1.2             # a colony's reaction distance to a hunter that only cruises by: damselfish did not start at all from a
                                            # predator's cruising speed, only from its attack (reef-life.md)
log = logging.getLogger("aquarium.world")


class Colonies:
    """One row per coral big enough to be somebody's place."""

    def __init__(self, objects: list[dict], least: float = 0.09):
        c = [o for o in objects if o.get("role") == "coral" and all(k in o for k in ("at", "up", "radius", "height")) and o["radius"] >= least]
        self.n = len(c)
        self.kind = np.array([o["kind"] for o in c], dtype=object)
        self.at, self.up = (np.array([o[k] for o in c], float).reshape(-1, 3) for k in ("at", "up"))
        self.R, self.H = (np.array([o[k] for o in c], float) for k in ("radius", "height"))
        self.top = self.at + self.up * self.H[:, None]

    @classmethod
    def load(cls, scene_dir) -> "Colonies":
        try:
            objects = json.loads((Path(scene_dir) / "reef.json").read_text())["objects"]
        except (OSError, KeyError, TypeError, ValueError):
            objects = []
        return cls(objects)

    def of(self, *kinds: str) -> np.ndarray:
        return np.flatnonzero(np.isin(self.kind, kinds)) if self.n else np.zeros(0, int)


class Features:
    def __init__(self, w, colonies: Colonies, seed: int):
        self.w, self.c = w, colonies
        self.rng = np.random.default_rng([seed, 11])        # its own, so that a reef without colonies is the same reef as before
        n = w.cast.n
        self.role = np.zeros(n, np.int8)
        self.nooks: dict[int, np.ndarray] = {}              # a cloud's hiding places among the branches, one for each of its places
        self.head_of: dict[int, np.ndarray] = {}            # and the colony that each belongs to
        self.middles: dict[int, np.ndarray] = {}            # the middle of the cloud over that colony
        self.out: dict[int, tuple] = {}                     # a cloud in hiding: (when it went in, when the first is out, over how long)
        self.visit = np.zeros(n, bool)                      # gone in among the branches of its own accord
        self.meals: dict[int, dict] = {}                    # a grazing group's mouthfuls
        self.beats: list[np.ndarray] = []
        self.eating = np.full(n, -1)                        # the mouthful each is at, or on its way to
        self.been = np.full((n, 3), -1)                     # the last colonies it fed on
        self.trail, self.trail_until = np.full(n, -1), np.zeros(n)
        self.dens: dict[int, np.ndarray | None] = {}        # where each group under a roof begins
        self.beds: dict[int, np.ndarray] = {}               # places under a table, and the look-outs before it
        self.bed, self.looks = np.full(n, -1), {}
        self.outside = np.zeros(n, int)                     # looks still to take before it goes back under
        self.leaves = np.zeros(n)                           # when it next comes out
        self.scared = np.full(max(self.c.n, 1), -np.inf)
        self.react, self.much = w.school.react.copy(), 1.0
        self.wary: dict[int, float] = {}
        self.used: list[np.ndarray] = []                    # the heads that have been given away
        self.lodged, self.lodged_in = np.zeros((0, 3)), []  # places under roofs that are taken, and the window of each group there
        self.tours: dict[int, tuple] = {}                   # a looking group's corals, and the ways round them
        self.tour = np.full((n, 4), -1)                     # which coral, where on the way round, which way, how far still to go
        self.toured = np.full((n, 2), -1)
        self.calm_until = np.full(max(self.c.n, 1), -np.inf)        # a colony that has just rushed at somebody lets the next one be
        self.intruder = np.isin(w.cast.sp, [w.cast.by_name[s]["id"] for s in INTRUDERS])
        self.at_home = np.isin(w.cast.sp, [w.cast.by_name["clownfish"]["id"]])     # in an anemone
        self.wrasses = w.cast.slots("wrasse")
        if not self.c.n:
            return
        d = w.terrain.distance(self.c.top + [0, 0.22, 0])
        z = -self.c.top[:, 2]
        near = (z > NEAREST_M) & (z < FURTHEST_M)
        self.open = near & (d > 0.12)
        self.seen = np.zeros(self.c.n, bool)
        k = np.flatnonzero(self.open)
        self.seen[k] = w.windows.shows(self.c.top[k] + [0, 0.12, 0], w.terrain)
        self.side = np.full(self.c.n, -1)                   # the window it is seen in, well inside the frame
        self.inside = np.full(self.c.n, -np.inf)            # and how far from the edge of the picture
        for m, (e, planes) in enumerate(w.windows.sides):
            d = ((self.c.top - e) @ planes.T).min(1)
            self.side[(d > 0.12) & self.seen & (self.side < 0)] = m
            self.inside = np.maximum(self.inside, d)
        eyes = np.array([e for e, _ in w.windows.sides])
        self.far = np.linalg.norm(self.c.top[:, None] - eyes, axis=-1).min(1)

    # ------------------------------------------------------------------ who lives where (brain._settle)
    def settle(self, s: dict, g: int, i: np.ndarray) -> np.ndarray | None:
        """The group's places by corals of its own: fills in the brain's tables and gives back where each begins. None: it has none."""
        w = self.w
        if not self.c.n:
            return None
        if s["name"] in OWNERS:
            return self._own(s, g, i)
        if s["name"] in UNDER:
            if not self.dens:                               # the grouper, of which there is one, has the first choice
                for name in UNDER:
                    for q in np.unique(w.cast.group[w.cast.slots(name)]):
                        self.dens[q] = self._lodge(w.cast.by_name[name], q, w.brain.groups[q])
            return self.dens[g]
        if s["name"] in GRAZERS:
            return self._beat(s, i)
        if s["controller"] == "cleaner":
            return self._station(i)
        return None

    def _station(self, i) -> np.ndarray | None:
        """The cleaner's place: beside the top of a big coral that is easy to know again, with room before it for her clients."""
        w, c, rng = self.w, self.c, self.rng
        k = c.of("massive", "brain", "finger", "fire")
        k = k[self.open[k] & (self.side[k] >= 0) & (c.R[k] > 0.22) & (c.top[k, 2] < -1.5)]
        out = unit(self._to_eye(c.top[k]) * [1, 0, 1]) if len(k) else 0
        at = c.top[k] + out * (0.6 * c.R[k])[:, None] + [0, 0.08, 0]
        ok = w.terrain.distance(at + out * 0.3 + [0, 0.1, 0]) > 0.3 if len(k) else k
        k, at = k[ok], at[ok]
        ok = [all(np.linalg.norm(c.top[m] - c.top[u], axis=1).min() > 0.6 for u in self.used) for m in k]
        k, at = k[ok], at[ok]
        if not len(k):
            return None
        m = np.argmax(np.minimum(c.R[k], 0.5) / self.far[k] * rng.uniform(0.8, 1.2, len(k)))
        self.used.append(k[m:m + 1])
        return w.terrain.to_height(at[m] + rng.normal(0, 0.05, (len(i), 3)), 0.09, 5)

    def _stung(self, p: np.ndarray, room) -> np.ndarray:
        """Which of p are in an anemone's tentacles, or within ``room`` metres of them: the clownfish's place, nobody else's."""
        an = getattr(self.w, "anemones", None)
        if an is None or not an.n or not len(p):
            return np.zeros(len(p), bool)
        off = np.linalg.norm(p[:, None] - an.foot - an.up * 0.8 * an.R[:, None], axis=-1)
        return (off < 1.25 * an.R + np.reshape(room, (-1, 1))).any(1)

    def _lived_in(self, p: np.ndarray, room) -> np.ndarray:
        """Which of p are in an anemone, or in somebody's hole or tube (settled.py), or within ``room`` metres of it."""
        out, spots = self._stung(p, room), getattr(self.w, "spots", None)
        if spots is None or not len(spots) or not len(p):
            return out
        return out | (np.linalg.norm(p[:, None] - spots[:, :3], axis=-1) < spots[:, 3] + np.reshape(room, (-1, 1))).any(1)

    def _share(self, k: np.ndarray, worth: np.ndarray) -> np.ndarray:
        """k from the best down, the windows taking turns: first the one that has had least."""
        have = np.zeros(len(self.w.windows.sides) + 1)
        for p in self.used:
            have[self.side[p[0]]] += 1
        turn = have[self.side[k]] - np.where(self.side[k] < 0, -99, 0)
        return k[np.lexsort((-worth, turn))]

    def _own(self, s, g, i) -> np.ndarray | None:
        w, b, c, rng = self.w, self.w.brain, self.c, self.rng
        L, lo = float(np.median(w.animals.L[i])), s["height"][0]
        k = c.of(*BRANCHING)
        k = k[self.open[k] & (self.side[k] >= 0) & (c.R[k] > 0.11) & (c.up[k, 1] > 0.5)]
        k = np.array([m for m in k if all(np.linalg.norm(c.top[m] - c.top[u], axis=1).min() > 0.8 for u in self.used)], int)
        k = k[~self._stung(c.top[k], c.R[k] + 0.12)]
        room = self.inside[k] > ROOM_M[s["name"]]           # with room round it in the picture, so that what it sees coming can be seen
        for m in range(len(w.windows.sides)):
            room |= (self.side[k] == m) & ((room & (self.side[k] == m)).sum() < 3)
        k = k[room]
        if not len(k):
            return None
        many = HEADS[s["name"]]
        size = np.minimum(c.R[k], 0.32) / self.far[k]
        first = self._share(k, size * rng.uniform(0.85, 1.15, len(k)))
        best, most = None, 0.0
        for m in first[:14]:
            near = k[np.linalg.norm(c.top[k] - c.top[m], axis=1) < 0.75]
            near = near[np.argsort(np.linalg.norm(c.top[near] - c.top[m], axis=1))]
            heads = [m]                                     # the colony's own, then others that stand clear of it
            for q in near[1:]:
                if len(heads) < many and min(np.linalg.norm(c.top[q] - c.top[h]) - 0.7 * (c.R[q] + c.R[h]) for h in heads) > 0:
                    heads.append(q)
            heads = np.array(heads)
            share = c.R[heads] ** 1.5
            count = np.maximum(np.round(1.25 * len(i) * share / share.sum()).astype(int) + 1, 3)
            spots, nooks, whose = [], [], []
            for h, much in zip(heads, count):
                nook = self._nooks(h, much, L)
                if len(nook) < 0.4 * much:
                    continue
                p = self._dome(h, much, lo + 0.25 * L, *((0.06, 0.12) if many == 1 else (0.13, 0.26 + 0.6 * c.R[h])), s["spacing"] * L)
                if len(p) < 0.6 * much:
                    continue
                near_by = np.linalg.norm(p[:, None] - nook, axis=-1)
                full = np.zeros(len(nook))
                for a in range(len(p)):                     # each to the nearest that few have
                    q = int(np.argmin(near_by[a] + 0.12 * full))
                    full[q] += 1
                    spots.append(p[a]); nooks.append(nook[q]); whose.append(h)
            if len(spots) < len(i) + SPARE:
                continue
            shown = float(w.windows.shows(np.array(spots), w.terrain).mean())
            if shown > most:
                best, most = (heads, spots, nooks, whose), shown
            if shown > 0.75:
                break
        if best is None:
            return None
        heads, spots, nooks, whose = best
        spots = np.array(spots)
        b.places[g], self.nooks[g], self.head_of[g] = spots, np.array(nooks), np.array(whose)
        self.middles[g] = np.array([spots[self.head_of[g] == h].mean(0) for h in self.head_of[g]])
        b.place[i] = rng.permutation(len(spots))[: len(i)]
        b.taken[g] = np.isin(np.arange(len(spots)), b.place[i])
        self.used.append(heads)
        self.wary[g] = rng.uniform(*WARY)
        self.role[i] = OWNER
        return spots[b.place[i]]

    def _dome(self, h: int, n: int, off: float, aside: float, over: float, gap: float) -> np.ndarray:
        """n places over colony h: up to ``aside`` past its edge and ``over`` above its top, thickest near it, about gap apart."""
        c, rng, w = self.c, self.rng, self.w
        a, r, u = rng.uniform(0, 2 * math.pi, 60 * n), np.sqrt(rng.random(60 * n)), rng.random(60 * n) ** 1.6
        r, low = r * (c.R[h] + aside), 0.55 * c.H[h]
        p = c.at[h] + c.up[h] * (low + (c.H[h] - low + over) * u)[:, None] + np.c_[r * np.cos(a), 0 * a, r * np.sin(a)]
        d = w.terrain.distance(p)
        ok = (d > off) & (p[:, 2] < -0.55) & (u < 1.15 - (r / (c.R[h] + aside)) ** 2) & ~self._stung(p, off)
        p = p[ok]
        kept = np.zeros((0, 3))
        for _ in range(8):
            for q in p:
                if len(kept) == n:
                    return kept
                if not len(kept) or ((kept - q) ** 2).sum(1).min() > gap * gap:
                    kept = np.vstack([kept, q])
            gap *= 0.8
        return kept

    def _nooks(self, h: int, n: int, L: float) -> np.ndarray:
        """Places among the branches of colony h: against its solid middle, inside the reach of its tips, round its sides as a rule."""
        c, rng, terrain = self.c, self.rng, self.w.terrain
        a, up = rng.uniform(0, 2 * math.pi, 40 * n), rng.uniform(0.35, 0.95, 40 * n)
        r = c.R[h] * rng.uniform(0.55, 0.95, 40 * n)
        p = c.at[h] + c.up[h] * (c.H[h] * up)[:, None] + np.c_[r * np.cos(a), 0 * a, r * np.sin(a)]
        p = terrain.to_height(p, 0.36 * L + 0.005, 5)
        off = p - c.at[h]
        along = off @ c.up[h]
        ok = (np.abs(terrain.distance(p) - 0.36 * L - 0.005) < 0.01) & (along > 0.2 * c.H[h]) & (along < 1.05 * c.H[h])
        ok &= np.linalg.norm(off - along[:, None] * c.up[h], axis=1) < 1.05 * c.R[h]
        ok &= (p[:, 2] < -0.35) & ~self._stung(p, 0.5 * L)
        kept, gap = np.zeros((0, 3)), 0.9 * L
        for _ in range(4):
            for q in p[ok]:
                if len(kept) == n:
                    return kept
                if not len(kept) or ((kept - q) ** 2).sum(1).min() > gap * gap:
                    kept = np.vstack([kept, q])
            gap *= 0.75
        return kept

    def _lodge(self, s, g, i) -> np.ndarray | None:
        """Under a table coral or an undercut (``ledge``), out near its edge (Kerry 2015: most of them "under the lip")."""
        w, b, c, rng = self.w, self.w.brain, self.c, self.rng
        L, gap = float(w.animals.L[i].max()), s["spacing"] * float(w.animals.L[i].max())
        hover = s["controller"] == "hover"
        want = int(1.25 * len(i)) + 1 if hover else max(4, 2 * len(i))
        k = c.of("table", "plate")
        k = k[c.R[k] > 0.7 * L + 0.22]
        roofs = [(c.at[m] + c.up[m] * 0.4 * c.H[m], c.R[m], 0.45 * c.H[m]) for m in k]
        roofs += [(f["pos"], 1.3 * f["radius"], 0.4) for f in w.terrain.features if f["kind"] == "ledge"]
        roofs = [r for r in roofs if NEAREST_M < -r[0][2] < FURTHEST_M + 1]
        eyes = np.array([e for e, _ in w.windows.sides])
        size = [r[1] / np.linalg.norm(eyes - r[0], axis=1).min() * (1 if w.windows.sees(r[0][None], -0.1)[0] else 0.3) for r in roofs]
        best, most = None, 0.0
        for m in np.argsort(size)[::-1][:36]:
            p, shown = self._under(roofs[m], L, want, gap)
            if len(p) < (0.5 * want if hover else 2) or shown < 0.3:        # out of sight it may as well live as it did
                continue
            window = self._window(p)
            worth = min(1.0, len(p) / want) * shown * size[m] * 0.55 ** self.lodged_in.count(window)
            if worth > most:
                best, most = (m, p, window), worth
        if best is None:
            return None
        m, p, window = best
        if hover and len(p) < want:                         # the rest under the next one
            for q in sorted(range(len(roofs)), key=lambda q: np.linalg.norm(roofs[q][0] - roofs[m][0]))[1:8]:
                if len(p) < want and np.linalg.norm(roofs[q][0] - roofs[m][0]) < 2.5:
                    more, _ = self._under(roofs[q], L, want - len(p), gap, p)
                    p = np.vstack([p, more])
        if hover and len(p) < len(i) + SPARE:
            return None
        self.lodged_in.append(window)
        self.lodged = np.vstack([self.lodged, p])
        if hover:
            b.places[g] = p
            b.place[i] = rng.permutation(len(p))[: len(i)]
            b.taken[g] = np.isin(np.arange(len(p)), b.place[i])
            self.role[i] = SHOAL
            return p[b.place[i]]
        self.beds[g], self.bed[i] = p, rng.permutation(len(p))[: len(i)] if len(p) >= len(i) else np.arange(len(i)) % len(p)
        self.role[i] = LODGER
        if s["name"] == "grouper":
            self.looks[g] = self._lookouts(roofs[m], L, p)
            self.leaves[i] = rng.uniform(40, 160)
        return p[self.bed[i]]

    def _beat(self, s, i) -> np.ndarray | None:
        """The middle of a grazing group's beat: where the windows show most boulders, away from the other groups'."""
        w, c, rng, L = self.w, self.c, self.rng, float(self.w.animals.L[i].max())
        k = c.of(*BOULDERS)
        k = k[self.seen[k] & (c.R[k] > 0.12) & (c.top[k, 2] < -1.0 - L)]
        if len(k) < 4:
            return None
        size = np.minimum(c.R[k], 0.4) / self.far[k]
        many = ((np.linalg.norm(c.at[k][:, None] - c.at[k], axis=-1) < 1.6) * size).sum(1) * rng.uniform(0.85, 1.15, len(k))
        for q in self.beats:
            many *= np.clip(np.linalg.norm(c.at[k] - q, axis=1) / 3.0, 0.1, 1)
        m = k[np.argmax(many)]
        self.beats.append(c.at[m])
        home = w.terrain.to_height(c.top[m][None] + [0, 0.3, 0], 0.3 + 0.6 * L, 8)
        return w.terrain.to_height(home + rng.normal(0, 0.35, (len(i), 3)) * [1, 0.3, 1], 0.3 + 0.6 * L, 8)

    def _window(self, p: np.ndarray) -> int:
        """The window that most of p is in."""
        return int(np.argmax([((p - e) @ planes.T > 0).all(1).sum() for e, planes in self.w.windows.sides]))

    def _to_eye(self, p):
        eyes = np.array([e for e, _ in self.w.windows.sides])
        d = eyes[None] - p[:, None]
        return d[np.arange(len(p)), np.argmin(np.linalg.norm(d, axis=-1), axis=1)]

    def _under(self, roof: tuple, L: float, n: int, gap: float, others: np.ndarray | None = None) -> tuple[np.ndarray, float]:
        """(up to n places for bodies of length L under a roof: (middle, how wide, how high); the share of them that can be seen)."""
        rng, w = self.rng, self.w
        middle, wide, high = roof
        a, r = rng.uniform(0, 2 * math.pi, 1500), wide * rng.uniform(0.35, 1.05, 1500) ** 0.7
        p = middle + np.c_[r * np.cos(a), rng.uniform(-high - 0.25, high, 1500), r * np.sin(a)]
        p = p[(w.terrain.distance(p) > 0.33 * L + 0.02) & (p[:, 2] < -0.35 - 0.6 * L) & (p[:, 2] > -FURTHEST_M - 2) & ~self._stung(p, 0.45 * L)]
        if len(p):                                          # there is a roof over it, not far up
            up = np.linspace(0.33 * L, 0.33 * L + 0.65, 9)[:, None, None] * [0, 1.0, 0]
            p = p[(w.terrain.distance(p + up) < 0.09).any(0)]
        if not len(p):
            return p, 0.0
        seen = w.windows.shows(p, w.terrain)
        kept, shown, there = [], 0, list(others if others is not None else ())
        if len(self.lodged):                                # not on top of those that have moved in already
            p, seen = (x[np.linalg.norm(p[:, None] - self.lodged, axis=-1).min(1) > 0.8 * L] for x in (p, seen))
        for m in np.argsort(~seen, kind="stable"):
            if len(kept) == n:
                break
            q = p[m]
            if all(math.hypot(q[0] - o[0], q[2] - o[2]) > gap or abs(q[1] - o[1]) > 0.45 * gap for o in there):
                kept.append(q); there.append(q)
                shown += bool(seen[m])
        return np.array(kept).reshape(-1, 3), shown / max(len(kept), 1)

    def _lookouts(self, roof: tuple, L: float, beds: np.ndarray) -> np.ndarray:
        """Where one that lives under a roof comes out to: in the open before it, on the side with most room."""
        rng, w = self.rng, self.w
        middle, wide, high = roof
        a = np.arange(16) * math.pi / 8
        ring = np.stack([np.sin(a), 0 * a, np.cos(a)], -1)
        out = ring[np.argmax(w.terrain.distance(middle + ring * (wide + 0.6)) + w.terrain.distance(middle + ring * (wide + 0.3)))]
        side = np.array([-out[2], 0, out[0]])
        p = (middle + out * (wide + rng.uniform(0.2, 0.9, 300))[:, None] + side * rng.uniform(-0.9, 0.9, 300)[:, None]
             + np.c_[np.zeros(300), rng.uniform(-high, 1.3 * high + 0.1, 300), np.zeros(300)])
        p = p[(w.terrain.distance(p) > 0.45 * L) & (p[:, 2] < -0.45 - L)]
        if not len(p):
            return p
        return p[np.array([w.terrain.clear(q, beds, 0.3 * L).any() for q in p])][:24]

    def begin(self) -> None:
        """Everybody has a home: what the grazers can reach from theirs."""
        if not self.c.n:
            return
        w, b = self.w, self.w.brain
        for name in GRAZERS:
            s = w.cast.by_name[name]
            for g in np.unique(w.cast.group[w.cast.slots(name)]):
                i = b.groups[g]
                meals = self._menu(b.home[i[0]], s["range"], float(w.animals.L[i].max()))
                if meals and len(np.unique(meals["head"])) >= 3:
                    self.meals[g], self.role[i] = meals, GRAZER
        self.owners = np.flatnonzero(self.role == OWNER)
        for name, kinds in LOOKERS.items():
            s = w.cast.by_name[name]
            for g in np.unique(w.cast.group[w.cast.slots(name)]):
                i = b.groups[g]
                tours = self._ways_round(kinds, b.home[i[0]], s["range"], float(w.animals.L[i].max()))
                if len(tours[0]) >= 2:
                    self.tours[g], self.role[i] = tours, LOOKER
        log.info("the corals: %d places, %d groups live by them", self.c.n, len(self.used) + len(self.meals))

    # ------------------------------------------------------------------ decisions (brain.decide)
    def decide(self, i: int, s: dict) -> bool:
        """The next thing i does with its coral; False: nothing special, let it go about its day."""
        r = self.role[i]
        if self.trail[i] >= 0:
            return self._trail(i, s)
        if r == FREE or self.w.night.dark[i] or not np.isinf(self.w.brain.guest_until[i]):
            return False
        return {OWNER: self._owner, GRAZER: self._grazer, LODGER: self._lodger, SHOAL: self._shoal, LOOKER: self._looker}[r](i, s)

    # ---- the cloud and its coral
    def owns(self, g: int) -> bool:
        return g in self.head_of

    def nook(self, i: int) -> np.ndarray:
        g = self.w.cast.group[i]
        return self.nooks[g][self.w.brain.place[i]]

    def middle(self, i: int, other: np.ndarray) -> np.ndarray:
        """What i's cloud spreads out from and draws in to: its part of it, over its own coral."""
        return self.middles[self.w.cast.group[i]][self.w.brain.place[i]] if self.role[i] == OWNER else other

    def roam(self, i: int, metres: float) -> float:
        """An owner stays closer to its place than one that has only the reef."""
        return (0.6 if self.role[i] == OWNER else 1.0) * metres

    def cover(self, k: np.ndarray, cover: np.ndarray) -> np.ndarray:
        """Where these dive to: owners in among the branches of their own coral, if they are near it."""
        a = self.w.animals
        for m in np.flatnonzero(self.role[k] == OWNER):
            to = self.nook(k[m])
            if np.linalg.norm(to - a.base[k[m]]) < 1.6:
                cover[m] = to
        self.visit[k] = False
        return cover

    def hiding(self, i: int, still: bool = False) -> float | None:
        """How long an owner stays in: one after another, the bold ones first. ``still``: whatever it fled is still about."""
        if self.role[i] != OWNER:
            return None
        w, rng, g = self.w, self.rng, self.w.cast.group[i]
        went, first, over = self.out.get(g, (-np.inf, 0.0, 1.0))
        if w.t > first + over + 5 or went == -np.inf:
            first, over = w.t + rng.uniform(*FIRST_OUT_S), rng.uniform(*ALL_OUT_S)
            went = w.t
        if still and first < w.t + 8:
            first = w.t + rng.uniform(8, 16)
        self.out[g] = went, first, over
        mates = w.brain.groups[g]
        rank = float((w.brain.bold[mates] < w.brain.bold[i]).mean())
        return max(1.0, first + over * min(1.0, 0.85 * rank ** 1.2 + 0.15 * rng.random()) - w.t)

    def _owner(self, i, s) -> bool:
        w, b, a, rng = self.w, self.w.brain, self.w.animals, self.rng
        if self.visit[i]:                                   # there: a moment in the branches, then up again
            self.visit[i] = False
            b._hold(i, a.base[i].copy(), rng.uniform(1.5, 7), a.yaw[i] + rng.normal(0, 0.5))
            return True
        if s["name"] == "dascyllus" and b.mode[i] in AT_EASE and self._rush(i, s):
            return True
        if b.mode[i] in AT_EASE and self._passes_by(i):
            return False
        if b.mode[i] not in AT_EASE or b.peek[i] or rng.random() > (0.07 if s["name"] == "dascyllus" else 0.025):
            return False
        to = self.nook(i)
        if np.linalg.norm(to - a.base[i]) > 0.7 or not w.terrain.clear(a.base[i], to[None], 0.2 * a.L[i])[0]:
            return False
        b._go(i, to, a.L[i] * rng.uniform(2.0, 3.5), brain.MOVE)
        self.visit[i] = True
        return True

    def _rush(self, i, s) -> bool:
        """Half a metre at a grazer that is at its coral, and back; the grazer moves on."""
        w, b, a, rng = self.w, self.w.brain, self.w.animals, self.rng
        near = w.near[i, :5]
        near = near[self.intruder[near] & (w.near_d[i, :5] < 0.6)]
        h = self.head_of[w.cast.group[i]][b.place[i]]
        if not len(near) or self.calm_until[h] > w.t or w.school.shy[i] > 0.3:
            return False
        j = int(near[0])
        if (a.steered[j] or a.asleep[j] or b.mode[j] in (brain.DIVE, brain.HIDE, brain.TO_CLIENT, brain.POSE) or j == b.client
                or np.linalg.norm(a.base[j] - self.c.top[h]) > self.c.R[h] + 0.45):
            return False
        off = a.base[j] - a.base[i]
        far = float(np.linalg.norm(off))
        off = off / (far + 1e-6)
        out = unit((a.base[j] - self.c.top[h]) * [1, 0, 1] + 0.4 * off)
        for turn in (0.0, 0.7, -0.7, 1.4, -1.4):            # it goes the way that is clear, away from the coral
            way = np.array([out[0] * math.cos(turn) - out[2] * math.sin(turn), 0.25, out[0] * math.sin(turn) + out[2] * math.cos(turn)])
            to = b._inside(j, a.base[j] + way * (0.5 + 1.2 * a.L[j]))
            if w.terrain.clear(a.base[j], to[None], 0.25 * a.L[j])[0]:
                break
        else:
            return False
        self.calm_until[h] = w.t + rng.uniform(*RUSH_S)
        self.eating[j] = self.trail[j] = self.tour[j, 0] = -1
        b.leader[j], b.has_then[j] = -1, False
        b._go(j, to, 1.6 * w.cast.species[w.cast.sp[j]]["cruise"] * a.L[j], brain.MOVE)
        b._go(i, a.base[i] + off * min(0.5, max(0.1, far - 0.4 * a.L[j])), 4.5 * a.L[i], brain.PICK)
        return True

    def grouper_out(self, i: int) -> None:
        """A grouper comes out from under its table: the cloud next to it goes in."""
        w, b, a = self.w, self.w.brain, self.w.animals
        for g, heads in self.head_of.items():
            h = heads[0]
            if self.scared[h] + AGAIN_S > w.t or self._far(g, i) == np.inf:
                continue
            k = b.groups[g]
            off = np.linalg.norm(a.base[k] - a.base[i], axis=1)
            if off.min() < 1.1 and not w.night.abed[k].any():
                self.scared[h] = w.t
                return self._drop(k[off < 1.7], i)

    def _far(self, g: int, j: int) -> float:
        """Metres from animal j, nose to tail, to the nearest coral of cloud g; inf if there is rock between them."""
        a = self.w.animals
        body = a.base[j] + np.array([0.45, 0.0, -0.4])[:, None] * a.L[j] * heading(a.yaw[j], a.pitch[j])
        tops = self.c.top[np.unique(self.head_of[g])] + [0, 0.15, 0]
        d = np.linalg.norm(tops[:, None] - body, axis=-1)
        h, m = np.unravel_index(np.argmin(d), d.shape)
        return float(d[h, m]) if self.w.terrain.clear(tops[h], body[m][None], 0.02, 12)[0] else np.inf

    def _passes_by(self, i: int) -> bool:
        """Something big goes by: when it comes nearer than this colony likes, all of it goes in."""
        w, g = self.w, self.w.cast.group[i]
        k, h, big = w.brain.groups[g], self.head_of[g][0], w.school.hunter[i]
        if (w.school.close[i] > 2 * WARY[1] / self.much or w.school.mild[big] or self.scared[h] + AGAIN_S > w.t
                or w.night.abed[k].any() or self._far(g, big) > self.wary[g] * self.react[i]):
            return False
        self.scared[h], self.wary[g] = w.t, self.rng.uniform(*WARY)
        self._drop(k, big)
        return True

    def watch(self) -> None:
        """Every half second: how near a hunter may come before the fish of a colony bolt by themselves."""
        w, a, school = self.w, self.w.animals, self.w.school
        if self.head_of:
            big = np.flatnonzero(a.active & (school.menace > 0) & ~school.mild)
            self.much = 1.0 if len(big) and a.v[big].max() > CHARGE_M_S else CRUISING
            school.react[self.owners] = self.much * self.react[self.owners]

    def _drop(self, k: np.ndarray, j: int) -> None:
        """All of k into their coral because of j: the nearest to it first, the fright running through the rest."""
        a = self.w.animals
        gone = a.base[k] - a.base[j]
        off = np.linalg.norm(gone, axis=1)
        self.w.school.fright(k, (off - off.min()) / 2.5 + self.rng.uniform(0.0, 0.25, len(k)), np.arctan2(gone[:, 0], -gone[:, 2]))

    # ---- from boulder to boulder
    def _menu(self, home: np.ndarray, reach: float, L: float) -> dict | None:
        """Mouthfuls on the boulders round home: where the mouth goes, and which way the body lies, so that there is room for it."""
        c, rng, w = self.c, self.rng, self.w
        k = c.of(*BOULDERS)
        k = k[(c.R[k] > 0.12) & (np.hypot(*(c.at[k] - home)[:, [0, 2]].T) < 0.95 * reach) & (c.at[k, 2] < -0.9 - L)]
        rows = []
        for h in k:
            m = 160
            u = rng.normal(size=(m, 3)); u[:, 1] = np.abs(u[:, 1]) + 0.1
            u /= np.linalg.norm(u, axis=1, keepdims=True)
            r = np.array([0.93 * c.R[h], 0.57 * c.H[h], 0.93 * c.R[h]])
            p = c.at[h] + c.up[h] * 0.45 * c.H[h] + u * r
            n = u / r
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            d, out = w.terrain.sample(p)
            p = p + out * np.maximum(0.05 * L + 0.005 - d, 0)[:, None]
            face = np.arctan2(-n[:, 0], n[:, 2]) + rng.uniform(-1.0, 1.0, m)
            tilt = -np.clip(0.35 + 0.75 * n[:, 1] + rng.normal(0, 0.12, m), 0.35, 1.05)
            nose = heading(face, tilt)
            at = p - 0.47 * L * nose
            stand = at - 0.55 * L * nose + [0, 0.05, 0]
            ok = ~(self._stung(p, 0.02) | self._stung(at, 0.45 * L) | self._stung(stand, 0.45 * L))
            ok &= (np.abs(d) < 0.12) & (w.terrain.distance(p) > 0.045 * L) & (w.terrain.distance(at) > 0.22 * L)
            ok &= (w.terrain.distance(p - 0.92 * L * nose) > 0.15 * L) & (w.terrain.distance(stand) > 0.35 * L)
            ok &= (stand[:, 2] < -0.35 - 0.6 * L) & w.terrain.clear(stand, at, 0.17 * L) if ok.any() else ok
            q = np.flatnonzero(ok)
            if not len(q):
                continue
            for j in rng.permutation(q)[:10]:
                rows.append((h, *p[j], face[j], tilt[j], *stand[j]))
        if not rows:
            return None
        t = np.array(rows, float)
        return dict(head=t[:, 0].astype(int), mouth=t[:, 1:4], face=t[:, 4], tilt=t[:, 5], stand=t[:, 6:9])

    def _grazer(self, i, s) -> bool:
        w, b, a, rng = self.w, self.w.brain, self.w.animals, self.rng
        m, mode, L = self.eating[i], b.mode[i], a.L[i]
        menu = self.meals[w.cast.group[i]]
        if mode in (brain.DIVE, brain.HIDE):
            self.eating[i] = -1
            return False
        if m >= 0 and mode == brain.TO_FEED:                    # at the coral, mouth on it
            b._hold(i, b.then[i], rng.uniform(0.4, 0.8), a.face[i], brain.FEED, a.tilt[i], reach=1.1)
            return True
        if m >= 0 and mode == brain.FEED:
            b.bites[i] -= 1
            if b.bites[i] > 0:                              # a crunch, a jerk of the head, a little back
                a.flick(i, rng.choice([-1.0, 1.0]))
                back = rng.uniform(0.10, 0.22) * L * (b.bites[i] % 2)
                at = b.then[i] - back * heading(np.array(menu["face"][m]), np.array(menu["tilt"][m]))
                b._hold(i, at, rng.uniform(0.35, 0.8), menu["face"][m] + rng.normal(0, 0.06), brain.FEED, menu["tilt"][m], reach=1.1)
                return True
            self.eating[i] = -1
            h = menu["head"][m]
            if rng.random() < 0.45 and self._feed_at(i, np.flatnonzero((menu["head"] == h) & (np.arange(len(menu["head"])) != m)), s, 0.3 * L):
                return True
            self.been[i] = [h, *self.been[i, :2]]
            return self._next_meal(i, s) if rng.random() < 0.8 else False
        if m >= 0 and mode == brain.MOVE:                       # before the coral: down to it
            at = menu["mouth"][m] - 0.47 * L * heading(np.array(menu["face"][m]), np.array(menu["tilt"][m]))
            if np.linalg.norm(a.base[i] - menu["stand"][m]) < 0.5 * L + 0.1 and w.terrain.clear(a.base[i], at[None], 0.15 * L)[0]:
                b._go(i, at, 0.9 * L, brain.TO_FEED)
                a.face[i], a.tilt[i] = menu["face"][m], menu["tilt"][m]
                b.then[i], b.bites[i] = at, 2 + rng.poisson(5.3)
                return True
            self.eating[i] = -1
            return False
        if b.leader[i] < 0 and mode in (brain.MOVE, brain.HOLD, brain.ROAM) and rng.random() < s["p_graze"]:
            return self._next_meal(i, s)
        return False

    def _next_meal(self, i, s) -> bool:
        w, a, rng = self.w, self.w.animals, self.rng
        menu = self.meals[w.cast.group[i]]
        d = np.linalg.norm(menu["mouth"] - a.base[i], axis=1)
        k = np.flatnonzero((d > 0.3) & (d < 3.0) & ~np.isin(menu["head"], self.been[i]))
        if len(k) > 40:
            k = rng.choice(k, 40, replace=False)
        if not self._feed_at(i, k, s, 0.0):
            return False
        for j in w.brain.groups[w.cast.group[i]]:           # the others come too, each to its own mouthful
            if j != i and self.eating[j] < 0 and w.brain.mode[j] in (brain.HOLD, brain.MOVE) and rng.random() < s["together"]:
                k = np.flatnonzero(np.linalg.norm(menu["mouth"] - menu["mouth"][self.eating[i]], axis=1) < 0.9)
                self._feed_at(j, k, s, 0.0)
        self._call_trailers(i)
        return True

    def _feed_at(self, i, k: np.ndarray, s, least: float) -> bool:
        """On its way to one of the mouthfuls k, the nearest or so that nobody is at and that has a clear way."""
        w, b, a, rng = self.w, self.w.brain, self.w.animals, self.rng
        g = w.cast.group[i]
        menu, L = self.meals[g], a.L[i]
        busy = [self.eating[j] for j in b.groups[g] if j != i and self.eating[j] >= 0]
        if len(busy) and len(k):
            k = k[(np.linalg.norm(menu["mouth"][k][:, None] - menu["mouth"][busy], axis=-1) > 1.1 * L).all(1)]
        d = np.linalg.norm(menu["mouth"][k] - a.base[i], axis=1)
        k = k[np.argsort(0.5 * d + rng.uniform(0, 0.8, len(k)))]
        for m in k[:4]:
            if b._way(i, menu["stand"][m], s["cruise"] * L * rng.uniform(0.75, 1.15), brain.MOVE):
                self.eating[i] = m
                return True
        return False

    # ---- a wrasse behind a parrotfish
    def _call_trailers(self, i: int) -> None:
        w, a, b, rng = self.w, self.w.animals, self.w.brain, self.rng
        if (self.trail == i).any() or rng.random() > 0.35:
            return
        k = self.wrasses[a.active[self.wrasses] & (self.trail[self.wrasses] < 0) & ~w.night.dark[self.wrasses]]
        k = k[(np.linalg.norm(a.base[k] - a.base[i], axis=1) < 2.5) & np.isin(b.mode[k], (brain.MOVE, brain.HOLD, brain.ROAM))]
        for j in k[np.argsort(np.linalg.norm(a.base[k] - a.base[i], axis=1))][: rng.integers(1, 3)]:
            self.trail[j], self.trail_until[j], b.leader[j] = i, w.t + rng.uniform(25, 80), -1

    def _trail(self, j: int, s: dict) -> bool:
        """Beside a feeding parrotfish and behind one on its way, never still, now and then a peck where it has been."""
        w, a, b, rng, i = self.w, self.w.animals, self.w.brain, self.rng, self.trail[j]
        away = np.hypot(*(a.base[j] - b.home[j])[[0, 2]])
        if (w.t > self.trail_until[j] or w.night.dark[j] or w.night.dark[i] or b.mode[j] in (brain.DIVE, brain.HIDE) or away > 1.7 * s["range"]
                or b.mode[i] in (brain.DIVE, brain.HIDE, brain.TO_CLIENT, brain.POSE)):
            self.trail[j] = -1
            return False
        if b.mode[j] in (brain.TO_FEED, brain.FEED):
            b.bites[j] = min(b.bites[j], 3)
            return False                                    # the brain's own bites
        L, l = a.L[i], a.L[j]
        nose = heading(a.yaw[i], a.pitch[i])
        feeding = b.mode[i] in (brain.FEED, brain.TO_FEED)
        near = np.linalg.norm(a.base[j] - a.base[i])
        if feeding and near < 0.45 and rng.random() < 0.3 and b._to_feed(j, s):
            return True
        side = np.array([math.cos(a.yaw[i]), 0, math.sin(a.yaw[i])]) * rng.choice([-1.0, 1.0])
        for _ in range(4):
            to = (a.base[i] + nose * L * rng.uniform(0.1, 0.6) + side * rng.uniform(0.12, 0.30) if feeding else
                  a.base[i] - nose * L * rng.uniform(0.7, 1.2) + side * rng.uniform(0.0, 0.2)) + [0, rng.uniform(-0.05, 0.12), 0]
            to = b._inside(j, w.terrain.to_height(to[None], max(0.09, w.terrain.distance(to)), 3)[0])
            d = np.linalg.norm(to - a.base[j])
            if w.terrain.clear(a.base[j], to[None], 0.25 * l)[0] and d > 0.6 * l:
                b._go(j, to, float(np.clip(1.1 * d, 1.2 * l, 4.5 * l)) if near < 1 else s["cruise"] * 1.5 * l, brain.MOVE)
                return True
            side = -side
        if near > 1.2 and b._way(j, b._inside(j, a.base[i] + [0, 0.25, 0]), s["cruise"] * 1.4 * l, brain.MOVE):
            return True
        self.trail[j] = -1
        return False

    # ---- under a table
    def _shoal(self, i, s) -> bool:
        """A shoal at rest is never quite still: each slips a little forward, back or aside, and trims itself to the current (GUESS)."""
        w, b, a, rng, L = self.w, self.w.brain, self.w.animals, self.rng, self.w.animals.L[i]
        if b.mode[i] != brain.HOLD or b.peek[i] or rng.random() > 0.8 or a.alarm[i] > 0.1:
            return False                                    # now and then the brain's own: over to another place in the shoal
        spot = b._spot(i)
        to = spot + rng.normal(0, 1, 3) * [0.22 * L, 0.07 * L, 0.22 * L]
        if np.linalg.norm(a.base[i] - spot) > L or w.terrain.distance(to) < 0.33 * L + 0.02:
            return False
        b.offset[i] = 0.7 * b.offset[i] + rng.normal(0, 0.22)
        b._hold(i, to, rng.uniform(3, 10), b._upstream() + b.offset[i])
        return True

    def _lodger(self, i, s) -> bool:
        w, b, a, rng, g = self.w, self.w.brain, self.w.animals, self.rng, self.w.cast.group[i]
        L, mode, beds = a.L[i], b.mode[i], self.beds[g]
        if mode == brain.DIVE:
            self.outside[i] = 0
            return False
        looks = self.looks.get(g, ())
        if self.outside[i] > 0:                             # out in front: a look one way, a look the other, and on or back
            if mode == brain.MOVE:
                self.grouper_out(i)
                b._hold(i, a.base[i].copy(), rng.uniform(3, 8), a.yaw[i] + rng.normal(0, 0.3))
                return True
            self.outside[i] -= 1
            if self.outside[i] == 1 and rng.random() < 0.7:
                b._hold(i, a.aim[i].copy(), rng.uniform(3, 9), a.face[i] + rng.choice([-1, 1]) * rng.uniform(0.6, 1.2))
                return True
            self.outside[i] = 0
        home = beds[self.bed[i]]
        off = float(np.linalg.norm(a.base[i] - home))
        if off < 0.35 * L + 0.05:
            if len(looks) and w.t > self.leaves[i]:
                for to in looks[rng.permutation(len(looks))[:5]]:
                    if b._way(i, to, s["cruise"] * L * rng.uniform(0.5, 0.75), brain.MOVE):
                        self.outside[i], self.leaves[i] = 2, w.t + rng.uniform(100, 260)
                        return True
            others = [self.bed[j] for j in b.groups[g] if j != i]
            free = [m for m in range(len(beds)) if m != self.bed[i] and m not in others]
            if mode == brain.HOLD and free and rng.random() < 0.22:             # it shuffles along
                self.bed[i] = rng.choice(free)
                home = beds[self.bed[i]]
            else:
                face = b._upstream() + rng.normal(0, 0.35) if mode == brain.MOVE or rng.random() < 0.3 else a.face[i] + rng.normal(0, 0.12)
                b._hold(i, home.copy(), rng.uniform(*s["rest"]) + 4, face)
                return True
        if b._way(i, home, s["cruise"] * L * rng.uniform(0.45, 0.8), brain.MOVE):
            return True
        return False

    # ---- round a coral
    def _ways_round(self, kinds, home, reach: float, L: float) -> tuple:
        """(corals, eight places round each, which of them are free)."""
        c, w = self.c, self.w
        k = c.of(*kinds)
        k = k[(c.R[k] > 0.16) & (c.H[k] > 0.18) & (np.hypot(*(c.at[k] - home)[:, [0, 2]].T) < 0.9 * reach) & (c.at[k, 2] < -0.9 - L)]
        a = np.arange(8) * math.pi / 4
        ring = np.stack([np.sin(a), 0 * a, np.cos(a)], -1)
        at = (c.at[k] + c.up[k] * (0.6 * c.H[k])[:, None])[:, None] + ring * (c.R[k] + 0.4 * L + 0.10)[:, None, None]
        at = w.terrain.to_height(at, np.maximum(w.terrain.distance(at), 0.45 * L), 3)
        free = (w.terrain.distance(at) > 0.4 * L) & (at[..., 2] < -0.4 - 0.6 * L)
        free &= np.linalg.norm(at - (c.at[k] + c.up[k] * (0.6 * c.H[k])[:, None])[:, None], axis=-1) < (c.R[k] + 0.8 * L + 0.3)[:, None]
        ok = free.sum(1) >= 5
        return k[ok], at[ok], free[ok]

    def _looker(self, i, s) -> bool:
        w, b, a, rng, mode, L = self.w, self.w.brain, self.w.animals, self.rng, self.w.brain.mode[i], self.w.animals.L[i]
        corals, ring, free = self.tours[w.cast.group[i]]
        m, p, way, left = self.tour[i]
        if mode in (brain.DIVE, brain.HIDE) or b.leader[i] >= 0:
            self.tour[i, 0] = -1
            return False
        if m < 0:
            if mode not in (brain.MOVE, brain.HOLD, brain.ROAM) or rng.random() > 0.4:
                return False
            d = np.linalg.norm(ring.mean(1) - a.base[i], axis=1)
            for m in np.argsort(d + rng.uniform(0, 1.2, len(d)) + 9 * np.isin(np.arange(len(d)), self.toured[i]))[:3]:
                for p in np.argsort(np.linalg.norm(ring[m] - a.base[i], axis=1))[:3]:
                    if free[m, p] and b._way(i, ring[m, p], s["cruise"] * L * rng.uniform(0.7, 1.1), brain.MOVE):
                        self.tour[i] = m, p, rng.choice([-1, 1]), rng.integers(4, 10)
                        self.toured[i] = m, self.toured[i, 0]
                        self._bring(i, s)
                        return True
            return False
        h = corals[m]
        if mode == brain.TO_FEED:
            b._hold(i, b.then[i], rng.uniform(0.4, 0.9), a.face[i], brain.FEED, a.tilt[i], reach=1.0)
            return True
        if mode == brain.FEED:
            b.bites[i] -= 1
            if b.bites[i] > 0:
                a.flick(i, rng.choice([-1.0, 1.0]))
                b._hold(i, b.then[i] - 0.12 * L * (b.bites[i] % 2) * heading(np.array(a.face[i]), np.array(a.tilt[i])), rng.uniform(0.5, 1.2), a.face[i], brain.FEED, a.tilt[i], reach=1.0)
                return True
        elif mode == brain.MOVE and rng.random() < 0.45:        # it stops, and looks in
            to = self.c.at[h] + self.c.up[h] * self.c.H[h] * rng.uniform(0.3, 0.7) - a.base[i]
            b._hold(i, a.base[i].copy(), rng.uniform(1.2, 4.0), math.atan2(to[0], -to[2]) + rng.normal(0, 0.12))
            return True
        elif mode == brain.HOLD and s["name"] == "angelfish" and self.c.kind[h] in PECKED and rng.random() < 0.6 and self._peck(i, h):
            return True
        for step in (1, 2, -1):                             # on round it, or back if that is shut
            q = (p + step * way) % 8
            if left > 0 and free[m, q] and w.terrain.clear(a.base[i], ring[m, q][None], 0.28 * L)[0]:
                b._go(i, ring[m, q].copy(), s["cruise"] * L * rng.uniform(0.6, 0.95), brain.MOVE)
                self.tour[i] = m, q, way if step > 0 else -way, left - 1
                self._bring(i, s)
                return True
        self.tour[i, 0] = -1
        return False

    def _bring(self, i, s) -> None:
        """Its mate comes along."""
        b, w = self.w.brain, self.w
        for j in b.groups[w.cast.group[i]]:
            if j != i and b.mode[j] in (brain.HOLD, brain.MOVE, brain.ROAM) and self.rng.random() < s["together"] and b.leader[i] != j and self.tour[j, 0] < 0:
                b.leader[j] = i
                b.until[j] = min(b.until[j], w.t + self.rng.uniform(0.3, 1.5))

    def _peck(self, i, h) -> bool:
        w, b, a, c, L = self.w, self.w.brain, self.w.animals, self.c, self.w.animals.L[i]
        low = float(np.clip((a.base[i] - c.at[h]) @ c.up[h] / c.H[h], 0.3, 0.8))
        out = unit((a.base[i] - c.at[h]) * [1, 0, 1])
        mouth = c.at[h] + c.up[h] * low * c.H[h] + out * 0.93 * c.R[h] * math.sqrt(max(0.1, 1 - ((low - 0.45) / 0.57) ** 2))
        for _ in range(6):                                  # out along the way it came, clear of the rest
            if w.terrain.distance(mouth) > 0.05 * L + 0.005:
                break
            mouth = mouth + 0.03 * out
        to = mouth - a.base[i]
        face, tilt = math.atan2(to[0], -to[2]), float(np.clip(math.atan2(to[1], math.hypot(to[0], to[2])), -0.6, 0.4))
        at = mouth - 0.47 * L * heading(np.array(face), np.array(tilt))
        if w.terrain.distance(at) < 0.22 * L or not w.terrain.clear(a.base[i], at[None], 0.15 * L)[0]:
            return False
        b._go(i, at, 0.7 * L, brain.TO_FEED)
        a.face[i], a.tilt[i], b.then[i], b.bites[i] = face, tilt, at, self.rng.integers(2, 5)
        return True

    # ---- anemones
    def keep_off(self, i: int, p: np.ndarray) -> np.ndarray:
        """A goal of i's, moved out of any anemone's tentacles and from before the moray's face; clownfish go where they like."""
        an, mo, L = getattr(self.w, "anemones", None), getattr(self.w, "moray", None), self.w.animals.L[i]
        if mo is not None and mo.n and not mo.gone:
            off = p - mo.head
            d, least = float(np.linalg.norm(off)), 0.12 + 0.6 * L
            if d < least:
                p = p + unit(off / (d + 1e-6) + mo.facing) * (least - d)
        if an is None or not an.n or not self.c.n or self.at_home[i]:
            return p
        off = p - (an.foot + an.up * 0.8 * an.R[:, None])
        d = np.linalg.norm(off, axis=1)
        least = 1.25 * an.R + 0.4 * self.w.animals.L[i]
        m = int(np.argmin(d - least))
        if d[m] >= least[m]:
            return p
        p = p + (off[m] / (d[m] + 1e-6) + an.up[m] * 0.3) * (least[m] - d[m])
        return self.w.terrain.to_height(p[None], max(0.4 * self.w.animals.L[i], float(self.w.terrain.distance(p))), 3)[0]


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
