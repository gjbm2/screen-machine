"""The cichlid tanks' stones and sand: two heaps of rounded, pale boulders that stand as a real heap does, their meshes, and their one tiled skin.

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_rock"
    $CPU settle [--quick]        # drops both heaps (gravity, friction, glass) and writes them into aquarium/scene/cichlid_stones.json; prints how still they stand
    $CPU reseat north-screen 17 -.33 .50        # one stone of a settled heap laid again near there, the others as they are
    $CPU fit                     # each stone's one ellipsoid for the world, laid on the skin that a fish can reach. After every settle or reseat
    $CPU maps                    # the tiled skin of stone and of sand -> <workspace>/assets/cichlid/T_Cichlid_*.png

    from aquarium.tools import cichlid_rock as R
    R.stones("south-screen")     # [Stone]: at, turn (3 x 3), half, planes; in the tank's frame (below)
    R.heap("south-screen", step=.0035) -> Mesh      # every stone of a tank as one mesh, with what the skin needs at each point
    R.sand("south-screen") -> Mesh

The tank's frame is tank_shell.py's (metres): the origin in the middle of the picture's bottom edge, x to the viewer's right, y up, z towards the viewer
(the inside is z < 0).

**A stone** is a river boulder, from the film's (HKDAhA_sqyY): an ellipsoid with some of its sides worn flat, everything rounded. As a body it is one
even function `_f` of the direction, a high-power mean of the ellipsoid and its flat sides, whose level 1 is the skin: it is convex, and it tells how deep
a point lies and which way is out, so the same function settles the heap, makes the mesh and casts the rays. The drawing adds, on top of it, only
millimetres: slow lumps, scars where a flake came off, a few cracks.

**A heap** is poured, not drawn: the big stones are set by hand (their feet in the sand), the others are dropped on them one after another, each a rigid body
with springs and dry friction at its touching points, until it lies still; then everything is let go together, and `settle` says how far it still moved.

`heap()` gives each point: how open it is to the light (rays against the stones round it and the sand), how much algae it carries (light from above, patchy, grazed),
how brown it is (undersides and flanks), its stone's own tone. The skin itself is unreal/Shaders/cichlid_stone.hlsl with the tiled maps.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numba import njit

from aquarium.tools import noise as N

SCENE = Path(__file__).resolve().parents[1] / "scene" / "cichlid.json"           # the world's: only read here
FILE = SCENE.with_name("cichlid_stones.json")                                    # the settled heaps: written here, for everybody
PLANES, P2 = 9, 3                                # flat sides a stone at most; the mean's power is 2 * 2 ** P2 / 2 = 8
DENSE = 2650.0
G = 9.81 * (1 - 1000 / DENSE)                    # what a stone weighs under water
_shell = json.loads(SCENE.read_text())["tanks"][0]["shell"]
TANK = {"w": 1.65, "h": .928125, "d": _shell["depth"]}
SAND = tuple(_shell["substrate"])                # the bed's depth at the glass and at the back

# The two heaps. `set`: stones put there by hand, foot in the sand, then pushed apart until none is inside another: (x, z back from the glass, half sizes
# across, up, deep; turn about the upright, lean to the right, lean back, degrees). `pour`: stones dropped, a group at a time, the largest first: where, how far
# they scatter, how many, their half sizes from and to, and how high the group may reach above the tank's floor. One that comes to rest on a single stone's
# back, like a cairn, is thrown again: in a heap every stone lies against two others or more.
HEAPS = {
    # Left TV, "the slope": high at the left, a tall leaning stone at its shoulder, running down to open sand at the right.
    "south-screen": {"seed": 12, "set": [
        (-.670, .460, .150, .235, .150, 10, 5, -6), (-.390, .470, .175, .300, .150, -14, -5, -6), (-.110, .480, .165, .215, .140, 22, 6, -7), (.160, .490, .150, .165, .130, -20, -4, -5),
        (.410, .500, .140, .115, .120, 16, 3, -4), (-.570, .215, .165, .125, .115, -12, 3, 0), (-.235, .255, .130, .195, .100, 9, -11, -7), (.045, .270, .140, .110, .110, -24, 5, -3),
        (.300, .245, .112, .078, .090, 30, 0, 0), (.660, .300, .105, .062, .084, -18, 0, 0)],
        "pour": [{"x": -.52, "z": .44, "spread": .15, "n": 7, "size": (.095, .150), "top": .80}, {"x": -.12, "z": .42, "spread": .16, "n": 7, "size": (.080, .125), "top": .62},
                 {"x": .26, "z": .42, "spread": .14, "n": 6, "size": (.060, .100), "top": .42}, {"x": -.30, "z": .20, "spread": .24, "n": 9, "size": (.040, .070), "top": .42},
                 {"x": .48, "z": .34, "spread": .13, "n": 6, "size": (.030, .058), "top": .26}, {"x": .05, "z": .22, "spread": .34, "n": 14, "size": (.014, .032), "top": .22}]},
    # Right TV, "the island and two channels": an island on two standing stones a little right of the middle, a low reef at the left, a corner heap at the right end.
    "north-screen": {"seed": 7, "set": [
        (.060, .460, .170, .260, .150, -12, 4, -7), (.330, .475, .150, .190, .135, 18, -6, -6), (-.150, .505, .125, .140, .120, 26, 6, -5), (.165, .235, .130, .175, .100, 12, 9, -8),
        (-.070, .245, .118, .092, .094, -20, 0, 0), (.390, .270, .105, .080, .090, 34, 0, -3), (-.680, .455, .140, .165, .140, 14, 5, -6), (-.455, .495, .135, .115, .120, -10, -3, -4),
        (-.610, .215, .125, .090, .098, 20, 0, 0), (.730, .470, .110, .205, .130, -8, -5, -6), (.640, .235, .092, .062, .080, 24, 0, 0)],
        "pour": [{"x": .14, "z": .43, "spread": .13, "n": 8, "size": (.080, .135), "top": .74}, {"x": -.58, "z": .42, "spread": .13, "n": 6, "size": (.065, .110), "top": .46},
                 {"x": .64, "z": .42, "spread": .10, "n": 5, "size": (.055, .090), "top": .48}, {"x": .12, "z": .24, "spread": .20, "n": 8, "size": (.038, .068), "top": .40},
                 {"x": -.44, "z": .26, "spread": .16, "n": 5, "size": (.030, .055), "top": .24}, {"x": .0, "z": .20, "spread": .40, "n": 14, "size": (.014, .030), "top": .20}]},
}


@dataclass
class Stone:
    at: np.ndarray                               # its middle, the tank's frame
    turn: np.ndarray                             # 3 x 3, columns its own axes
    half: np.ndarray                             # half sizes along them
    planes: np.ndarray                           # PLANES x 4: a flat side's way out (unit) and how far out it lies; unused ones far away
    seed: int
    held: bool                                   # its foot is in the sand: it was set, not dropped


# ---------------------------------------------------------------------------------------------------------- a stone as a function of place

@njit(cache=True, fastmath=True)
def _f(x, y, z, half, planes):
    """(the level: under 1 inside, 1 on the skin, over 1 outside, growing evenly outwards; its gradient)."""
    ax, ay, az = x / half[0], y / half[1], z / half[2]
    e = ax * ax + ay * ay + az * az
    s = e * e
    s = s * s
    c = 4.0 * e * e * e
    gx, gy, gz = c * 2 * ax / half[0], c * 2 * ay / half[1], c * 2 * az / half[2]
    for i in range(planes.shape[0]):
        d = planes[i, 3]
        if d > 9:
            continue
        q = (planes[i, 0] * x + planes[i, 1] * y + planes[i, 2] * z) / d
        if q > 0:
            q3 = q * q * q
            q7 = q3 * q3 * q
            s += q7 * q
            k = 8 * q7 / d
            gx += k * planes[i, 0]
            gy += k * planes[i, 1]
            gz += k * planes[i, 2]
    if s < 1e-30:
        return 0.0, 0.0, 1.0, 0.0
    f = np.sqrt(np.sqrt(np.sqrt(s)))
    k = f / (8 * s)
    return f, gx * k, gy * k, gz * k


@njit(cache=True, fastmath=True)
def _reach(D, half, planes):
    """How far the skin lies from the middle, along each unit way."""
    out = np.empty(len(D))
    for i in range(len(D)):
        out[i] = 1 / _f(D[i, 0], D[i, 1], D[i, 2], half, planes)[0]
    return out


def shape(rng, half) -> np.ndarray:
    """A stone's flat sides: a flattish bed and top, and three to six worn sides anywhere."""
    half = np.asarray(half, float)
    out = np.tile([0, 1.0, 0, 99.0], (PLANES, 1))
    ways = [np.array([rng.normal(0, .12), -1, rng.normal(0, .12)]), np.array([rng.normal(0, .25), 1, rng.normal(0, .25)])]
    for _ in range(int(rng.integers(5, 8))):
        v = rng.normal(size=3) * (1, .6, 1)
        ways.append(v)
    for i, v in enumerate(ways[:PLANES]):
        v = v / np.linalg.norm(v)
        support = np.sqrt(((half * v) ** 2).sum())                               # where the ellipsoid itself ends that way
        out[i] = (*v, support * (rng.uniform(.76, .90) if i < 2 else rng.uniform(.68, .94)))
    return out


def spiral(n) -> np.ndarray:
    k = np.arange(n) + .5
    y, a = 1 - 2 * k / n, np.pi * (1 + 5 ** .5) * k
    r = np.sqrt(1 - y * y)
    return np.stack([r * np.cos(a), y, r * np.sin(a)], 1)


# ----------------------------------------------------------------------------------------------------------------------------- the settling

@njit(cache=True, fastmath=True)
def _out(M, a, b, c):
    return M[0, 0] * a + M[0, 1] * b + M[0, 2] * c, M[1, 0] * a + M[1, 1] * b + M[1, 2] * c, M[2, 0] * a + M[2, 1] * b + M[2, 2] * c


@njit(cache=True, fastmath=True)
def _in(M, a, b, c):
    return M[0, 0] * a + M[1, 0] * b + M[2, 0] * c, M[0, 1] * a + M[1, 1] * b + M[2, 1] * c, M[0, 2] * a + M[1, 2] * b + M[2, 2] * c


@njit(cache=True, fastmath=True)
def _fall(X, R, V, W, free, half, planes, points, big, mass, spin, slip, on, tank, sand, seconds, dt, stiff, mu, drag):
    """Rigid stones for `seconds`: each point of one that lies inside another (or in the sand, or behind the glass) is pushed out by a damped spring and held by dry
    friction (a spring along the skin that slips when it is asked for too much). X, R, V, W, slip and on are changed in place."""
    n, m = len(X), points.shape[1]
    F, T = np.zeros((n, 3)), np.zeros((n, 3))
    w = np.empty(3)
    for _ in range(int(seconds / dt)):
        F[:], T[:] = 0.0, 0.0
        for i in range(n):
            for k in range(m):
                a, b, c = points[i, k]
                rx, ry, rz = _out(R[i], a, b, c)
                px, py, pz = X[i, 0] + rx, X[i, 1] + ry, X[i, 2] + rz
                deep, who, nx, ny, nz = 0.0, -1, 0.0, 1.0, 0.0
                if free[i]:
                    floor = sand[0] + (sand[1] - sand[0]) * min(max(-pz / tank[2], 0.0), 1.0) - .006
                    for d, u, v, q in ((floor - py, 0., 1., 0.), (-tank[0] / 2 - px, 1., 0., 0.), (px - tank[0] / 2, -1., 0., 0.), (pz + .012, 0., 0., -1.), (-tank[2] - pz, 0., 0., 1.)):
                        if d > deep:
                            deep, who, nx, ny, nz = d, n, u, v, q
                for j in range(n):
                    if j == i or not (free[i] or free[j]):
                        continue
                    dx, dy, dz = px - X[j, 0], py - X[j, 1], pz - X[j, 2]
                    if dx * dx + dy * dy + dz * dz > big[j] * big[j]:
                        continue
                    lx, ly, lz = _in(R[j], dx, dy, dz)
                    f, gx, gy, gz = _f(lx, ly, lz, half[j], planes[j])
                    if f < 1:
                        g = np.sqrt(gx * gx + gy * gy + gz * gz)
                        d = (1 - f) / g
                        if d > deep:
                            deep, who = d, j
                            nx, ny, nz = _out(R[j], gx / g, gy / g, gz / g)
                if who < 0:
                    on[i, k] = -1
                    continue
                vx = V[i, 0] + W[i, 1] * rz - W[i, 2] * ry
                vy = V[i, 1] + W[i, 2] * rx - W[i, 0] * rz
                vz = V[i, 2] + W[i, 0] * ry - W[i, 1] * rx
                me = mass[i] if free[i] else 1e9
                if who < n:
                    sx, sy, sz = px - X[who, 0], py - X[who, 1], pz - X[who, 2]
                    vx -= V[who, 0] + W[who, 1] * sz - W[who, 2] * sy
                    vy -= V[who, 1] + W[who, 2] * sx - W[who, 0] * sz
                    vz -= V[who, 2] + W[who, 0] * sy - W[who, 1] * sx
                    if free[who]:
                        me = me * mass[who] / (me + mass[who])
                if on[i, k] != who:
                    on[i, k] = who
                    slip[i, k, 0] = slip[i, k, 1] = slip[i, k, 2] = 0.0
                vn = vx * nx + vy * ny + vz * nz
                push = me * max(stiff * stiff * deep - 1.0 * stiff * vn, 0.0)
                if who == n and ny == 1.0:
                    push *= .5                                                   # sand gives a little
                tx, ty, tz = vx - vn * nx, vy - vn * ny, vz - vn * nz
                k2 = me * stiff * stiff * .5
                for q, t in enumerate((tx, ty, tz)):
                    slip[i, k, q] += t * dt
                s = slip[i, k, 0] * nx + slip[i, k, 1] * ny + slip[i, k, 2] * nz
                slip[i, k, 0] -= s * nx
                slip[i, k, 1] -= s * ny
                slip[i, k, 2] -= s * nz
                kd = me * stiff * .7
                hx, hy, hz = -k2 * slip[i, k, 0] - kd * tx, -k2 * slip[i, k, 1] - kd * ty, -k2 * slip[i, k, 2] - kd * tz
                h = np.sqrt(hx * hx + hy * hy + hz * hz)
                rub = (mu if who < n or ny == 1.0 else .25) * push
                if h > rub:
                    s = rub / max(h, 1e-12)
                    hx, hy, hz = hx * s, hy * s, hz * s
                    for q in range(3):
                        slip[i, k, q] *= max(s, .2)
                fx, fy, fz = push * nx + hx, push * ny + hy, push * nz + hz
                if free[i]:
                    F[i, 0] += fx
                    F[i, 1] += fy
                    F[i, 2] += fz
                    T[i, 0] += ry * fz - rz * fy
                    T[i, 1] += rz * fx - rx * fz
                    T[i, 2] += rx * fy - ry * fx
                if who < n and free[who]:
                    F[who, 0] -= fx
                    F[who, 1] -= fy
                    F[who, 2] -= fz
                    T[who, 0] -= sy * fz - sz * fy
                    T[who, 1] -= sz * fx - sx * fz
                    T[who, 2] -= sx * fy - sy * fx
        for i in range(n):
            if not free[i]:
                continue
            for q in range(3):
                V[i, q] = (V[i, q] + dt * (F[i, q] / mass[i] - (G if q == 1 else 0.0))) * (1 - drag * dt)
                w[q] = (R[i, 0, q] * T[i, 0] + R[i, 1, q] * T[i, 1] + R[i, 2, q] * T[i, 2]) / spin[i, q]
            for q in range(3):
                W[i, q] = (W[i, q] + dt * (R[i, q, 0] * w[0] + R[i, q, 1] * w[1] + R[i, q, 2] * w[2])) * (1 - 2.5 * drag * dt)
            a = np.sqrt(W[i, 0] ** 2 + W[i, 1] ** 2 + W[i, 2] ** 2)
            if a > 12:
                W[i] *= 12 / a
            for q in range(3):
                X[i, q] += dt * V[i, q]
            for c in range(3):                                                   # turn each axis, then make them square again
                x, y, z = R[i, 0, c], R[i, 1, c], R[i, 2, c]
                R[i, 0, c] += dt * (W[i, 1] * z - W[i, 2] * y)
                R[i, 1, c] += dt * (W[i, 2] * x - W[i, 0] * z)
                R[i, 2, c] += dt * (W[i, 0] * y - W[i, 1] * x)
            l = np.sqrt(R[i, 0, 0] ** 2 + R[i, 1, 0] ** 2 + R[i, 2, 0] ** 2)
            R[i, :, 0] /= l
            d = R[i, 0, 0] * R[i, 0, 1] + R[i, 1, 0] * R[i, 1, 1] + R[i, 2, 0] * R[i, 2, 1]
            R[i, :, 1] -= d * R[i, :, 0]
            l = np.sqrt(R[i, 0, 1] ** 2 + R[i, 1, 1] ** 2 + R[i, 2, 1] ** 2)
            R[i, :, 1] /= l
            R[i, 0, 2] = R[i, 1, 0] * R[i, 2, 1] - R[i, 2, 0] * R[i, 1, 1]
            R[i, 1, 2] = R[i, 2, 0] * R[i, 0, 1] - R[i, 0, 0] * R[i, 2, 1]
            R[i, 2, 2] = R[i, 0, 0] * R[i, 1, 1] - R[i, 1, 0] * R[i, 0, 1]


def _turn(yaw, right, back) -> np.ndarray:
    y, r, b = np.radians((yaw, right, back))
    about = lambda a, i, j: np.array([[1. if p == q and p not in (i, j) else np.cos(a) if p == q else -np.sin(a) if (p, q) == (i, j) else np.sin(a) if (p, q) == (j, i) else 0. for q in range(3)] for p in range(3)])      # noqa: E731
    return about(-r, 0, 1) @ about(b, 1, 2) @ about(y, 2, 0)


class Pile:
    def __init__(self, screen, quick=False):
        self.plan, self.m = HEAPS[screen], 150 if quick else 380
        self.rng = np.random.default_rng(self.plan["seed"])
        self.dt, self.tank = 1 / (1000 if quick else 1500), np.array([TANK["w"], TANK["h"], TANK["d"]])
        self.rows, self.quick = [], quick

    def add(self, at, turn, half, planes, held):
        half = np.asarray(half, float)
        D = spiral(self.m)
        pts = D * _reach(D, half, planes)[:, None]
        m = DENSE * 4 / 3 * np.pi * half.prod() * .85
        self.rows.append({"X": np.array(at, float), "R": np.array(turn, float), "half": half, "planes": planes, "pts": pts, "big": np.linalg.norm(pts, axis=1).max() + .001, "mass": m,
                          "spin": m / 5 * (half[[1, 0, 0]] ** 2 + half[[2, 2, 1]] ** 2), "held": held, "seed": int(self.rng.integers(1 << 30))})
        return len(self.rows) - 1

    def fall(self, free, seconds, drag=.5):
        q = lambda k: np.array([r[k] for r in self.rows], float)      # noqa: E731
        X, R, n = q("X"), q("R"), len(self.rows)
        V, W = np.zeros((n, 3)), np.zeros((n, 3))
        self.on = np.full((n, self.m), -1)
        _fall(X, R, V, W, np.array(free), q("half"), q("planes"), q("pts"), q("big"), q("mass"), q("spin"), np.zeros((n, self.m, 3)), self.on, self.tank, np.array(SAND),
              seconds, self.dt, 110.0, .75, drag)
        for i, r in enumerate(self.rows):
            r["X"], r["R"] = X[i], R[i]
        return np.linalg.norm(V, axis=1)

    def rests_on(self, i) -> set:
        """What stone i lies against: other stones by number, len(rows) for the sand and the glass."""
        return {int(q) for q in self.on[i] if q >= 0} | {k for k in range(len(self.rows)) if (self.on[k] == i).any()}

    def bedded(self, i) -> bool:
        """Whether stone i lies as poured stones do: on the sand, or in the saddle between two others or more. Not balanced on one, nor propped by the glass."""
        r = self.rows[i]
        X = r["X"]
        if X[1] - SAND[0] - (SAND[1] - SAND[0]) * -X[2] / TANK["d"] < 1.05 * r["half"][1]:
            return True
        below = [self.rows[q]["X"] - X for q in self.rests_on(i) if q < len(self.rows) and self.rows[q]["X"][1] < X[1] - .15 * r["half"][1]]
        if len(below) < 2:
            return False
        a = np.sort(np.arctan2([b[2] for b in below], [b[0] for b in below]))                       # they must stand round it, not all to one side
        return float(np.diff(np.append(a, a[0] + 2 * np.pi)).max()) < np.radians(250)

    def apart(self):
        """The set stones pushed sideways, a little at a time, until none is inside another or the glass."""
        for _ in range(400):
            worst = 0.0
            for i, a in enumerate(self.rows):
                A = a["pts"] @ a["R"].T + a["X"]
                for j, b in enumerate(self.rows):
                    if i == j or np.linalg.norm(a["X"] - b["X"]) > a["big"] + b["big"]:
                        continue
                    L = (A - b["X"]) @ b["R"]
                    n = np.maximum(np.linalg.norm(L, axis=1), 1e-9)
                    deep = _reach(L / n[:, None], b["half"], b["planes"]) - n
                    if deep.max() > .001:
                        worst = max(worst, deep.max())
                        way = (a["X"] - b["X"]) * (1, 0, 1)
                        way = way / np.linalg.norm(way) * min(deep.max() * .3, .006)
                        a["X"] += way
                        b["X"] -= way
                a["X"][0] += max(-TANK["w"] / 2 + .004 - A[:, 0].min(), 0) - max(A[:, 0].max() - TANK["w"] / 2 + .004, 0)
                a["X"][2] += max(-TANK["d"] + .004 - A[:, 2].min(), 0) - max(A[:, 2].max() + .030, 0)
            if worst < .0015:
                break
        print(f"  {len(self.rows)} stones set by hand, pushed clear of each other to within {1000 * worst:.1f} mm", flush=True)

    def top(self, i):
        r = self.rows[i]
        return float((r["pts"] @ r["R"].T)[:, 1].max() + r["X"][1])

    def make(self):
        rng = self.rng
        for x, z, a, b, c, yaw, right, back in self.plan["set"]:
            half = np.array([a, b, c])
            planes = shape(rng, half)
            i = self.add((x, 0, -z), _turn(yaw, right, back), half, planes, True)
            foot = self.rows[i]["pts"] @ self.rows[i]["R"].T
            bed = SAND[0] + (SAND[1] - SAND[0]) * z / TANK["d"]
            self.rows[i]["X"][1] = bed - foot[:, 1].min() - max(.10 * b, .016)          # a tenth of it is in the sand
        self.apart()
        thrown = 0
        for g in self.plan["pour"]:
            want = sorted((rng.uniform(*g["size"]) for _ in range(g["n"])), reverse=True)
            for a in want:
                half = np.array([a, a * rng.uniform(.60, .82), a * rng.uniform(.74, .98)])
                planes = shape(rng, half)
                for _ in range(9):                                               # a few throws: a stone that rolls off, or lands too high, is thrown again
                    off = rng.normal(0, g["spread"], 2)
                    x = float(np.clip(g["x"] + off[0], -.825 + a + .01, .825 - a - .01))
                    z = float(np.clip(g["z"] + .7 * off[1], half[2] + .035, TANK["d"] - half[2] - .01))
                    under = max([.03] + [self.top(i) for i, r in enumerate(self.rows) if np.hypot(r["X"][0] - x, r["X"][2] + z) < r["big"] + a * .6])
                    i = self.add((x, under + 1.02 * self._low(half, planes), -z), _turn(rng.uniform(0, 360), rng.normal(0, 9), rng.normal(0, 9)), half, planes, False)
                    v = self.fall([k == i for k in range(len(self.rows))], .8, 1.2)[i]
                    r = self.rows[i]
                    near = -r["X"][2] - r["big"] * .75 < .03 and a > .06
                    if v < .03 and self.top(i) < g["top"] and not near and (a < .03 or self.bedded(i)) and np.hypot(r["X"][0] - g["x"], .8 * (-r["X"][2] - g["z"])) < 2.4 * g["spread"] + .06:
                        break
                    self.rows.pop()
                    thrown += 1
        for _ in range(4):                                                       # let go together; what then balances on one stone is taken away, and the rest let go again
            self.fall([not r["held"] for r in self.rows], .6 if self.quick else 1.5, 1.2)
            bad = [i for i, r in enumerate(self.rows) if not r["held"] and not self.bedded(i)]
            if not bad:
                break
            print(f"  {len(bad)} balanced stones taken away", flush=True)
            self.rows = [r for i, r in enumerate(self.rows) if i not in bad]
        was = np.array([r["X"] for r in self.rows])
        free = [not r["held"] for r in self.rows]
        v = self.fall(free, 1.5 if self.quick else 4.0, 1.2)
        mid = np.array([r["X"] for r in self.rows])
        v = self.fall(free, .5, .4)
        now = np.array([r["X"] for r in self.rows])
        print(f"  {len(self.rows)} stones ({sum(free)} dropped, {thrown} throws refused); all let go together: moved {1000 * np.linalg.norm(mid - was, axis=1).max():.0f} mm at most, "
              f"then {1000 * np.linalg.norm(now - mid, axis=1).max():.1f} mm in a further half second; fastest at the end {1000 * v.max():.1f} mm/s; highest {max(self.top(i) for i in range(len(self.rows))):.2f} m", flush=True)
        return self.rows

    def _low(self, half, planes):
        return float(np.max(half)) * .9


def one_ellipsoid(half, planes):
    """The ellipsoid on the stone's own axes that lies nearest to its skin: (half sizes, how far the skin lies off it: typical and worst, metres)."""
    D = spiral(900)
    P = D * _reach(D, half, planes)[:, None]
    mid = (P.max(0) + P.min(0)) / 2
    a = np.linalg.lstsq((P - mid) ** 2, np.ones(len(P)), rcond=None)[0]
    h = 1 / np.sqrt(np.maximum(a, 1e-6))
    r = np.linalg.norm(P - mid, axis=1)
    e = r - 1 / np.sqrt((((P - mid) / r[:, None] / h) ** 2).sum(1))
    return mid, h, float(np.abs(e).mean()), float(np.abs(e).max())


def settle(quick=False) -> None:
    doc = {"_about": "cichlid: the two heaps of stones as they came to rest (aquarium/tools/cichlid_rock.py settle writes this; the plan is HEAPS there). Metres, tank_shell.py's frame: origin in the middle of "
                     "the picture's bottom edge, x right, y up, z towards the viewer. at, turn (3 x 3, columns the stone's own axes), half and planes make its skin; `solid` is the ellipsoid on the same axes that "
                     "lies nearest to that skin, for solids.py: {'form': 'ellipsoid', 'at': solid.at, 'half': solid.half, 'turn': solid.turn, or turn without one}. held: set by hand, its foot in the sand",
           "tank": {"depth": TANK["d"], "substrate": list(SAND)}, "stones": {}}
    for screen in HEAPS:
        print(screen, flush=True)
        rows, out, off = Pile(screen, quick).make(), [], []
        for r in rows:
            mid, h, typical, worst = one_ellipsoid(r["half"], r["planes"])
            off.append((typical, worst))
            out.append({"at": np.round(r["X"], 4).tolist(), "turn": np.round(r["R"], 5).tolist(), "half": np.round(r["half"], 4).tolist(), "planes": np.round(r["planes"][r["planes"][:, 3] < 9], 4).tolist(),
                        "seed": r["seed"], "held": r["held"], "solid": {"at": np.round(r["X"] + r["R"] @ mid, 4).tolist(), "half": np.round(h, 4).tolist()}})
        off = 1000 * np.array(off)
        print(f"  as one ellipsoid each (`solid`), the skin lies off it by {off[:, 0].mean():.1f} mm on average, {off[:, 1].max():.0f} mm at worst", flush=True)
        doc["stones"][screen] = out
    _write(doc)


def _write(doc) -> None:
    import re
    text = json.dumps(doc, indent=1)
    text = re.sub(r"\[\s+([-\d.,\s]+?)\s+\]", lambda m: "[" + re.sub(r"\s+", " ", m.group(1)) + "]", text)
    FILE.write_text(text + "\n")
    print("wrote", FILE)


def reseat(screen, i, x, z, about=.03) -> None:
    """One stone of a settled heap taken up and dropped again near (x, z back from the glass), all the others lying as they are: for one that stands true but
    does not look it from the room. Many throws; kept is the one that lies lowest, between two others or more, and leans on neither the glass nor the back.
    Then the whole heap is let go once, to see that it bears it."""
    doc = json.loads(FILE.read_text())
    pile, rng = Pile(screen), np.random.default_rng(i)
    for s in stones(screen):
        k = pile.add(s.at, s.turn, s.half, s.planes, s.held)
        pile.rows[k]["seed"] = s.seed
    n, one = len(pile.rows), pile.rows[i]
    pile.fall([False] * n, .002)
    print(f"stone {i} was at {np.round(one['X'], 3)}, on {sorted(pile.rests_on(i))}; what lies on it: {[k for k in pile.rests_on(i) if k < n and pile.rows[k]['X'][1] > one['X'][1] + .02]}", flush=True)
    best, far = None, float(one["half"].max())
    for _ in range(40):
        one["X"], one["R"] = np.array([x + rng.uniform(-about, about), 0, -z + rng.uniform(-about, about)]), _turn(rng.uniform(0, 360), rng.normal(0, 14), rng.normal(0, 14))
        one["X"][1] = max([.03] + [pile.top(k) for k in range(n) if k != i and np.hypot(*(pile.rows[k]["X"] - one["X"])[[0, 2]]) < .6 * (pile.rows[k]["big"] + far) and pile.top(k) < .45]) + .8 * far
        v = pile.fall([k == i for k in range(n)], 1.2, 1.2)[i]
        on, X = pile.rests_on(i), one["X"].copy()
        if v < .01 and n not in on and pile.bedded(i) and (best is None or X[1] < best[0]):
            best = X[1], X, one["R"].copy(), sorted(on)
    assert best, "no throw came to rest between two stones"
    _, one["X"], one["R"], on = best
    was = np.array([q["X"] for q in pile.rows])
    pile.fall([not q["held"] for q in pile.rows], 2.0, 1.2)
    now = np.array([q["X"] for q in pile.rows])
    moved = 1000 * np.linalg.norm(now - was, axis=1)
    print(f"now at {np.round(best[1], 3)}, on {on}; let go with all the others it moved {moved[i]:.1f} mm, they {np.delete(moved, i).max():.1f} mm at most")
    row, (mid, h, _, _) = doc["stones"][screen][i], one_ellipsoid(one["half"], one["planes"])
    X, R = best[1], best[2]
    row.update(at=np.round(X, 4).tolist(), turn=np.round(R, 5).tolist(), solid={"at": np.round(X + R @ mid, 4).tolist(), "half": np.round(h, 4).tolist()})
    _write(doc)


def fit() -> None:
    """`solid` again, for both heaps: the one ellipsoid, with its own middle, sizes and axes, that lies nearest to the part of a stone's skin that a fish can
    reach (not under the sand, nor inside another stone, nor within 1.5 cm of one). What lies hidden counts for a twentieth. A mouth on the solid is then
    on the stone one sees. The meshes and the light are not touched by it."""
    from scipy.optimize import least_squares
    from scipy.spatial.transform import Rotation
    doc = json.loads(FILE.read_text())
    for screen in doc["stones"]:
        ss, before, after = stones(screen), [], []
        for i, (s, row) in enumerate(zip(ss, doc["stones"][screen])):
            D = spiral(700)
            P = (D * _reach(D, s.half, s.planes)[:, None]) @ s.turn.T + s.at
            free = P[:, 1] > SAND[0] + (SAND[1] - SAND[0]) * np.clip(-P[:, 2] / TANK["d"], 0, 1) + .005
            for j, o in enumerate(ss):
                if j != i and np.linalg.norm(o.at - s.at) < o.half.max() + s.half.max() + .02:
                    L = (P - o.at) @ o.turn
                    n = np.maximum(np.linalg.norm(L, axis=1), 1e-9)
                    free &= n > _reach(L / n[:, None], o.half, o.planes) + .015
            w = np.where(free, 1.0, .05)
            size = float(np.cbrt(s.half.prod()))

            def off(q):
                L = (P - s.at - q[:3] * size) @ (s.turn @ Rotation.from_rotvec(q[6:]).as_matrix())
                h = s.half * np.exp(q[3:6])
                f = np.sqrt(((L / h) ** 2).sum(1))
                return (f - 1) * f / np.maximum(np.sqrt(((L / h ** 2) ** 2).sum(1)), 1e-9)      # metres from the ellipsoid's skin, near enough
            mid, h, _, _ = one_ellipsoid(s.half, s.planes)
            q0 = np.concatenate([(s.turn @ mid) / size, np.log(h / s.half), np.zeros(3)])
            got = least_squares(lambda q: np.concatenate([w * off(q) / size, .02 * (q - q0)]), q0).x
            turn, seen = s.turn @ Rotation.from_rotvec(got[6:]).as_matrix(), free if free.any() else ~free
            before.append(np.abs(off(q0))[seen]), after.append(np.abs(off(got))[seen])
            row["solid"] = {"at": np.round(s.at + got[:3] * size, 4).tolist(), "half": np.round(s.half * np.exp(got[3:6]), 4).tolist(), "turn": np.round(turn, 5).tolist()}
        b, a = 1000 * np.concatenate(before[:20]), 1000 * np.concatenate(after[:20])
        print(f"{screen}: on the 20 largest, where a fish can reach: off the skin by {b.mean():.1f} mm on average and 95 in 100 under {np.percentile(b, 95):.1f} before; {a.mean():.1f} and {np.percentile(a, 95):.1f} now", flush=True)
    _write(doc)


def stones(screen) -> list[Stone]:
    rows = json.loads(FILE.read_text())["stones"][screen]
    out = []
    for r in rows:
        p = np.tile([0, 1.0, 0, 99.0], (PLANES, 1))
        p[:len(r["planes"])] = r["planes"]
        out.append(Stone(np.array(r["at"]), np.array(r["turn"]), np.array(r["half"]), p, r["seed"], r["held"]))
    return out


# --------------------------------------------------------------------------------------------------------------------------- the meshes

@dataclass
class Mesh:
    points: np.ndarray
    faces: np.ndarray
    normals: np.ndarray
    colours: np.ndarray                          # n x 4: algae, brown, open to the light, the dust of sand on it
    uv0: np.ndarray                              # a place on the skin, metres (for tangents only: the skin is laid on from three sides, by place)
    uv1: np.ndarray                              # the stone's own number 0..1, its tone 0 grey .. 1 warm


def _cube(n):
    """A ball's points as a cube blown up, its six sides sharing their edges: (unit ways, faces, uv)."""
    g = np.tan(np.linspace(-np.pi / 4, np.pi / 4, n + 1))
    A, B = np.meshgrid(g, g)
    one = np.ones_like(A)
    ways, faces, uv = [], [], []
    j = np.arange((n + 1) ** 2).reshape(n + 1, n + 1)
    a, b, c, d = j[:-1, :-1].ravel(), j[:-1, 1:].ravel(), j[1:, 1:].ravel(), j[1:, :-1].ravel()
    quad = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    for k, side in enumerate(((one, B, -A), (-one, B, A), (A, one, -B), (A, -one, B), (A, B, one), (-A, B, -one))):
        p = np.stack(side, -1).reshape(-1, 3)
        ways.append(p / np.linalg.norm(p, axis=1, keepdims=True))
        f = quad + k * (n + 1) ** 2
        q = ways[-1]
        out = np.einsum("ij,ij->i", np.cross(q[quad[:, 1]] - q[quad[:, 0]], q[quad[:, 2]] - q[quad[:, 0]]), q[quad[:, 0]])
        faces.append(f if out.mean() > 0 else f[:, ::-1])
        uv.append(np.stack([A.ravel(), B.ravel()], 1))
    return np.concatenate(ways), np.concatenate(faces), np.concatenate(uv)


CREASE = .5                                      # how deep its cracks, ledges and lips are beside what I first took from the film's one split stone: at 1 a lit stone looks like wrinkled skin (Unreal, round 8)


def relief(P, seed, size):
    """How far the skin stands off the plain body, metres, at places on it in the stone's own axes: slow lumps, flaked scars with a sharp lip, cracks, pocks.
    Also how deep the hollow is there (0..1), for the skin's dark."""
    rng = np.random.default_rng(seed)
    o = rng.uniform(-50, 50, 3)
    q = P + o
    h = .030 * size * N.fbm(q * (.55 / size), 2, seed % 97) + .0022 * N.fbm(q * 14, 3, seed % 89)
    scar = N.fbm(q * (.50 / size) + 7, 3, seed % 83) + .10 * N.fbm(q * 40, 2, seed % 71)       # a field cut off at a height: its lip is a broken edge
    broken = rng.uniform(.0, 1.0)
    lip = .16 + .22 * broken                                                     # some stones are whole, some have lost a few flakes
    deep = N.smoothstep(lip, lip + .018, scar)
    h = h - CREASE * (.0030 + .0045 * broken) * deep * (1 + .6 * N.smoothstep(lip + .1, lip + .115, scar))
    crack = N.fbm(q * (.42 / size) - 11, 4, seed % 61)
    where = N.smoothstep(.02, .22, N.fbm(q * (.5 / size) + 23, 2, seed % 59))
    line = np.exp(-((crack / .011) ** 2)) * where * (.4 + .6 * broken)
    h = h - CREASE * .0034 * line
    pock = np.maximum(N.fbm(q * 75, 2, seed % 53) - .30, 0)
    h = h - .0055 * pock * N.smoothstep(-.1, .2, N.fbm(q * 9 + 3, 2, seed % 47))
    edge = np.exp(-(((scar - lip - .006) / .016) ** 2)) * broken
    ledge = 0.0
    if size > .075 and rng.random() < .75:                                       # a big stone that has split along its joints: ledges in two directions, each a slow rise and a sharp drop
        for k in range(2):
            n = rng.normal(size=3) * (1, .8, .6)
            n /= np.linalg.norm(n)
            s_ = (P @ n + .16 * size * N.fbm(q * (.7 / size) + 31 * k, 3, seed % 43 + k) + .0035 * N.fbm(q * 60, 2, seed % 41)) / (size * rng.uniform(.42, .75))
            saw, i = s_ - np.floor(s_), np.floor(s_)
            here = np.sin(i * 12.9898 + seed % 31 + k) * 43758.5453                # some ledges are high, some hardly there
            high = (here - np.floor(here)) * N.smoothstep(-.22, .12, N.fbm(q * (.8 / size) + 13 + k, 2, seed % 37))
            drop = 1 - N.smoothstep(.93, 1.0, saw)
            h = h + CREASE * (.0085 if k == 0 else .0055) * high * (saw * drop - .4)
            ledge = np.maximum(ledge, high * np.exp(-(((saw - .985) / .035) ** 2)))
            h = h - CREASE * .0022 * high * np.exp(-((np.minimum(saw, 1 - saw) / .018) ** 2))
    return h, np.clip(CREASE * (.75 * line + .35 * edge + .8 * ledge) + 1.6 * pock, 0, 1), deep


@njit(cache=True, fastmath=True)
def _open(P, Nr, ways, c, r, M, own, sand, depth, far):
    """The share of the sky's light (cosine, brighter above) that reaches each point past the stones (as ellipsoids c, r with axes M) and the sand."""
    out = np.empty(len(P))
    for i in range(len(P)):
        px, py, pz = P[i, 0] + .004 * Nr[i, 0], P[i, 1] + .004 * Nr[i, 1], P[i, 2] + .004 * Nr[i, 2]
        got, all_ = 0.0, 0.0
        for k in range(len(ways)):
            dx, dy, dz = ways[k]
            cos = dx * Nr[i, 0] + dy * Nr[i, 1] + dz * Nr[i, 2]
            if cos <= 0:
                continue
            w = cos * (.55 + .45 * dy)
            all_ += w
            if dy < 0:
                t = (py - (sand[0] + (sand[1] - sand[0]) * min(max(-pz / depth, 0.0), 1.0))) / -dy
                if t < far:
                    got += w * .30 * min(t / .06, 1.0)                              # pale sand gives some of it back, except right at the foot
                    continue
            hit = 1e9
            for j in range(len(c)):
                if j == own[i]:
                    continue
                qx, qy, qz = px - c[j, 0], py - c[j, 1], pz - c[j, 2]
                a = b = e = 0.0
                for q in range(3):
                    u = (M[j, 0, q] * qx + M[j, 1, q] * qy + M[j, 2, q] * qz) / r[j, q]
                    v = (M[j, 0, q] * dx + M[j, 1, q] * dy + M[j, 2, q] * dz) / r[j, q]
                    a += v * v
                    b += u * v
                    e += u * u
                e -= 1
                disc = b * b - a * e
                if disc > 0:
                    t = (-b - np.sqrt(disc)) / a
                    if e < 0:
                        t = 0.0
                    if t >= 0 and t < hit:
                        hit = t
            got += w * min(hit / far, 1.0) ** .7
        out[i] = got / max(all_, 1e-9)
    return out


def ellipsoids(ss):
    """(middles, half sizes, axes) of the stones as single ellipsoids: for rays and for solids.py."""
    q = [one_ellipsoid(s.half, s.planes) for s in ss]
    return np.array([s.at + s.turn @ m[0] for s, m in zip(ss, q)]), np.array([m[1] for m in q]), np.array([s.turn for s in ss])


def heap(screen, step=.0035) -> Mesh:
    """Every stone of a tank as one mesh: points `step` metres apart."""
    from aquarium.tools.scene_glb import smooth
    ss = stones(screen)
    c, r, M = ellipsoids(ss)
    parts, count = {k: [] for k in ("p", "f", "n", "col", "uv0", "uv1", "own")}, 0
    for i, s in enumerate(ss):
        size = float(np.cbrt(s.half.prod()))
        back = 1.35 if s.at[2] < -.42 else 1.0                                   # further off, a little coarser
        D, F, uv = _cube(max(12, int(np.pi / 2 * size / (step * back))))
        P = D * _reach(D, s.half, s.planes)[:, None]
        h, hollow, scar = relief(P, s.seed, size)
        P = P + D * h[:, None]                                                    # along the ray from the middle: near enough the normal
        W = P @ s.turn.T + s.at
        nor = smooth(W, F)
        rng = np.random.default_rng(s.seed + 1)
        slow = N.fbm(W * 9 + rng.uniform(-9, 9, 3), 3, 5)
        quick = N.fbm(W * 60 + 3, 3, 9)
        thick = .40 + 1.35 * rng.beta(1.2, 1.2)                                             # how grown over this stone is
        patch = N.fbm(W * 26 + rng.uniform(-9, 9, 3), 3, 7)                        # blotches a few centimetres across, where fish have grazed and where not
        algae = N.smoothstep(-.45, .62, nor[:, 1] + .55 * slow + .30 * patch) * thick * (.34 + .66 * N.smoothstep(-.42, .40, .5 * slow + patch + .55 * quick))
        algae = np.clip(algae + .35 * hollow * N.smoothstep(-.3, .5, nor[:, 1]), 0, 1) * (1 - .55 * scar * (rng.random() < .5))
        brown = np.clip(N.smoothstep(.45, -.65, nor[:, 1] + .30 * slow) * rng.uniform(.35, 1.0) + .55 * hollow + .25 * scar, 0, 1)
        bed = SAND[0] + (SAND[1] - SAND[0]) * np.clip(-W[:, 2] / TANK["d"], 0, 1)
        dust = N.smoothstep(.75, .98, nor[:, 1] + .2 * quick) * .35 + N.smoothstep(.022, .0, W[:, 1] - bed + .01 * slow) * .6
        if (W[:, 1] - bed).max() < .010:                                              # a chip all but under the sand
            continue
        parts["p"].append(W), parts["f"].append(F + count), parts["n"].append(nor), parts["own"].append(np.full(len(W), i)), parts["uv0"].append(uv * size)
        parts["uv1"].append(np.tile([rng.random(), rng.beta(2.2, 1.8)], (len(W), 1)))
        parts["col"].append(np.stack([algae, brown, 1 - .8 * hollow, np.clip(dust, 0, 1)], 1))
        count += len(W)
    q = {k: np.concatenate(v) for k, v in parts.items()}
    # light is slow: reckon it on every eighth point or so and spread it to its neighbours
    pick = np.arange(0, count, 7)
    lit = _open(q["p"][pick], q["n"][pick], spiral(72), c, r * .985, M, q["own"][pick], np.array(SAND), TANK["d"], .16)
    full = np.empty(count)
    from scipy.spatial import cKDTree
    for i in range(len(ss)):
        mine, all_ = np.flatnonzero(q["own"][pick] == i), np.flatnonzero(q["own"] == i)
        if not len(all_):
            continue
        t = cKDTree(np.concatenate([q["p"][pick][mine], .05 * q["n"][pick][mine]], 1))
        d, j = t.query(np.concatenate([q["p"][all_], .05 * q["n"][all_]], 1), k=4)
        w = 1 / (d + .002) ** 2
        full[all_] = (lit[mine][j] * w).sum(1) / w.sum(1)
    q["col"][:, 2] *= .10 + .90 * full
    q["col"][:, 0] *= N.smoothstep(.22, .62, full)                                # algae wants light
    q["col"][:, 1] = np.clip(q["col"][:, 1] + .25 * N.smoothstep(.6, .25, full), 0, 1)
    keep = q["p"][q["f"]][:, :, 1].max(1) > .004                                 # what is under the bed is not drawn
    return Mesh(q["p"], q["f"][keep], q["n"], np.clip(q["col"], 0, 1), q["uv0"], q["uv1"])


def sand(screen, step=.006) -> Mesh:
    """The bed: it climbs to the back, lies in low swells, is banked up against the stones' feet and dug out a little beside some of them."""
    from aquarium.tools.scene_glb import smooth
    ss = stones(screen)
    nx, nz = int(TANK["w"] / step), int(TANK["d"] / step)
    X, Z = np.meshgrid(np.linspace(-TANK["w"] / 2, TANK["w"] / 2, nx + 1), np.linspace(-TANK["d"], 0, nz + 1))
    q = np.stack([X, 0 * X, Z], -1)
    Y = SAND[0] + (SAND[1] - SAND[0]) * -Z / TANK["d"] + .0060 * N.fbm(q * 5, 3, 3) * N.smoothstep(0, -.05, Z) + .0011 * N.fbm(q * 45, 3, 4)
    near = np.full(X.shape, 1.0)
    P = np.stack([X, Y, Z], -1).reshape(-1, 3)
    for s in ss:
        d = np.linalg.norm(s.at - P, axis=1)
        k = d < s.half.max() + .10
        if not k.any():
            continue
        L = (P[k] - s.at) @ s.turn
        n = np.linalg.norm(L, axis=1)
        gap = n - _reach(L / np.maximum(n, 1e-9)[:, None], s.half, s.planes)
        at = near.reshape(-1)
        at[k] = np.minimum(at[k], np.maximum(gap, 0))
    bank = np.exp(-near / .020) * (.010 + .010 * N.fbm(q * 11 + 5, 2, 8))
    pit = -.006 * np.exp(-(((near - .035) / .020) ** 2)) * N.smoothstep(.05, .30, N.fbm(q * 7 + 9, 2, 6))
    Y = Y + (bank + pit) * N.smoothstep(0, -.02, Z)
    X, Y, Z, near = (np.concatenate([q, q[-1:]]) for q in (X, Y, Z, near))          # and down behind the glass: its edge as one sees it there
    Y[-1], Z[-1], nz = -.004, .0, nz + 1
    P = np.stack([X, Y, Z], -1).reshape(-1, 3)
    j = np.arange((nx + 1) * (nz + 1)).reshape(nz + 1, nx + 1)
    a, b, c, d = j[:-1, :-1].ravel(), j[:-1, 1:].ravel(), j[1:, 1:].ravel(), j[1:, :-1].ravel()
    F = np.concatenate([np.stack([a, d, c], 1), np.stack([a, c, b], 1)])
    nor = smooth(P, F)
    nor[-(nx + 1):] = nor[-2 * (nx + 1):-(nx + 1)] = np.array([0, .5, .866])            # the grains against the glass are lit from above like the rest, not a wall
    c_, r_, M_ = ellipsoids(ss)
    lit = _open(P, nor, spiral(72), c_, r_, M_, np.full(len(P), -1), np.array([-1.0, -1.0]), TANK["d"], .22)
    dirt = np.clip(np.exp(-near.reshape(-1) / .012) * .6 + .25 * N.smoothstep(.1, .4, N.fbm(P * 16, 3, 12)), 0, 1)
    lit = np.maximum(lit, .30)                                                   # a point of the sand under a stone sees nothing, and would draw black teeth round its foot
    col = np.stack([dirt * 0, dirt, lit, 0 * lit + 1], 1)
    return Mesh(P, F, nor, col, np.stack([P[:, 0], P[:, 2]], 1), np.zeros((len(P), 2)) + .5)


# ------------------------------------------------------------------------------------------------------------------------- the tiled skins

def _periodic(n):
    u = (np.arange(n) + .5) / n
    X, Y = np.meshgrid(u, u)
    return np.stack([X, Y, 0 * X + .5], -1)


def tile_stone(n=2048, across=.5):
    """Granular river stone, `across` metres a side, its edges meeting: (colour, linear; slopes and hollows). Buff ground, clear and white grains, dark flecks, small pits."""
    q = _periodic(n)
    f = lambda per, o, seed: N.fbm(q * per, o, seed, period=per)      # noqa: E731
    broad, mid, fine = f(5, 4, 1), f(26, 3, 2), f(170, 2, 3)
    grain, _ = N.worley(q * 230, 4, period=230)                                 # grains about 2 mm across
    second, _ = N.worley(q * 110, 9, period=110)
    r = N.perlin(q * 230, 11, period=230)
    fleck = N.smoothstep(.30, .16, second) * N.smoothstep(.05, .25, N.perlin(q * 60, 12, period=60))
    white = N.smoothstep(.36, .16, grain) * N.smoothstep(.02, .22, r)
    pit = N.smoothstep(.34, .10, second) * N.smoothstep(.16, .34, N.perlin(q * 48 + .3, 14, period=48))
    own, lean = pit, N.perlin(q * 24, 61, period=24)                              # some pits drawn out into slots of 3 mm, this way or that: the tile lies the same way on every stone, so none may run far
    for k in (3, 6, 9):
        k = k * n // 2048
        pit = np.maximum(pit, .95 * np.roll(own, (k, 2 * k), (0, 1)) * N.smoothstep(.10, .22, lean))
        pit = np.maximum(pit, .95 * np.roll(own, (2 * k, -k), (0, 1)) * N.smoothstep(-.10, -.22, lean))
    blotch, speck = f(14, 3, 51), N.perlin(q * 128, 52, period=128)
    ground = np.array([.50, .415, .290]) * (1 + .24 * broad + .30 * mid + .34 * blotch + .30 * fine + .30 * speck)[..., None]
    ground = ground * (1 + np.stack([.12 * mid + .10 * blotch, .02 * broad, -.16 * mid - .22 * blotch], -1))
    c = ground + (np.array([.95, .92, .86]) - ground) * (.85 * white)[..., None]
    c = c + (np.array([.085, .070, .060]) - c) * (.62 * fleck)[..., None]
    rust = N.smoothstep(.18, .42, f(9, 4, 21)) * .45
    c = c + (np.array([.40, .235, .105]) - c) * rust[..., None]
    h = .00090 * mid + .00075 * fine + .00030 * speck + .00030 * (.5 - grain) - .0016 * pit + .0011 * broad      # metres
    c = c * (1 - .55 * pit)[..., None]
    return np.clip(c, 0, 1), _slopes(h, across / n, np.clip(1 - .9 * pit + 120 * np.minimum(h, 0), 0, 1))


def tile_sand(n=1024, across=.20):
    """Pale coarse sand, `across` metres a side: grains near a millimetre, a few dark and a few tan ones."""
    q = _periodic(n)
    grain, far = N.worley(q * 190, 31, period=190)
    big, _ = N.worley(q * 74, 33, period=74)
    tone = N.perlin(q * 190, 34, period=190)
    dark = N.smoothstep(.30, .18, big) * N.smoothstep(.22, .34, N.perlin(q * 74, 35, period=74))
    c = np.array([.80, .755, .665]) * (1 + .30 * tone + .10 * N.fbm(q * 6, 3, 36, period=6) - .30 * N.smoothstep(.25, .6, grain))[..., None]
    c = c + (np.array([.42, .32, .20]) - c) * (N.smoothstep(.20, .40, tone) * .30)[..., None]
    c = c + (np.array([.12, .10, .09]) - c) * (.45 * dark)[..., None]
    h = .00045 * (1 - N.smoothstep(0, .7, grain)) + .0006 * N.fbm(q * 12, 3, 37, period=12)
    return np.clip(c, 0, 1), _slopes(h, across / n, np.clip(1.15 - .8 * grain, 0, 1))


def _slopes(h, texel, hollow):
    """(rise to the right, rise downwards, how open): slopes of -2..2 as 0..1."""
    sx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * texel)
    sy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * texel)
    return np.stack([np.clip(.5 + .25 * sx, 0, 1), np.clip(.5 + .25 * sy, 0, 1), hollow], -1)


def maps() -> dict:
    """Both tiles as bytes, kept: {"stone": (colour sRGB, relief), "sand": (...)}."""
    from aquarium.tools import scene_film

    def make():
        from aquarium.tools.assets_gltf import linear_to_srgb
        out = {}
        for name, (c, s) in (("stone", tile_stone()), ("sand", tile_sand())):
            out[f"{name}_BC"], out[f"{name}_R"] = (np.clip(linear_to_srgb(c), 0, 1) * 255 + .5).astype(np.uint8), (s * 255 + .5).astype(np.uint8)
        return out
    return scene_film.kept("cichlid_rock_maps", make, __file__)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("settle", "maps", "reseat", "fit"))
    ap.add_argument("where", nargs="*", help="of reseat: the screen, the stone's number, x and z back from the glass")
    ap.add_argument("--quick", action="store_true", help="fewer points and shorter falls: to try a plan")
    a = ap.parse_args()
    if a.what == "settle":
        return settle(a.quick)
    if a.what == "fit":
        return fit()
    if a.what == "reseat":
        return reseat(a.where[0], int(a.where[1]), float(a.where[2]), float(a.where[3]))
    from PIL import Image

    from aquarium.tools import scene_glb as GLB
    for k, v in maps().items():
        Image.fromarray(v).save(GLB.folder("cichlid") / f"T_Cichlid_{k.split('_')[0].capitalize()}_{k.split('_')[1]}.png")
    print("maps written")


if __name__ == "__main__":
    main()
