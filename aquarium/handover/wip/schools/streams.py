"""Visitors: a shoal, a shark or a pair of rays that comes in from out of sight, crosses the tank and leaves.

A Route is a curve through open water, new every time. In a shoal only the informed few steer for it all the time (Couzin
2005); the rest keep company by the school rule (school.py) and look to the route when they have strayed. On the way a shoal
may stop: to mill, to feed in a loose cloud, to graze the rock. ``Hunt`` is a visit of two shoals, one after the other.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import CubicSpline

from aquarium.service.protocol import heading
from aquarium.service.world.animals import wrap

STEP = 0.1                  # metres between a route's points
DECIDE = 4 / 60             # seconds between a shoaling animal's decisions (school.py)
LEADERS = 0.18              # of a shoal
SLIDE_S = 3.0               # how long a shoal takes to change its mood

# depth: metres behind the glass; clear: metres from rock; tube: half width and height of the shoal; look: metres ahead;
# pause: what they may stop for (MOODS), how often, for how many seconds
KINDS = {
    "fusiliers": dict(species="fusilier", depth=(3.8, 8.0), height=(0.1, 1.9), clear=0.55, tube=(0.85, 0.42), length=3.6,
                      look=1.5, size=(55, 90), pause=("feed", 0.35, (20, 45))),
    "trevally": dict(species="trevally", depth=(4.8, 8.5), height=(0.4, 1.7), clear=0.8, tube=(0.90, 0.42), length=3.2, look=1.3,
                     size=(18, 26), pause=("mill", 1.0, (25, 60))),
    "hunt": dict(species="trevally", depth=(4.8, 8.5), height=(0.4, 1.7), clear=0.8, tube=(0.60, 0.35), length=2.4, look=1.3,
                 size=(8, 12)),
    "shark": dict(species="reef_shark", depth=(3.2, 8.5), height=(-0.1, 1.2), clear=0.62, tube=(0, 0), length=0, look=1.9,
                  size=(1, 1), over_crest=0.65),
    "eagle_ray": dict(species="eagle_ray", depth=(3.6, 8.0), height=(0.2, 1.35), clear=0.75, tube=(0.75, 0.25), length=1.8,
                      look=1.8, size=(1, 2)),
    "surgeonfish": dict(species="surgeonfish", depth=(3.0, 7.5), height=(0.1, 1.1), clear=0.3, tube=(0.40, 0.22), length=2.2,
                        look=0.8, size=(15, 22), pause=("graze", 1.0, (22, 42))),
}
# a shoal that has stopped: the two dials (Filella 2018's cloud and mill), the pull round the middle, metres about the spot
MOODS = {"mill": dict(noise=0.3, align=1.5, guide=0.6, room=1.6), "feed": dict(noise=0.7, align=1.0, guide=0.0, room=1.1),
         "circle": dict(noise=0.3, align=1.5, guide=2.0, room=2.4), "graze": {}}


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


def plan(rng, kind: str, terrain, windows, size_m: float, mood: str | None = None, spot=None) -> Route | None:
    """A new way through the tank, both ends out of sight, by a place to stop at if the shoal has a ``mood`` to (at ``spot``, if
    given). None if this draw would touch something."""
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
    if mood == "graze":                                     # somewhere on the way
        crests = [f for f in terrain.features if f["kind"] in ("bommie", "crest", "ledge")
                  and windows.sees(f["pos"][None], -0.3)[0]]
        if not crests:
            return None
        c = crests[rng.integers(len(crests))]
        q = c["pos"] + rng.uniform(-0.5, 0.5, 3) * c["radius"] * np.array([1, 0, 1])
        stop_at = terrain.to_height(q[None], 0.42, 8)[0]
        mids = [stop_at]
    elif mood:                                              # in the open, with room to turn
        stop_at = spot if spot is not None else open_water(rng, k, terrain, windows, MOODS[mood]["room"])
        if stop_at is None:
            return None
        mids = [stop_at]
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


def open_water(rng, k: dict, terrain, windows, room: float) -> np.ndarray | None:
    """A place in the picture where a shoal can turn round and round."""
    m, (near, far) = 60, k["depth"]
    p = np.c_[rng.uniform(-1.3, 1.6, m), rng.uniform(0.5, 1.5, m), -rng.uniform(max(near, room + 1.2), far, m)]
    a = np.linspace(0, 2 * math.pi, 8, endpoint=False)
    ring = p[:, None] + room * np.c_[np.cos(a), 0 * a, np.sin(a)]
    ok = (terrain.sample(ring)[0].min(1) > 0.3) & (terrain.sample(p)[0] > 0.7) & windows.sees(p, -0.3)
    return p[np.argmax(ok)] if ok.any() else None


class Pass:
    """One visit: the animals on a route, from placing them offstage to hiding them there."""

    def __init__(self, world, kind: str, slots: np.ndarray, route: Route, mood: str | None = None):
        rng, a = world.rng, world.animals
        self.kind, self.route, self.k = kind, route, KINDS[kind]
        lo, hi = self.k["size"]
        self.i = np.sort(rng.permutation(slots)[: rng.integers(min(lo, len(slots)), min(hi, len(slots)) + 1)])
        n = len(self.i)
        spec = world.cast.by_name[self.k["species"]]
        dials = spec["school"]
        self.social, self.home_dials = n > 4, dict(noise=dials.get("noise", 0.0), align=dials.get("align", 0.0), guide=0.0)
        self.dials = dict(self.home_dials)
        self.pace = spec["cruise"] * float(np.median(a.L[self.i])) * rng.uniform(0.88, 1.15)
        self.own_pace = np.clip(rng.normal(1, 0.1 if self.social else 0.05, n), 0.8, 1.2)
        # to begin with: denser at the head, a ragged tail; a disc across
        behind = self.k["length"] * rng.beta(1.3, 1.9, n) if n > 1 else np.zeros(1)
        r, b = np.sqrt(rng.random(n)), rng.uniform(0, 2 * math.pi, n)
        self.lane = np.c_[r * np.cos(b) * self.k["tube"][0], r * np.sin(b) * self.k["tube"][1]]
        self.level = np.clip(rng.normal(0, 0.5, n), -1, 1) * self.k["tube"][1]         # each keeps about to its own depth
        self.lead = rng.random(n) < LEADERS
        self.s = self.k["length"] + 0.2 - behind
        p, t, side = route.at(self.s)
        p = p + side_up(side, self.lane)
        room = 0.05 + 0.6 * a.L[self.i]                     # the outer lanes may run through rock where the route does not
        tight = world.terrain.sample(p)[0] < room
        p[tight] = world.terrain.to_height(p[tight], room[tight], 8)
        a.place(self.i, p, np.arctan2(t[:, 0], -t[:, 2]), self.pace)
        world.school.forget(self.i)
        a.aim[self.i] = p
        a.steered[self.i] = True
        a.rate_goal[self.i], a.pitch_goal[self.i], a.pace[self.i] = 0, 0, self.pace
        # the stop on the way
        self.mood, self.paused, self.leave_at = mood, False, None
        self.stay = rng.uniform(*self.k["pause"][2]) if mood and "pause" in self.k else 0.0
        self.centre = route.at(np.array([route.stop]))[0][0] if route.stop is not None else None
        self.way = rng.choice([-1.0, 1.0])                  # round to the right or the left (no handedness: Tunstrom 2013)
        self.next_wave = 0.0
        self.due = world.t + self.stay + 1.5 * (route.length + self.k["length"]) / self.pace      # after this, stragglers just leave

    def going(self, w) -> bool:
        """Only the last few are left, on their way out: something else may begin."""
        return w.animals.active[self.i].sum() <= 0.1 * len(self.i)

    def steer(self, w) -> bool:
        """Those whose turn it is decide. False when the last has gone."""
        a = w.animals
        k = np.flatnonzero(w.school.due[self.i])
        if len(k):
            self._pause(w)
            on = k[a.steered[self.i[k]]]
            if len(on):
                self._decide(w, on)
            gone = k[(self.s[k] > self.route.length - 0.3) | (w.t > self.due)]
            gone = gone[~w.windows.sees(a.pos[self.i[gone]], 0.6 * a.L[self.i[gone]])]
            a.active[self.i[gone]] = False
        return bool(a.active[self.i].any())

    # ------------------------------------------------------------------ the stop
    def _pause(self, w) -> None:
        """Arrive and leave, and let the dials slide: a school turns into a mill, or a mill into a school, by itself."""
        here = w.animals.active[self.i]
        if self.mood and not self.paused and self.leave_at is None and np.median(self.s[here]) > self.route.stop - 0.4:
            self.paused, self.leave_at, self.since = True, w.t + self.stay, w.t
        if self.paused and w.t > self.leave_at:
            self.paused = False
        to = {**self.home_dials, **{k: v for k, v in MOODS[self.mood].items() if k != "room"}} if self.paused else self.home_dials
        for key, v in to.items():
            self.dials[key] += (v - self.dials[key]) * 2 * w.dt / SLIDE_S

    def leave(self, w, at: float) -> None:
        self.leave_at = at
        self.due = max(self.due, at + 1.5 * (self.route.length - (self.route.stop or 0)) / self.pace)

    # ------------------------------------------------------------------ under way
    def _decide(self, w, k) -> None:
        a, i, route, S = w.animals, self.i[k], self.route, w.school
        p, yaw, v, L = a.pos[i], a.yaw[i], a.v[i], a.L[i]
        c, t, _ = route.at(self.s[k])
        # how far along: by dead reckoning, then the nearest point near there; never standing still, or an animal could circle
        # one point of the route for good
        least = self.s[k] + (1.0 if w.t > self.due else 0.35) * self.pace * DECIDE
        nose = heading(yaw, a.pitch[i])
        self.s[k] += np.maximum(v * DECIDE * (nose * t).sum(1), 0)
        c, t, _ = route.at(self.s[k])
        self.s[k] = np.maximum(self.s[k] + np.clip(((p - c) * t).sum(1), -0.2, 0.2), least)
        if self.paused:
            self.s[k] = np.minimum(self.s[k], route.stop + 0.2)
            if self.mood == "graze":                        # each that is there drops out to feed; from leave_at they gather and go
                for m in k[self.s[k] > route.stop - 0.6]:
                    w.brain.graze_with(self.i[m], self.centre, self.leave_at + w.rng.gamma(2.0, 1.3))
        rate, pitch, pace = self._school(w, k, p, yaw) if self.social else self._alone(w, k, p, yaw)
        most = S.limit[i]
        e, turn, speed, up = S.flight(i, self.pace)
        if len(e):
            rate[e], pitch[e], pace[e] = 0.35 * rate[e] + turn, up, speed
            most = most.copy()
            most[e] *= 3
        # rock, glass and the surface ahead
        look = p + nose * (0.7 * v + 0.6 * L)[:, None]
        d, n = w.terrain.sample(look)
        glass = a.z_most[i] - look[:, 2]
        n = np.where((glass < d)[:, None], [0.0, 0.0, -1.0], n)
        near = np.clip(1 - np.minimum(d, glass) / (0.25 + 0.7 * L), 0, 1.3)
        right = n[:, 0] * np.cos(yaw) + n[:, 2] * np.sin(yaw)
        head_on = near * np.maximum(-(n * nose).sum(1), 0) * (np.abs(right) < 0.3)            # neither side is better: the one it leans to
        side = np.clip(2 * right, -1, 1) + head_on * np.where(right < 0, -1, 1)
        rate = rate * (1 - 0.7 * np.minimum(near, 1)) + near * most * side
        pitch = pitch + 0.6 * near * n[:, 1] - 0.8 * np.clip(1 - (a.y_most[i] - p[:, 1]) / 0.25, 0, 1)
        a.rate_goal[i] = np.clip(rate, -most, most)
        a.pitch_goal[i] = np.clip(pitch, -a.pitch_most[i], a.pitch_most[i])
        a.pace[i] = pace
        # a flank rolled through the light now and then
        if self.social and a.gait[i[0]] == 1:
            flash = np.flatnonzero(w.rng.random(len(k)) < 0.005)
            a.kick[i[flash]] = w.rng.choice([-1, 1], len(flash)) * w.rng.uniform(0.35, 0.7, len(flash))

    def _alone(self, w, k, p, yaw):
        """A big one, or two: along the route, not cutting a corner that it would not fit round."""
        a, i, route = w.animals, self.i[k], self.route
        look = np.full(len(k), self.k["look"])
        for m, to in enumerate(route.at(self.s[k] + look)[0]):
            look[m] *= 1.0 if w.terrain.clear(p[m], to[None], 0.32 * a.L[i[m]], 10)[0] else 0.4
        ahead, _, side = route.at(self.s[k] + look)
        want = ahead + side_up(side, self.lane[k]) - p
        err = wrap(np.arctan2(want[:, 0], -want[:, 2]) - yaw)
        rate = 0.7 * 0.45 / a.tau_turn[i] * np.sin(np.clip(err, -1.57, 1.57))
        return a.turn[i] * np.tanh(rate / a.turn[i]), np.arctan2(want[:, 1], np.hypot(want[:, 0], want[:, 2])), self.pace * self.own_pace[k]

    def _school(self, w, k, p, yaw):
        """The rule, and the way: the leaders steer for it, the rest when they have strayed from it."""
        a, i, S, D = w.animals, self.i[k], w.school, self.dials
        mates = self.i[a.active[self.i] & a.steered[self.i]]
        turn, pace, up = S.rule(i, mates, D["noise"], D["align"], self.pace)
        beat = self.pace / S.ell[i]
        if self.paused and self.mood != "graze":
            to, room = self.centre - p, MOODS[self.mood]["room"]
            off = np.hypot(to[:, 0], to[:, 2])
            bearing, climb, lead = np.arctan2(to[:, 0], -to[:, 2]), 0.0, False
            middle = np.median(a.pos[mates], axis=0) - p
            round_ = np.arctan2(middle[:, 0], -middle[:, 2]) + self.way * math.pi / 2
            if self.mood == "circle":                       # hunters keep their distance from the prey
                round_ = bearing + self.way * (math.pi / 2 - np.clip((off - room) / 0.8, -1, 1))
                off = 0 * off
            turn = turn + D["guide"] * beat * np.sin(round_ - yaw)
        else:
            c, t, _ = self.route.at(self.s[k])
            to, room = self.route.at(self.s[k] + self.k["look"])[0] - p, self.k["tube"][0]
            off = np.linalg.norm(np.cross(p - c, t), axis=1)
            bearing, climb, lead = np.arctan2(to[:, 0], -to[:, 2]), np.arcsin(t[:, 1]), self.lead[k]
        err = np.clip(wrap(bearing - yaw), -1.57, 1.57)
        stray = np.clip(off / room - 0.7, 0, 1.5)
        turn = turn + np.where(lead, np.maximum(2.5 * stray, 0.8), 2.5 * stray) * beat * np.sin(err)
        height = (to[:, 1] + self.level[k]) / self.k["tube"][1]
        up = 0.35 * (up + np.clip(height, -1.5, 1.5) * 0.6)
        return turn, climb + np.clip(up, -0.5, 0.5), self.pace * self.own_pace[k] * np.clip(pace, 0.45, 3)

    def rejoin(self, w, i) -> None:
        a = w.animals
        a.go[i], a.steered[i], a.dive[i] = False, True, False
        a.rate_goal[i], a.pitch_goal[i], a.pace[i], a.tilt[i] = 0, 0.1, self.pace, 0


def side_up(side, lane):
    return np.c_[side[:, 0] * lane[:, 0], lane[:, 1], side[:, 1] * lane[:, 0]]
