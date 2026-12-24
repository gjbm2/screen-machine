"""home-reef: a piece of live rock as a shape and a skin: the one set piece the view's first test needs (the anemone's own rock).

From the film (pale, young rock: cream, lumpy, full of small dark holes, a thin olive film in patches) and photographs 1, 2, 4 and 8 of the set
sheet (Commons: Kerinin DSCF0287, Live Rock, Oolite dunes; Dieter Karner, Reef Aquarium), which show older rock with plum and pink crusts.

    from aquarium.tools import home_reef_rock as K
    rock = K.Rock(centre, radii, seed=2)            # an ellipsoid of the layout, made lumpy: nothing moves
    rock.points, rock.faces, rock.uv ; rock.skin()  # for aquarium/tools/scene_film.py

The shape is the layout's ellipsoid pushed in and out by noise at four sizes: lobes, knobs, sharp ridges and bitten-in holes (the film's rock
is built of fist-sized lumps with dark gaps between them, not of pillows). The map goes round the rock's long (left to right) axis, so its
two pinched ends are at the rock's sides and its seam is underneath; hollows and holes are darkened in the map itself (the processor drawing
casts no shadows), and `height` is kept for the engine's own relief.

A `socket` is where an anemone has its foot: the rock's top is drawn up round the column to just under the disc's edge, as a real one sits
with its foot down a hole. (The world keeps a ball there that fingers and fish cannot enter: the raised rock stays inside it.)
"""
from __future__ import annotations

import numpy as np

NU, NV = 192, 96                                 # round the long axis, and along it
PX = 2048                                        # the map: PX round, PX / 2 along

_srgb = lambda *c: np.where(np.array(c) / 255 <= .04045, np.array(c) / 255 / 12.92, ((np.array(c) / 255 + .055) / 1.055) ** 2.4)
CREAM, SHADE, OLIVE, PLUM, PINK = _srgb(226, 217, 190), _srgb(128, 114, 86), _srgb(128, 122, 70), _srgb(118, 70, 96), _srgb(196, 132, 150)


def _dirs(turn, along):
    """Points of the unit ball's skin: `turn` 0..1 round the x axis starting underneath, `along` 0..1 from the left end to the right."""
    th, ph = 2 * np.pi * turn - np.pi / 2, np.pi * along
    return np.stack([-np.cos(ph), np.sin(ph) * np.sin(th), np.sin(ph) * np.cos(th)], -1)


def _field(d, seed):
    """Height over the ellipsoid, as a share of its size, and how deep in a hole (0..1), at directions d."""
    from aquarium.tools import noise as N
    warp = d + .18 * N.fbm3(d * 2.2, 2, seed + 9)
    big = N.fbm(warp * 1.6, 3, seed)                                       # the rock's own lobes
    k1, k2 = N.worley(warp * 4.2, seed + 12)                               # fist-sized lumps, with a gap where two meet
    knob = N.smoothstep(.0, .30, k2 - k1)
    crag = 1 - np.abs(N.fbm(warp * 9.0, 3, seed + 2)) * 2.2                # sharp ridges
    f1, f2 = N.worley(warp * 13.0, seed + 3)
    hole = N.smoothstep(.36, .12, f1) * N.smoothstep(-.45, .15, N.fbm(d * 3.0, 2, seed + 4))     # holes nearly everywhere, fewer in places
    fine = N.fbm(warp * 40.0, 3, seed + 5)
    h = .17 * big + .075 * (knob - .7) + .040 * crag - .075 * hole + .012 * fine
    return h, hole, fine


class Rock:
    def __init__(self, centre, radii, seed=2, seats=(), sockets=()):
        """`seats`: (a point, a distance) each: within that distance of the point the rock keeps to its plain ellipsoid, so that what
        sits there is neither buried nor left in the air. `sockets`: (the middle of an anemone's disc, the disc's radius) each."""
        from aquarium.tools import scene_film as F
        self.centre, self.radii, self.seed = np.asarray(centre, float), np.asarray(radii, float), seed
        t, v = np.meshgrid(np.linspace(0, 1, NU + 1), np.linspace(0, 1, NV + 1), indexing="ij")
        d = _dirs(t, .004 + .992 * v)
        h, _, _ = _field(d, seed)
        plain = self.centre + d * self.radii
        for at, far in seats:
            h = h * (.15 + .85 * np.clip(np.linalg.norm(plain - np.asarray(at, float), axis=-1) / far - .5, 0, 1))
        P = plain + d * self.radii * h[..., None]
        for at, disc in sockets:                                           # the top drawn up round the column, a rough lip under the disc's edge
            at = np.asarray(at, float)
            far = np.hypot(P[..., 0] - at[0], P[..., 2] - at[2]) / disc
            lip = at[1] - disc * (.30 + .10 * np.cos(far * 2.2) + .9 * np.clip(far - 1.15, 0, None) ** 1.6) + .35 * disc * h
            k = (1 - np.clip((far - 1.5) / 1.6, 0, 1) ** 2) * (d[..., 1] > .15) * (P[..., 1] > at[1] - 3.2 * disc)
            P[..., 1] = np.where(k > 0, np.maximum(P[..., 1], P[..., 1] + k * (lip - P[..., 1])), P[..., 1])
            P[..., 1] = np.where(far < 2.8, np.minimum(P[..., 1], at[1] - disc * (.12 + .40 * np.clip(far - 1, 0, None))), P[..., 1])   # under the hanging rim fingers
        self.points = P.reshape(-1, 3)
        self.uv = np.stack([t, v], -1).reshape(-1, 2)
        i, j = np.meshgrid(np.arange(NU), np.arange(NV), indexing="ij")
        p, q, r, s = i * (NV + 1) + j, (i + 1) * (NV + 1) + j, i * (NV + 1) + j + 1, (i + 1) * (NV + 1) + j + 1
        self.faces = np.concatenate([np.stack([p, s, q], -1), np.stack([p, r, s], -1)]).reshape(-1, 3)
        kept = F.kept(f"home_reef_rock_{seed}_{PX}", lambda: _paint(seed), __file__)
        self.colour, self.height = kept["colour"], kept["height"]

    def skin(self):
        return _Skin(self)


class _Skin:
    half, length, across = .5, 1.0, np.zeros(1, np.int64)

    def __init__(self, rock):
        self.maps, self.relief = rock.colour[None].astype(np.float64), np.zeros((1,) + rock.colour.shape[:2])
        n = len(rock.points)
        self.mesh = {"points": rock.points, "faces": rock.faces.astype(np.int64), "flat": np.stack([rock.uv[:, 0] - .5, rock.uv[:, 1]], 1),
                     "skin": np.zeros(n, np.int64), "colours": np.full((n, 3), .3)}


def _paint(seed):
    """The colour map (PX / 2, PX, 3) linear and the height map (shares of the rock's size)."""
    from scipy.ndimage import gaussian_filter
    from aquarium.tools import noise as N
    t, a = np.meshgrid((np.arange(PX) + .5) / PX, .004 + .992 * (np.arange(PX // 2) + .5) / (PX // 2))
    d = _dirs(t, a)
    h, hole, fine = _field(d, seed)
    low = gaussian_filter(h, (PX / 90, PX / 90), mode=("nearest", "wrap"))
    pit = np.clip((low - h) / .03, -1, 1)                                  # in a hollow: darker; on a knob: paler
    grain = N.fbm(d * 160.0, 2, seed + 6)
    pores = N.smoothstep(.22, .08, N.worley(d * 70.0, seed + 7)[0]) * N.smoothstep(-.1, .3, N.fbm(d * 6.0, 2, seed + 8))        # pin holes
    c = CREAM * (1 + .10 * fine + .06 * grain)[..., None]
    c = c + (SHADE - c) * np.clip(.95 * pit, 0, 1)[..., None]
    c = c * (1 - .72 * hole - .50 * pores * (1 - hole))[..., None]
    c = c * (1 + .10 * np.clip(-pit, 0, 1))[..., None]
    up = d[..., 1]                                                         # a thin olive film where light falls, in patches
    film = N.smoothstep(.15, .6, N.fbm(d * 4.0, 3, seed + 10) + .25 * up) * .22
    c = c + (OLIVE - c) * film[..., None]
    crust = N.smoothstep(.30, .46, N.fbm(d * 3.2, 3, seed + 11) - .45 * up)        # a little plum crust low on the shaded sides, pink at its edges
    edge = crust * (1 - crust) * 4
    c = c + (PLUM - c) * (.40 * crust)[..., None]
    c = c + (PINK - c) * (.25 * edge)[..., None]
    return {"colour": np.clip(c, 0, 1).astype(np.float32), "height": h.astype(np.float32)}
