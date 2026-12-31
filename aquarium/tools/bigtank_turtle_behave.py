"""How the big tank's green turtle behaves. Same frame and use as bigtank_behave.Manta: step(dt), body(points), A.

Cruise: a few beats, then a long glide. Breathe: up to the surface, a breath with the head out, and a slow sink back. Glass: straight at a window, a turn
in front of it, and along it with the near flipper folded. Rest: down on to the sand, still for a while, and off again.
The beat is measured (bigtank_turtle.py); speeds, the number of beats, how close and how long are GUESS, after films of green turtles.
"""
from __future__ import annotations

import numpy as np

from aquarium.tools import bigtank_turtle as T
from aquarium.tools.bigtank_behave import ease, turn, wrap

RING = (0.0, -5.6, 6.6, 2.6)                  # the rounds: middle x and z, half axes
LIE = .128                                  # of the shell's length: its middle above the sand when it lies there
CLEAR = .18                                   # metres kept between any part of it and the glass (the push there is soft: at .10 a quick stroke went 1.8 cm through, 24 Dec)


def _outline():
    """A few hundred points that hold its furthest reaches: the shell's edge, the flippers' and the head."""
    P = T.shape(.16)["points"]
    keep = [P[P[:, 3] == k][::s] for k, s in ((0, 9), (1, 3), (2, 7), (3, 13))]
    return np.concatenate(keep)


class Turtle:
    def __init__(self, pos, yaw, shell=1.0, sense=1, level=.1, floor=-1.665, surface=3.35, plan=(), seed=1):
        self.kind = "turtle"
        self.pos, self.yaw, self.shell, self.sense, self.level = np.array(pos, float), yaw, shell, sense, level
        self.floor, self.surface, self.rng = floor, surface, np.random.default_rng(seed)
        self.pitch = self.bank = self.w = self.roll = self.phase = self.t = self.since = self.climb = 0.0
        self.speed, self.held, self.flat = .45, 0.0, 0.0
        self.fold, self.effort, self.look = np.zeros(2), np.ones(2), np.zeros(2)
        self.gliding, self.beats, self.until, self.down = False, 2, 0.0, False
        self.plan, self.do, self.arg, self.stage = list(plan), "cruise", None, 0
        self.far = _outline()
        self.A = turn(yaw, 0, 0)

    dodge = 0.0
    hardest, steepest, lag, ahead, steering = .36, .30, .9, None, (0.0, 0.0)      # as the mantas'
    pace, dpace, dheld = 1.0, 0.0, 0.0

    @property
    def half(self):
        return .75 * self.shell, .30 * self.shell, .70 * self.shell

    shift, back, ring = 0.0, 0.0, 1.0               # where its rounds lie just now: metres along the glass and away from it, and their size

    def break_off(self) -> bool:
        if self.do == "glass" and self.stage <= 1:
            self.do = "cruise"
            return True
        return False

    @property
    def thick(self):
        return .45 * self.shell
    idle, rank, every = "cruise", 3.0, 1         # every: set to 4 by a caller that steps it 60 times a second

    @property
    def span(self):                                                  # across the flippers, and its length: what others keep clear of
        return 1.5 * self.shell

    bl = span

    def tell(self, do, arg=None):
        """Asked by the world: it starts when it is next cruising."""
        self.plan.insert(0, (0.0, do, arg))

    def busy(self) -> bool:
        return self.do != "cruise" or bool(self.plan)

    def hull(self):
        return self.body(self.far)

    def record(self) -> dict:
        """What the wire record carries of it: bigtank_turtle.record has the mapping (aquarium/handover/big-tank-turtle.md)."""
        return T.record(self.phase, self.effort, self.held, self.fold, self.look, -.75 * np.clip(self.w / .36, -1, 1) * (1 - self.flat))

    def _to(self, x, y, z, steep=.42):
        dx, dy, dz = x - self.pos[0], y - self.pos[1], z - self.pos[2]
        return np.arctan2(dx, -dz), np.clip(np.arctan2(dy, max(np.hypot(dx, dz), .8)), -steep, steep)

    def _round(self, level=None):
        cx, cz, a, b = RING
        cx, cz, a, b = cx + self.shift, cz - self.back, a * self.ring, b * self.ring
        s = np.arctan2((self.pos[2] - cz) / b, (self.pos[0] - cx) / a) + self.sense * .6
        return self._to(cx + a * np.cos(s), self.level if level is None else level, cz + b * np.sin(s))

    def _next(self, stage):
        self.stage, self.since = stage, 0.0

    def think(self):
        """dict: heading, climb; glide: True, False or None (as it likes); fold: each side's flipper; still: 0 swimming .. 1 lying; near: how close it means to come"""
        if self.plan and self.t >= self.plan[0][0] and self.do == "cruise":
            _, self.do, self.arg = self.plan.pop(0)
            self._next(0)
        x, y, z = self.pos
        out = {"glide": None, "fold": (0.0, 0.0), "still": 0.0, "w": .36, "effort": 1.0}
        if self.do == "breathe":
            if self.stage == 0:                                      # up
                head, up = self._round(self.surface + .6)
                if y > self.surface - .55 * self.shell:
                    self._next(1)
                return out | {"head": head, "climb": max(up, .30), "glide": False}
            if self.stage == 1:                                      # level under the surface, the head out
                if self.since > 3.5:
                    self._next(2)
                goal = self.surface - .10 * self.shell
                return out | {"head": self._round()[0], "climb": np.clip(.10 + (goal - y) * .8, -.2, .3), "glide": True, "top": True}
            head, up = self._round()                                 # and sinks back, gliding
            if y < self.level + .5:
                self.do = "cruise"
            return out | {"head": head, "climb": min(up, -.20), "glide": bool(self.speed > .28)}
        if self.do == "glass":                                       # arg: (window's middle x, +1 leaves to the right / -1 to the left)
            at, s = self.arg
            if self.stage == 0:                                      # back into the tank, for a straight run
                head, up = self._to(at - s * 2.6, -.05, -5.2)
                if np.hypot(x - at + s * 2.6, z + 5.2) < 1.0:
                    self._next(1)
                return out | {"head": head, "climb": up}
            if self.stage == 1:                                      # at the glass
                head, up = self._to(at - s * .75, -.05, .2)
                if z > -(1.80 * self.shell):
                    self._next(2)
                return out | {"head": head, "climb": up}
            if self.stage == 2:                                      # along it, the near flipper folded
                goal = -(.62 * self.shell)
                aim = np.pi / 2 + np.clip(.7 * (goal - z), -.45, .25)
                if self.since > 3 and s * (x - at) > .75:
                    self._next(3)
                fold = (0.0, 1.0) if s > 0 else (1.0, 0.0)           # heading right the glass is on its right
                return out | {"head": s * aim, "climb": np.clip((-.05 - y) * .5, -.2, .2), "fold": fold, "glide": True if self.speed > .27 else False, "w": .62}
            if z < -2.6 or self.since > 9:                           # off again
                self.do = "cruise"
            near = 1.0 if z > -1.3 * self.shell else 0.0
            return out | {"head": s * (np.pi / 2 - 1.1), "climb": .04, "fold": (0.0, near) if s > 0 else (near, 0.0), "glide": False}
        if self.do == "rest":                                        # arg: (x, z, seconds)
            ax, az, wait = self.arg
            lie = self.floor + LIE * self.shell
            far = np.hypot(ax - x, az - z)
            if self.stage == 0:
                head, up = self._to(ax, lie + .25 * min(far, 2.0), az)
                if far < 1.1:
                    self._next(1)
                    self.land = self.yaw
                return out | {"head": head, "climb": up, "glide": True if self.speed > .30 and far < 3 else None}
            if self.stage == 1:                                      # settles
                if self.since > 3 and self.speed < .05 and (self.down or y < lie + .012):
                    self._next(2)
                return out | {"head": self.land, "climb": .05 if y < lie + .2 else -.16, "glide": True, "still": 1.0, "fold": (.8, .8)}
            if self.stage == 2:
                if self.since > wait:
                    self._next(3)
                return out | {"head": self.land, "climb": .0, "glide": True, "still": 1.0, "fold": (1.0, 1.0), "calm": True}
            if y > self.floor + .9:
                self.do = "cruise"
            return out | {"head": self.land, "climb": .30, "glide": False}
        head, up = self._round()
        return out | {"head": head + self.dodge, "climb": up}

    # ------------------------------------------------------------------------------------------------ what it does

    def step(self, dt):
        self.t += dt
        self.since += dt
        want = self.think()
        still, calm = want["still"], want.get("calm", False)
        turnto = 0.0 if calm else np.clip(.95 * wrap(want["head"] - self.yaw), -want["w"], want["w"]) * (1 - .8 * still)
        if self.ahead is not None and still < .5:
            turnto, want["climb"] = self.ahead.steer(self, float(turnto), float(want["climb"]))
        self.steering = (float(turnto), float(want["climb"]))
        self.w += (turnto - self.w) * dt / .9
        self.climb += (want["climb"] - self.climb) * dt / .9
        self.pitch += (self.climb - self.pitch) * dt / .9
        self.roll += (2.2 * ((1 - still) * 1.05 * self.w - self.bank) - 2.6 * self.roll) * dt
        self.bank += self.roll * dt
        self.yaw += self.w * dt
        # beats and glides: it starts and stops with the flipper level on its way back
        before = np.floor(self.phase - T.GLIDE_AT)
        self.pace, self.dpace = ease(self.pace, self.dpace, 0.0 if self.gliding else 1.12 if self.climb > .25 else 1.0, .40, dt)
        self.phase += dt / T.BEAT * max(self.pace, 0.0)
        if not self.gliding:
            if np.floor(self.phase - T.GLIDE_AT) > before:           # one beat done
                self.beats -= 1
                if want["glide"] or (want["glide"] is None and self.beats <= 0):
                    self.gliding, self.until = True, self.t + self.rng.uniform(4, 8)
        elif want["glide"] is False or (want["glide"] is None and (self.t > self.until or self.speed < .22)):
            self.gliding, self.beats = False, int(self.rng.integers(1, 4))
        self.held, self.dheld = ease(self.held, self.dheld, float(self.gliding), .40, dt)
        self.fold += (np.array(want["fold"]) - self.fold) * dt / .8
        lean = np.clip(self.w / .36, -1, 1) * .38                    # the outer flipper does more
        room = np.clip((self.pos[1] - self.floor - LIE * self.shell) / (.55 * self.shell) - .1, 0, 1)      # close to the sand it cannot beat its flippers fully
        effort = np.array([1 + min(lean, 0.0), 1 - max(lean, 0.0)]) * (1 - .9 * self.fold) * room
        self.effort += (effort - self.effort) * dt / .6
        ahead = np.array([np.clip(.9 * wrap(want["head"] - self.yaw), -.55, .55) * (1 - still), np.clip(1.1 * (want["climb"] - self.pitch) + (.35 if want.get("top") else 0), -.4, .5)])
        if calm:
            ahead = np.array([.35 * np.sin(self.t * .23), .06 + .05 * np.sin(self.t * .4)])
        self.look += (ahead - self.look) * dt / .8
        # speed: pushed in the downstroke, slowed by the water; on the sand by the sand
        p = self.phase % 1
        push = .62 * np.sin(np.pi * np.clip(p / .34, 0, 1)) * (1 - self.held) * self.effort.mean()
        self.speed += (push - .40 * self.speed * abs(self.speed) - .015 - .55 * still * self.speed) * dt
        self.speed = max(self.speed, 0.0)
        A = turn(self.yaw, self.pitch, self.bank)
        self.pos -= A[:, 2] * self.speed * dt
        self.flat += (still - self.flat) * dt / 1.5
        lie = self.floor + LIE * self.shell
        self.pos[1] -= .10 * self.flat * dt * np.clip((self.pos[1] - lie) / .06, 0, 1)                # with no way on it sinks
        if self.do == "rest" and self.stage == 3:                    # and rises off it by its lungs first
            self.pos[1] += .16 * (1 - room) * min(self.since / 2, 1) * dt
        self.heave = .022 * self.shell * np.cos(2 * np.pi * (p - .42)) * (1 - self.held)               # the body answers the flippers: down as they rise
        self.A = A @ turn(0, np.radians(3.5) * np.sin(2 * np.pi * (p - .05)) * (1 - self.held), 0)
        # no part of it goes through the glass, the sand or (but for the head, to breathe) the surface. Its outline is found every `every` steps
        # (it is the dear part of a step), and the push it calls for is spread over them
        self.n = getattr(self, "n", -1) + 1
        if self.n % self.every == 0:
            Q = self.body(self.far)
            self.over = Q[:, 2].max() + CLEAR - self.pos[2]
            self.under = self.floor + .004 - Q[:, 1].min() + self.pos[1]
            self.above = Q[self.far[:, 3] == 0, 1].max() - self.surface + .01 - self.pos[1]
        self.pos[2] -= np.clip((self.over + self.pos[2]) * 4, 0, .9) * dt
        low = self.under - self.pos[1]
        self.pos[1] += np.clip(low * 5, 0, .5) * dt
        self.down = low > -.006
        self.pos[1] -= np.clip((self.above + self.pos[1]) * 3, 0, .5) * dt

    def body(self, P):
        g = 1 - self.held
        Q = T.stroke(P, self.phase, self.effort[0] * g, self.effort[1] * g, self.fold, self.look,
                     rudder=-.75 * np.clip(self.w / .36, -1, 1) * (1 - self.flat), lift=.5 * np.clip(self.climb - self.pitch, -.4, .4) - .06 * self.flat,
                     spread=.42 + .30 * self.flat) * self.shell
        return Q @ self.A.T + self.pos + self.A[:, 1] * self.heave
