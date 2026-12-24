"""The home reef's world: two living-room reef tanks, each TV the front glass of one, and the animals that live in them by their own habits. Nothing is
scheduled and nothing knows where a TV or a viewer is; what a viewer gets follows from the numbers in aquarium/scene/home-reef.json
(aquarium/tools/home_reef_encounters.py counts it; aquarium/handover/wip/home-reef/world.md has the tables). Written to the scene switch's
interface (docs/AQUARIUM_NEW_SCENE.md section 3): World and Cast.

How things move. Every swimming body is a body of aquarium/service/world/swim.py (imported): one `Pieces` and one `Swim` for the whole cast.
- Clownfish, yellow tangs and mandarin fish are the motion stage's model (aquarium/tools/home_reef_motion.py: a `Spine` and two side fins that
  ROW), here as compiled loops, with each kind's own outline and numbers. Reflexes turn "I want my nose there" into a shape; the water's
  answer to that shape is where the fish goes. Two reflexes are felt `swim.LAG` late here (the pitch rate, the speed through the water): in the
  motion stage's model they answered the last step and chattered.
- A seahorse is an upright body of a few pieces. Its back fin beats 36 times a second, which no step of the world can follow, so the fin's push
  is worked out from the wave it throws back and put on the body through `push`; its two small side fins turn and lift it the same way. Its
  hold on a perch is a damped spring from its tail's tip to the perch: it leans on it when the water gusts.
- A cleaner shrimp is not a swimming body. It walks on the rock and the sand: its legs push it toward where it means to stand, the water's
  drag resists, and its feet hold against the water up to a grip.
- An anemone is the motion stage's (limp strands hinged at the root, carried by the water, pushed aside by a fish's body, the cost of that
  pushed back on the fish). New here: the water inside and behind the crown is slow, by how many finger pieces stand upstream (`shelter`).
- Glass, sand, rock and other animals' bodies push on the pieces that come near them, just hard enough that no piece closes on them faster than
  its gap allows: forces, never moves.

Frames: the world's is the service's (x along the wall, y up, the TVs' middle at y = 0, glass at z = 0, water at z < 0, metres at life size).
A tank's own frame: the middle of the TV picture's bottom edge, which is the tank's inside floor at its front glass (the TV IS that glass: the owner,
24 Dec); `World.origin[k]` is where tank k's origin stands in the world. Everything here is in
true places: only pictures squash the water's depth.

What each animal's record means is in RECORDS below and in world.md.
"""
from __future__ import annotations

import json
import math
from collections import namedtuple
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P
from aquarium.service.world import home_reef_crown as HC
from aquarium.service.world import swim as W
from aquarium.service.world.home_reef_core import (COLUMN, CORAL, FAN, HP, NS, PER, ROCK, SHRIMP, STA, _deepest, _free, _physics, _steer, _walk,
                                                  _water)

SCENE = Path(__file__).resolve().parents[2] / "scene" / "home-reef.json"
DT = 1 / 60
EVENTS = ("pump_gust", "clown_out", "clown_seeoff", "tang_graze", "tang_lap", "tang_clean", "shrimp_walk", "shrimp_move",
          "seahorse_move", "seahorse_snap", "mandarin_hop", "mandarin_rise")
SCREENS = ("south-screen", "north-screen")              # the left TV, the right TV
Box = namedtuple("Box", "width water depth substrate")  # a tank's inside: side to side, the water's level above its floor, front to back; the bed at the glass and at the back

RECORDS = {
    "clown, tang, mandarin": {
        "p, q": "the body's frame: the point of the spine 0.35 (clown), 0.38 (tang), 0.36 (mandarin) of the length behind the snout, and its axes (right, up, tail)",
        "phase": "the body wave, turns", "amp": "the wave's strength, 0 to 1 for 0 to 1.4 of the drawn wave", "bend": "the spine's steady bend, -1 to 1 for -1.5 to 1.5 radians a length",
        "pect": "the side fins' stroke, turns (the right fin is half a turn behind)", "pamp": "how hard the fins row, 0 to 1 (the mean of both)",
        "k": "left fin, right fin: -1 backing .. 1 rowing; then the brake, 0 to 1: both fins held out broadside",
        "x[0]": "the stroke's tilt, -1 to 1 for -1.4 to 1.4 radians: the fins press down (it rises) or up", "x[1]": "the tail fin's lean, -1 to 1 of its most: the nose tips up or down"},
    "seahorse": {
        "p, q": "the middle of the trunk, and its axes (right, up, back): it stands upright, snout toward -z of the body",
        "phase": "the back fin's wave, turns (36 a second: draw a blur)", "amp": "the back fin working, 0 to 1", "pect": "the side fins' flutter, turns", "pamp": "how hard they work, 0 to 1",
        "bend": "the head turned on the neck, -1 to 1 for -0.8 to 0.8 radians to the right",
        "k": "the tail's curl, 0 trailing .. 1 wrapped round its perch; the neck's bow, -1 to 1; the snap at food, 0 to 1 (over in a fifth of a second)",
        "x[0]": "the side fins turning it, -1 to 1 to the right", "x[1]": "the side fins lifting it, -1 to 1", "x[2]": "holding on, 0 or 1", "x[3]": "spare"},
    "shrimp": {
        "p, q": "the middle of the body, standing on its legs, and its axes (right, up, tail); up is the rock's own slope under it, with its rocking",
        "phase": "the legs' gait, turns: it advances only as the shrimp walks", "amp": "walking, 0 to 1 of its walking speed",
        "pect": "the rocking's rhythm, turns", "pamp": "how hard it rocks, 0 to 1",
        "k": "the rocking now, -1 to 1 of its most; the left feeler and the right, -1 to 1: swept back .. forward and out"},
    "anemone": {
        "p, q": "the middle of its disc, and the disc's axes (right, up out of the disc, front): it is tipped toward the glass as the scene file's `tilt` says",
        "amp": "how open it is, 0 to 1 (0.65 is shut for the night, or drawn in from a touch)",
        "k": "the crown's lean, x and z, -1 to 1 for 10 cm of its tips' middle off the disc; touched by something that is no clownfish, 0 to 1",
        "x[0]": "the pump's gust at it now, 0 to 1", "x[1]": "which side the water comes from, -1 or 1", "x[2], x[3]": "spare",
        "fingers": "not in the record: World.fingers() gives every finger's points (strands x 9 x 3, world metres) for the shape message"},
}


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ---------------------------------------------------------------------------------------------------------------- the scene, the cast

def read(path=None):
    return json.loads(Path(path or SCENE).read_text())


def shell(tank: dict) -> Box:
    """A tank of the scene file: its inside, all of it water (the TV's picture ends just under the surface)."""
    w, h, d = tank["inside"]
    return Box(w, h, d, tuple(tank["substrate"]))


def windows(scene: dict | None = None) -> dict[str, dict]:
    """The room's two TVs at life size as panes, left first, with this view's own eye (the scene file's): what every picture and count is made through."""
    from aquarium.service import panes
    sc = scene or read()
    p = panes.panes(scale=1.0, eye_back=sc["eye_back"], eye_drop=sc["eye_drop"], strength=sc["eye_strength"])
    return {k: p[k] for k in SCREENS if k in p} or p


def default_views() -> list[dict]:
    """The room's own TVs at life size, from the room; two plain 75-inch panes where there is no room."""
    try:
        from aquarium.service import panes
        return panes.as_views(windows())
    except Exception:
        return [{"ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0], "eye": [x, -.065, 1.5]} for x in (-1.99, 1.99)]


def origins(scene: dict, views: list[dict] | None) -> np.ndarray:
    """Where each tank's own origin stands in the world: tank `screen` k behind the k-th window from the left. With fewer windows than tanks,
    the next tank stands where the next TV of this room would hang."""
    views = views or default_views()
    wins, seen = [], set()
    for v in sorted(views, key=lambda v: v["ll"][0] + v["lr"][0]):
        mid = round((v["ll"][0] + v["lr"][0]) / 2, 2)
        if mid not in seen:
            seen.add(mid)
            wins.append(v)
    out = []
    for tank in scene["tanks"]:
        k = tank["screen"]
        v = wins[min(k, len(wins) - 1)]
        ll, lr = np.asarray(v["ll"], float), np.asarray(v["lr"], float)
        out.append((ll + lr) / 2 + [3.98 * max(k - (len(wins) - 1), 0), 0, 0])
    return np.array(out)


class Cast:
    def __init__(self, seed: int, path: Path = SCENE):
        scene = read(path)
        self.scene, self.species = scene, sorted(scene["species"], key=lambda s: s["id"])
        self.by_name = {s["name"]: s for s in self.species}
        self.first, n = {}, 0
        for s in self.species:
            if s["count"] > s["capacity"]:
                raise ValueError(f"{s['name']}: count {s['count']} is over its capacity {s['capacity']}")
            if any(len(s[k]) < s["count"] for k in ("length", "rank")):
                raise ValueError(f"{s['name']}: a length and a rank for each of its {s['count']}")
            self.first[s["id"]] = n
            n += s["count"]
        self.n = n
        self.seed = np.random.default_rng([seed, 1]).integers(1, 2**32, n, dtype=np.uint32)

    def rows(self):
        """(slot, species, its place in the species)"""
        return [(self.first[s["id"]] + k, s, k) for s in self.species for k in range(s["count"])]

    def roster(self) -> np.ndarray:
        r = np.zeros(self.n, P.ROST)
        for slot, s, k in self.rows():
            r[slot] = (slot, s["id"], k % 2, s["length"][k], (255, 255, 255, 255), self.seed[slot])
        return r

    def control_list(self) -> list[dict]:
        return [{k: s[k] for k in ("id", "name", "mesh", "capacity", "wpo_cm", "extra")} for s in self.species]


def quats(R: np.ndarray) -> np.ndarray:
    """Body axes (n, 3, 3; columns right, up, tail; world frame) -> x y z w in Unreal's frame, as protocol.unreal_quat gives for yaw, pitch, roll."""
    out = np.empty((len(R), 4))
    for n, A in enumerate(R):
        m = P.C @ np.stack([-A[:, 2], A[:, 0], A[:, 1]], 1)            # Unreal's forward, right, up
        t = m[0, 0] + m[1, 1] + m[2, 2]
        if t > 0:
            s = math.sqrt(t + 1) * 2
            q = np.array([(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4])
        else:
            i = int(np.argmax(np.diag(m)))
            j, k = (i + 1) % 3, (i + 2) % 3
            s = math.sqrt(max(m[i, i] - m[j, j] - m[k, k] + 1, 1e-12)) * 2
            q = np.empty(4)
            q[i], q[j], q[k], q[3] = s / 4, (m[j, i] + m[i, j]) / s, (m[k, i] + m[i, k]) / s, (m[k, j] - m[j, k]) / s
        out[n] = q if q[3] >= 0 else -q
    return out


# ---------------------------------------------------------------------------------------------------------------- the minds

class _Mind:
    """What one animal wants, as urges with their own clocks. It knows its tank, the water it feels and the animals near it; nothing else."""

    def __init__(self, world, i, s, k, rng):
        self.w, self.i, self.s, self.k, self.rng = world, i, s, k, rng
        self.u, self.re, self.ni = s.get("urges", {}), s.get("reacts", {}), s.get("night", {})
        self.do, self.until = "idle", 0.0
        self.asked = None                       # an event asked of it: taken up at its next thought

    def busy(self):
        return False


class ClownMind(_Mind):
    """The motion stage's Mind: a place among the anemone's fingers, which it keeps changing; a speck outside; the other fish to see off, or to
    give way to; back in when the water gusts. New here: a tang too near the anemone is seen off as well."""

    def __init__(self, *a):
        super().__init__(*a)
        w = self.w
        self.home = self.nem = int(np.argmin([np.linalg.norm(c - w.X[self.i]) for c in w.nem_c]))
        self.homes = [int(a) for a in np.flatnonzero(w.nem_k == w.tank_of_body[self.i])]
        self.do, self.until, self.spot_until = "in", self.rng.exponential(self.u["stay_s"]), 0.0
        self.foe, self.dodged = -1, -9.0
        self.target = self.spot()

    def stay(self):
        night = 1 + (self.ni.get("stay", 1.0) - 1) * self.w.night
        return max(self.rng.exponential(self.u["stay_s"] * night), self.u["stay_least_s"])

    def _in(self, t):
        """Back in: to its own anemone, or now and then to the one that touches it."""
        w, mine = self.w, self.nem
        others = [a for a in self.homes if a != self.home]
        self.nem = int(self.rng.choice(others)) if others and w.felt[self.i] @ w.felt[self.i] < self.u["gust_in"] ** 2 and self.rng.uniform() < self.u["next_door"] else self.home
        self.do, self.until, self.target = "in", t + self.stay(), self.spot()
        if self.nem != mine:
            w.note(t, "clown_next_door", self.i, quiet=True)

    def spot(self, away=None):
        """A place in the anemone: in the hollow over its mouth, toward its front, or on one of its fingers, somewhere along the middle, where that is now."""
        w = self.w
        if away is not None:                                              # the finger furthest from it, of a handful
            lo, hi = w.nem_strands[self.nem]
            p = w.nx[self.rng.integers(lo, hi, 6), 6]
            return p[int(np.argmax(np.linalg.norm(p - away, axis=1)))].copy()
        if self.rng.uniform() < self.u["hollow"]:
            axis, front = w.nem_lee[self.nem, 3:], w.nem_Q[self.nem, :, 2]
            size = w.nem_size[self.nem]
            return w.nem_c[self.nem] + (axis * self.rng.uniform(.028, .050) + front * self.rng.uniform(-.005, .035)) * size + self.rng.normal(size=3) * .012 * size
        lo, hi = w.nem_strands[self.nem]
        p = w.nx[lo, -1]
        for _ in range(20):
            p = w.nx[self.rng.integers(lo, hi), self.rng.integers(3, w.nx.shape[1] - 1)]
            if p[1] > w.nem_c[self.nem, 1]:
                break
        return p + self.rng.normal(size=3) * .006

    def speck(self, away=None):
        w, c = self.w, self.w.nem_c[self.nem]
        for _ in range(30):
            a, up = self.rng.uniform(0, 6.28), np.radians(self.rng.uniform(8, 62))
            way = np.array([np.cos(a) * np.cos(up), np.sin(up), np.sin(a) * np.cos(up)])
            if away is not None and way @ away < .2:
                continue
            p = c + [0, .05, 0] + way * self.rng.uniform(*self.u["out_m"])
            if w.free(p, w.tank_of_body[self.i], .03):
                return p
        return self.spot()

    def think(self, t, dt):
        w, i, u, rng = self.w, self.i, self.u, self.rng
        me = w.X[i]
        gust = float(np.linalg.norm(w.felt[i]))
        reached = w.far[i] < .25 * w.L[i]
        if self.asked:
            ask, self.asked = self.asked, None
            if ask == "out":
                self.do, self.until, self.target = "out", t + u["out_most_s"], self.speck()
            elif ask == "seeoff":
                self.foe = min((j for j in w.rowers_of_tank[w.tank_of_body[i]] if j != i), key=lambda j: np.linalg.norm(w.X[j] - me))
                self.do, self.until = "see off", t + rng.uniform(*u["see_off_s"])
        if self.do == "out":
            if gust > u["gust_in"]:                                       # a gust: get back in
                self._in(t)
                w.note(t, "clown_in_for_gust", i, quiet=True)
            elif reached or t > self.until:
                if rng.uniform() < u["out_again"] and t <= self.until:
                    self.target = self.speck()                            # another speck before going home
                else:
                    self._in(t)
        elif self.do == "in":
            if t > self.spot_until:
                self.target = self.spot()
                self.spot_until = t + rng.uniform(*u["spot_s"])
                # how it lies there: any way up a burrowing fish finds itself, level more often than not
                w.lie[i] = np.clip(rng.normal(size=2) * u["lie"], -1.15, 1.15)
            near, big = self._others(me)
            tang = self._tang_near()
            if t > self.until and gust < .5 * u["gust_in"] and rng.uniform() < 1 - (1 - self.ni.get("out", 1.0)) * w.night:
                self.do, self.until, self.target = "out", t + u["out_most_s"], self.speck()
                w.note(t, "clown_out", i, quiet=True)
            elif t > self.until:
                self._in(t)
            elif tang >= 0 and rng.uniform() < self.re["guard_tang_per_s"] * dt:
                self.do, self.until, self.foe = "see off", t + rng.uniform(*u["see_off_s"]), tang
                w.note(t, "clown_sees_off_tang", i, quiet=True)
            elif near >= 0 and rng.uniform() < u["temper_per_s"] * dt:
                self.do, self.until, self.foe = "see off", t + rng.uniform(*u["see_off_s"]), near
                w.note(t, "clown_sees_off_mate", i, quiet=True)
            elif big >= 0 and rng.uniform() > u["give_way_out"]:          # a bigger one is coming at it: to another side of the crown, mostly
                if t > self.dodged + .8:
                    self.target, self.spot_until, self.dodged = self.spot(away=w.X[big]), t + rng.uniform(*u["spot_s"]), t
                    w.note(t, "clown_dodges", i, quiet=True)
            elif big >= 0:                                                # or right out
                apart = w.X[big] - me
                self.do, self.until, self.target = "out", t + u["give_way_s"], self.speck(away=-apart / max(float(np.linalg.norm(apart)), 1e-6))
                w.note(t, "clown_gives_way", i, quiet=True)
        if self.do == "see off":
            self.target = w.X[self.foe].copy()
            if t > self.until or np.linalg.norm(self.target - w.nem_c[self.nem]) > 2.2 * self.re["guard_m"]:
                self._in(t)
        w.target[i] = self.target
        if self.do != "in":
            w.lie[i] = 0.0
        w.hurry[i] = 1.5 if self.do == "see off" or (self.do == "in" and gust > u["gust_in"]) else 1.0
        w.avoid[i] = .035

    def _others(self, me):
        """(a smaller clownfish that is too near it, a bigger one that is coming at it), or -1."""
        w, small, big = self.w, -1, -1
        mine = self.s["rank"][self.k]
        for j in w.rowers_of_tank[w.tank_of_body[self.i]]:
            if j == self.i or w.kind_of[j] != "clown":
                continue
            apart = w.X[j] - me
            gap = math.sqrt(apart @ apart)
            if gap < self.re["crowd_m"] and self.s["rank"][w.minds[j].k] < mine:
                small = j
            elif gap < self.re["yield_m"] and self.s["rank"][w.minds[j].k] > mine and (w.V[j] - w.V[self.i]) @ apart < -.05 * gap:
                big = j
        return small, big

    def _tang_near(self):
        w = self.w
        for j in w.rowers_of_tank[w.tank_of_body[self.i]]:
            if w.kind_of[j] == "tang" and np.linalg.norm(w.X[j] - w.nem_c[self.nem] - [0, .04, 0]) < self.re["guard_m"]:
                return j
        return -1


class TangMind(_Mind):
    """Rounds of the rock, picking at it; a lap to another part of the tank; hanging in open water; a stop at a cleaner shrimp. It keeps off
    the anemone, and gives way to a clownfish that comes at it."""

    def __init__(self, *a):
        super().__init__(*a)
        self.do, self.until, self.pecks, self.rock, self.way = "lap", 0.0, 0, -1, None
        self.target = self.w.X[self.i].copy()
        self.at, self.hover, self.shrimp, self.peck_until, self.give_up = None, None, -1, 0.0, 0.0
        self.half = .5 * np.interp(.42, self.s["body"]["s"], self.s["body"]["wide"]) * self.s["length"][self.k]

    def _spot(self, near=None):
        """A place on a rock to pick at, and where its nose hangs before it: off the anemone, off the other tang."""
        w, u, rng, k = self.w, self.u, self.rng, self.w.tank_of_body[self.i]
        rocks = w.rocks_of_tank[k]
        for _ in range(16):
            if near is not None and self.rock >= 0:
                m = self.rock
                way = _unit(self.way + rng.normal(size=3) * rng.uniform(*u["graze_next_m"]) / float(np.mean(w.sol_r[m])))
            else:
                m = int(rng.choice(rocks))
                way = _unit(rng.normal(size=3) + [0, .5, .6])
            if way[1] < -.15:
                continue
            at = w.sol_c[m] + w.sol_r[m] * way
            out = _unit(way / w.sol_r[m])
            hover = at + out * (u["graze_off_m"] + self.half + .25 * w.L[self.i])
            if not w.free(hover, k, .02) or any(np.linalg.norm(hover - c - [0, .04, 0]) < self.re["anemone_keep_m"] for c in w.nem_c[w.nem_k == k]):
                continue
            if any(j != self.i and w.kind_of[j] == "tang" and np.linalg.norm(w.target[j] - hover) < self.re["apart_m"] for j in w.rowers_of_tank[k]):
                continue
            self.rock, self.way = m, way
            return at, hover
        return None, None

    def _open(self, far=0.0):
        """Somewhere in open water, `far` metres off at least if there is such a place."""
        w, k = self.w, self.w.tank_of_body[self.i]
        lo, hi = w.box_lo[k], w.box_hi[k]
        for _ in range(20):
            p = self.rng.uniform(lo + [.08, .22, .06], hi - [.08, .10, .10])
            if _ < 12 and abs(p[0] - w.X[self.i, 0]) < far:
                continue
            if w.free(p, k, .05) and all(np.linalg.norm(p - c - [0, .04, 0]) > self.re["anemone_keep_m"] + .05 for c in w.nem_c[w.nem_k == k]):
                return p
        return w.X[self.i].copy()

    def _next(self, t, do=None):
        w, u, rng = self.w, self.u, self.rng
        if do is None:
            if w.night > .6 and self.ni.get("sleep"):
                do = "sleep"
            else:
                names = list(u["weights"])
                do = str(rng.choice(names, p=np.array([u["weights"][n] for n in names]) / sum(u["weights"].values())))
        self.give_up = t + u["give_up_s"]
        if do == "clean":
            k = w.tank_of_body[self.i]
            mine = [j for j in range(w.n_shrimp) if w.sh_tank[j] == k]
            if not mine:
                do = "graze"
            else:
                self.shrimp = int(rng.choice(mine))
        if do in ("graze", "sleep"):
            self.rock = -1
            self.at, self.hover = self._spot()
            if self.at is None:
                do = "hang"
            else:
                self.pecks = int(rng.integers(u["graze_pecks"][0], u["graze_pecks"][1] + 1)) if do == "graze" else 0
        if do == "lap":
            self.target, self.until = self._open(far=u["lap_m"]), t + rng.uniform(*u["lap_s"])
        elif do == "hang":
            self.target, self.until = self._open(), t + rng.uniform(*u["hang_s"])
        elif do == "clean":
            self.until = t + 3 * u["give_up_s"]
        self.do, self.arrived = do, False
        w.note(t, f"tang_{do}", self.i, quiet=do != "clean")

    def think(self, t, dt):
        w, i, u = self.w, self.i, self.u
        me, L = w.X[i], w.L[i]
        if self.asked:
            self._next(t, self.asked)
            self.asked = None
        pose, nose_to, hurry, avoid = 0.0, False, 1.0, .035
        # a clownfish coming at it, or a finger's sting: away
        for j in w.rowers_of_tank[w.tank_of_body[i]]:
            if w.kind_of[j] == "clown" and self.do != "flee":
                gap = me - w.X[j]
                d = float(np.linalg.norm(gap))
                if d < self.re["flee_m"] and (w.V[j] - w.V[i]) @ gap > .03 * d or (w.minds[j].do == "see off" and w.minds[j].foe == i and d < 2 * self.re["flee_m"]):
                    self._flee(t, gap / max(d, 1e-6))
        if w.stung[i] and self.do != "flee":
            c = w.nem_c[int(np.argmin([np.linalg.norm(c - me) for c in w.nem_c]))]
            self._flee(t, _unit(me - c))
        if self.do == "flee":
            hurry = 1.5
            if t > self.until:
                self._next(t)
        elif self.do in ("graze", "sleep"):
            if not self.arrived:
                self.target = self.hover
                if w.far[i] < .35 * L:
                    self.arrived, self.peck_until, self.pecking = True, t + self.rng.uniform(*u["peck_s"]), False
                    self.until = t + 1e9 if self.do == "sleep" else t
                elif t > self.give_up:
                    self._next(t)
            elif self.do == "sleep":
                self.target, pose = self.hover, .3
                if w.night < .4:
                    self._next(t)
            else:
                avoid, nose_to = 0.0, True
                if t > self.peck_until:                                   # a bite, then back off it, then another
                    self.pecking = not self.pecking
                    if self.pecking:
                        self.peck_until = t + u["peck_s"][0]
                        w.note(t, "tang_peck", i, quiet=True)
                    else:
                        self.pecks -= 1
                        self.peck_until = t + self.rng.uniform(*u["peck_s"])
                        if self.pecks <= 0:
                            if self.rng.uniform() < .75:                  # a hand's width on, on the same rock
                                at, hover = self._spot(near=True)
                                if at is not None:
                                    self.at, self.hover, self.arrived, self.give_up = at, hover, False, t + u["give_up_s"]
                                    self.pecks = int(self.rng.integers(u["graze_pecks"][0], u["graze_pecks"][1] + 1))
                                else:
                                    self._next(t)
                            else:
                                self._next(t)
                self.target = self.at if self.pecking else self.hover
        elif self.do == "clean":
            j = self.shrimp
            self.target = w.sh_pos[j] + w.sh_normal[j] * (u["clean_off_m"] + .5 * L * .3) + [0, .02, 0]
            avoid = .02
            if not self.arrived:
                if w.far[i] < .5 * L:
                    self.arrived, self.until = True, t + self.rng.uniform(*u["clean_s"])
                    w.note(t, "tang_cleaned", i, quiet=True)
                elif t > self.give_up + 2 * u["give_up_s"]:
                    self._next(t)
            else:
                pose = .7                                                 # it holds still, fins out, while the shrimp looks it over
                if t > self.until:
                    self._next(t)
        else:                                                             # a lap, or hanging in open water
            if t > self.until:
                self._next(t)
            elif self.do == "lap" and w.far[i] < .8 * L:                  # on along the tank, and back
                self.target = self._open(far=u["lap_m"])
        w.target[i], w.hurry[i], w.avoid[i], w.nose_to[i], w.pose[i] = self.target, hurry, avoid, nose_to, pose

    def _flee(self, t, away):
        w, k = self.w, self.w.tank_of_body[self.i]
        p = np.clip(w.X[self.i] + away * .25 + [0, .05, 0], w.box_lo[k] + .06, w.box_hi[k] - .06)
        self.do, self.until, self.target = "flee", t + self.re["flee_s"], p
        w.note(t, "tang_seen_off", self.i, quiet=True)


class MandarinMind(_Mind):
    """Hops and hovers over the rubble, pecking at it, never in open water; near its mate more often than not. At dusk the pair rises."""

    def __init__(self, *a):
        super().__init__(*a)
        self.do, self.until = "sit", self.rng.uniform(*self.u["hop_s"])
        self.at, self.out = self._ground(self.w.X[self.i], 0.0, .05)
        self.target, self.pecks, self.pecking, self.peck_until, self.give_up, self.next_rise = self.at.copy(), 0, False, 0.0, 0.0, self.rng.uniform(*self.u["rise_s"])
        self.high, self.up = None, 0.01

    def _ground(self, about, lo, hi):
        """A place on the rubble or the sand, between lo and hi metres from `about`; and the way up out of it."""
        w, rng, k = self.w, self.rng, self.w.tank_of_body[self.i]
        best = None
        for _ in range(14):
            a, r = rng.uniform(0, 6.28), rng.uniform(lo, hi)
            x, z = about[0] + r * np.cos(a), about[2] + r * np.sin(a)
            x, z = float(np.clip(x, w.box_lo[k, 0] + .05, w.box_hi[k, 0] - .05)), float(np.clip(z, w.box_lo[k, 2] + .05, w.box_hi[k, 2] - .04))
            y, out = w.ground(x, z, k)
            if y > w.origin[k, 1] + .24:                                  # the spire and the ledge are not its ground
                continue
            p = np.array([x, y, z])
            if any(j != self.i and w.kind_of[j] == "mandarin" and np.linalg.norm(w.target[j] - p) < self.re["apart_m"] for j in w.rowers_of_tank[k]):
                continue
            best = (p, out)
            break
        if best is None:
            y, out = w.ground(about[0], about[2], k)
            best = (np.array([about[0], y, about[2]]), out)
        return best

    def think(self, t, dt):
        w, i, u, rng = self.w, self.i, self.u, self.rng
        L = w.L[i]
        night = 1 - (1 - self.ni.get("hop", 1.0)) * w.night
        dusk = .25 < w.night < .75
        if self.asked:
            ask, self.asked = self.asked, None
            if ask == "rise":
                self._rise(t, lead=True)
            else:
                self.until = t
                self.do = "sit"
        if dusk and self.do == "sit" and t > self.next_rise:
            self._rise(t, lead=True)
        nose_to, hurry = False, 1.0
        belly = .5 * np.interp(.4, self.s["body"]["s"], self.s["body"]["tall"]) * L
        if self.do == "sit":                                              # on the rubble, its fins idling
            self.target = self.at + self.out * (belly + .004)
            if t > self.until and rng.uniform() < night:
                mate = w.mate[i]
                about = w.X[mate] if rng.uniform() < u["pair"] and np.linalg.norm(w.X[mate] - w.X[i]) > .5 * u["pair_m"] else w.X[i]
                self.at, self.out = self._ground(about, *u["hop_m"]) if about is w.X[i] else self._ground(about, .04, u["pair_m"])
                self.do, self.give_up, self.up = "hop", t + u["give_up_s"], rng.uniform(*u["hop_up_m"])
                w.note(t, "mandarin_hop", i, quiet=True)
            elif t > self.until:
                self.until = t + rng.uniform(*u["hop_s"])
        elif self.do == "hop":                                            # over the rubble to the next place, a little above it
            self.target = self.at + self.out * (belly + self.up)
            if w.far[i] < .45 * L or t > self.give_up:
                self.do, self.pecks, self.pecking, self.peck_until = "peck", int(rng.integers(u["pecks"][0], u["pecks"][1] + 1)), False, t + .2
        elif self.do == "peck":
            nose_to = True
            if t > self.peck_until:
                self.pecking = not self.pecking
                if self.pecking:
                    self.peck_until = t + u["peck_s"][0]
                    w.note(t, "mandarin_peck", i, quiet=True)
                else:
                    self.pecks -= 1
                    self.peck_until = t + rng.uniform(*u["peck_s"])
                    if self.pecks <= 0:
                        self.do, self.until = "sit", t + rng.uniform(*u["hop_s"])
            fwd = w.look[i] * [1, 0, 1]
            self.target = self.at + (fwd * .3 * L - [0, .2 * belly, 0] if self.pecking else self.out * (belly + .012))
        elif self.do == "rise":
            hurry = .6
            self.target = self.high
            if t > self.until:
                self.do, self.until = "sit", t + rng.uniform(*u["hop_s"])
                self.next_rise = t + rng.uniform(*u["rise_s"])
        w.target[i], w.hurry[i], w.avoid[i], w.nose_to[i], w.pose[i] = self.target, hurry, 0.0, nose_to, 0.0

    def _rise(self, t, lead):
        w, u, rng, i = self.w, self.u, self.rng, self.i
        k = w.tank_of_body[i]
        if lead:
            top = min(self.at[1] + rng.uniform(*u["rise_m"]), w.box_hi[k, 1] - .06)
            self.high = np.array([self.at[0], top, self.at[2]])
            mate = w.minds[w.mate[i]]
            if mate.do != "rise":                                         # its mate comes up beside it
                mate.high = self.high + [.035, -.005, .01]
                mate._rise(t, lead=False)
            w.note(t, "mandarin_rise", i)
        self.do, self.until = "rise", t + rng.uniform(*u["rise_hold_s"]) + 6.0
        self.next_rise = t + rng.uniform(*u["rise_s"])


class HorseMind(_Mind):
    """Holds on by its tail nearly all the time: turns on its hold to look about, bows its neck, snaps at a speck. Now and then lets go and
    swims, upright, to another perch."""

    def __init__(self, world, i, s, k, rng, h):
        super().__init__(world, i, s, k, rng)
        u = self.u
        self.h, self.perch = h, s["perch"][k]
        self.next_move, self.next_look, self.next_snap, self.next_bow = (rng.uniform(0, u[n][1]) for n in ("move_s", "look_s", "snap_s", "bow_s"))
        self.bow, self.bow_to, self.snap, self.curl, self.give_up, self.head, self.head_to = 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0
        self.do = "hold"

    def think(self, t, dt):
        w, h, u, rng = self.w, self.h, self.u, self.rng
        night_move, night_snap = (1 - (1 - self.ni.get(n, 1.0)) * w.night for n in ("move", "snap"))
        if self.asked:
            ask, self.asked = self.asked, None
            if ask == "move":
                self.next_move = t
                night_move = 1.0
            elif ask == "snap":
                self.next_snap = t
                night_snap = 1.0
        if w.grip[h] > .5:
            if self.do == "swim":
                self.do = "hold"
                w.note(t, "seahorse_held", self.i, quiet=True)
            self.curl = min(self.curl + dt / .6, 1.0)
            if t > self.next_look:
                w.wish[h] = w.wish[h] + rng.uniform(-u["look_turn"], u["look_turn"])
                self.head_to = rng.uniform(-1, 1)
                self.next_look = t + rng.uniform(*u["look_s"])
            if t > self.next_move:
                self.next_move = t + rng.uniform(*u["move_s"])
                if rng.uniform() < night_move:
                    self._let_go(t)
        else:
            self.curl = max(self.curl - dt / .5, 0.0)
            if t > self.give_up:                                          # it could not get there: the nearest free perch instead
                self._let_go(t, nearest=True)
        if t > self.next_bow:
            self.bow_to, self.next_bow = rng.uniform(-1, 1), t + rng.uniform(*u["bow_s"])
        self.bow += (self.bow_to - self.bow) * min(dt / 1.5, 1.0)
        self.head += (self.head_to - self.head) * min(dt / 1.0, 1.0)
        if t > self.next_snap:
            self.next_snap = t + rng.uniform(*u["snap_s"])
            if rng.uniform() < night_snap:
                self.snap = 1.0
                w.note(t, "seahorse_snap", self.i, quiet=True)
        self.snap = max(self.snap - dt / .2, 0.0)

    def _let_go(self, t, nearest=False):
        w, h, rng = self.w, self.h, self.rng
        k = w.tank_of_body[self.i]
        taken = {m.perch for m in w.minds if isinstance(m, HorseMind) and m is not self}
        free = [p for p in range(len(w.perches[k])) if p not in taken and p != self.perch]
        if not free:
            return
        tip = w.X[self.i] - [0, w.reach_h[h], 0]
        far = np.array([np.linalg.norm(w.perches[k][p] - tip) for p in free])
        if nearest:
            p = free[int(np.argmin(far))]
        else:
            p = free[int(rng.choice(len(free), p=(1 / (far + .15)) / (1 / (far + .15)).sum()))]
        self.perch = p
        w.target_h[h] = w.perches[k][p]
        w.grip[h] = 0.0
        self.do, self.give_up = "swim", t + self.u["give_up_s"]
        w.note(t, "seahorse_move", self.i)


class ShrimpMind(_Mind):
    """Stands on its ledge, rocking, feelers sweeping; shuffles a little; now and then walks to another ledge. It turns its feelers to a fish
    that is near, and walks to the edge of its ledge toward one that hangs close."""

    def __init__(self, world, i, s, k, rng, j):
        super().__init__(world, i, s, k, rng)
        u = self.u
        self.j, self.station = j, s["station"][k]
        self.next_shuffle, self.next_move = rng.uniform(0, u["shuffle_s"][1]), rng.uniform(.3, 1) * u["move_s"][1]
        self.feel, self.feel_to, self.next_feel = np.zeros(2), np.zeros(2), np.zeros(2)
        self.strength, self.give_up = 0.2, 0.0
        self.do = "stand"

    def think(self, t, dt):
        w, j, u, rng = self.w, self.j, self.u, self.rng
        k = w.sh_tank[j]
        night = 1 + (self.ni.get("shuffle", 1.0) - 1) * w.night
        if self.asked:
            ask, self.asked = self.asked, None
            if ask == "walk":
                self.next_shuffle = t
            else:
                self.next_move = t
        home = w.stations[k][self.station]
        # the nearest fish: it turns its feelers to it, rocks harder, and walks toward one that hangs close
        near, who = 9.0, -1
        for b in w.rowers_of_tank[k]:
            d = float(np.linalg.norm(w.X[b] - w.sh_pos[j]))
            if d < near:
                near, who = d, b
        noticed = near < self.re["notice_m"]
        if not w.sh_walking[j]:
            if self.do != "stand":
                self.do = "stand"
            if t > self.next_move:
                others = {m.station for m in w.minds if isinstance(m, ShrimpMind) and m is not self}
                free = [s for s in range(len(w.stations[k])) if s not in others and s != self.station]
                if free:
                    self.station = int(rng.choice(free))
                    w.sh_goal[j], w.sh_walking[j] = w.stations[k][self.station], True
                    self.do, self.give_up = "move", t + 90.0
                    w.note(t, "shrimp_move", self.i)
                self.next_move = t + rng.uniform(*u["move_s"])
            elif near < self.re["greet_m"] and np.linalg.norm(w.sh_pos[j] - home) < u["patch_m"] and rng.uniform() < 1.5 * dt:
                w.sh_goal[j] = w.sh_pos[j] + _unit(w.X[who] - w.sh_pos[j]) * .02
                w.sh_walking[j] = True
                self.do, self.give_up = "greet", t + 6.0
            elif t > self.next_shuffle:
                way = _unit(rng.normal(size=3))
                step = rng.uniform(*u["shuffle_m"])
                goal = w.sh_pos[j] + way * step
                if np.linalg.norm(goal - home) > u["patch_m"]:
                    goal = w.sh_pos[j] + _unit(home - w.sh_pos[j]) * step
                w.sh_goal[j], w.sh_walking[j] = goal, True
                self.do, self.give_up = "shuffle", t + 10.0
                self.next_shuffle = t + rng.uniform(*u["shuffle_s"]) / night
                w.note(t, "shrimp_walk", self.i, quiet=True)
        elif t > self.give_up:
            w.sh_walking[j] = False
        # the rocking, its own rhythm; the feelers, each wandering by itself
        self.strength += ((1.0 if noticed else .25) - self.strength) * min(dt / 1.0, 1.0)
        w.sh_rock[j, 1], w.sh_rock[j, 2] = self.strength, u["rock_hz"]
        for f in range(2):
            if t > self.next_feel[f]:
                self.feel_to[f] = rng.uniform(-1, 1) if not noticed else float(np.clip(.6 + rng.uniform(-.3, .3), -1, 1))
                self.next_feel[f] = t + rng.exponential(1 / u["feeler_hz"])
            self.feel[f] += (self.feel_to[f] - self.feel[f]) * min(dt / .5, 1.0)


# ---------------------------------------------------------------------------------------------------------------- the world

class World:
    dt = DT

    def __init__(self, scene_dir=None, seed: int = 0, views: list[dict] | None = None, night: float = 0.0, scene: Path | None = None):
        if scene is None:
            mine = Path(scene_dir) / SCENE.name if scene_dir else None
            scene = mine if mine is not None and mine.is_file() else SCENE
        self.cast = Cast(seed, scene)
        sc = self.scene = self.cast.scene
        self.seed, self.rng = seed, np.random.default_rng([seed, 2])
        self.tick, self.t, self.night = 0, 0.0, float(night)
        ph = sc["physics"]
        self.sub = int(ph["substeps"])
        self.h = DT / self.sub
        self.skin = float(ph["skin"])
        self.history, self.counts, self.teleported = [], {}, np.ones(self.cast.n, bool)
        self._tanks(sc, views)
        self._flows(sc)
        self._anemones(sc)
        self._solids()
        self._bodies(sc, ph)
        self._shrimps(sc)
        self._minds()
        self._args()
        for _ in range(30):                                               # half a second for everything to settle where it stands
            self._move()

    def __setstate__(self, d):                                            # a kept world (the film tool's): the velocities are a view of `xi` again
        self.__dict__.update(d)
        self.V = self.xi[:, :3]

    # ------------------------------------------------------------------------------------------------ the set

    def _tanks(self, sc, views):
        tanks = self.tanks = sc["tanks"]
        T = len(tanks)
        self.shells = [shell(t) for t in tanks]
        self.origin = origins(sc, views)
        self.box_lo, self.box_hi, self.bed = np.zeros((T, 3)), np.zeros((T, 3)), np.zeros((T, 3))
        c, r, tk, kind = [], [], [], []
        self.rocks_of_tank, self.perches, self.stations, self.soft = [], [], [], []
        for k, (t, s) in enumerate(zip(tanks, self.shells)):
            o = self.origin[k]
            self.box_lo[k] = o + [-s.width / 2, 0.0, -s.depth]
            self.box_hi[k] = o + [s.width / 2, s.water - .008, -.004]
            self.bed[k] = s.substrate[0], s.substrate[1] - s.substrate[0], s.depth
            rocks = []
            for q in t["solids"]:
                if q["kind"] == "plant":                                  # seaweed: animals pass through it
                    self.soft.append((k, o + q["at"], np.array(q["r"], float)))
                    continue
                at = np.array(q["at"], float)
                if q["shape"] == "p":
                    at, rad = at + [0, q["height"] / 2, 0], np.array([q["radius"], q["height"] / 2, q["radius"]])
                else:
                    rad = np.array(q["r"], float)
                if q["kind"] == "rock":
                    rocks.append(len(c))
                c.append(o + at), r.append(rad), tk.append(k), kind.append({"rock": ROCK, "coral": CORAL, "fan": FAN}[q["kind"]])
            self.rocks_of_tank.append(rocks)
            self.perches.append([o + np.array(p["at"], float) for p in t.get("perches", [])])
            self.stations.append(t.get("stations", []))
        self.n_set = len(c)                                               # the set's own solids; after them the anemones' columns, then the shrimps
        self._sol = [c, r, tk, kind]

    def _flows(self, sc):
        T = len(self.tanks)
        rng = np.random.default_rng([self.seed, 3])
        self.drift, self.par = np.zeros((T, 3)), np.zeros((T, 11))
        ne = max(t["flow"]["eddies"] for t in self.tanks)
        self.ek, self.ea, self.ew, self.ep = np.zeros((T, ne, 3)), np.zeros((T, ne, 3)), np.zeros((T, ne)), np.zeros((T, ne))
        self.sk, self.sa, self.sw, self.sp = np.zeros((T, 3, 3)), np.zeros((T, 3, 3)), np.zeros((T, 3)), np.zeros((T, 3))
        self.gust = np.full((T, 2, 4), -1e9)
        self.gust[:, :, 1:] = 0
        self.next_gust = np.zeros(T)
        for k, t in enumerate(self.tanks):
            f = t["flow"]
            n = f["eddies"]
            self.drift[k] = f["drift"]
            kk = _unit(rng.normal(size=(n, 3))) * (2 * np.pi / rng.uniform(*f["eddy_size"], n))[:, None]
            self.ek[k, :n] = kk
            self.ea[k, :n] = _unit(np.cross(kk, rng.normal(size=(n, 3)))) * rng.uniform(*f["eddy_speed"], n)[:, None]      # across k: nothing piles up
            self.ew[k, :n], self.ep[k, :n] = 2 * np.pi / rng.uniform(*f["eddy_period"], n), rng.uniform(0, 6.28, n)
            k2 = _unit(rng.normal(size=(3, 3))) * (2 * np.pi / rng.uniform(.05, .09, 3))[:, None]
            self.sk[k], self.sa[k] = k2, _unit(np.cross(k2, rng.normal(size=(3, 3))))
            self.sw[k], self.sp[k] = 2 * np.pi / rng.uniform(.25, .5, 3), rng.uniform(0, 6.28, 3)
            self.par[k, :6] = f["gust"], *f["gust_shape"], f["gust_cross"], f["shiver"]
            self.par[k, 9:] = f.get("gust_wide", 0.0), f.get("gust_rest", 1.0)      # a pump's jet: how wide, and its share far from its middle
            self.next_gust[k] = rng.uniform(*f["gust_first"])
        self.flow_rng = rng

    def _pump(self, k, now=False):
        """The pump's gusts, on the pump's own clock."""
        if not now and self.t < self.next_gust[k]:
            return False
        f, rng = self.tanks[k]["flow"], self.flow_rng
        down, up, fro = f["gust_spread"]
        way = _unit(np.array([-float(f["gust_from"]), rng.uniform(-down, up), rng.uniform(-fro, fro)]))
        self.gust[k, 0] = self.gust[k, 1]
        self.gust[k, 1] = self.t, *way
        self.next_gust[k] = self.t + rng.uniform(*f["gust_every"])
        self.note(self.t, "pump_gust", -1 - k)
        return True

    def gust_level(self, k) -> float:
        """0..1: how hard the pump blows at the middle of tank k now."""
        _, on, held, off = self.par[k, :4]
        best = 0.0
        for began in self.gust[k, :, 0]:
            age = self.t - began
            best = max(best, float(np.clip(age / on, 0, 1) if age < on + held else np.clip(1 - (age - on - held) / off, 0, 1)) if age >= 0 else 0.0)
        return best

    def _anemones(self, sc):
        sp = self.cast.by_name["anemone"]
        b = self.nem_body = sp["body"]
        rng = np.random.default_rng([self.seed, 4])
        n = int(b["points"])
        rows = [(k, a) for k, t in enumerate(self.tanks) for a in t.get("anemones", [])]
        if len(rows) != sp["count"]:
            raise ValueError(f"the tanks hold {len(rows)} anemones and the species row says {sp['count']}")
        A = len(rows)
        G = lambda *sh: np.zeros(sh)
        self.nem_c, self.nem_k, self.nem_lee, self.nem_size = G(A, 3), np.zeros(A, np.int64), G(A, 6), G(A)
        self.nem_Q = G(A, 3, 3)
        parts = {k: [] for k in ("x", "root", "rest", "L", "of", "K", "up", "kink", "A", "B", "kd", "kl", "e", "cw", "cp", "ca", "rad")}
        self.nem_strands, s0 = [], 0
        for a, (k, row) in enumerate(rows):
            size, disc, s = float(row["size"]), float(row["disc"]), int(row["fingers"])
            c = self.origin[k] + np.array(row["at"], float)
            self.nem_c[a], self.nem_k[a], self.nem_size[a] = c, k, size
            tip, turn = np.radians(row.get("tilt", [0, 0]))                # the way the disc faces: tipped off upright toward the glass, and that turned to the right
            axis = np.array([np.sin(tip) * np.sin(turn), np.cos(tip), np.sin(tip) * np.cos(turn)])
            side = np.array([np.cos(turn), 0, -np.sin(turn)])
            Q = np.stack([side, axis, np.cross(side, axis)], 1)           # the disc's own right, up and front, in the world
            self.nem_Q[a] = Q
            self.nem_lee[a] = b["lee_height"] * size, b["lee_radius"] * (.4 + .6 * size), b["lee_least"], *axis
            self._sol[0].append(c - .62 * disc * axis), self._sol[1].append(np.array([disc, .60 * disc, disc])), self._sol[2].append(k), self._sol[3].append(COLUMN)
            crown = HC.crown(np.random.default_rng(int(row["crown_seed"])), s, disc, row.get("tilt", [0, 0]))     # the same crown the mesh is made from
            root, rest, out, rho, length, rad = c + crown["root"], crown["rest"], crown["out"], crown["rho"], crown["len"], crown["rad"]
            L = length / (n - 1)
            kink = rng.normal(size=(s, n - 1, 3)) * .06                   # no finger is straight: each joint's own small set,
            own = rng.normal(size=(s, 3)) + np.array([0, .7, 0]) - .8 * out * (1 - crown["apron"][:, None])      # and each finger's own lasting curve: the long ones lean in over the hollow
            own = _unit(own - (own * rest).sum(1, keepdims=True) * rest) * rng.uniform(.05, .20, (s, 1))
            kink += own[:, None] * np.linspace(.5, 1.5, n - 1)[None, :, None]
            kd = .5 * W.RHO * b["cd"] * 2 * rad * L                       # a piece's drag, newtons per (m/s)^2
            kl = b["linear"] * L / .01
            count = n - 1 - np.arange(n - 1)                              # the pieces beyond each joint
            s3 = np.array([(np.arange(1, q + 1) ** 3).sum() for q in count], float)
            s2 = np.array([(np.arange(1, q + 1) ** 2).sum() for q in count], float)
            e1 = _unit(np.cross(rest, [0.0, 1.0, .3]))
            parts["x"].append(root[:, None] + rest[:, None] * (np.arange(n)[None, :, None] * L[:, None, None]))
            parts["root"].append(root), parts["rest"].append(rest), parts["L"].append(L), parts["of"].append(np.full(s, a)), parts["rad"].append(rad)
            parts["K"].append(b["joint_nm"] * (rad / .004) ** 3 * crown["soft"])          # a thin finger is much limper
            parts["up"].append(crown["up"])
            parts["kink"].append(kink)
            parts["A"].append((kd * L ** 3)[:, None] * s3[None]), parts["B"].append((kl * L ** 2)[:, None] * s2[None])
            parts["kd"].append(kd), parts["kl"].append(kl)
            parts["e"].append(np.stack([e1, np.cross(rest, e1)], 1))
            parts["cw"].append(2 * np.pi * rng.uniform(*b["curl_hz"], (s, 2))), parts["cp"].append(rng.uniform(0, 6.28, (s, 2)))
            parts["ca"].append((b["curl"][0] - b["curl"][1] * rho)[:, None] * rng.uniform(.6, 1.3, (s, 2)))
            self.nem_strands.append((s0, s0 + s))
            s0 += s
        cat = lambda k, sh: np.ascontiguousarray(np.concatenate(parts[k])) if parts[k] else np.zeros(sh)
        self.nx, self.nroot, self.nrest, self.nL = cat("x", (0, n, 3)), cat("root", (0, 3)), cat("rest", (0, 3)), cat("L", (0,))
        self.nof, self.nK, self.nup, self.nkink = cat("of", (0,)).astype(np.int64), cat("K", (0,)), cat("up", (0, 3)), cat("kink", (0, n - 1, 3))
        self.nA, self.nB, self.nkd, self.nkl, self.ne = cat("A", (0, n - 1)), cat("B", (0, n - 1)), cat("kd", (0,)), cat("kl", (0,)), cat("e", (0, 2, 3))
        self.ncw, self.ncp, self.nca, self.nrad = cat("cw", (0, 2)), cat("cp", (0, 2)), cat("ca", (0, 2)), cat("rad", (0,))
        S = len(self.nx)
        self.nprof = np.linspace(1.0, .6, n - 1)                          # a little softer toward the tip
        self.ncarry, self.ntouch, self.nwat = G(S, n - 1, 3), np.zeros((S, n - 1), bool), G(S, n - 1, 3)
        self.nem_open, self.nem_hit, self.nem_touched, self.nem_side = np.ones(A), G(A), G(A), np.ones(A)
        cell = float(b["shelter_cell"])
        self.cell = np.full(A, cell)
        reach = .22
        self.grid_lo = self.nem_c - np.array([reach, .08, reach]) * np.maximum(self.nem_size, .5)[:, None] if A else G(0, 3)
        self.grid = G(max(A, 1), int(2 * reach / cell) + 1, int(.30 / cell) + 1, int(2 * reach / cell) + 1)
        if A:
            self.cell = cell * np.maximum(self.nem_size, .5)
        self.grid_raw = np.zeros_like(self.grid)
        self.shelter = np.full(A, float(b["shelter"]))
        self.glass_z = np.array([self.box_hi[k, 2] - .004 for k in self.nem_k], float)

    def _solids(self):
        """All the solids as arrays: the set's, the anemones' columns, and a row for each shrimp (a fish cannot swim through one)."""
        c, r, tk, kind = self._sol
        self.n_shrimp = sum(s["count"] for s in self.cast.species if s["make"] == "walker")
        self.sh_solid = len(c)
        for s in self.cast.species:
            if s["make"] == "walker":
                for k in range(s["count"]):
                    c.append(np.array([0.0, -50.0, 0.0])), r.append(np.full(3, .3 * s["length"][k])), tk.append(int(s["tank"])), kind.append(SHRIMP)
        self.sol_c, self.sol_r = np.array(c, float).reshape(-1, 3), np.array(r, float).reshape(-1, 3)
        self.sol_tank, self.sol_kind = np.array(tk, np.int64), np.array(kind, np.int64)
        self.slot_info = {slot: (s, k) for slot, s, k in self.cast.rows()}

    def _bodies(self, sc, ph):
        """Every swimming body: the rowers (clownfish, tangs, mandarin fish) first, then the seahorses. One Pieces, one Swim."""
        cast = self.cast
        rowers = [(slot, s, k) for slot, s, k in cast.rows() if s["make"] == "rower"]
        horses = [(slot, s, k) for slot, s, k in cast.rows() if s["make"] == "upright"]
        F, H = len(rowers), len(horses)
        self.F, self.H = F, H
        self.slot_of_body = np.array([r[0] for r in rowers + horses], np.int64)
        self.kind_of = [r[1]["name"] for r in rowers + horses]
        self.tank_of_body = np.array([r[1]["tank"] for r in rowers + horses], np.int64)
        owner = np.concatenate([np.repeat(np.arange(F), PER), np.repeat(F + np.arange(H), HP)]).astype(np.int64)
        p = self.p = W.Pieces(owner)
        E = len(owner)
        self.L = np.array([s["length"][k] for _, s, k in rowers], float)
        self.kin, self.fin_at, self.fin_len, self.fin_wide = np.zeros((F, 10)), np.zeros(F, np.int64), np.zeros(F), np.zeros(F)
        self.power, self.lie, self.rollf, self.trim = np.zeros((F, 2)), np.zeros((F, 2)), np.zeros(F), np.zeros((F, 2))
        half = np.zeros((E, 3))
        solid = np.zeros(E, bool)
        mass, sink, righting = np.zeros(F + H), np.zeros(F + H), np.zeros(F + H)
        self.spines, X, R = [], np.zeros((F + H, 3)), np.tile(np.eye(3), (F + H, 1, 1))
        i0 = 0
        for s in [s for s in cast.species if s["make"] == "rower"]:
            n, b, mv = s["count"], s["body"], s["moves"]
            if not n:
                continue
            depth, wide, tall = (np.interp(STA, b["s"], b[q]) for q in ("depth", "wide", "tall"))
            Ls = np.array(s["length"][:n], float)
            sp = W.Spine(p, slice(i0 * PER, (i0 + n) * PER), n, Ls, tuple(b["wave"]), b["pivot"], b["wavelength"], STA, depth, wide, tall,
                         drag=b["drag"], cross=b["cross"], fins=[(float(STA[b["fin_at"]]), 0.0, 0.0, 1e-9, 0.0)])
            sp.phase[:] = self.rng.uniform(0, 1, n)
            self.spines.append((sp, slice(i0, i0 + n)))
            for f in range(n):
                i = i0 + f
                e0 = i * PER
                area, chord = b["fin_area"] * Ls[f] ** 2, .13 * Ls[f]
                for side in (0, 1):                                       # the side fins, which row: the motion stage's own two pieces
                    j = e0 + NS + side
                    p.mn[j] = W.RHO * np.pi / 4 * chord ** 2 * b["fin_len"] * Ls[f] * .5
                    p.kn[j] = .5 * W.RHO * 1.2 * area                     # a plate broadside
                    p.kt[j] = .5 * W.RHO * .02 * 2 * area
                    p.ln[j] = .5 * W.RHO * 2.0 * area                     # and a small wing when it is held edge on to the flow at an angle
                half[e0:e0 + NS] = np.stack([wide / 2, .45 * depth, np.full(NS, .07)], 1) * Ls[f] + [.0035, .0035, 0]
                solid[e0:e0 + NS] = True
                mass[i] = sp.mass[f]
                sink[i], righting[i] = mass[i] * W.G * b["heavy"], mass[i] * W.G * b["metacentre"] * Ls[f]
                self.power[i] = (.5 * W.RHO * b["soft_fin_area"] * Ls[f] ** 2 * b["soft_fin_ms"] ** 2, .5 * W.RHO * 1.2 * area * b["side_fin_ms"] ** 2)
                self.kin[i] = mv["most_bl"], mv["hurry_bl"], *mv["beat_hz"], *mv["strength"], mv["lean_most"], mv["nose_most"], mv["bend_most"], mv["turn_effort"]
                self.fin_at[i], self.fin_len[i], self.fin_wide[i] = b["fin_at"], b["fin_len"], np.interp(STA[b["fin_at"]], b["s"], b["wide"])
            i0 += n
        # where each rower begins: the clownfish at their anemone, the tangs in open water, the mandarin fish on the rubble
        for i, (slot, s, k) in enumerate(rowers):
            tk = s["tank"]
            o, sh = self.origin[tk], self.shells[tk]
            if s["name"] == "clown" and len(self.nem_c):
                c = self.nem_c[int(np.argmax(self.nem_size * (self.nem_k == tk)))]
                X[i] = c + [(-.03, .07, -.12)[k % 3], .09 + .05 * k, (.02, -.02, .03)[k % 3]]
            elif s["name"] == "mandarin":
                x, z = o[0] + (-.14, .18, -.4)[k % 3], o[2] + (-.16, -.28, -.2)[k % 3]
                X[i] = x, self.ground(x, z, tk)[0] + .03, z
            else:
                X[i] = o + [(.10, .30, -.1)[k % 3], (.40, .50, .45)[k % 3], (-.28, -.35, -.2)[k % 3]]
            a = self.rng.uniform(0, 6.28)
            R[i] = [[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]]
        # the seahorses: upright bodies of a few pieces
        self.hk, self.reach_h = np.zeros((H, 8)), np.zeros(H)
        self.grip, self.perch, self.target_h, self.wish = np.ones(H), np.zeros((H, 3)), np.zeros((H, 3)), np.zeros(H)
        self.yawf, self.effort, self.phase_h, self.felt_h = np.zeros(H), np.zeros((H, 3)), np.zeros((H, 2)), np.zeros((H, 3))
        self.Lh = np.array([s["length"][k] for _, s, k in horses], float)
        for h, (slot, s, k) in enumerate(horses):
            b, Lh, i = s["body"], s["length"][k], F + h
            m = b["mass_g_at_13cm"] / 1000 * (Lh / .13) ** 3
            wide, deep = b["trunk_wide"] * Lh, b["trunk_deep"] * Lh
            e0 = F * PER + h * HP
            # (place in the body: right, up, back), its share of the mass, its length, its width and depth as shares of the trunk's.
            # Each piece is an upright cylinder: its length `t` is the body's up, `n` to the right, `b` to the back.
            parts = (((0, .40, -.06), .15, .12, .8, 1.3), ((0, .27, 0), .28, .14, 1.0, 1.0), ((0, .12, .01), .30, .16, 1.0, 1.0),
                     ((0, -.03, 0), .15, .14, .6, .6), ((0, -.16, -.02), .09, .13, .4, .4), ((0, -b["reach_bl"], -.03), .03, .08, .3, .3))
            for q, (at, share, long_, fw, fd) in enumerate(parts):
                j = e0 + q
                ln, w_, d_ = long_ * Lh, wide * fw, deep * fd
                p.r[j] = np.array(at) * Lh
                p.t[j], p.n[j], p.b[j] = (0, 1, 0), (1, 0, 0), (0, 0, 1)
                p.mu[j] = m * share
                p.mn[j], p.mb[j] = W.RHO * np.pi / 4 * d_ ** 2 * ln, W.RHO * np.pi / 4 * w_ ** 2 * ln      # the water it moves with it, sideways and fore and aft
                p.kn[j], p.kb[j] = .5 * W.RHO * 1.1 * d_ * ln, .5 * W.RHO * 1.1 * w_ * ln
                p.kt[j] = .5 * W.RHO * (.02 * np.pi * (w_ + d_) / 2 * ln + (.9 * np.pi / 4 * w_ * d_ if q in (0, 5) else 0.0))     # up and down: its skin, and its two ends
                p.iroll[j] = m * share * (w_ ** 2 + d_ ** 2) / 16 + W.RHO * np.pi / 128 * d_ ** 4 * ln
                p.kroll[j] = .5 * W.RHO * 1.1 * d_ ** 4 / 32 * ln + 2e-9
                half[j] = w_ / 2 + .002, d_ / 2 + .002, ln / 2            # across, front to back, along its length
                solid[j] = True
            apart = .05 * Lh
            p.r[e0 + 6], p.r[e0 + 7] = (-apart, .36 * Lh, -.02 * Lh), (apart, .36 * Lh, -.02 * Lh)
            mass[i] = m
            sink[i], righting[i] = 0.0, m * W.G * b["metacentre"] * Lh
            meff = 2.2 * m
            om = 2 * np.pi * b["tether_hz"]
            self.hk[h] = (.5 * W.RHO * 1.0 * b["fin_area"] * Lh ** 2, b["fin_hz"] * b["fin_wave_bl"] * Lh, b["pect_n"] * (Lh / .13) ** 2, meff * om ** 2,
                          2 * .7 * meff * om, apart, s["urges"]["arrive_m"], b["fin_hz"])
            self.reach_h[h] = b["reach_bl"] * Lh
            self.perch[h] = self.perches[s["tank"]][s["perch"][k]]
            self.target_h[h] = self.perch[h]
            a = self.rng.uniform(-.8, .8)                                 # facing the room, more or less
            self.wish[h] = np.pi - a
            R[i] = [[-np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, -np.cos(a)]]
            X[i] = self.perch[h] + [0, self.reach_h[h], 0] - R[i] @ np.array([0, 0, -.03 * Lh])
        self.swim = W.Swim(p, X, R, sink=sink, righting=righting)
        self.X, self.R, self.xi = self.swim.X, self.swim.R, self.swim.xi
        self.V = self.xi[:, :3]
        self.mass = mass
        self.solid = solid
        self.solid_ix = np.where(solid, np.cumsum(solid) - 1, -1).astype(np.int64)
        self.fhalf = np.ascontiguousarray(half[solid])
        C = int(solid.sum())
        self.fc, self.fa, self.fu, self.ft, self.fv, self.fwas = (np.zeros((C, 3)) for _ in range(6))
        self.first_piece = np.ascontiguousarray(p.first, np.int64)
        self.n_piece = np.array([PER] * F + [HP] * H, np.int64)
        self.tank_of_piece = self.tank_of_body[owner]
        self.reach = np.concatenate([.62 * self.L + .02, .5 * self.Lh + .02])
        self.closing = np.array([ph["touch_ms2"], ph["touch_out_ms"]], float)
        self.push = np.zeros((E, 3))
        self.nearest = np.full(F + H, 9.0)
        # the rowers' own state
        z = lambda *sh: np.zeros(sh)
        self.hz, self.amp = self.kin[:, 2].copy(), self.kin[:, 4].copy()
        self.bend, self.arch, self.lean, self.flare, self.beat = z(F), z(F), z(F), z(F), self.rng.uniform(0, 1, F)
        self.row, self.tilt, self.fin = z(F, 2), z(F, 2), z(F, 2, 3, 3)
        self.holding, self.nose_to = np.zeros(F, bool), np.zeros(F, bool)
        self.look = np.ascontiguousarray(-self.R[:F, :, 2])
        self.turning, self.speed, self.tipf, self.thru, self.felt, self.far = z(F), z(F), z(F), z(F), z(F, 3), np.full(F, 9.0)
        self.target, self.hurry, self.avoid, self.pose = self.X[:F].copy(), np.ones(F), np.full(F, .035), z(F)
        self.stung = np.zeros(F + H, bool)
        T = len(self.tanks)
        self.rowers_of_tank = [[i for i in range(F) if self.tank_of_body[i] == k] for k in range(T)]
        self.mate = np.arange(F)
        for i in range(F):                                                # the other of its own kind in its tank, if there is one
            same = [j for j in self.rowers_of_tank[self.tank_of_body[i]] if j != i and self.kind_of[j] == self.kind_of[i]]
            if same:
                self.mate[i] = same[0]
        # the fishes' stations that the fingers feel: every rower's, in the anemones' tanks
        self.nfish0 = int(solid[:F * PER].sum())
        self.fclown = np.array([self.kind_of[o] == "clown" for o in owner[:F * PER][solid[:F * PER]]], bool)
        self.fpush = np.zeros((self.nfish0, 3))
        self.first_step = True

    def _shrimps(self, sc):
        cast = self.cast
        rows = [(slot, s, k) for slot, s, k in cast.rows() if s["make"] == "walker"]
        n = len(rows)
        z = lambda *sh: np.zeros(sh)
        self.sh_slot = np.array([r[0] for r in rows], np.int64)
        self.sh_tank = np.array([r[1]["tank"] for r in rows], np.int64)
        self.sh_pos, self.sh_head, self.sh_vel, self.sh_goal, self.sh_normal = z(n, 3), z(n, 3), z(n, 3), z(n, 3), z(n, 3)
        self.sh_on, self.sh_walking, self.sh_gait, self.sh_rock, self.sh_hold = np.zeros(n, np.int64), np.zeros(n, bool), z(n), z(n, 3), z(n)
        self.sh_wk, self.sh_L = z(n, 5), z(n)
        # the stations as places in the world, on their rocks
        for k, t in enumerate(self.tanks):
            places = []
            for st in self.stations[k]:
                m = self.rocks_of_tank[k][0] if st["rock"] >= len(t["solids"]) else self._solid_index(k, st["rock"])
                places.append((m, self.sol_c[m] + self.sol_r[m] * _unit(np.array(st["way"], float))))
            self.station_rock = getattr(self, "station_rock", {})
            self.station_rock[k] = [m for m, _ in places]
            self.stations[k] = [q for _, q in places]
        for j, (slot, s, k) in enumerate(rows):
            tk, mv = s["tank"], s["moves"]
            st = s["station"][k]
            self.sh_pos[j], self.sh_on[j] = self.stations[tk][st], self.station_rock[tk][st]
            self.sh_goal[j] = self.sh_pos[j]
            self.sh_head[j] = _unit(np.array([self.rng.normal(), 0, 1.0]))          # facing the room, more or less
            self.sh_normal[j] = 0, 1, 0
            self.sh_L[j] = s["length"][k]
            self.sh_wk[j] = mv["walk_m_s"], mv["push_s"], mv["stride_bl"], mv["grip"], s["length"][k]
        self.sol_c[self.sh_solid:] = self.sh_pos + [0, 1, 0] * (.3 * self.sh_L)[:, None]
        # the solids a finger can reach, for each anemone
        A = len(self.nem_c)
        near = np.full((max(A, 1), 8), -1, np.int64)
        for a in range(A):
            q = 0
            for m in range(self.sh_solid):
                reach = .13 * max(self.nem_size[a], .5) + .01
                if self.sol_tank[m] == self.nem_k[a] and self.sol_kind[m] != FAN and np.linalg.norm((self.sol_c[m] - self.nem_c[a]) / (self.sol_r[m] + reach)) < 1 and q < 8:
                    near[a, q] = m
                    q += 1
        self.nem_near = near

    def _solid_index(self, k, number):
        """The world's number of the `number`-th solid of tank k's list (seaweed is not a solid)."""
        m = sum(1 for kk, t in enumerate(self.tanks[:k]) for q in t["solids"] if q["kind"] != "plant")
        m += sum(1 for q in self.tanks[k]["solids"][:number] if q["kind"] != "plant")
        return m

    def _minds(self):
        cast, F = self.cast, self.F
        self.minds, self.mind_of_slot = [], {}
        make = {"clown": ClownMind, "tang": TangMind, "mandarin": MandarinMind}
        body = {int(s): b for b, s in enumerate(self.slot_of_body)}
        h = j = 0
        for slot, s, k in cast.rows():
            rng = np.random.default_rng([self.seed, 5, slot])
            if s["make"] == "rower":
                m = make[s["name"]](self, body[slot], s, k, rng)
            elif s["make"] == "upright":
                m = HorseMind(self, body[slot], s, k, rng, h)
                h += 1
            elif s["make"] == "walker":
                m = ShrimpMind(self, slot, s, k, rng, j)
                j += 1
            else:
                continue
            m.slot = slot
            self.mind_of_slot[slot] = m
        self.minds = [self.mind_of_slot[int(s)] for s in self.slot_of_body] + [m for m in self.mind_of_slot.values() if isinstance(m, ShrimpMind)]
        self.every = [1 if isinstance(m, ClownMind) else 3 if isinstance(m, (TangMind, MandarinMind)) else 2 for m in self.minds]

    def _args(self):
        """The arrays the compiled loops take, gathered once: all of them are changed in place."""
        p = self.p
        flow = (self.drift, self.ek, self.ea, self.ew, self.ep, self.sk, self.sa, self.sw, self.sp, self.gust, self.par,
                self.nem_k, self.nem_c, self.nem_lee, self.grid, self.grid_lo, self.cell, self.shelter)
        for k in range(len(self.tanks)):                                 # the pump stands so that its jet's middle passes over the tank's first anemone
            here = np.flatnonzero(self.nem_k == k)
            if len(here):
                self.par[k, 6:9] = self.nem_c[here[0]] + [0, .04, 0] - self.origin[k]
        self._flow_args = (self.origin,) + flow
        self._steer_args = (self.X, self.R, self.xi, self.L, self.kin, self.target, self.hurry, self.avoid, self.nose_to, self.pose, self.look, self.turning,
                            self.speed, self.tipf, self.thru, self.felt, self.hz, self.amp, self.bend, self.arch, self.lean, self.flare, self.row, self.tilt,
                            self.holding, self.far, self.lie, self.rollf, self.trim, self.tank_of_body, self.sol_c, self.sol_r, self.sol_tank, self.box_lo,
                            self.box_hi, self.origin) + flow
        b = self.nem_body
        self._phys_args = (p.owner, self.tank_of_piece, self.tank_of_body, self.X, self.R, self.xi, p.r, p.t, p.n, p.b, self.solid, self.solid_ix,
                           self.first_piece, self.n_piece, self.reach, self.fwas)
        self._phys_args2 = (self.fc, self.fa, self.fu, self.ft, self.fhalf, self.fv, self.closing, p.mu, p.mn, p.mb, p.iroll, p.kroll, p.kroll.copy(), self.skin, self.push, self.nearest,
                            self.L, self.hz, self.beat, self.row, self.tilt, self.flare, self.fin_at, self.fin_len, self.fin_wide, self.fin,
                            self.sol_c, self.sol_r, self.sol_tank, self.box_lo, self.box_hi, self.bed, self.origin,
                            self.nx, self.nroot, self.nrest, self.nL, self.nem_open, self.nof, self.nK, self.nprof, self.nup, self.nkink, self.nA, self.nB,
                            self.nkd, self.nkl, self.ne, self.ncw, self.ncp, self.nca, self.ncarry, self.ntouch, self.nem_hit, self.nem_near, self.glass_z,
                            float(b["stick"]), self.nfish0, self.fclown, self.fpush, self.stung, self.nwat, self.nem_k, self.nem_side, self.grid_raw,
                            min(DT / .12, 1.0),
                            self.grip, self.perch, self.target_h, self.wish, self.yawf, self.effort, self.phase_h, self.hk, self.felt_h) + flow
        self._walk_args = (self.sh_pos, self.sh_on, self.sh_head, self.sh_vel, self.sh_goal, self.sh_walking, self.sh_wk, self.sh_gait, self.sh_normal,
                           self.sh_hold, self.sh_tank, self.sol_c, self.sol_r, self.sol_tank, self.sol_kind, self.box_lo, self.box_hi, self.bed, self.origin) + flow[:11]
        self._flow_out = np.zeros((len(p.owner), 3))
        self.tp = 0.0                                                     # the physics' own clock

    # ------------------------------------------------------------------------------------------------ what a mind may ask of its tank

    def free(self, pt, k, margin) -> bool:
        """Is this place open water of tank k: inside the glass, above the sand, under the surface, clear of rock by `margin`."""
        lo, hi = self.box_lo[k], self.box_hi[k]
        if not (lo[0] + .05 < pt[0] < hi[0] - .05 and lo[2] + .05 < pt[2] < hi[2] - .035 and pt[1] < hi[1] - .04):
            return False
        if pt[1] < self.floor(pt[2], k) + .03:
            return False
        return _deepest(pt[0], pt[1], pt[2], k, margin, self.sol_c, self.sol_r, self.sol_tank)[0] == 0

    def floor(self, z, k) -> float:
        """The sand's height in the world at depth z of tank k."""
        return float(self.origin[k, 1] + self.bed[k, 0] + self.bed[k, 1] * np.clip(-(z - self.origin[k, 2]) / self.bed[k, 2], 0, 1))

    def ground(self, x, z, k):
        """The top of whatever lies under (x, z) in tank k, rock or sand: its height, and the way up out of it."""
        y, out = self.floor(z, k), np.array([0.0, 1.0, 0.0])
        for m in self.rocks_of_tank[k]:
            c, r = self.sol_c[m], self.sol_r[m]
            q = ((x - c[0]) / r[0]) ** 2 + ((z - c[2]) / r[2]) ** 2
            if q < 1:
                top = c[1] + r[1] * math.sqrt(1 - q)
                if top > y:
                    y = top
                    out = _unit(np.array([(x - c[0]) / r[0] ** 2, (top - c[1]) / r[1] ** 2, (z - c[2]) / r[2] ** 2]))
        return y, out

    def note(self, t, what, who, quiet=False):
        """Something happened: counted always; kept in the history unless it is an everyday thing."""
        self.counts[what] = self.counts.get(what, 0) + 1
        if not quiet:
            self.history.append((round(t, 1), what, int(who)))
            del self.history[:-60]

    # ------------------------------------------------------------------------------------------------ a tick

    def _water_pieces(self, at):
        _water(np.ascontiguousarray(at), self.tp, self.tank_of_piece, self._flow_out, *self._flow_args)
        return self._flow_out

    def _move(self):
        h = self.h
        for n in range(self.sub):
            self.tp += h
            _steer(h, self.tp, *self._steer_args)
            for sp, at in self.spines:
                sp.amp[:], sp.bend[:], sp.arch[:], sp.lean[:] = self.amp[at], self.bend[at], self.arch[at], self.lean[at]
                sp.beat(self.hz[at], h)
            _physics(h, self.tp, n == 0, DT, self.trim, self.power, *self._phys_args, self.first_step, *self._phys_args2)
            self.first_step = False
            self.swim.step(h, water=self._water_pieces, push=self.push)
        _walk(DT, self.tp, *self._walk_args)
        n = self.n_shrimp
        if n:                                                             # a shrimp is something a fish cannot swim through
            self.sol_c[self.sh_solid:] = self.sh_pos + self.sh_normal * (.3 * self.sh_L)[:, None]
            self.sh_rock[:, 0] += self.sh_rock[:, 2] * DT                 # its rocking's own rhythm

    def _slow(self, dt):
        """The anemones' openness: drawn in by the dark and by the touch of anything that is no clownfish."""
        u, ni = self.cast.by_name["anemone"]["urges"], self.cast.by_name["anemone"]["night"]
        for a in range(len(self.nem_c)):
            hit = self.nem_hit[a] > 0
            self.nem_touched[a] += ((1.0 - self.nem_touched[a]) * min(dt / u["touch_in_s"], 1.0)) if hit else -self.nem_touched[a] * min(dt / u["touch_out_s"], 1.0)
            want = 1 - ni["shut"] * self.night - u["touch_shut"] * self.nem_touched[a] * (1 - ni["shut"] * self.night)
            self.nem_open[a] += float(np.clip(want - self.nem_open[a], -dt / .4, dt / 2.0))

    def step(self) -> None:
        self.tick += 1
        self.t = self.tick * DT
        for k in range(len(self.tanks)):
            self._pump(k)
        for n, m in enumerate(self.minds):
            e = self.every[n]
            if (self.tick + n) % e == 0:
                m.think(self.t, e * DT)
        self.stung[:] = False
        self._move()
        if self.tick % 6 == 0:
            self._slow(6 * DT)

    # ------------------------------------------------------------------------------------------------ the interface

    def event(self, name: str) -> bool:
        """`<species>_<what>`: the first animal of that species that is free does it now. `pump_gust`: every tank's pump gusts now."""
        if name not in EVENTS:
            raise ValueError(f"no event {name!r}: one of {', '.join(EVENTS)}")
        species, do = name.split("_", 1)
        if species == "pump":
            self.note(self.t, "asked_" + name, -1)
            return all([self._pump(k, now=True) for k in range(len(self.tanks))])
        for m in self.minds:
            if m.s["name"] != species or m.asked:
                continue
            if species == "clown" and m.do != "in":
                continue
            if species == "tang" and m.do == "flee":
                continue
            if species == "seahorse" and do == "move" and self.grip[m.h] < .5:
                continue
            if species == "shrimp" and self.sh_walking[m.j]:
                continue
            if species == "mandarin" and m.do != "sit":
                continue
            m.asked = do
            self.note(self.t, "asked_" + name, getattr(m, "slot", -1))
            return True
        return False

    def set_night(self, level: float) -> None:
        self.night = float(np.clip(level, 0, 1))

    def fingers(self):
        """Every anemone's fingers as they lie now: (strands, points, 3) world metres, each strand's radius, and which anemone it is of."""
        return self.nx, self.nrad, self.nof

    def animals(self) -> list[dict]:
        """Every animal now, for the counts, the films and the tests: its slot, kind, tank, middle, axes, length, what it is doing, and its
        body as balls (middles n x 3, radii n) that stand for its outline."""
        out, F = [], self.F
        for b in range(F + self.H):
            e0, n = self.first_piece[b], self.n_piece[b]
            ix = self.solid_ix[e0:e0 + n]
            ix = ix[ix >= 0]
            c, u, half = self.fc[ix], self.fu[ix], self.fhalf[ix]
            rad = np.minimum(half[:, 0], half[:, 1])
            span = np.maximum(half[:, 1] - rad, 0)[:, None]
            balls = np.concatenate([c, c + u * span, c - u * span]) if b < F else c
            radii = np.tile(rad, 3) if b < F else rad
            m = self.minds[b]
            out.append({"slot": int(self.slot_of_body[b]), "kind": self.kind_of[b], "tank": int(self.tank_of_body[b]), "pos": self.X[b].copy(), "axes": self.R[b].copy(),
                        "length": float(self.L[b] if b < F else self.Lh[b - F]), "do": m.do, "balls": balls, "radii": radii - (.0035 if b < F else .002)})
        for j in range(self.n_shrimp):
            m = next(q for q in self.minds if isinstance(q, ShrimpMind) and q.j == j)
            c = self.sh_pos[j] + self.sh_normal[j] * .3 * self.sh_L[j]
            out.append({"slot": int(self.sh_slot[j]), "kind": "shrimp", "tank": int(self.sh_tank[j]), "pos": c, "axes": self._shrimp_axes(j, m), "length": float(self.sh_L[j]),
                        "do": m.do, "balls": c[None].copy(), "radii": np.array([.2 * self.sh_L[j]])})
        return sorted(out, key=lambda a: a["slot"])

    def _shrimp_axes(self, j, m):
        up = _unit(self.sh_normal[j])
        fwd = _unit(self.sh_head[j] - (self.sh_head[j] @ up) * up)
        right = np.cross(fwd, up)
        a = self._rock(j) * m.u["rock_most"]                             # the rocking: a roll about the way it faces
        right, up = right * math.cos(a) + up * math.sin(a), up * math.cos(a) - right * math.sin(a)
        return np.stack([right, up, -fwd], 1)

    def _rock(self, j) -> float:
        return math.sin(2 * math.pi * self.sh_rock[j, 0]) * self.sh_rock[j, 1]

    def records(self) -> dict:
        """Each species' records as they go on the wire: {species id: array of protocol.rec_with(extra)}. RECORDS says what each field means."""
        cast, F = self.cast, self.F
        out = {s["id"]: np.zeros(s["count"], P.rec_with(s["extra"])) for s in cast.species}
        byte = lambda v: int(round(min(max(float(v), -1.0), 1.0) * 127))
        turn = lambda v: int(float(v) % 1.0 * 65536) & 0xFFFF
        unit = lambda v: int(round(min(max(float(v), 0.0), 1.0) * 255))
        q = quats(self.R)
        phase = np.concatenate([sp.phase for sp, _ in self.spines]) if self.spines else np.zeros(0)
        for b in range(F + self.H):
            slot = int(self.slot_of_body[b])
            s = self.slot_info[slot][0]
            r = out[s["id"]][slot - cast.first[s["id"]]]
            r["p"], r["q"] = P.unreal_pos(self.X[b]), np.rint(q[b] * 32767)
            r["flags"] = P.TELEPORT if self.teleported[slot] else 0
            if b < F:
                r["phase"], r["amp"], r["bend"] = turn(phase[b]), unit(self.amp[b] / 1.4), byte(self.bend[b] / 1.5)
                r["pect"], r["pamp"] = turn(self.beat[b]), unit(np.abs(self.row[b]).mean())
                r["k"] = byte(self.row[b, 0]), byte(self.row[b, 1]), byte(self.flare[b])
                r["x"] = byte(self.tilt[b].mean() / 1.4), byte(self.lean[b] / max(self.kin[b, 6], 1e-6))
            else:
                h, m = b - F, self.minds[b]
                r["phase"], r["amp"], r["pect"] = turn(self.phase_h[h, 0]), unit(self.effort[h, 0]), turn(self.phase_h[h, 1])
                r["pamp"], r["bend"] = unit(abs(self.effort[h, 1]) + abs(self.effort[h, 2])), byte(m.head)
                r["k"] = byte(m.curl), byte(m.bow), byte(m.snap)
                r["x"] = byte(self.effort[h, 1]), byte(self.effort[h, 2]), byte(self.grip[h]), 0
        for m in self.minds:
            if isinstance(m, ShrimpMind):
                j, s = m.j, m.s
                r = out[s["id"]][m.slot - cast.first[s["id"]]]
                A = self._shrimp_axes(j, m)
                r["p"] = P.unreal_pos(self.sh_pos[j] + self.sh_normal[j] * .3 * self.sh_L[j])
                r["q"] = np.rint(quats(A[None])[0] * 32767)
                r["phase"], r["amp"] = turn(self.sh_gait[j]), unit(np.linalg.norm(self.sh_vel[j]) / self.sh_wk[j, 0])
                r["pect"], r["pamp"] = turn(self.sh_rock[j, 0]), unit(self.sh_rock[j, 1])
                r["k"] = byte(self._rock(j)), byte(m.feel[0]), byte(m.feel[1])
                r["flags"] = P.TELEPORT if self.teleported[m.slot] else 0
        s = cast.by_name["anemone"]
        for a in range(len(self.nem_c)):
            r = out[s["id"]][a]
            lo, hi = self.nem_strands[a]
            lean = (self.nx[lo:hi, -1].mean(0) - self.nem_c[a]) / .10
            r["p"], r["q"] = P.unreal_pos(self.nem_c[a]), np.rint(quats(self.nem_Q[a][None])[0] * 32767)
            r["amp"], r["k"] = unit(self.nem_open[a]), (byte(lean[0]), byte(lean[2]), byte(self.nem_touched[a]))
            r["x"] = byte(self.gust_level(int(self.nem_k[a]))), byte(self.nem_side[a]), 0, 0
            r["flags"] = P.TELEPORT if self.teleported[cast.first[s["id"]] + a] else 0
        return out

    def message(self, seq: int, time: float, epoch: int = 1) -> bytes:
        cast = self.cast
        rec = self.records()
        self.teleported[:] = False
        groups = [(s["id"], cast.first[s["id"]], rec[s["id"]]) for s in cast.species]
        return P.pack_state(groups, (0.0,) * 8, seq=seq, time=time, epoch=epoch)

    def species(self) -> list[dict]:
        return self.cast.control_list()

    def report(self) -> dict:
        on = [f"{m.s['name']}_{m.do}" for m in self.minds if m.do not in ("in", "sit", "hold", "stand", "idle")]
        return {"active": self.cast.n, "on": on, "night": self.night, "events": self.history[-5:],
                "next_s": {f"gust_{k}": round(float(self.next_gust[k] - self.t)) for k in range(len(self.tanks))},
                "mpc": {f"HomeReef.Gust{k}": round(self.gust_level(k), 3) for k in range(len(self.tanks))}}

    status = report


if __name__ == "__main__":                      # compile it all into the cache that the service reads
    import time
    w = World(None, 1)
    began = time.perf_counter()
    for _ in range(600):
        w.step()
    print(f"{(time.perf_counter() - began) / 600 * 1000:.2f} ms a step; {len(w.message(0, 0.0))} bytes a message")
