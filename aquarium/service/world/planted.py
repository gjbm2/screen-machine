"""Two planted tanks, one behind each TV: the world of the scene `planted`. Left (south): seven wild discus that hang together among roots and leaf litter,
with forty cardinal tetras. Right (north): a green tank with eighty neon tetras. Every number is in aquarium/scene/planted.json; the film, the counts and
what is still wrong: aquarium/handover/wip/planted/world.md.

It stands on the platform's shared parts (docs/AQUARIUM_PLATFORM.md): the discus are bodies of fins.py with the minds of life.py; the set and every touch is
solids.py's; the water turns slowly by flow.py. The tetras' body and their kick are planted_tetra.py. Nothing here sets a place or a speed. Here is only what is
this scene's own:

  solids(), heights()   a tank's set as capsules and ellipsoids, and its bed, from the file's `set` and `floor` (the sketch and the films read the same);
  Look, Join, Cross, Follow   four habits: it turns where it hangs to where there is water to see; goes back to the others when it finds itself alone; goes
                        across the tank now and then; and goes along with a better that does;
  the bars              a discus's dark bars, which come up when it is uneasy and fade when it is calm.

What it sends beyond the record for each discus (`x`, -1..1; the platform's record: aquarium/handover/platform/fins.md):
  x[0], x[1]   the platform's own: half of (left side fin up less right side fin up); the brake (side fins spread face on);
  x[2]         its bars, 0..1: 0 faint, 1 dark;
  x[3]         its back, belly and anal fins raised, 0..1: 0 laid back, 1 spread, as it shows itself to another;
  x[4]         its soft back and belly fins' press, -1..1: + lifts the nose: which way their ripple runs, and how strongly.
A tetra sends nothing extra: phase, amp and bend are its kick (amp 0 while it sits), pect and pamp the flutter of its side fins.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world import base
from aquarium.service.world import fins as FN
from aquarium.service.world import flow
from aquarium.service.world import life as LF
from aquarium.service.world import planted_leaf as PL
from aquarium.service.world import planted_tetra as PT
from aquarium.service.world import solids as SO
from aquarium.service.world import tank_shell as TS
from aquarium.service.world.tanks import tanks

VIEW = "planted"
EVENTS = base.events(VIEW)
SUBSTEPS = 2                                    # 120 a second: no fewer (fins.md)
WOOD, STONE, PLANT = 1, 2, 3                    # solids' `what`
WHAT = {"wood": WOOD, "stone": STONE, "plant": PLANT}
CELL = 0.05                                     # metres between the bed's heights
STEP = 0.004                                    # metres: a limb that thins by more than this is given as more than one capsule
MOSSED = {"green": 0.010}                       # metres of moss over the wood (planted_green.coat, run 6: up to 11 mm deep), met as wood


# ---------------------------------------------------------------------------------------------------------------- the set

def bed(tank: dict, x, z):
    """The floor's height above the picture's bottom edge, in the tank's own frame: a smooth step from the front to the back, and its mounds."""
    s0, s1 = tank["shell"]["substrate"]
    k = np.clip(-np.asarray(z, float) / tank["shell"]["depth"], 0, 1)
    h = s0 + (s1 - s0) * k * k * (3 - 2 * k)
    for xc, zc, sx, sz, a in tank["floor"]["mounds"]:
        h = h + a * np.exp(-((x - xc) / sx) ** 2 - ((z - zc) / sz) ** 2)
    return h


def heights(tank: dict, origin=(0.0, 0.0, 0.0), wide=1.65) -> dict:
    """The bed as solids.make takes it."""
    deep = tank["shell"]["depth"]
    nx, nz = int(round(wide / CELL)) + 1, int(round(deep / CELL)) + 1
    x, z = np.linspace(-wide / 2, wide / 2, nx), np.linspace(-deep, 0, nz)
    X, Z = np.meshgrid(x, z)
    return {"x0": origin[0] - wide / 2, "z0": origin[2] - deep, "cell": (wide / (nx - 1), deep / (nz - 1)), "h": origin[1] + bed(tank, X, Z)}


def solids(tank: dict, room: int, origin=(0.0, 0.0, 0.0)) -> list[dict]:
    """Its limbs as capsules and its balls as ellipsoids, as solids.make takes them. The leaves lie on the bed and stop nobody."""
    o, out = np.asarray(origin, float), []
    moss = MOSSED.get(tank.get("key"), 0.0)
    for limb in tank["set"]["limbs"]:
        p = np.asarray(limb["at"], float) + o
        r = np.linspace(limb["r"][0], limb["r"][1], len(p)) + (moss if limb["what"] == "wood" else 0.0)
        for a, b, ra, rb in zip(p[:-1], p[1:], r[:-1], r[1:]):
            n = max(int(math.ceil(abs(ra - rb) / STEP)), 1)
            for q in range(n):
                u, v = q / n, (q + 1) / n
                out.append({"form": "capsule", "room": room, "from": tuple(a + (b - a) * u), "to": tuple(a + (b - a) * v), "radius": ra + (rb - ra) * (u + v) / 2, "what": WHAT[limb["what"]]})
    for ball in tank["set"]["balls"]:
        if ball["what"] != "leaf":
            c, s = math.cos(math.radians(ball.get("yaw", 0.0))), math.sin(math.radians(ball.get("yaw", 0.0)))
            out.append({"form": "ellipsoid", "room": room, "at": tuple(np.asarray(ball["at"], float) + o), "half": tuple(ball["half"]),
                        "turn": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "what": WHAT[ball["what"]]})
    return out


# ---------------------------------------------------------------------------------------------------------------- what is this scene's own in how they live

class Shoal(LF.Life):
    """life.py's engine, but a place is taken only as a flat fish takes it: another may hang close before or behind it, not beside it. (life.py keeps every
    two animals half their joint lengths apart from middle to middle, as if they were balls: these stack one in front of another, as in the film.)
    Run 5 tried the berth in each fish's own frame, with `beside` asking for a place off a fish's flank first: "one before another" stayed at 8 % (run 4: 6 to 8),
    and the discus looked round less than once a minute each (test_they_live), so it is back as run 4 had it (aquarium/handover/wip/planted/mend.md, round 3)."""

    def __init__(self, *a, berth=(.95, .42), **k):
        self.berth = berth
        super().__init__(*a, **k)

    def choose(self, i, places, u, off=0.0, frm=None, away=None, seen=False, banded=True, near_others=True, like=None) -> int:
        P = self.places[places] if isinstance(places, str) else places
        own = np.flatnonzero(P.room == self.room[i])
        others = np.flatnonzero((self.room == self.room[i]) & (np.arange(self.n) != i))
        if near_others and len(others):
            at, size = P.at[own] + P.out[own] * off, self.L[i] * np.array([self.berth[0], self.berth[0], self.berth[1]])
            apart = lambda q: (((at[:, None] - q[None]) / size) ** 2).sum(2).min(1)             # noqa: E731
            own = own[(apart(self.spot[others]) > 1) & (apart(self.X[others]) > .8)]
            kin = others[self.kind[others] == self.kind[i]]
            if u.get("beside") and len(kin):                      # among its own kind: a place next to one of them, if there is one
                by = own[np.linalg.norm(P.at[own][:, None] + (P.out[own] * off)[:, None] - self.spot[kin][None], axis=2).min(1) < u["beside"] * self.L[i]]
                own = by if len(by) else own
        if not len(own):
            return -1
        k = super().choose(i, LF.Places(P.at[own], P.out[own], self.room[i]), u, off, frm, away, seen, banded, False, like)
        return -1 if k < 0 else int(own[k])


class Look(LF.Habit):
    """It turns where it hangs and looks another way: rather where there is water before it than at a wall or a root."""
    numbers = {"turn": [.6, 1.3], "for_s": [2, 6], "open": 1.5, "sees_m": .5, "tilt": [-.3, 0.0], "content": .5, "better": .5}

    def begin(self, life, i, u):
        if not life.there(i):
            return False
        yaw = life.yaw(i)
        ways = [LF.wrap(yaw + s * life.draw(u["turn"])) for s in (-1, 1)]
        room = [self.free(life, i, a, u["sees_m"]) for a in ways]
        here = self.free(life, i, yaw, u["sees_m"])
        score = u["open"] * np.array(room) / u["sees_m"] + life.rng.gumbel(size=2) * .4
        if here > max(room) + u["better"] * u["sees_m"] and life.rng.uniform() < u["content"]:  # it has the open water before it already: it goes on looking at that
            life.stay_here(i, life.draw(u["tilt"]))
            life.mem[i]["until"] = life.t + life.draw(u["for_s"])
            return True
        life.stay_here(i, life.draw(u["tilt"]))
        life.face[i] = ways[int(np.argmax(score))]
        life.mem[i]["until"] = life.t + life.draw(u["for_s"]) + abs(LF.wrap(life.face[i] - yaw)) / .3
        return True

    def free(self, life, i, yaw, far):
        """Metres of clear water before its nose if it lay that way."""
        at = life.X[i] + LF.nose(yaw)[None] * np.linspace(.6 * life.L[i], far, 6)[:, None]
        gap = life.room_at(i, at)
        bad = np.flatnonzero(gap < .02)
        return far if not len(bad) else float(np.linspace(.6 * life.L[i], far, 6)[bad[0]]) * .8

    def go(self, life, i, u, dt):
        return life.t < life.mem[i]["until"]


class Join(LF.Hang):
    """The nearest of its kind is too far away: back to them, and it hangs there."""
    ready, again = True, (1.0, 4.0)
    numbers = {**LF.Hang.numbers, "within": 1.5, "stays": 0.0}

    def begin(self, life, i, u):
        kin = np.flatnonzero((life.kind == life.kind[i]) & (life.room == life.room[i]) & (np.arange(life.n) != i))
        if not len(kin) or np.linalg.norm(life.X[kin] - life.X[i], axis=1).min() < u["within"] * life.L[i]:
            return False
        if not super().begin(life, i, u) or life.there(i):
            return False
        life.note("joins", i)
        return True


class Cross(LF.Hang):
    """Off to another part of the tank, and it hangs there a while."""
    numbers = {**LF.Hang.numbers, "stays": 0.0}

    def begin(self, life, i, u):
        if not super().begin(life, i, u) or life.there(i):
            return False
        life.mem[i]["since"] = life.t
        life.note("crosses", i, loud=True)
        return True


class Follow(LF.Hang):
    """One of its kind has set off across the tank: it goes along, or lets it go; each makes up its mind once, a moment later."""
    ready, again = True, (.4, 2.5)
    numbers = {**LF.Hang.numbers, "stays": 0.0, "chance": .6}

    def __init__(self):
        self.decided = {}

    def begin(self, life, i, u):
        for j in np.flatnonzero((life.kind == life.kind[i]) & (life.room == life.room[i])):
            since = life.mem[j].get("since")
            if j == i or since is None or self.decided.get((i, int(j)), -1.0) >= since:
                continue
            m = life.mem[i]
            if "will" not in m:                                                                 # (its own habit has just begun: mem is new)
                m["will"] = life.rng.uniform() < u["chance"]
            self.decided[(i, int(j))] = life.t
            if not m["will"]:
                return False
            k = life.choose(i, u["at"], u, off=u["off"] * life.L[i], frm=life.spot[j])
            if k < 0:
                return False
            m["tilt"] = life.draw(u["tilt"])
            life.go_to(i, life.stand(i, u["at"], k, u["off"] * life.L[i]), u["pace"])
            life.note("follows", i, loud=True)
            return True
        return False


HABITS = {"look_round": Look, "join": Join, "cross": Cross, "follow": Follow}


# ---------------------------------------------------------------------------------------------------------------- the cast and the world

class Cast(base.Cast):
    view = VIEW

    def __init__(self, seed: int, scene=None):
        super().__init__(seed, scene)
        self.tank = np.concatenate([np.repeat(np.arange(len(s["in_tank"])), s["in_tank"]) for s in self.species])      # which tank each lives in


class World(base.World):
    Cast = Cast

    def build(self):
        sc, c = self.scene, self.cast
        self.tanks = tanks(self.views, [TS.read(t["shell"]) for t in sc["tanks"]])
        self.origin = np.array([t.origin for t in self.tanks])
        self.tank, self.L = c.tank, c.length
        self.S = SO.make(rooms=[{**t.room, "bed": heights(d, t.origin, t.shell.width)} for t, d in zip(self.tanks, sc["tanks"])],
                         solids=[s for k, d in enumerate(sc["tanks"]) for s in solids(d, k, self.origin[k])])
        self.water = flow.Flow([sc["water"]] * len(self.tanks), self.seed, origin=self.origin)
        d = c.by_name["discus"]
        rows = [d]
        self.d = c.slots("discus")
        self.t_ = slice(self.d.stop, c.slots("leaf").start if "leaf" in c.by_name else c.n)            # the tetras: after the discus, before the leaves
        L, tank = c.length[self.d], c.tank[self.d]
        wood = LF.on_stones(self.S, 0, per=26, clear=.02, what=(WOOD,))
        litter = LF.on_bed(self.S, 0, n=250, clear=.04)
        self.life = Shoal(rows, L, self.S, berth=d["keeps"]["berth"], seed=self.seed, tank=tank, night=self.night, habits=HABITS, places={"open": LF.open_water(self.S, 0, n=int(d["keeps"].get("open_places", 400)), seed=self.seed), "wood_and_litter": wood + litter, "by_wood": self.by_wood(wood, d)})
        self.life.level[:] = np.where([[u.time == LF.NEED for u in self.life.urges[0]]], self.rng.uniform(0, 1, self.life.level.shape) * self.life.ripe, self.life.level)
        X, yaw = self.life.deal()
        self.life.begin(X, yaw)
        self.b = FN.Bodies(rows, L, X, yaw, self.seed)
        self.felt = SO.Touch(self.b.p, tank, self.b.half, self.b.tall)
        self.big = SO.make(rooms=[{} for _ in self.tanks], solids=[{"form": "ellipsoid", "room": int(k), "at": (0, 0, 0), "half": (.06 * m, .43 * m, .48 * m)} for k, m in zip(tank, L)])
        self._plates()
        who = [s for s in c.species if "kick" in s]
        self.tetras = PT.Tetras(who, c.length[self.t_], c.tank[self.t_], self.S, self.origin, self.seed, self.night, big=self.big)
        f = c.by_name.get("leaf")
        self.leaves = PL.Falling(f["falling"], self.S, f["in_tank"].index(f["count"]), self.origin[f["in_tank"].index(f["count"])],
                                 self.origin[0][1] + sc["water"]["surface"], self.seed) if f else None
        self._night = self.night
        self.tip, self.tip_s, self.level = np.zeros(len(L)), float(d["keeps"]["tip_s"]), float(d["keeps"]["nose_goes"])
        self.nod, self.lead = np.zeros(len(L)), float(d["keeps"].get("nose_leads", 0.0))
        self.brace = float(d["keeps"].get("nose_braces", 0.0))
        self.bars, self.fins_up = np.full(len(L), float(d["bars"]["calm"])), np.zeros(len(L))

    @staticmethod
    def by_wood(wood, d) -> LF.Places:
        """Where they rest at night: a hand's breadth off the wood, low down."""
        out = .55 * max(d["length"])
        return LF.Places(wood.at + wood.out * out, room=wood.room)

    def _plates(self):
        """Where the discus are now, as the tetras meet them: seven flat ellipsoids that move."""
        b, S = self.b, self.big
        S.c[:] = b.X + b.R[:, :, 2] * ((.5 - b.groups[0].spine.pivot) * b.L)[:, None]
        S.q[:] = b.R
        if hasattr(self, "tetras"):
            self.tetras.big_v[:] = b.xi[:, :3]

    def live(self):
        life, b, h, tt = self.life, self.b, self.dt / SUBSTEPS, self.tetras
        if self.night != self._night:
            self._night = self.night
            life.set_night(self.night)
            tt.set_night(self.night)
        there = self.water.velocity(np.concatenate([b.X, tt.X]), self.t, self.tank)
        life.step(self.dt, b.X, np.ascontiguousarray(b.fwd), np.ascontiguousarray(b.vel), there[self.d])
        life.give(b)
        aims = life.work > 0
        to = np.where(life.hang | aims | (life.alarm > .3), b.tip, np.clip(self.level * b.tip, -.12, .12))      # under way it keeps nearly level: a flat fish rows up or down
        self.tip += (to - self.tip) * np.minimum(self.dt / np.where(aims, .3, self.tip_s), 1.0)  # and it takes up a new nose angle in its own time: no nod
        self.nod += ((b.R[:, :, 0] * b.xi[:, 3:6]).sum(1) - self.nod) * min(self.dt / .05, 1.0)
        # and it feels its nose go up or down as it begins to, and that its own two oars tip it: without this it hunted by ten degrees (fins.py feels it late)
        b.tip[:] = self.tip - self.lead * self.nod - self.brace * .5 * (b.now.cmd[:, 0] + b.now.cmd[:, 2])
        for _ in range(SUBSTEPS):
            b.step(h, there[self.d], self.felt.press(b.swim, self.S, h))
        self._plates()
        met = tt.counts.copy()
        tt.step(self.dt, there[self.t_])
        if self.leaves:
            self.leaves.step(self.dt, self.water.velocity(self.leaves.X, self.t, np.zeros(self.leaves.n, int) + self.leaves.room))
        self.touched_by(self.felt)
        self.touch("tetra on the set", tt.counts[0] - met[0])
        self.touch("tetra on a discus", tt.counts[1] - met[1])
        self._feelings()

    def _feelings(self):
        life, dt, m = self.life, self.dt, self.cast.by_name["discus"]["bars"]
        for _, what, i in life.news():
            self.note(what.replace(" ", "_"), i, quiet=what in ("peck", "joins", "rests"))
        uneasy = np.clip(np.maximum(1.5 * life.alarm, .25 * life.crowd_s / 4.0), 0, 1)
        to = m["calm"] + (m["uneasy"] - m["calm"]) * uneasy
        self.bars += (to - self.bars) * dt / np.where(to > self.bars, m["rise_s"], m["fade_s"])
        up = np.maximum(life.show, .5 * (life.go > .8 * life.fastest))
        self.fins_up += (up - self.fins_up) * min(dt / .4, 1.0)

    def write(self, records):
        b = self.b
        st = b.state()
        st["x"] = np.column_stack([st["x"], self.bars, self.fins_up, b.now.couple])
        base.write_bodies(records["discus"], b.X, b.R, **st)
        for s in self.cast.species:
            if "kick" in s:
                at = self.cast.slots(s["name"])
                who = slice(at.start - self.t_.start, at.stop - self.t_.start)
                base.write_bodies(records[s["name"]], self.tetras.X[who], self.tetras.R[who], **self.tetras.state(who))
        if self.leaves:
            base.write_bodies(records["leaf"], self.leaves.X, self.leaves.R)

    def ask(self, species, what):
        if species == "all":
            self.tetras.stir()
            return self.life.event(what)
        done, life = self.life.event(f"{species}_{what}"), self.life
        if done and what == "show" and (life.junior < 0).any() and (life.junior >= 0).any():      # felt by one that has a junior to show itself to: the least of all has none, ever
            i = life.asked.index("show")
            if life.junior[i] < 0:
                j = int(self.rng.choice([k for k in np.flatnonzero(life.junior >= 0) if life.asked[k] is None] or [i]))
                q = [u.name for u in life.urges[0]].index("show")
                life.asked[i], life.asked[j], life.later[j, q] = None, "show", life.t
        return done

    WORDS = {"cross": "crosses", "follow": "follows", "show": "shows", "yields": "gives way", "flee": "flees", "join": "joins"}

    def doing(self):
        """What a viewer would notice."""
        out = {}
        for i, do in enumerate(self.life.on):
            word = ("picks" if self.life.work[i] >= 1 else "") if do == "pick" else self.WORDS.get(do, "")
            if word:
                out[i] = word
        return out

    def surge(self):
        return self.water.params(self.t, self.sent_at)

    def stats(self):
        return {"doing": self.life.report()["doing"], "asleep": int(self.life.asleep.sum()), "kicks a tetra a minute": round(self.tetras.kicks * 60 / max(self.tetras.t * self.tetras.n, 1e-9), 1)}


# ---------------------------------------------------------------------------------------------------------------- for the counter (tools/encounters.py)

def hidden(world, eye, X, steps=24) -> np.ndarray:
    """Which places have wood, stone, a plant or the bed between them and the eye. The way of the light: straight in the water from the place on the glass
    where it is seen, which is where the line to the thing at 1 / 1.36 of its depth crosses it."""
    k = int(np.argmin(np.abs(world.origin[:, 0] - eye[0])))
    X, eye, glass = np.asarray(X, float).reshape(-1, 3), np.asarray(eye, float), world.origin[k][2]
    A = X.copy()
    A[:, 2] = glass + (X[:, 2] - glass) / TS.K
    G = eye + (A - eye) * ((eye[2] - glass) / (eye[2] - A[:, 2]))[:, None]
    u = (np.arange(steps) + .5) / steps * .97
    P = (G[:, None] + (X - G)[:, None] * u[None, :, None]).reshape(-1, 3)
    gap = SO.nearest_many(np.ascontiguousarray(P), np.full(len(P), k, np.int64), world.S, solids_only=True)[0]
    return (gap.reshape(len(X), steps) < 0).any(1)


SEEN = {"hidden": hidden}
