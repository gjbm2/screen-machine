"""Bodies: one row per animal, and how an intention becomes a pose.

A brain or a stream only says what an animal wants. ``go`` swims it to ``aim`` at ``pace``; otherwise it holds station
at ``aim``, facing ``face``, tilted by ``tilt``. ``keep``: not to be nudged off the spot. ``asleep``: fins
all but still.
A ``steered`` one is given its turn rate and pitch instead. This file
turns that into thrust, glides, turns, bends and fins, and keeps the body out of the rock and behind the glass.

Everything moves with the swell: ``base`` is where an animal would be in still water and ``pos`` where it is. Goals are
in base's terms, so nobody fights the water.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.protocol import heading
from aquarium.service.world.terrain import SURFACE_Y

GAITS = HOVER, TAIL, PECTORAL, WAGGLE, SHARK, WINGS = range(6)
GAIT = dict(hover=HOVER, tail=TAIL, pectoral=PECTORAL, waggle=WAGGLE, shark=SHARK, wings=WINGS)
TAU = 2 * math.pi
GLASS_M = 0.3
BODY = np.array([0.47, 0.25, 0.0, -0.25, -0.45])        # where along itself an animal must not touch rock, body lengths
TOUCH = 0.002
FOLD_BL = 3.2                   # above this many lengths a second the pectorals fold and the tail takes over


def wrap(a):
    return (a + math.pi) % TAU - math.pi


def ease(dt: float, tau):
    """The share of the way to go in dt for a first-order lag of tau."""
    return 1 - np.exp(-dt / tau)


class Animals:
    def __init__(self, cast, rng):
        n, L = cast.n, cast.length
        self.n, self.L = n, L
        self.gait = np.array([GAIT[g] for g in cast.column("gait")])
        self.turn = cast.column("turn").astype(float)
        self.pitch_most, self.roll_most = np.radians(cast.column("pitch")), np.radians(cast.column("roll"))
        big = L > 0.8
        # state
        self.active = np.zeros(n, bool)
        self.base, self.pos = np.zeros((n, 3)), np.zeros((n, 3))
        self.yaw, self.rate, self.pitch, self.roll = (np.zeros(n) for _ in range(4))
        self.pitch_lag, self.roll_lag, self.kick, self.bend = (np.zeros(n) for _ in range(4))
        self.v, self.slip, self.push, self.shove = np.zeros(n), np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3))
        self.phase, self.pect = rng.random(n), rng.random(n)
        self.freq, self.pfreq, self.amp, self.pamp = np.ones(n), np.ones(n), np.zeros(n), np.zeros(n)
        self.beating, self.shelter = np.zeros(n, bool), np.full(n, 0.6)
        self.teleported = np.zeros(n, bool)
        self.room = np.zeros(n)                     # metres to rock at the middle of the body
        self.every_sixth, self.turns = np.arange(n) % 6, 0
        # intention
        self.go, self.steered, self.dive, self.keep, self.asleep = (np.zeros(n, bool) for _ in range(5))
        self.aim, self.pace = np.zeros((n, 3)), np.zeros(n)
        self.face, self.tilt, self.reach = np.zeros(n), np.zeros(n), np.full(n, 0.55)       # reach: station-keeping, BL/s
        self.rate_goal, self.pitch_goal = np.zeros(n), np.zeros(n)
        # what follows from size: small animals are quick, large ones take their time
        self.tau_turn = np.clip(0.06 + 0.25 * L, 0.07, 0.42)
        self.tau_tilt = np.clip(0.09 + 0.22 * L, 0.1, 0.4)
        self.tau_glide = np.where(self.gait == WINGS, 3.0, 0.8 * np.sqrt(L / 0.2))
        self.tau_kick = np.clip(0.10 + 0.5 * L, 0.12, 0.8)
        self.tau_amp = np.clip(0.05 + 0.25 * L, 0.06, 0.35)
        self.f_low = np.where(self.gait == WINGS, 0.55, (0.1 / L) ** 0.4)
        self.f_high = np.where(self.gait == WINGS, 0.9, 2.6 / np.sqrt(L))
        self.ride = np.full(n, 0.05)      # how much of the swell carries it
        self.ride[np.isin(cast.column("controller"), ("anemone", "cleaner"))] = 0.2          # these stay by one coral
        # the plankton eaters hang in the open stream; the rest keep to the slack water by the rock
        self.drift = np.where(cast.column("controller") == "hover", 1.0, 0.35)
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
        for a in (self.rate, self.pitch, self.pitch_lag, self.roll, self.roll_lag, self.bend, self.kick):
            a[i] = 0.0
        self.slip[i] = self.push[i] = self.shove[i] = 0.0
        self.room[i] = 0.0                          # not known: look at once
        self.aim[i], self.face[i] = pos, yaw
        self.go[i] = self.steered[i] = self.dive[i] = self.asleep[i] = False
        self.active[i] = self.teleported[i] = True

    def move(self, water, terrain, t: float, dt: float) -> None:
        L, go = self.L, self.go & ~self.steered
        self.was = self.pos, self.yaw, self.pitch.copy()
        hold = ~self.go & ~self.steered
        wob = np.sin(self.wob_w * t + self.wob_p)
        nose = heading(self.yaw, self.pitch)
        current = water.current * (self.shelter * self.drift)[:, None]
        yaw_goal, pitch_goal, pace = self.face + 0.05 * wob[:, 0], self.tilt + 0.035 * wob[:, 1], np.zeros(self.n)
        pace[self.steered], pitch_goal[self.steered] = self.pace[self.steered], self.pitch_goal[self.steered]

        # hold: a gentle pull back to the spot, and as much swimming as the current needs
        want = self.aim - self.base
        most = self.reach * L
        gap = np.sqrt((want ** 2).sum(1))
        pull = 1.6 * want * np.clip(1 - 0.35 * L / (gap + 1e-9), 0, 1)[:, None]          # near enough is there
        pull *= np.minimum(1, most / (np.sqrt((pull ** 2).sum(1)) + 1e-9))[:, None]
        through = pull - current
        # a fish faces the way it has to swim: it turns, and does not slide home tail first
        swim = np.hypot(through[:, 0], through[:, 2])
        turn = hold & ~self.asleep & (swim > 0.12 * L) & ~self.keep
        yaw_goal[turn] = np.arctan2(through[:, 0], -through[:, 2])[turn]
        pace[hold] = np.clip((through * nose).sum(1), 0, 1.6 * L)[hold]

        # go: straight there, bending round what is in the way
        k = np.flatnonzero(go & self.active)
        if len(k):
            far = np.sqrt((want[k] ** 2).sum(1)) + 1e-6
            u, f, v, l = want[k] / far[:, None], nose[k], self.v[k], L[k]
            d, n = terrain.sample(self.pos[k] + f * (0.5 * l + 0.45 * v + 0.05)[:, None])
            near = np.clip(1 - d / np.minimum(0.12 + 0.6 * l + 0.3 * v, 0.5 * far + 0.25 * l), 0, 1)[:, None]
            into = np.minimum(0, (u * n).sum(1, keepdims=True))
            along = f - (f * n).sum(1, keepdims=True) * n
            u = u + near * (0.5 * n - into * n + 0.35 * along)
            u /= np.sqrt((u ** 2).sum(1, keepdims=True)) + 1e-9
            level = np.hypot(u[:, 0], u[:, 2])
            yaw_goal[k] = np.where(level > 0.12, np.arctan2(u[:, 0], -u[:, 2]), self.yaw[k])
            pitch_most = np.where(self.dive[k], 1.1, self.pitch_most[k])
            pitch_goal[k] = np.clip(np.arcsin(np.clip(u[:, 1], -1, 1)), -pitch_most, pitch_most)
            ahead = np.clip(np.cos(yaw_goal[k] - self.yaw[k]), 0, 1)
            pace[k] = np.minimum(self.pace[k] * (0.2 + 0.8 * ahead ** 2), 0.35 * l + 2.4 * far)

        # turn
        gain, most = 0.45 / self.tau_turn, self.turn
        gain, most = np.where(hold, 0.45 * gain, gain), np.where(hold, 0.55 * most, most)
        rate = most * np.tanh(gain * wrap(yaw_goal - self.yaw) / most)
        rate[self.steered] = self.rate_goal[self.steered]
        self.rate += (rate - self.rate) * ease(dt, self.tau_turn)
        self.yaw = wrap(self.yaw + self.rate * dt)
        e = ease(dt, self.tau_tilt)
        self.pitch_lag += (pitch_goal - self.pitch_lag) * e
        self.pitch += (self.pitch_lag - self.pitch) * e
        self.kick *= math.exp(-dt / 0.3)
        speed_bl = self.v / L
        roll = self.roll_most * np.tanh(1.8 * self.rate / self.turn) * np.clip(speed_bl, 0, 1) + 0.045 * wob[:, 2] + self.kick
        self.roll_lag += (roll - self.roll_lag) * e
        self.roll += (self.roll_lag - self.roll) * e
        # the body lies along the path just swum: quick to bend, slower to straighten
        bend = np.tanh(0.75 * self.rate * L / np.maximum(self.v, 0.9 * L))
        tau = np.where(np.abs(bend) > np.abs(self.bend), 0.05 + 0.2 * L, 0.16 + 0.4 * L)
        self.bend += (bend - self.bend) * ease(dt, tau)

        self._thrust(pace, hold, through, wob, dt)

        # travel
        # holding, it is carried nowhere by the current, and its fins push it a little up, down and aside, hardly back
        ahead = (pull * nose).sum(1)[:, None]
        move = np.maximum(ahead, 0) * nose + 0.35 * (pull - ahead * nose) * [1, 2.5, 1] + 0.05 * np.minimum(ahead, 0) * nose
        slip = np.where(hold[:, None], move - self.v[:, None] * nose - current, 0.0)
        self.slip += (slip - self.slip) * ease(dt, 0.16 + 0.5 * L)[:, None]
        self.shove += (self.push - self.shove) * ease(dt, 0.12 + 0.3 * L)[:, None]
        self.aim += (hold & ~self.keep)[:, None] * self.shove * dt          # makes room for a neighbour, and stays there
        step = (self.v[:, None] * heading(self.yaw, self.pitch) + self.slip + self.shove + current) * dt
        room = self.z_most - self.pos[:, 2]
        step[:, 2] = np.where(step[:, 2] > 0, step[:, 2] * np.clip(room / (0.15 + 0.6 * L), 0, 1), step[:, 2])
        room_up = self.y_most - self.pos[:, 1]
        step[:, 1] = np.where(step[:, 1] > 0, step[:, 1] * np.clip(room_up / (0.1 + 0.5 * L), 0, 1), step[:, 1])
        self.base += step
        self._settle(water, terrain, room, dt)

    def _thrust(self, pace, hold, through, wob, dt) -> None:
        """Strokes and glides: beat until a little over the speed wanted, coast until a little under."""
        L, g = self.L, self.gait
        self.beating = np.where(self.v < 0.88 * pace, True, np.where(self.v > 1.12 * pace, False, self.beating))
        steady = hold | (g == SHARK)
        rise = np.where(self.beating, 1.3 * pace - self.v, -self.v)
        tau = np.where(self.beating, self.tau_kick, self.tau_glide)
        settle = np.where(pace < 0.5 * self.v, 0.5 * self.tau_glide, self.tau_kick * 1.5)       # hold: brake with the fins
        self.v += np.where(steady, (pace - self.v) * ease(dt, settle), rise * ease(dt, tau))

        bl, want = np.abs(self.v) / L, np.maximum(pace, 0) / L
        fins = (g == PECTORAL) & (np.maximum(bl, want) < FOLD_BL)
        # tail
        drive = np.where(self.beating, np.clip(0.6 + 0.1 * want, 0, 1), 0.0)
        amp = np.where(fins, 0.16 * drive, drive)
        amp = np.where(hold, np.clip(0.05 + 0.14 * bl, 0, 0.3), amp)
        amp = np.where((g == WAGGLE), np.maximum(amp, 0.42), amp)
        amp = np.where(g == SHARK, np.clip(0.35 + 0.9 * bl, 0, 1), amp)
        f = np.clip(np.maximum(np.abs(self.v), pace) / (0.7 * L), self.f_low, self.f_high)
        f = np.where((g == WAGGLE) & hold, 2.3, f)
        self.amp += (amp - self.amp) * ease(dt, self.tau_amp)
        self.freq += (f - self.freq) * ease(dt, 0.15)
        self.phase = (self.phase + self.freq * dt) % 1.0
        # pectorals: rowing, sculling on the spot, folded at speed
        effort = np.sqrt((through ** 2).sum(1)) / L
        scull = np.clip(0.22 + 0.3 * effort, 0, 0.75) * (0.8 + 0.2 * wob[:, 2])
        row = np.where(fins, np.where(self.beating, 0.9, 0.25), np.where(bl > FOLD_BL, 0.0, 0.12))
        pamp = np.where(hold, scull, row)
        pamp = np.where(g >= SHARK, 0.0, np.where(self.asleep, 0.25 * pamp, pamp))
        pf = np.clip(np.where(hold, 0, np.maximum(self.v, pace)) / (0.65 * L), 1.6 * (0.1 / L) ** 0.4, 5.5)
        self.pamp += (pamp - self.pamp) * ease(dt, 0.12)
        self.pfreq += (pf - self.pfreq) * ease(dt, 0.2)
        self.pect = (self.pect + self.pfreq * dt) % 1.0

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
        self.turns = (self.turns + 1) % 6
        close = (self.room < 0.35 + 0.8 * L) & ~(self.asleep & (np.abs(self.rate) < 0.05))
        look = self.active & (close | (self.every_sixth == self.turns))
        k = np.flatnonzero(look)
        d, n = terrain.sample(pos[k])
        self.room[k] = d
        keep = L[k] * (self.girth[k] + (self.depth[k] - self.girth[k]) * np.abs(n[:, 1]))
        pos[k] += _way_out(d, n, keep, L[k], dt)
        k = np.flatnonzero(look & (self.room < 0.75 * L + 0.05))
        least = self.room[k]
        for end in (0.47, -0.45, 0.47, -0.45):              # twice: freeing the tail may push the nose in
            p = pos[k] + end * L[k, None] * nose[k]
            d, n = terrain.sample(p)
            least = np.minimum(least, d)
            pos[k] += _way_out(d, n, 0.004 + 0.04 * L[k], L[k], dt / 2)
        self._stay_out(k[least < 0.015], pos, terrain)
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


def _way_out(d, n, keep, L, dt):
    """Out of the rock now if inside ``keep`` of it (never faster than 1.5 m/s), and a slow lean away just outside."""
    hard = np.clip(keep - d, 0, 1.5 * dt)
    soft = np.clip(keep + 0.1 * L - d, 0, 0.1 * L) * ease(dt, 0.3)
    return (hard + soft)[:, None] * n
