"""Two Lake Malawi rock tanks, one behind each TV: the world of the scene `cichlid`. Sixty-four mbuna that work their stones, graze them, and see
each other off. Every number is in aquarium/scene/cichlid.json; the film, the counts and what is still wrong: aquarium/handover/wip/cichlid/world.md.

It stands on the platform's shared parts (docs/AQUARIUM_PLATFORM.md): fins.py for the bodies (one swim.Pieces and one swim.Swim hold them all: side
fins that row, a tail that beats, and the water's answer; nothing sets a place or a speed), life.py for the urges and the look round, solids.py for the
stones and the touch, flow.py for the slow turning of the water. Here is only what is this scene's own:

  solids()     the stones of a tank, each as one ellipsoid: the settled heaps of aquarium/tools/cichlid_rock.py (the file that the scene names as `set`),
               or, without one, the first layout's (`heaps`, laid by stones()). The sketch and the films read the same ones;
  clefts()     places inside the heaps: where a small fish keeps itself and all of them go at dusk;
  Rival, Wander: the two habits that differ from the common ones: a quarrel with one of those it minds; swimming on from place to place;
  the shade    a fish's place among its own kind, darkened by a quarrel won and paled by one lost, over minutes.

What it sends beyond the record, for each fish (`x`, -1..1):
  x[0], x[1]   the platform's own: half of (left side fin up less right side fin up); the brake (side fins spread face on);
  x[2]         its shade, 0..1: 0 a junior, pale and its bars hardly showing; 1 a senior, bright with dark bars;
  x[3]         its back, belly and anal fins raised, 0..1: 0 laid back, 1 up, as it shows itself to a rival.
"""
from __future__ import annotations

import copy
import functools
import json
import math
import operator

import numpy as np

from aquarium.service.world import base
from aquarium.service.world import fins as FN
from aquarium.service.world import flow
from aquarium.service.world import life as LF
from aquarium.service.world import solids as SO
from aquarium.service.world import tank_shell as TS
from aquarium.service.world.tanks import tanks

VIEW = "cichlid"
EVENTS = base.events(VIEW)
SUBSTEPS = 2                                    # 120 a second: no fewer (fins.md)


# ---------------------------------------------------------------------------------------------------------------- the scene's file

def laid_over(under, over):
    """`over`'s numbers on `under`'s, dict by dict."""
    if not (isinstance(under, dict) and isinstance(over, dict)):
        return copy.deepcopy(over)
    out = {k: copy.deepcopy(v) for k, v in under.items()}
    for k, v in over.items():
        out[k] = laid_over(out[k], v) if k in out else copy.deepcopy(v)
    return out


def full(scene: dict) -> dict:
    """The scene with what `every` kind shares laid under each row, and the one dial `lively` turned into every quarrel's own clock."""
    if "every" not in scene:                    # already done
        return scene
    out = {k: v for k, v in scene.items() if k != "every"}
    out["species"] = [laid_over(scene["every"], s) for s in scene["species"]]
    for s in out["species"]:
        for name, u in s["urges"].items():
            if u.get("do", name) == "see_off":
                u["need"]["rise_s"] = u["need"]["rise_s"] / max(float(scene.get("lively", 1.0)), 1e-3)
    if isinstance(out.get("set"), str):         # the settled heaps, which stand in their own sand
        out["set"] = json.loads((base.SCENES / out["set"]).read_text())
        for t in out["tanks"]:
            t["shell"]["substrate"] = list(out["set"]["tank"]["substrate"])
    return out


def read(scene=None) -> dict:
    """None: the view's own file; or a path; or a dict."""
    if scene is None:
        scene = base.read(VIEW)
    elif not isinstance(scene, dict):
        scene = json.loads(open(scene).read())
    return full(scene)


# ---------------------------------------------------------------------------------------------------------------- the heaps

def sand(z, tank: dict):
    """The sand's height above the tank's floor, z behind the glass (negative): it climbs away from the viewer."""
    lo, hi = tank["shell"]["substrate"]
    return lo + (hi - lo) * np.clip(-np.asarray(z, float) / tank["shell"]["depth"], 0, 1)


def stones(tank: dict, wide=1.65, high=1.65 * 9 / 16) -> np.ndarray:
    """Every stone of one tank as (x, y, z, half-width, half-height, half-depth) in the tank's own frame. Each rests on the sand or on the stones already
    there, sunk well into them; none leaves the tank or comes near the surface."""
    heaps, deep = tank["heaps"], tank["shell"]["depth"]
    rng = np.random.default_rng(heaps["seed"])
    want = []
    for m in heaps["mounds"]:
        for _ in range(m["n"]):
            r = rng.uniform(*m["size"])
            off = rng.normal(0, m["spread"] / 2, 2)
            want.append((m["x"] + off[0], m["z"] + 0.75 * off[1], r, r * rng.uniform(.58, .92), r * rng.uniform(.72, 1.0), m))
    want.sort(key=lambda b: -b[2])                                  # big ones first: the small ones lodge on and between them
    done: list[tuple] = []
    for x, z, a, b, c in heaps["stones"]:
        done.append(_rest((x, 0.0, -z, a, b, c), done, tank))
    for x, z, a, b, c, m in want:
        x = float(np.clip(x, -wide / 2 + a + .015, wide / 2 - a - .015))
        z = -float(np.clip(z, c + .02, deep - c - .02))
        s = _rest((x, 0.0, z, a, b, c), done, tank)
        far = np.hypot(x - m["x"], -z - m["z"]) / m["spread"]
        if s[1] + b <= min(m["top"] * np.exp(-.5 * far * far) + 2.2 * b, high - .16):
            done.append(s)
    return np.array(done)


def solids(scene: dict, k: int, wide=1.65, high=1.65 * 9 / 16) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Every stone of tank `k` as one ellipsoid, in the tank's own frame: its middle (m, 3), its half sizes (m, 3), its own axes as columns (m, 3, 3)."""
    t = scene["tanks"][k]
    if "set" in scene:
        rows = scene["set"]["stones"][t["screen"]]
        return np.array([r["solid"]["at"] for r in rows], float), np.array([r["solid"]["half"] for r in rows], float), np.array([r["solid"].get("turn", r["turn"]) for r in rows], float)
    s = stones(t, wide, high)
    return s[:, :3], s[:, 3:], np.tile(np.eye(3), (len(s), 1, 1))


def _rest(s: tuple, under: list[tuple], tank: dict) -> tuple:
    x, _, z, a, b, c = s
    top = float(sand(z, tank)) - .30 * b
    for ux, uy, uz, ua, ub, uc in under:
        q = ((x - ux) / ua) ** 2 + ((z - uz) / uc) ** 2
        if q < 1:
            top = max(top, uy + ub * np.sqrt(1 - q))
    return (x, top + .62 * b, z, a, b, c)


def clefts(S, room: int, n=3000, clear=.020, about=.12, least=.35, seed=0) -> LF.Places:
    """Places in the water inside the heaps: with room for a fish (`clear` metres), and stone or sand within `about` metres of it on at least the share
    `least` of all sides."""
    P = LF.open_water(S, room, n=n, clear=clear, seed=seed + 7)
    k = np.arange(26) + .5
    up, turn = np.arccos(1 - 2 * k / 26), np.pi * (1 + 5 ** .5) * k
    ways = np.stack([np.sin(up) * np.cos(turn), np.cos(up), np.sin(up) * np.sin(turn)], 1)
    shut = np.zeros(len(P.at))
    for w in ways:
        near = np.zeros(len(P.at), bool)
        for far in (.4, .7, 1.0):                                   # a thin edge between two looks still counts
            gap, _, kind, _ = SO.nearest_many(np.ascontiguousarray(P.at + far * about * w), np.full(len(P.at), room, np.int64), S)
            near |= (gap < 0) & ((kind == SO.SOLID) | (kind == SO.BED))
        shut += near / len(ways)
    return LF.Places(P.at[shut >= least], room=room)


# ---------------------------------------------------------------------------------------------------------------- what is this scene's own in how they live

class Rival(LF.SeeOff):
    """At one of those it has a quarrel with, now: the nearest junior of them, not whichever junior happens to be nearest of all. One that has been
    asked for a quarrel (an event) is touchy: it minds them from twice as far."""

    def rival(self, life, i, u) -> int:
        near = u["within"] * (2.0 if life.asked[i] in ("see_off", "see_off_others", "display") else 1.0)
        d = life.X - life.X[i]
        far = np.sqrt((d * d).sum(1))
        ahead = d @ life.fwd[i] >= u["behind"] * far
        whom = np.array([name in u["whom"] for name in life.name])
        ok = whom & ahead & (life.room == life.room[i]) & (life.rank < life.rank[i]) & (far < near * life.L[i] + .3 * life.L) & (np.arange(life.n) != i)
        if not ok.any():
            life.mem[i].pop("sees", None)
            return -1
        return int(np.argmin(np.where(ok, far, np.inf)))


class Wander(LF.Roam):
    """Under way, as most of the film's fish are at any moment: round the stones or through the open water from place to place. The next place is taken up
    `soon` lengths before the last is reached, mostly ahead of its nose, so it swims on in curves and does not stop at each; at some of them (`pause`: how
    often) it does stop and hang for `pause_s`."""
    numbers = {**LF.Roam.numbers, "hop": [1.2, 4], "stops": [4, 9], "soon": 1.2, "pause": .25, "pause_s": [.5, 2.0], "ahead": 1.6}

    def go(self, life, i, u, dt):
        m = life.mem[i]
        if "until" in m:                                                    # it hangs here a moment
            if life.t < m["until"]:
                return True
        elif life.gave_up(i, u):
            return False
        elif np.linalg.norm(life.spot[i] - life.X[i]) > u["soon"] * life.L[i] and not life.there(i):
            return True
        elif life.rng.uniform() < u["pause"]:
            life.stay_here(i)
            m["until"] = life.t + life.draw(u["pause_s"])
            return True
        m["left"] -= 1
        return m["left"] > 0 and self.next(life, i, u)


HABITS = {"see_off": Rival(), "wander": Wander()}


# ---------------------------------------------------------------------------------------------------------------- the cast and the world

class Cast(base.Cast):
    view = VIEW

    def __init__(self, seed: int, scene=None):
        super().__init__(seed, read(scene))
        self.tank = np.concatenate([np.repeat(np.arange(len(s["in_tank"])), s["in_tank"]) for s in self.species])      # which tank each lives in


class World(base.World):
    Cast = Cast

    def build(self):
        sc, c = self.scene, self.cast
        self.tanks = tanks(self.views, [TS.read(t["shell"]) for t in sc["tanks"]])
        self.tank, self.L = c.tank, c.length
        self.origin = np.array([t.origin for t in self.tanks])
        self.stones = [solids(sc, k, t.shell.width, t.shell.height) for k, t in enumerate(self.tanks)]
        # the sand's heights in the world: tanks.py's `room` gives them above the tank's floor, and solids.py takes them as the world's
        sizes = sc.get("places", [[0.0, 90]])                                                      # `what` of a stone: which of these sizes it is
        self.S = SO.make(rooms=[{**t.room, "bed": tuple(float(t.origin[1] + h) for h in t.shell.substrate)} for t in self.tanks],
                         solids=[{"form": "ellipsoid", "room": k, "at": tuple(self.origin[k] + at), "half": tuple(half), "turn": turn, "what": next(m for m, (least, _) in enumerate(sizes) if max(half) >= least)}
                                 for k, all_ in enumerate(self.stones) for at, half, turn in zip(*all_)])
        # what they steer by: the same, its walls a little inside the true ones. A tail in full swing goes past what touch can hold: they keep it off the glass
        near = float(sc.get("off_walls_m", 0.0))
        steer = self.S._replace(box=self.S.box + near * np.array([1.0, -1.0, 0.0, 0.0, 1.0, -1.0]))
        both = range(len(self.tanks))
        join = lambda each: functools.reduce(operator.add, each)                                   # noqa: E731
        self.life = LF.Life(c.species, c.length, steer, seed=self.seed, tank=self.tank, night=self.night, habits=HABITS,
                            places={"stones": join([LF.on_stones(steer, k, per=per, clear=.012, what=(m,)) for k in both for m, (_, per) in enumerate(sizes)]), "clefts": join([clefts(steer, k) for k in both])})
        for i, k in enumerate(self.life.kind):                                                     # each in the middle of its day: Life begins every need at nothing
            for q, u in enumerate(self.life.urges[k]):
                if u.time == LF.NEED:
                    self.life.level[i, q] = self.rng.uniform(0, 1) * self.life.ripe[i, q]
        X, yaw = self.life.deal()
        self.life.begin(X, yaw)
        self.b = FN.Bodies(c.species, c.length, X, yaw, self.seed)
        self.felt = SO.Touch(self.b.p, self.tank, self.b.half, self.b.tall)
        self.water = flow.Flow([sc["water"]] * len(self.tanks), self.seed, origin=self.origin)
        self._night = self.night
        # its place among its own kind in its tank, 0 the last .. 1 the first; alone of its kind: in the middle
        m, r = sc["mood"], self.life.rank
        place = np.full(c.n, .5)
        for i in range(c.n):
            kin = (c.kind == c.kind[i]) & (self.tank == self.tank[i])
            if kin.sum() > 1:
                place[i] = (r[kin] < r[i]).sum() / (kin.sum() - 1)
        most = np.array([s["rank"] for s in c.species])[c.kind] / 2                                # the young and the females are pale all their lives
        self.shade_at = (m["junior"] + (m["senior"] - m["junior"]) * place) * (.4 + .6 * most)
        self.shade, self.heat = self.shade_at.copy(), np.zeros(c.n)                                # heat: what its last quarrels have done to it
        self.fins_up = np.zeros(c.n)
        self.word = [""] * c.n

    def live(self):
        life, b, h = self.life, self.b, self.dt / SUBSTEPS
        if self.night != self._night:
            self._night = self.night
            life.set_night(self.night)
        there = self.water.velocity(b.X, self.t, self.tank)
        life.step(self.dt, b.X, np.ascontiguousarray(b.fwd), np.ascontiguousarray(b.vel), there)
        life.give(b)
        for _ in range(SUBSTEPS):
            b.step(h, there, self.felt.press(b.swim, self.S, h))
        self.touched_by(self.felt)
        self._feelings()

    def _feelings(self):
        """What has just happened between them, and what it does to how they look."""
        life, m, dt = self.life, self.scene["mood"], self.dt
        for _, what, i in life.news():
            loud = what in ("sees off", "shows", "gives way")
            self.note(what.replace(" ", "_"), i, quiet=not loud)
            if what == "sees off" and (j := life.mem[i].get("j", -1)) >= 0:
                self.heat[i] += m["won"]
                self.heat[j] -= m["lost"]
        self.heat *= 1 - dt / m["fade_s"]
        np.clip(self.heat, -.6, .4, out=self.heat)
        self.shade += (np.clip(self.shade_at + self.heat, 0, 1) - self.shade) * dt / m["rise_s"]
        up = np.maximum(life.show, .55 * (life.go > .8 * life.fastest))                            # up to show itself; half up in a dash; else laid back
        self.fins_up += (up - self.fins_up) * min(dt / .15, 1.0)

    def write(self, records):
        """All the kinds in one go (they are one kind of record), then each its own: six times over, the packing cost a fifth of the whole step."""
        st = self.b.state()
        st["x"] = np.column_stack([st["x"], self.shade, self.fins_up])
        rows = np.zeros(self.cast.n, next(iter(records.values())).dtype)
        base.write_bodies(rows, self.b.X, self.b.R, **st)
        for name, rec in records.items():
            told = rec["flags"].copy()                                                             # base's own: set down anew
            rec[:] = rows[self.cast.slots(name)]
            rec["flags"] |= told

    def ask(self, species, what):
        """An urge comes up in one of a kind (life.event). A quarrel: in the one of them that has somebody to quarrel with the nearest; whether and when it
        comes to anything is still theirs."""
        life = self.life
        if species in life.names:
            k = life.names.index(species)
            q = next((q for q, u in enumerate(life.urges[k]) if u.name == what), None)
            if q is not None and isinstance(life.urges[k][q].habit, Rival):
                whom = np.isin(life.name, life.urges[k][q].u["whom"])
                free = [i for i in life.who[k] if life.asked[i] is None and life.on[i] not in (what, "flee")]
                far = [np.min(np.where(whom & (life.room == life.room[i]) & (life.rank < life.rank[i]), np.linalg.norm(life.X - life.X[i], axis=1) / life.L[i], np.inf)) for i in free]
                if not free or not np.isfinite(min(far)):
                    return False
                i = int(free[int(np.argmin(far))])
                life.asked[i], life.later[i, q] = what, life.t
                return True
        return self.life.event(what if species == "all" else f"{species}_{what}")

    WORDS = {"see_off": "sees off", "see_off_others": "sees off", "display": "shows", "flee": "flees", "yields": "gives way", "dart": "darts", "cross": "crosses", "patrol": "patrols", "mill": "mills about"}

    def doing(self):
        """What a viewer would notice: a bite only while its mouth is on the stone."""
        out = {}
        for i, do in enumerate(self.life.on):
            word = ("grazes" if self.life.work[i] >= 1 else "") if do == "graze" else self.WORDS.get(do, "")
            if word:
                out[i] = word
        return out

    def surge(self):
        return self.water.params(self.t, self.sent_at)

    def stats(self):
        return {"doing": self.life.report()["doing"], "asleep": int(self.life.asleep.sum())}


# ---------------------------------------------------------------------------------------------------------------- for the counter (tools/encounters.py)

def hidden(world, eye, X) -> np.ndarray:
    """Which places have a stone between them and the eye, as it looks: everything behind the glass 1.36 times nearer to it."""
    k = int(np.argmin(np.abs(world.origin[:, 0] - eye[0])))
    at, half, turn = world.stones[k]
    o, true = np.asarray(eye, float) - world.origin[k], np.array([1, 1, TS.K])
    P = (np.asarray(X, float) - world.origin[k]) / true                                            # where it seems to be; the eye is in the air, where it is
    into = np.einsum("mji->mij", turn) / half[:, :, None] * true                                   # from where it seems to be, to a ball of radius 1
    c = np.einsum("mij,mj->mi", into, at / true)
    a, b = np.einsum("mij,j->mi", into, o) - c, np.einsum("mij,nj->nmi", into, P - o)
    aa, ab, bb = (b * b).sum(2), (b * a[None]).sum(2), (a * a).sum(1)[None] - 1
    disc = ab * ab - aa * bb
    t = (-ab - np.sqrt(np.maximum(disc, 0))) / np.maximum(aa, 1e-12)
    return ((disc > 0) & (t > 0) & (t < .985)).any(1)


SEEN = {"hidden": hidden}
