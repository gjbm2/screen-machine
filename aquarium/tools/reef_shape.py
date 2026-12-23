"""The reef's rock and sand as distance functions, from the masses in aquarium/scene/reef.yaml.

``Rock.field(p)`` is metres to the rock, negative inside. Spurs and heads are melted together, then the surface is pushed out
in lumps of three sizes, stepped into shelves, and cut by caves and worm holes. It is close to a true distance near the
surface only; reef_mesh.py measures the real one.
"""
from __future__ import annotations

import math

import numpy as np
import yaml
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

from aquarium.tools import noise as N
from aquarium.tools.common import AQ

BAND = 0.42            # no layer of detail moves the surface further than this


def load_spec() -> dict:
    return yaml.safe_load((AQ / "scene" / "reef.yaml").read_text())


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


class Cells:
    """Distance to the two nearest of a jittered lattice of points: Worley noise, by tree rather than by cell."""

    def __init__(self, cell: float, lo, hi, rng):
        axes = [np.arange(a - 2 * cell, b + 2 * cell, cell) for a, b in zip(lo, hi)]
        g = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)
        self.cell, self.tree = cell, cKDTree(g + rng.uniform(-0.45, 0.45, g.shape) * cell)
        self.size = rng.uniform(0.55, 1.15, len(g))

    def lumps(self, p: np.ndarray) -> np.ndarray:
        """0 in the creases to about 1 on top of a lump."""
        d, i = self.tree.query(p, k=2)
        d /= self.cell
        dome = np.sqrt(np.clip(1 - (d[:, 0] / 0.85) ** 2, 0, 1))
        crease = N.smoothstep(0.0, 0.22, d[:, 1] - d[:, 0])
        return dome * self.size[i[:, 0]] * (0.35 + 0.65 * crease)


class Rock:
    LO, HI = np.array([-14.5, -2.2, -26.5]), np.array([14.5, 1.8, 0.5])

    def __init__(self, spec: dict):
        self.spec = spec
        rng = np.random.default_rng(spec["seed"])
        self.layers = [(h, Cells(c, self.LO, self.HI, rng)) for c, h in spec["detail"]["lumps"]]

    def mass(self, p: np.ndarray) -> np.ndarray:
        """The big shapes alone."""
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        out = np.full(p.shape[:-1], 9.0)
        for s in self.spec["spurs"]:
            line = np.array(s["line"], float)
            best_d, best_y, best_w = np.full(x.shape, 1e9), np.zeros(x.shape), np.zeros(x.shape)
            for a, b in zip(line[:-1], line[1:]):
                ab = b[[0, 2]] - a[[0, 2]]
                t = np.clip(((x - a[0]) * ab[0] + (z - a[2]) * ab[1]) / (ab @ ab), 0, 1)
                d = np.hypot(x - a[0] - t * ab[0], z - a[2] - t * ab[1])
                w = a[3] + t * (b[3] - a[3])
                near = d - w < best_d - best_w
                best_d, best_w = np.where(near, d, best_d), np.where(near, w, best_w)
                best_y = np.where(near, a[1] + t * (b[1] - a[1]), best_y)
            r = 0.45 * best_w                                     # rounded shoulders; the foot spreads a little
            side = best_d - best_w * (1 + 0.10 * np.clip(best_y - y, 0, 2)) + r
            top = y - best_y + r + 0.35 * (best_d / best_w) ** 2 * r
            out = smin(out, np.hypot(np.maximum(side, 0), np.maximum(top, 0)) + np.minimum(np.maximum(side, top), 0) - r, 0.25)
        for h in self.spec["heads"]:
            r = np.array(h["r"], float)
            q = p - np.array(h["at"], float)
            k0, k1 = np.linalg.norm(q / r, axis=-1), np.linalg.norm(q / r ** 2, axis=-1)
            out = smin(out, k0 * (k0 - 1) / np.maximum(k1, 1e-6), 0.22)
        return out

    GRID = 0.1

    def _coarse(self):
        """The melted masses and the warp, on a world-aligned grid: smooth, so interpolating them costs nothing."""
        if not hasattr(self, "_grid"):
            n = np.round((self.HI - self.LO) / self.GRID).astype(int) + 1
            g = np.stack(np.meshgrid(*[lo + self.GRID * np.arange(k) for lo, k in zip(self.LO, n)], indexing="ij"), -1)
            warp = 0.22 * N.fbm3(g / 1.3, 2, 31)
            self._grid = np.concatenate([self.mass(g + warp)[..., None], warp], -1).astype(np.float32)
        return self._grid

    def field(self, p: np.ndarray, fine: bool = True) -> np.ndarray:
        """p: (N, 3)."""
        g = self._coarse()
        at = ((p - self.LO) / self.GRID).T
        d, *warp = [map_coordinates(g[..., k], at, order=1, mode="nearest") for k in range(4)]
        warp = np.stack(warp, -1)
        near = (d > -BAND) & (d < BAND)
        if near.any():
            d[near] = self._detail(p[near], warp[near], d[near], fine)
        for c in self.spec["caves"]:
            r = np.array(c["r"], float)
            q = (p + 0.8 * warp - np.array(c["at"], float)) / r
            d = np.maximum(d, (1 - np.linalg.norm(q, axis=-1)) * r.min())
        return d

    def _detail(self, p, warp, d, fine):
        det = self.spec["detail"]
        for (height, cells), k in zip(self.layers, (0.5, 0.35, 0.3)):
            if fine or height > 0.05:
                d = d - height * (cells.lumps(p + k * warp) - 0.45)
        sh = det["shelf"]
        level = (p[:, 1] + 1.6 * warp[:, 1] + 0.10 * p[:, 0]) / sh["spacing"]
        step = level - np.floor(level)
        out = N.smoothstep(0.35, 0.8, step) * (1 - N.smoothstep(0.88, 1.0, step)) - 0.35
        d = d - sh["depth"] * out * N.smoothstep(-0.15, 0.25, N.fbm(p / 1.7, 1, 47))
        if fine:
            h = det["holes"]
            q = p / h["cell"]
            tube = np.hypot(N.perlin(q, 61), N.perlin(q, 62)) * h["cell"] * 0.8
            d = np.maximum(d, (h["radius"] - tube) * 1.2)
            d = d - 0.014 * N.perlin(p / 0.05, 71)
        return d


class Sand:
    """Height of the sand: long swells, a bank against the rock, ripples that die out against it."""

    def __init__(self, spec: dict, rock_distance):
        self.s, self.rock_distance = spec["sand"], rock_distance

    def height(self, x: np.ndarray, z: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(height, distance to the rock at sand level, ripple 0 trough to 1 crest)."""
        s = self.s
        q = np.stack([x, np.zeros_like(x), z], -1)
        base = s["y"] + s["relief"] * 1.6 * N.fbm(q / 2.0, 3, 81)
        gap = np.clip(self.rock_distance(np.stack([x, base, z], -1)), 0, 4)
        base = base + s["bank"] * np.exp(-gap / 0.30) * (0.55 + 0.9 * N.fbm(q / 0.7, 2, 82) + 0.2)
        r = s["ripple"]
        a = math.radians(r["heading_deg"])
        w = 0.35 * N.fbm(q / 0.9, 2, 83) + 0.05 * N.fbm(q / 0.18, 2, 85)
        ph = (x * math.cos(a) + z * math.sin(a) + w) / r["spacing"]
        t = ph - np.floor(ph)
        ripple = np.where(t < 0.62, t / 0.62, (1 - t) / 0.38)     # long up-stream face, short lee
        ripple = ripple * ripple * (3 - 2 * ripple)
        calm = N.smoothstep(0.08, 0.55, gap) * (0.45 + 0.9 * N.smoothstep(-0.25, 0.25, N.fbm(q / 1.4, 2, 84)))
        return base + r["height"] * calm * (ripple - 0.5) + 0.006 * N.fbm(q / 0.06, 2, 86), gap, ripple * calm


def sun_dir(spec: dict) -> np.ndarray:
    """Unit vector towards the sun, under water."""
    e, a = math.radians(spec["sun"]["elevation_deg"]), math.radians(spec["sun"]["azimuth_deg"])
    return np.array([math.cos(e) * math.sin(a), math.sin(e), -math.cos(e) * math.cos(a)])
