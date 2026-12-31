"""Visitors: a shoal, a shark or a pair of rays that comes in from out of sight, crosses the tank and leaves.

A Route is a curve through open water, new every time. In a shoal only the informed few steer for it all the time (Couzin
2005); the rest keep company by the school rule (school.py) and look to the route when they have strayed. On the way a shoal
may stop: to mill, to feed in a loose cloud, to graze the rock.

``planning`` works a route out in small pieces, so that the world is never late for it.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import CubicSpline

from aquarium.service.world import company
from aquarium.service.world.way import way as search
from aquarium.service.world.animals import wrap
from aquarium.service.world.window import HAZE_M

STEP = 0.1                  # metres between a route's points
DECIDE = 4 / 60             # seconds between a shoaling animal's decisions (school.py)
LEADERS = 0.18              # of a shoal
SLIDE_S = 3.0               # how long a shoal takes to change its mood

# depth: metres behind the glass; clear: metres from rock; tube: half width and height of the shoal; look: metres ahead;
# ends: the same as depth, for where they come in and leave, if that is elsewhere: a river comes round a reef and forward;
# pause: what they may stop for (MOODS), how often, for how many seconds; haze: how often they come out of the blue, straight on
KINDS = {
    "fusiliers": dict(species="fusilier", depth=(1.2, 6.8), height=(0.4, 2.1), clear=0.55, tube=(0.85, 0.42), length=3.6,
                      look=1.5, size=(55, 90), pause=("feed", 0.35, (20, 45)), haze=0.25),
    "trevally": dict(species="trevally", depth=(1.8, 7.0), height=(0.5, 1.9), clear=0.8, tube=(0.90, 0.42), length=3.2, look=1.3,
                     size=(18, 26), pause=("mill", 1.0, (25, 60)), haze=0.25),
    "shark": dict(species="reef_shark", depth=(1.7, 8.5), height=(-0.1, 1.2), clear=0.62, tube=(0, 0), length=0, look=1.9,
                  size=(1, 1), over_crest=0.65, haze=0.35),
    "eagle_ray": dict(species="eagle_ray", depth=(2.2, 8.0), height=(0.2, 1.35), clear=0.75, tube=(0.75, 0.25), length=1.8,
                      look=1.8, size=(1, 2), haze=0.35),
    # big schools (shoal.py): their girth follows from their number; only their core, "tube", is kept clear of the rock
    "river": dict(species="fusilier", depth=(1.1, 6.5), ends=(6.4, 10.0), height=(0.7, 1.75), clear=0.45, tube=(0.5, 0.25), length=1.6, look=0.7,
                  size=(130, 1000), pause=("drum", 0.0, (90, 200)), haze=0.0, big=True),
    "far school": dict(species="fusilier", depth=(8.0, 11.0), height=(1.3, 1.9), clear=0.45, tube=(0.5, 0.25), length=1.6, look=0.7,
                       size=(300, 1000), pause=("drum", 1.0, (120, 260)), haze=0.0, big=True),
    # feeding: plankton comes by in the open water before the reef, so they hang in it, loose and slow, and are carried along close to the glass
    "drift": dict(species="fusilier", depth=(0.95, 1.5), ends=(1.2, 4.5), height=(0.3, 1.3), clear=0.4, tube=(0.35, 0.25), length=1.6, look=0.7,
                  size=(60, 220), pace=0.55, haze=0.0, big=True),
    "surgeonfish": dict(species="surgeonfish", depth=(1.2, 7.5), height=(0.1, 1.1), clear=0.3, tube=(0.40, 0.22), length=2.2,
                        look=0.8, size=(15, 22), pause=("graze", 1.0, (22, 42))),
}
# a shoal that has stopped: the two dials (Filella 2018's cloud and mill), the pull round the middle, metres about the spot
MOODS = {"mill": dict(noise=0.3, align=1.5, guide=1.0, room=1.6), "feed": dict(noise=0.7, align=1.0, guide=0.0, room=1.1),
         "drum": dict(room=2.0), "graze": {}}
PIECE = 4                   # of the sixty rounds that smooth a route, how many at a time


class Route:
    def __init__(self, points: np.ndarray, stop: float | None = None, room: float = 1.0):
        """``room``: how much of the clearance it asked for a school has at the narrowest place, 0.55 to 1."""
        self.p, self.room = points, room
        t = np.gradient(points, axis=0)
        self.t = t / np.linalg.norm(t, axis=1, keepdims=True)
        side = np.c_[-self.t[:, 2], self.t[:, 0]]                 # to the right of the way, level
        self.side = side / (np.linalg.norm(side, axis=1, keepdims=True) + 1e-9)
        self.length, self.stop = (len(points) - 1) * STEP, stop

    def at(self, s: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(point, direction, level side) at s metres along; beyond an end, straight on."""
        at, way, side = np.empty((len(s), 3)), np.empty((len(s), 3)), np.empty((len(s), 2))
        company.on(s, self.p, self.t, self.side, STEP, self.length, at, way, side)
        return at, way, side


def plan(*args, **kw) -> Route | None:
    """``planning`` at one go."""
    work = planning(*args, **kw)
    while True:
        try:
            next(work)
        except StopIteration as done:
            return done.value if isinstance(done.value, Route) else None


def planning(rng, kind: str, terrain, windows, size_m: float, mood: str | None = None):
    """A new way through the tank, both ends out of sight, by a place to stop at if the shoal has a ``mood`` to. A curve is drawn first; where
    the reef leaves it no room, a way round is searched for (way.py). A generator: it stops for breath now and then, and returns the Route, or in a few
    words why there is none."""
    k = KINDS[kind]
    side = rng.choice([-1.0, 1.0])
    most = terrain.surface_y - 0.45                         # as high as anybody goes
    lo, hi = k["height"]
    hi = min(hi, most - 0.15 - k["tube"][1])
    lo = min(lo, hi - 0.4)
    margin = 0.6 + max(k["tube"][0], 0.3) + 0.6 * size_m

    def wing(s, z, y):
        x = np.arange(0, 28, 0.25)
        p = np.c_[s * x, np.full(len(x), y), np.full(len(x), z)]
        unseen = ~(windows.sees(p, margin) | windows.sees(p + [0, 0.6, 0], margin) | windows.sees(p - [0, 0.6, 0], margin))
        inside = np.flatnonzero(~unseen)
        return p[min((inside[-1] + 1) if len(inside) else 0, len(x) - 1)]

    def blue():
        """Straight behind, where the water has swallowed it."""
        return np.array([rng.uniform(-3.0, 4.0), rng.uniform(hi - 0.3, hi), -(HAZE_M + 0.6 * size_m + 0.3)])

    def off_stage(s):
        """Beside the picture, in open water if there is any there."""
        for _ in range(8):
            p = wing(s, -rng.uniform(*k.get("ends", k["depth"])), rng.uniform(lo, hi))
            if terrain.distance(p[None])[0] > k["clear"] + k["tube"][1]:
                break
        return p

    start = off_stage(side)
    yield
    end = off_stage(-side)
    off, on = np.array([side, 0, 0]), np.array([-side, 0, 0])               # which way is out, at either end
    if rng.random() < k.get("haze", 0):                     # more often in than out: they grow out of the blue
        if rng.random() < 0.7:
            start, off = blue(), np.array([0, 0, -1.0])
        else:
            end, on = blue(), np.array([0, 0, -1.0])
    yield
    stop_at, mids = None, []
    if mood == "graze":                                     # somewhere on the way
        crests = [f for f in terrain.features if f["kind"] in ("bommie", "crest", "ledge")
                  and windows.sees(f["pos"][None], -0.3)[0]]
        if not crests:
            return "nothing to graze"
        c = crests[rng.integers(len(crests))]
        q = c["pos"] + rng.uniform(-0.5, 0.5, 3) * c["radius"] * np.array([1, 0, 1])
        stop_at = terrain.to_height(q[None], 0.42, 8)[0]
        mids = [stop_at]
    elif mood:                                              # in the open, with room to turn
        stop_at = open_water(rng, k, terrain, windows, MOODS[mood]["room"])
        if stop_at is None:
            return "nowhere to stop"
        mids = [stop_at]
        yield
    else:
        mids = in_sight(rng, k, terrain, windows, lo, hi, side, stretch(k["depth"], rng.integers(3)))
        yield
        crests = [f for f in terrain.features if f["kind"] == "crest" and windows.sees(f["pos"][None], -0.3)[0]]
        if crests and rng.random() < k.get("over_crest", 0):        # close by the shoals over the crest
            c = crests[0]["pos"]
            mids[rng.integers(len(mids))] = c + [rng.uniform(-0.4, 0.4), rng.uniform(0.7, 1.1), rng.choice([-1.4, 1.2])]
            mids.sort(key=lambda p: -side * p[0])
        mids = onward(start, mids, end)
    more = k["length"] + 1.0
    way = [start + off * more, start, *mids, end, end + on * more * 0.6]
    top = most - 0.3 * size_m - k["tube"][1]
    front = -(0.35 + 0.9 * size_m + k["tube"][0])
    clear, why = k["clear"] + k["tube"][1], "rock"
    chord = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1) ** 0.5)]
    p = CubicSpline(chord, way)(np.linspace(0, chord[-1], 400))
    yield
    apart = k["look"] / 9                                   # between points: the further it looks ahead, the wider it turns
    for drawn in (True, False):
        if not drawn:                                       # from one place to the next, each leg by itself
            legs = []
            for a, b in zip([way[0], *mids], [*mids, way[-1]]):
                leg = yield from search(terrain, a, b, clear, top, front)
                if leg is None:
                    return "rock"
                legs.append(leg[0][:-1])
            p = np.vstack(legs)
        p = spaced(p, apart)
        for n_ in range(60 if drawn else 40):               # off the rock, then smooth, again and again
            d, n = terrain.sample(p)
            p = p + (n * [0.6, 1.0, 0.6]) * np.clip(clear - d, 0, 0.12)[:, None]
            p[1:-1] = 0.25 * p[:-2] + 0.5 * p[1:-1] + 0.25 * p[2:]
            p[:, 1] = np.minimum(p[:, 1], top)
            p[:, 2] = np.minimum(p[:, 2], front)
            if n_ % PIECE == PIECE - 1:
                yield
        q = spaced(p, STEP)
        s = STEP * np.arange(len(q))
        ends = np.r_[q[: int((k["length"] + 0.5) / STEP)], q[-3:]]
        kept = float(terrain.distance(q).min())
        yield
        if kept < (0.75 if drawn else 0.55) * k["clear"]:
            why = "rock"
        elif windows.sees(ends, 0.3 * size_m).any():
            why = "it would come in in sight"
        elif not k["length"] and tightest(q) < 0.6 * size_m:
            why = "too tight a bend"
        else:
            stop = float(s[np.argmin(((q - stop_at) ** 2).sum(1))]) if stop_at is not None else None
            if stop is None or np.linalg.norm(q[int(stop / STEP)] - stop_at) < 0.8:
                return Route(q, stop, min(kept / k["clear"], 1.0))
            why = "nowhere to stop"
    return why


def spaced(p: np.ndarray, step: float) -> np.ndarray:
    """The same curve with a point every ``step`` metres."""
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    s = np.arange(0, run[-1], step)
    return np.stack([np.interp(s, run, p[:, a]) for a in range(3)], 1)


def stretch(depth: tuple, third: int) -> tuple[float, float]:
    """One visit's own distance: the near, the middle or the far third of its kind's range, so that some pass close by the glass,
    some half way and some well back."""
    near, far = depth
    return near + (far - near) * third / 3, near + (far - near) * (third + 1) / 3


def midwater(depth: float, lo: float, hi: float) -> tuple[float, float]:
    """How high they pass: the kind's own height over the reef; in the open water before it, nearer than three metres, half way
    between sand and surface, where a fish that comes close is seen life size and not over the top of the picture."""
    q = min(max((3.2 - depth) / 2.0, 0.0), 1.0)
    return lo + q * (min(lo, -0.25) - lo), hi + q * (min(hi, 0.75) - hi)


def in_sight(rng, k: dict, terrain, windows, lo: float, hi: float, side: float, depth: tuple) -> list[np.ndarray]:
    """One or two places to swim by, this far behind the glass, in the order in which somebody from ``side`` comes to them:
    in open water, in the picture, and in two windows if there are two."""
    panes, found = [windows.panes[n] for n in rng.permutation(len(windows.panes))], []
    for n in range(2):
        for _ in range(12):
            z = -rng.uniform(*depth, 1)
            p = before(rng, windows, z, [panes[n % len(panes)]])[0]
            p[1] = rng.uniform(*midwater(-z[0], lo, hi))
            free = terrain.distance(p[None])[0]
            if free > k["clear"] + k["tube"][1]:
                break
        found.append((free, p))
    if abs(found[0][1][0] - found[1][1][0]) < 2.5:          # nearly one behind the other: not from this to that
        return [max(found, key=lambda f: f[0])[1]]
    return sorted((p for _, p in found), key=lambda p: -side * p[0])


def onward(start, mids: list, end) -> list:
    """``mids`` without those that would have it turn back on its way: one at least."""
    while len(mids) > 1:
        legs = np.diff([start, *mids, end], axis=0)[:, [0, 2]]
        legs /= np.linalg.norm(legs, axis=1, keepdims=True) + 1e-9
        on = (legs[1:] * legs[:-1]).sum(1)
        if on.min() > 0.3:
            break
        mids = [m for n, m in enumerate(mids) if n != np.argmin(on)]
    return mids


def tightest(p: np.ndarray) -> float:
    """The radius of a route's sharpest bend, over half a metre of it."""
    t = p[5:] - p[:-5]
    t = t / np.linalg.norm(t, axis=1, keepdims=True)
    return 5 * STEP / max(float(np.arccos(np.clip((t[5:] * t[:-5]).sum(1), -1, 1)).max()), 1e-6)


def before(rng, windows, z: np.ndarray, panes=None) -> np.ndarray:
    """Points at these depths (n,), each somewhere in one of the windows, or of these ``panes``."""
    panes = panes or windows.panes
    which = rng.integers(len(panes), size=len(z))
    eye, corner, across, up = (np.array(q)[which] for q in zip(*panes))
    glass = corner + rng.uniform(0.15, 0.85, len(z))[:, None] * across + rng.uniform(0.2, 0.9, len(z))[:, None] * up
    return eye + (glass - eye) * ((eye[:, 2] - z) / (eye[:, 2] - glass[:, 2]))[:, None]


def open_water(rng, k: dict, terrain, windows, room: float) -> np.ndarray | None:
    """A place in the picture where a shoal can turn round and round, in plain sight and not far off."""
    m, near = 80, max(k["depth"][0], room + 1.6)
    p = before(rng, windows, -rng.uniform(near, near + 2.6, m))
    hi = min(k["height"][1], terrain.surface_y - 0.6 - k["tube"][1])
    p[:, 1] = np.clip(p[:, 1], min(0.4, hi - 0.4), hi)
    a = np.linspace(0, 2 * math.pi, 8, endpoint=False)
    ring = p[:, None] + room * np.c_[np.cos(a), 0 * a, np.sin(a)]
    ok = np.flatnonzero((terrain.distance(ring).min(1) > 0.3) & (terrain.distance(p) > 0.7) & windows.sees(p, -0.3))[:16]
    if not len(ok):
        return None
    seen = windows.shows(ring[ok].reshape(-1, 3), terrain).reshape(-1, 8).mean(1)
    enough = 0.6 if len(windows.sides) == 1 else 0.45       # the edge of the ring may run past the frame
    best = np.argmax(np.where(seen > enough, seen, 0) / (3 - p[ok, 2]))
    return p[ok[best]] if seen[best] > enough else None


class Pass:
    """One visit: the animals on a route, from placing them offstage to hiding them there."""

    def __init__(self, world, kind: str, slots: np.ndarray, route: Route, mood: str | None = None, count: int | None = None):
        rng, a = world.rng, world.animals
        self.kind, self.route, self.k = kind, route, KINDS[kind]
        lo, hi = self.k["size"]
        count = count or rng.integers(min(lo, len(slots)), min(hi, len(slots)) + 1)
        self.i = np.sort(rng.permutation(slots)[: count])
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
        self.due = world.t + self.stay + 1.5 * (route.length + self.k["length"]) / self.pace      # after this, stragglers just leave

    def going(self, w) -> bool:
        """Only the last few are left, on their way out: something else may begin."""
        return w.animals.active[self.i].sum() <= 0.1 * len(self.i)

    def leave(self, w, at: float) -> None:
        """From its stop, then, and not before."""
        self.leave_at = at
        self.due = max(self.due, at + 1.5 * (self.route.length - (self.route.stop or 0) + self.k["length"]) / self.pace)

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
            self.paused = True
            self.leave(w, w.t + self.stay)
        if self.paused and w.t > self.leave_at:
            self.paused = False
        to = {**self.home_dials, **{k: v for k, v in MOODS[self.mood].items() if k != "room"}} if self.paused else self.home_dials
        for key, v in to.items():
            self.dials[key] += (v - self.dials[key]) * 2 * w.dt / SLIDE_S

    # ------------------------------------------------------------------ under way
    def _decide(self, w, k) -> None:
        a, i, route, S = w.animals, self.i[k], self.route, w.school
        company.progress(i, k, self.s, route.p, route.t, STEP, route.length, a.pos, a.yaw, a.pitch, a.v,
                         (1.0 if w.t > self.due else 0.35) * self.pace * DECIDE, DECIDE)
        if self.paused:
            self.s[k] = np.minimum(self.s[k], route.stop + 0.2)
            if self.mood == "graze":                        # each that is there drops out to feed; from leave_at they gather and go
                there = self.s[k] > route.stop - 0.6
                for m in k[there]:
                    w.brain.graze_with(self.i[m], self.centre, self.leave_at + w.rng.gamma(2.0, 1.3))
                k = k[~there]
                if not len(k):
                    return
                i = self.i[k]
        p, yaw = a.pos[i], a.yaw[i]
        rate, pitch, pace = self._school(w, k, p, yaw) if self.social else self._alone(w, k, p, yaw)
        most = S.limit[i]
        e, turn, speed, up = S.flight(i, self.pace)
        if len(e):
            rate[e], pitch[e], pace[e] = 0.35 * rate[e] + turn, up, speed
            most = most.copy()
            most[e] *= 3
        company.steer(i, rate, pitch, most, a.pos, a.yaw, a.pitch, a.v, a.L, a.z_most, a.y_most, a.pitch_most, w.terrain.arrays, a.rate_goal, a.pitch_goal)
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
