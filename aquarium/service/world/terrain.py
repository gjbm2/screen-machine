"""The reef as the animals feel it: metres to the nearest rock and the way out, and the places they live at.

``reef_sdf.npz`` (``dist`` [nx, ny, nz], ``origin`` of its first sample, ``cell``; world metres, negative inside) and
``reef.json``'s ``features`` come from the reef builder. Without them, a stand-in with the same shape.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np

SAND_Y, SURFACE_Y = -1.2, 3.0
log = logging.getLogger("aquarium.world")


class Terrain:
    def __init__(self, dist: np.ndarray, origin, cell: float, features: list[dict]):
        d = np.asarray(dist, np.float32)
        gx, gy, gz = np.gradient(d, cell)
        self.field = np.stack([d, gx, gy, gz], -1).reshape(-1, 4)
        self.dist = d.reshape(-1).astype(float)
        self.shape, self.origin, self.cell = np.array(d.shape), np.asarray(origin, float).reshape(3), float(cell)
        self.stride = np.array([d.shape[1] * d.shape[2], d.shape[2], 1])
        self.corners = np.array([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)]) @ self.stride
        self.features = [{"kind": f["kind"], "pos": np.array(f["pos"], float), "radius": float(f.get("radius", 0.5))}
                         for f in features]

    @classmethod
    def load(cls, scene_dir: Path) -> "Terrain":
        sdf, scene = Path(scene_dir) / "reef_sdf.npz", Path(scene_dir) / "reef.json"
        try:
            features = json.loads(scene.read_text())["features"]
            with np.load(sdf) as z:
                return cls(z["dist"], z["origin"], float(z["cell"]), features)
        except (OSError, KeyError, ValueError) as e:
            log.warning("no reef in %s (%s: %s): the animals use the stand-in", scene_dir, type(e).__name__, e)
            return stand_in()

    def _cell(self, p):
        """(the eight weights, where the eight corners are in the field, beyond the grid) of p (..., 3)."""
        q = (p - self.origin) / self.cell
        i = np.minimum(np.maximum(q, 0).astype(np.int64), self.shape - 2)
        f = q - i
        x, y, z = f[..., 0], f[..., 1], f[..., 2]
        X, Y, Z = 1 - x, 1 - y, 1 - z
        a, b, c, d = X * Y, X * y, x * Y, x * y
        w = np.stack([a * Z, a * z, b * Z, b * z, c * Z, c * z, d * Z, d * z], -1)
        return w, (i @ self.stride)[..., None] + self.corners, ((q < 0) | (q > self.shape - 1)).any(-1)

    def sample(self, p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(metres to rock, unit direction out of it) at p (..., 3). Beyond the grid: open water over sand."""
        w, at, out = self._cell(p)
        v = (w[..., None, :] @ self.field.take(at, axis=0))[..., 0, :]
        d, n = v[..., 0], v[..., 1:]
        if out.any():
            d = np.where(out, p[..., 1] - SAND_Y, d)
            n = np.where(out[..., None], (0.0, 1.0, 0.0), n)
        return d, n / (np.sqrt((n * n).sum(-1, keepdims=True)) + 1e-6)

    def distance(self, p: np.ndarray) -> np.ndarray:
        """``sample`` without the direction, in a third to a half of the time: for whoever only asks how far."""
        w, at, out = self._cell(p)
        d = (w * self.dist.take(at)).sum(-1)
        return np.where(out, p[..., 1] - SAND_Y, d) if out.any() else d

    def to_height(self, p: np.ndarray, h, steps: int = 5) -> np.ndarray:
        """Move points straight off or towards the rock until they are h from it."""
        for _ in range(steps):
            d, n = self.sample(p)
            p = p + n * np.clip(h - d, -0.4, 0.4)[..., None]
        return p

    def clear(self, a: np.ndarray, b: np.ndarray, room: float, looks: int = 7) -> np.ndarray:
        """Whether the straight ways from a (3,) or (n, 1, 3) to each b (m, 3) keep room from the rock, the ends apart."""
        t = np.linspace(0.12, 0.9, looks).reshape(-1, *[1] * max(2, a.ndim))
        return (self.distance(a + (b - a) * t) > room).all(0)

    def homes(self, kinds: list[str], n: int, seen, apart: float, used: list) -> list[dict]:
        """n places for groups of a species, apart if there are enough: the kinds in order of preference, those in the
        windows first; of one kind, those with fewest ``used`` places (already lived at) near them, then the nearest."""
        lived_at = lambda f: sum(np.linalg.norm(f["pos"] - u) < 1.0 for u in used)      # noqa: E731
        found = [(k, f) for k, kind in enumerate(kinds) for f in self.features if f["kind"] == kind]
        if not found:
            found = [(0, f) for f in self.features if f["kind"] in ("crest", "bommie")] or [
                (0, {"kind": "crest", "pos": np.array([-0.8, 0.6, -3.4]), "radius": 1.2})]
        found.sort(key=lambda kf: (not seen(kf[1]["pos"][None], -0.2)[0], kf[0], lived_at(kf[1]),
                                   -kf[1]["pos"][2]))
        kept: list[dict] = []
        for _, f in found:
            if all(np.linalg.norm(f["pos"] - g["pos"]) > apart for g in kept):
                kept.append(f)
        found = kept
        return [found[i % len(found)] for i in range(n)]

    def cloud(self, rng, centre, radius: float, n: int, low: float, high: float, gap: float,
              under: bool = False) -> np.ndarray:
        """n points over the coral round centre, thickest close to it, about gap apart; under: below centre instead, in
        front of the wall."""
        kept = np.zeros((0, 3))
        for _ in range(12):
            m = 40 * n
            p = centre + rng.uniform(-1, 1, (m, 3)) * np.array([radius, radius * 0.8 + (0 if under else high), radius])
            d, up = self.sample(p)
            r = np.hypot(p[:, 0] - centre[0], p[:, 2] - centre[2]) / radius
            chance = np.exp(-(d - low) / (0.3 * (high - low) + 1e-3)) * np.clip(1.25 - r, 0, 1)
            ok = (d > low) & (d < high) & (rng.random(m) < chance) & (p[:, 2] < -0.6) & (p[:, 1] < SURFACE_Y - 0.4)
            ok &= (p[:, 1] < centre[1]) if under else (up[:, 1] > 0.15)
            for q in p[ok]:
                if len(kept) == n:
                    return kept
                if not len(kept) or ((kept - q) ** 2).sum(1).min() > gap * gap:
                    kept = np.vstack([kept, q])
            gap *= 0.85                                       # crowded: let them closer
        if not len(kept):
            kept = self.to_height(np.asarray(centre, float)[None], low)
        return kept[np.arange(n) % len(kept)]


def stand_in() -> Terrain:
    """The composition of art-direction.md section 3, in lumps: hero bommie left of centre with a table coral, a sand
    groove, a lower spur to the right, a back spur with a gap in it."""
    cell = 0.1
    lo, hi = np.array([-13.0, -1.9, -25.0]), np.array([13.0, 2.6, 0.2])
    n = np.ceil((hi - lo) / cell).astype(int) + 1
    g = np.stack(np.meshgrid(*[lo[a] + cell * np.arange(n[a], dtype=np.float32) for a in range(3)], indexing="ij",
                             sparse=False), -1).astype(np.float32)
    x, y, z = g[..., 0], g[..., 1], g[..., 2]
    d = y - (SAND_Y + 0.06 * np.sin(1.3 * x + 0.4 * z) * np.sin(0.9 * z))
    lumps = [  # x, y, depth, half sizes
        (-0.9, -0.55, 3.5, 1.15, 1.15, 1.2), (-1.7, -0.5, 4.3, 1.1, 1.3, 1.1), (-3.4, -0.8, 3.0, 1.6, 1.0, 1.6),
        (-3.6, -0.7, 5.6, 2.0, 1.4, 1.8), (-7.5, -0.7, 5.0, 3.0, 1.4, 3.0), (-1.9, -1.3, 1.1, 1.2, 0.45, 0.55),
        (0.35, 0.02, 3.6, 0.72, 0.09, 0.7),                                             # the table
        (2.9, -1.0, 4.4, 1.1, 0.65, 0.9), (3.9, -0.9, 6.4, 1.6, 1.1, 1.6), (4.4, -0.7, 9.0, 2.2, 1.2, 2.0),
        (7.6, -0.9, 6.0, 2.4, 1.2, 2.5), (-4.5, -0.8, 13.5, 4.8, 1.7, 1.8), (-0.6, -0.9, 13.0, 1.8, 1.3, 1.5),
        (5.8, -0.8, 14.0, 3.6, 1.9, 1.9), (-9.5, -0.6, 12.0, 3.5, 2.0, 3.5), (10.5, -0.6, 12.0, 3.2, 1.9, 3.5),
        (-3.5, -0.4, 20.5, 2.6, 2.0, 1.8), (4.0, -1.2, 22.0, 6.0, 1.2, 2.0)]
    for cx, cy, dep, rx, ry, rz in lumps:
        q = g - np.array([cx, cy, -dep], np.float32)
        r = np.array([rx, ry, rz], np.float32)
        k0, k1 = np.sqrt(((q / r) ** 2).sum(-1)), np.sqrt(((q / (r * r)) ** 2).sum(-1))
        e = k0 * (k0 - 1) / np.maximum(k1, 1e-4)
        h = np.clip(0.5 + 0.5 * (d - e) / 0.12, 0, 1)
        d = d * (1 - h) + e * h - 0.12 * h * (1 - h)
    d = d - 0.05 * np.sin(4.3 * x + z) * np.sin(3.9 * y + 1) * np.sin(4.1 * z)            # knobbles
    place = lambda kind, x, y, dep, r: {"kind": kind, "pos": [x, y, -dep], "radius": r}   # noqa: E731
    return Terrain(d, lo, cell, [
        place("crest", -1.0, 0.6, 3.6, 1.3), place("bommie", -0.8, 0.45, 3.4, 1.2), place("staghorn", 2.9, -0.35, 4.4, 1.0),
        place("bommie", 3.8, 0.15, 6.4, 1.4), place("ledge", 0.45, -0.35, 3.5, 0.6), place("ledge", 2.4, -0.7, 5.6, 0.8),
        place("staghorn", -3.2, 0.25, 3.1, 1.1), place("crest", 4.3, 0.5, 8.8, 1.8), place("station", 1.5, -0.75, 3.9, 0.4),
        place("anemone", 0.05, -0.75, 2.45, 0.18), place("sand", 0.9, -1.2, 3.0, 0.9), place("sand", 0.8, -1.2, 7.5, 1.4),
        place("gap", 1.5, 0.2, 12.5, 1.2), place("blue", 2.2, 1.2, 9.0, 3.0), place("blue", -1.5, 1.7, 8.0, 3.0)])
