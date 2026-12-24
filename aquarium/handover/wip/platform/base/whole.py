"""A whole tank scene on the shared parts, to copy from: twelve mbuna in two tanks, with a stone each, a slow current, habits, rowing fins and real touches.
What is a scene's own here is the numbers (SCENE: put them in aquarium/scene/<view>.json) and the order of a tick.

    PYTHONPATH=. python aquarium/handover/wip/platform/base/whole.py [seconds=20]
"""
import functools
import operator
import sys
import time

import numpy as np

from aquarium.service.tests import fins_kinds                  # a kind's `body` numbers: yours are in your own file
from aquarium.service.world import base, fins as FN, flow, life as LF, solids as SO, tank_shell as TS
from aquarium.service.world.tanks import tanks

BODY = next(r["body"] for r in fins_kinds.rows() if r["name"] == "mbuna")
SCENE = {
    "events": ["mbuna_graze"], "settle": 120, "seen": {"close": .12, "squash": TS.K},
    "shells": [{"depth": .6}, {"depth": .6}],
    "water": {"surface": .46, "bed": -.46, "drift": [.01, 0, 0]},
    "stones": [{"form": "ellipsoid", "at": [-.3, .2, -.32], "half": [.16, .15, .12], "what": 1}],                  # in each tank's own frame
    "species": [{"id": 0, "name": "mbuna", "mesh": "/Game/Aquarium/Whole/SM_Whole_Mbuna", "count": 12, "capacity": 24, "wpo_cm": 3, "extra": 2, "length_range": [.08, .11],
                 "rank": 1, "body": BODY, "keeps": {"pace_bl": .9, "hurry_bl": 4.5, "apart": .5, "clear": .1},
                 "urges": {"hang": {"weight": 3, "for_s": [2, 6], "hop": [.6, 3]}, "roam": {"weight": 1, "hop": [2, 6]},
                           "graze": {"do": "peck", "need": {"rise_s": 16, "at": [.6, 1]}, "at": "gravel", "hop": [.5, 4], "first": 1},
                           "see_off": {"need": {"rise_s": 40, "at": [.6, 1]}, "first": 3, "within": 1.8, "patience_s": .4}, "yields": {"first": 2, "after_s": 2.5}}}]}


class Cast(base.Cast):                                         # with a file of its own: view = "whole", and nothing else
    def __init__(self, seed, scene=None):
        super().__init__(seed, scene or SCENE)


class World(base.World):
    Cast = Cast

    def build(self):
        sc, cast = self.scene, self.cast
        self.tanks = tanks(self.views, [TS.read(s) for s in sc["shells"]])
        self.tank = np.arange(cast.n) % len(self.tanks)
        self.S = SO.make(rooms=[t.room for t in self.tanks], solids=[{**s, "room": k, "at": tuple(t.origin + s["at"])} for k, t in enumerate(self.tanks) for s in sc["stones"]])
        gravel = [LF.on_bed(self.S, k, [(t.box[0] + .15, t.box[1] - .15, -.2, -.08)]) for k, t in enumerate(self.tanks)]
        self.life = LF.Life(cast.species, cast.length, self.S, seed=self.seed, tank=self.tank, night=self.night, places={"gravel": functools.reduce(operator.add, gravel)})
        X, yaw = self.life.deal()
        self.life.begin(X, yaw)
        self.b = FN.Bodies(cast.species, cast.length, X, yaw, self.seed)
        self.T = SO.Touch(self.b.p, self.tank, self.b.half, self.b.tall)
        self.water = flow.Flow(sc["water"], self.seed)

    def live(self):
        b, h = self.b, self.dt / 2
        self.life.set_night(self.night)
        there = self.water.velocity(b.X, self.t)
        self.life.step(self.dt, b.X, np.ascontiguousarray(b.fwd), np.ascontiguousarray(b.vel), there)
        self.life.give(b)
        for _ in range(2):
            b.step(h, there, self.T.press(b.swim, self.S, h))
        self.touched_by(self.T)
        for _, what, i in self.life.news():
            self.note(what, i, quiet=True)

    def write(self, records):
        base.write_bodies(records["mbuna"], self.b.X, self.b.R, **self.b.state())

    def ask(self, species, what):
        return self.life.event(f"{species}_{what}")

    def doing(self):
        return {i: do for i, do in enumerate(self.life.on) if do not in ("hang", "", None)}

    def surge(self):
        return self.water.params(self.t, self.sent_at)


if __name__ == "__main__":
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 20
    w = World(None, 1)
    t = time.thread_time()
    for n in range(int(seconds * 60)):
        w.step()
        w.message(n, n / 60)
    print(f"{(time.thread_time() - t) / seconds / 60 * 1000:.2f} ms a tick with its message (a busy machine: not a cost)")
    print("asked:", w.event("mbuna_graze"), w.report())
    b = w.bodies()
    box = np.array([w.tanks[k].box for k in w.tank])
    spent = [w.life.on[i] for i in range(w.cast.n)]
    print("grazing now, by tank:", [sum(d == "graze" for i, d in enumerate(spent) if w.tank[i] == k) for k in range(len(w.tanks))])
    print("all inside:", bool(((b.X > box[:, ::2]) & (b.X < box[:, 1::2])).all()), "upright least", round(float(w.b.R[:, 1, 1].min()), 2))
