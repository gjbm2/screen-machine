"""The reef's rock and sand through the real windows, in about a minute and without Unreal: for composing reef.yaml.

    SM_DEPLOYMENT=... taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.reef_sketch [--grown] [--out sketch.png]

Rays against the distance functions (reef_shape.py): no corals, plain colours, the water by distance. Prints each window's shares of open
sand and of sea surface. --grown walks the built distance grid instead (layout.py's, AQ_DRAFT's if set), with the corals as the animals feel them.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from aquarium.tools.common import draft, renders, workspace
from aquarium.tools.reef_mesh import SOLID, SOLID_HI, SOLID_LO, Distance
from aquarium.tools.reef_shape import Rock, Sand, load_spec, sun_dir, windows

FAR = 24.0


def march(origin: np.ndarray, d: np.ndarray, dist, far: float = FAR, steps: int = 220) -> tuple[np.ndarray, np.ndarray]:
    """(metres along each ray to the first surface, whether there is one)."""
    t, live = np.zeros(len(d)), np.arange(len(d))
    hit = np.zeros(len(d), bool)
    for _ in range(steps):
        s = dist(origin[live] + t[live, None] * d[live])
        done = s < 0.004 + 0.0012 * t[live]
        hit[live[done]] = True
        t[live[~done]] += np.clip(0.7 * s[~done], 0.008, 0.5)
        live = live[~done]
        live = live[t[live] < far]
        if not len(live):
            break
    return t, hit


def rough(rock: Rock):
    """The framework's distance grid (reef_mesh.py) from every second sample: a quarter of a minute."""
    n = np.round((SOLID_HI - SOLID_LO) / SOLID).astype(int) // 2 + 1
    ax = [SOLID_LO[k] + 2 * SOLID * np.arange(n[k]) for k in range(3)]
    d = np.stack([rock.field(np.stack(np.meshgrid(x, ax[1], ax[2], indexing="ij"), -1).reshape(-1, 3), fine=False).reshape(n[1:]) for x in ax[0]])
    d = np.where(d > 0, ndimage.distance_transform_edt(d > 0), -ndimage.distance_transform_edt(d <= 0)) * 2 * SOLID
    return lambda p: ndimage.map_coordinates(d, ((p - SOLID_LO) / (2 * SOLID)).T, order=1, mode="nearest")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--grown", action="store_true")
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    spec = load_spec()
    rock, sun, water = Rock(spec), sun_dir(spec), spec["water"]
    rock.GRID = 0.16                                         # coarse masses are enough here
    if a.grown:
        from aquarium.service.world.terrain import Terrain
        grid = Terrain.load(workspace() / draft("scene"))
        with np.load(workspace() / "assets" / draft("framework") / "surface.npz") as z:
            coarse = Distance(z["distance"])
    else:
        coarse = rough(rock)
    sand = Sand(spec, coarse)
    # the sand's height on a fine grid: asking for it at every step of every ray is slow
    ax, az = np.arange(-15, 15.01, 0.06), np.arange(-27, 0.61, 0.06)
    H = sand.height(*(g.ravel() for g in np.meshgrid(ax, az, indexing="ij")))[0].reshape(len(ax), len(az))

    def ground(p):
        i = np.clip(((p[:, 0] + 15) / 0.06).astype(int), 0, len(ax) - 1)
        k = np.clip(((p[:, 2] + 27) / 0.06).astype(int), 0, len(az) - 1)
        return p[:, 1] - H[i, k]

    def dist(p):
        near = coarse(p)
        if a.grown:
            return np.minimum(grid.distance(p), ground(p))
        close = near < 0.12
        near[close] = np.clip(rock.field(p[close]), near[close] - 0.12, near[close] + 0.12)
        return np.minimum(near, 0.8 * ground(p))

    def smooth(p):
        return np.minimum(coarse(p), 0.8 * ground(p))
    shots = []
    n = a.width, a.width * 9 // 16
    for w in windows():
        u, v = (g.ravel()[:, None] for g in np.meshgrid((np.arange(n[0]) + .5) / n[0], 1 - (np.arange(n[1]) + .5) / n[1]))
        o = w["ll"] + u * (w["lr"] - w["ll"]) + v * (w["ul"] - w["ll"])
        d = o - w["eye"]
        d /= np.linalg.norm(d, axis=1)[:, None]
        t, hit = march(o, d, dist)
        p = o + t[:, None] * d
        q, e = p[hit], 0.02
        g = np.stack([dist(q + e * np.eye(3)[k]) - dist(q - e * np.eye(3)[k]) for k in range(3)], -1)
        g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
        lit = ~march(q + 0.12 * g, np.broadcast_to(sun, q.shape), smooth, 5.0, 40)[1]
        flat = ground(q) < (0.05 if a.grown else 0.02)
        c = np.where(flat[:, None], (.62, .55, .42), (.20, .15, .10))
        light = 0.35 * (0.6 + 0.4 * g[:, 1:2]) * np.array(spec["ambient"]) + (lit * np.clip(g @ sun, 0, 1))[:, None]
        up_t = np.where(d[:, 1] > 1e-3, (spec["surface_y"] - o[:, 1]) / np.maximum(d[:, 1], 1e-3), 1e9)
        top = ~hit | (up_t < t)                                   # the sea surface before any rock
        z = np.where(hit & ~top, t, np.minimum(up_t, 200))[:, None]
        k = np.exp(-np.array(water["extinction"]) * z)
        up = np.clip(d[:, 1:2] / 0.42, 0, 1)
        img = (1 - k) * (np.array(water["veil_low"]) * (1 - up) + np.array(water["veil_top"]) * up)
        s = o[:, [0, 2]] + up_t[:, None] * d[:, [0, 2]]
        wave = np.sin(3 * s[:, 0] + 2 * s[:, 1]) * np.sin(4 * s[:, 1] - 1.3 * s[:, 0])
        img = np.where((top & (up_t < 60))[:, None], (0.10 + 0.05 * wave)[:, None] * np.array([.35, .9, 1.0]) * 3 * k + img, img)
        lit_rock = np.zeros_like(img); lit_rock[hit] = c * light * k[hit]
        img += np.where(top[:, None], 0, lit_rock)
        first = np.zeros(len(u), bool)
        first[np.flatnonzero(hit)[flat]] = True
        first &= ~top
        near = first & (p[:, 2] > -6)
        print(f"window at x {w['ll'][0]:+.1f}: open sand {first.mean():.1%} (within 6 m {near.mean():.1%}), "
              f"surface {(top & (up_t < 40)).mean():.0%} (within 14 m {(top & (up_t < 14)).mean():.0%}), reef {(hit & ~top).mean() - first.mean():.0%}", flush=True)
        shots.append(np.clip(img, 0, 1).reshape(n[1], n[0], 3))
    img = np.concatenate([shots[0], *(np.concatenate([np.zeros((n[1], 12, 3)), s], 1) for s in shots[1:])], 1)
    out = Path(a.out) if a.out else renders() / "reef_sketch.png"
    Image.fromarray((255 * img ** (1 / 2.2)).astype(np.uint8)).save(out)
    print(out)


if __name__ == "__main__":
    main()
