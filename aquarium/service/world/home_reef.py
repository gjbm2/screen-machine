"""The home reef's world: two living-room reef tanks, each TV the front glass of one, and the animals that live in them by their own habits. Nothing is
scheduled and nothing knows where a TV or a viewer is. Every number is in aquarium/scene/home-reef.json; the rounds beside the film, the counts and what is
still wrong: aquarium/handover/wip/home-reef/world.md.

It stands on the platform's shared parts (docs/AQUARIUM_PLATFORM.md): base.py and tanks.py for the world and its two boxes, fins.py for the fish that row
(clownfish, yellow tangs, mandarin fish: one swim.Pieces and one swim.Swim), life.py for everybody's clocks and needs and the look round, solids.py for the
stones and every touch, flow.py for the drift, the eddies and the pump's gusts. Here is only what is this scene's own:

  the fingers   limp strands hinged at an anemone's disc, carried by the water, pushed aside by a fish, the cost pushed back on the fish; and the slack water
                behind them (home_reef_core.py; where each finger stands: home_reef_crown.py). The motion stage's model, which the owner has said yes to;
  the jet       a gust is full along the pump's jet and weak elsewhere;
  the seahorses upright bodies of a few pieces in a swim.Swim of their own. The back fin beats 36 times a second, which no step can follow, so its push is worked
                out from the wave it throws back and put on the body; the hold is a damped spring from the tail's tip to its perch, and it leans on it in a gust;
  the shrimps   walkers: legs push toward where they mean to stand, the water drags, the feet hold up to a grip;
  the habits    that the common ones do not have: a clownfish's life in its anemone, a tang at the cleaner, the mandarins' rise at dusk, a shrimp's walk, a
                seahorse on its hold.

Frames: the world's is the service's (x along the wall, y up, the glass at z = 0, water at z < 0, metres at life size); `World.origin[k]` is where tank k's own
frame stands in it (the middle of the picture's bottom edge). Everything is in true places: only pictures squash the water's depth.
"""
from __future__ import annotations

import functools
import math
import operator

import numpy as np

from aquarium.service import protocol as P
from aquarium.service.world import base
from aquarium.service.world import fins as FN
from aquarium.service.world import flow
from aquarium.service.world import home_reef_core as C
from aquarium.service.world import home_reef_crown as HC
from aquarium.service.world import life as LF
from aquarium.service.world import solids as SO
from aquarium.service.world import swim as W
from aquarium.service.world import tank_shell as TS
from aquarium.service.world.home_reef_core import COLUMN, CORAL, FAN, HP, NS, ROCK
from aquarium.service.world.tanks import tanks

VIEW = "home-reef"
SCENE = base.SCENES / f"{VIEW}.json"
EVENTS = base.events(VIEW)
DT = base.DT
SUBSTEPS = 2                                    # 120 a second: no fewer (fins.md)
KINDS = {"rock": ROCK, "coral": CORAL, "fan": FAN}          # `plant` is soft: animals pass through it
ROWERS = ("clown", "tang", "mandarin")

RECORDS = {
    "clown, tang, mandarin": {
        "all": "as every rowing fish of the platform (aquarium/handover/platform/fins.md, 'The record'): p, q the point of the spine `body.pivot` of the length behind the snout and its axes; "
               "phase, amp the tail's beat; bend the spine's steady bend; pect, pamp the side fins' stroke and how hard they work; k the efforts left forward, right forward, both up; "
               "x[0] half of left up less right up; x[1] the brake"},
    "shrimp": {
        "p, q": "the middle of the body, standing on its legs, and its axes (right, up, tail); up is the slope under it, with its rocking",
        "phase": "the legs' gait, turns: it advances only as the shrimp walks", "amp": "walking, 0 to 1 of its walking speed",
        "pect": "the rocking's rhythm, turns", "pamp": "how hard it rocks, 0 to 1",
        "k": "the rocking now, -1 to 1 of its most; the left feeler and the right, -1 to 1: swept back .. forward and out"},
    "seahorse": {
        "p, q": "the middle of the trunk, and its axes (right, up, back): it stands upright, snout toward -z of the body",
        "phase": "the back fin's wave, turns (36 a second: draw a blur)", "amp": "the back fin working, 0 to 1", "pect": "the side fins' flutter, turns", "pamp": "how hard they work, 0 to 1",
        "bend": "the head turned on the neck, -1 to 1 for -0.8 to 0.8 radians to the right",
        "k": "the tail's curl, 0 trailing .. 1 wrapped round its perch; the neck's bow, -1 to 1; the snap at food, 0 to 1 (over in a fifth of a second)",
        "x[0]": "the side fins turning it, -1 to 1 to the right", "x[1]": "the side fins lifting it, -1 to 1", "x[2]": "holding on, 0 or 1", "x[3]": "spare"},
    "anemone": {
        "p, q": "the middle of its disc, and the axes of the world: the mesh is already tipped as the scene file's `tilt` says",
        "amp": "how open it is, 0 to 1 (0.65 is shut for the night, or drawn in from a touch)",
        "k": "the crown's lean, x and z, -1 to 1 for 10 cm of its tips' middle off the disc; touched by something that is no clownfish, 0 to 1",
        "x[0]": "the pump's gust at it now, 0 to 1", "x[1]": "which side the water comes from, -1 or 1", "x[2], x[3]": "spare"},
    "the SHAPE message": {
        "rows": "nine, one for each point of a finger, 0 at its root .. 8 at its tip; column n is finger n, the first anemone's and then the second's (its first finger: 0 and the first one's `fingers`)",
        "x, y, z": "that point of that finger, Unreal's axes, cm; w: 0, spare. The finger is a smooth line through its nine points (home_reef_anemone.Crown.points)"}}


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def read(scene=None) -> dict:
    """The scene's numbers: the view's own file, a path, or a dict already read."""
    return base.read(VIEW) if scene is None else scene if isinstance(scene, dict) else __import__("json").loads(open(scene).read())


def windows(scene=None) -> dict[str, dict]:
    """The room's TVs from left to right, each seen by somebody standing in front of it."""
    from aquarium.tools.encounters import panes_of
    return panes_of(read(scene))


# ---------------------------------------------------------------------------------------------------------------- habits

class In(LF.Habit):
    """At home among the fingers: another place there every second or so, and how it lies there; now and then in the crown that touches its own. In a gust it drives in."""
    numbers = {"for_s": [.4, 2.6], "hollow": .55, "lie": .6, "gust": .1, "hurry": 2.4, "next_door": .03, "home": .12}

    def begin(self, life, i, u):
        w = life.scene
        at_home = w.nem_of[i] == w.home[i]
        if life.rng.uniform() < (u["next_door"] if at_home else u["home"]):
            w.nem_of[i] = life.rng.choice(w.doors[i]) if at_home and len(w.doors[i]) else w.home[i]
            life.note("goes next door", i)
        life.go_to(i, w.among(i, u["hollow"]) - life.fwd[i] * .1 * life.L[i])
        life.pitch[i] = float(np.clip(life.rng.normal() * u["lie"], -1.1, 1.1))
        life.avoid[i], life.mem[i]["until"] = 0.0, life.t + life.draw(u["for_s"])
        return True

    def go(self, life, i, u, dt):
        life.go[i] = (u["hurry"] if np.linalg.norm(life.scene.felt[i]) > u["gust"] else 1.0) * life.pace[i]
        return life.t < life.mem[i]["until"]


class Out(LF.Habit):
    """A dash for a speck, perhaps another, and home; and home at once when the water gusts."""
    numbers = {"gust": .1, "again": .35, "most_s": 3.0, "far_m": [.08, .20]}

    def begin(self, life, i, u):
        w = life.scene
        if np.linalg.norm(w.felt[i]) > .5 * u["gust"] or (p := w.speck(i, u["far_m"])) is None:
            return False
        life.go_to(i, p, 1.6)
        life.mem[i]["until"] = life.t + u["most_s"]
        life.note("goes out", i)
        return True

    def go(self, life, i, u, dt):
        w = life.scene
        if np.linalg.norm(w.felt[i]) > u["gust"]:
            life.note("in for the gust", i)
            return False
        if life.there(i):
            if life.rng.uniform() > u["again"] or (p := w.speck(i, u["far_m"])) is None:
                return False
            life.go_to(i, p, 1.6)
        return life.t < life.mem[i]["until"]


class Guard(LF.SeeOff):
    """At a tang that comes too near its anemone: it does not ask who is the bigger."""

    def rival(self, life, i, u):
        w = life.scene
        near = [j for j in life.who[life.names.index("tang")] if np.linalg.norm(w.lX[j] - w.mid[w.nem_of[i]]) < u["guard_m"] and life.room[j] == life.room[i]]
        return near[0] if near else -1

    def go(self, life, i, u, dt):
        w = life.scene
        return super().go(life, i, u, dt) and np.linalg.norm(w.lX[life.mem[i]["j"]] - w.mid[w.nem_of[i]]) < 2.2 * u["guard_m"]


class Dodge(LF.Habit):
    """A bigger one is coming at it: round to another side of the crown."""
    ready, again = True, (.2, .4)

    def begin(self, life, i, u):
        w, j = life.scene, int(life.senior[i])
        if j < 0 or life.name[j] != life.name[i] or life.t < w.dodged[i] + u["every_s"] or life.on[i] not in ("in", ""):
            return False
        apart = life.X[j] - life.X[i]
        gap = float(np.linalg.norm(apart))
        if gap > u["within_m"] or (life.vel[j] - life.vel[i]) @ apart > -.05 * gap:
            return False
        w.dodged[i] = life.t
        life.go_to(i, w.among(i, away=life.X[j]), 1.6)
        life.avoid[i], life.mem[i]["until"] = 0.0, life.t + life.draw(u["for_s"])
        return True

    def go(self, life, i, u, dt):
        return life.t < life.mem[i]["until"]


class Away(LF.Flee):
    """A clownfish that is lunged at does not leave its anemone: round to the far side of the crown, fast."""

    def begin(self, life, i, u):
        life.go_to(i, life.scene.among(i, away=life.cause[i]))
        life.go[i], life.avoid[i], life.mem[i]["until"] = .7 * life.fastest[i], 0.0, life.t + life.draw(u["for_s"])
        life.note("flees", i, loud=True)
        return True


class Clean(LF.Habit):
    """Holds still before a cleaner shrimp, its fins out."""
    numbers = {"off_m": .05, "for_s": [6, 16]}

    def begin(self, life, i, u):
        w = life.scene
        j = int(life.rng.choice(life.who[life.names.index("shrimp")]))
        s = j - w.sh0
        p = w.sh_pos[s] + w.sh_normal[s] * (u["off_m"] + life.high[i]) + [0, .02, 0]
        if life.room_at(i, p[None])[0] < life.wide[i]:
            return False
        life.go_to(i, p)
        life.mem[i]["j"] = j
        return True

    def go(self, life, i, u, dt):
        m = life.mem[i]
        if "until" not in m:
            if life.there(i):
                life.show[i], m["until"] = .7, life.t + life.draw(u["for_s"])
                life.note("is cleaned", i)
            return not life.gave_up(i, {"patience_s": 9, "most_s": 27})
        return life.t < m["until"]


class Sit(LF.Rest):
    """A mandarin fish hops over the rubble to its next place, near its mate more often than not, and sits there."""
    numbers = {**LF.Rest.numbers, "on": True, "pair": .3, "pair_m": .25}

    def begin(self, life, i, u):
        mate = life.scene.mate[i]
        P, far = life.places[u["at"]], np.linalg.norm(life.X[mate] - life.X[i])
        if mate != i and far > .5 * u["pair_m"] and life.rng.uniform() < u["pair"]:
            k = life.choose(i, u["at"], {**u, "hop": [.6, u["pair_m"] / life.L[i]], "near": 0.5, "ahead": 0}, off=life.high[i], frm=life.X[mate], banded=False)
            if k >= 0:
                life.mem[i].update(shift=1e9, p=P.at[k] + P.out[k] * life.high[i])
                life.go_to(i, life.mem[i]["p"], u["pace"])
                return True
        return super().begin(life, i, u)


class Rise(LF.Habit):
    """At dusk the pair rises off the rubble side by side, hangs there, and drops."""
    numbers = {"up_m": [.18, .30], "for_s": [3, 6], "pace": .6}

    def begin(self, life, i, u):
        w, mate = life.scene, int(life.scene.mate[i])
        if not .25 < life.night < .75 and life.asked[i] != "rise":
            return False
        top = life.box[life.room[i], 3] - .06
        if life.on[mate] == "rise" and "high" in life.mem[mate]:
            high = life.mem[mate]["high"] + [.035, -.005, .01]
        else:
            high = life.X[i] + [0, life.draw(u["up_m"]), 0]
            high[1] = min(high[1], top)
            if mate != i:                                                 # its mate comes up beside it
                life.asked[mate] = "rise"
                life.later[mate, [q.name for q in life.urges[life.kind[mate]]].index("rise")] = life.t
            life.note("rises", i, loud=True)
        life.go_to(i, high, u["pace"])
        life.avoid[i], life.mem[i]["high"], life.mem[i]["until"] = 0.0, high, life.t + life.draw(u["for_s"]) + 6.0
        return True

    def go(self, life, i, u, dt):
        return life.t < life.mem[i]["until"]


class Stand(LF.Habit):
    """Where it is: a shrimp on its feet, a seahorse on its hold."""
    numbers = {"for_s": [2, 6]}

    def begin(self, life, i, u):
        life.mem[i]["until"] = life.t + life.draw(u["for_s"])
        return True

    def go(self, life, i, u, dt):
        return life.t < life.mem[i]["until"]


class Walk(LF.Habit):
    """A shrimp shuffles a little on its ledge."""
    numbers = {"far_m": [.01, .04], "patch_m": .07, "most_s": 10}

    def goal(self, life, i, u):
        w, j = life.scene, i - life.scene.sh0
        home, step = w.stations[life.room[i]][w.station[j]], life.draw(u["far_m"])
        p = w.sh_pos[j] + _unit(life.rng.normal(size=3)) * step
        return p if np.linalg.norm(p - home) < u["patch_m"] else w.sh_pos[j] + _unit(home - w.sh_pos[j]) * step

    def begin(self, life, i, u):
        w, j, p = life.scene, i - life.scene.sh0, self.goal(life, i, u)
        if p is None:
            return False
        w.sh_goal[j], w.sh_walking[j], life.mem[i]["until"] = p, True, life.t + u["most_s"]
        life.note("walks", i)
        return True

    def go(self, life, i, u, dt):
        return bool(life.scene.sh_walking[i - life.scene.sh0]) and life.t < life.mem[i]["until"]

    def stop(self, life, i, u):
        life.scene.sh_walking[i - life.scene.sh0] = False


class Move(Walk):
    """It walks over to another ledge."""

    def goal(self, life, i, u):
        w, j = life.scene, i - life.scene.sh0
        free = [s for s in range(len(w.stations[life.room[i]])) if s not in set(w.station.tolist())]
        if not free:
            return None
        w.station[j] = int(life.rng.choice(free))
        life.note("changes ledge", i, loud=True)
        return w.stations[life.room[i]][w.station[j]]


class Greet(Walk):
    """A fish hangs close: it walks to the edge of its ledge toward it."""
    ready, again = True, (1.0, 4.0)
    numbers = {"within_m": .08, "far_m": .02, "patch_m": .07, "most_s": 6}

    def goal(self, life, i, u):
        w, j = life.scene, i - life.scene.sh0
        d = np.linalg.norm(w.b.X - w.sh_pos[j], axis=1)
        b = int(np.argmin(d))
        if d[b] > u["within_m"] or np.linalg.norm(w.sh_pos[j] - w.stations[life.room[i]][w.station[j]]) > u["patch_m"]:
            return None
        return w.sh_pos[j] + _unit(w.b.X[b] - w.sh_pos[j]) * u["far_m"]


class Look(LF.Habit):
    """A seahorse turns on its hold to look another way."""
    numbers = {"turn": 1.2}

    def begin(self, life, i, u):
        w, h = life.scene, i - life.scene.ho0
        if w.grip[h] < .5:
            return False
        w.wish[h] += life.rng.uniform(-u["turn"], u["turn"])
        w.head_to[h] = life.rng.uniform(-1, 1)
        return True


class Lean(LF.Habit):
    """On its hold it leans its whole body out: forward over the perch, back a little, to one side; held there by its tail. In the films of kept
    seahorses (handover wip/home-reef/mend.md) a held one is seldom in the same pose two seconds running."""
    numbers = {"forward": [-.3, 1.2], "aside": .35}

    def begin(self, life, i, u):
        w, h = life.scene, i - life.scene.ho0
        if w.grip[h] < .5:
            return False
        w.lean_to[h] = life.rng.uniform(*u["forward"]), life.rng.uniform(-u["aside"], u["aside"])
        return True


class Bow(LF.Habit):
    def begin(self, life, i, u):
        life.scene.bow_to[i - life.scene.ho0] = life.rng.uniform(-1, 1)
        return True


class Snap(LF.Habit):
    """At a speck: over in a fifth of a second."""

    def begin(self, life, i, u):
        life.scene.snap[i - life.scene.ho0] = 1.0
        life.note("snaps", i)
        return True


class LetGo(LF.Habit):
    """It lets go and swims, upright, to another perch: a near one more often than a far one."""
    numbers = {"most_s": 60, "arrive_m": .02, "within_m": 9.0}

    def begin(self, life, i, u, nearest=False):
        w, h = life.scene, i - life.scene.ho0
        P = w.perches[life.room[i]]
        free = [p for p in range(len(P)) if p not in set(w.perch_of.tolist()) and np.linalg.norm(P[p] - w.tail(h)) < u["within_m"]]
        if not free:
            return False
        far = np.linalg.norm(P[free] - w.tail(h), axis=1)
        near = 1 / (far + .15)
        w.perch_of[h] = p = free[int(np.argmin(far))] if nearest else free[int(life.rng.choice(len(free), p=near / near.sum()))]
        w.target_h[h], w.grip[h], life.mem[i]["until"] = P[p], 0.0, life.t + u["most_s"]
        life.note("lets go", i, loud=True)
        return True

    def go(self, life, i, u, dt):
        w, h = life.scene, i - life.scene.ho0
        if w.grip[h] > .5:
            life.note("holds on", i)
            return False
        if life.t > life.mem[i]["until"]:                                 # it could not get there: the nearest free perch instead
            self.begin(life, i, u, nearest=True)
        return True


HABITS = {"in": In, "out": Out, "guard": Guard, "dodge": Dodge, "clown.flee": Away, "clean": Clean, "sit": Sit, "rise": Rise, "stand": Stand, "shrimp.walk": Walk, "shrimp.move": Move,
          "greet": Greet, "look": Look, "lean": Lean, "bow": Bow, "snap": Snap, "seahorse.move": LetGo}


# ---------------------------------------------------------------------------------------------------------------- the cast and the world

class Cast(base.Cast):
    view = VIEW

    def __init__(self, seed: int, scene=None):
        super().__init__(seed, scene)
        self.tank = np.concatenate([np.full(s["count"], s["tank"], np.int64) for s in self.species])

    def members(self, s):
        # an anemone's column and disc are made at their own size, one look each; every other mesh is one length long
        return {"scale": np.ones(s["count"]), "variant": np.arange(s["count"])} if s["make"] == "anemone" else {}


class World(base.World):
    Cast = Cast

    def build(self):
        sc, c = self.scene, self.cast
        self.tanks = tanks(self.views, [TS.read(t["shell"]) for t in sc["tanks"]])
        self.origin = np.array([t.origin for t in self.tanks])
        self.rows_ = [s for s in c.species if s["make"] != "anemone"]
        self.n = sum(s["count"] for s in self.rows_)                      # all but the anemones: they come first, so slot, life's number and (for a fish) fins' are one
        self.room = c.tank[:self.n].copy()
        self.F = sum(s["count"] for s in self.rows_ if s["make"] == "rower")
        self.sh0, self.ho0 = c.slots("shrimp").start, c.slots("seahorse").start
        self.n_shrimp, self.H = c.by_name["shrimp"]["count"], c.by_name["seahorse"]["count"]
        self._waters(sc)
        self._anemones(sc)
        self._set(sc)
        self._bodies(sc)
        self._night = self.night

    # ------------------------------------------------------------------------------------------------ what it stands in

    def _waters(self, sc):
        w = [t["water"] for t in sc["tanks"]]
        self.water = flow.Flow([{k: v for k, v in s.items() if k != "gusts"} for s in w], self.seed, origin=self.origin)
        self.pump = flow.Flow([{k: v for k, v in s.items() if k not in ("drift", "eddies")} for s in w], [self.seed, 7], origin=self.origin)
        jet = np.array([[*s["jet"]["middle"], s["jet"]["wide"], s["jet"]["rest"]] for s in w], float)
        self.HW = C.Water(self.water.F, self.pump.F, jet)
        self.gust_now = False

    def _anemones(self, sc):
        sp = self.cast.by_name["anemone"]
        b = sp["body"]
        rng = np.random.default_rng([self.seed, 4])
        n = int(b["points"])
        rows = [(k, a) for k, t in enumerate(sc["tanks"]) for a in t.get("anemones", [])]
        if len(rows) != sp["count"]:
            raise ValueError(f"the tanks hold {len(rows)} anemones and the species row says {sp['count']}")
        A, G = len(rows), lambda *sh: np.zeros(sh)
        c, tank, lee, size, Qs = G(A, 3), np.zeros(A, np.int64), G(A, 6), np.ones(A), G(A, 3, 3)
        P = {k: [] for k in ("x", "root", "rest", "L", "of", "K", "up", "kink", "A", "B", "kd", "kl", "e", "cw", "cp", "ca", "rad")}
        self.nem_strands, self.columns, s0 = [], [], 0
        for a, (k, row) in enumerate(rows):
            size[a], disc, s = float(row["size"]), float(row["disc"]), int(row["fingers"])
            c[a], tank[a] = self.origin[k] + np.array(row["at"], float), k
            Q = Qs[a] = HC.frame(row.get("tilt", [0, 0]))                 # the disc's own right, up and front, in the world
            lee[a] = b["lee_height"] * size[a], b["lee_radius"] * (.4 + .6 * size[a]), b["lee_least"], *Q[:, 1]
            self.columns.append({"room": k, "at": c[a] - .62 * disc * Q[:, 1], "half": (disc, .60 * disc, disc), "what": COLUMN})
            crown = HC.crown(np.random.default_rng(int(row["crown_seed"])), s, disc, row.get("tilt", [0, 0]))     # the same crown the mesh is made from
            root, rest, out, rho, rad = c[a] + crown["root"], crown["rest"], crown["out"], crown["rho"], crown["rad"]
            L = crown["len"] / (n - 1)
            kink = rng.normal(size=(s, n - 1, 3)) * .06                   # no finger is straight: each joint's own small set,
            own = rng.normal(size=(s, 3)) + np.array([0, .7, 0]) - .8 * out * (1 - crown["apron"][:, None])      # and each finger's own lasting curve: the long ones lean in over the hollow
            own = _unit(own - (own * rest).sum(1, keepdims=True) * rest) * rng.uniform(.07, .26, (s, 1))
            kink += own[:, None] * np.linspace(.3, 1.9, n - 1)[None, :, None]            # mend: a limp finger curls more toward its tip,
            other = rng.normal(size=(s, 3))                                               # and one in three turns the other way over its outer half (an S)
            other = _unit(other - (other * rest).sum(1, keepdims=True) * rest) * rng.uniform(.10, .30, (s, 1)) * (rng.uniform(size=(s, 1)) < .33)
            kink += other[:, None] * np.clip(np.linspace(-1.0, 2.0, n - 1), 0, None)[None, :, None]
            kd = .5 * W.RHO * b["cd"] * 2 * rad * L                       # a piece's drag, newtons per (m/s)^2
            kl = b["linear"] * L / .01
            count = n - 1 - np.arange(n - 1)                              # the pieces beyond each joint
            s3, s2 = (np.array([(np.arange(1, q + 1) ** e).sum() for q in count], float) for e in (3, 2))
            e1 = _unit(np.cross(rest, [0.0, 1.0, .3]))
            for key, v in (("x", root[:, None] + rest[:, None] * (np.arange(n)[None, :, None] * L[:, None, None])), ("root", root), ("rest", rest), ("L", L), ("of", np.full(s, a)),
                           ("rad", rad), ("K", b["joint_nm"] * (rad / .004) ** 3 * crown["soft"]), ("up", crown["up"]), ("kink", kink), ("A", (kd * L ** 3)[:, None] * s3[None]),
                           ("B", (kl * L ** 2)[:, None] * s2[None]), ("kd", kd), ("kl", kl), ("e", np.stack([e1, np.cross(rest, e1)], 1)),
                           ("cw", 2 * np.pi * rng.uniform(*b["curl_hz"], (s, 2))), ("cp", rng.uniform(0, 6.28, (s, 2))),
                           ("ca", (b["curl"][0] - b["curl"][1] * rho)[:, None] * rng.uniform(.6, 1.3, (s, 2)))):
                P[key].append(v)
            self.nem_strands.append((s0, s0 + s))
            s0 += s
        cat = {k: np.ascontiguousarray(np.concatenate(v)) for k, v in P.items()}
        S, small = len(cat["x"]), np.maximum(size, .5)
        cell, reach = float(b["shelter_cell"]), .22
        grid = G(A, int(2 * reach / cell) + 1, int(.30 / cell) + 1, int(2 * reach / cell) + 1)
        self.nem = C.Crowns(tank=tank, c=c, lee=lee, grid=grid, raw=np.zeros_like(grid), grid_lo=c - np.array([reach, .08, reach]) * small[:, None], cell=cell * small,
                            shelter=np.full(A, float(b["shelter"])), side=np.ones(A), open=np.ones(A), hit=G(A), near=np.full((A, 8), -1, np.int64),
                            glass_z=np.array([self.origin[k, 2] - .004 for k in tank], float), x=cat["x"], root=cat["root"], rest=cat["rest"], L=cat["L"], of=cat["of"].astype(np.int64),
                            K=cat["K"], prof=np.linspace(1.0, .6, n - 1), up=cat["up"], kink=cat["kink"], A=cat["A"], B=cat["B"], kd=cat["kd"], kl=cat["kl"], e=cat["e"], cw=cat["cw"],
                            cp=cat["cp"], ca=cat["ca"], carry=G(S, n - 1, 3), touch=np.zeros((S, n - 1), bool), wat=G(S, n - 1, 3), free=G(S, 3, 3))
        self.points = np.zeros((n, S, 4), np.float32)
        # the same arrays by the names the tools use
        self.nx, self.nrad, self.nof, self.nem_c, self.nem_k, self.nem_size, self.nem_Q, self.nem_lee, self.nem_open = self.nem.x, cat["rad"], self.nem.of, c, tank, size, Qs, lee, self.nem.open
        self.nem_touched, self.mid = G(A), c + [0, .04, 0]
        self.stick, self.draws_in = float(b["stick"]), sp["draws_in"]

    def _set(self, sc):
        rows, self.rock_no = [], []                                       # rock_no[tank][the place in the file's list] -> its number in S
        for k, t in enumerate(sc["tanks"]):
            no = []
            for q in t["solids"]:
                no.append(len(rows))
                if q["kind"] == "plant":
                    continue
                at = self.origin[k] + np.array(q["at"], float)
                rows.append({"room": k, "what": KINDS[q["kind"]], **({"form": "capsule", "from": at, "to": at + [0, q["height"], 0], "radius": q["radius"]} if q["shape"] == "p"
                                                                     else {"at": at, "half": tuple(q["r"])})})
            self.rock_no.append(no)
        rooms = [{**t.room, "bed": tuple(float(t.origin[1] + h) for h in t.shell.substrate)} for t in self.tanks]
        self.S = SO.make(rooms, rows + self.columns, moving=self.n_shrimp + self.H)
        self.still = self.S._replace(**{f: getattr(self.S, f)[:0].copy() for f in ("m_a", "m_b", "m_r", "m_v", "m_room")})       # the set alone: what a seahorse touches
        for a in range(len(self.nem_c)):                                  # the solids its fingers can reach
            reach = .13 * max(self.nem_size[a], .5) + .01
            hit = [m for m in range(len(self.S.c)) if self.S.room[m] == self.nem_k[a] and self.S.form[m] == SO.ELLIPSOID and self.S.what[m] != FAN
                   and np.linalg.norm((self.S.c[m] - self.nem_c[a]) / (self.S.r[m] + reach)) < 1][:8]
            self.nem.near[a, :len(hit)] = hit
        self.perches = [np.array([self.origin[k] + np.array(p["at"], float) for p in t.get("perches", [])]).reshape(-1, 3) for k, t in enumerate(sc["tanks"])]
        self.stations, self.station_rock = [], []
        for k, t in enumerate(sc["tanks"]):
            m = np.array([self.rock_no[k][s["rock"]] for s in t.get("stations", [])], np.int64)
            way = _unit(np.array([s["way"] for s in t.get("stations", [])], float).reshape(-1, 3))
            self.stations.append(self.S.c[m] + self.S.r[m] * way), self.station_rock.append(m)

    # ------------------------------------------------------------------------------------------------ who lives in it

    def _places(self):
        S, both = self.S, range(len(self.tanks))
        join = lambda each: functools.reduce(operator.add, each)          # noqa: E731
        off = float(self.cast.by_name["tang"]["keep_off_m"])

        def clear(P):                                                     # a tang is stung there: no places of its own near an anemone
            ok = np.ones(len(P.at), bool)
            for m in self.mid:
                ok &= np.linalg.norm(P.at - m, axis=1) > off
            return LF.Places(P.at[ok], P.out[ok], P.room[ok])
        rubble = join([LF.on_stones(S, k, per=120, clear=.012, lean=.35, what=(ROCK,)) + LF.on_bed(S, k, n=160, clear=.02, seed=self.seed) for k in both])
        low = rubble.at[:, 1] < self.origin[rubble.room, 1] + .24         # the spire and the ledge are not a mandarin's ground
        return {"rock": clear(join([LF.on_stones(S, k, per=90, clear=.03, what=(ROCK, CORAL)) for k in both])), "open": clear(join([LF.open_water(S, k, n=500, clear=.06, seed=self.seed) for k in both])),
                "rubble": LF.Places(rubble.at[low], rubble.out[low], rubble.room[low])}

    def _bodies(self, sc):
        c, rng, n, F = self.cast, self.rng, self.n, self.F
        self.L = c.length[:n]
        self.life = life = LF.Life(self.rows_, self.L, self.S, seed=self.seed, tank=self.room, night=self.night, habits=HABITS, places=self._places())
        life.scene = self
        X, yaw = np.zeros((n, 3)), rng.uniform(-math.pi, math.pi, n)
        # where each begins: the clownfish at their anemone, the tangs in open water, the mandarin fish on the rubble
        self.home, self.doors = np.zeros(n, np.int64), [[] for _ in range(n)]
        for s in self.rows_:
            for q, i in enumerate(range(*c.slots(s["name"]).indices(n))):
                k = self.room[i]
                here = np.flatnonzero(self.nem_k == k)
                if s["name"] == "clown":
                    self.home[i] = here[np.argmax(self.nem_size[here])]
                    self.doors[i] = [a for a in here if a != self.home[i]]
                    X[i] = self.nem_c[self.home[i]] + [(-.03, .07, -.12)[q % 3], .09 + .05 * q, (.02, -.02, .03)[q % 3]]
                elif s["make"] == "rower":
                    P = life.places["rubble" if s["name"] == "mandarin" else "open"]
                    at = np.flatnonzero(P.room == k)
                    far = np.min([np.linalg.norm(P.at[at] - p, axis=1) for p in X[c.slots(s["name"])][:q]] or [np.ones(len(at))], 0)
                    j = at[int(np.argmax(np.minimum(far, .3) + rng.uniform(0, .05, len(at))))]
                    X[i] = P.at[j] + P.out[j] * life.high[i] * 1.2
        self.nem_of, self.dodged = self.home.copy(), np.full(n, -9.0)
        self.b = b = FN.Bodies(self.rows_[:len(ROWERS)], self.L[:F], X[:F], yaw[:F], self.seed)
        self.touch_b = SO.Touch(b.p, self.room[:F], b.half, b.tall)
        self.there = np.zeros((len(b.p.owner), 3))
        self.mate = np.arange(n)                                          # the other of its own kind in its tank
        for i in range(F):
            kin = [j for j in range(F) if j != i and b.kind[j] == b.kind[i] and self.room[j] == self.room[i]]
            self.mate[i] = kin[0] if kin else i
        # the fish that the fingers feel: those that share a tank with an anemone, as flat ellipsoids, a station each
        N = int(sum(np.isin(self.room[:F], self.nem_k)))
        assert np.isin(self.room[:N], self.nem_k).all(), "the fish of an anemone's tank come first"
        half = np.zeros((N * NS, 3))
        for i in range(N):
            out = np.array(self.rows_[b.kind[i]]["body"]["outline"], float)
            at = lambda q: np.interp(FN.STATIONS, out[:, 0], out[:, q])   # noqa: E731,B023
            half[i * NS:(i + 1) * NS] = np.stack([at(3) / 2, .45 * (at(1) + at(2) + at(4)), np.full(NS, .07)], 1) * self.L[i] + [.0035, .0035, 0]
        z = lambda: np.zeros((N * NS, 3))                                 # noqa: E731
        self.fish = C.Fish(np.ascontiguousarray(b.first_piece[:N]), .62 * self.L[:N] + .02, np.array([self.rows_[b.kind[i]]["name"] == "clown" for i in range(N)]), half,
                           z(), z(), z(), z(), z(), z(), z(), np.zeros(N, bool))
        self._horses(X, yaw)
        self._shrimps(X)
        # all of them, as life.py sees them
        self.lX, self.lF, self.lV, self.felt = X, np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3))
        self._gather()
        life.begin(self.lX, yaw)

    def _horses(self, X, yaw):
        """Upright bodies of a few pieces, in a Swim of their own: they never row."""
        s = self.cast.by_name["seahorse"]
        H, b, at, z = self.H, s["body"], self.ho0, lambda *sh: np.zeros(sh)
        self.Lh = self.L[at:at + H]
        p = self.hp = W.Pieces(np.repeat(np.arange(H), HP))
        self.hk, self.reach_h = z(H, 10), b["reach_bl"] * self.Lh
        self.perch_of = np.array(s["perch"][:H], np.int64)
        self.grip, self.perch = np.ones(H), np.array([self.perches[self.room[at + h]][self.perch_of[h]] for h in range(H)]).reshape(-1, 3)
        self.target_h, self.yawf, self.effort, self.phase_h, self.felt_h = self.perch.copy(), z(H), z(H, 3), z(H, 2), z(H, 3)
        mass, righting, half, tall, R = z(H), z(H), z(H * HP), z(H * HP), z(H, 3, 3)
        for h, Lh in enumerate(self.Lh):
            m = b["mass_g_at_13cm"] / 1000 * (Lh / .13) ** 3
            wide, deep = b["trunk_wide"] * Lh, b["trunk_deep"] * Lh
            # (place in the body: right, up, back), its share of the mass, its length, its width and depth as shares of the trunk's. Each is an upright cylinder:
            # its length `t` is the body's up, `n` to the right, `b` to the back
            parts = (((0, .40, -.06), .15, .12, .8, 1.3), ((0, .27, 0), .28, .14, 1.0, 1.0), ((0, .12, .01), .30, .16, 1.0, 1.0),
                     ((0, -.03, 0), .15, .14, .6, .6), ((0, -.16, -.02), .09, .13, .4, .4), ((0, -b["reach_bl"], -.03), .03, .08, .3, .3))
            for q, (r, share, long_, fw, fd) in enumerate(parts):
                j, ln, w_, d_ = h * HP + q, long_ * Lh, wide * fw, deep * fd
                p.r[j], p.t[j], p.n[j], p.b[j], p.mu[j] = np.array(r) * Lh, (0, 1, 0), (1, 0, 0), (0, 0, 1), m * share
                p.mn[j], p.mb[j] = W.RHO * np.pi / 4 * d_ ** 2 * ln, W.RHO * np.pi / 4 * w_ ** 2 * ln      # the water it moves with it, sideways and fore and aft
                p.kn[j], p.kb[j] = .5 * W.RHO * 1.1 * d_ * ln, .5 * W.RHO * 1.1 * w_ * ln
                p.kt[j] = .5 * W.RHO * (.02 * np.pi * (w_ + d_) / 2 * ln + (.9 * np.pi / 4 * w_ * d_ if q in (0, 5) else 0.0))     # up and down: its skin, and its two ends
                p.iroll[j] = m * share * (w_ ** 2 + d_ ** 2) / 16 + W.RHO * np.pi / 128 * d_ ** 4 * ln
                p.kroll[j] = .5 * W.RHO * 1.1 * d_ ** 4 / 32 * ln + 2e-9
                half[j], tall[j] = w_ / 2, d_ / 2
            apart = .05 * Lh
            p.r[h * HP + 6], p.r[h * HP + 7] = (-apart, .36 * Lh, -.02 * Lh), (apart, .36 * Lh, -.02 * Lh)
            mass[h], righting[h] = m, m * W.G * b["metacentre"] * Lh
            meff, om = 2.2 * m, 2 * np.pi * b["tether_hz"]
            self.hk[h] = (.5 * W.RHO * b["fin_area"] * Lh ** 2, b["fin_hz"] * b["fin_wave_bl"] * Lh, b["pect_n"] * (Lh / .13) ** 2, meff * om ** 2, 2 * .7 * meff * om, apart,
                          s["urges"]["move"]["arrive_m"], b["fin_hz"], 0.0, 0.0)
            spin = 2.2 * m * (.35 * Lh) ** 2                                 # what turns about the hold, with its water
            self.hk[h, 8] = b["lean_stiff"] * m * W.G * b["metacentre"] * Lh
            self.hk[h, 9] = 2 * b["lean_damped"] * np.sqrt(self.hk[h, 8] * spin)
            a = yaw[at + h] = self.rng.choice([-1, 1]) * self.rng.uniform(.5, 1.5)          # across the picture, more or less, as they hang on a fan
            R[h] = [[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]]
            X[at + h] = self.perch[h] - R[h] @ np.array([0, -self.reach_h[h], -.03 * Lh])
        self.wish = yaw[at:at + H].copy()
        self.hswim = W.Swim(p, X[at:at + H], R, sink=np.zeros(H), righting=righting)
        self.touch_h = SO.Touch(p, self.room[at:at + H], half, tall)
        self.bow, self.bow_to, self.head, self.head_to, self.snap, self.curl, self.hpush = z(H), z(H), z(H), z(H), z(H), np.ones(H), z(H * HP, 3)
        self.lean, self.lean_to, self.lean_s = z(H, 2), z(H, 2), float(b["lean_s"])                         # forward over its face, and aside, radians: how the tail holds the body out
        self.hmet = z(H, 3)                                               # what its head and trunk met since the last tick pushed them this way (not the tail at its hold)
        self.hthere = z(H * HP, 3)

    def _shrimps(self, X):
        s, n, at, z = self.cast.by_name["shrimp"], self.n_shrimp, self.sh0, lambda *sh: np.zeros(sh)
        self.sh_L, self.sh_tank, self.station = self.L[at:at + n], np.ascontiguousarray(self.room[at:at + n]), np.array(s["station"][:n], np.int64)
        self.sh_pos = np.array([self.stations[k][q] for k, q in zip(self.sh_tank, self.station)]).reshape(-1, 3)
        self.sh_on = np.array([self.station_rock[k][q] for k, q in zip(self.sh_tank, self.station)], np.int64)
        self.sh_near = np.zeros(n, bool)
        self.sh_goal, self.sh_vel, self.sh_normal, self.sh_walking = self.sh_pos.copy(), z(n, 3), np.tile([0.0, 1, 0], (n, 1)), np.zeros(n, bool)
        self.sh_head = _unit(np.stack([self.rng.normal(size=n), z(n), np.ones(n)], 1))                     # facing the room, more or less
        self.sh_gait, self.sh_hold, self.sh_rock, self.sh_hard, self.feel, self.feel_to, self.feel_at = z(n), z(n), self.rng.uniform(size=n), np.full(n, .2), z(n, 2), z(n, 2), z(n, 2)
        mv = s["moves"]
        self.sh_wk = np.stack([np.full(n, float(mv[k])) for k in ("walk_m_s", "push_s", "stride_bl", "grip")] + [self.sh_L], 1)
        X[at:at + n] = self.sh_pos + self.sh_normal * (.3 * self.sh_L)[:, None]
        self.rock_most, N = s["shows"]["rock_most"], self.cast.n
        self.joined, self.out = np.zeros(N, P.REC), (z(N, 3), np.tile(np.eye(3), (N, 1, 1)), z(5, N), z(N, 3), z(N, max(r.get("extra", 0) for r in self.cast.species)))

    # ------------------------------------------------------------------------------------------------ what a clownfish asks of its anemone

    def among(self, i, hollow=0.0, away=None):
        """A place in its anemone: in the hollow over the mouth and the short fingers before it, which is wide along the front and shallow, or on one of the fingers somewhere along the middle, where that is now."""
        a, r = int(self.nem_of[i]), self.life.rng
        lo, hi = self.nem_strands[a]
        if away is not None:                                              # the finger furthest from it, of a handful
            p = self.nx[r.integers(lo, hi, 6), 6]
            return p[int(np.argmax(np.linalg.norm(p - away, axis=1)))].copy()
        side, axis, front, size = *self.nem_Q[a].T, self.nem_size[a]
        if r.uniform() < hollow:
            return self.nem_c[a] + (side * r.uniform(-.045, .045) + axis * r.uniform(.026, .046) + front * r.uniform(.005, .040)) * size + r.normal(size=3) * .006 * size
        p = self.nx[r.integers(lo, hi, 20), r.integers(3, self.nx.shape[1] - 1, 20)]
        up = np.flatnonzero(p[:, 1] > self.nem_c[a, 1])
        return p[up[0] if len(up) else 0] + r.normal(size=3) * .006

    def speck(self, i, far):
        """A place outside, in clear water."""
        c, r = self.nem_c[self.nem_of[i]], self.life.rng
        turn, up = r.uniform(0, 6.28, 30), np.radians(r.uniform(8, 62, 30))
        p = c + [0, .05, 0] + np.stack([np.cos(turn) * np.cos(up), np.sin(up), np.sin(turn) * np.cos(up)], 1) * r.uniform(*far, (30, 1))
        ok = np.flatnonzero(self.life.room_at(i, p) > .035)
        return p[ok[0]] if len(ok) else None

    def tail(self, h):
        return self.hswim.X[h] - self.hswim.R[h, :, 1] * self.reach_h[h]

    # ------------------------------------------------------------------------------------------------ a tick

    def _gather(self):
        """Where everybody is, for life.py, and as solids for the fish: a shrimp and a seahorse are things that a fish cannot swim through."""
        F, a, b, S = self.F, self.sh0, self.ho0, self.S
        self.lX[:F], self.lF[:F], self.lV[:F] = self.b.X, self.b.fwd, self.b.vel
        n, H, r = self.n_shrimp, self.H, self.hswim.R
        self.lX[a:a + n], self.lF[a:a + n], self.lV[a:a + n] = self.sh_pos + self.sh_normal * (.3 * self.sh_L)[:, None], self.sh_head, self.sh_vel
        self.lX[b:b + H], self.lF[b:b + H], self.lV[b:b + H] = self.hswim.X, -r[:, :, 2], self.hswim.xi[:, :3]
        along = self.sh_head * (.30 * self.sh_L)[:, None]
        S.m_a[:n], S.m_b[:n], S.m_r[:n], S.m_v[:n], S.m_room[:n] = self.lX[a:a + n] - along, self.lX[a:a + n] + along, .13 * self.sh_L, self.sh_vel, self.sh_tank
        up = r[:, :, 1] * self.Lh[:, None]
        S.m_a[n:], S.m_b[n:], S.m_r[n:], S.m_v[n:], S.m_room[n:] = self.hswim.X - .10 * up, self.hswim.X + .36 * up, .075 * self.Lh, self.hswim.xi[:, :3], self.room[b:b + H]

    def live(self):
        life, b, t, dt, N, HW, S = self.life, self.b, self.t, self.dt, self.nem, self.HW, self.S
        for k in self.pump.step(t, now=range(len(self.tanks)) if self.gust_now else ()):
            self.note("pump_gust", -1 - k)
        self.gust_now = False
        if self.night != self._night:
            self._night = self.night
            life.set_night(self.night)
        C.places(self.lX, t, self.room, HW, N, self.felt)
        life.step(dt, self.lX, self.lF, self.lV, self.felt)
        self._feelings()
        F, h = self.F, dt / SUBSTEPS
        b.want[:], b.face[:], b.tip[:], b.stay[:], b.still[:], b.folded[:], b.spread[:] = (life.want[:F], life.head[:F], life.tip[:F], life.stay[:F], life.still[:F], life.folded[:F], life.show[:F])
        b.urgent[:] = np.maximum(life.alarm[:F], np.where(life.go[:F] > .8 * life.fastest[:F], .8, 0.0))
        tick = -1 if self.tick < 3 else self.tick                         # -1: every finger's water at once
        if self.tick % 2 == 0:
            C._shelter(N, min(2 * dt / .12, 1.0))
        C.at_fingers(t, tick, N, HW)
        C.stations(dt, self.tick < 2, b.X, b.R, b.p.r, b.p.t, b.p.n, b.p.b, self.fish)
        C.fingers(dt, t, tick, N, self.fish, b.X, S.c, S.r, self.stick)
        p, sw, at = self.hp, self.hswim, self.room[self.ho0:self.ho0 + self.H]
        C.pieces(b.p.owner, self.room, b.X, b.R, b.p.r, t, HW, N, self.there)
        C.pieces(p.owner, at, sw.X, sw.R, p.r, t, HW, N, self.hthere)
        for q in range(SUBSTEPS):
            push = self.touch_b.press(b.swim, S, h)
            C.cost(self.fish, push)
            b.step(h, self.there, push)
            self.hpush[:] = self.touch_h.press(sw, self.still, h)
            self.hmet += self.hpush.reshape(self.H, -1, 3)[:, :4].sum(1)
            C.horses(h, sw.X, sw.R, sw.xi, p.r, p.first, self.hk, self.grip, self.perch, self.target_h, self.wish, self.lean, self.yawf, self.effort, self.phase_h, self.hpush, self.felt_h, at, HW, t - dt + (q + 1) * h)
            sw.step(h, water=lambda _: self.hthere, push=self.hpush)
        C.walk(dt, t, self.sh_pos, self.sh_on, self.sh_head, self.sh_vel, self.sh_goal, self.sh_walking, self.sh_wk, self.sh_gait, self.sh_normal, self.sh_hold, self.sh_tank, S, HW)
        self._small(dt)
        self._gather()
        self.touched_by(self.touch_b), self.touched_by(self.touch_h)

    def _feelings(self):
        life = self.life
        for i in np.flatnonzero(self.fish.stung):                         # the fingers sting whoever is no clownfish
            if life.alarm[i] < .3:
                a = int(np.argmin(np.linalg.norm(self.nem_c - self.lX[i], axis=1)))
                life.startle(i, self.nem_c[a], .8, after_s=0)
                self.note("stung", int(i), quiet=True)
        for _, what, i in life.news():
            self.note(f"{life.name[i]} {what}", i, quiet=what not in ("sees off", "rises", "changes ledge", "lets go"))

    def _small(self, dt):
        """What is felt and shown at leisure: the anemones drawing in, the shrimps' rocking and feelers, the seahorses' necks and tails."""
        D, N = self.draws_in, self.nem
        self.nem_touched += np.where(N.hit > 0, (1 - self.nem_touched) * min(dt / D["in_s"], 1.0), -self.nem_touched * min(dt / D["out_s"], 1.0))
        want = (1 - D["night"] * self.night) * (1 - D["share"] * self.nem_touched)
        N.open[:] += np.clip(want - N.open, -dt / .4, dt / 2.0)
        s, t, rng = self.cast.by_name["shrimp"]["shows"], self.t, self.rng
        for j in range(self.n_shrimp):
            if (self.tick + 5 * j) % 10 == 0:                             # it notices a fish six times a second
                fish = self.b.X[self.room[:self.F] == self.sh_tank[j]]
                self.sh_near[j] = len(fish) > 0 and float(((fish - self.sh_pos[j]) ** 2).sum(1).min()) < s["notice_m"] ** 2
            near = self.sh_near[j]
            self.sh_hard[j] += ((1.0 if near else .25) - self.sh_hard[j]) * min(dt, 1.0)
            for f in range(2):
                if t > self.feel_at[j, f]:                                # each feeler wanders by itself, and turns to a fish that is near
                    self.feel_to[j, f], self.feel_at[j, f] = np.clip(.6 + rng.uniform(-.3, .3), -1, 1) if near else rng.uniform(-1, 1), t + rng.exponential(1 / s["feeler_hz"])
        self.sh_rock += s["rock_hz"] * dt
        self.feel += (self.feel_to - self.feel) * min(dt / .5, 1.0)
        self.curl += np.where(self.grip > .5, np.minimum(1 - self.curl, dt / .6), -np.minimum(self.curl, dt / .5))
        self.bow += (self.bow_to - self.bow) * min(dt / 1.5, 1.0)
        self.lean_to *= (self.grip > .5)[:, None]                         # it swims upright, and takes hold upright
        self._lean_off()
        self.lean += (self.lean_to - self.lean) * min(dt / self.lean_s, 1.0)
        self.head += (self.head_to - self.head) * min(dt, 1.0)
        self.snap[:] = np.maximum(self.snap - dt / .2, 0.0)

    def _lean_off(self):
        """A lean goes until the body meets a fan, stone, sand or glass. There the tail stops pushing into it: the lean keeps only its part along what it
        met (from beside), or eases off (from below). A fan is a thin plate: a couple that pushed on would drive the trunk through it."""
        for h in np.flatnonzero((self.grip > .5) & (np.abs(self.hmet).sum(1) > 0)):
            n, f = self.hmet[h], -self.hswim.R[h][:, 2]
            g = np.array([f[0], f[2]]) / max(np.hypot(f[0], f[2]), 1e-9)                # its face, level (x, z)
            side, m = np.array([-g[1], g[0]]), n[[0, 2]]
            if np.linalg.norm(m) < .3 * np.linalg.norm(n):
                self.lean[h] *= .9
            else:
                m = m / np.linalg.norm(m)
                p, r = self.lean[h]
                L = np.sin(p) * g + np.cos(p) * np.sin(r) * side                 # where it leans, level
                into = L @ m
                if into < 0:
                    L = L - into * m
                    p = np.arcsin(np.clip(L @ g, -1, 1))
                    self.lean[h] = p, np.arcsin(np.clip(L @ side / max(np.cos(p), 1e-6), -1, 1))
            self.lean_to[h] = self.lean[h]
        self.hmet[:] = 0.0

    def __setstate__(self, d):                                            # a kept world (aquarium/tools/kept.py): life.py's two flags are views of one array again
        self.__dict__.update(d)
        self.__dict__.setdefault("hmet", np.zeros((self.H, 3)))
        life = self.life
        life.hang, life.stay = life.flags[:, LF.C.HANG], life.flags[:, LF.C.STAY]

    # ------------------------------------------------------------------------------------------------ the interface

    def ask(self, species, what):
        if species == "pump":
            self.gust_now = True
            return True
        return self.life.event(f"{species}_{what}")

    WORDS = {("clown", "out"): "goes out for a speck", ("clown", "see_off"): "sees one off", ("clown", "guard"): "sees off a tang", ("clown", "flee"): "is seen off", ("tang", "graze"): "grazes",
             ("tang", "lap"): "laps the tank", ("tang", "clean"): "is cleaned", ("tang", "flee"): "flees", ("mandarin", "peck"): "pecks", ("mandarin", "hop"): "hops", ("mandarin", "rise"): "rises",
             ("shrimp", "walk"): "walks", ("shrimp", "move"): "changes ledge", ("shrimp", "greet"): "greets a fish", ("seahorse", "move"): "swims to another perch",
             ("seahorse", "hop"): "hops to a near perch", ("seahorse", "lean"): "leans out on its hold"}

    def doing(self):
        life = self.life
        out = {i: self.WORDS.get((life.name[i], do), "") for i, do in enumerate(life.on)}
        for i in life.who[life.names.index("mandarin")]:
            if out[i] == "hops" and life.there(i):
                out[i] = ""
        return {i: w for i, w in out.items() if w}

    def gust_level(self, k) -> float:
        """0..1: how hard the pump blows into tank k now."""
        return float(self.pump.gust(self.t, int(k)))

    def fingers(self):
        """Every anemone's fingers as they lie now: (strands, points, 3) world metres, each strand's radius, and which anemone it is of."""
        return self.nx, self.nrad, self.nof

    def shapes(self):
        C.for_shader(self.nx, self.points)
        jumped = int(bool(self.teleported.any()))
        return [(j, jumped, None, row) for j, row in enumerate(self.points)], self.points.shape[1]

    def shrimp_axes(self, j):
        (a, b, c), (x, y, z) = self.sh_normal[j].tolist(), self.sh_head[j].tolist()
        n = math.sqrt(a * a + b * b + c * c)
        a, b, c = a / n, b / n, c / n
        d = x * a + y * b + z * c
        x, y, z = x - d * a, y - d * b, z - d * c
        n = math.sqrt(x * x + y * y + z * z)
        x, y, z = x / n, y / n, z / n
        u, v, w = y * c - z * b, z * a - x * c, x * b - y * a             # its right
        r = self.rocking(j) * self.rock_most                              # the rocking: a roll about the way it faces
        cr, sr = math.cos(r), math.sin(r)
        return np.array([[u * cr + a * sr, a * cr - u * sr, -x], [v * cr + b * sr, b * cr - v * sr, -y], [w * cr + c * sr, c * cr - w * sr, -z]])

    def rocking(self, j) -> float:
        return math.sin(2 * math.pi * float(self.sh_rock[j])) * float(self.sh_hard[j])

    def write(self, records):
        """All the kinds in one call (a call for each took 1 ms), then each kind's share into its own records. What the fields mean: RECORDS."""
        c, F, n, H, e = self.cast, self.F, self.n_shrimp, self.H, self.effort
        s, h, a = slice(F, F + n), slice(F + n, F + n + H), slice(F + n + H, c.n)
        b, (X, R, q, k, x) = self.b.state(slice(0, F)), self.out
        X[:F], X[s], X[h], X[a] = self.b.X, self.lX[s], self.hswim.X, self.nem_c
        R[:F], R[h] = self.b.R, self.hswim.R
        for j in range(n):
            R[F + j] = self.shrimp_axes(j)
            k[F + j, 0] = self.rocking(j)
        for to, name in enumerate(("phase", "amp", "bend", "pect", "pamp")):
            q[to, :F] = b[name]
        q[0, s], q[1, s], q[3, s], q[4, s] = self.sh_gait, np.linalg.norm(self.sh_vel, axis=1) / self.sh_wk[:, 0], self.sh_rock, self.sh_hard
        q[0, h], q[1, h], q[2, h], q[3, h], q[4, h] = self.phase_h[:, 0], e[:, 0], self.head, self.phase_h[:, 1], np.abs(e[:, 1]) + np.abs(e[:, 2])
        q[1, a] = self.nem_open
        k[:F], k[s, 1:], k[h, 0], k[h, 1], k[h, 2], k[a, 2] = b["k"], self.feel, self.curl, self.bow, self.snap, self.nem_touched
        x[:F, :2], x[h, 0], x[h, 1], x[h, 2], x[a, 1] = b["x"], e[:, 1], e[:, 2], self.grip, self.nem.side
        for j, (lo, hi) in enumerate(self.nem_strands):
            k[a.start + j, :2] = 10 * (self.nx[lo:hi, -1, ::2].mean(0) - self.nem_c[j, ::2])
            x[a.start + j, 0] = self.gust_level(self.nem_k[j])
        J = self.joined
        J["flags"] = 0
        base.write_bodies(J, X, R, *q, k=k)
        x = base.signed(x)
        for kind in c.species:
            rec, who = records[kind["name"]], c.slots(kind["name"])
            for f in ("p", "q", "phase", "pect", "amp", "pamp", "bend", "k"):
                rec[f] = J[f][who]
            rec["flags"] |= J["flags"][who]
            if m := rec["x"].shape[1] if "x" in rec.dtype.names else 0:
                rec["x"] = x[who, :m]

    def surge(self):
        return self.water.params(self.t, self.sent_at)

    def stats(self):
        return {"doing": self.life.report()["doing"], "mpc": {f"HomeReef.Gust{k}": round(self.gust_level(k), 3) for k in range(len(self.tanks))}}

    def animals(self) -> list[dict]:
        """Every animal now, for the films and the tests: its slot, kind, tank, middle, axes, length and what it is doing."""
        out = []
        for i in range(self.n):
            kind = self.life.name[i]
            R = self.b.R[i] if i < self.F else self.shrimp_axes(i - self.sh0) if kind == "shrimp" else self.hswim.R[i - self.ho0]
            out.append({"slot": i, "kind": kind, "tank": int(self.room[i]), "pos": self.lX[i].copy(), "axes": np.array(R), "length": float(self.L[i]), "do": self.life.on[i]})
        return out


# ---------------------------------------------------------------------------------------------------------------- for the counter (tools/encounters.py)

def only_animals(world):
    """Without the anemones: they are always there."""
    b = world.bodies()
    ok = b.kind != "anemone"
    return base.Bodies(*(v[ok] for v in b))


def hidden(world, eye, X) -> np.ndarray:
    """Which places have a stone or a coral between them and the eye, as it looks: everything behind the glass 1.36 times nearer to it."""
    from aquarium.tools.encounters import behind
    k = int(np.argmin(np.abs(world.origin[:, 0] - eye[0])))
    S, true = world.S, np.array([1, 1, 1 / TS.K])
    m = np.flatnonzero((S.room == k) & (S.what <= CORAL) & (S.form == SO.ELLIPSOID))
    return behind(np.asarray(eye, float), np.asarray(X, float) * true, S.c[m] * true, S.r[m] * true)


def also(world, seen, tally):
    """What the view's note says must be seen."""
    w = world
    clowns = range(*w.cast.slots("clown").indices(w.n))
    far = [min(float(np.linalg.norm(w.lX[i] - w.mid[a]) / (.4 + .6 * w.nem_size[a])) for a in range(len(w.nem_c))) for i in clowns]
    tally["a fish touches the fingers"] += bool(w.nem.touch.any())
    tally["a clownfish within 10 cm of the crown's middle"] += min(far) < .10
    tally["every clownfish at the anemone (13 cm)"] += max(far) < .13
    tally["no clownfish at the anemone"] += min(far) > .13
    tally["the pump blows on the anemone"] += w.gust_level(0) > .5
    tally["a tang goes across the open water"] += any(w.life.on[i] == "lap" for i in w.life.who[1])
    tally["a seahorse swims"] += bool((w.grip < .5).any())
    tally["a mandarin fish is off the ground"] += any(not w.life.still[i] for i in w.life.who[2])


SEEN = {"hidden": hidden, "also": also, "bodies": only_animals}


if __name__ == "__main__":                      # compile it all into the cache that the service reads
    import time
    w = World(None, 1)
    began = time.perf_counter()
    for _ in range(600):
        w.step()
    print(f"{(time.perf_counter() - began) / 600 * 1000:.2f} ms a step; {len(w.message(0, 0.0))} bytes a message")
