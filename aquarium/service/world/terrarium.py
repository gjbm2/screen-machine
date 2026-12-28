"""Two terrarium enclosures, one behind each TV: the world of the scene `terrarium`. River turtles that swim, haul out under the lamp, lie there and go
back in; an emerald tree boa on its branch (left); silver dollars, tetras and dart frogs. Every number is in aquarium/scene/terrarium.json; the film, the
counts and what is still wrong: aquarium/handover/wip/terrarium/world.md.

  the set      terrarium_set.py: ground, wood, rock, leaves, from the scene's file
  turtles      terrarium_turtle.py: one swim.Pieces and one swim.Swim for all six; legs that row, walk, climb
  boa, frogs   terrarium_small.py
  fish         the platform's own: fins.py for the bodies, life.py for the urges and the look round, solids.py for the touch, flow.py for the water.
               The turtles are to them (and to the frogs) moving solid things, two capsules each.
  the splash   what drops into the water frightens the fish near it, and breaks the surface

What it sends beyond the record's own fields. Turtle (`extra` 41; everything -1..1; the body's axes are right, up, tail):
  phase        its stroke (the front left leg's); amp: how hard its legs work, 0..1
  x[0]         how far its neck is out: 0 drawn in, 1 stretched
  x[1], x[2]   where its head looks, over 1.2 radians: to its right, up
  x[3..14]     where its four ankles are, each from its own hip (HIP) in 1.25 leg lengths (LEG): right, up, tail; front left, front right, hind left, hind right
  x[15..26]    the way each foot's toes point, a unit vector in the body's axes, in the same order
  x[27..38]    the way each foot's sole faces, the same
  x[39]        how wet its shell is: 1 just out of the water, 0 dry
  x[40]        how far its eyes are shut, 0..1 (the material draws the lid over the eyeball)
  k[0..2], bend  how far each foot's web is spread, 0 folded .. 1: front left, front right, hind left, hind right
Boa: the record is its head (place, axes); amp: its tongue, 0 in .. 1 out; phase: the tongue's flutter; pect: its breath. Its body is SHAPE row 0:
  64 points from tail to snout, w = its half width there (cm).
Silver dollar, tetra: fins.py's record (x[0] half of left side fin up less right; x[1] the brake).
Frog: amp: its hind legs, 0 folded .. 1 straight; bend: how low it crouches 0..1; phase: its throat's beat; pamp: how strongly the throat beats.
SHAPE rows 1, 2 (left, right tank): the last 64 places where something broke the surface: x, y; z = seconds ago x 10; w = how hard 0..1 x 100 (0: none).
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world import base
from aquarium.service.world import fins as FN
from aquarium.service.world import flow
from aquarium.service.world import life as LF
from aquarium.service.world import solids as SO
from aquarium.service.world import tank_shell as TS
from aquarium.service.world import terrarium_set as T
from aquarium.service.world import terrarium_small as SM
from aquarium.service.world import terrarium_turtle as TT
from aquarium.service.world.tanks import tanks

VIEW = "terrarium"
EVENTS = base.events(VIEW)
SUBSTEPS = 1                                    # the fish: 60 a second. fins.md asks for 120; measured A/B here (world.md, round 3): 3.5 ms a step against 4.2, chatter .10 against .08, no deeper into the set
CAPS = 2                                        # capsules a turtle, for those who keep out of its way
BREAKS = 64


class Cast(base.Cast):
    view = VIEW

    def __init__(self, seed: int, scene=None):
        super().__init__(seed, scene)
        self.tank = np.concatenate([np.repeat(np.arange(len(s["in_tank"])), s["in_tank"]) for s in self.species])

    def members(self, row):
        return {"length": np.array(row["lengths_m"][: row["count"]], float)} if "lengths_m" in row else {}


class World(base.World):
    Cast = Cast

    # ------------------------------------------------------------------------------------------------ the set and who is in it

    def build(self):
        sc, c = self.scene, self.cast
        self.tanks = tanks(self.views, [TS.terrarium(depth=t["shell"]["depth"], water=sc["water_share"]) for t in sc["tanks"]])
        high = [t.shell.height for t in self.tanks]
        self.sets = [T.Enclosure(t, T.level(sc, h)) for t, h in zip(sc["tanks"], high)]
        self.middle = np.array([t.origin + [0, h / 2, 0] for t, h in zip(self.tanks, high)])          # where an enclosure's own frame stands in the world
        half = [t.shell.width / 2 for t in self.tanks]
        self.box = [(m[0] - w, m[0] + w, m[1] - h / 2, m[1] + e.wl, m[2] - e.depth, m[2]) for m, w, h, e in zip(self.middle, half, high, self.sets)]
        turtles = c.slots("turtle")
        self.T_room = c.tank[turtles]
        n = len(self.T_room)
        self.S = SO.make(rooms=[{"box": b, "air": False, "bed": self._ground(k)} for k, b in enumerate(self.box)],
                         solids=[self._solid(s, k) for k, e in enumerate(self.sets) for s in e.solids(leaves=False)], moving=CAPS * n)
        # -- turtles, each in its own enclosure's frame
        self.turtles = TT.Turtles([TT.Pool(e, w) for e, w in zip(self.sets, half)], [t["turtles"] for t in sc["tanks"]], self.T_room, c.length[turtles],
                                  self._begins(), c.by_name["turtle"]["urges"], self.seed)
        self._as_solids()
        # -- the boa and the frogs
        self.boa = None
        if c.by_name["boa"]["count"]:
            k = int(c.tank[c.slots("boa")][0])
            self.boa = SM.Boa(c.by_name["boa"], lambda p: self.middle[k] + self.sets[k].at(p), k, self.S, np.random.default_rng([self.seed, 31]), self.night)
        self.frogs = None
        if c.by_name["frog"]["count"]:
            k = int(c.tank[c.slots("frog")][0])
            self.frogs = SM.Frogs(c.by_name["frog"], c.length[c.slots("frog")], k, self.S, self.box[k], np.random.default_rng([self.seed, 32]))
        # -- the fish
        self.fish = [s for s in c.species if s["name"] in ("dollar", "tetra")]
        self.F = np.concatenate([np.arange(c.n)[c.slots(s["name"])] for s in self.fish])
        self.F_room, L = c.tank[self.F], c.length[self.F]
        self.f_at = {s["name"]: slice(a, a + s["count"]) for s, a in zip(self.fish, np.r_[0, np.cumsum([s["count"] for s in self.fish])])}
        both = range(len(self.sets))
        low = LF.on_bed(self.S, 0) + LF.on_bed(self.S, 1)
        low = LF.Places(low.at + [0, .05, 0], room=low.room)
        roots = LF.on_stones(self.S, 0, per=60, clear=.02) + LF.on_stones(self.S, 1, per=60, clear=.02)
        self.life = LF.Life(self.fish, L, self.S, seed=self.seed, tank=self.F_room, night=self.night, places={"low": low, "roots": roots})
        X, yaw = self.life.deal()
        self.life.begin(X, yaw)
        self.b = FN.Bodies(self.fish, L, X, yaw, self.seed)
        self.felt = SO.Touch(self.b.p, self.F_room, self.b.half, self.b.tall)
        self.water = flow.Flow([{"bed": 0.0, "surface": e.wl + h / 2, **sc["water"]} for e, h in zip(self.sets, high)], self.seed,
                               origin=np.array([t.origin for t in self.tanks]))
        kicks = [s.get("kicks") for s in self.fish]
        self.over, self.under = (np.concatenate([np.full(s["count"], (k or {"over": 0, "under": 0})[w], float) for s, k in zip(self.fish, kicks)]) for w in ("over", "under"))
        self.glides, self.wished = np.zeros(len(self.F), bool), np.zeros((len(self.F), 3))
        # -- what broke the surface: x, z, when, how hard
        self.breaks = np.zeros((len(self.sets), BREAKS, 4))
        self.next_break = np.zeros(len(self.sets), int)
        self.gone, self.was_under, self.was_wet = np.zeros(n), self.turtles.s["under"].copy(), np.zeros(0 if self.frogs is None else self.frogs.n, bool)
        self._night, self._touched = self.night, np.zeros((n, 5), np.int64)

    def _begins(self):
        rows = [list(t["turtles"]["begins"]) for t in self.scene["tanks"]]
        taken = [0] * len(rows)
        out = []
        for k in self.T_room:
            out.append(tuple(rows[k][taken[k] % len(rows[k])]))
            taken[k] += 1
        return out

    def _ground(self, k, cell=.02):
        """The bed as solids.py takes it: its height at a grid of places, world metres."""
        x0, x1, _, _, z0, z1 = self.box[k]
        nx, nz = int(round((x1 - x0) / cell)) + 1, int(round((z1 - z0) / cell)) + 1
        cx, cz = (x1 - x0) / (nx - 1), (z1 - z0) / (nz - 1)
        gx, gz = np.meshgrid(x0 + cx * np.arange(nx), z0 + cz * np.arange(nz))
        P = np.stack([gx.ravel(), 0 * gx.ravel(), gz.ravel()], 1) - self.middle[k]
        return {"x0": x0, "z0": z0, "cell": (cx, cz), "h": (self.sets[k].height(P) + self.middle[k][1]).reshape(nz, nx)}

    def _solid(self, s, k):
        m = self.middle[k]
        if s["k"] == "cap":
            return {"form": "capsule", "room": k, "from": m + s["a"], "to": m + s["b"], "radius": s["r"], "what": 1}
        return {"form": "ellipsoid", "room": k, "at": m + s["c"], "half": s["r"], "turn": s["rot"], "what": 2}

    def _as_solids(self):
        """Each turtle as two capsules side by side, for the fish and the frogs."""
        t, S = self.turtles, self.S
        L, R, X = t.L[:, None], t.swim.R, t.swim.X + self.middle[self.T_room]
        X = X + R[:, :, 1] * .02 * L
        v = t.swim.xi[:, :3]
        for c, side in enumerate((-1.0, 1.0)):
            at = X + R[:, :, 0] * side * .20 * L
            S.m_a[c::CAPS], S.m_b[c::CAPS], S.m_v[c::CAPS] = at - R[:, :, 2] * .30 * L, at + R[:, :, 2] * .28 * L, v
            S.m_r[c::CAPS] = .175 * t.L
            S.m_room[c::CAPS] = self.T_room

    # ------------------------------------------------------------------------------------------------ a tick

    def live(self):
        dt = self.dt
        if self.night != self._night:
            self._night = self.night
            self.life.set_night(self.night)
            self.turtles.set_night(self.night)
            if self.boa:
                self.boa.night = self.night
        self.turtles.tick(dt)
        self._as_solids()
        self._turtles_say()
        if self.boa:
            self.boa.tick(dt)
            for word in self.boa.said:
                self.note(word, self.cast.slots("boa").start, quiet="tongue" in word)
            self.boa.said.clear()
        if self.frogs:
            f, k = self.frogs, self.frogs.room
            f.tick(dt, self.turtles.swim.X[self.T_room == k] + self.middle[k], self.night)
            for word, i in f.said:
                self.note(word, self.cast.slots("frog").start + i)
            f.said.clear()
            wet = f.X[:, 1] < f.wl
            for i in np.flatnonzero(wet & ~self.was_wet):
                self._splash(k, f.X[i], .3, "frog falls in", self.cast.slots("frog").start + int(i))
            self.was_wet = wet
        self._fish(dt)

    def _fish(self, dt):
        life, b, h = self.life, self.b, dt / SUBSTEPS
        there = self.water.velocity(b.X, self.t, self.F_room)
        if self.tick % 2 == 0:                                     # 30 looks and wishes a second are plenty for a fish; its reflexes run on
            life.step(2 * dt, b.X, np.ascontiguousarray(b.fwd), np.ascontiguousarray(b.vel), there)
            life.give(b)
            self.wished[:] = b.want
        b.want[:] = self.wished
        # kick and glide: it beats until it is faster than it wants, holds still until it is slower
        ask = np.sqrt((life.want ** 2).sum(1))
        has = (b.vel * life.want).sum(1) / np.maximum(ask, 1e-6)
        kind = (self.over > 0) & (ask > .8 * b.L) & (life.alarm < .3)
        self.glides = kind & np.where(self.glides, has > self.under * ask, has > self.over * ask)
        b.coast[:] = self.glides
        push = kind & ~self.glides
        b.want[push] *= 1.5
        b.want[self.glides] *= .35
        for _ in range(SUBSTEPS):
            b.step(h, there, self.felt.press(b.swim, self.S, h))
        self._clear(b)
        self.touched_by(self.felt)
        if self.tick % 6 == 0:                                                                         # a turtle comes at it: out of its way at once
            self._from_turtles()
        for _, what, i in life.news():
            self.note(what.replace(" ", "_"), int(self.F[i]), quiet=True)

    def _clear(self, b):
        """A fish's middle is never in what is around it. Every touch on a body bears an equal share (solids.press), so a fish caught between two things
        was pressed into one of them: a turtle rising under one at the surface lifted it out, its middle 1.6 mm over the water at the north shore, and
        one pinned on the bed went up to 11 mm into it (28 Dec, every step of ten minutes; the tests look every 30th). A real one is not lifted or buried:
        it slips aside. Its middle is put back a twentieth of its length clear of the nearest (the surface, the bed, the glass, the set; a turtle's own
        touch and the fish's startle see to that) and it loses its speed into it; twice, for one in a corner. Its momentum is left alone: taking it again
        from the velocity (swim.Pi = None) threw fish 75 mm into the bed."""
        clear = .05 * b.L
        for _ in range(2):
            gap, way, kind, _ = SO.nearest_many(b.X, self.F_room, self.S)
            j = np.flatnonzero((gap < clear) & (kind != SO.STEM))
            if not len(j):
                break
            way = way[j]
            b.X[j] += way * (clear[j] - gap[j])[:, None]
            into = np.minimum((b.xi[j, :3] * way).sum(1), 0.0)
            b.xi[j, :3] -= into[:, None] * way
        top = np.array([q[3] for q in self.box])[self.F_room] - clear                    # and last the surface, whatever else is nearer (a turtle under it)
        j = np.flatnonzero(b.X[:, 1] > top)
        b.X[j, 1] = top[j]
        b.xi[j, 1] = np.minimum(b.xi[j, 1], 0.0)

    def _from_turtles(self):
        """A shell that moves and is nearly at a fish startles it: the look round is for things that keep still."""
        S, u, X = self.S, self.scene["splash"], self.b.X
        v = np.linalg.norm(S.m_v, axis=1)
        for m in np.flatnonzero(v > u["shell_ms"]):
            a, d = S.m_a[m], S.m_b[m] - S.m_a[m]
            q = a + np.clip((X - a) @ d / (d @ d), 0, 1)[:, None] * d
            gap = np.linalg.norm(X - q, axis=1) - S.m_r[m] - .15 * self.b.L
            for j in np.flatnonzero((gap < u["shell_m"]) & (self.F_room == S.m_room[m]) & (self.life.alarm < .3)):
                self.life.startle(j, q[j], u["shell"], after_s=.05)

    def _turtles_say(self):
        t, first = self.turtles, self.cast.slots("turtle").start
        for what, i in t.notes:
            self.note("turtle " + what, first + i, quiet=what == "took a breath")
        t.notes.clear()
        now = t.touches - self._touched
        self._touched = t.touches.copy()
        for name, k in (("bed", 0), ("solid", (1, 2)), ("glass", 3), ("animal", 4)):
            self.touch(name, int(now[:, k].sum()))
        under, X, v = t.s["under"], t.swim.X, t.swim.xi[:, :3]
        fast = np.sqrt((v * v).sum(1))
        for i in range(t.n):
            k = int(self.T_room[i])
            if under[i] > .5 >= self.was_under[i] and v[i, 1] < -.10:                                  # it drops in
                self._splash(k, X[i] + self.middle[k], min(-v[i, 1] / .5, 1.0), "turtle drops in", first + i)
            elif .02 < under[i] < .995:                                                                # it moves through the surface
                self.gone[i] += fast[i] * self.dt
                if self.gone[i] > .05:
                    self.gone[i] = 0.0
                    self._break(k, X[i] + self.middle[k] - t.swim.R[i, :, 2] * .4 * t.L[i], min(fast[i] / .3, 1.0) * .6)
        self.was_under = under.copy()

    def _break(self, k, at, hard):
        self.breaks[k, self.next_break[k]] = at[0], at[2], self.t, hard
        self.next_break[k] = (self.next_break[k] + 1) % BREAKS

    def _splash(self, k, at, hard, word, who):
        """Something drops into the water: rings, and a fright for the fish near it."""
        self.note(word, who)
        for a in range(5):
            self._break(k, at + .06 * np.array([math.cos(2.5 * a), 0, math.sin(2.5 * a)]), hard)
        u = self.scene["splash"]
        for j in np.flatnonzero(self.F_room == k):
            far = float(np.linalg.norm(self.b.X[j] - at))
            if far < u["reach_m"]:
                self.life.startle(j, at, u["startle"] * (1 - .6 * far / u["reach_m"]) * (.4 + .6 * hard), after_s=.10 + .25 * far)

    # ------------------------------------------------------------------------------------------------ asked, said, sent

    def ask(self, species, what):
        if species == "turtle":
            rise = what == "climb"
            who = [i for i, m in enumerate(self.turtles.minds) if m.urge in (("roam", "rest") if rise else ("lie", "bask"))]
            if not who:
                return False
            i = int(self.rng.choice(who))
            if rise:
                X = self.turtles.swim.X
                self.turtles.minds[i].begin("bask", X[i], [X[j] for j in range(len(X)) if j != i and self.T_room[j] == self.T_room[i]])
            else:
                self.turtles.minds[i].fright()
            return True
        if species == "boa":
            return bool(self.boa and self.boa.want(what))
        if species == "frog":
            return bool(self.frogs and self.frogs.hop())
        return self.life.event(f"{species}_{what}")

    WORDS = {"bask": "climbs", "lie": "basks", "leave": "goes in", "breathe": "breathes", "rest": "rests", "roam": "swims"}

    def doing(self):
        out, first = {}, self.cast.slots("turtle").start
        t = self.turtles
        for i, m in enumerate(t.minds):
            word = self.WORDS[m.urge]
            if m.urge == "bask" and t.s["under"][i] > .85:
                word = "swims"
            out[first + i] = word
        if self.boa and self.boa.does != "lies":
            out[self.cast.slots("boa").start] = self.boa.does
        if self.frogs:
            for i in np.flatnonzero(self.frogs.state != SM.SIT):
                out[self.cast.slots("frog").start + int(i)] = "hops"
        for i, do in enumerate(self.life.on):
            if do in ("flee", "dart"):
                out[int(self.F[i])] = "darts"
        return out

    def write(self, records):
        c, t = self.cast, self.turtles
        s, R, L = t.s, t.swim.R, t.L[:, None, None]
        X = t.swim.X + self.middle[self.T_room]
        feet = (t.ankle - TT.REC_HIP[None] * L) / (1.25 * TT.REC_LEG[None, :, None] * L)
        frame = t.frame()
        x = np.column_stack([frame["out"], frame["look"] / 1.2, feet.reshape(t.n, 12), t.toe.reshape(t.n, 12), t.palm.reshape(t.n, 12), t.wet, t.lids])
        base.write_bodies(records["turtle"], X, R, phase=s["ph"][:, 0], amp=t.mean, k=s["spread"][:, :3], bend=s["spread"][:, 3], x=x)
        if self.boa:
            at, axes = self.boa.head()
            base.write_bodies(records["boa"], at[None], axes[None], amp=self.boa.out_tongue, phase=3 * self.boa.tongue, pect=self.boa.breath)
        for f in self.fish:
            who = self.f_at[f["name"]]
            base.write_bodies(records[f["name"]], self.b.X[who], self.b.R[who], **self.b.state(who))
        if self.frogs:
            f = self.frogs
            base.write_bodies(records["frog"], f.X, f.R, phase=f.throat, amp=f.reach, bend=f.crouch, pamp=f.calls)

    def surge(self):
        return self.water.params(self.t, self.sent_at)

    def shapes(self):
        rows = []
        if self.boa:
            P, r = self.boa.line(BREAKS)
            rows.append((0, 0, None, 100 * np.column_stack([-P[:, 2], P[:, 0], P[:, 1], r])))
        for k, b in enumerate(self.breaks):
            age = self.t - b[:, 2]
            on = (b[:, 3] > 0) & (age < 8)
            rows.append((1 + k, 0, None, np.where(on[:, None], np.column_stack([-100 * b[:, 1], 100 * b[:, 0], 10 * age, 100 * b[:, 3]]), 0.0)))
        return rows, BREAKS

    def stats(self):
        return {"turtles": {int(k): [m.urge for i, m in enumerate(self.turtles.minds) if self.T_room[i] == k] for k in np.unique(self.T_room)},
                "awake": int(self.turtles.awake.sum()), "boa": self.boa.does if self.boa else "", "fish": self.life.report()["doing"]}


# ---------------------------------------------------------------------------------------------------------------- for the counter (tools/encounters.py)

def hidden(world, eye, X) -> np.ndarray:
    """Which places have wood, rock or ground between them and the eye (straight lines: near enough for a count)."""
    k = int(np.argmin(np.abs(world.middle[:, 0] - eye[0])))
    o, X = np.asarray(eye, float), np.asarray(X, float)
    s = np.linspace(.02, .93, 60)
    z = np.maximum(o[2] - world.box[k][5], 1e-6)
    out = np.zeros(len(X), bool)
    for i, x in enumerate(X):
        a = o + (x - o) * (z / max(o[2] - x[2], 1e-6))                                                  # where the line comes through the glass
        P = a + (x - a) * s[:, None]
        gap = SO.nearest_many(np.ascontiguousarray(P), np.full(60, k), world.S, True)
        out[i] = bool(((gap[0] < -.004) & (gap[2] != SO.STEM)).any())
    return out


SEEN = {"hidden": hidden}
