"""Two fancy goldfish tanks, one behind each TV: the world of the scene `goldfish`. Nine ryukins that browse the gravel nose-down, waddle to the next patch,
turn on the spot by their tails, hang, nose the glass, gulp at the surface and shoulder each other. Every number is in aquarium/scene/goldfish.json; the film, the
counts and what is still wrong: aquarium/handover/wip/goldfish/world.md.

It stands on the platform's shared parts (docs/AQUARIUM_PLATFORM.md): fins.py for the bodies (one swim.Pieces and one swim.Swim hold all nine; nothing sets a place
or a speed), life.py for the urges and the look round, solids.py for the set and the touch, flow.py for the slow turning of the water, bubbles.py for the air
stone. This scene's own: the double tail (goldfish_body.py), what stands in the tanks (goldfish_set.py), and two habits, below.

What it sends beyond the record, for each fish (`x`, -1..1; goldfish_move.hlsl reads it):
  x[0], x[1]   the platform's own: half of (left side fin up less right side fin up); the brake (side fins spread face on);
  x[2]         its mouth, 0 shut .. 1 a round O pushed out;
  x[3]         its tail's swing to the side, over 1.5 rad;
  x[4]         how far the fans trail the stalk, over 1.0 rad;
  x[5]         how far open the fans are, 0..1;
  x[6]         how far the water leans its belly fins over, over .6 rad;
  x[7..26]     the fans' cloth, how far each point is from where a stiff fan would have it, along the sheet's normal, + to the fish's right: left fan half way out, five
               rays from the upper edge to the lower (over .16 body lengths), the same at their ends (over .36), then the right fan's ten;
  x[27..29]    the top fin's edge, front, middle, rear, to its right (over .17).
`phase` is its tail's beat (turns): the ripple along the fans.
"""
from __future__ import annotations

import json
import math

import numpy as np

from aquarium.service.world import base
from aquarium.service.world import bubbles as BB
from aquarium.service.world import fins as FN
from aquarium.service.world import flow
from aquarium.service.world import goldfish_body as GB
from aquarium.service.world import goldfish_set as GS
from aquarium.service.world import life as LF
from aquarium.service.world import solids as SO
from aquarium.service.world import tank_shell as TS
from aquarium.service.world.tanks import tanks

VIEW = "goldfish"
EVENTS = base.events(VIEW)
SUBSTEPS = 2                                    # 120 a second: no fewer (fins.md)
SWING, TRAIL, SAIL = 1.5, 1.0, .6               # what the record's -1..1 stands for (radians)
CLOTH = np.concatenate([np.repeat([GB.HALF, GB.TIP, GB.HALF, GB.TIP], 5), [.17] * 3])      # and for the cloth (body lengths)


# ---------------------------------------------------------------------------------------------------------------- what is this scene's own in how they live

class NoseGlass(LF.Habit):
    """To one of the panes, front or ends, and up against it: its snout a centimetre or two off the glass, its mouth working, a little up and down along it."""
    numbers = {**LF.GOING, "at": "panes", "hop": [.5, 7], "for_s": [2, 6], "off": .16, "near": .6, "level": .4, "drift": .35}

    def begin(self, life, i, u):
        off = (life.pivot[i] + u["off"]) * life.L[i]
        k = life.choose(i, u["at"], u, off=off)
        if k < 0:
            return False
        out = life.places[u["at"]].out[k]
        life.mem[i].update(k=k, off=off, yaw=math.atan2(-out[0], out[2]), next=0.0)
        life.go_to(i, life.stand(i, u["at"], k, off), u["pace"])
        return True

    def go(self, life, i, u, dt):
        m, t = life.mem[i], life.t
        if "until" not in m:
            if life.there(i):
                m["until"] = t + life.draw(u["for_s"])
                life.note("noses", i)
            return not life.gave_up(i, u)
        life.work[i], life.avoid[i], life.face[i] = 1.0, .25, m["yaw"]
        if t > m["next"]:                                                   # its mouth wanders along the glass
            m["next"] = t + life.rng.uniform(.6, 1.6)
            side = np.array([math.cos(m["yaw"]), 0, math.sin(m["yaw"])])
            p = life.stand(i, u["at"], m["k"], m["off"]) + life.rng.normal(0, u["drift"] * life.L[i]) * side + [0, life.rng.normal(0, .6 * u["drift"] * life.L[i]), 0]
            if life.room_at(i, p[None])[0] > .4 * life.L[i]:
                life.spot[i], life.go[i] = p, .35 * life.pace[i]
                life.pitch[i] = life.rng.uniform(-.25, .35)
        return t < m["until"]

    def stop(self, life, i, u):
        life.work[i] = 0.0


class Browse(LF.Peck):
    """The common peck; but one whose mouth does not reach leans no steeper than `tip_most`: the common one leans on till it stands on its nose, and this round fish then goes over."""
    numbers = {**LF.Peck.numbers, "tip_most": .80}

    def aim(self, life, i, u, off, dt):
        super().aim(life, i, u, off, dt)
        m = life.mem[i]
        m["lean"], life.pitch[i] = max(m["lean"], -.35), max(life.pitch[i], -u["tip_most"])


class Through(LF.Habit):
    """Through the castle's arch: to the nearer mouth of it, then on to the other side."""
    numbers = {**LF.GOING, "at": "ways", "hop": [.5, 8], "off": 1.0, "near": .5, "level": .2, "most_s": 14.0}

    def begin(self, life, i, u):
        k = life.choose(i, u["at"], u, off=u["off"] * life.L[i])
        if k < 0:
            return False
        life.mem[i].update(k=k, stage="to")
        life.go_to(i, life.stand(i, u["at"], k, u["off"] * life.L[i]), u["pace"])
        return True

    def go(self, life, i, u, dt):
        m = life.mem[i]
        if life.gave_up(i, u):
            return False
        if m["stage"] == "to" and life.there(i):
            m["stage"] = "in"
            life.go_to(i, life.stand(i, u["at"], m["k"] ^ 1, 1.1 * life.L[i]), .9)
        elif m["stage"] == "in":
            life.avoid[i] = .35
            if life.there(i):
                life.note("through the arch", i, loud=True)
                return False
        return True


class Feed(LF.Habit):
    """Food on the water: up to it, and gulp along under the surface from flake to flake. Only when it has been asked for."""
    numbers = {**LF.GOING, "for_s": [8, 16], "hop": [.3, 2.5], "under_m": .004, "pace": 1.6, "most_s": 10.0}

    def begin(self, life, i, u):
        life.mem[i]["end"] = life.t + life.draw(u["for_s"])
        return self.next(life, i, u)

    def next(self, life, i, u):
        L, y = life.L[i], life.box[life.room[i], 3] - u["under_m"] - life.high[i]
        P = life.X[i] + life.rng.normal(0, 1.2, (24, 3)) * L
        P[:, 1] = y
        k = life.choose(i, LF.Places(P, room=life.room[i]), {**u, "hop": [0, 1e9]}, banded=False, near_others=False)
        if k < 0:
            return False
        life.go_to(i, P[k], u["pace"])
        return True

    def go(self, life, i, u, dt):
        up = life.box[life.room[i], 3] - life.X[i, 1] < life.high[i] + .35 * life.L[i]
        life.work[i], life.pitch[i] = float(up), .45 if up else 0.0
        if life.t > life.mem[i]["end"]:
            return False
        return self.next(life, i, u) if life.there(i) or life.gave_up(i, u) else True

    def stop(self, life, i, u):
        life.work[i] = 0.0


HABITS = {"peck": Browse(), "nose_glass": NoseGlass(), "through": Through(), "feed": Feed()}


def panes(tank, n=240, seed=0) -> LF.Places:
    """Places on the inside of the front glass and of the two end panes, and the way into the water there."""
    x0, x1, y0, y1, z0, z1 = tank.box
    rng = np.random.default_rng([seed, 71])
    at, out = np.zeros((n, 3)), np.zeros((n, 3))
    wide, deep = x1 - x0, z1 - z0
    which = rng.choice(3, n, p=np.array([wide, deep, deep]) / (wide + 2 * deep))
    y = rng.uniform(y0 + .16, y1 - .12, n)
    for k in range(n):
        if which[k] == 0:
            at[k], out[k] = (rng.uniform(x0 + .1, x1 - .1), y[k], z1), (0, 0, -1)
        else:
            at[k], out[k] = ((x0, x1)[which[k] - 1], y[k], rng.uniform(z0 + .15, z1 - .1)), ((1, 0, 0), (-1, 0, 0))[which[k] - 1]
    return LF.Places(at, out)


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
        self.tank, self.L = c.tank, c.length
        self.origin = np.array([t.origin for t in self.tanks])
        rooms, solids = [], []
        for k, (t, d) in enumerate(zip(self.tanks, sc["tanks"])):
            g = GS.bed_grid(d, t.shell.width)
            rooms.append({**t.room, "bed": {"x0": g["x0"] + t.origin[0], "z0": g["z0"] + t.origin[2], "cell": g["cell"], "h": g["h"] + t.origin[1]}})
            solids += [{"form": p["form"], "room": k, "at": t.origin + p["at"], "half": p["half"], "turn": p["turn"], "what": p["what"]} for p in GS.parts(d)]
        self.S = SO.make(rooms, solids)
        gravel = pane = way = None
        for k, (t, d) in enumerate(zip(self.tanks, sc["tanks"])):
            o = t.origin
            a = LF.on_bed(self.S, k, [(o[0] + x0, o[0] + x1, o[2] + z0, o[2] + z1) for x0, x1, z0, z1 in sc["browse"]["at"]], n=sc["browse"]["places"], clear=.02, seed=self.seed)
            b = panes(t, seed=k)
            b.room[:] = k
            w = GS.ways(d).reshape(-1, 3)
            e = LF.Places(o + w, np.concatenate([[w[0] - w[1]], [w[1] - w[0]]]) / np.linalg.norm(w[0] - w[1]) if len(w) else np.zeros((0, 3)), room=k)
            gravel, pane, way = (a, b, e) if gravel is None else (gravel + a, pane + b, way + e)
        self.life = LF.Life(c.species, c.length, self.S, seed=self.seed, tank=self.tank, night=self.night, habits=HABITS, places={"gravel": gravel, "panes": pane, "ways": way})
        for i, k in enumerate(self.life.kind):                                                     # each in the middle of its day: Life begins every need at nothing
            for q, u in enumerate(self.life.urges[k]):
                if u.time == LF.NEED:
                    self.life.level[i, q] = self.rng.uniform(0, 1) * self.life.ripe[i, q]
        X, yaw = self.life.deal()
        self.life.begin(X, yaw)
        self.b = FN.Bodies(c.species, c.length, X, yaw, self.seed, own={"ryukin": GB.Fan})
        self.felt = SO.Touch(self.b.p, self.tank, self.b.half, self.b.tall)
        self.water = flow.Flow([sc["water"]] * len(self.tanks), self.seed, origin=self.origin)
        self.air = BB.Bubbles(sc["bubbles"]["rows"], surface=float(self.origin[0, 1] + self.tanks[0].shell.level), seed=self.seed)
        for t, d in zip(self.tanks, sc["tanks"]):
            if "air" in d:
                x, z = d["air"]
                s = sc["bubbles"]["stone"]
                self.air.stream(at=t.origin + [x, float(GS.bed(d, x, z)) + .02, z], ml_s=s["ml_s"], radius=s["radius_mm"], velocity=(0, s["up"], 0), width=s["width"])
        self._night = self.night
        self.work, self.pump, self.mouth = np.zeros(c.n), self.rng.uniform(0, 1, c.n), np.zeros(c.n)
        self.pumps = self.rng.normal(1.0, .12, c.n).clip(.7, 1.3)

    def live(self):
        life, b, h, m = self.life, self.b, self.dt / SUBSTEPS, self.scene["mouth"]
        if self.night != self._night:
            self._night = self.night
            life.set_night(self.night)
        there = self.water.velocity(b.X, self.t, self.tank)
        life.step(self.dt, b.X, np.ascontiguousarray(b.fwd), np.ascontiguousarray(b.vel), there)
        life.give(b)
        for _ in range(SUBSTEPS):
            b.step(h, there, self.felt.press(b.swim, self.S, h))
        self.touched_by(self.felt)
        self.air.step(self.dt)
        # its mouth pumps water all the time, wide when it is at the grains or at the glass
        self.work += (life.work - self.work) * min(self.dt / .12, 1.0)
        self.pump += m["hz"] * self.pumps * (1 - .45 * life.asleep) * self.dt
        self.mouth = (m["breath"] + (m["work"] - m["breath"]) * self.work) * (.5 - .5 * np.cos(2 * np.pi * self.pump)) ** 1.5
        for _, what, i in life.news():
            self.note(what.replace(" ", "_"), i, quiet=what in ("peck", "goes up", "goes down", "rests"))

    def write(self, records):
        tail = GB.now(self.b)
        for s in self.cast.species:
            who = self.cast.slots(s["name"])
            st = self.b.state(who)
            st["phase"] = tail["wave"][who] % 1.0
            st["x"] = np.column_stack([st["x"], self.mouth[who], tail["swing"][who] / SWING, tail["trail"][who] / TRAIL, tail["open"][who], tail["sail"][who] / SAIL, tail["cloth"][who] / CLOTH])
            base.write_bodies(records[s["name"]], self.b.X[who], self.b.R[who], **st)

    def ask(self, species, what):
        """An urge comes up in one of a kind, or something happens to all of them (life.event).
        The arch is asked only of a fish whose tank has one: life.event would hand it to any free fish of the kind, and in the stone tank, which
        has no way through, the ask then waited for ever (test_every_event_is_taken_up, 25 Dec)."""
        life = self.life
        if what == "arch" and species != "all":
            k = life.names.index(species)
            has = {int(r) for r in np.unique(life.places["ways"].room)} if hasattr(life, "places") else {0}
            free = [i for i in life.who[k] if int(self.tank[i]) in has and life.asked[i] is None and (life.does[i] is None or life.does[i].name not in ("arch", "flee"))]
            if not free:
                return False
            i = int(life.rng.choice(free))
            life.asked[i] = "arch"
            life.later[i, [u.name for u in life.urges[k]].index("arch")] = life.t
            life.note("asked arch", i)
            return True
        return life.event(what if species == "all" else f"{species}_{what}")

    WORDS = {"shoulder": "shoulders", "flee": "flees", "yields": "gives way", "gulp": "gulps", "noses": "noses the glass", "arch": "goes through the arch", "feed": "feeds", "roam": "roams", "hang": "hangs"}

    def doing(self):
        """What a viewer would notice: a browse only while its mouth is at the grains."""
        out = {}
        for i, do in enumerate(self.life.on):
            word = ("browses" if self.life.work[i] >= .4 else "") if do == "browse" else self.WORDS.get(do, "")
            if word:
                out[i] = word
        return out

    def surge(self):
        return self.water.params(self.t, self.sent_at)

    def shapes(self):
        return self.air.rows(), self.air.width

    def stats(self):
        return {"doing": self.life.report()["doing"], "asleep": int(self.life.asleep.sum()), "air": self.air.report()}


# ---------------------------------------------------------------------------------------------------------------- for the counter (tools/encounters.py)

def hidden(world, eye, X) -> np.ndarray:
    """Which places have a stone, the castle or the pot between them and the eye, as it looks: everything behind the glass 1.36 times nearer to it. (Plants do not count.)"""
    k = int(np.argmin(np.abs(world.origin[:, 0] - eye[0])))
    S, o, true = world.S, np.asarray(eye, float), np.array([1, 1, TS.K])
    glass = world.origin[k, 2]
    e = np.array([o[0], o[1], glass + (o[2] - glass) * TS.K])                  # the same lines, drawn in the true water: the eye so much further back
    X = np.asarray(X, float).reshape(-1, 3)
    out = np.zeros(len(X), bool)
    who = (S.room == k) & (S.what != GS.CLUMP)
    for c, r, q, form in zip(S.c[who], S.r[who], S.q[who], S.form[who]):
        a, b = (e - c) @ q / r, ((X - c) @ q) / r
        d = b - a
        if form == SO.BLOCK:
            with np.errstate(divide="ignore", invalid="ignore"):
                t1, t2 = (-1 - a) / d, (1 - a) / d
            near, far = np.minimum(t1, t2).max(1), np.maximum(t1, t2).min(1)
            out |= (far > near) & (far > 0) & (near < .985)
        else:
            A, B, C = (d * d).sum(1), d @ a, a @ a - 1
            disc = B * B - A * C
            t = (-B - np.sqrt(np.maximum(disc, 0))) / np.maximum(A, 1e-12)
            out |= (disc > 0) & (t > 0) & (t < .985)
    return out


SEEN = {"hidden": hidden}


def read(scene=None) -> dict:
    """None: the view's own file; or a path; or a dict."""
    if scene is None:
        return base.read(VIEW)
    return scene if isinstance(scene, dict) else json.loads(open(scene).read())
