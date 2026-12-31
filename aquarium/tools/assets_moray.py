"""The moray's front half: a laced (honeycomb) moray, Gymnothorax favagineus, about 1.1 m long; snout to 60 cm. The rest is never out.

    python -m aquarium.tools.assets_moray --out <folder>          writes <folder>/moray/moray.glb

The cast's mesh contract: nose -Z, back +Y, the animal's right +X, 1 m from the snout (z = -0.5) to the cut end; three textures. Outline in
centimetres on the living animal, measured on side-on photographs (Wikimedia Commons, G. favagineus: files "...176980188", "...15680964",
"...15674192", "...2.jpg"), the head 14 cm from the snout to the gill opening, 6.5 cm across. Vertex colour R: how much of the lower jaw's turn a
vertex takes (Shaders/moray_move.hlsl); G thin fin edge; B eye. The two sides are not each other's mirror: a moray's lace never is.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree

from aquarium.service.world.moray import FRONT_M, HINGE
from aquarium.tools import noise as N
from aquarium.tools.assets_gltf import srgb_to_linear, write_glb
from aquarium.tools.assets_surface import Part, Skin, bake, frame, mesh, pack, unit

CM = 100 * FRONT_M                      # the mesh is 1 long: so many cm on the animal
CORNER, CORNER_Y = HINGE[0] * CM / 100, HINGE[1] * CM / 100
GILL = HINGE[2] * CM / 100, HINGE[3] * CM / 100
EYE = (2.95, 0.98, 0.43)                # behind the snout, height, radius, cm
FIN_X = 7.4                             # where the fin along the back begins
step = N.smoothstep


def curve(*p):
    """Through (x, y) in cm; close to the snout x runs as a square, which rounds it."""
    a = np.array(p, float)
    f = PchipInterpolator(np.sqrt(a[:, 0]), a[:, 1])
    return lambda x: f(np.sqrt(np.clip(x, 0, CM)))


TOP = curve((0, -0.10), (0.10, 0.28), (0.4, 0.68), (0.9, 1.00), (1.7, 1.32), (2.9, 1.82), (4.2, 2.55), (5.6, 3.26), (7.4, 3.84), (9.5, 4.02), (12, 3.86), (16, 3.62), (24, 3.55), (60, 3.3))
BOTTOM = curve((0, -0.62), (0.10, -0.92), (0.4, -1.22), (0.9, -1.48), (1.7, -1.72), (2.9, -2.10), (4.2, -2.56), (5.6, -3.02), (7.4, -3.52), (9.5, -3.84), (12, -3.86), (16, -3.62), (24, -3.5), (60, -3.2))
HALF = curve((0, 0.0), (0.10, 0.44), (0.4, 0.80), (0.9, 1.02), (1.7, 1.24), (2.9, 1.62), (4.2, 2.10), (5.6, 2.62), (7.4, 3.08), (9.5, 3.24), (12, 3.16), (16, 2.92), (24, 2.78), (60, 2.5))
LIP = curve((0, -0.30), (0.4, -0.27), (1.5, -0.34), (3, -0.52), (4.6, -0.60), (CORNER, CORNER_Y), (8.5, -0.45), (12, -0.1), (20, 0), (60, 0))


def section(x, a):
    """The skin at x cm behind the snout and an angle a from the back (0) by the animal's right (+) or left (-) to the belly (pi)."""
    t, b, w = TOP(x), BOTTOM(x), HALF(x)
    m = b + 0.50 * (t - b)
    c, s = np.cos(a), np.sin(a)
    k = np.where(c > 0, 1.0 + 0.30 * step(1.2, 5, x) - 0.12 * step(9, 14, x), 0.92)     # the nape is a ridge of muscle, the throat is full
    y = m + np.where(c > 0, t - m, m - b) * np.sign(c) * np.abs(c) ** 1.0
    z = w * np.sign(s) * np.abs(s) ** k
    z = z * (1 + 0.07 * np.exp(-(((x - EYE[0]) / 0.75) ** 2) - (((y - EYE[1] - 0.35) / 0.40) ** 2)))        # the brow over the eye
    z = z * (1 - 0.05 * np.exp(-(((x - 1.9) / 0.6) ** 2) - (((y - 0.55) / 0.5) ** 2)))                     # and the hollow before it
    return z, y


def lip_angle(x):
    """Where round the body the line of the mouth runs."""
    t, b = TOP(x), BOTTOM(x)
    m = b + 0.50 * (t - b)
    d = LIP(x) - m
    return np.arccos(np.clip(np.where(d > 0, d / np.maximum(t - m, 1e-6), d / np.maximum(m - b, 1e-6)), -0.999, 0.999))


def xs(u):
    return CM * np.clip(u, 0, 1) ** 1.75


def lower_x(x):
    """The lower jaw ends a little behind the upper."""
    return x + 0.16 * (1 - step(0.0, 1.6, x))


def model(across, y, x):
    return np.stack([across / CM, y / CM, x / CM - 0.5], -1)


def cm(P):
    """(behind the snout, height, to the right), cm."""
    return (P[..., 2] + 0.5) * CM, P[..., 1] * CM, P[..., 0] * CM


def upper(u, v):
    x = xs(u)
    a = lip_angle(x) * (1 - 2 * v)                          # v runs down in the picture: from the right lip over the back to the left one
    return model(*section(x, a), x)


def lower(u, v):
    x = xs(u)
    L = lip_angle(x)
    a = -L - (2 * math.pi - 2 * L) * v                      # from the left lip under the throat to the right one
    z, y = section(x, a)
    return model(z, y, lower_x(x))


def jaw(x, y):
    """How much of the jaw's turn: all before the corner, less and less round behind it, nothing along the line of the mouth."""
    dx, dy = x - CORNER, y - CORNER_Y
    round_ = np.arctan2(np.maximum(-dy, 0) + 1e-6, dx)      # 0 straight back from the corner .. pi forward along the lip
    return np.clip(np.where(x < CORNER - 1e-6, step(0.10, 0.62, round_ / math.pi), step(0.10, 0.62, round_ / math.pi) * (1 - step(0.5, 7.0, dx))), 0, 1)


DEEP = CORNER + 2.6                                         # the throat's end


def mouth(roof: bool):
    def surf(u, v):
        x = DEEP * np.clip(u, 0, 1) ** 1.75
        xl = np.minimum(x, CORNER)
        z, _ = section(x, lip_angle(x))
        inside = 1 - 0.75 * step(CORNER - 0.3, DEEP, x)
        s = 1 - 2 * v
        close = 1 - step(CORNER - 1.2, DEEP, x)
        rise = (np.maximum(1 - s * s, 0) ** 0.55) * step(0.0, 0.8, x)
        room = np.minimum(0.62 * (TOP(xl) - LIP(xl)), 0.75) if roof else np.minimum(0.62 * (LIP(xl) - BOTTOM(xl)), 0.80)
        y = LIP(x) + (1 if roof else -1) * rise * room * close
        if not roof:                                        # the tongue's low ridge
            y = y + 0.30 * np.exp(-((s / 0.30) ** 2)) * step(0.8, 2.5, x) * close
        return model(z * inside * s * (-1 if roof else 1), y, x if roof else lower_x(x))
    return surf


# ---------------------------------------------------------------------------------------------------- the lace

def seeds(rng):
    """The dark spots' middles, all over the skin and the fin, each with its own size (cm): small on the snout and the lips, larger behind."""
    P = []
    for f, much in ((upper, 60000), (lower, 60000), (fin, 16000)):
        u, v = rng.random(much), rng.random(much)
        d = 1e-3
        a = np.linalg.norm(np.cross((f(np.minimum(u + d, 1), v) - f(u, v)) / d, (f(u, np.minimum(v + d, 1)) - f(u, v)) / d), axis=-1)
        P.append(f(u, v)[rng.random(much) < a / a.max()])
    P = np.concatenate(P) * CM
    P = P[rng.permutation(len(P))]
    size = spot(P)
    kept, r = [], []
    grid: dict = {}
    for p, s in zip(P, size):
        c = tuple((p // 1.6).astype(int))
        near = [k for i in (-1, 0, 1) for j in (-1, 0, 1) for m in (-1, 0, 1) for k in grid.get((c[0] + i, c[1] + j, c[2] + m), ())]
        if all(((kept[k] - p) ** 2).sum() > (0.80 * 0.5 * (s + r[k])) ** 2 for k in near):
            grid.setdefault(c, []).append(len(kept))
            kept.append(p); r.append(s)
    return np.array(kept), np.array(r)


def spot(P):
    x, y = P[..., 2] + 0.5 * CM, P[..., 1]
    return 0.50 + 0.70 * step(1.0, 9.5, x) - 0.14 * step(-0.5, -2.5, y) * step(12, 6, x) + 0.10 * step(14, 22, x)


class Lace:
    """Near-black spots that press against each other, with pale lines between them; here and there two or three have run together."""

    def __init__(self, seed: int):
        rng = np.random.default_rng(seed)
        self.p, self.r = seeds(rng)
        self.tree = cKDTree(self.p)
        self.group = np.arange(len(self.p))
        d, k = self.tree.query(self.p, 7)
        for i in rng.permutation(len(self.p))[: len(self.p) // 6]:
            j = k[i, 1 + rng.integers(3)]
            if self.group[i] == i and self.group[j] == j:
                self.group[j] = i
        self.each = rng.random(len(self.p))

    def __call__(self, P):
        """(0 in a spot .. 1 on a line, the spot's own chance)."""
        q = P.reshape(-1, 3) * CM
        q = q + 0.16 * N.fbm3(q * 1.3, 1, 5)
        d, k = self.tree.query(q, 9)
        r = self.r[k]
        d = d / r
        o = np.argsort(d, 1)
        d, k, r = (np.take_along_axis(a, o, 1) for a in (d, k, r))
        own = self.group[k[:, 0]]
        other = np.where(self.group[k] == own[:, None], 9.0, d)
        gap = (np.partition(other, 1, axis=1)[:, 0] - d[:, 0]) * r[:, 0]        # cm to the line, about twice over
        corner = np.partition(other, 1, axis=1)[:, 1] - np.partition(other, 1, axis=1)[:, 0]
        gap = gap - 0.10 * np.clip(1 - corner / 0.22, 0, 1) * np.minimum(r[:, 0], 1)                    # the spots' corners are round
        return gap.reshape(P.shape[:-1]), self.each[own].reshape(P.shape[:-1])


# ---------------------------------------------------------------------------------------------------- the fin along the back

def fin_height(x):
    h = PchipInterpolator([FIN_X, 7.9, 8.8, 10.2, 12.0, 15, 24, CM], [0, 0.55, 1.45, 2.25, 2.62, 2.62, 2.45, 2.2])
    return np.where(x > FIN_X, h(np.clip(x, FIN_X, CM)), 0)


def fin(u, v):
    x = FIN_X + (CM - FIN_X) * u ** 1.3
    b = 1 - v                                               # 0 at the back, 1 at the fin's edge
    h = fin_height(x)
    y = TOP(x) - 0.45 + b * (h + 0.45)
    wave = 0.16 * b * b * np.sin(x * 0.62 + 0.8) + 0.05 * b * np.sin(x * 2.3 + 2 * b)
    return model(wave * step(0.2, 1.5, h), y, np.minimum(x + 0.55 * b * h * (1 - u), CM))


# ---------------------------------------------------------------------------------------------------- colours

DARK, WARM = srgb_to_linear(np.array([34, 25, 22]) / 255), srgb_to_linear(np.array([62, 42, 32]) / 255)
PALE, CREAM = srgb_to_linear(np.array([236, 233, 216]) / 255), srgb_to_linear(np.array([226, 218, 176]) / 255)
FLESH, GULLET = srgb_to_linear(np.array([150, 120, 116]) / 255), srgb_to_linear(np.array([44, 24, 26]) / 255)


def mix(a, b, k):
    k = np.asarray(k)[..., None]
    return a * (1 - k) + b * k


def skin(lace: Lace, part: str):
    def paint(u, v, P):
        x, y, z = cm(P)
        gap, each = lace(P)
        wide = 0.045 + 0.070 * step(0.8, 8.5, x) + 0.050 * step(0, -2.2, y) * step(16, 9, x) * step(2, 7, x)
        line = 1 - step(wide, wide + 0.05 + 0.05 * step(1, 8, x), gap)
        q = np.stack([x, y, z], -1)
        soft, fine = N.fbm(q * 0.5, 3, 3), N.fbm(q * 5.0, 3, 8)
        pale = mix(PALE, CREAM, np.clip(0.15 + 0.6 * step(-1.0, 3.5, y) * step(4, 16, x) + 0.3 * soft + (0.35 if part == "fin" else 0), 0, 1))
        pale = pale * (0.86 + 0.16 * fine)[..., None]
        blot = np.clip(0.30 + 0.5 * soft + 0.7 * (each - 0.5) + 0.35 * step(0.55, 0.05, gap), 0, 1)
        dark = mix(DARK, WARM, blot) * (0.85 + 0.35 * fine)[..., None]
        col = mix(dark, pale, line)
        height = np.zeros(x.shape) + 0.004 * fine
        shade = np.ones(x.shape)
        if part != "fin":
            # long folds in the slack skin of the throat and cheek, where the gill basket swells
            loose = step(5.5, 8.5, x) * (1 - step(15, 21, x)) * step(1.2, -1.2, y)
            fold = np.sin(2 * math.pi * (y * 1.15 + 0.35 * N.fbm(np.stack([x * 0.22, y * 0.5, z * 0.4], -1), 2, 21)))
            crease = np.clip(-fold - 0.35, 0, 1) / 0.65
            height = height - 0.055 * loose * crease
            shade = shade * (1 - 0.38 * loose * crease)
            # fine rings round the neck
            height = height - 0.010 * np.clip(np.sin(2 * math.pi * (x * 1.9 + 0.8 * soft)), 0, 1) ** 3 * step(9, 14, x)
            # the gill's opening: a dark hole, its front rim raised
            gx, gy = x - GILL[0], y - GILL[1]
            hole = np.hypot(gx / 0.52, gy / 0.34)
            col = mix(col, DARK * 0.35, 1 - step(0.85, 1.25, hole))
            stain = np.exp(-((hole / 2.6) ** 2)) * 0.45
            col = mix(col, DARK, stain * (1 - 0.5 * line))
            height = height + 0.10 * np.exp(-(((hole - 1.45) / 0.40) ** 2)) - 0.10 * (1 - step(0.6, 1.2, hole))
            # the lips: a smooth pale edge, darker in the crack of the mouth
            lipline = np.abs(y - LIP(np.minimum(x, CORNER)))
            before = 1 - step(CORNER - 0.1, CORNER + 0.5, x)
            shade = shade * (1 - 0.80 * np.exp(-((lipline / 0.11) ** 2)) * before)
            height = height + 0.045 * np.exp(-(((lipline - 0.20) / 0.13) ** 2)) * before
            crack = np.exp(-((lipline / 0.10) ** 2)) * step(CORNER - 0.1, CORNER + 0.3, x) * (1 - step(CORNER + 0.8, CORNER + 2.4, x))
            shade, height = shade * (1 - 0.6 * crack), height - 0.05 * crack
            # pores along the jaws, the nostril before the eye, the eye's rim
            for px, py, pr in [(0.75 + 0.72 * k, LIP(0.75 + 0.72 * k) + 0.34, 0.045) for k in range(5)] + [(0.95 + 0.8 * k, LIP(0.95 + 0.8 * k) - 0.42, 0.05) for k in range(5)] \
                    + [(EYE[0] - 0.42, EYE[1] + 0.42, 0.075)]:
                pit = np.exp(-(((x - px) ** 2 + (y - py) ** 2) / pr ** 2))
                shade, height = shade * (1 - 0.7 * pit), height - 0.02 * pit
            ring = np.hypot(x - EYE[0], y - EYE[1]) / EYE[2]
            height = height + 0.06 * np.exp(-(((ring - 1.18) / 0.16) ** 2))
            shade = shade * (1 - 0.6 * np.exp(-(((ring - 0.98) / 0.12) ** 2)))
        else:
            b = 1 - v
            ray = np.cos(2 * math.pi * (x * 1.55 - 0.6 * b))
            height = height + 0.012 * ray * step(0.15, 0.5, b)
            shade = shade * (0.93 + 0.07 * ray)
            col = mix(col, pale * 0.95, step(0.965, 0.995, b))
            col = col * (1 - 0.25 * (1 - step(0.0, 0.22, b)))[..., None]
        shade = shade * (0.90 + 0.10 * step(-3.5, 1, y))
        return Skin(col * shade[..., None], rough=np.clip(0.44 + 0.06 * fine - 0.05 * line, 0.3, 0.7), metal=0.0, height=height / CM, occlusion=np.clip(shade, 0, 1))
    return paint


def flesh(lace: Lace, roof: bool):
    def paint(u, v, P):
        x, y, z = cm(P)
        s = np.abs(1 - 2 * v)
        fine = N.fbm(np.stack([x, y, z], -1) * 2.5, 3, 31)
        deep = np.clip(step(0.6, 5.2, x) + 0.55 * (1 - step(0.45, 0.95, s)), 0, 1)
        gap, _ = lace(P)
        rim = step(0.86, 0.97, s) * (1 - step(CORNER - 1.0, CORNER, x))
        col = mix(FLESH, GULLET, deep) * (0.9 + 0.35 * fine)[..., None]
        col = mix(col, mix(DARK, PALE, 1 - step(0.12, 0.22, gap)), 0.8 * rim)
        dark = 1 - 0.93 * step(1.2, 6.2, x)
        folds = 0.02 * np.sin(2 * math.pi * (1 - 2 * v) * 4) * (1 - rim)
        return Skin(col * (dark * (1 - 0.35 * (1 - step(0.3, 0.9, s))))[..., None], rough=0.38, height=folds / CM)
    return paint


# ---------------------------------------------------------------------------------------------------- eyes, nostrils, teeth

def side(x, y):
    """How far out the skin is at a height."""
    a = np.linspace(0.02, math.pi - 0.02, 400)
    z, h = section(np.full(a.shape, x), a)
    return float(np.interp(-y, -h, z))


def eye(right: int) -> Part:
    ex, ey, er = EYE
    e = 0.12
    c = np.array([side(ex, ey), ey, ex])
    az = unit(np.array([side(ex + e, ey) - side(ex - e, ey), 0, 2 * e]))
    ay = unit(np.array([side(ex, ey + e) - side(ex, ey - e), 2 * e, 0]))
    out = unit(np.cross(ay, az))
    out = out if out[0] > 0 else -out
    ay = unit(np.cross(az, out)); ay = ay if ay[1] > 0 else -ay

    def disc(u, v):
        px, py = 2 * u - 1, 1 - 2 * v
        return px * np.sqrt(1 - py * py / 2), py * np.sqrt(1 - px * px / 2)

    def surf(u, v):
        dx, dy = disc(u, v)
        r = np.minimum(np.hypot(dx, dy), 1)
        dome = 0.50 * er * np.sqrt(np.maximum(1 - (0.98 * r) ** 2, 0)) - 0.20 * er
        q = c + 1.05 * er * (dx[..., None] * az * -right + dy[..., None] * ay) + dome[..., None] * out
        return model(q[..., 0] * right, q[..., 1], q[..., 2])

    def paint(u, v, P):
        dx, dy = disc(u, v)
        r, a = np.hypot(dx, dy) * 1.05, np.arctan2(dy, dx)
        streak = N.fbm(np.stack([np.cos(a) * 7, np.sin(a) * 7, r * 2.5], -1), 3, 7)
        iris = mix(srgb_to_linear(np.array([138, 124, 106]) / 255), srgb_to_linear(np.array([96, 82, 74]) / 255), step(0.50, 0.68, r + 0.05 * streak))
        iris = mix(iris, srgb_to_linear(np.array([104, 98, 92]) / 255), step(0.80, 0.93, r)) * (1 + 0.4 * streak)[..., None]
        black = 1 - step(0.40, 0.45, r)
        col = iris * (1 - black)[..., None] + 0.004 * black[..., None]
        return Skin(col * (1 - 0.6 * step(0.95, 1.05, r))[..., None], rough=0.08)
    return Part("eye", surf, paint, (12, 12), (2.1 * er / CM, 2.1 * er / CM), mask=lambda u, v: (0.0, 0.0, 1.0), detail=2.0)


def cone(name, at, way, length, r0, r1, colour, w: float, cells=(6, 3)) -> Part:
    """A small cone or tube: u round it, v from its tip down. at, way: across, height, behind the snout, cm."""
    at, way = np.array(at, float), unit(np.array(way, float))
    a = unit(np.cross(way, [0.3, 0.2, 1.0])); b = np.cross(way, a)

    def surf(u, v):
        t = 2 * math.pi * u
        r = np.where(v < 1e-6, 0.0 if r1 < 0.01 else r1, r1 + (r0 - r1) * v)
        q = at + way * (length * (1 - v))[..., None] + r[..., None] * (np.cos(t)[..., None] * a + np.sin(t)[..., None] * b)
        return model(q[..., 0], q[..., 1], q[..., 2])

    def normal(u, v, n):
        t = 2 * math.pi * u
        return np.cos(t)[..., None] * a + np.sin(t)[..., None] * b + 0.2 * way + 0 * n
    paint = lambda u, v, P: Skin(mix(colour[0], colour[1], v), rough=0.3)      # noqa: E731
    return Part(name, surf, paint, cells, (0.5 / CM, max(length, 0.3) / CM), mask=lambda u, v: (w, 0.0, 0.0), normal=normal)


def small_things() -> list[Part]:
    out, white, tube = [], (np.array([.80, .78, .70]), np.array([.45, .38, .32])), (PALE * 0.55, DARK * 3)
    for s in (1, -1):
        out.append(cone("nostril", (s * 0.42, 0.22, 0.22), (s * 0.45, 0.25, -0.85), 0.30, 0.085, 0.060, tube, 0.0, (8, 3)))
        for x, h in ((0.55, 0.20), (0.95, 0.27), (1.75, 0.17), (2.2, 0.19), (3.1, 0.12), (3.9, 0.10)):
            z, _ = section(np.array(x), lip_angle(np.array(x)))
            out.append(cone("fang", (s * float(z) * 0.86, float(LIP(x)) + 0.10, x), (-s * 0.12, -1, 0.28), h + 0.10, 0.055, 0.004, white, 0.0, (5, 2)))
        for x, h in ((0.70, 0.24), (1.35, 0.19), (1.9, 0.12), (2.75, 0.14)):
            z, _ = section(np.array(x), lip_angle(np.array(x)))
            out.append(cone("tooth", (s * float(z) * 0.80, float(LIP(x)) - 0.10, float(lower_x(np.array(x)))), (-s * 0.10, 1, 0.28), h + 0.08, 0.050, 0.004, white, 1.0, (5, 2)))
    return out


def parts(seed: int = 3) -> list[Part]:
    lace = Lace(seed)
    nose = lambda f: (lambda u, v, n: _nose(u, n, f))          # noqa: E731
    red = lambda f: (lambda u, v: (jaw(*cm(f(u, v))[:2]), 0.0, 0.0))        # noqa: E731
    out = [Part("upper", upper, skin(lace, "body"), (110, 34), (1.0, 12.5 / CM), normal=nose(-0.2)),
           Part("lower", lower, skin(lace, "body"), (110, 34), (1.0, 12.5 / CM), mask=red(lower), normal=nose(-0.6)),
           Part("fin", fin, skin(lace, "fin"), (80, 5), ((CM - FIN_X) / CM, 2.9 / CM), mask=lambda u, v: (0.0, 0.25 * step(0.6, 1.0, 1 - v), 0.0),
                thick=lambda u, v: (0.30 * (1 - (1 - v)) ** 1.3 + 0.035) / CM),
           eye(1), eye(-1)]
    for roof in (True, False):
        s = mouth(roof)
        weight = (lambda u, v: (0.0, 0.0, 0.0)) if roof else (lambda u, v, s=s: (1 - step(CORNER, DEEP + 1.5, cm(s(u, v))[0]), 0.0, 0.0))
        out.append(Part("roof" if roof else "floor", s, flesh(lace, roof), (22, 12), (DEEP / CM, 4.0 / CM), mask=weight, detail=0.7))
    return out + small_things()


def _nose(u, n, drop):
    k = (1 - step(0.0, 0.10, u))[..., None]
    return n * (1 - k) + unit(np.array([0, drop, -1.0])) * k * 1.0 + 1e-9


def outward(ps) -> None:
    """The kit takes u x v as the outside; a part that runs the other way round would be inside out."""
    for p in ps:
        u, v = np.meshgrid(np.linspace(0.2, 0.8, 5), np.linspace(0.2, 0.8, 5))
        P, Pu, Pv, _ = frame(Part(p.name, p.surf, p.paint, p.cells, p.size), u, v)
        n = np.cross(Pv, Pu)
        x, y, z = cm(P)
        mid = {"roof": np.array([0, -9, 0]), "floor": np.array([0, 9, 0])}.get(p.name)
        if p.name in ("upper", "lower"):
            want = np.stack([z, y, 0 * x], -1)
        elif p.name in ("roof", "floor"):
            want = np.broadcast_to(mid, P.shape)
        elif p.name == "eye":
            want = np.stack([z, 0 * y, 0 * x], -1)
        else:
            continue
        print(p.name, "outwards" if (n * want).sum() > 0 else "INSIDE OUT")


def build(out: Path, w: int = 2048, h: int = 1024) -> Path:
    ps = parts()
    outward(ps)
    density = pack(ps, w, h, pad=5)
    base, normal, orm = bake(ps, w, h, ground=tuple(DARK))
    m = mesh(ps, w, h)
    f = out / "moray" / "moray.glb"
    size = write_glb(f, "moray", m["verts"], m["faces"], m["normals"], m["uv"], m["colours"], base=base, normal=normal, orm=orm)
    base.save(out / "moray_base.png")
    print(f"{len(m['faces'])} faces, {density / CM:.0f} texels a cm along the skin, {size / 1e6:.1f} MB: {f}")
    return f


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--size", type=int, default=2048)
    a = ap.parse_args()
    build(a.out, a.size, a.size // 2)
