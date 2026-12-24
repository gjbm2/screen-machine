"""How the big tank's sharks behave: slow laps, always the same way round, and now and then a pass right along the glass. Frame: bigtank_tank.py.

One direction for life, a nearly steady speed and lower ranks giving way are measured in aquaria (Tate 2013, Weihs 1981: open-water.md, section 4). How near
the glass, and how much a body bends in a turn, are by eye.
"""
from __future__ import annotations

import functools

import numpy as np

from aquarium.tools import bigtank_shark as F
from aquarium.tools.bigtank_behave import turn, wrap

RING = (0.0, -5.6, 7.4, 3.6)                  # the laps: middle x and z, half axes; outside the mantas' own in the near half


@functools.lru_cache(None)
def _coarse(kind):
    P = F.shape(kind, 60, 8)["points"]
    return P[::max(len(P) // 600, 1)]


class Shark:
    """`plan`: [(from second, "pass", height)]; `sense` as for the mantas: at the glass, 1 swims to the left, -1 to the right."""

    def __init__(self, pos, yaw, kind="sandtiger", sense=-1, level=-.45, ring=1.0, plan=()):
        self.kind, k = kind, F.KINDS[kind]
        self.pos, self.yaw, self.span, self.bl, self.k = np.array(pos, float), yaw, k.metres, k.metres, k
        self.sense, self.level, self.ring, self.speed, self.base = sense, level, ring, k.speed, k.speed
        self.pitch = self.bank = self.w = self.bend = self.phase = self.dodge = self.sink = self.t = 0.0
        self.do, self.arg, self.plan, self.most = "lap", None, list(plan), k.speed / (1.2 * k.metres)
        self.rank = k.metres                      # it gives way to anything of a higher rank: by size, unless the world says otherwise
        self.slow = np.random.default_rng(int(abs(pos[0] * 977 + pos[2] * 131))).uniform(0, 6, 3)
        self.A = turn(yaw, 0, 0)

    idle, sees_others, heave = "lap", True, 0.0
    lap = RING                                       # its laps' middle and half axes
    enter = (-7.0, -2.6, -4.5)                       # a pass begins between these places along the glass (upstream of the middle), nearer than this
    shift, back = 0.0, 0.0                           # where its laps lie just now: metres along the glass and away from it (`ring`: their size)

    def break_off(self) -> bool:
        if self.do == "pass":
            self.do = "lap"
            return True
        return False
    managed = False                                  # True: the world gives it its level to keep clear, and it only turns aside by itself

    @property
    def thick(self):
        return .2 * self.bl

    def extent(self):
        return .20 * self.bl, .66 * self.bl, .18 * self.bl, .16 * self.bl

    def tell(self, do, arg=None):
        """Asked by the world: a pass begins when it is next on its way in along the near side and the glass is free."""
        self.plan.insert(0, (0.0, do, arg))

    def busy(self) -> bool:
        return self.do != self.idle or bool(self.plan)

    def hull(self):
        return self.body(_coarse(self.kind))

    def record(self) -> dict:
        """What the wire record carries of it: the tail beat's phase in turns; amp: its strength, 1 = full; bend: the spine's turn between snout and
        tail tip, 1 = 1.3 rad to the right. The wave's length is the species' own (bigtank_shark.KINDS)."""
        return {"phase": self.phase, "amp": 1.0, "bend": self.bend / 1.3, "pamp": 0.0, "pect": 0.0}

    def _away(self, others, dt):
        """Give way to anything larger that will pass within reach in the next nine seconds (a slow turner must start early): to one side, and up or down."""
        want = sink = 0.0
        for o in others:
            if o is self or o.rank <= self.rank:
                continue
            gap, drift = o.pos - self.pos, -o.A[:, 2] * o.speed + self.A[:, 2] * self.speed
            when = np.clip(-(gap @ drift) / max(drift @ drift, 1e-3), 0, 9)
            near = gap + drift * when
            room = .6 * o.span + .75 * self.span
            far = np.linalg.norm(near)
            if far < room:
                push = 1 - far / room
                side = np.sign(near @ self.A[:, 0] or 1)
                if o.do != getattr(o, "idle", o.do):                 # round one that is performing, only ever away from the glass
                    side = np.sign(np.sin(self.yaw)) or 1
                want -= side * 1.8 * push
                sink -= np.sign(near[1] or 1) * 2.0 * push
        self.dodge += (np.clip(want, -.75, .75) - self.dodge) * dt / .9
        self.sink += ((0.0 if self.managed else np.clip(sink, -.9, .9)) - self.sink) * dt / 1.5

    def think(self, others=()):
        """(heading, height). A pass waits until it is on its way in along the near side and nothing larger has the glass; it gives up if something comes."""
        x, y, z = self.pos
        way = -self.sense
        taken = any(o is not self and o.rank > self.rank and o.pos[2] > -3.2 and -7 < way * o.pos[0] < 5 for o in others)
        if self.do == "pass" and taken:
            self.do = "lap"
        if self.plan and self.t >= self.plan[0][0] and self.do == "lap" and self.enter[0] < way * x < self.enter[1] and z > self.enter[2] and not taken:
            _, self.do, self.arg = self.plan.pop(0)
        if self.do == "pass":
            if way * x > 3.4:
                self.do = "lap"
            goal = -(.24 * self.bl + .12)
            return way * (np.pi / 2 + np.arctan(.45 * (goal - z))), self.arg
        cx, cz, a, b = self.lap
        a, b, cx, cz = a * self.ring, b * self.ring, cx + self.shift, cz - self.back
        q = np.arctan2((z - cz) / b, (x - cx) / a) + self.sense * .50
        return np.arctan2(cx + a * np.cos(q) - x, -(cz + b * np.sin(q) - z)), self.level + (0.0 if self.managed else .25 * np.sin(self.t * .05 + self.slow[0]))

    def step(self, dt, others=()):
        self.t += dt
        self._away(others, dt)
        head, high = self.think(others)
        head = wrap(head + self.dodge)
        # the snout goes ahead: never point it further towards the glass than there is water for it
        most_in = np.arcsin(np.clip(.8 * (-self.pos[2] - .20 * self.bl - .14) / (.40 * self.bl), 0, 1))
        if -np.cos(head) > np.sin(most_in):
            head = (1 if np.sin(head) >= 0 else -1) * (np.pi / 2 + most_in)
        want = np.clip(.8 * wrap(head - self.yaw), -self.most, self.most)
        self.w += (want - self.w) * dt / .9
        self.yaw += self.w * dt
        climb = np.clip((high + self.sink - self.pos[1]) * (.6 if self.managed else .35), -.24, .24)           # never steeper than 14 degrees
        self.pitch += (climb - self.pitch) * dt / 1.6
        self.bank += (.55 * self.w - self.bank) * dt / 1.0
        self.speed = self.base * (1 + .05 * np.sin(self.t * .31 + self.slow[1]) + .03 * np.sin(self.t * .83 + self.slow[2]))
        self.phase += self.k.hertz * self.speed / self.base * dt
        self.bend += (np.clip(1.25 * self.w * self.bl / self.speed, -1.3, 1.3) - self.bend) * dt / .5       # the spine lies along the path
        self.A = turn(self.yaw, self.pitch, self.bank)
        self.pos -= self.A[:, 2] * self.speed * dt
        # never into the glass: the flank with its fin, and the snout or the tail's sweep when it stands across
        reach = self.bl * (.20 * abs(self.A[2, 0]) + max(-.40 * self.A[2, 2], .66 * self.A[2, 2]) + .05 * abs(self.bend))
        self.pos[2] -= np.clip(self.pos[2] + reach + .12, 0, .5 * dt)

    def body(self, P):
        return F.swim(P, self.phase, 1.0, self.bend, self.k.wave) * self.bl @ self.A.T + self.pos


def cast():
    """The three that go with bigtank_behave.cast's mantas: they start clear of them, and pass the glass when it is free."""
    return [Shark((2.5, -.55, -9.0), np.radians(-88), "sandtiger", -1, -.60, plan=[(0, "pass", -.12), (60, "pass", -.30)]),
            Shark((7.2, .55, -6.5), np.radians(170), "blacktip", 1, .55, .92, plan=[(14, "pass", .12), (70, "pass", .25)]),
            Shark((6.0, .85, -8.2), np.radians(140), "blacktip", 1, .85, .84)]


def glass_pass():
    """For a short test film with no mantas: the sand tiger comes along the glass from the left at once, the blacktips cross behind it."""
    return [Shark((-6.2, -.20, -1.9), np.radians(97), "sandtiger", -1, -.55, plan=[(0, "pass", -.12)]),
            Shark((3.6, .30, -2.4), np.radians(-92), "blacktip", 1, .30, .92),
            Shark((5.0, .60, -3.2), np.radians(-85), "blacktip", 1, .60, .84)]
