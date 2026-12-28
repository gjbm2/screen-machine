"""Where on each TV's curved panel every point of the penguins' pool is seen: a table the lens shader reads (penguins_lens.hlsl), so each point the
engine draws costs it eight texel reads and one Newton step (none in shadows and for the bubbles and specks), not a whole solve (28 Dec: the solve in every vertex pass took the P4000 from 14 to 27 ms).

The table is the converged solve (Fermat: the way light takes from the point through the glass to the viewer's eye is the shortest in time) for points
given by their straight line from the eye: atan of its sideways and upward slope (each over +-TMAX), and sqrt of its depth behind the TV's face (to SMAX).
Both TVs' panels and eyes are the same about their own middles, so one table serves both. Each texel holds the place on the glass, (x, y) from the
panel's middle, room metres; NZ slices of NX x NY, TX to a row of the picture. 192 x 128 x 32 against the full solve, in px of a 2560-wide picture:
with the shader's one Newton step median 0.000, p90 0.02, p99 0.18; the table alone median 0.18, p90 1.6 (shadows, bubbles, specks). The old shader's
own solve: p99 12.7 px, its misses at the edge.

    python -m aquarium.tools.penguins_lens            # makes <workspace>/assets/penguins/lens.exr when the window's numbers changed
"""
from __future__ import annotations

import hashlib
import json
import sys

import numpy as np

NX, NY, NZ, TX = 192, 128, 32, 8
TMAX, SMAX = float(np.radians(88.0)), 16.0
N = 1.333


class Panel:
    """The panel's shape and the solve, in numpy: the shader's own sums."""

    def __init__(self, window: dict, tv: list, eye: list):
        self.A, self.B = tv[2] / 2, tv[3] / 2
        self.D, self.P, self.Q, self.RIM = window["depth"], window["roll"], window.get("corner", 2.0), window.get("rim_deep", 0.0)
        self.pillow = window.get("form") == "pillow"
        self.E = np.asarray(eye, float)
        self.M = np.array([self.E[0], tv[1]])

    def glass(self, q):
        rel = q - self.M
        u = np.maximum(np.abs(rel) / [self.A, self.B], 1e-6)
        if self.pillow:                                  # aquarium/service/world/penguins_set.panel, form "pillow"
            r = u.max(-1)
            on = r < 1
            g = 1 - np.minimum(u, 1) ** self.P
            zx = np.where(on, self.D * g[..., 1] * self.P * u[..., 0] ** (self.P - 1) / self.A * np.sign(rel[..., 0]), 0)
            zy = np.where(on, self.D * g[..., 0] * self.P * u[..., 1] ** (self.P - 1) / self.B * np.sign(rel[..., 1]), 0)
            return np.where(on, -self.D * g[..., 0] * g[..., 1], 0) - self.RIM, zx, zy, r
        r = (u[..., 0] ** self.Q + u[..., 1] ** self.Q) ** (1 / self.Q)
        k = self.P * np.maximum(r, 1e-4) ** (self.P - self.Q) * self.D
        out = r >= 1
        z = np.where(out, -self.RIM, -self.D * (1 - np.minimum(r, 1) ** self.P) - self.RIM)
        zx = np.where(out, 0, k * u[..., 0] ** (self.Q - 1) / self.A * np.sign(rel[..., 0]))
        zy = np.where(out, 0, k * u[..., 1] ** (self.Q - 1) / self.B * np.sign(rel[..., 1]))
        return z, zx, zy, r

    def inside(self, q):
        return self.M + (q - self.M) * np.minimum(1, 0.999 / np.maximum(self.glass(q)[3], 1e-6))[..., None]

    def g3(self, q):
        return np.concatenate([q, self.glass(q)[0][..., None]], -1)

    def time(self, q, p):
        g = self.g3(q)
        return np.linalg.norm(g - self.E, axis=-1) + N * np.linalg.norm(g - p, axis=-1)

    def grad(self, q, p):
        z, zx, zy, _ = self.glass(q)
        g = np.concatenate([q, z[..., None]], -1)
        u = _unit(g - self.E) + N * _unit(g - p)
        return np.stack([u[..., 0] + u[..., 2] * zx, u[..., 1] + u[..., 2] * zy], -1)

    def solve(self, p, march=30, newton=12, halve=6, fd=1e-4):
        """The place on the glass (room metres x, y) each point p (n, 3) is seen through, converged."""
        E = self.E
        d = _unit(p - E)
        o = E + (p - E) * (E[2] / (E[2] - p[..., 2]))[..., None]
        t = np.zeros(len(p))
        for _ in range(march):
            q = o + t[:, None] * d
            z, zx, zy, _ = self.glass(q[..., :2])
            slope = d[..., 2] - (zx * d[..., 0] + zy * d[..., 1])
            t = np.maximum(t - (q[..., 2] - z) / np.minimum(slope, -1e-3), 0)
        xy = self.inside((o + t[:, None] * d)[..., :2])
        for _ in range(newton):
            g0, t0 = self.grad(xy, p), self.time(xy, p)
            hx = (self.grad(xy + [fd, 0], p) - g0) / fd
            hy = (self.grad(xy + [0, fd], p) - g0) / fd
            a, b, c = hx[..., 0], 0.5 * (hx[..., 1] + hy[..., 0]), hy[..., 1]
            det = a * c - b * b
            ok = (a > 0) & (det > 1e-12)
            st = np.where(ok[:, None], -np.stack([c * g0[..., 0] - b * g0[..., 1], a * g0[..., 1] - b * g0[..., 0]], -1) / np.maximum(det, 1e-12)[:, None], -0.05 * g0)
            st *= np.minimum(1, 0.15 / np.maximum(np.linalg.norm(st, axis=-1), 1e-12))[:, None]
            m = np.ones(len(p))
            for _ in range(halve):
                m = np.where(self.time(self.inside(xy + st * m[:, None]), p) > t0, m * 0.5, m)
            xy = self.inside(xy + st * m[:, None])
        return xy

    def table(self) -> np.ndarray:
        """(NY * NZ / TX, NX * TX, 4): the atlas, slice k at tile (k % TX, k // TX); R, G the place on the glass from the panel's middle."""
        tx = (np.arange(NX) / (NX - 1) * 2 - 1) * TMAX
        ty = (np.arange(NY) / (NY - 1) * 2 - 1) * TMAX
        s = np.maximum((np.arange(NZ) / (NZ - 1)) ** 2 * SMAX, 1e-3)
        S, TY, TXX = np.meshgrid(s, ty, tx, indexing="ij")
        h = self.E[2] + S
        p = np.stack([self.E[0] + np.tan(TXX) * h, self.E[1] + np.tan(TY) * h, -S], -1).reshape(-1, 3)
        G = (self.solve(p) - self.M).reshape(NZ, NY, NX, 2)
        rows = NZ // TX
        atlas = np.zeros((rows * NY, TX * NX, 4), np.float32)
        for k in range(NZ):
            y, x = (k // TX) * NY, (k % TX) * NX
            atlas[y:y + NY, x:x + NX, :2] = G[k]
        return atlas


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-5)


def numbers() -> dict:
    """What the shader needs to read the table."""
    return {"PL_NX": NX, "PL_NY": NY, "PL_NZ": NZ, "PL_TX": TX, "PL_TMAX": TMAX, "PL_SMAX": SMAX}


def make(force: bool = False):
    """lens.exr beside the scene's other maps, made again only when the window, the TV or the eye changed (a stamp beside it)."""
    from aquarium.tools import penguins_spec as PS
    from aquarium.tools import scene_glb as G
    from aquarium.tools.home_reef_engine import exr
    from aquarium.service.world import base
    window, tv, eye = base.read("penguins")["window"], PS.tvs()[0], PS.eyes()[0]
    out = G.folder("penguins") / "lens.exr"
    stamp = out.with_suffix(".json")
    shape = {k: window.get(k, 0.0) for k in ("form", "depth", "roll", "corner", "rim_deep")}             # the glass's shape only: not its seal, nor its words
    key = hashlib.sha1(json.dumps([shape, tv, eye, NX, NY, NZ, TX, TMAX, SMAX], sort_keys=True, default=str).encode()).hexdigest()
    if not force and out.exists() and stamp.exists() and json.loads(stamp.read_text()).get("key") == key:
        return out
    exr(out, Panel(window, tv, eye).table())
    stamp.write_text(json.dumps({"key": key}))
    print("lens table:", out)
    return out


if __name__ == "__main__":
    make("--force" in sys.argv)
