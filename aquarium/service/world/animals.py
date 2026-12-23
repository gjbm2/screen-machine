"""Bodies: one row per animal, and how an intention becomes a pose.

A brain or a stream only says what an animal wants. ``go`` swims it to ``aim`` at ``pace``; ``roam`` (metres, over 0) lets it
swim about ``aim`` that far; ``steered`` ones are given a turn rate, a pitch and a pace all the time; whoever is none of these
holds station at ``aim``, facing the water or, with ``keep``, facing ``face``, tilted by ``tilt``. ``asleep``: fins all but still.
``social_*`` is what the neighbours add to any of it, and ``escape`` startles.

One rule above all: a body goes where its nose points, plus the water. Nothing pulls, pushes or slides it. Every wish becomes
a turn, a speed or a pitch, and the turn comes out of the bend of the body (body.py). Alone, reef fish swim in kicks
(kicks.py); the steered steer all the time. The model, its numbers and their sources:
research_notes/Aquarium animal motion/model.md.

Everything moves with the swell: ``base`` is where an animal would be in still water and ``pos`` where it is. Goals are
in base's terms.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.protocol import heading
from aquarium.service.world import kicks
from aquarium.service.world.body import Bends
from aquarium.service.world.kicks import STRIDE, bearing, smooth
from aquarium.service.world.terrain import SURFACE_Y

GAITS = FINS, TAIL, WAGGLE, SHARK, WINGS = range(5)
GAIT = dict(fins=FINS, tail=TAIL, waggle=WAGGLE, shark=SHARK, wings=WINGS)
CALM, ALERT, ESCAPE, REST = range(4)
TAU = 2 * math.pi
GLASS_M = 0.3
BODY = np.array([0.47, 0.25, 0.0, -0.25, -0.45])        # where along itself an animal must not touch rock, body lengths
TOUCH = 0.002
FAST = 1.34                     # tail strength while speeding up, in steady beats (Akanyeti 2017)
SOON = 0.15                     # seconds an animal feels the water ahead of time


def wrap(a):
    return (a + math.pi) % TAU - math.pi


def ease(dt: float, tau):
    """The share of the way to go in dt for a first-order lag of tau."""
    return 1 - np.exp(-dt / tau)


class Animals:
    def __init__(self, cast, rng):
        n, L = cast.n, cast.length
        self.n, self.L, self.rng = n, L, rng
        col = cast.column
        self.gait = np.array([GAIT[g] for g in col("gait")])
        self.turn = col("turn").astype(float)
        self.pitch_most, self.roll_most = np.radians(col("pitch")), np.radians(col("roll"))
        big = L > 0.8
        # state
        self.active = np.zeros(n, bool)
        self.base, self.pos, self.scull = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3))
        self.yaw, self.rate, self.front, self.pitch, self.roll = (np.zeros(n) for _ in range(5))
        self.pitch_lag, self.roll_lag, self.kick, self.bend = (np.zeros(n) for _ in range(4))
        self.v, self.phase, self.pect = np.zeros(n), rng.random(n), rng.random(n)
        self.freq, self.pfreq, self.amp, self.pamp = np.ones(n), np.ones(n), np.zeros(n), np.zeros(n)
        self.beating, self.shelter = np.zeros(n, bool), np.full(n, 0.6)
        self.teleported = np.zeros(n, bool)
        self.room = np.zeros(n)                     # metres to rock at the middle of the body
        self.every_sixth, self.turns = np.arange(n) % 6, 0
        self.bends = Bends(L, col("joints"))
        # the kick: its age and length, that of its beat, the speed it began with, its top and what it is to average
        self.age, self.T, self.beat = np.zeros(n), rng.uniform(0.0, 1.0, n), np.full(n, 0.2)
        self.v0, self.peak, self.want, self.pitch_to = (np.zeros(n) for _ in range(4))
        self.tail, self.dart = np.zeros(n, bool), np.zeros(n, bool)       # this kick is the tail's; it is a startle
        self.stance, self.surge, self.turning = np.zeros(n), np.zeros(n), np.zeros(n)
        # intention
        self.go, self.steered, self.dive, self.keep, self.asleep = (np.zeros(n, bool) for _ in range(5))
        self.aim, self.pace, self.roam = np.zeros((n, 3)), np.zeros(n), np.zeros(n)
        self.face, self.tilt, self.reach = np.zeros(n), np.zeros(n), np.full(n, 0.3)        # reach: station-keeping, BL/s
        self.rate_goal, self.pitch_goal = np.zeros(n), np.zeros(n)
        self.social_turn, self.social_pace, self.social_pitch = np.zeros(n), np.ones(n), np.zeros(n)
        self.state, self.alarm = np.zeros(n, np.int8), np.zeros(n)
        self.push = np.zeros((n, 3))                # not used any more: sim.py still writes it
        # no two alike: tempers, and how fast each beats for the same speed
        self.zest, self.tempo = np.clip(rng.normal(1, 0.12, n), 0.7, 1.35), np.clip(rng.normal(1, 0.08, n), 0.8, 1.2)
        self.cruise, self.sharp = col("cruise") * L * self.zest, col("sharp", 0.0) * self.zest
        self.dash = col("dash").astype(float)       # body lengths a second; the top of a single kick is a third over it
        self.pick, self.fold = col("pick", 0.0), np.where(self.gait == TAIL, 0.0, col("fold", 99.0))
        self.strike, self.scatter = col("strike", [0.0, 0.0]), col("scatter", [1358.0, 419.0])
        self.swing, self.ride = col("swing", 0.0), col("ride")      # turns round with the swell; how much of it carries it
        # what follows from size: small animals are quick, large ones take their time
        root = np.sqrt(L / 0.07)
        self.kick_time = np.minimum(0.5 * np.sqrt(L / 0.06), 1.5) * self.tempo
        self.tau_turn = 0.35 * np.sqrt(L / 0.2)
        self.tau_tilt = np.clip(0.04 + 0.15 * L, 0.05, 0.3)             # two of them make 0.08 + 0.3 L
        self.tau_kick, self.tau_fins, self.tau_hold = np.clip(0.10 + 0.5 * L, 0.12, 0.8), 0.3 * root, 0.25 * np.sqrt(root)
        self.f_hover, self.f_high = 2.8 / root * self.tempo, 12 / root
        self.f_fins = 3.2 / root * self.tempo
        # the plankton eaters hang in the open stream; the rest keep to the slack water by the rock
        self.drift = np.where(col("controller") == "hover", 1.0, 0.35)
        self.girth = np.where(big, 0.30, 0.10)      # body lengths kept clear at the middle, beside and (below) above rock
        self.depth = np.where(big, 0.30, 0.21)
        self.z_most = -(GLASS_M + 0.5 * L + np.where(big, 0.35 * L, 0))
        self.y_most = SURFACE_Y - 0.12 - 0.3 * L
        self.wob_w = TAU / rng.uniform(2.6, 6.5, (n, 3))
        self.wob_p = rng.uniform(0, TAU, (n, 3))

    def place(self, i, pos, yaw, v=0.0) -> None:
        """Put animals somewhere at once: only out of sight, or at the start."""
        self.base[i] = self.pos[i] = pos
        self.yaw[i], self.v[i] = yaw, v
        for a in (self.rate, self.front, self.pitch, self.pitch_lag, self.roll, self.roll_lag, self.bend, self.kick, self.scull,
                  self.social_turn, self.social_pitch, self.alarm, self.roam):
            a[i] = 0.0
        self.bends.clear(i)
        self.social_pace[i], self.state[i] = 1.0, CALM
        self.room[i] = 0.0                          # not known: look at once
        self.aim[i], self.face[i] = pos, yaw
        self.go[i] = self.steered[i] = self.dive[i] = self.asleep[i] = self.dart[i] = self.keep[i] = False
        self.active[i] = self.teleported[i] = True

    # ------------------------------------------------------------------ what others may ask of a body
    def wake(self, i) -> None:
        """It has a new wish: the next kick comes at once, unless it is in the middle of a startle."""
        self.age[i] = np.where(self.dart[i], self.age[i], np.maximum(self.age[i], self.T[i]))

    def turn_by(self, k, angle, then=0.0) -> None:
        self.bends.turn_by(k, angle, then)

    def flick(self, k, side) -> None:
        self.bends.flick(k, side)

    def escape(self, k, yaw, pitch=0.0, top=None) -> None:
        """A C-start towards yaw and pitch: the bend within 25 ms and up, at full speed when it opens (model.md 6.3)."""
        k = np.atleast_1d(k)
        L = self.L[k]
        T1 = 0.025 + 0.09 * L
        self.bends.c_start(k, wrap(yaw - self.yaw[k]), T1)
        self.v0[k], self.peak[k] = self.v[k], np.where(L < 0.1, 0.9, 1.4) if top is None else top
        self.beat[k], self.T[k], self.age[k], self.pitch_to[k] = T1, T1 / 0.41, 0.0, pitch
        self.tail[k] = self.dart[k] = True

    # ------------------------------------------------------------------ a tick
    def move(self, water, terrain, t: float, dt: float) -> None:
        L = self.L
        self.was = self.pos, self.yaw, self.pitch.copy()
        self.turns = (self.turns + 1) % 6
        hold = ~self.go & ~self.steered & (self.roam <= 0)
        wob = np.sin(self.wob_w * t + self.wob_p)
        # the water that carries each, now and in a moment
        stream = water.current * (self.shelter * self.drift)[:, None]
        wash = lambda ahead: (water.surge(self.base[:, 0], self.base[:, 2], ahead) * self.ride * self.shelter)[:, None]  # noqa: E731
        along = np.array([water.dir[0], 0.0, water.dir[1]])
        surge = wash(SOON)
        flow, soon = stream + wash(0.0) * along, stream + surge * along
        # when the swell turns, some turn round with it
        back = np.flatnonzero((surge[:, 0] > 0) != (self.surge > 0))
        self.surge = surge[:, 0]
        if len(back):
            back = back[(self.roam[back] > 0) & ~self.dart[back]]
            self.age[back[self.rng.random(len(back)) < self.swing[back]]] = 9.0

        self.dart &= self.age < self.T
        due = self.active & (self.age >= self.T) & ~self.steered & ~self.bends.turning()
        k = np.flatnonzero(due & ~hold)
        if self.turns % 2 == 0 and len(k):
            kicks.start(self, k[:max(40, self.n // 3)], soon, stream, terrain)
        through = self._hold(np.flatnonzero(hold & self.active), np.flatnonzero(due & hold), flow, dt)

        # turn: the nose first, the body after it
        e = ease(dt, 0.5 * self.tau_turn)
        self.front += (np.where(self.steered, self.rate_goal + self.social_turn, 0.0) - self.front) * e
        self.rate += (self.front - self.rate) * e
        turned = self.bends.step(dt, self.rate, self.front, self.v, self.steered & (self.gait != WINGS)) + self.rate * dt
        self.yaw, self.turning = wrap(self.yaw + turned), turned / dt
        pitch = np.where(hold & ~self.dart, self.tilt, np.where(self.steered, self.pitch_goal + self.social_pitch, self.pitch_to))
        e = ease(dt, self.tau_tilt)
        self.pitch_lag += (pitch + 0.035 * wob[:, 1] - self.pitch_lag) * np.where(self.dart, 0.3, e)
        self.pitch += (self.pitch_lag - self.pitch) * np.where(self.dart, 0.3, e)
        self.kick *= math.exp(-dt / 0.3)
        lean = np.minimum(self.v / L, 1)
        roll = self.roll_most * np.tanh(1.8 * self.turning / self.turn) * lean + 0.07 * wob[:, 2] + self.kick
        self.roll_lag += (roll - self.roll_lag) * e
        self.roll += (self.roll_lag - self.roll) * e
        self.bend = 0.357 * self.bends.K.sum(1)

        nose = heading(self.yaw, self.pitch)
        self._thrust(hold, through, soon, nose, wob, dt)

        # travel: where the nose points, with the water, and what the fins can do for one that keeps its place
        step = (self.v[:, None] * nose + self.scull + stream) * dt
        room = self.z_most - self.pos[:, 2]
        step[:, 2] = np.where(step[:, 2] > 0, step[:, 2] * np.clip(room / (0.15 + 0.6 * L), 0, 1), step[:, 2])
        room_up = self.y_most - self.pos[:, 1]
        step[:, 1] = np.where(step[:, 1] > 0, step[:, 1] * np.clip(room_up / (0.1 + 0.5 * L), 0, 1), step[:, 1])
        self.base += step
        self._settle(water, terrain, room, dt)

    def _hold(self, k, due, flow, dt) -> np.ndarray:
        """On the spot: swim against the water, facing it; the fins do what little is left over."""
        L = self.L
        want = 0.8 * (self.aim - self.base)
        far = np.sqrt((want ** 2).sum(1))
        want *= np.minimum(1, self.reach * L / (far + 1e-9))[:, None]
        through = want - flow
        self.scull *= 1 - ease(dt, 0.2)
        if len(k):
            nose = heading(self.yaw[k], self.pitch[k])
            ahead = (through[k] * nose).sum(1)[:, None]
            fins = through[k] - ahead * nose
            fins *= np.minimum(1, 0.15 * L[k] / (np.sqrt((fins ** 2).sum(1)) + 1e-9))[:, None]
            # nobody swims backwards but one that is at the rock with its mouth, and that one slowly
            fins += np.maximum(np.minimum(ahead, 0), -np.where(self.keep[k], 0.2, 0.05)[:, None] * L[k, None]) * nose
            self.scull[k] += (fins - self.scull[k]) * ease(dt, 0.2)
        if len(due):
            level = np.hypot(through[due, 0], through[due, 2])
            with_water = (level > 0.06 * L[due]) & ~self.keep[due] & ~self.asleep[due]
            g, u = self.rng.normal(size=(len(due), 2)), self.rng.random(len(due))
            cm = np.clip(100 * level, 3, 21)
            spread = np.radians(np.sqrt(np.maximum(self.scatter[due, 0] - self.scatter[due, 1] * np.log(cm), 100)))
            to = np.where(with_water, bearing(through[due]) + self.stance[due], self.face[due])
            off = wrap(to - self.yaw[due])
            shift = (np.abs(off) > 0.35) | (self.keep[due] & (np.abs(off) > 0.12)) | ((far[due] > 0.5 * L[due]) & (np.abs(off) > 0.17))
            off += np.where(with_water, spread * g[:, 0] - self.stance[due], 0)
            self.stance[due] = np.where(shift & with_water, spread * g[:, 0], self.stance[due])
            off = np.clip(wrap(off), -1.3, 1.3) + np.where(self.keep[due], 0, 0.12 * g[:, 1])
            self.bends.turn_by(due, np.where(shift, off, 0))
            self.age[due], self.T[due] = 0.0, np.where(self.keep[due], 0.4, 0.8 + 1.7 * u)
            self.tail[due] = False
        return through

    def _thrust(self, hold, through, soon, nose, wob, dt) -> None:
        """Speed, and the strokes that make it: whole beats and glides, fins for the slow work."""
        L, g, v = self.L, self.gait, self.v
        steady = self.steered & ~self.dart
        kick = ~(hold | steady) | self.dart
        glide = v / (1 + 0.5 / L * v * dt)                                              # 1/v law: McHenry & Lauder 2005
        beating = self.tail & (self.age < self.beat) & kick
        b0, b1 = self.age / self.beat, np.minimum((self.age + dt) / self.beat, 1)
        rise = np.where(self.dart, b1 - b0, b1 * b1 * (3 - 2 * b1) - b0 * b0 * (3 - 2 * b0))
        tail = np.where(beating, v + np.maximum(self.peak - self.v0, 0) * rise, glide)
        speed = np.where(self.tail, tail, v + (self.want - v) * ease(dt, self.tau_fins))
        # steered: beat until a little over the pace, whole beats, then coast until a little under
        pace = self.pace * self.social_pace
        wrapped = self.phase < self.freq * dt
        self.beating = np.where(v < 0.88 * pace, True, np.where((v > 1.12 * pace) & wrapped, False, self.beating))
        soar = np.where(self.beating, v + (1.3 * pace - v) * ease(dt, self.tau_kick),
                        np.where(g == WINGS, v - v * ease(dt, 3.0), glide))
        soar = np.where((g == SHARK) | (g == FINS), v + (pace - v) * ease(dt, 1.5 * self.tau_kick), soar)
        # on the spot
        ahead = np.maximum((through * nose).sum(1), 0)
        still = v + (ahead - v) * ease(dt, self.tau_hold)
        self.v = np.where(kick, speed, np.where(steady, soar, still))
        # the water never carries a fish off tail first: it swims
        need = -(soon * nose).sum(1)
        self.v = np.where(self.v < need, self.v + (need - self.v) * ease(dt, 0.05), self.v)
        self.age += dt

        # tail, in steady beats of the species
        bl = self.v / L
        slow = 1 - smooth(0.4, 1.2, bl)
        amp = 0.1 + 0.4 * slow                                                          # Di Santo 2025: hovering fish scull
        f = bl / STRIDE * self.tempo * (1 - slow) + self.f_hover * slow                 # Bainbridge 1958
        tail = self.tail & kick
        amp = np.where(tail, np.where(beating, np.where(self.peak > 1.1 * self.v0, FAST, 1.0), 0.0), amp)
        f = np.where(tail, np.where(beating, 1 / self.beat, self.freq), f)
        cruising = steady & (g != FINS)
        amp = np.where(cruising, np.where(self.beating, np.where(v < pace, FAST, 1.0), 0.0), amp)
        f = np.where(cruising, np.maximum(bl, pace / L) / STRIDE * self.tempo, f)
        amp, f = np.where(g == WAGGLE, np.maximum(amp, 1.0), amp), np.where(g == WAGGLE, np.maximum(f, 2.3 * self.tempo), f)
        shark = g == SHARK
        amp, f = np.where(shark, 1.0, amp), np.where(shark, bl / (0.77 - 0.062 * bl), f)          # Webb & Keyes 1982
        amp = np.where(self.asleep, 0.1, np.where(g == WINGS, 0.0, amp))
        f = np.minimum(np.where(self.asleep, 0.4 * self.f_hover, f), self.f_high)
        self.amp += (amp - self.amp) * ease(dt, 0.125 / np.maximum(f, 0.5) + 0.01)
        self.freq += (f - self.freq) * ease(dt, 0.03)
        self.phase = (self.phase + self.freq * dt) % 1.0
        # pectorals: rowing, sculling on the spot, folded when the tail works. A ray's are its wings
        row = np.where(tail | cruising, 0.5 * slow, 0.9 - 0.4 * slow) * (0.9 + 0.1 * wob[:, 2])
        pamp = np.where(self.dart, 0.0, np.where(self.asleep, 0.1, row))
        pf = np.minimum(self.f_fins * np.maximum(0.45 + 0.55 * bl, slow), 8)
        wings = g == WINGS
        pamp = np.where(shark, 0.0, np.where(wings, np.where(self.beating, 0.9, 0.12), pamp))
        pf = np.where(wings, self.tempo, pf)
        self.pamp += (pamp - self.pamp) * ease(dt, np.where(wings, 0.4, 0.1))
        self.pfreq += (pf - self.pfreq) * ease(dt, 0.15)
        self.pect = (self.pect + self.pfreq * dt) % 1.0
        if wings.any():                                             # the beat they are counted by
            self.phase[wings], self.freq[wings] = self.pect[wings], self.pfreq[wings]

    def _settle(self, water, terrain, room, dt) -> None:
        """Carry everything with the swell, then make sure that nothing touches rock, glass or the surface."""
        L = self.L
        x, z = self.base[:, 0], self.base[:, 2]
        still = np.clip(np.minimum(0.12 + self.room / 0.45, 0.1 + room / 0.4), 0.1, 1)
        still = np.where(self.asleep, 0.3 * still, still)
        self.shelter += (still - self.shelter) * ease(dt, 1.5)
        sway = water.sway(x, z) * self.ride * self.shelter
        carry = np.stack([water.dir[0] * sway, np.zeros(self.n), water.dir[1] * sway], 1)
        pos = self.base + carry
        nose = heading(self.yaw, self.pitch)
        # whoever is well clear of the rock, or lies still by it, is looked at ten times a second, the rest every tick
        close = (self.room < 0.35 + 0.8 * L) & ~(self.asleep & (np.abs(self.turning) < 0.05))
        look = self.active & (close | (self.every_sixth == self.turns))
        k = np.flatnonzero(look)
        d, n = terrain.sample(pos[k])
        self.room[k] = d
        keep = L[k] * (self.girth[k] + (self.depth[k] - self.girth[k]) * np.abs(n[:, 1]))
        pos[k] += _way_out(d, n, keep, dt)
        k = np.flatnonzero(look & (self.room < 0.75 * L + 0.05))
        least = self.room[k]
        for end in (0.47, -0.45, 0.47, -0.45):              # twice: freeing the tail may push the nose in
            p = pos[k] + end * L[k, None] * nose[k]
            d, n = terrain.sample(p)
            least = np.minimum(least, d)
            pos[k] += _way_out(d, n, 0.004 + 0.04 * L[k], dt / 2)
        self._stay_out(k[least < 0.22 * L[k] + TOUCH], pos, terrain)       # a spur may stand between the points looked at
        pos[:, 2] = np.minimum(pos[:, 2], self.z_most)
        pos[:, 1] = np.minimum(pos[:, 1], self.y_most)
        self.pos = pos
        self.base = pos - carry

    def _stay_out(self, k, pos, terrain) -> None:
        """In a tight corner the way out of one wall is into the next. Whoever still touches keeps last tick's pose, if that was better."""
        at = lambda p, yaw, pitch: terrain.sample(  # noqa: E731
            p[k] + BODY[:, None, None] * (self.L[k, None] * heading(yaw[k], pitch[k])))[0].min(0)
        if len(k):
            now = at(pos, self.yaw, self.pitch)
            k, now = k[now < TOUCH], now[now < TOUCH]
        if len(k):
            p, yaw, pitch = self.was
            k = k[at(p, yaw, pitch) >= now]
            pos[k], self.yaw[k], self.pitch[k], self.pitch_lag[k] = p[k], yaw[k], pitch[k], pitch[k]
            self.rate[k] *= 0.5


def _way_out(d, n, keep, dt):
    """Out of the rock now if inside ``keep`` of it, never faster than 1.5 m/s."""
    return np.clip(keep - d, 0, 1.5 * dt)[:, None] * n
