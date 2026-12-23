"""Visitors: a shoal, a shark or a pair of rays that comes in from out of sight, crosses the tank and leaves.

A Route is a curve through open water, new every time. Each animal follows it from where it is itself, so a turn runs
down the shoal instead of happening to it. Between themselves shoaling fish follow Gautrais 2012 (attraction, alignment)
with Katz 2011's speed changes, in the form measured in research_notes/Aquarium build/animals.md section 6.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import CubicSpline

from aquarium.service.protocol import heading
from aquarium.service.world.animals import wrap

STEP = 0.1                  # metres between a route's points
DECIDE = 0.1                # seconds between an animal's decisions

# depth: metres behind the glass; clear: metres from rock; tube: half width and height of the shoal; look: metres ahead;
# restless: rad/s of random turning, the dial between a drilled school and a loose one
KINDS = {
    "fusiliers": dict(species="fusilier", depth=(3.8, 8.0), height=(0.1, 1.9), clear=0.55, tube=(0.85, 0.42), length=5.0,
                      look=1.5, size=(55, 90), restless=0.8),
    "trevally": dict(species="trevally", depth=(4.8, 8.5), height=(0.4, 1.7), clear=0.8, tube=(0.60, 0.42), length=3.2, look=1.3,
                     size=(18, 26), wheel=1.9, restless=0.25),
    "shark": dict(species="reef_shark", depth=(3.2, 8.5), height=(-0.1, 1.2), clear=0.62, tube=(0, 0), length=0, look=1.9,
                  size=(1, 1), over_crest=0.65),
    "eagle_ray": dict(species="eagle_ray", depth=(3.6, 8.0), height=(0.2, 1.35), clear=0.75, tube=(0.75, 0.25), length=1.8,
                      look=1.8, size=(1, 2)),
    "surgeonfish": dict(species="surgeonfish", depth=(3.0, 7.5), height=(0.1, 1.1), clear=0.3, tube=(0.40, 0.22), length=2.2,
                        look=0.8, size=(15, 22), stop=(22, 42), restless=0.6),
}


class Route:
    def __init__(self, points: np.ndarray, stop: float | None = None):
        self.p = points
        t = np.gradient(points, axis=0)
        self.t = t / np.linalg.norm(t, axis=1, keepdims=True)
        side = np.c_[-self.t[:, 2], self.t[:, 0]]                 # to the right of the way, level
        self.side = side / (np.linalg.norm(side, axis=1, keepdims=True) + 1e-9)
        self.length, self.stop = (len(points) - 1) * STEP, stop

    def at(self, s: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(point, direction, level side) at s metres along; beyond an end, straight on."""
        q = np.clip(s / STEP, 0, len(self.p) - 1.001)
        i = q.astype(int)
        f = (q - i)[:, None]
        t = self.t[i]
        over = (s - np.clip(s, 0, self.length))[:, None]
        return self.p[i] * (1 - f) + self.p[i + 1] * f + t * over, t, self.side[i]


def plan(rng, kind: str, terrain, windows, size_m: float) -> Route | None:
    """A new way through the tank, both ends out of sight; None if this draw would touch something."""
    k = KINDS[kind]
    side = rng.choice([-1.0, 1.0])
    near, far = k["depth"]
    lo, hi = k["height"]
    margin = 0.6 + max(k["tube"][0], 0.3) + 0.6 * size_m

    def wing(s, z, y):
        x = np.arange(0, 16, 0.25)
        p = np.c_[s * x, np.full(len(x), y), np.full(len(x), z)]
        unseen = ~(windows.sees(p, margin) | windows.sees(p + [0, 0.6, 0], margin) | windows.sees(p - [0, 0.6, 0], margin))
        inside = np.flatnonzero(~unseen)
        return p[min((inside[-1] + 1) if len(inside) else 0, len(x) - 1)]

    z = -rng.uniform(near, far, 4)
    y = rng.uniform(lo, hi, 4)
    start, end = wing(side, z[0], y[0]), wing(-side, z[3], y[3])
    stop_at, mids = None, []
    span = 0.28 * (near + far)
    if k.get("stop"):                                       # graze somewhere on the way
        crests = [f for f in terrain.features if f["kind"] in ("bommie", "crest", "ledge")
                  and windows.sees(f["pos"][None], -0.3)[0]]
        if not crests:
            return None
        c = crests[rng.integers(len(crests))]
        q = c["pos"] + rng.uniform(-0.5, 0.5, 3) * c["radius"] * np.array([1, 0, 1])
        stop_at = terrain.to_height(q[None], 0.42, 8)[0]
        mids = [stop_at]
    elif k.get("wheel"):                                    # a turn or two on the stage
        r = k["wheel"] * rng.uniform(0.9, 1.2)
        c = np.array([rng.uniform(-0.6, 1.6), 0, -rng.uniform(near + 0.6 * r, far)])
        turns, way = rng.integers(1, 3) + 0.5 * rng.random(), rng.choice([-1.0, 1.0])
        a = np.linspace(0, turns * 2 * math.pi, int(turns * 7))
        mids = list(c + np.c_[side * r * np.cos(a), np.linspace(y[1], y[2], len(a)), way * r * np.sin(a)])
    else:
        mids = [np.array([side * span * rng.uniform(0.2, 0.7), y[1], z[1]]), np.array([-side * span * rng.uniform(0.2, 0.7), y[2], z[2]])]
        crests = [f for f in terrain.features if f["kind"] == "crest" and windows.sees(f["pos"][None], -0.3)[0]]
        if crests and rng.random() < k.get("over_crest", 0):        # close by the shoals over the crest
            c = crests[0]["pos"]
            mids[rng.integers(2)] = c + [rng.uniform(-0.4, 0.4), rng.uniform(0.7, 1.1), rng.choice([-1.4, 1.2])]
            mids.sort(key=lambda p: -side * p[0])
    away = np.array([side, 0, 0]) * (k["length"] + 1.0)
    way = np.array([start + away, start, *mids, end, end - away * 0.6])
    chord = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1) ** 0.5)]
    p = CubicSpline(chord, way)(np.linspace(0, chord[-1], 400))
    top = 2.55 - 0.3 * size_m - k["tube"][1]
    for _ in range(60):                                     # off the rock, then smooth, again and again
        d, n = terrain.sample(p)
        p = p + (n * [0.6, 1.0, 0.6]) * np.clip(k["clear"] + k["tube"][1] - d, 0, 0.12)[:, None]
        p[1:-1] = 0.25 * p[:-2] + 0.5 * p[1:-1] + 0.25 * p[2:]
        p[:, 1] = np.minimum(p[:, 1], top)
        p[:, 2] = np.minimum(p[:, 2], -(0.6 + 0.9 * size_m + k["tube"][0]))
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    s = np.arange(0, run[-1], STEP)
    p = np.stack([np.interp(s, run, p[:, a]) for a in range(3)], 1)
    ends = np.r_[p[: int((k["length"] + 0.5) / STEP)], p[-3:]]
    if terrain.sample(p)[0].min() < 0.75 * k["clear"] or windows.sees(ends, 0.3 * size_m).any():
        return None
    stop = float(s[np.argmin(((p - stop_at) ** 2).sum(1))]) if stop_at is not None else None
    if stop is not None and np.linalg.norm(p[int(stop / STEP)] - stop_at) > 0.8:
        return None
    return Route(p, stop)


class Pass:
    """One visit: the animals on a route, from placing them offstage to hiding them there."""

    def __init__(self, world, kind: str, slots: np.ndarray, route: Route):
        rng, a = world.rng, world.animals
        self.kind, self.route, self.k = kind, route, KINDS[kind]
        lo, hi = self.k["size"]
        self.i = np.sort(rng.permutation(slots)[: rng.integers(min(lo, len(slots)), min(hi, len(slots)) + 1)])
        n = len(self.i)
        spec = world.cast.by_name[self.k["species"]]
        self.spacing, self.social = spec["spacing"], n > 4
        self.pace = spec["cruise"] * float(np.median(a.L[self.i])) * rng.uniform(0.88, 1.15)
        self.own_pace = rng.normal(1, 0.05, n)
        # denser at the head, a ragged tail; a disc across
        self.behind = self.k["length"] * rng.beta(1.3, 1.9, n) if n > 1 else np.zeros(1)
        r, b = np.sqrt(rng.random(n)), rng.uniform(0, 2 * math.pi, n)
        self.lane = np.c_[r * np.cos(b) * self.k["tube"][0], r * np.sin(b) * self.k["tube"][1]]
        self.wander_w, self.wander_p = 2 * math.pi / rng.uniform(5, 17, (n, 3)), rng.uniform(0, 2 * math.pi, (n, 3))
        self.lead = rng.random(n) < 0.18
        self.head = self.k["length"] + 0.2                  # where the front of the shoal should be by now
        self.s = self.head - self.behind
        self.along = np.full(a.n, np.inf)
        p, t, side = route.at(self.s)
        p = p + side_up(side, self.lane)
        room = 0.05 + 0.6 * a.L[self.i]                     # the outer lanes may run through rock where the route does not
        tight = world.terrain.sample(p)[0] < room
        p[tight] = world.terrain.to_height(p[tight], room[tight], 8)
        a.place(self.i, p, np.arctan2(t[:, 0], -t[:, 2]), self.pace)
        a.aim[self.i] = p
        a.steered[self.i] = True
        a.rate_goal[self.i], a.pitch_goal[self.i] = 0, 0
        a.pace[self.i], a.beating[self.i] = self.pace, rng.random(n) < 0.6
        self.stay = rng.uniform(*self.k["stop"]) if route.stop is not None else 0.0
        self.leave_at = None
        self.due = world.t + self.stay + 1.5 * (route.length + self.k["length"]) / self.pace      # after this, stragglers just leave

    def going(self, w) -> bool:
        """Only the last few are left, on their way out: something else may begin."""
        return w.animals.active[self.i].sum() <= 0.1 * len(self.i)

    def steer(self, w) -> bool:
        """A sixth of the animals decide each tick. False when the last has gone."""
        a, dt = w.animals, w.dt
        waiting = self.leave_at is not None and w.t < self.leave_at
        if not waiting:
            self.head += self.pace * dt
        k = np.flatnonzero(((self.i + w.tick) % 6 == 0) & a.active[self.i])
        if len(k):
            on = k[a.steered[self.i[k]]]
            if len(on):
                self._decide(w, on)
            gone = k[(self.s[k] > self.route.length - 0.3) | (w.t > self.due)]
            gone = gone[~w.windows.sees(a.pos[self.i[gone]], 0.6 * a.L[self.i[gone]])]
            a.active[self.i[gone]] = False
        return bool(a.active[self.i].any())

    def _decide(self, w, k) -> None:
        a, i, route = w.animals, self.i[k], self.route
        p, yaw, v, L = a.pos[i], a.yaw[i], a.v[i], a.L[i]
        c, t, _ = route.at(self.s[k])
        # how far along: by dead reckoning, then the nearest point near there; never standing still, or an animal could circle
        # one point of the route for good
        least = self.s[k] + (1.0 if w.t > self.due else 0.35) * self.pace * DECIDE
        nose = heading(yaw, a.pitch[i])
        self.s[k] += np.clip(v * DECIDE * (nose * t).sum(1), 0, None)
        c, t, _ = route.at(self.s[k])
        self.s[k] = np.maximum(self.s[k] + np.clip(((p - c) * t).sum(1), -0.3, 0.3), least)
        if route.stop is not None and self._arrive(w, k):
            return
        sway = 0.45 * np.sin(self.wander_w[k] * w.t + self.wander_p[k])
        look = np.full(len(k), self.k["look"])
        if not self.social:                                 # a big one does not cut a corner that it would not fit round
            for m, to in enumerate(route.at(self.s[k] + look)[0]):
                look[m] *= 1.0 if w.terrain.clear(p[m], to[None], 0.32 * L[m], 10)[0] else 0.4
        ahead, t, side = route.at(self.s[k] + look)
        lane = self.lane[k] * (1 + sway[:, :1]) + sway[:, 1:] * np.array(self.k["tube"]) * 0.6
        want = ahead + side_up(side, lane) - p
        level = np.hypot(want[:, 0], want[:, 2]) + 1e-6
        err = wrap(np.arctan2(want[:, 0], -want[:, 2]) - yaw)
        pitch = np.arctan2(want[:, 1], level)
        gain = 0.45 / a.tau_turn[i]
        rate, push = gain * (np.where(self.lead[k], 0.8, 0.42) if self.social else 0.7) * np.sin(np.clip(err, -1.57, 1.57)), 0.0
        if self.social:
            turn, lift, push = self._company(w, k, yaw, v, L)
            rate, pitch = rate + turn, pitch + lift
            rate = rate + w.rng.normal(0, self.k["restless"], len(k))
        # rock ahead; a threat: round its flank and close up behind it
        d, n = w.terrain.sample(p + nose * (0.7 * v + 0.6 * L)[:, None])
        near = np.clip(1 - d / (0.25 + 0.7 * L), 0, 1)
        right = np.c_[np.cos(yaw), np.sin(yaw)]
        rate = rate + near * a.turn[i] * np.clip(2 * (n[:, [0, 2]] * right).sum(1), -1, 1)        # nothing for a floor
        pitch = pitch + 0.6 * near * n[:, 1]
        fear = w.fear[i]
        if fear.any():
            away = w.away[i]
            rate = rate * (1 - fear) + 1.4 * fear * a.turn[i] * np.sign((away[:, [0, 2]] * right).sum(1))
            pitch, push = pitch + 0.5 * fear * away[:, 1], push + 1.6 * fear
        lag = self.head - self.behind[k] * (1 + 0.5 * sway[:, 0]) - self.s[k]
        a.rate_goal[i] = a.turn[i] * np.tanh(rate / a.turn[i])
        a.pitch_goal[i] = np.clip(pitch, -a.pitch_most[i], a.pitch_most[i])
        a.pace[i] = self.pace * self.own_pace[k] * np.clip(1 + push + np.clip(0.3 * lag, -0.4, 0.6), 0.45, 3)
        # a flank rolled through the light now and then
        if a.gait[i[0]] == 1:
            flash = w.rng.random(len(k)) < 0.012
            a.kick[i] = np.where(flash, w.rng.choice([-1, 1], len(k)) * w.rng.uniform(0.35, 0.7, len(k)), a.kick[i])

    def _company(self, w, k, yaw, v, L):
        """(turn rate, pitch, speed change) that the nearest seven ask for."""
        a, i = w.animals, self.i[k]
        j, d3 = w.near[i], w.near_d[i]
        # in a wheel the far side swims the other way: company is only who is on the same stretch of the route
        self.along[self.i] = self.s
        ok = (np.abs(self.along[j] - self.s[k][:, None]) < 2.0) & (d3 < 6 * L[:, None])
        D = a.pos[j] - a.pos[i][:, None]
        s, c = np.sin(yaw)[:, None], np.cos(yaw)[:, None]
        front, right = D[..., 0] * s - D[..., 2] * c, D[..., 0] * c + D[..., 2] * s
        dh = np.hypot(front, right) + 1e-4
        l, scale = L[:, None], L[:, None] / 0.2
        body = d3 / (self.spacing * l)                          # 1 = the distance they like
        attract = 0.41 / scale * np.minimum(dh, 5 * l) * right / dh
        align = 1.8 * 2.7 / scale * np.minimum(v, 0.9)[:, None] * np.sin(a.yaw[j] - yaw[:, None])
        n = np.maximum(ok.sum(1), 1)
        turn = ((attract + align) * (1 + front / dh) * ok).sum(1) / n
        close = np.clip(1 - body, 0, 1) * ok
        turn -= (4.0 * close * np.sign(right)).sum(1)
        lift = -(1.2 * close * D[..., 1] / (d3 + 1e-4)).sum(1)
        behind = np.clip((np.abs(front) / l - 1.5) / 2.5, 0, 1) * (body > 1.3) * ok
        push = (-1.5 * close * np.sign(front) + 0.4 * behind * np.sign(front)).sum(1) / n
        return turn, lift, push

    def _arrive(self, w, k) -> bool:
        """The grazers: at the stop each drops out to feed; from leave_at the shoal gathers and goes."""
        if self.leave_at is None and (self.s[k] > self.route.stop - 0.3).any():
            self.leave_at = w.t + self.stay
            self.head = self.route.stop + 0.3
        if self.leave_at is None or w.t > self.leave_at:
            return False
        at = k[self.s[k] > self.route.stop - 0.5 - 0.35 * self.behind[k]]
        for m in at:
            w.brain.graze_with(self.i[m], self.route.p[int(self.route.stop / STEP)], self.leave_at + w.rng.gamma(2.0, 1.3))
        return len(at) == len(k)

    def rejoin(self, w, i) -> None:
        a = w.animals
        a.go[i], a.steered[i], a.dive[i] = False, True, False
        a.rate_goal[i], a.pitch_goal[i], a.pace[i], a.tilt[i] = 0, 0.1, self.pace, 0


def side_up(side, lane):
    return np.c_[side[:, 0] * lane[:, 0], lane[:, 1], side[:, 1] * lane[:, 0]]
