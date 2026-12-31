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
from collections import namedtuple

import numpy as np

from aquarium.service.world.body import FIELDS, RING, Bends, bend, turn_one, turning
from aquarium.service.world.compiled import clip, ease, fast, heading, part, rock, smooth
from aquarium.service.world.compiled import wrap as wrap1
from aquarium.service.world.kicks import STRIDE, start

GAITS = FINS, TAIL, WAGGLE, SHARK, WINGS = range(5)
GAIT = dict(fins=FINS, tail=TAIL, waggle=WAGGLE, shark=SHARK, wings=WINGS)
CALM, ALERT, ESCAPE, REST = range(4)
TAU = 2 * math.pi
GLASS_M = 0.3
BODY = (0.47, 0.25, 0.0, -0.25, -0.45)        # where along itself an animal must not touch rock, body lengths
TOUCH = 0.002
FAST = 1.34                     # tail strength while speeding up, in steady beats (Akanyeti 2017)
ROVE = 0.35                     # body lengths a second, at most, that one on the spot wanders about it
SOON = 0.15                     # seconds an animal feels the water ahead of time

# what the compiled tick reads and writes, one row per animal: these of Animals, and those of its Bends
OWN = """L gait turn pitch_most roll_most active flown base pos scull yaw rate front pitch roll pitch_lag roll_lag kick bend v phase pect
freq pfreq amp pamp beating shelter room age T beat v0 peak want pitch_to tail dart turning go steered keep asleep aim pace tilt
reach rate_goal pitch_goal social_turn social_pace social_pitch tempo tau_turn tau_tilt tau_kick tau_fins tau_hold f_hover f_high
f_fins ride drift girth depth z_most y_most wob_w wob_p kick_time dive alarm roam cruise sharp pick scatter strike dash fold
stance surge swing face""".split()
Rows = namedtuple("Rows", OWN + FIELDS)


def wrap(a):
    return (a + math.pi) % TAU - math.pi


class Animals:
    def __init__(self, cast, rng, surface_y: float):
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
        self.flown = np.zeros(n, bool)              # somebody else moves these, and writes their rows: move() leaves them alone
        self.room = np.zeros(n)                     # metres to rock at the middle of the body
        self.even = True                            # the kicks come every second move: on the ticks that the schools leave free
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
        self.y_most = surface_y - 0.12 - 0.3 * L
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
        self.go[i] = self.steered[i] = self.dive[i] = self.asleep[i] = self.dart[i] = self.keep[i] = self.flown[i] = False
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
        self.even = not self.even
        b = self.bends
        b.now = (b.now + 1) % RING
        swell = (water.dir[0], water.dir[1], water.k, water.height, water.w, water.angle)
        _move(self._rows(), self.rng, water.current, swell, terrain.arrays, b.now, t, dt, self.even)

    def _rows(self) -> Rows:
        return Rows(*[getattr(self, f) for f in OWN], *[getattr(self.bends, f) for f in FIELDS])


# ------------------------------------------------------------------ a tick, compiled: one animal after another
@fast
def _move(a, rng, current, swell, reef, now, t, dt, even):
    n = len(a.L)
    soon, stream, through, surge, far = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3)), a.surge.copy(), np.zeros(n)
    hold = np.empty(n, np.bool_)
    for i in range(n):
        hold[i] = not a.go[i] and not a.steered[i] and a.roam[i] <= 0
    _look(a, hold, current, swell, t, dt, soon, stream, through, surge, far)
    for i in range(n):                                      # when the swell turns, some turn round with it
        if (surge[i] > 0) != (a.surge[i] > 0) and a.roam[i] > 0 and not a.dart[i] and rng.random() < a.swing[i]:
            a.age[i] = 9.0
        a.surge[i] = surge[i]
    kick, shift = np.empty(n, np.int64), np.empty(n, np.int64)
    kicks, shifts, most = 0, 0, max(40, n // 3)
    for i in range(n):
        a.dart[i] = a.dart[i] and a.age[i] < a.T[i]
        if a.active[i] and not a.flown[i] and a.age[i] >= a.T[i] and not a.steered[i] and not turning(a, i):
            if hold[i]:
                shift[shifts] = i
                shifts += 1
            elif even and kicks < most:
                kick[kicks] = i
                kicks += 1
    start(a, rng, kick[:kicks], soon, stream, reef)
    if shifts:
        _shift(a, rng, shift[:shifts], through, far)
    _tick(a, hold, through, soon, stream, swell, reef, now, t, dt)


@part
def _shift(a, rng, due, through, far):
    """Those on the spot whose moment has come: round to face the water, or what they are to face."""
    n = len(due)
    g, u = rng.normal(0.0, 1.0, (n, 2)), rng.random(n)
    for m in range(n):
        i = due[m]
        L, yaw, keep = a.L[i], a.yaw[i], a.keep[i]
        level = math.hypot(through[i, 0], through[i, 2])
        with_water = level > 0.06 * L and not keep and not a.asleep[i]
        spread = math.radians(math.sqrt(max(a.scatter[i, 0] - a.scatter[i, 1] * math.log(clip(100 * level, 3.0, 21.0)), 100.0)))
        off = wrap1((math.atan2(through[i, 0], -through[i, 2]) + a.stance[i] if with_water else a.face[i]) - yaw)
        big = abs(off)
        shift = big > 0.35 or (keep and big > 0.12) or (far[i] > 0.5 * L and big > 0.17)
        if with_water:
            off += spread * g[m, 0] - a.stance[i]
            if shift:
                a.stance[i] = spread * g[m, 0]
        off = clip(wrap1(off), -1.3, 1.3) + (0.0 if keep else 0.12 * g[m, 1])
        turn_one(a, i, off if shift else 0.0, 0.0)
        a.age[i], a.T[i] = 0.0, 0.4 if keep else 0.8 + 1.7 * u[m]
        a.tail[i] = False


@part
def _look(a, hold, current, swell, t, dt, soon, stream, through, surge, far):
    """The water that carries each animal, and what one that holds its place makes of it: swim against it, facing it; the
    fins do what little is left over. Fills in: that water in a moment, its steady part, the way wanted through it, the swell's
    share of it, metres to go."""
    dirx, dirz, wave, height, w, angle = swell
    calm, trim = 1 - ease(dt, 0.2), ease(dt, 0.2)
    for i in range(len(a.L)):
        if not a.active[i] or a.flown[i]:
            continue
        L, x, y, z = a.L[i], a.base[i, 0], a.base[i, 1], a.base[i, 2]
        s, r = a.shelter[i] * a.drift[i], a.ride[i] * a.shelter[i]
        if a.asleep[i]:                                     # in its bed no water moves it
            s = r = 0.0
        place = wave * (dirx * x + dirz * z) - angle
        now, surge[i] = height * w * math.sin(place) * r, height * w * math.sin(place - w * SOON) * r
        for c in range(3):
            stream[i, c] = current[c] * s
        soon[i, 0], soon[i, 1], soon[i, 2] = stream[i, 0] + surge[i] * dirx, stream[i, 1], stream[i, 2] + surge[i] * dirz
        px, py, pz = 0.8 * (a.aim[i, 0] - x), 0.8 * (a.aim[i, 1] - y), 0.8 * (a.aim[i, 2] - z)
        if hold[i] and not a.keep[i] and not a.asleep[i]:   # nobody hangs from a nail: it wanders about its place, in its own time
            r = ROVE * L * a.drift[i]
            px += r * math.sin(0.5 * a.wob_w[i, 0] * t + a.wob_p[i, 0])
            py += 0.4 * r * math.sin(0.5 * a.wob_w[i, 1] * t + a.wob_p[i, 2])
            pz += r * math.sin(0.5 * a.wob_w[i, 2] * t + a.wob_p[i, 1])
        far[i] = math.sqrt(px * px + py * py + pz * pz)
        most = min(1.0, a.reach[i] * L / (far[i] + 1e-9))
        px, py, pz = px * most - stream[i, 0] - now * dirx, py * most - stream[i, 1], pz * most - stream[i, 2] - now * dirz
        through[i, 0], through[i, 1], through[i, 2] = px, py, pz
        for c in range(3):
            a.scull[i, c] *= calm
        if hold[i]:
            nx, ny, nz = heading(a.yaw[i], a.pitch[i])
            ahead = px * nx + py * ny + pz * nz
            fx, fy, fz = px - ahead * nx, py - ahead * ny, pz - ahead * nz
            if a.asleep[i]:                                 # it settles back into its bed on its fins, whichever way that is
                fx, fy, fz, ahead = px, py, pz, 0.0
                through[i, 0] = through[i, 1] = through[i, 2] = 0.0
            f = min(1.0, 0.15 * L / (math.sqrt(fx * fx + fy * fy + fz * fz) + 1e-9))
            # nobody swims backwards but one that is at the rock with its mouth, and that one slowly
            back = max(min(ahead, 0.0), -(0.2 if a.keep[i] else 0.05) * L)
            a.scull[i, 0] += (fx * f + back * nx - a.scull[i, 0]) * trim
            a.scull[i, 1] += (fy * f + back * ny - a.scull[i, 1]) * trim
            a.scull[i, 2] += (fz * f + back * nz - a.scull[i, 2]) * trim


@part
def _tick(a, hold, through, soon, stream, swell, reef, now, t, dt):
    e_still, e_need, e_wing, e_freq, e_pect, fade = (ease(dt, 1.5), ease(dt, 0.05), ease(dt, 3.0), ease(dt, 0.03),
                                                     ease(dt, 0.15), math.exp(-dt / 0.3))
    dirx, dirz, wave, height, _, angle = swell
    for i in range(len(a.L)):
        if not a.active[i] or a.flown[i]:
            continue
        L, g, v, dart, steered, asleep = a.L[i], a.gait[i], a.v[i], a.dart[i], a.steered[i], a.asleep[i]
        wob1, wob2 = math.sin(a.wob_w[i, 1] * t + a.wob_p[i, 1]), math.sin(a.wob_w[i, 2] * t + a.wob_p[i, 2])
        yaw_was, pitch_was = a.yaw[i], a.pitch[i]

        # ---- turn: the nose first, the body after it
        e = ease(dt, 0.5 * a.tau_turn[i])
        a.front[i] += ((a.rate_goal[i] + a.social_turn[i] if steered else 0.0) - a.front[i]) * e
        a.rate[i] += (a.front[i] - a.rate[i]) * e
        turned = bend(a, i, now, dt, v, steered and g != WINGS) + a.rate[i] * dt
        yaw = a.yaw[i] = wrap1(yaw_was + turned)
        turning = a.turning[i] = turned / dt
        to = a.tilt[i] if hold[i] and not dart else a.pitch_goal[i] + a.social_pitch[i] if steered else a.pitch_to[i]
        tilt = ease(dt, a.tau_tilt[i])
        e = 0.3 if dart else tilt
        a.pitch_lag[i] += (to + 0.035 * wob1 - a.pitch_lag[i]) * e
        a.pitch[i] += (a.pitch_lag[i] - a.pitch[i]) * e
        a.kick[i] *= fade
        roll = a.roll_most[i] * math.tanh(1.8 * turning / a.turn[i]) * min(v / L, 1.0) + 0.07 * wob2 + a.kick[i]
        a.roll_lag[i] += (roll - a.roll_lag[i]) * tilt
        a.roll[i] += (a.roll_lag[i] - a.roll[i]) * tilt
        a.bend[i] = 0.357 * (a.K[i, 0] + a.K[i, 1] + a.K[i, 2])
        nx, ny, nz = heading(yaw, a.pitch[i])

        # ---- speed, and the strokes that make it: whole beats and glides, fins for the slow work
        steady = steered and not dart
        kicking = dart or not (hold[i] or steady)
        tail = a.tail[i] and kicking
        beating = tail and a.age[i] < a.beat[i]
        glide = v / (1 + 0.5 / L * v * dt)                  # 1/v law: McHenry & Lauder 2005
        pace = a.pace[i] * a.social_pace[i]
        # steered: beat until a little over the pace, whole beats, then coast until a little under
        if v < 0.88 * pace:
            a.beating[i] = True
        elif v > 1.12 * pace and a.phase[i] < a.freq[i] * dt:
            a.beating[i] = False
        strokes = a.beating[i]
        if kicking:
            if beating:
                b0, b1 = a.age[i] / a.beat[i], min((a.age[i] + dt) / a.beat[i], 1.0)
                rise = b1 - b0 if dart else b1 * b1 * (3 - 2 * b1) - b0 * b0 * (3 - 2 * b0)
                speed = v + max(a.peak[i] - a.v0[i], 0.0) * rise
            else:
                speed = glide if tail else v + (a.want[i] - v) * ease(dt, a.tau_fins[i])
        elif steady:
            if g == SHARK or g == FINS:
                speed = v + (pace - v) * ease(dt, 1.5 * a.tau_kick[i])
            elif strokes:
                speed = v + (1.3 * pace - v) * ease(dt, a.tau_kick[i])
            else:
                speed = v - v * e_wing if g == WINGS else glide
        else:                                               # on the spot
            ahead = max(through[i, 0] * nx + through[i, 1] * ny + through[i, 2] * nz, 0.0)
            speed = v + (ahead - v) * ease(dt, a.tau_hold[i])
        # the water never carries a fish off tail first: it swims
        need = -(soon[i, 0] * nx + soon[i, 1] * ny + soon[i, 2] * nz)
        if speed < need:
            speed += (need - speed) * e_need
        a.v[i] = speed
        a.age[i] += dt

        # ---- tail, in steady beats of the species
        bl = speed / L
        slow = 1 - smooth(0.4, 1.2, bl)
        cruising = steady and g != FINS
        if cruising:
            amp, f = (FAST if v < pace else 1.0) if strokes else 0.0, max(bl, pace / L) / STRIDE * a.tempo[i]
        elif tail:
            amp = (FAST if a.peak[i] > 1.1 * a.v0[i] else 1.0) if beating else 0.0
            f = 1 / a.beat[i] if beating else a.freq[i]
        else:                                               # Di Santo 2025: hovering fish scull; Bainbridge 1958
            amp, f = 0.1 + 0.4 * slow, bl / STRIDE * a.tempo[i] * (1 - slow) + a.f_hover[i] * slow
        if g == WAGGLE:
            amp, f = max(amp, 1.0), max(f, 2.3 * a.tempo[i])
        elif g == SHARK:
            amp, f = 1.0, bl / (0.77 - 0.062 * bl)          # Webb & Keyes 1982
        elif g == WINGS:
            amp = 0.0
        if asleep:
            amp, f = 0.1, 0.4 * a.f_hover[i]
        f = min(f, a.f_high[i])
        a.amp[i] += (amp - a.amp[i]) * ease(dt, 0.125 / max(f, 0.5) + 0.01)
        a.freq[i] += (f - a.freq[i]) * e_freq
        a.phase[i] = (a.phase[i] + a.freq[i] * dt) % 1.0
        # pectorals: rowing, sculling on the spot, folded when the tail works. A ray's are its wings
        if g == WINGS:
            row, f = 0.9 if strokes else 0.12, a.tempo[i]
        else:
            row = (0.5 * slow if tail or cruising else 0.9 - 0.4 * slow) * (0.9 + 0.1 * wob2)
            row = 0.0 if dart or g == SHARK else 0.1 if asleep else row
            f = min(a.f_fins[i] * max(0.45 + 0.55 * bl, slow), 8.0)
        a.pamp[i] += (row - a.pamp[i]) * ease(dt, 0.4 if g == WINGS else 0.1)
        a.pfreq[i] += (f - a.pfreq[i]) * e_pect
        a.pect[i] = (a.pect[i] + a.pfreq[i] * dt) % 1.0
        if g == WINGS:                                      # the beat they are counted by
            a.phase[i], a.freq[i] = a.pect[i], a.pfreq[i]

        # ---- travel: where the nose points, with the water, and what the fins can do for one that keeps its place
        sx, sy, sz = ((speed * nx + a.scull[i, 0] + stream[i, 0]) * dt, (speed * ny + a.scull[i, 1] + stream[i, 1]) * dt,
                      (speed * nz + a.scull[i, 2] + stream[i, 2]) * dt)
        room = a.z_most[i] - a.pos[i, 2]
        if sz > 0:
            sz *= clip(room / (0.15 + 0.6 * L), 0.0, 1.0)
        if sy > 0:
            sy *= clip((a.y_most[i] - a.pos[i, 1]) / (0.1 + 0.5 * L), 0.0, 1.0)
        x, y, z = a.base[i, 0] + sx, a.base[i, 1] + sy, a.base[i, 2] + sz

        # ---- carried with the swell; then nothing may touch rock, glass or the surface
        still = clip(min(0.12 + a.room[i] / 0.45, 0.1 + room / 0.4), 0.1, 1.0)
        a.shelter[i] += ((0.3 * still if asleep else still) - a.shelter[i]) * e_still
        sway = height * math.cos(wave * (dirx * x + dirz * z) - angle) * a.ride[i] * a.shelter[i]
        cx, cz = dirx * sway, dirz * sway
        x, z = x + cx, z + cz
        d, ox, oy, oz = rock(x, y, z, reef)
        a.room[i] = d
        if kicking and not asleep:                          # it brakes for a wall: 1 L/s at the rock, more the further off
            into = -speed * (nx * ox + ny * oy + nz * oz) - L - 4 * max(d - a.girth[i] * L, 0.0)
            if into > 0:
                a.v[i] = max(speed - into * e_need, 0.0)
        # off the wall no faster than it might swim: only what touches is moved at once (_clear)
        shove = (0.5 * L + 0.02) * dt
        out = clip(L * (a.girth[i] + (a.depth[i] - a.girth[i]) * abs(oy)) - d, 0.0, shove)
        x, y, z = x + out * ox, y + out * oy, z + out * oz
        if d < 0.75 * L + 0.05:
            least = d
            for end in (0.47, -0.45, 0.47, -0.45):      # twice: freeing the tail may push the nose in
                r = end * L
                d, ox, oy, oz = rock(x + r * nx, y + r * ny, z + r * nz, reef)
                least = min(least, d)
                out = clip(0.004 + 0.04 * L - d, 0.0, shove)
                x, y, z = x + out * ox, y + out * oy, z + out * oz
            if least < 0.22 * L + TOUCH:                # a spur may stand between the points looked at
                x, y, z, least = _clear(x, y, z, L, nx, ny, nz, reef)
                if least < TOUCH:
                    # in a tight corner the way out of one wall is into the next: it keeps last tick's pose, if that was better
                    mx, my, mz = heading(yaw_was, pitch_was)
                    ax, ay, az, before = _clear(a.pos[i, 0], a.pos[i, 1], a.pos[i, 2], L, mx, my, mz, reef)
                    if before >= least:
                        x, y, z = ax, ay, az
                        a.yaw[i], a.pitch[i], a.pitch_lag[i] = yaw_was, pitch_was, pitch_was
                        a.rate[i] *= 0.5
        y, z = min(y, a.y_most[i]), min(z, a.z_most[i])
        a.pos[i, 0], a.pos[i, 1], a.pos[i, 2] = x, y, z
        a.base[i, 0], a.base[i, 1], a.base[i, 2] = x - cx, y, z - cz


@part
def _clear(x, y, z, L, nx, ny, nz, reef):
    """(where a body in that pose is free of rock, or the best place found; how far the nearest part of it is from rock)."""
    bx, by, bz, best = x, y, z, -np.inf
    for _ in range(4):                                      # off whatever part is deepest, then look again
        least, ox, oy, oz = np.inf, 0.0, 0.0, 0.0
        for s in BODY:
            r = s * L
            d, qx, qy, qz = rock(x + r * nx, y + r * ny, z + r * nz, reef)
            if d < least:
                least, ox, oy, oz = d, qx, qy, qz
        if least > best:
            bx, by, bz, best = x, y, z, least
        if least >= TOUCH:
            break
        out = min(TOUCH + 0.002 - least, 0.01)
        x, y, z = x + out * ox, y + out * oy, z + out * oz
    return bx, by, bz, best
