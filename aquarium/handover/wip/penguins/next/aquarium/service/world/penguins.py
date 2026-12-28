"""The penguins' pool behind two round windows: 28 Humboldt penguins and what they do all day (aquarium/scene/penguins.json has every number).

Most of them stand ashore, where no window sees them. One after another they plunge from the ledge over the windows or wade in, float, paddle, look
under, dive, fly under water in bursts and glides, follow one another, go round together, come to look at the things in their pool (the glass is one),
come up for air, and go out again when they have had enough. None of it is scheduled and no bird knows of a TV.

- The body: penguins_body.py, on swim.py: one Pieces and one Swim hold the birds that are in the water, and only those (`who`; a bird goes in and out of
  it as it goes in and out of the pool). Nothing else moves a bird that can be seen.
- What it wants: life.py's urges choose a habit (the classes here); a habit writes only a heading, a pace, a depth, under or not (penguins_steer.Will).
- The way there: penguins_steer.py. The pool, the rocks, the domes and the others as a touch: solids.py. The air it drags under: bubbles.py.

What is sent (the record's usual fields and 15 more): penguins_body.to_record, with every field's meaning above it. A bird ashore is sent HIDDEN.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np

from aquarium.service import protocol as P
from aquarium.service.world import base, bubbles
from aquarium.service.world import life as LF
from aquarium.service.world import penguins_body as BODY
from aquarium.service.world import penguins_set as PS
from aquarium.service.world import penguins_steer as ST
from aquarium.service.world import solids as SO
from aquarium.service.world import swim as W
from aquarium.service.world.penguins_steer import ASHORE, FLOAT, LEAP, UNDER, UP, WADE

VIEW = "penguins"
EVENTS = base.events(VIEW)
SUB = 2                                          # steps of the water a tick
LOOKS = 4                                        # each bird looks round every so many ticks: 15 times a second
WALK = .35                                       # m/s, ashore
wrap = LF.wrap


# ---------------------------------------------------------------------------------------------------------------- what they do

class _Do(LF.Habit):
    """A habit of a bird of this pool. `wet`: it is one for the water; else for ashore."""
    wet = True

    def __init__(self, w):
        self.w = w

    def begin(self, life, i, u):
        if (self.w.will.mode[i] != ASHORE) != self.wet or self.w.will.mode[i] in (LEAP, WADE):
            return self.not_here(life, i)
        return self.start(life, i, u)

    def not_here(self, life, i):
        for q, o in enumerate(life.urges[life.kind[i]]):                   # its clock begins anew: nothing piles up on it ashore that it would do all at once in the water
            if o.habit is self and o.time == LF.CLOCK:
                life._again(i, q, o)
        return False

    def until(self, life, i, u):
        life.mem[i]["until"] = life.t + life.draw(u["for_s"])
        return True

    def go(self, life, i, u, dt):
        return self.on(life, i, u, dt, life.mem[i]) and life.t < life.mem[i]["until"]

    def on(self, life, i, u, dt, m):
        return True


class Stand(_Do):
    wet, numbers = False, {"for_s": [15, 60]}

    def start(self, life, i, u):
        self.w.stroll(i)
        return self.until(life, i, u)


class Float(_Do):
    numbers = {"for_s": [4, 11]}

    def start(self, life, i, u):
        self.w.surface(i, 0.0)
        return self.until(life, i, u)

    def on(self, life, i, u, dt, m):
        self.w.fidget(i, dt)
        return True


class Paddle(_Do):
    numbers = {"for_s": [4, 12]}

    def start(self, life, i, u):
        self.w.surface(i, life.draw(self.w.row["afloat"]["pace"]))
        life.mem[i]["to"] = self.w.somewhere(i, 1.0, 6.0)
        return self.until(life, i, u)

    def on(self, life, i, u, dt, m):
        self.w.fidget(i, dt)
        return self.w.toward(i, m["to"]) > .5


class Peer(_Do):
    """Afloat, its head under, looking down and about."""
    numbers = {"for_s": [1.5, 4]}

    def start(self, life, i, u):
        self.w.surface(i, .10)
        self.w.reflex.head[i] = -life.rng.uniform(.45, .75)
        life.note("looks under", i)
        return self.until(life, i, u)

    def on(self, life, i, u, dt, m):
        if life.rng.uniform() < dt / .9:
            self.w.reflex.side[i] = life.rng.uniform(-.5, .5)
        return True

    def stop(self, life, i, u):
        self.w.reflex.head[i], self.w.reflex.side[i] = -.05, 0.0


class Preen(_Do):
    """Afloat, its bill in the feathers of one shoulder, then the other's."""
    numbers = {"for_s": [6, 16]}

    def start(self, life, i, u):
        if self.w.will.mode[i] != FLOAT:
            return False
        self.w.surface(i, 0.0)
        life.mem[i]["side"] = life.rng.choice([-1.0, 1.0])
        life.note("preens", i)
        return self.until(life, i, u)

    def on(self, life, i, u, dt, m):
        if life.rng.uniform() < dt / 5.0:
            m["side"] = -m["side"]
        f = self.w.reflex                                                  # little digs of the bill, one after another
        f.side[i] = m["side"] * (1.05 + .18 * math.sin(life.t * 9.0 + i))
        f.head[i] = -.10 + .10 * math.sin(life.t * 6.3 + 2 * i)
        s = 0 if m["side"] < 0 else 1
        f.keel[i, s] = (-.35, .70)                                         # that wing a little off its side
        return True

    def stop(self, life, i, u):
        self.w.reflex.head[i], self.w.reflex.side[i] = -.05, 0.0


class _Under(_Do):
    """Those done under water. When it has had enough it comes up, and that is still part of it."""

    def go(self, life, i, u, dt):
        m, w = life.mem[i], self.w.will
        if m.get("done"):
            return w.mode[i] in (UNDER, UP) and life.t < m["until"] + 12
        if life.t < m["until"] and self.on(life, i, u, dt, m):
            return True
        return self.enough(life, i, m)

    def enough(self, life, i, m):
        w = self.w.will
        m["done"], w.glide[i] = True, False
        if life.rng.uniform() < .5:                                       # as often as not it goes straight on to something else down there
            m["until"] = life.t - 12
            return False
        w.dive[i] = False
        return True

    def stop(self, life, i, u):
        self.w.will.glide[i] = False


class Swim(_Under):
    """Flies about under water: from place to place, at its own depth; now and then it turns right round."""
    numbers = {"for_s": [9, 24], "back_s": 20, "dash_odds": 0.0, "dash": [2.2, 3.0]}

    def start(self, life, i, u):
        self.w.down(i, "swim")
        life.mem[i]["to"] = self.w.somewhere(i, *self.w.row["swim"]["leg_m"])
        self.pace(life, i, u)
        return self.until(life, i, u)

    def pace(self, life, i, u):
        """Most legs at an easy speed; now and then one flat out, for nothing but itself (27 Dec, OWNER: 'some swim by fast')."""
        if life.rng.uniform() < u["dash_odds"]:
            self.w.will.pace[i] = life.draw(u["dash"])
            life.note("dashes", i)

    def on(self, life, i, u, dt, m):
        w = self.w
        if life.rng.uniform() < dt / u["back_s"] and w.will.mode[i] == UNDER:
            yaw = life.yaw(i) + life.rng.choice([-1, 1]) * life.rng.uniform(2.2, 3.0)
            m["to"] = life.X[i] + 4.0 * np.array([math.sin(yaw), 0, -math.cos(yaw)])
            w.will.round[i] = True
            life.note("turns back", i)
        far, f = w.toward(i, m["to"]), life.fwd[i]
        d = m["to"] - life.X[i]
        on = (d[0] * f[0] + d[2] * f[2]) / max(far * math.hypot(f[0], f[2]), 1e-6)
        if far < .9 or far < 2.6 and on < .2 or on < -.35 or w.inside(i, m["to"][None])[0]:     # there, or past it (near by or swept wide of it), or so close
            # aside that only a turn round would reach it: nobody goes back for a place it has missed
            m["to"] = w.somewhere(i, *w.row["swim"]["leg_m"])
            w.level(i)
            w.will.pace[i] = life.draw(w.row["swim"]["pace"])
            self.pace(life, i, u)
        return True


class Follow(_Under):
    """A neighbour has just gone under: after it, beside it, at its speed. Nobody follows a follower."""
    ready, again = True, (.4, .8)
    numbers = {"within_m": 2.6, "odds": .4, "for_s": [6, 16], "catch": .35, "keep_m": 1.2}

    def start(self, life, i, u):
        w = self.w.will
        near = [j for j in self.w.who if j != i and w.mode[j] == UNDER and life.t - self.w.off[j] < 1.5 and self.w.leader[j] < 0 and self.w.lapping[j] == 0
                and np.linalg.norm(life.X[j] - life.X[i]) < u["within_m"]]
        if not near or w.breath[i] < .5 or life.rng.uniform() > u["odds"]:
            return False
        j = min(near, key=lambda j: np.linalg.norm(life.X[j] - life.X[i]))
        self.w.leader[i] = j
        life.mem[i].update(j=j, side=life.rng.choice([-1.0, 1.0]) * life.rng.uniform(.7, 1.0), back=life.rng.uniform(.1, .7))
        self.w.down(i, "follow")
        life.note("follows", i, loud=True)
        return self.until(life, i, u)

    def on(self, life, i, u, dt, m):
        w, j = self.w.will, m["j"]
        if w.mode[j] != UNDER:
            return False
        v = life.vel[j] * [1, 0, 1]
        s = max(float(np.linalg.norm(v)), .2)
        f = v / s
        place = life.X[j] + v * .7 + m["side"] * np.array([-f[2], 0, f[0]]) - f * m["back"]
        # it keeps loosely to its place, which it judges over a second: aimed at where the leader's every bend put it this moment, it turned hard
        # a third of its time and beat nearly all of that (owner, 28 Dec: 'too frenetic')
        m["at"] = place if "at" not in m else m["at"] + (place - m["at"]) * min(dt / 1.0, 1.0)
        far = self.w.toward(i, m["at"])
        w.deep[i] = max(self.w.top - life.X[j, 1] + .1 * m["side"], .28)
        # the leader's own easy speed, not the one it has this moment: that rises and falls with its strokes, and a follower that matched it beat
        # three quarters of its time (27 Dec); a little more while it is behind its place, a little less while ahead
        w.pace[i] = min(max(w.pace[j] + u["catch"] * (far - .5), .6 * w.pace[j]), max(w.pace[j], self.w.row["swim"]["pace"][1]) * 1.3)
        # near its place it goes as its companion goes: it glides while the other glides (owner, 28 Dec, 'too frenetic': rowing to keep its place
        # while the other slid along, a follower beat nearly three fifths of its time)
        w.glide[i] = far < u["keep_m"] and not self.w.reflex.at.beating[j]
        return True

    def stop(self, life, i, u):
        self.w.leader[i] = -1
        super().stop(life, i, u)


class LookIn(_Under):
    """Goes to look at something in its pool: slows, stops beating, slides past with one eye to it."""
    numbers = {"off_m": [.75, 1.15], "for_s": [14, 18]}

    def start(self, life, i, u):
        P_ = self.w.things
        far = np.linalg.norm(P_.at - life.X[i], axis=1)
        w = P_.weight * np.exp(-far / 4.0) * (far > 1.2)
        if w.sum() < 1e-3 or self.w.will.breath[i] < .5:
            return False
        k = int(life.rng.choice(len(w), p=w / w.sum()))
        self.w.down(i)
        self.w.will.pace[i] = life.rng.uniform(.95, 1.25)
        life.mem[i].update(k=k, off=life.draw(u["off_m"]), side=life.rng.choice([-1.0, 1.0]), stage="to")
        return self.until(life, i, u)

    def on(self, life, i, u, dt, m):
        w, at = self.w.will, self.w.things.at[m["k"]]
        d = (at - life.X[i]) * [1, 0, 1]
        far = max(float(np.linalg.norm(d)), 1e-6)
        if m["stage"] == "to":                                            # for a place beside it: it passes, it does not stop
            aside = np.array([-d[2], 0, d[0]]) / far * m["side"]
            self.w.toward(i, at + aside * m["off"])
            w.deep[i] = min(max(self.w.top - at[1] - .1, .3), 1.2)
            if far < m["off"] + 1.0 and w.mode[i] == UNDER:
                w.glide[i] = True
                m.update(stage="by", until=life.t + life.rng.uniform(1.2, 2.2))
                life.note("looks in" if m["k"] < self.w.windows else "looks at a thing", i, loud=True)
        return True


class Potter(_Under):
    """Noses about, slowly, low down: by the floor, the rocks, the glass. A short way to the next thing, a slide up to it and a look, its head turning
    this way and that; then the next (27 Dec, OWNER: 'others should potter, explore a bit'). Nothing tells it where: what is near, and chance."""
    numbers = {"for_s": [20, 50], "pace": [.5, .9], "leg_m": [1.0, 3.5], "floor_m": [.25, .6], "look_s": 1.1, "thing_odds": .4, "by_s": [1.0, 2.5]}

    def start(self, life, i, u):
        if self.w.will.breath[i] < .5:
            return False
        self.w.down(i, "potter")
        self.next(life, i, u, life.mem[i])
        life.note("potters", i)
        return self.until(life, i, u)

    def next(self, life, i, u, m):
        w, T = self.w, self.w.things
        far = np.linalg.norm(T.at - life.X[i], axis=1)
        p = T.weight * np.exp(-far / 2.5) * (far > .9) * (far < 6.0)
        if p.sum() > 1e-3 and life.rng.uniform() < u["thing_odds"]:      # a thing near by: up to it, short of it
            at = T.at[int(life.rng.choice(len(p), p=p / p.sum()))]
            d = (at - life.X[i]) * [1, 0, 1]
            m["to"] = at - d / max(float(np.linalg.norm(d)), 1e-6) * life.rng.uniform(.6, .9)
            low = w.top - at[1]
        else:                                                              # or a little way on, near the floor
            m["to"] = w.somewhere(i, *u["leg_m"])
            low = w.top - float(w.pool.floor(np.array([m["to"][0]]), np.array([m["to"][2]]))[0]) - life.draw(u["floor_m"])
        w.will.deep[i] = min(max(low, .3), 2.0)
        w.will.pace[i] = life.draw(u["pace"])
        w.will.glide[i] = False
        m["by"] = 0.0

    def on(self, life, i, u, dt, m):
        w, f = self.w, self.w.reflex
        if life.rng.uniform() < dt / u["look_s"]:                          # a glance one way, back, the other
            f.side[i] = life.rng.uniform(-.6, .6) if f.side[i] == 0 else 0.0
        if m["by"] > 0:
            if life.t > m["by"]:
                self.next(life, i, u, m)
            return True
        far = w.toward(i, m["to"])
        if far < .5 or (far < 1.5 and w.inside(i, m["to"][None])[0]):
            w.will.glide[i] = True                                         # it slides up to it and looks
            m["by"] = life.t + life.draw(u["by_s"])
        return True

    def stop(self, life, i, u):
        self.w.reflex.side[i] = 0.0
        super().stop(life, i, u)


class Chase(_Under):
    numbers = {"within_m": 3.5, "for_s": [2.5, 6], "pace": [1.9, 2.2]}

    def start(self, life, i, u):
        w = self.w.will
        near = [j for j in self.w.who if j != i and w.mode[j] < LEAP and np.linalg.norm(life.X[j] - life.X[i]) < u["within_m"]]
        if not near or w.breath[i] < .4:
            return False
        j = int(life.rng.choice(near))
        life.mem[i]["j"] = j
        self.w.down(i, "chase")
        w.pace[i] = life.draw(u["pace"])
        life.startle(j, life.X[i].copy(), .8, by=i)
        life.note("chases", i, loud=True)
        return self.until(life, i, u)

    def on(self, life, i, u, dt, m):
        j = m["j"]
        far = self.w.toward(i, life.X[j] + .5 * life.vel[j])
        self.w.will.deep[i] = max(self.w.top - life.X[j, 1], .28)
        return far > .5 and self.w.will.mode[j] < LEAP


class Flee(_Do):
    numbers = {"for_s": [1.2, 2.6], "pace": [1.8, 2.2]}

    def start(self, life, i, u):
        w, d = self.w.will, life.X[i] - life.cause[i]
        self.w.down(i)
        w.pace[i] = life.draw(u["pace"])
        w.aim[i] = wrap(math.atan2(d[0], -d[2]) + life.rng.uniform(-.6, .6))
        life.note("flees", i, loud=True)
        return self.until(life, i, u)

    def not_here(self, life, i):
        life.alarm[i] = 0.0
        life.mem[i]["until"] = 0.0
        return True


class Lap(_Under):
    """Round the open water, all one way, those that are near together: a heading and a neighbour's, not a path."""
    numbers = {"for_s": [70, 200]}

    def start(self, life, i, u):
        w = self.w
        if len(w.who) < 3:
            return False
        w.down(i, "lap")
        w.will.deep[i] = life.draw(w.row["swim"]["lap_deep"])
        w.will.pace[i] = life.rng.uniform(1.15, 1.45)
        if not (w.lapping > 0).any():
            w.sense = life.rng.choice([-1.0, 1.0])
            life.note("sets off round the pool", i, loud=True)
        w.lapping[i] = life.rng.uniform(.75, 1.05)                         # how far out in the round it keeps
        return self.until(life, i, u)

    def on(self, life, i, u, dt, m):
        w, g = self.w, self.w.row["lap"]
        half = np.array(g["half"]) * w.lapping[i]
        d = np.array([life.X[i, 0] - g["x"], -life.X[i, 2] - w.pool.deep - g["out"]])
        e = d / half
        r = max(float(np.hypot(*e)), .05)
        along = w.sense * np.array([-e[1] * half[0], e[0] * half[1]])      # round the oval; and back to it
        along /= max(np.hypot(*along), 1e-6)
        back = -d / max(np.hypot(*d), 1e-6) * (r - 1) * 1.6
        go = along + np.clip(back, -.8, .8)
        near = w.who[(w.lapping[w.who] > 0) & (w.who != i)]                       # those going round with it, within 2.2 m
        others = near[np.einsum("ij,ij->i", life.X[near] - life.X[i], life.X[near] - life.X[i]) < 2.2 * 2.2] if len(near) else near
        if len(others):
            v = life.vel[others].mean(0)
            go += .5 * np.array([v[0], -v[2]]) / max(np.hypot(v[0], v[2]), .3)
        w.will.aim[i] = math.atan2(go[0], go[1])
        w.will.dive[i] = True
        return True

    def stop(self, life, i, u):
        self.w.lapping[i] = 0.0
        self.w.lapped[i] = life.t
        super().stop(life, i, u)


class Join(Lap):
    """Others go round: with them."""
    ready, again = True, (2, 6)
    numbers = {"within_m": 4.0, "odds": .35, "for_s": [45, 160], "rest_s": 300}

    def start(self, life, i, u):
        w = self.w
        if life.t - w.lapped[i] < u.get("rest_s", 0):                       # it has just been round with them: it has had its swim (else, with many in the
            return False                                                   # water, those that finish join those still going and a flock never ends)
        on = [j for j in w.who if w.lapping[j] > 0 and np.linalg.norm(life.X[j] - life.X[i]) < u["within_m"]]
        if not on or life.rng.uniform() > u["odds"]:
            return False
        life.note("goes round with them", i)
        return super().start(life, i, u)


class GoOut(_Do):
    """To the nearer shore, along the surface, on to it on its belly, and up."""
    numbers = {"for_s": [60, 90]}

    def start(self, life, i, u):
        w = self.w
        w.surface(i, w.row["afloat"]["pace"][1])
        w.will.land[i] = True
        x = life.X[i, 0]
        life.mem[i]["to"] = np.array([w.pool.s["left"] if x < .5 * (w.pool.s["beach"][1] + w.pool.s["bank"][0]) else w.pool.s["right"], 0, life.X[i, 2]])
        return self.until(life, i, u)

    def go(self, life, i, u, dt):
        m, w = life.mem[i], self.w
        if w.will.mode[i] == ASHORE:
            return False
        m["to"][2] = min(life.X[i, 2], -(w.pool.deep + 1.6))
        w.toward(i, m["to"])
        w.will.pace[i] = w.row["afloat"]["pace"][1] + .12
        if life.t > m["until"] and w.will.mode[i] != WADE:
            return False
        return True

    def stop(self, life, i, u):
        if self.w.will.mode[i] not in (WADE, ASHORE):
            self.w.will.land[i] = False


class GoIn(_Do):
    """From where it stands: to the ledge and off it head first, or down the beach. When one goes, those near it feel like it too."""
    wet, numbers = False, {"plunge": .6, "stirs": .1, "goes_on_s": [1.5, 4], "for_s": [40, 60]}

    def start(self, life, i, u):
        life.mem[i]["how"] = how = "plunge" if life.rng.uniform() < u["plunge"] else "wade"
        self.w.stroll(i, "ledge" if how == "plunge" else None)
        return self.until(life, i, u)

    def on(self, life, i, u, dt, m):
        w = self.w
        if m.get("in"):                                                    # it goes on out for a moment, before it thinks of anything else
            return w.will.mode[i] in (LEAP, WADE) or w.will.mode[i] == UNDER and life.t < w.leapt[i] + m["in"]
        if np.hypot(*(w.X[i] - w.spot[i])[[0, 2]]) > .05:                   # it is still walking there
            return True
        if not w.enter(i, m["how"]):                                       # somebody is in the way down there: it waits
            return True
        for j in np.flatnonzero(w.will.mode == ASHORE):
            life._stir(int(j), "go_in", u["stirs"])
        m.update({"in": life.draw(u["goes_on_s"]), "until": life.t + 60})
        return True


HABITS = {"stand": Stand, "float": Float, "paddle": Paddle, "peer": Peer, "preen": Preen, "swim": Swim, "potter": Potter, "follow": Follow, "look_in": LookIn, "chase": Chase, "join": Join,
          "lap": Lap, "go_out": GoOut, "go_in": GoIn, "flee": Flee}


# ---------------------------------------------------------------------------------------------------------------- who there is

class Cast(base.Cast):
    view = VIEW

    def members(self, row):
        n, rng = row["count"], np.random.default_rng([self.world_seed, 5])
        bands = np.array(row["bands"])[rng.integers(0, len(row["bands"]), n)]
        return {"tint": np.concatenate([bands, np.full((n, 1), 255)], 1)}      # the colour of its flipper band


# ---------------------------------------------------------------------------------------------------------------- the world

class World(base.World):
    Cast = Cast

    def build(self):
        self.row = row = self.cast.species[0]
        n, sc, rng = self.cast.n, self.scene, self.rng
        panes = PS.panes_of(sc)
        self.panes = {s: p for s, p in panes.items() if s in ("south-screen", "north-screen")}
        self.glass = {s: PS.Glass(p, sc["window"]) for s, p in self.panes.items()}
        gy = next(iter(self.glass.values())).gc[1]
        self.pool = PS.Pool(sc, gy)
        self.top = self.pool.top
        middles = [g.gc[0] for g in self.glass.values()]
        self.S = self.pool.solids(middles)
        s = row["swim"]
        self.ways = ST.Ways(self.top, s["look_ahead_s"], *s["look_ahead_m"], s["apart_m"], math.radians(s["behind_deg"]), s["bend"], s["ease"], s["sweep_m"], s["swing"],
                            s["settle_s"], s["arc_m"], s["tilt"], s["porpoise"]["pace"], math.radians(s["porpoise"]["slope_deg"]))
        at, weight = [], []
        for t in row["things"]:                                            # the windows come first
            if t["at"] == "window":
                at += [c + [0, -.05, -.33] for c in self.pool.domes(middles)]
                weight += [t["weight"]] * len(middles)
        self.windows = len(at)
        for t in row["things"]:
            if t["at"] != "window":
                x, z = t["at"][0], -(self.pool.deep + t["at"][1])
                at.append([x, float(self.pool.floor(np.array([x]), np.array([z]))[0]) + t["at"][2], z])
                weight.append(t["weight"])
        self.things = SimpleNamespace(at=np.array(at, float), weight=np.array(weight, float))
        # ---- the birds
        self.X, self.R, self.V = np.zeros((n, 3)), np.tile(np.eye(3), (n, 1, 1)), np.zeros((n, 3))
        self.spot, self.shore = np.zeros((n, 3)), np.zeros(n, int)         # ashore: where it is going to stand; 0 the beach, 1 the bank, 2 the ledge
        self.birds = BODY.Birds(n, BODY.Gains(**{k: v for k, v in row["body"].items() if not k.startswith("why")}))
        self.reflex = BODY.Reflex(self.birds)
        self.will = ST.will(n)
        self.leader, self.lapping, self.sense, self.off = np.full(n, -1), np.zeros(n), 1.0, np.full(n, -9.0)      # off: when it last went under
        self.leapt = np.full(n, -9.0)                                       # and when it last fell in
        self.lapped = np.full(n, -1e9)                                      # and when it last stopped going round with a flock
        self.pushes, self.now = {}, np.zeros(n, np.int64)                   # the legs' push off the ledge: bird -> [seconds left, newtons a kilogram, turning]
        self.who, self.swim, self.meets, self._one = np.zeros(0, np.int64), None, None, None
        self.felt = SimpleNamespace(counts=np.zeros((1, 9), np.int64))
        self._was = np.zeros(9, np.int64)
        self.fly = {k: 0.0 for k in ("under", "beating")}                  # bird-seconds, for the report
        self.life = LF.Life([row], self.cast.length, self.S, seed=self.seed, tank=np.ones(n, int), habits={k: h(self) for k, h in HABITS.items()}, night=self.night)
        self.places = self._open_water()
        self.will.mode[:] = ASHORE
        for i in range(n):
            self._stand_at(i, int(rng.integers(3)))
            self.X[i] = self.spot[i]
        self.life.begin(self.X, rng.uniform(-math.pi, math.pi, n))
        self.air = bubbles.Bubbles({k: v for k, v in sc["bubbles"].items() if k != "why"}, surface=self.top, seed=self.seed)
        self.coats = self.air.coats(n, self.cast.length)
        dark = self.night > .5
        u = row["urges"]
        share = u["go_out"]["need"]["rise_s"] / (u["go_out"]["need"]["rise_s"] + u["go_in"]["need"]["rise_s"])      # by day: as many as its habits keep in the water
        first = [] if dark else [int(i) for i in rng.choice(n, max(1, round(share * n)), replace=False)]
        new = []
        for i in first:                                                    # by day a quarter of them are in the water when it begins
            for _ in range(60):
                X = self.places[rng.integers(len(self.places))] * [1, 0, 1] + [0, self.top - .03, 0]
                if all(np.linalg.norm((X - o[1])[[0, 2]]) > .8 for o in new):
                    break
            new.append((i, X, self._turned(rng.uniform(-math.pi, math.pi)), np.zeros(3)))
            self.will.mode[i] = FLOAT
        self._go_in(new)

    # ------------------------------------------------------------------------------------------------ places

    def _open_water(self):
        """Places to swim to: deep enough, clear of everything, over the part of the pool that lies before the windows and a little beyond."""
        rng, g = np.random.default_rng([self.seed, 7]), self.row["swim"]
        P_ = np.stack([rng.uniform(*g["over_x"], 6000), np.full(6000, self.top - .45), -(self.pool.deep + rng.uniform(*g["over_out"], 6000))], 1)
        water = self.top - self.pool.floor(P_[:, 0], P_[:, 2])
        clear = SO.nearest_many(P_, 0, self.S)[0]
        P_ = P_[(water > .95) & (clear > .42)]
        near = np.exp(-(-P_[:, 2] - self.pool.deep) / g["near_m"])         # the far bank is less to them than the deep water near the wall
        return P_[rng.uniform(size=len(P_)) < near][:600]

    def somewhere(self, i, least, most):
        d = self.places - self.X[i]
        far = np.hypot(d[:, 0], d[:, 2])
        f = self.life.fwd[i]
        ahead = (d[:, 0] * f[0] + d[:, 2] * f[2]) / np.maximum(far, 1e-6)
        score = self.life.rng.gumbel(size=len(far)) + self.row["swim"]["onward"] * ahead - 6.0 * ((far < least) | (far > most) | self.inside(i, self.places))
        return self.places[int(np.argmax(score))]

    def inside(self, i, P_):
        """Which of the places P_ (m, 3) lie inside the circles it would sweep round, turning either way at its widest: only a turn round reaches them."""
        f, r = self.life.fwd[i], self.ways.sweep * .9
        side = np.array([-f[2], f[0]]) / max(math.hypot(f[0], f[2]), 1e-6)
        d = (P_ - self.X[i])[:, [0, 2]]
        return (np.hypot(*(d - r * side).T) < r) | (np.hypot(*(d + r * side).T) < r)

    def toward(self, i, place) -> float:
        """It heads for a place; metres to it, along the water."""
        dx, dz = place[0] - self.X[i, 0], place[2] - self.X[i, 2]
        far = math.hypot(dx, dz)
        if far > .05:
            self.will.aim[i] = math.atan2(dx, -dz)
        return far

    # ------------------------------------------------------------------------------------------------ wants

    def surface(self, i, pace):
        w = self.will
        w.dive[i], w.pace[i], w.glide[i], w.porpoise[i] = False, pace, False, False
        self.reflex.side[i], self.reflex.head[i] = 0.0, -.05
        w.aim[i] = self.life.yaw(i)

    def down(self, i, how=None):
        """It goes under. `how`: the habit, by which it may breathe on the move (porpoise) rather than stop at the top."""
        w, s = self.will, self.row["swim"]
        w.dive[i], w.pace[i], w.glide[i], w.land[i] = True, self.life.draw(s["pace"]), False, False
        self.reflex.side[i] = 0.0
        w.porpoise[i] = self.life.rng.uniform() < s["porpoise"]["odds"].get(how, 0.0)
        w.run[i] = self.life.draw(s["rise_m"])
        w.aim[i] = self.life.yaw(i)
        self.level(i)

    def level(self, i):
        self.will.deep[i] = self.life.draw(self.row["swim"]["deep"])

    def fidget(self, i, dt):
        """Afloat it is never still: it shifts a wing, looks about, lifts its head."""
        a, rng, f = self.row["afloat"], self.life.rng, self.reflex
        if rng.uniform() < dt / a["shift_s"]:
            f.keel[i, rng.integers(2)] = np.array(BODY.KEEL if rng.uniform() < .5 else BODY.LAID) + rng.uniform(-.2, .2, 2)
        if f.side[i] != 0:                                                 # a glance is short: a head held aside is a rudder
            if rng.uniform() < dt / a["glance_for_s"]:
                f.side[i] = 0.0
        elif rng.uniform() < dt / a["glance_s"]:
            f.side[i], f.head[i] = rng.uniform(.25, .8) * rng.choice([-1, 1]), rng.choice([-.05, -.5, -.3, .30])

    # ------------------------------------------------------------------------------------------------ ashore, in, and out

    def _stand_at(self, i, shore):
        s, d, rng = self.pool.s, self.pool.deep, self.rng
        self.shore[i] = shore
        if shore == 2:
            self.spot[i] = rng.uniform(*s["ledge"]["x"]), self.top + s["ledge"]["high"] + .30, -d - s["ledge"]["edge"]
        else:
            lo, hi = s["beach_stand"] if shore == 0 else s["bank_stand"]
            x, z = rng.uniform(lo, hi), -d - rng.uniform(1.5, 8.0)
            self.spot[i] = x, float(self.pool.floor(np.array([x]), np.array([z]))[0]) + .30, z

    def stroll(self, i, to=None):
        """Another place to stand: mostly on the shore it is on, sometimes along to the next."""
        here = int(self.shore[i])
        if to == "ledge":
            here = 2
        elif to is None and self.rng.uniform() < .3 or here == 2 and self.rng.uniform() < .5:
            here = int(self.rng.integers(3))
        self._stand_at(i, here)

    def _walk(self, dt):
        on = self.will.mode == ASHORE
        d = self.spot[on] - self.X[on]
        far = np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        self.V[on] = d / far * np.minimum(WALK * 3, far / dt)               # nobody sees it: it is only there so that going from one shore to another takes its time
        self.X[on] += self.V[on] * dt

    @staticmethod
    def _turned(yaw, down=0.0):
        return SO.axes(math.degrees(yaw), -math.degrees(down), 0.0)

    def enter(self, i, how) -> bool:
        """It goes in, if there is room for it where it would come down."""
        rng, d = self.life.rng, self.pool.deep
        if how == "plunge":
            g = self.row["leap"]
            yaw, down = math.radians(rng.uniform(-g["spread"], g["spread"])), math.radians(g["down"] + rng.uniform(-6, 6))
            X = np.array([self.X[i, 0], self.top + self.pool.s["ledge"]["high"] + .16, -d - .42])
            land = X + np.array([math.sin(yaw), 0, -math.cos(yaw)]) * .8
        else:
            left = self.shore[i] != 1 and not (self.shore[i] == 2 and self.X[i, 0] > 0)
            z = -d - rng.uniform(1.4, 6.0)
            xs = np.arange(self.pool.s["beach"][0], self.pool.s["beach"][1], .05) if left else np.arange(self.pool.s["bank"][1], self.pool.s["bank"][0], -.05)
            bed = self.pool.floor(xs, np.full(len(xs), z))
            k = int(np.argmax(self.top - bed > .16))
            slope = math.atan((bed[k] - bed[k + 4]) / .2)
            yaw, down = (math.pi / 2 if left else -math.pi / 2) + rng.uniform(-.3, .3), slope
            X = np.array([xs[k], bed[k] + .10, z])
            land = X
        if len(self.who) and np.min(np.linalg.norm((self.swim.X - land)[:, [0, 2]], axis=1)) < .85:
            return False
        f = np.array([math.sin(yaw), 0, -math.cos(yaw)])
        w = self.will
        w.aim[i] = w.way[i] = yaw
        w.turn[i], w.open[i], w.hard[i], w.round[i], w.dodge[i], w.land[i], w.glide[i], w.breath[i] = 0.0, 1.0, False, False, 0.0, False, False, 1.0
        w.porpoise[i], w.left[i] = False, 0.0
        w.hold[i] = self.life.draw(self.row["swim"]["breath_s"])
        if how == "plunge":
            g = self.row["leap"]
            w.mode[i], w.dive[i], w.pace[i] = LEAP, True, self.life.draw(self.row["swim"]["pace"])
            w.deep[i] = rng.uniform(.5, .95)
            up = math.radians(g["up"])
            kick = (f * math.cos(up) + [0, math.sin(up), 0]) * g["speed"] / g["seconds"] + [0, W.G, 0]
            self.pushes[i] = [g["seconds"], kick, np.array([-math.cos(yaw), 0, -math.sin(yaw)]) * g["spin"] / g["seconds"]]
        else:
            w.mode[i], w.dive[i], w.pace[i] = WADE, False, .3
        self.reflex.rest(i)
        self.birds.rest(i, BODY.HELD if how == "plunge" else BODY.LAID)
        self.reflex.at.afloat[i] = how != "plunge"
        self._go_in([(i, X, self._turned(yaw, down), f * (0.0 if how == "plunge" else .35))])
        self.life.note("plunges" if how == "plunge" else "wades in", i, loud=True)
        self._fresh(i, "go_out")
        return True

    def _fresh(self, i, name):
        """A need begins anew: it has just got what it was for, or is no longer where it could grow."""
        for q, u in enumerate(self.life.urges[self.life.kind[i]]):
            if u.name == name:
                self.life._again(i, q, u)

    def _go_in(self, new):
        """Birds join the water: [(bird, place, axes, velocity)]. Those that are in it already feel nothing of it."""
        if not new:
            return
        m = len(new)
        who = np.array([b[0] for b in new], np.int64)
        p = BODY.pieces(m)
        self.birds.shape(p, who)
        s = W.Swim(p, np.array([b[1] for b in new]), np.array([b[2] for b in new]), sink=np.full(m, -BODY.BUOY), righting=np.full(m, BODY.RIGHTING))
        s.start(np.array([b[3] for b in new], float))
        s.step(1e-9)                                                       # their momentum, from their velocity and their shape
        self._become(np.arange(len(self.who)), who, s)
        self.life.room[who], self.teleported[who] = 0, True

    def _go_out(self, i):
        self._become(np.flatnonzero(self.who != i), np.zeros(0, np.int64), None)
        self.will.mode[i], self.will.land[i] = ASHORE, False
        self.life.room[i], self.teleported[i], self.V[i] = 1, True, 0.0
        self.pushes.pop(i, None)
        self.shore[i] = 0 if self.X[i, 0] < 0 else 1
        self.stroll(i)
        self.life.note("goes ashore", i, loud=True)
        self._fresh(i, "go_in")

    def _become(self, stay, more, s):
        """The bodies in the water anew: the rows `stay` of those there now, and the birds `more` of the Swim `s`."""
        old, had = self.swim, self.meets
        who = np.concatenate([self.who[stay], more])
        m, a = len(who), len(stay)
        if had is not None:
            self._was += had.counts.sum(0)
        self.who = who
        if not m:
            self.swim = self.meets = None
            return
        p = BODY.pieces(m)
        join = lambda f, k: np.concatenate(([getattr(old, f)[stay]] if a else []) + ([getattr(s, f)] if len(more) else []))[:k]      # noqa: E731
        new = W.Swim(p, join("X", m), join("R", m), sink=join("sink", m), righting=join("righting", m))
        new.xi, new.Pi = join("xi", m), join("Pi", m)
        rows = (stay[:, None] * BODY.PER + np.arange(BODY.PER)).ravel()
        for f in ("r", "t", "n", "b"):
            setattr(p, f, np.concatenate(([getattr(old.p, f)[rows]] if a else []) + ([getattr(s.p, f)] if len(more) else [])))
        p.was = p.r.copy()
        self.swim = new
        q = self.row
        self.meets = t = SO.Touch(p, 0, np.tile(BODY.HALF, m), np.tile(BODY.HIGH, m), rub=q.get("rub", .4))
        if self._one is None:                                               # what a bird weighs against a push, and the ball round it: one bird's, whatever its shape was when it came in
            self._one = (t.inert[-1].copy(), t.big[-1])
        t.inert[:], t.big[:] = self._one
        if a:
            for f in ("now", "clear", "anchor", "deepest", "grip"):
                getattr(t, f)[:a] = getattr(had, f)[stay]
            t.wet[:a * BODY.PER], t.push[:a * BODY.PER] = had.wet[rows], had.push[rows]
        t.anchor[a:] = new.X[a:]

    # ------------------------------------------------------------------------------------------------ a tick

    def live(self):
        dt, w, f = self.dt, self.will, self.reflex.at
        self._walk(dt)
        self.life.step(dt, self.X, self.R[:, :, 2] * -1.0, self.V)
        for _, what, i in self.life.news():
            self.note(what.replace(" ", "_"), i, quiet=True)
        who = self.who
        if len(who):
            sw = self.swim
            ST.think(dt * LOOKS, self.tick % LOOKS, LOOKS, who, sw.X, sw.xi, f.fwd, f.u, w, self.ways, self.S)
            ST.steer(dt, who, sw.X, f, w, self.ways, self.S)
            h = dt / SUB
            for _ in range(SUB):
                self.reflex.sense(sw, who, h)
                self.reflex.act(sw, who, h)
                under = np.minimum(self.meets.wet.reshape(-1, BODY.PER)[:, :BODY.NS].mean(1) / .8, 1.0)      # in the air there is no water to be lighter than
                sw.sink *= under
                sw.righting *= under
                self.birds.shape(sw.p, who, sw, h, self.meets.wet)
                push = self.meets.press(sw, self.S, h)
                if self.pushes or (w.mode[who] == WADE).any():
                    self._legs(h, push)
                sw.step(h, push=push)
            self.X[who], self.R[who], self.V[who] = sw.X, sw.R, sw.xi[:, :3]
            ST.modes(dt, who, sw.X, sw.xi, self.meets.clear, w, self.ways, self.S, self.now)
            self._changes(np.flatnonzero(self.now))
            self.fly["under"] += dt * np.count_nonzero(w.mode[who] == UNDER)
            self.fly["beating"] += dt * np.count_nonzero((w.mode[who] == UNDER) & f.beating[who])
        self.felt.counts[0] = self._was + (self.meets.counts.sum(0) if self.meets else 0)
        self.touched_by(self.felt)
        slow = (w.mode == FLOAT) | (w.mode == WADE)                         # a bird that floats and paddles keeps its air: the shared coat rubs it off at any speed
        self.coats.follow(dt, self.X, self.R, np.where(slow[:, None], 0.0, self.V), self.birds.at.mix.mean(1))
        self.air.step(dt)

    def _legs(self, h, push):
        """What feet do against something hard: the leap off the ledge, and shoving itself along the beach on its belly."""
        sw, mu, per = self.swim, self.swim.p.mu, BODY.PER
        for i, g in list(self.pushes.items()):
            j = int(np.flatnonzero(self.who == i)[0])
            at = slice(j * per, (j + 1) * per)
            r = sw.p.r[at] @ sw.R[j].T
            push[at] += mu[at, None] * (g[1] + np.cross(g[2], r)) * min(g[0] / h, 1.0)
            g[0] -= h
            if g[0] <= 0:
                del self.pushes[i]
        for j in np.flatnonzero(self.will.mode[self.who] == WADE):
            if self.meets.clear[j, SO.BED] < .25:
                way = -sw.R[j, :, 2] * [1, 0, 1]
                way = way / max(np.linalg.norm(way), 1e-6)
                a = min(max(30.0 * (.55 - float(sw.xi[j, :3] @ way)), 0.0), 13.0)
                push[j * per:(j + 1) * per] += (mu[j * per:(j + 1) * per] * a)[:, None] * way

    def _over(self, i):
        """Out of the water in a porpoise: it turns over in the air so that it goes back in head first along its arc, as the plunge's feet turn it.
        The turn it needs: from its path's slope up to the same slope down, in the time gravity gives it out there; what it already turns is not given again."""
        sw = self.swim
        j = int(np.flatnonzero(self.who == i)[0])
        f, v = -sw.R[j, :, 2], sw.xi[j, :3]
        flat = max(math.hypot(v[0], v[2]), .3)
        slope = math.atan2(max(v[1], .05), flat)
        down = np.array([0.0, -1.0, 0.0]) + f * f[1]
        axis = np.cross(f, down / max(np.linalg.norm(down), 1e-6))
        rate = 2 * slope / max(2 * max(v[1], .05) / W.G, .15) - float(sw.xi[j, 3:6] @ axis)
        self.pushes[i] = [.08, np.zeros(3), axis * rate / .08]

    def _changes(self, them):
        w, s, draw = self.will, self.row["swim"], self.life.draw
        for i in them:
            i, now = int(i), int(self.now[i])
            self.now[i] = 0
            if now in (1, 3):
                self.off[i] = self.t
            if now == 3:
                self.leapt[i] = self.t
            if now == 1:
                w.hold[i], w.gulp[i] = draw(s["breath_s"]), draw(s["gulp_s"])
                self.note("dives", i, quiet=True)
                self.reflex.at.side[i], self.reflex.at.head[i] = 0.0, -.05
            elif now == 2:
                self.note("comes_up", i, quiet=True)
            elif now == 7:
                w.hold[i] = draw(s["breath_s"])
                self._over(i)
                self.note("porpoises", i, quiet=True)
            elif now == 6:
                self._go_out(i)

    # ------------------------------------------------------------------------------------------------ what is asked and sent

    def ask(self, species, what):
        if what == "" and species in self.row.get("events", {}):
            return self.life.event(species)
        if what == "go_in":
            return self._some(what, self.will.mode == ASHORE)
        need = 3 if what == "lap" else 1
        wet = self.will.mode < LEAP
        if wet.sum() < need:                                               # nobody is in to take it up: somebody goes in, and may do it then
            self._some("go_in", self.will.mode == ASHORE)
            return False
        return self._some(what, wet)

    def _some(self, what, may) -> bool:
        life = self.life
        free = [int(i) for i in np.flatnonzero(may) if life.asked[i] is None and (life.does[i] is None or life.does[i].name not in (what, "flee", "lap"))]
        if not free:
            return False
        i = int(life.rng.choice(free))
        q = [u.name for u in life.urges[0]].index(what)
        life.asked[i], life.later[i, q] = what, life.t
        return True

    def set_night(self, level):
        super().set_night(level)
        self.life.set_night(self.night)

    def write(self, records):
        rec, b, f = records["humboldt"], self.birds.at, self.reflex.at
        k, x = BODY.to_record(self.birds, self.coats.coat)
        base.write_bodies(rec, self.X, self.R, phase=b.phase, amp=b.mix.mean(1), bend=b.curl, pect=f.paddle, pamp=f.air, k=k, x=x)
        rec["flags"][self.will.mode == ASHORE] |= P.HIDDEN

    def shapes(self):
        return self.air.rows(), self.air.width

    def doing(self):
        w, on = self.will, self.life.on
        return {int(i): ("porpoise" if w.porpoise[i] else "plunge") if w.mode[i] == LEAP else "wade" if w.mode[i] == WADE else on[i] or "float" for i in self.who}

    def stats(self):
        w = self.will
        return {"in the water": len(self.who), "modes": {ST.WORDS[k]: int((w.mode == k).sum()) for k in range(6) if (w.mode == k).any()},
                "beats, of its time under": round(self.fly["beating"] / max(self.fly["under"], 1e-9), 3), "spent": self.life.spent().get("humboldt", {}), "air": self.air.report()}


SEEN = {}
