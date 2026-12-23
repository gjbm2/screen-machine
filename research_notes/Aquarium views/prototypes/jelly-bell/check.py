"""Is the ring formula right, how fast is each part, does it stay sane? check.py [animals]. See bell.py."""
import sys
import time

import numpy as np

from bell import add_ring, ring_flow
from world import World


def slow(r, z, a, G, core, n=20000):
    """The same water summed round the ring, piece by piece (Rosenhead-Moore kernel)."""
    t = (np.arange(n) + 0.5) * 2 * np.pi / n
    d3 = (r * r + a * a - 2 * a * r * np.cos(t) + z * z + core * core) ** 1.5
    c = G / (4 * np.pi) * 2 * np.pi / n * a
    return c * (z * np.cos(t) / d3).sum(), c * ((a - r * np.cos(t)) / d3).sum()


def best(f, n=15):
    b = 1e9
    for _ in range(n):
        t = time.perf_counter(); f(); b = min(b, time.perf_counter() - t)
    return b


if __name__ == "__main__":
    a, G, core = 0.06, 0.004, 0.012
    worst = 0.0
    pts = np.random.default_rng(0).uniform(-0.2, 0.2, (3, 200)).astype(np.float32)
    u = np.zeros_like(pts)
    add_ring(pts[0], pts[1], pts[2], u[0], u[1], u[2], np.array([0, 0, 0, 0, 1, 0, a, G, core], np.float32))
    top = 0.0
    for k in range(200):
        x, y, z = pts[:, k].astype(float)
        r = np.hypot(x, z)
        o, w = slow(r, y, a, G, core)
        o2, w2 = ring_flow(r, y, a, G, core)
        top = max(top, np.hypot(o, w))
        worst = max(worst, abs(o - o2), abs(w - w2), abs(u[1, k] - w), abs((u[0, k] * x + u[2, k] * z) / r - o))
    print(f"ring formula against the sum: worst error {100 * worst / top:.2f} % of the top speed")

    n = 20000
    P = np.random.default_rng(1).uniform(-0.3, 0.3, (3, n)).astype(np.float32); U = np.zeros_like(P)
    g = np.array([0, 0, 0, 0, 1, 0, a, G, core], np.float32)
    print(f"one ring at one point: {1e9 * best(lambda: add_ring(P[0], P[1], P[2], U[0], U[1], U[2], g)) / n:.2f} ns")

    A = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    w = World(A, D=(0.10, 0.2), spread=(1.4, 0.6, 0.45))
    t = []
    for k in range(60 * 10):
        s = time.perf_counter(); w.step(); t.append(time.perf_counter() - s)
    t = np.sort(np.array(t[120:])) * 1e3
    print(f"{A} animals, {w.X.shape[2]} strand points each: best {t[0]:.2f}, middle {t[len(t) // 2]:.2f}, worst twentieth {t[int(len(t) * .95)]:.2f} ms a step")
    for name, part in (("bells and bodies", 1), ("rings", 2), ("strands", 4)):
        print(f"  {name}: best pair of frames {1e3 * best(lambda: (w.step(parts=part), w.step(parts=part)), 60) / 2:.2f} ms a frame")
    len_ = np.linalg.norm(np.diff(w.X[:, :, :14], axis=2), axis=1)
    print(f"  strands stretched by at most {100 * (len_ / w.seg[:, :1] - 1).max():.3f} %; finite {np.isfinite(w.X).all()}; "
          f"rises {100 * (w.vel * w.R[:, 1]).sum(1).mean():.2f} cm/s")

    # what it takes: steps four times too long, muscles three times too strong, all on one side
    w = World(6, seed=9, D=(0.10, 0.2)); w.S[:, 0] = 3; w.S[:, 2] = 0.9; w.S[:, 1] = 0.3
    for k in range(60 * 20):
        w.step(dt=1 / 15)
    print(f"abused for {60 * 20} long steps: finite {np.isfinite(w.X).all() and np.isfinite(w.q).all()}, fastest body {100 * np.linalg.norm(w.vel, axis=1).max():.0f} cm/s, "
          f"sharpest joint {np.degrees(np.abs(w.q)).max():.0f} deg")
