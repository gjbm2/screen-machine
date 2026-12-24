"""Freckled hawkfish (Paracirrhites forsteri): a small hunter that sits on a coral head, watches, and hops to the next place.

Each has a patch of reef of its own, a metre and a half across, with its perches: real poses on the corals' own meshes, found once at the start
(perches.py). It is sitting nearly all the time. What it does, and why:
- it looks: the head turns to what swims by, or somewhere else, and stays there a while;
- it shifts: now and then it shuffles a centimetre or turns round on the spot; the surge rocks it a little and its fins brace;
- it moves on when it has had enough of the place: 8 perches in 10 minutes (Coker et al. 2017), nearer ones more often. It turns towards where it
  goes, kicks off, arches over what is between and comes down on its fins;
- a hunter that comes near sends it down among the corals, to a place with walls round it; it stays until that one has been gone for a while;
- in the dark it lies in such a place and does not move.
The windows are asked once, for which patch each is given. Every move is worked out whole before it begins and tried against the corals, so nothing goes
through them. Sources and guesses: aquarium/handover/small-animals.md.

These are rows of Animals marked ``flown``: this file moves them and writes their rows; nobody else's numbers change.
"""
from __future__ import annotations

import json
import logging
import math
from pathlib import Path

import numpy as np

from aquarium.service.world import company, perches as on

TOPS = Path(__file__).resolve().parents[2] / "scene" / "coral_tops.npz"
# shares of its time on each (Coker 2017: Pocilloporidae 35-47%, Acropora 17-23%); never on Millepora, soft corals, sand
LIKES = dict(pocillopora=1.0, bushy=0.7, staghorn=0.7, table=0.5, finger=0.35, massive=0.2, brain=0.15, encrusting=0.1, plate=0.1)
HEADS = ("pocillopora", "bushy", "staghorn", "finger")
NEAREST_M, FURTHEST_M = 1.1, 4.0        # of its head from the glass
APART_M = 1.0                           # one patch's middle from the next: they keep others of their kind off
PATCH_M, CELL = 0.75, 0.004             # half the patch; its grid
STAY_S, STAY_SPREAD = 50.0, 0.85        # lognormal: 72 s on average, so 8 moves in 10 minutes
SHIFT_S, LOOK_S = 42.0, 3.2             # GUESS: mean time between shuffles, and between looks
FEAR, SAFE = 1.0, 1.7                   # of its reaction distance (species.json, school.react): goes in; dares to come out
HIDE_S = 12.0, 45.0                     # GUESS: after the danger has gone
DT = 1.0 / 60
log = logging.getLogger("aquarium.world")


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def standing(o) -> np.ndarray:
    """The rotation of a coral of reef.json: Unreal's rotator, in the world's axes."""
    r, p, y = (math.radians(o["unreal"]["rotator_deg"][k]) for k in ("roll", "pitch", "yaw"))
    sr, cr, sp, cp, sy, cy = math.sin(r), math.cos(r), math.sin(p), math.cos(p), math.sin(y), math.cos(y)
    m = np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp], [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T
    c = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], float)
    return c.T @ m @ c


class Corals:
    """The corals that can be stood as heights, and the maps to do it with."""

    def __init__(self, scene_dir):
        try:
            objects = json.loads((Path(scene_dir) / "reef.json").read_text())["objects"]
            with np.load(TOPS) as z:
                self.maps, self.size, number = z["top"], z["size"], {str(n): k for k, n in enumerate(z["name"])}
        except (OSError, KeyError, TypeError, ValueError):
            objects, number = [], {}
        self.all = [o for o in objects if o.get("role") == "coral" and o.get("asset") in number and all(k in o for k in ("at", "up", "radius", "height"))
                    and {"rotator_deg", "scale"} <= o.get("unreal", {}).keys()]
        self.n = len(self.all)
        self.shape = np.array([number[o["asset"]] for o in self.all], int)
        self.kind = np.array([o["kind"] for o in self.all], dtype=object)
        self.at, self.up = (np.array([o[k] for o in self.all], float).reshape(-1, 3) for k in ("at", "up"))
        self.R, self.H = (np.array([o[k] for o in self.all], float) for k in ("radius", "height"))
        self.top = self.at + self.up * self.H[:, None]
        self.likes = np.array([LIKES.get(k, 0.0) for k in self.kind]) * (self.R > 0.07)          # not a knob smaller than itself


class Patch:
    """The top of the reef round one head: ``H`` metres high over (x0 + i cell, z0 + j cell), ``who`` the coral that is there or -1."""

    def __init__(self, corals: Corals, terrain, middle):
        n = int(2 * PATCH_M / CELL)
        self.x, self.z = float(middle[0] - PATCH_M), float(middle[2] - PATCH_M)
        self.H, self.who = np.full((n, n), on.NOTHING), np.full((n, n), -1, np.int64)
        reach = np.hypot(*(corals.at - middle)[:, [0, 2]].T) < PATCH_M + 1.5 * corals.R
        for k in np.flatnonzero(reach & (np.abs(corals.at[:, 1] - middle[1]) < 1.6)):
            m = corals.shape[k]
            on.plant(self.H, self.who, self.x, self.z, CELL, corals.maps[m], float(corals.size[m, 0]), float(corals.size[m, 1]),
                     standing(corals.all[k]), corals.at[k], float(corals.all[k]["unreal"]["scale"]), k)
        # the rock between them, from the distances. Those hold every coral as a ball that may stand over its real top: there the mesh is right
        g = 0.05
        m = int(math.ceil(2 * PATCH_M / g)) + 1
        up = np.arange(middle[1] - 1.2, middle[1] + 1.0, g)
        p = np.stack(np.meshgrid(self.x + g * np.arange(m), up, self.z + g * np.arange(m), indexing="ij"), -1)
        d = terrain.distance(p)
        inside = d < 0
        last = np.where(inside.any(1), len(up) - 1 - inside[:, ::-1].argmax(1), 0)
        a, b = np.meshgrid(np.arange(m), np.arange(m), indexing="ij")
        here, over = d[a, last, b], d[a, np.minimum(last + 1, len(up) - 1), b]
        rock = up[last] + g * np.clip(-here / (over - here + 1e-9), 0, 1)
        rock[~inside.any(1)] = on.NOTHING
        k = np.minimum(((np.arange(n) + 0.5) * CELL / g).astype(int), m - 2)
        rock = np.maximum(np.maximum(rock[k][:, k], rock[k + 1][:, k]), np.maximum(rock[k][:, k + 1], rock[k + 1][:, k + 1]))
        ball = np.where(self.who >= 0, 0.6 * corals.R[self.who], 0.0)
        self.H = np.where(rock > self.H + ball, rock, self.H)
        self.who = np.where(self.H == rock, -1, self.who)

    @property
    def grid(self):
        return self.H, self.x, self.z, CELL

    def seats(self, place, yaws, L) -> np.ndarray:
        out = np.empty((len(place) * len(yaws), 10))
        on.seats(self.H, self.who, self.x, self.z, CELL, np.ascontiguousarray(place, float), np.asarray(yaws, float), L, on.UNDER, out)
        return out

    def spare(self, way, L) -> np.ndarray:
        out = np.empty(len(way))
        on.spare(*self.grid, np.ascontiguousarray(way, float), L, on.UNDER, out)
        return out

    def hidden(self, eye, p) -> np.ndarray:
        out = np.empty(len(p), bool)
        on.hidden(*self.grid, np.asarray(eye, float), np.ascontiguousarray(p, float), out)
        return out

    def shown(self, eye, likes) -> float:
        """How much of the coral that it could sit on is seen from there."""
        i, j = np.nonzero(np.append(likes, 0.0)[self.who[::12, ::12]] > 0.3)
        p = np.stack([self.x + (12 * i + 0.5) * CELL, self.H[12 * i, 12 * j] + 0.03, self.z + (12 * j + 0.5) * CELL], 1)
        return float((~self.hidden(eye, p)).mean()) if len(p) else 0.0


X, Y, Z, YAW, PITCH, ROLL, HELD, HOLLOW, OVER, CORAL = range(10)


class Home:
    """One fish's patch: its perches, each with the other ways of sitting there, and the places it hides in."""

    def __init__(self, corals: Corals, patch: "Patch", middle, L: float, rng, lived_in):
        self.middle, self.patch, self.L = np.asarray(middle, float), patch, L
        self.perch, self.nook, self.ways = [], [], []
        p, likes = self.patch, np.append(corals.likes, 0.0)
        self.likes = likes
        m = int(2 * (PATCH_M - 0.12) / 0.032)
        g = -PATCH_M + 0.12 + 0.032 * np.arange(m)
        place = np.stack(np.meshgrid(middle[0] + g, middle[2] + g, indexing="ij"), -1).reshape(-1, 2)
        i, j = ((place[:, c] - o) / CELL for c, o in ((0, p.x), (1, p.z)))
        place = place[likes[p.who[i.astype(int), j.astype(int)]] > 0]
        if not len(place):
            return
        s = p.seats(place, np.arange(8) * math.pi / 4 + rng.uniform(0, 0.7), L)
        ok = (np.abs(s[:, PITCH]) < 0.62) & (s[:, CORAL] >= 0) & (s[:, Z] < -0.6 - L) & (np.abs(s[:, Y] - middle[1]) < 0.4)
        ok[ok] = ~lived_in(s[ok, :3], 0.6 * L)
        s = s[ok]
        worth = likes[s[:, CORAL].astype(int)] * s[:, HELD] * np.clip(0.4 + 8 * s[:, OVER], 0.05, 1.6) * (1.15 - np.abs(s[:, PITCH])) * rng.uniform(0.8, 1.2, len(s))
        for k in np.argsort(-worth):
            if worth[k] < 0.10 or len(self.perch) == 14:
                break
            if s[k, HELD] > 0.45 and s[k, OVER] > 0.0 and all(np.hypot(*(s[k, [X, Z]] - q[0, [X, Z]])) > 0.75 * L for q in self.perch):
                sits = self._round(s[k], L, 0.4)
                if len(sits) >= 3:
                    self.perch.append(sits)
        self.perch = [q for q in self.perch if self._ways(q[0], rng)]
        deep = s[:, HOLLOW] - 0.5 * np.maximum(s[:, OVER], 0) + 0.004 * rng.normal(size=len(s))
        for k in np.argsort(-deep):
            if s[k, HOLLOW] < 0.022 or len(self.nook) == 8:
                break
            if s[k, HELD] > 0.10 and all(np.hypot(*(s[k, [X, Z]] - q[0, [X, Z]])) > 0.6 * L for q in self.nook) and self._ways(s[k], rng):
                self.nook.append(s[k:k + 1])

    def _ways(self, hole, rng) -> bool:
        """Whether it can get to that place and away from it again, from and to the perches nearest to it: not under something."""
        near = sorted((q[0] for q in self.perch if np.linalg.norm(q[0, :3] - hole[:3]) > 0.02), key=lambda q: np.linalg.norm(q[:3] - hole[:3]))[:4]
        return all(any(self.hop(*(q, hole)[::d], rng) is not None for q in near) for d in (1, -1))

    def _round(self, seat, L, held) -> np.ndarray:
        """The seat first, then others within a centimetre or two of it, whichever way they face."""
        q = np.array([-0.011, 0.0, 0.011])
        place = seat[[X, Z]] + np.stack(np.meshgrid(q, q, indexing="ij"), -1).reshape(-1, 2)
        s = self.patch.seats(place, seat[YAW] + np.arange(18) * math.pi / 9, L)
        ok = (s[:, HELD] > held) & (np.abs(s[:, PITCH]) < 0.62) & (np.abs(s[:, Y] - seat[Y]) < 0.25 * L) & (self.likes[s[:, CORAL].astype(int)] > 0)
        return np.vstack([seat[None], s[ok]])

    # ------------------------------------------------------------------ moves: rows of x y z yaw pitch roll v fold amp k0 k1 k2, one a tick
    def _lifted(self, way, margin, most) -> bool:
        """Raise a way where the body would touch what is under it. False: that would take more than ``most``."""
        n, w = len(way), max(5, len(way) // 6) | 1
        for _ in range(3):
            need = np.maximum(margin - self.patch.spare(way[:, :6], self.L), 0.0)
            need[[0, -1]] = 0
            if need.max() < 0.0007:
                return True
            if need.max() > most:
                return False
            q = np.lib.stride_tricks.sliding_window_view(np.pad(need, w - 1), w).max(1)            # the highest near by, then smooth: never under need
            up = np.convolve(q, np.hanning(w + 2)[1:-1] / np.hanning(w + 2).sum(), "valid")
            way[:, Y] += up * smooth(np.arange(n) / 4) * smooth((n - 1 - np.arange(n)) / 4)
        return bool((self.patch.spare(way[:, :6], self.L) > margin - 0.0035).all())

    def shift(self, a, b, rng) -> np.ndarray | None:
        """From one way of sitting to another on the spot."""
        turn = wrap(b[YAW] - a[YAW])
        T = 0.30 + 0.32 * abs(turn) + 10 * math.hypot(b[X] - a[X], b[Z] - a[Z]) + rng.uniform(0, 0.2)
        n = int(T / DT) + 2
        q = smooth(np.linspace(0, 1, n))[:, None]
        way = np.zeros((n, 12))
        way[:, :6] = a[:6] + (b[:6] - a[:6] + [0, 0, 0, turn - (b[YAW] - a[YAW]), 0, 0]) * q
        bump = np.sin(np.pi * np.linspace(0, 1, n)) ** 2
        way[:, Y] += 0.0015 * bump
        way[:, 7] = 0.38 * bump ** 0.5 * np.sin(np.arange(n) * DT * 2 * math.pi * 3.4 + 0.6) * (1 if turn >= 0 else -1)
        way[:, 8] = 0.22 * bump
        way[:, 9:] = np.clip(1.4 * turn, -1.5, 1.5) * (bump * np.array([[1.0], [0.6], [0.4]])).T
        return way if self._lifted(way, 0.0008 * bump, 0.02) else None

    def hop(self, a, b, rng, hurry=False) -> np.ndarray | None:
        """A kick, an arc over what is between, and down on to the fins. ``a`` and ``b``: rows of seats."""
        L, p, q = self.L, a[:3], b[:3]
        D = float(np.linalg.norm(q - p))
        # it leaves and arrives the way it faces, within reason: the rest of the turn is made hovering, as it lifts off and before it is down
        chord = math.atan2(q[0] - p[0], p[2] - q[2])
        off, end = wrap(a[YAW] - chord), wrap(b[YAW] - chord)
        out, into = (chord + math.copysign(min(abs(k), 0.8), k) for k in (off, end))
        fa, fb = (np.array([math.sin(k), 0, -math.cos(k)]) for k in (out, into))
        quick = 0.55 if hurry else 1.0
        pivot = quick * (0.13 + 0.16 * max(abs(off) - 0.8, 0.0))
        settle = quick * (0.34 + 0.16 * max(abs(end) - 0.8, 0.0))
        rise = rng.uniform(0.35, 0.7) if not hurry else 0.25
        c1 = p + (fa + [0, rise, 0]) * max(0.34 * D, 0.35 * L)
        c2 = q - (fb - [0, rng.uniform(0.30, 0.55), 0]) * max(0.34 * D, 0.45 * L)
        u = np.linspace(0, 1, 160)[:, None]
        line = (1 - u) ** 3 * p + 3 * (1 - u) ** 2 * u * c1 + 3 * (1 - u) * u * u * c2 + u ** 3 * q
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        top = min(1.1, 5.0 * L + 1.0 * run[-1]) * (2.0 if hurry else rng.uniform(0.85, 1.15))
        # speed: up within a fifth of the time, a glide, and braked to nothing
        t = np.linspace(0, 1, 400)
        g = smooth(t / 0.20) * (1 - smooth((t - 0.30) / 0.70)) ** 0.85
        g = np.r_[0, np.cumsum((g[1:] + g[:-1]) / 2)]
        step = np.gradient(line, axis=0)
        yaw = np.unwrap(np.arctan2(step[:, 0], -step[:, 2]))
        yaw += a[YAW] - off + wrap(yaw[0] - chord) - yaw[0]
        T = max(run[-1] / top / (g[-1] / 399), 0.30 * quick, pivot + 0.6 * settle)
        far = np.interp(np.linspace(0, 1, 48), t, g / g[-1]) * run[-1]           # a tight bend is taken more slowly
        tight = float(np.abs(np.diff(np.interp(far, run, yaw))).max()) * 47 / T / 9.0 * quick
        T *= min(max(tight, 1.0), 1.8)
        n = int(T / DT) + 2
        tau = np.linspace(0, 1, n)
        far = np.interp(tau, t, g / g[-1]) * run[-1]
        way = np.zeros((n, 12))
        way[:, :3] = np.stack([np.interp(far, run, line[:, c]) for c in range(3)], 1)
        pitch = np.clip(np.arctan2(step[:, 1], np.hypot(step[:, 0], step[:, 2])), -0.6, 0.75)
        yaw, pitch = np.interp(far, run, yaw), np.interp(far, run, pitch)
        go, land = smooth(np.arange(n) * DT / pivot), smooth((np.arange(n) * DT - (T - settle)) / settle)
        last = yaw[-1] + wrap(b[YAW] - yaw[-1])
        way[:, 3] = a[YAW] * (1 - go) + yaw * go * (1 - land) + last * go * land
        flare = 0.30 * np.sin(np.pi * np.clip((tau - 0.60) / 0.40, 0, 1)) ** 2           # nose up as it brakes
        way[:, 4] = a[PITCH] * (1 - go) + (0.8 * pitch + flare) * go * (1 - land) + b[PITCH] * go * land
        v = np.gradient(far, DT)
        rate = np.gradient(way[:, 3], DT)
        if np.abs(rate).max() > (30.0 if hurry else 22.0):
            return None
        way[:, 5] = a[ROLL] * (1 - go) + np.clip(0.05 * rate, -0.35, 0.35) * go * (1 - land) + b[ROLL] * go * land
        w = 5
        for c in (3, 4, 5):                                 # no corner where the pieces meet
            q5 = np.convolve(np.pad(way[:, c], w // 2, "edge"), np.ones(w) / w, "valid")
            q5[0], q5[-1] = way[0, c], way[-1, c]
            way[:, c] = q5
        way[-1, 3:6] = last, b[PITCH], b[ROLL]
        way[:, 6] = v
        # the fins lie back for the kick, are thrown forward to brake, and are down when it lands
        way[:, 7] = 0.85 * go * (1 - smooth((tau - 0.38) / 0.22)) - 0.75 * smooth((tau - 0.45) / 0.2) * (1 - smooth((tau - 0.78) / 0.22))
        way[:, 8] = smooth(tau / 0.06) * (1 - 0.75 * smooth((tau - 0.35) / 0.3)) * (1 - smooth((tau - 0.75) / 0.2))
        way[:, 9:] = np.clip(0.55 * rate * L / np.maximum(v, 1.5 * L), -2.6, 2.6)[:, None] * [0.7, 1.0, 0.8]
        clear = 0.012 * np.minimum(smooth(tau / 0.2), smooth((1 - tau) / 0.25))
        if not self._lifted(way, clear, 0.16):
            return None
        # over something steep it has further to go than the line said, and takes longer
        fast, jerk = (0.036, 0.010) if hurry else (0.022, 0.005)
        step = np.linalg.norm(np.diff(way[:, :3], axis=0), axis=1)
        if step.max() > fast or np.abs(np.diff(np.r_[0, step, 0])).max() > jerk:
            slow = np.maximum(step / fast, np.sqrt(np.abs(np.diff(np.r_[0, step])) / jerk))
            slow = np.lib.stride_tricks.sliding_window_view(np.pad(np.maximum(slow, 1.0), 8, "edge"), 9).max(1)
            slow = np.convolve(slow, np.hanning(11)[1:-1] / np.hanning(11).sum(), "valid")
            t = np.r_[0, np.cumsum(slow)]
            t = np.interp(np.arange(int(t[-1]) + 1) * t[-1] / int(t[-1]), t, np.arange(n))
            way = np.stack([np.interp(t, np.arange(n), c) for c in way.T], 1)
            way[:, 6] = np.r_[0, np.linalg.norm(way[2:, :3] - way[:-2, :3], axis=1), 0] / (2 * DT)
            step = np.linalg.norm(np.diff(way[:, :3], axis=0), axis=1)
        return way if step.max() < 1.3 * fast and np.abs(np.diff(np.r_[0, step, 0])).max() < 2.0 * jerk else None


class Fish:
    """One of them, and what is on its mind."""

    def __init__(self, own, i: int, home: Home, rng):
        self.own, self.i, self.home, self.rng = own, i, home, rng
        self.L, self.middle = home.L, home.middle
        self.at = int(rng.integers(len(home.perch)))
        self.seat = home.perch[self.at][0]
        self.way, self.n, self.next, self.after = None, 0, None, 0.0
        self.temper = float(np.clip(rng.lognormal(0, 0.2), 0.7, 1.4))
        self.move_at, self.shift_at, self.look_at = rng.uniform(0, 70), rng.exponential(SHIFT_S), rng.uniform(0, 3)
        self.tries: list = []                               # (a way of sitting, whose place it is; -1 a hole): still to be worked out
        self.scared = self.wants_in = self.dash = False
        self.hid, self.safe_at, self.night_at = False, 0.0, rng.uniform(0.45, 0.62)
        self.abed, self.turn_in = False, None
        self.to = 0.0
        self.moves = 0

    def about_to_go(self) -> bool:
        return self.way is None and not self.hid and (self.next is not None or self.tries or self.move_at - self.own.w.t < 0.4)

    # ------------------------------------------------------------------ choosing
    def stay(self) -> float:
        return float(np.clip(STAY_S * self.temper * self.rng.lognormal(0, STAY_SPREAD), 5, 400))

    def begin(self, way) -> None:
        self.way, self.n = way, 0

    def _towards(self, seat) -> bool:
        """Round on the spot until it more or less faces the place it means to go to. True: it does already, or cannot."""
        want = math.atan2(seat[X] - self.seat[X], self.seat[Z] - seat[Z])
        off = abs(wrap(want - self.seat[YAW]))
        if off < 0.8 or self.hid:
            return True
        ways = self.home.perch[self.at]
        k = np.flatnonzero(np.abs(wrap(ways[:, YAW] - want)) < 0.6)
        for m in self.rng.permutation(k)[:4]:
            if self.shuffle(ways[m]):
                return False
        return True

    def shuffle(self, to) -> bool:
        way = self.home.shift(self.seat, to, self.rng)
        if way is None:
            return False
        self.seat = to
        self.begin(way)
        return True

    def _free(self, way) -> bool:
        """Nobody in the way just now."""
        a = self.own.w.animals
        k = np.flatnonzero(a.active & (np.abs(a.pos[:, 0] - self.middle[0]) < 1.1) & (np.abs(a.pos[:, 2] - self.middle[2]) < 1.1))
        k = k[k != self.i]
        if not len(k):
            return True
        d = np.linalg.norm(way[::4, None, :3] - a.pos[k], axis=2).min(0)
        return bool((d > 0.30 * (self.L + np.minimum(a.L[k], 0.3))).all())

    def seek(self, sits, number: int, most=5) -> None:
        """Try for a place to sit, in the ways of sitting there that its arrival suits: ``attempt`` takes them one by one."""
        come = math.atan2(sits[0, X] - self.seat[X], self.seat[Z] - sits[0, Z])
        off = np.abs(wrap(sits[:, YAW] - come)) + self.rng.normal(0, 0.35, len(sits))
        self.tries += [(sits[m], number) for m in np.argsort(off)[:most]]

    def attempt(self) -> None:
        """Work the next one out. If it can be done, it goes; if none can, it stays."""
        t, rng = self.own.w.t, self.rng
        to, number = self.tries.pop(0)
        way = self.home.hop(self.seat, to, rng, self.scared)
        if way is not None and not self.scared and not self._free(way):         # somebody is in the way: it waits for them to pass
            self.tries, way = [], None
        if way is not None:
            self.seat, self.at, self.tries, self.hid, self.dash = to, number, [], number < 0, self.scared
            self.begin(way)
            self.moves += number >= 0
            self.move_at = t + self.stay()
        elif not self.tries:
            if self.wants_in:                               # no way into any hole: it stays where it is, flat and still
                self.hid = True
            self.move_at, self.safe_at = t + rng.uniform(2, 8), max(self.safe_at, t + 3.0)
        if not self.tries:
            self.wants_in = self.scared = False

    def go(self) -> None:
        """Another perch: a near one as a rule."""
        w = self.own.w
        if self.next is None:
            k = np.array([m for m in range(len(self.home.perch)) if m != self.at])
            at = np.array([self.home.perch[m][0] for m in k])
            far = np.linalg.norm(at[:, :3] - self.seat[:3], axis=1)
            likes = np.array([self.own.corals.likes[int(c)] for c in at[:, CORAL]])
            p = np.exp(-far / 0.20) * likes
            self.next = int(self.rng.choice(k, p=p / p.sum()))
            if not self._towards(self.home.perch[self.next][0]):
                self.after = w.t + len(self.way) * DT + self.rng.uniform(0.25, 1.6)
                return
        self.seek(self.home.perch[self.next], self.next)
        self.next = None

    def hide(self, hurry=True) -> None:
        """The nearest good hole, not towards what comes."""
        away = self.own.w.school.away[self.i] if hurry else np.zeros(3)
        self.next, self.to, self.tries, self.scared, self.wants_in = None, 0.0, [], hurry, True
        if self.home.nook:
            at = np.array([q[0] for q in self.home.nook])
            off = at[:, :3] - self.seat[:3]
            far = np.linalg.norm(off, axis=1)
            for m in np.argsort(far - 3.0 * at[:, HOLLOW] - 0.5 * (off @ away))[:5]:
                if far[m] > 0.02:
                    self.seek(self.home.nook[m], -1)
            self.tries += self.tries[:2] if hurry else []   # the way there is drawn anew each time
        if self.tries:
            self.attempt()
        else:
            self.hid, self.scared, self.wants_in = True, False, False

    # ------------------------------------------------------------------ every tick
    def think(self) -> None:
        """It sits: is there anything to do?"""
        own, rng = self.own, self.rng
        t, close = own.w.t, own.close[self.i]
        dark = own.w.night.level
        if self.turn_in is None and (dark > self.night_at if not self.abed else dark < self.night_at - 0.03):
            self.turn_in = t + rng.uniform(0, 60)
        if close < FEAR and not self.hid and not self.wants_in:
            return self.hide()
        if self.tries:
            return self.attempt()
        if self.turn_in is not None and t > self.turn_in:
            self.turn_in, self.abed = None, not self.abed
            if self.abed and not self.hid:
                return self.hide(hurry=False)
            self.safe_at = t + rng.uniform(5, 40)
        if self.hid:
            if close < SAFE:
                self.safe_at = t + rng.uniform(*HIDE_S)
            elif t > self.safe_at and not self.abed:
                if self.at >= 0:
                    self.hid = False
                    self.move_at = t + self.stay()
                    return
                order = np.argsort([np.linalg.norm(q[0, :3] - self.seat[:3]) * rng.uniform(0.7, 1.4) for q in self.home.perch])
                for m in order[:4]:
                    self.seek(self.home.perch[m], int(m), 2)
            return
        if self.next is not None:
            return self.go() if t > self.after else None
        if t > self.move_at:
            return self.go()
        if t > self.shift_at:
            self.shift_at = t + 3 + rng.exponential(SHIFT_S)
            ways = self.home.perch[self.at]
            k = np.flatnonzero(np.abs(wrap(ways[:, YAW] - self.seat[YAW])) < (0.45 if rng.random() < 0.75 else 1.6))
            if len(k):
                self.shuffle(ways[rng.choice(k)])
            return
        if t > self.look_at:
            self.look_at = t + 0.5 + rng.exponential(LOOK_S) * (0.5 if close < 3 else 1.0)
            self.to = self._something()

    def _something(self) -> float:
        """How far to turn the head: towards somebody that swims by, or nowhere in particular."""
        a, rng = self.own.w.animals, self.rng
        if rng.random() < 0.6:
            off = a.pos[a.active] - self.seat[:3]
            d = np.abs(off).max(1)
            k = np.flatnonzero((d < 0.8) & (d > 0.03))
            if len(k):
                k = off[k[rng.integers(len(k))]]
                bear = wrap(math.atan2(k[0], -k[2]) - self.seat[YAW])
                if abs(bear) < 1.9:                         # the eyes do the rest, as ours do
                    return float(np.clip(0.35 * bear, -0.24, 0.24))
        return float(np.clip(rng.normal(0, 0.10), -0.22, 0.22)) if rng.random() < 0.65 else 0.0

    def tick(self, mind, row) -> None:
        """Where it should be now, into ``row`` (perches.pose draws it from there), and what it is about, into ``mind``."""
        if self.way is not None:
            row[:] = self.way[self.n]
            self.n += 1
            self.to = 0.0
            mind[on.STILL], mind[on.TO], mind[on.HID], mind[on.ABED] = 0.0, 0.0, self.hid, self.abed
            if self.n == len(self.way):
                self.way = None
                self.look_at = self.own.w.t + self.rng.uniform(0.3, 1.2)
                if self.at >= 0 and row[6] == 0 and self.rng.random() < 0.5:             # it makes itself comfortable
                    self.shift_at = min(self.shift_at, self.own.w.t + self.rng.uniform(0.6, 3.0))
        elif not mind[on.STILL]:
            row[:6], row[6:], mind[on.STILL] = self.seat[:6], 0.0, 1.0
        elif (self.own.w.tick + self.i) % 4 == 0:
            self.think()
            mind[on.TO], mind[on.HID], mind[on.ABED] = self.to, self.hid, self.abed


class Hawkfish:
    def __init__(self, w, scene_dir, seed: int):
        self.w, self.fish = w, []
        self.i = w.cast.slots("hawkfish") if "hawkfish" in w.cast.by_name else np.zeros(0, int)
        self.close = w.school.close
        self.corals = c = Corals(scene_dir) if len(self.i) else None
        if c is None or not c.n:
            self.i = self.i[:0]
            return
        rng = np.random.default_rng([seed, 18])             # its own: nobody else's hour changes with it
        a = w.animals
        for i, home in zip(self.i, self._homes(c, rng)):
            f = Fish(self, int(i), home, np.random.default_rng([seed, 18, int(i)]))
            if w.night.level > f.night_at and home.nook:
                f.seat, f.at, f.hid, f.abed = home.nook[0][0], -1, True, True
            self.fish.append(f)
            a.place(f.i, f.seat[:3], f.seat[YAW])
            a.steered[f.i] = a.flown[f.i] = True            # hands off, everybody else
        self.i = np.array([f.i for f in self.fish], int)
        self.rows, self.mind = np.zeros((len(self.i), 12)), np.zeros((len(self.i), 9))
        for f, m in zip(self.fish, self.mind):
            m[on.BEAT], m[on.BREATH], m[on.LONG] = f.rng.random(), f.rng.random() * 6, f.L
        if len(self.i):
            self.step()
            w.animals.teleported[self.i] = True

    def _homes(self, c: Corals, rng) -> list[Home]:
        """A patch each, round a head that a window really shows, the windows taking turns; not where a cloud of damsels lives."""
        w, L = self.w, self.w.animals.L[self.i]
        z = -c.top[:, 2]
        k = np.flatnonzero(np.isin(c.kind, HEADS) & (c.R > 0.11) & (c.up[:, 1] > 0.75) & (z > NEAREST_M) & (z < FURTHEST_M))
        k = k[w.windows.shows(c.top[k] + [0, 0.06, 0], w.terrain)] if len(k) else k
        taken = [w.features.c.top[u].mean(0) for u in w.features.used] if len(k) else []
        k = np.array([m for m in k if all(np.linalg.norm(c.top[m] - q) > 0.5 for q in taken)], int)
        if not len(k):
            return []
        eyes = np.array([e for e, _ in w.windows.sides])
        inside = np.array([((c.top[k] - e) @ planes.T).min(1) for e, planes in w.windows.sides])
        side = inside.argmax(0)
        far = np.linalg.norm(c.top[k] - eyes[side], axis=1)
        worth = np.minimum(inside.max(0), 0.35) * c.likes[k] / far ** 1.5 * rng.uniform(0.85, 1.15, len(k))
        homes, given, tried = [], np.zeros(len(eyes)), 0
        while len(homes) < len(self.i) and len(k) and tried < 14:
            m = np.lexsort((-worth, given[side]))[0]
            tried += 1
            h, seen, patch = None, 0.0, Patch(c, w.terrain, c.top[k[m]])
            if patch.shown(eyes[side[m]], c.likes) > 0.35:                     # not down behind something
                h = Home(c, patch, c.top[k[m]], float(L[len(homes)]), rng, w.features._lived_in)
            if h and len(h.perch) >= 4:
                at = np.array([q[0] for q in h.perch])
                p = at[:, :3] + [0, 0.03, 0]
                seen = float((w.windows.sees(p, 0.0) & ~h.patch.hidden(eyes[side[m]], p)).mean())
            if seen >= 0.5:
                homes.append(h)
                given[side[m]] += 1
                keep = np.linalg.norm(c.top[k] - c.top[k[m]], axis=1) > APART_M
            else:
                keep = np.arange(len(k)) != m
            log.debug("hawkfish: %s at %s: %s perches, %s holes, %.0f%% seen", c.kind[k[m]], c.top[k[m]].round(2), h and len(h.perch), h and len(h.nook), 100 * seen)
            k, side, worth = k[keep], side[keep], worth[keep]
        return homes

    def step(self) -> None:
        """After the others have moved."""
        if not len(self.i):
            return
        w, a, i = self.w, self.w.animals, self.i
        if w.tick % 6 == 0:
            q = w.school
            h = np.flatnonzero(a.active & (q.menace > 0))
            if len(h):
                company.look_out(i, h, a.pos, a.yaw, a.pitch, a.L, q.react, q.menace, q.mild, 3.0, a.alarm, q.hunter, q.close, q.gap, q.away, np.empty(len(i), bool))
            else:
                q.close[i] = np.inf
        for f, m, row in zip(self.fish, self.mind, self.rows):
            f.tick(m, row)
            a.asleep[f.i], a.dart[f.i] = f.abed and f.way is None, f.dash and f.way is not None
        q = w.water
        on.pose(self.mind, self.rows, i, DT, q.height, q.w, q.k, q.dir[0], q.dir[1], q.angle, a.pos, a.base, a.yaw, a.pitch, a.roll, a.v,
                a.phase, a.amp, a.pect, a.pamp, a.bends.K, a.bend, a.f_high)
        on.part_round(i, a.active, a.flown, a.pos, a.base, a.yaw, a.L, DT, 0.22)
