"""The set of the big tank's films: a dark hall, a giant window, sand, rock and the surface, after the owner's reference picture (23 Dec 2026,
<workspace>/assets/big-tank/references/owner-hall-window.png: the tank fills 3% to 81% of the height; no red in the water).

Metres; the TV is the plane z = 0, the eye in front of it, the tank's glass GLASS metres from the eye. y = 0 is the eye's height.
"""
from __future__ import annotations

import numpy as np
from numba import njit

EYE_Z = 2.4                                   # the eye to the TV
PANE = 1.66                                   # the TV's width
GLASS = 13.0                                  # the eye to the tank's glass
LINTEL, SILL = 2.38, -1.57                    # the glass, top and bottom
FLOOR, SAND, SURFACE = -1.62, -1.80, 3.9
LOSS = np.array([.42, .085, .055])            # of an animal's own light, per metre
WATER = np.array([.0005, .125, .47])
LIGHT = np.array([.16, .62, .95]) * .62       # what the water leaves of the lamps' light where the animals are
Z = EYE_Z - GLASS                             # the glass in the world


@njit(cache=True)
def _hash(i, j):
    n = np.sin(i * 127.1 + j * 311.7) * 43758.5453
    return n - np.floor(n)


@njit(cache=True)
def noise(x, y):
    i, j = np.floor(x), np.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    a, b, c, d = _hash(i, j), _hash(i + 1, j), _hash(i, j + 1), _hash(i + 1, j + 1)
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


@njit(cache=True)
def _glow(px, py):
    """The water's own light by place in the picture (-1..1, 0..1 from the bottom): brightest in the middle, darker to the sides and low down."""
    return (.52 + .48 * np.exp(-(px * px) / .55)) * (.62 + .50 * np.exp(-((py - .62) / .30) ** 2))


@njit(cache=True)
def paint(back, hall, t, pane, eye_z, glass, lintel, sill, floor, sand, surface, water, loss):
    """back: what lies behind the animals; hall: 1 where the hall itself is in front of the tank."""
    h, w = hall.shape
    for y in range(h):
        for x in range(w):
            sx, sy = ((x + .5) / w - .5) * pane, (.5 - (y + .5) / h) * pane * h / w
            dx, dy = sx / eye_z, sy / eye_z                          # per metre of depth
            gx, gy = dx * glass, dy * glass
            px, py = 2 * (x + .5) / w - 1, 1 - (y + .5) / h
            g = _glow(px, py)
            if gy > lintel or gy < sill:
                hall[y, x] = 1
                c = 0.0
                if gy < sill:                                       # the floor: a worn sheen of the tank's light
                    far = floor / dy if dy < 0 else 1e9
                    if far < glass:
                        s = noise(dx * far * 5, far * 1.2) * .6 + noise(dx * far * 21, far * 5) * .4
                        c = .115 * (far / glass) ** 4 * (.25 + s) * g
                    else:
                        c = .002
                for k in range(3):
                    back[y, x, k] = c * (.10, .42, 1.0)[k] + (.0002, .0004, .0010)[k]
                continue
            hall[y, x] = 0
            hit, kind = 60.0, 0
            if dy < 0 and sand / dy < hit:
                hit, kind = sand / dy, 1
            if dy > 0 and surface / dy < hit:
                hit, kind = surface / dy, 2
            d = hit - glass
            X, Q = dx * hit, hit
            r = gr = 0.0
            if kind == 1:
                rip = noise(X * 1.3 + 9, Q * 1.1) * .6 + noise(X * 4 + 2, Q * 3) * .4
                gr = .50 * (.55 + .7 * rip) * (1 + .25 * np.sin(X * 1.7 + t * .8 + 3 * noise(X * .6, Q * .6 + t * .15)))
                r = .25 * gr
            elif kind == 2:                                         # the surface from below: bright facets, stretched by the slant
                a = noise(X * 2.3 + t * .55, Q * .85 - t * .35) * .75 + .75 * noise(X * 5.3 - t * .8, Q * 1.9 + t * .7)
                gr = .16 + 2.6 * max(a / 1.5 - .50, 0.0)
                r = .12 * gr
            for k in range(3):
                keep = np.exp(-loss[k] * d) if kind else 0.0
                own = (r, gr * .85, gr)[k]
                back[y, x, k] = own * keep + water[k] * g * (1 - keep)
            # three columns of rising air, as soft streaks
            for i in range(4):
                bx, bz = (-5.6, -1.7, 1.5, 6.4)[i], (19.0, 21.0, 18.0, 22.0)[i]
                wide = .50 + .10 * (dy * bz - sand)
                u = (dx * bz - bx - .12 * np.sin(dy * bz * 1.3 + t * .9 + i)) / wide
                if abs(u) < 2.4 and dy * bz > sand:
                    m = noise(dx * bz * 7 + i * 7, dy * bz * 2.2 - t * 2.6) * noise(dx * bz * 2.3, dy * bz * .9 - t * 1.3 + i)
                    top = min(max((surface - 1.0 - dy * bz) / 3.0, 0.0), 1.0)
                    b = .55 * np.exp(-2.2 * u * u) * m * top
                    back[y, x, 1] += b * .42
                    back[y, x, 2] += b * .75


def background(size, t):
    w, h = size
    back, hall = np.empty((h, w, 3)), np.empty((h, w), np.uint8)
    paint(back, hall, t, PANE, EYE_Z, GLASS, LINTEL, SILL, FLOOR, SAND, SURFACE, WATER, LOSS)
    return back, hall


def rocks(seed=4):
    """Low rock along the glass and behind: lumps pushed out by noise. (points, faces, colours)."""
    rng = np.random.default_rng(seed)
    P, F, C, n = [], [], [], 0
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, 40), np.linspace(0, np.pi / 2 * 1.05, 18), indexing="ij")
    ball = np.stack([np.cos(u) * np.sin(v), np.cos(v), np.sin(u) * np.sin(v)], -1).reshape(-1, 3)
    i = np.arange(39 * 18).reshape(39, 18)[:, :-1].ravel()
    face = np.concatenate([np.stack([i, i + 18, i + 1], 1), np.stack([i + 1, i + 18, i + 19], 1)])
    spots = [(x, d, s) for x, d, s in zip(rng.uniform(-15, 15, 70), rng.uniform(1.0, 13, 70), rng.uniform(.22, .80, 70))
             if abs(x - 1.2) > 1.1 + .1 * d or d > 9]                # an open lane of sand
    for x, d, s in spots:
        k = rng.uniform(-3, 3, (5, 3)) * 1.6
        bump = 1 + sum(np.sin(ball @ q + a) for q, a in zip(k, rng.uniform(0, 6, 5))) * .10 + .05 * np.sin(ball @ (k[0] * 5))
        p = ball * bump[:, None] * [s * rng.uniform(1, 1.7), s * rng.uniform(.40, .75), s] + [x * (GLASS + d) / 15, SAND - .1, Z - d]
        P.append(p); F.append(face + n); n += len(p)
        C.append(np.repeat(.030 + .05 * np.clip(bump - .9, 0, 1)[:, None], 3, 1) * [1.0, 1.0, .85])
    return np.concatenate(P), np.concatenate(F).astype(np.int32), np.concatenate(C)


def jack():
    """A trevally as a simple spindle with a forked tail, 1 long: only for scale and life behind the hero."""
    u, v = np.meshgrid(np.linspace(0, 1, 18), np.linspace(0, 2 * np.pi, 11), indexing="ij")
    deep = .155 * np.sin(np.pi * u ** .75) ** .8 * (1 - .35 * u) + .008
    p = np.stack([np.cos(v) * deep * .42, np.sin(v) * deep, u * .82 - .5], -1).reshape(-1, 3)
    i = np.arange(17 * 11).reshape(17, 11)[:, :-1].ravel()
    f = np.concatenate([np.stack([i, i + 11, i + 1], 1), np.stack([i + 1, i + 11, i + 12], 1)])
    tail = np.array([[0, 0, .28], [0, .17, .52], [0, .03, .40], [0, -.17, .52], [0, -.03, .40]])
    n = len(p)
    c = np.where(p[:, 1:2] > .03, .09, .50) * np.array([.9, 1, 1.0])
    return np.concatenate([p, tail]), np.concatenate([f, [[n, n + 1, n + 2], [n, n + 3, n + 4]]]).astype(np.int32), np.concatenate([c, np.full((5, 3), .12)])
