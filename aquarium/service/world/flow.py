"""Moving water for any scene, as one velocity at a point: swell trains with depth, a tide, a steady drift, slow eddies, a pump's gusts.
Each is an empty list where a scene has none. The page for users: aquarium/handover/platform/flow.md.

    water = Flow(scene["water"], seed)              # or Flow([tank["water"] for tank in tanks], seed): one water a tank
    swim.step(dt, water.at_time(t), push)           # swim.py's `water`
    ux, uy, uz = flow.at(x, y, z, t, k, F)          # inside a compiled loop; F = water.F

From kelp_body._water and home_reef_core._free, and equal to both with their numbers (aquarium/service/tests/test_flow.py).

Frames: the world's (metres; x right, y up, the scene at z < 0). Whatever only one scene has (slack water behind an anemone's crown) it lays over the
answer itself: ``ux * f``. Swell is a sum of small waves over a flat bed (linear theory), so the water under a wave goes round in ovals that flatten
toward the bed. Eddies are waves of velocity across their own direction, so that water never piles up anywhere.
"""
from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np
from numba import njit

LOOP_S = 3000.0                 # the plug-in's water clock starts again after this (SMParams.cpp, SetWater)
NEVER = -1e9


class F(NamedTuple):
    """The numbers of every tank's water (first index: the tank), as the compiled functions take them. Arrays: write into them and it is felt."""
    origin: np.ndarray          # (T, 3) where the tank's own frame lies in the world
    bed: np.ndarray             # (T,) height of the bed and of the calm surface, in the tank's frame
    top: np.ndarray
    swell: np.ndarray           # (T, trains, 5) half travel at the surface m, angular frequency, kx, kz, phase
    tide: np.ndarray            # (T, 3) m/s at the surface: weaker toward the bed
    low: np.ndarray             # (T,) the share of it left at the bed
    drift: np.ndarray           # (T, 3) m/s, the same everywhere
    eddy: np.ndarray            # (T, eddies, 8) kx ky kz, velocity x y z, turning rate (+ w t), phase
    jet: np.ndarray             # (T, 5) m/s at full blow, seconds to rise, to blow, to fall; the front's speed m/s
    jet_at: np.ndarray          # (T, 3) where the front stands at the moment a gust begins, tank's frame
    shiver: np.ndarray          # (T, 3, 8) small quick eddies inside the jet, as `eddy`; metres a second at full blow of 1
    gust: np.ndarray            # (T, held, 7) when it began, its direction, and the front's (how much later per metre, times its speed)


# ------------------------------------------------------------------------------------------------------------------ compiled

def _fast(**more):
    return njit(cache=True, error_model="numpy", **more)


@_fast()
def _waves(x, z, hy, t, k, F):
    """The swell alone, hy above the bed: velocity, acceleration, and how far it has carried the water from its place of rest."""
    vx = vy = vz = ax = ay = az = dx = dy = dz = 0.0
    H = F.top[k] - F.bed[k]
    for i in range(F.swell.shape[1]):
        a, om, kx, kz = F.swell[k, i, 0], F.swell[k, i, 1], F.swell[k, i, 2], F.swell[k, i, 3]
        if a == 0.0:
            continue
        q = math.sqrt(kx * kx + kz * kz)
        th = kx * x + kz * z - om * t + F.swell[k, i, 4]
        c, s, deep = math.cos(th), math.sin(th), math.cosh(q * H)
        ch, sh = a * math.cosh(q * hy) / deep, a * math.sinh(q * hy) / deep
        ex, ez = kx / q, kz / q
        vx += om * ch * c * ex
        vz += om * ch * c * ez
        vy += om * sh * s
        ax += om * om * ch * s * ex
        az += om * om * ch * s * ez
        ay -= om * om * sh * c
        dx -= ch * s * ex
        dz -= ch * s * ez
        dy += sh * c
    return vx, vy, vz, ax, ay, az, dx, dy, dz


@_fast()
def _blow(x, y, z, t, k, g, F):
    """How hard gust g of tank k blows at a place now, 0..1, and how fast that is changing (a second)."""
    up, held, down, front = F.jet[k, 1], F.jet[k, 2], F.jet[k, 3], F.jet[k, 4]
    late = (x - F.jet_at[k, 0]) * F.gust[k, g, 4] + (y - F.jet_at[k, 1]) * F.gust[k, g, 5] + (z - F.jet_at[k, 2]) * F.gust[k, g, 6]
    age = t - F.gust[k, g, 0] - late / front
    if age <= 0.0 or age >= up + held + down:
        return 0.0, 0.0
    if age < up:
        return age / up, 1 / up
    if age < up + held:
        return 1.0, 0.0
    return 1 - (age - up - held) / down, -1 / down


@_fast()
def _sum(x, y, z, t, k, waves):
    """Eddies (or a jet's shiver) at a place: velocity, and how fast it changes."""
    vx = vy = vz = ax = ay = az = 0.0
    for i in range(waves.shape[1]):
        th = x * waves[k, i, 0] + y * waves[k, i, 1] + z * waves[k, i, 2] + waves[k, i, 6] * t + waves[k, i, 7]
        s, c = math.sin(th), math.cos(th) * waves[k, i, 6]
        vx += s * waves[k, i, 3]
        vy += s * waves[k, i, 4]
        vz += s * waves[k, i, 5]
        ax += c * waves[k, i, 3]
        ay += c * waves[k, i, 4]
        az += c * waves[k, i, 5]
    return vx, vy, vz, ax, ay, az


@_fast()
def _slow(x, y, z, hy, t, k, F):
    """All but the swell: what carries things away for good."""
    vx, vy, vz, ax, ay, az = _sum(x, y, z, t, k, F.eddy)
    f = F.low[k] + (1 - F.low[k]) * hy / (F.top[k] - F.bed[k])
    vx += F.drift[k, 0] + F.tide[k, 0] * f
    vy += F.drift[k, 1] + F.tide[k, 1] * f
    vz += F.drift[k, 2] + F.tide[k, 2] * f
    if F.jet[k, 0] > 0:
        for g in range(F.gust.shape[1]):
            if F.gust[k, g, 0] == NEVER:
                continue
            e, de = _blow(x, y, z, t, k, g, F)
            if e <= 0:
                continue
            m, dm = F.jet[k, 0] * e, F.jet[k, 0] * de
            hx, hy_, hz, bx, by, bz = _sum(x, y, z, t, k, F.shiver)
            jx, jy, jz = F.gust[k, g, 1] + hx, F.gust[k, g, 2] + hy_, F.gust[k, g, 3] + hz
            vx += m * jx
            vy += m * jy
            vz += m * jz
            ax += dm * jx + m * bx
            ay += dm * jy + m * by
            az += dm * jz + m * bz
    return vx, vy, vz, ax, ay, az


@_fast()
def at(x, y, z, t, k, F):
    """Tank k's water at a place of the world: its velocity (m/s). Above the calm surface it is the surface's."""
    x, y, z = x - F.origin[k, 0], y - F.origin[k, 1], z - F.origin[k, 2]
    hy = min(max(y - F.bed[k], 0.0), F.top[k] - F.bed[k])
    ux, uy, uz, _, _, _ = _slow(x, y, z, hy, t, k, F)
    if F.swell.shape[1]:
        w = _waves(x, z, hy, t, k, F)
        ux, uy, uz = ux + w[0], uy + w[1], uz + w[2]
    return ux, uy, uz


@_fast()
def surface(x, z, t, k, F):
    """The height of the surface over a place, world metres, and how fast it is rising."""
    x, z = x - F.origin[k, 0], z - F.origin[k, 2]
    w = _waves(x, z, F.top[k] - F.bed[k], t, k, F)
    return F.origin[k, 1] + F.top[k] + w[7], w[1]


@_fast()
def field(P, t, tank, F, vel, acc, moved, slow):
    """The water at each place P (n, 3), each in its own tank (n,): velocity, acceleration, how far the swell has carried it from its place
    of rest, and the part of the velocity that carries things away for good. acc, moved and slow may be (0, 3): not wanted."""
    all_, wave = acc.shape[0] > 0, moved.shape[0] > 0
    for b in range(P.shape[0]):
        k = tank[b]
        x, y, z = P[b, 0] - F.origin[k, 0], P[b, 1] - F.origin[k, 1], P[b, 2] - F.origin[k, 2]
        hy = min(max(y - F.bed[k], 0.0), F.top[k] - F.bed[k])
        s = _slow(x, y, z, hy, t, k, F)
        w = _waves(x, z, hy, t, k, F)
        for c in range(3):
            vel[b, c] = s[c] + w[c]
            if all_:
                acc[b, c] = s[3 + c] + w[3 + c]
            if wave:
                moved[b, c] = w[6 + c]
            if slow.shape[0]:
                slow[b, c] = s[c]


# ------------------------------------------------------------------------------------------------------------------ a scene's numbers

def _unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _pair(v):
    return (float(v), float(v)) if np.isscalar(v) else (float(v[0]), float(v[1]))


def _carried(e, tide):
    """Eddies that the tide carries along: each keeps its shape and drifts by. (Drawn in kelp's order: the same seed gives kelp's own eddies.)"""
    rng = np.random.default_rng(e["seed"])
    size, speed, own = _pair(e.get("size", (0.4, 1.8))), _pair(e["speed"]), float(e.get("own", 0.25))
    out = np.zeros((int(e["count"]), 8))
    for row in out:
        q = rng.normal(size=3)
        q *= 2 * np.pi / rng.uniform(*size) / np.linalg.norm(q)
        d = np.cross(q, rng.normal(size=3))
        d /= np.linalg.norm(d)
        row[:3] = q
        rate = q[0] * tide[0] + q[2] * tide[2] + rng.uniform(-own, own)
        row[7] = rng.uniform(0, 6.28)
        row[3:6], row[6] = d * (speed[0] if speed[0] == speed[1] else rng.uniform(*speed)), -rate
    return out


def _swinging(e, rng):
    """Eddies that stay and swing to and fro, each at its own period. (Drawn in the living-room reef's order.)"""
    n = int(e["count"])
    kk = _unit(rng.normal(size=(n, 3))) * (2 * np.pi / rng.uniform(*_pair(e["size"]), n))[:, None]
    across = _unit(np.cross(kk, rng.normal(size=(n, 3)))) * rng.uniform(*_pair(e["speed"]), n)[:, None]
    return np.hstack([kk, across, (2 * np.pi / rng.uniform(*_pair(e["period"]), n))[:, None], rng.uniform(0, 6.28, n)[:, None]])


class Flow:
    """The water of a scene, or of each of its tanks. `spec`: the scene file's `water` block, or a list of them (flow.md has every name).
    `pump` is the pump's own random numbers; nothing a viewer does reaches them."""

    HELD = 2                    # gusts remembered at once: the one blowing and the one before it

    def __init__(self, spec, seed=0, origin=None):
        specs = self.specs = list(spec) if isinstance(spec, (list, tuple)) else [spec]
        T = len(specs)
        self.rng = np.random.default_rng([*np.atleast_1d(seed), 3])
        trains = max(len(s.get("swell") or []) for s in specs)
        eddies = max(int((s.get("eddies") or {}).get("count", 0)) for s in specs)
        swell, eddy, shiver = np.zeros((T, trains, 5)), np.zeros((T, eddies, 8)), np.zeros((T, 3, 8))
        tide, drift, low, jet, jet_at = np.zeros((T, 3)), np.zeros((T, 3)), np.ones(T), np.ones((T, 5)), np.zeros((T, 3))
        bed, top = np.zeros(T), np.ones(T)
        jet[:, 0] = 0.0
        gust = np.zeros((T, self.HELD, 7))
        gust[:, :, 0] = NEVER
        self.next_gust = np.full(T, np.inf)
        for k, s in enumerate(specs):
            bed[k], top[k] = float(s.get("bed", 0.0)), float(s.get("surface", 1.0))
            if not top[k] > bed[k]:
                raise ValueError(f"water {k}: its surface ({top[k]} m) is not over its bed ({bed[k]} m)")
            for i, (a, period, length, heading, phase) in enumerate(s.get("swell") or []):
                q, h = 2 * np.pi / length, np.radians(heading)
                swell[k, i] = a, 2 * np.pi / period, q * np.cos(h), -q * np.sin(h), phase
            if s.get("tide"):
                x, z = s["tide"]
                tide[k], low[k] = (x, 0.0, z), float(s.get("tide_at_bed", 0.35))
            drift[k] = s.get("drift") or 0.0
            e = s.get("eddies") or {}
            if e.get("count"):
                eddy[k, :e["count"]] = _swinging(e, self.rng) if "period" in e else _carried(e, tide[k])
            g = s.get("gusts")
            if g:
                small, quick = _pair(g.get("shiver_size", (0.05, 0.09))), _pair(g.get("shiver_period", (0.25, 0.5)))
                r = self.rng
                kk = _unit(r.normal(size=(3, 3))) * (2 * np.pi / r.uniform(*small, 3))[:, None]
                across = _unit(np.cross(kk, r.normal(size=(3, 3)))) * float(g.get("shiver", 0.0))
                shiver[k] = np.hstack([kk, across, (2 * np.pi / r.uniform(*quick, 3))[:, None], r.uniform(0, 6.28, 3)[:, None]])
                jet[k] = g["speed"], *g["shape"], g["crosses"]
                jet_at[k] = g.get("front_at", (0.0, 0.0, 0.0))
                self.next_gust[k] = r.uniform(*g.get("first", g["every"]))
        place = np.zeros((T, 3)) if origin is None else np.array(origin, float).reshape(T, 3)
        self.F = F(place, bed, top, swell, tide, low, drift, eddy, jet, jet_at, shiver, gust)
        self._full = swell[:, :, 0].copy()
        self._swell = 1.0

    # ---- the pump
    def step(self, t: float, now=()) -> list:
        """Once a tick: the tanks whose pump has just begun a gust, by its own clock (or because `now` names them)."""
        out = []
        for k, s in enumerate(self.specs):
            g = s.get("gusts")
            if not g or (t < self.next_gust[k] and k not in now):
                continue
            down, up, aside = g.get("spread", (0.0, 0.0, 0.0))
            a, b = self.rng.uniform(-down, up), self.rng.uniform(-aside, aside)
            m = -np.asarray(g["from"], float) if np.ndim(g["from"]) else np.array([-float(g["from"]), 0.0, 0.0])
            m = _unit(m)
            side = _unit(np.array([-m[2], 0.0, m[0]])) * (-1 if m[0] < 0 else 1)
            way = _unit(m + a * np.array([0.0, 1.0, 0.0]) + b * side)
            self.F.gust[k, :-1] = self.F.gust[k, 1:].copy()
            self.F.gust[k, -1] = t, *way, *(m * (way @ m))
            self.next_gust[k] = t + self.rng.uniform(*g["every"])
            out.append(k)
        return out

    def gust(self, t: float, k: int = 0) -> float:
        """0..1: how hard tank k's pump blows now, where the front starts."""
        o = self.F.jet_at[k]
        return max(_blow(o[0], o[1], o[2], t, k, g, self.F)[0] if self.F.gust[k, g, 0] != NEVER else 0.0 for g in range(self.HELD))

    # ---- the breeze's say in the swell (service/breeze.py eases it), 1 = the scene's own numbers
    @property
    def swell(self) -> float:
        return self._swell

    @swell.setter
    def swell(self, much: float) -> None:
        self._swell = float(much)
        self.F.swell[:, :, 0] = self._full * self._swell

    # ---- for arrays
    def velocity(self, P, t, tank=0):
        P = np.ascontiguousarray(P, float)
        vel = np.empty_like(P)
        field(P, t, _tanks(tank, len(P)), self.F, vel, _NONE, _NONE, _NONE)
        return vel

    def at_time(self, t, tank=0):
        """What swim.Swim.step takes as `water`. tank: one number, or one a piece."""
        return lambda P: self.velocity(P, t, tank)

    def full(self, P, t, tank=0):
        """(velocity, acceleration, how far the swell has carried it, the part that carries for good), each (n, 3)."""
        P = np.ascontiguousarray(P, float)
        out = tuple(np.empty_like(P) for _ in range(4))
        field(P, t, _tanks(tank, len(P)), self.F, *out)
        return out

    # ---- for Unreal
    def params(self, t: float, clock: float | None = None, k: int = 0) -> tuple:
        """The SURGE block of a STATE message: the first train and the current. `clock`: the message's own time, when the world's water runs by
        another (t). The plug-in draws u = travel cos(k.x - (omega * clock - phase)) with a 32-bit omega (SMStateLink.h, SurgePhase)."""
        cur = self.F.tide[k] + self.F.drift[k]
        if not self.F.swell.shape[1]:
            return (1.0, 0.0, 0.0, 0.0, 0.0, 0.0, float(cur[0]), float(cur[2]))
        a, om, kx, kz, ph = self.F.swell[k, 0]
        o, q, w = self.F.origin[k], math.hypot(kx, kz), float(np.float32(om))
        ph += math.pi / 2 - kx * o[0] - kz * o[2]                                    # from a wave of speed to one of place
        clock = t if clock is None else clock
        return (kx / q, kz / q, float(a), q, w, float((w * clock - om * t + ph) % (2 * math.pi)), float(cur[0]), float(cur[2]))


_NONE = np.zeros((0, 3))


def _tanks(tank, n):
    return np.full(n, tank, np.int64) if np.ndim(tank) == 0 else np.ascontiguousarray(tank, np.int64)


def whole(period: float) -> float:
    """The nearest period that goes a whole number of times into the plug-in's clock: a train that a material draws by itself needs it."""
    return LOOP_S / round(LOOP_S / period)


def trains(spec) -> list:
    """The swell for a material's text (aq_open_water.py): [kx, ky (radians a cm, Unreal's x into the scene and y right), radians a second,
    phase, half travel cm] for each train: u = travel cos(kx X + ky Y - w T + phase) along (kx, ky), T the plug-in's clock."""
    out = []
    for a, period, length, heading, phase in spec.get("swell") or []:
        if abs(whole(period) - period) > 1e-3 * period:
            raise ValueError(f"a swell of {period} s jumps when the plug-in's clock starts again: give {whole(period):.6g}")
        q, h = 2 * np.pi / length / 100, np.radians(heading)
        out.append([q * float(np.sin(h)), q * float(np.cos(h)), 2 * np.pi / whole(period), float(phase + np.pi / 2), 100.0 * a])
    return out
