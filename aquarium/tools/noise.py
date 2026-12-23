"""Vectorised 3D noise for the procedural assets: Perlin gradient noise, fBm and Worley (cellular) distance.

Deterministic for a seed. Inputs are float arrays of shape (..., 3); outputs drop the last axis. ``period`` (an
integer number of cells) makes a pattern tile, for textures that wrap.
"""
from __future__ import annotations

import numpy as np

_G = np.array([[1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0], [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1],
               [0, 1, 1], [0, -1, 1], [0, 1, -1], [0, -1, -1]], dtype=np.float64)


def _perm(seed: int) -> np.ndarray:
    p = np.random.default_rng(seed).permutation(256)
    return np.concatenate([p, p]).astype(np.int64)


def _hash(perm, ix, iy, iz):
    return perm[(perm[(perm[ix & 255] + iy) & 255] + iz) & 255]


def perlin(p: np.ndarray, seed: int = 0, period: int | None = None) -> np.ndarray:
    perm = _perm(seed)
    p = np.asarray(p, dtype=np.float64)
    i0 = np.floor(p).astype(np.int64)
    f = p - i0
    w = f * f * f * (f * (f * 6 - 15) + 10)
    out = 0.0
    for dz in (0, 1):
        for dy in (0, 1):
            for dx in (0, 1):
                c = i0 + np.array([dx, dy, dz])
                if period:
                    c = c % period
                g = _G[_hash(perm, c[..., 0], c[..., 1], c[..., 2]) % 12]
                d = f - np.array([dx, dy, dz])
                v = np.sum(g * d, axis=-1)
                wx = w[..., 0] if dx else 1 - w[..., 0]
                wy = w[..., 1] if dy else 1 - w[..., 1]
                wz = w[..., 2] if dz else 1 - w[..., 2]
                out = out + v * wx * wy * wz
    return out


def fbm(p: np.ndarray, octaves: int = 4, seed: int = 0, lac: float = 2.0, gain: float = 0.5,
        period: int | None = None) -> np.ndarray:
    total, amp, norm, freq = 0.0, 1.0, 0.0, 1.0
    for o in range(octaves):
        per = int(period * freq) if period else None
        total = total + amp * perlin(np.asarray(p) * freq, seed + 17 * o, per)
        norm += amp
        amp *= gain
        freq *= lac
    return total / norm


def fbm3(p: np.ndarray, octaves: int = 3, seed: int = 0) -> np.ndarray:
    """A vector of three independent fBm fields: a domain warp."""
    return np.stack([fbm(p, octaves, seed + 101 * k) for k in range(3)], axis=-1)


def _cellhash(c: np.ndarray, seed: int) -> np.ndarray:
    """A point in [0,1)^3 per integer cell (..., 3)."""
    h = (c[..., 0] * 73856093) ^ (c[..., 1] * 19349663) ^ (c[..., 2] * 83492791) ^ (seed * 2654435761)
    h = h.astype(np.uint64)
    out = []
    for k in range(3):
        h = (h ^ (h >> np.uint64(13))) * np.uint64(0x5bd1e995) + np.uint64(k * 0x9E3779B9)
        h = h & np.uint64(0xFFFFFFFF)
        out.append((h & np.uint64(0xFFFFFF)).astype(np.float64) / float(0x1000000))
    return np.stack(out, axis=-1)


def worley(p: np.ndarray, seed: int = 0, period: int | None = None, jitter: float = 0.9) -> tuple[np.ndarray, np.ndarray]:
    """(F1, F2): the distances to the nearest and second-nearest feature point, in cell units."""
    p = np.asarray(p, dtype=np.float64)
    i0 = np.floor(p).astype(np.int64)
    f1 = np.full(p.shape[:-1], 9.0)
    f2 = np.full(p.shape[:-1], 9.0)
    for dz in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                c = i0 + np.array([dx, dy, dz])
                ch = c % period if period else c
                fp = c + 0.5 + jitter * (_cellhash(ch, seed) - 0.5)
                d = np.linalg.norm(fp - p, axis=-1)
                f2 = np.where(d < f1, f1, np.minimum(f2, d))
                f1 = np.minimum(f1, d)
    return f1, f2


def cells(x: np.ndarray, y: np.ndarray, seed: int = 0, jitter: float = 0.8) -> tuple[np.ndarray, np.ndarray]:
    """Worley in the plane: (distance to the nearest point, a random 0..1 for that point)."""
    ix, iy = np.floor(x), np.floor(y)
    best, pick = np.full(np.shape(x), 9.0), np.zeros(np.shape(x))
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            h = _cellhash(np.stack([ix + dx, iy + dy, ix * 0], -1).astype(np.int64), seed)
            d = np.hypot(ix + dx + 0.5 + jitter * (h[..., 0] - 0.5) - x, iy + dy + 0.5 + jitter * (h[..., 1] - 0.5) - y)
            pick = np.where(d < best, h[..., 2], pick)
            best = np.minimum(best, d)
    return best, pick


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)
