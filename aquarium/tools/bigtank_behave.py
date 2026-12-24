"""How the big tank's mantas behave: each steers itself round the tank and, when told, comes to the glass. Frame: bigtank_tank.py.

Laps: wide rings, each animal with its own direction. Sweep: along the glass, rolled so that the belly faces it, gliding, then away. Climb: straight
at the glass, up it belly first, over backwards and away (the half loop of a feeding manta), then rolled upright.
Speeds, turning and beat: Fish 2016 and 2018 (research_notes/Aquarium views/open-water.md); how close, how far rolled and the loop's size are by eye.
"""
from __future__ import annotations

import functools

import numpy as np

from aquarium.tools import bigtank_manta as M

ROOT_Z = M.TAIL_Z                                  # where the tail leaves the body, in body lengths behind its middle
RING = (0.0, -6.3, 8.0, 3.4)                  # the laps: middle x and z, half axes
CLIMB_R = 0.95                                # metres: the radius of the loop up the glass


def turn(yaw, pitch, bank):
    """Body axes as columns (right, up, tail) from heading (0 = away from the viewer, positive to the right), nose up, bank (right wing down)."""
    cy, sy, cp, sp, cb, sb = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(bank), np.sin(bank)
    return np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]) @ np.array([[cb, sb, 0], [-sb, cb, 0], [0, 0, 1]])


def ease(value, pace, target, seconds, dt):
    """(value, pace) one step on: towards the target with no jump in how fast it goes, there in about four of these `seconds`."""
    pace += ((target - value) / seconds - 2 * pace) * dt / seconds
    return value + pace * dt, pace


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


@functools.lru_cache(1)
def _coarse():
    return M.shape(31, 14, "reef")["points"][::9]


class Manta:
    def __init__(self, pos, yaw, span, sense=1, level=.3, speed=.78, kind="reef", plan=()):
        self.kind = kind
        self.pos, self.yaw, self.span, self.bl = np.array(pos, float), yaw, span, span / (2 * M.HALF)
        self.sense, self.level, self.base, self.speed = sense, level, speed, speed
        self.pitch = self.bank = self.w = self.roll = self.q = self.phase = self.held = self.hold = 0.0
        self.plan, self.do, self.arg, self.stage, self.t, self.since = list(plan), "lap", None, 0, 0.0, 0.0
        self.effort = 1.0
        # no two beat alike (owner, 24 Dec): each has its own tempo, which drifts, strokes of uneven strength, and glides when it feels like it
        self.rng = np.random.default_rng([int(abs(pos[0]) * 1e5), int(abs(pos[2]) * 1e5), int(span * 1e4)])
        self.phase, self.tempo, self.lively, self.strength = float(self.rng.uniform()), float(self.rng.uniform(.88, 1.12)), 0.0, 1.0
        self.pace, self.dpace, self.dheld, self.deffort = 1.0, 0.0, 0.0, 0.0        # the beat's rate as a share of its tempo, and how fast each is changing
        self.strokes, self.rest = int(self.rng.integers(2, 7)), 0.0                 # strokes until it next feels like gliding, and seconds of glide left
        self.steering = (0.0, 0.0)
        self.trail, self.tail_k = [], np.zeros(2)

    # ------------------------------------------------------------------------------------------------ what it wants

    def _to(self, x, y, z):
        """Heading and climb towards a place."""
        dx, dy, dz = x - self.pos[0], y - self.pos[1], z - self.pos[2]
        return np.arctan2(dx, -dz), np.clip(np.arctan2(dy, max(np.hypot(dx, dz), 1.5)), -.3, .3)

    def _lap(self):
        cx, cz, a, b = RING
        cx, cz, a, b = cx + self.shift, cz - self.back, a * self.ring, b * self.ring
        s = np.arctan2((self.pos[2] - cz) / b, (self.pos[0] - cx) / a) + self.sense * .55
        head, _ = self._to(cx + a * np.cos(s), self.level, cz + b * np.sin(s))
        return head, np.clip(.5 * (self.level - self.pos[1]), -.3, .3)       # it takes a new level in a few seconds

    def think(self):
        """(heading, climb, roll towards the glass, glide, loop)"""
        if self.plan and self.t >= self.plan[0][0] and self.do == "lap":
            _, self.do, self.arg = self.plan.pop(0)
            self.stage, self.since = 0, 0.0
        x, y, z = self.pos
        if self.do == "sweep":                                       # arg: +1 to the right, -1 to the left
            s = self.arg
            near = np.clip((abs(self.bank) - .35) / .7, 0, 1)        # it comes right in only as it rolls over
            goal = -(.95 + (1 - near) * .75) * self.span / 3
            to = np.pi / 2 + np.arctan(.42 * (goal - z))
            close = z > -2.4 and self.since > 1
            if self.stage == 0 and s * x > 3.6:
                self.stage = 1
            if self.stage == 1:                                      # away: it turns off first, and rolls level when it is clear
                if z < -3.0:
                    self.do = "lap"
                return s * (np.pi / 2 - 1.0), .05, (-s * .9 if z > -2.1 else 0.0), False, False
            self.rested = self.speed > (.60 if self.hold else .74)   # it glides until it has slowed, then beats again
            return s * to, np.clip((-.12 - y) * .5, -.2, .2), (-s * 1.12 if close else 0.0), close and abs(self.bank) > .45 and self.rested, False
        if self.do == "climb":                                       # arg: the window's middle x
            if self.stage == 0:                                      # first out into the tank, to have a run at it
                head, up = self._to(self.arg, -.75, -8.2)
                if np.hypot(x - self.arg, z + 8.2) < 1.9:
                    self.stage = 1
                return head, up, 0.0, False, False
            if self.stage == 1:
                head, up = self._to(self.arg, -.72, .5)
                if z > -(.80 * self.span / 3 + CLIMB_R + .5):                # it takes half a metre to begin the loop
                    self.stage = 2
                return head, up, 0.0, False, False
            if self.stage == 2:
                if self.pitch > np.radians(168):                     # nearly over: the same attitude, told from the other side
                    self.yaw, self.pitch, self.bank = self.yaw + np.pi, np.pi - self.pitch, wrap(self.bank + np.pi)
                    self.stage, self.since = 3, 0.0
                return self.yaw, 0.0, 0.0, False, True
            if self.since > 5:
                self.do = "lap"
            return self.yaw, 0.0, 0.0, self.since < 2.5, False
        if self.do == "bank":                                        # arg: the window's middle x. Head on at the glass, then a steep banked turn
            aim = self.arg + 1.3 * self.sense                        # the turn carries it sideways: its nearest moment is at the window
            if self.stage == 0:                                      # away from it, belly to the viewer
                head, up = self._to(aim, .0, -8.2)
                if np.hypot(x - aim, z + 8.2) < 1.9:
                    self.stage = 1
                return head, up, 0.0, False, False
            if self.stage == 1:
                head, up = self._to(aim, -.05, .5)
                if z > -(self.speed / .42 + .6 * self.bl + .7):     # room for the turn, and for its nose
                    self.stage, self.since = 2, 0.0
                return head, up, 0.0, False, False
            if z < -3.0 and self.since > 3:
                self.do = "lap"
            # it turns the way its laps go, on to a heading along the glass and a little away; rolled further over than the turn alone would
            away = wrap(np.pi + self.sense * 2.1 - self.yaw)
            return self.yaw + away, .04, self.sense * (.40 if abs(away) > .5 else 0.0), False, False
        head, up = self._lap()
        return head + self.dodge, up, 0.0, self.rest > 0, False

    off = 0.0
    dodge = 0.0                                     # radians its heading is turned aside while it laps, to keep clear of another
    idle, rank = "lap", 4.0
    hardest, steepest, lag, ahead = .42, .32, .8, None      # what it can do about something in its way (bigtank_ahead.py; the world gives it `ahead`)
    shift, back, ring = 0.0, 0.0, 1.0               # where its laps lie just now: metres along the glass and away from it, and their size

    def break_off(self) -> bool:
        """Its way is blocked: it gives up what it was about to do, if it still can."""
        if self.do in ("climb", "bank") and self.stage <= 1:
            self.do = "lap"
            return True
        if self.do == "sweep" and self.stage == 0:
            self.stage = 1                                           # it peels away
            return True
        return False

    def extent(self):
        """How far it reaches from its middle, in metres: sideways, along, up and down in its own frame."""
        return .5 * self.span, .60 * self.bl, .51 * self.bl * (1 - .7 * self.held), .33 * self.bl * (1 - .7 * self.held)

    @property
    def half(self):
        side, along, up, down = self.extent()
        return side, max(up, down), along

    @property
    def thick(self):                                                 # how far above and below its middle it reaches, wings and all:
        A = getattr(self, "A", None)                                 # more when it is banked or stands on its tail
        return .5 * self.bl if A is None else max(.5 * self.bl, .5 * self.span * abs(A[1, 0]) + .6 * self.bl * abs(A[1, 2]))

    def hull(self):
        """A few hundred points of it, where they are now: for checks of what it touches."""
        return self.body(_coarse())

    def tell(self, do, arg=None):
        """Asked by the world: it starts when it is next lapping."""
        self.plan.insert(0, (0.0, do, arg))

    def busy(self) -> bool:
        return self.do != "lap" or bool(self.plan)

    def record(self) -> dict:
        """What the wire record carries of it (docs/AQUARIUM.md section 3; the material reads them as it likes): the stroke's phase in turns;
        amp: its strength, 1 = 1.3 of a full stroke; bend: how much more the left wing beats than the right, 1 = 0.3; pamp: 0 beating .. 1 gliding;
        k: the tail's curve to its right and upwards, 1 = M.TAIL_K a body length (_towed)."""
        return {"phase": self.phase, "amp": self.effort / 1.3, "bend": np.clip(self.w / .42, -1, 1) * .26 / .3, "pamp": self.held,
                "k": (self.tail_k[0], self.tail_k[1], 0.0)}

    # ------------------------------------------------------------------------------------------------ what it does

    def step(self, dt):
        self.t += dt
        self.since += dt
        head, climb, roll, glide, loop = self.think()
        want = 0.0 if loop else np.clip(1.1 * wrap(head - self.yaw), -.42, .42)
        if self.ahead is not None and not loop:
            want, climb = self.ahead.steer(self, want, climb)
        self.steering = (float(want), float(climb))
        self.w += (want - self.w) * dt / .8
        self.q += ((self.speed / CLIMB_R if loop else 0.0) - self.q) * dt / .45
        if loop:
            self.pitch += self.q * dt
        else:
            self.pitch += (climb - self.pitch) * dt / 1.3
        lean = 0.0 if loop else np.clip(1.75 * self.w + roll, -1.25, 1.25)      # into the turn, and over towards the glass; never past 72 degrees
        self.roll += (2.6 * (lean - self.bank) - 2.7 * self.roll) * dt
        self.bank += self.roll * dt
        self.yaw += self.w * dt
        top = .80 < self.phase % 1 < .90                             # it lets a stroke run out into a glide: the wings come to rest near the top
        self.hold = 1.0 if glide and (top or self.hold) else 0.0
        self.held, self.dheld = ease(self.held, self.dheld, self.hold, .40, dt)
        self.pace, self.dpace = ease(self.pace, self.dpace, 0.0 if self.hold else 1.25 if loop else 1.0, .40, dt)
        self.lively += -self.lively * dt / 20 + .10 * np.sqrt(2 * dt / 20) * self.rng.standard_normal()      # its tempo wanders, a tenth or so either way
        before = np.floor(self.phase)
        self.phase += M.beat_hz(self.speed / self.bl) * self.tempo * (1 + np.clip(self.lively, -.25, .25)) * max(self.pace, 0.0) * dt
        self.rest = max(self.rest - dt, 0.0)
        if np.floor(self.phase) > before:                            # a new stroke: not quite as strong as the last
            self.strength, self.strokes = float(np.clip(self.rng.normal(1.0, .10), .78, 1.16)), self.strokes - 1
            if self.strokes <= 0:
                self.strokes, self.rest = int(self.rng.integers(2, 8)), float(self.rng.uniform(1.8, 5.5))
        self.effort, self.deffort = ease(self.effort, self.deffort, .62 if loop else self.strength, .40, dt)
        _, down = M._swing(self.phase)
        push = (.13 * max(down, 0) + .07 * max(-down, 0)) * (1 - self.held)
        self.speed += (push - .055 * (self.speed / self.base) ** 2) * dt
        A = turn(self.yaw, self.pitch, self.bank)
        self.pos -= A[:, 2] * self.speed * dt
        # the wings never touch the glass: how far this attitude reaches towards it
        reach = .5 * self.span * abs(A[2, 0]) + self.bl * (max(.51 * A[2, 1], -.33 * A[2, 1]) * (1 - .7 * self.held) + .60 * abs(A[2, 2]))
        self.off += (np.clip((self.pos[2] + reach + .16) * 2.5, 0, .5) - self.off) * dt / .5      # (it sees the glass coming: this is the last of it)
        self.pos[2] -= self.off * dt
        self.A = A @ turn(0, np.radians(3) * down * (1 - self.held), 0)
        self.heave = -.030 * M._swing(self.phase - .10)[0] * (1 - self.held) * self.bl
        # where the tail's root has been: the tail lies along it
        self.trail.append(self.pos + self.A[:, 2] * (ROOT_Z * self.bl) + self.A[:, 1] * self.heave)
        if len(self.trail) > 420:
            del self.trail[:60]
        if len(self.trail) % 4 == 0:                                    # the tail's curve changes slowly, and the engine blends between records
            self.tail_k = self._towed()

    def _towed(self):
        """The tail's curve. It is towed: a whip lies along the way its root came, it does not swing out behind a turning body, so it goes nowhere
        the body has not been. One arc from the root whose tip points to where the tip would lie along that path: the curvature to the animal's
        right and upwards, 1 = M.TAIL_K a body length, in the wire record's own steps (the films and Unreal then draw the same tail)."""
        if len(self.trail) < 2:
            return np.zeros(2)
        path = np.array(self.trail[::-3])                               # newest first: the root now, then where it was
        seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
        keep = np.r_[True, seg > 1e-6]
        path, run = path[keep], np.r_[0.0, np.cumsum(seg[seg > 1e-6])]
        want = M.TAIL_LEN * self.bl
        if len(path) < 2:
            return np.zeros(2)
        end = (path[-1] - path[-2]) / max(np.linalg.norm(path[-1] - path[-2]), 1e-9)
        tip = np.array([np.interp(want, run, path[:, k]) for k in range(3)]) + max(want - run[-1], 0.0) * end
        x, y, z = (tip - path[0]) @ self.A
        r = np.hypot(x, y)
        if r < 1e-6:
            return np.zeros(2)
        k = min(2 * np.arctan2(r, z), M.TAIL_MOST) / M.TAIL_LEN / M.TAIL_K * np.array([x, y]) / r
        return np.rint(k * 127) / 127

    def body(self, P):
        lean = np.clip(self.w / .42, -1, 1) * .26                    # the outer wing sweeps 1.7 times the inner
        Q = M.tail(M.stroke(P, self.phase, self.effort + lean, self.effort - lean, self.held), P, self.tail_k) * self.bl
        W = Q @ self.A.T + self.pos + self.A[:, 1] * self.heave
        return W


def cast(window_x):
    """The two mantas of the test film, and what they are told to do: (from second, what, detail)."""
    left = min(window_x)
    return [Manta((-8.2, .1, -3.2), np.radians(100), 3.0, 1, .35, plan=[(0, "sweep", 1), (24, "sweep", -1)]),
            Manta((3.6, .4, -8.5), np.radians(-95), 2.4, -1, .75, .70, "oceanic", plan=[(0, "climb", left), (32, "sweep", 1)])]
