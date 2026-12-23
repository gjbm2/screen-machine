"""The spotted eagle ray: a disc 1 m across, nose -Z, wings +-X tagged red from the body's edge to the tip."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import hx, iris, line, live, mix
from aquarium.tools.assets_fish_shape import Flank, distance
from aquarium.tools.assets_surface import Part, Skin

step = N.smoothstep
# half span s (0 on the midline, 0.5 at the tip) -> leading and trailing edge, x aft of the snout
LEAD = PchipInterpolator([0, .02, .05, .075, .10, .15, .22, .30, .38, .45, .50], [.0, .004, .030, .075, .118, .152, .190, .236, .292, .355, .425])
TRAIL = PchipInterpolator([0, .03, .06, .10, .15, .22, .30, .38, .45, .50], [.560, .562, .552, .530, .500, .462, .432, .420, .422, .430])
THICK = PchipInterpolator([0, .03, .07, .11, .16, .25, .38, .50], [.062, .061, .052, .036, .022, .012, .005, .0008])
TAIL_LENGTH = 1.05
Z0 = 0.50                                 # the snout at z = -0.5, as for every animal


def _disc(top: bool):
    def surf(u, v):
        s = 0.5 * np.sin(u * np.pi / 2) ** 1.0
        a, b = LEAD(s), TRAIL(s)
        x = a + (b - a) * v ** 1.15
        # an aerofoil along the chord, deepest a third of the way back; the head stands above the wings
        foil = np.maximum(np.sin(np.pi * np.clip(v, 0, 1) ** 0.62), 0) ** 0.75
        t = THICK(s) * foil
        head = .016 * np.exp(-((x - .13) / .09) ** 2 - (s / .055) ** 2)
        y = t * .62 + head if top else -t * .52 + .006 * np.exp(-((x - .06) / .05) ** 2 - (s / .05) ** 2)
        return np.stack([-s, y, x - Z0], -1)
    return surf


def _spots(x, s, seed):
    """Distance from the nearest spot's middle in units of its own size: spots differ, small on the head and the rim."""
    d, pick = N.cells(x / .031, s / .031, seed, .62)
    return d / (.72 + .55 * pick) / (.62 + .38 * step(.02, .2, s) * step(.0, .12, TRAIL(s) - x + .02))


def _paint(top: bool):
    def paint(u, v, P):
        x, s = P[..., 2] + Z0, np.abs(P[..., 0])
        p3 = np.stack([x, s, 0 * x], -1)
        soft, fine = N.fbm(p3 * 8, 3, 3), N.fbm(p3 * 80, 2, 4)
        f = Flank(x, s, v, 0 * x, 0 * x, .5 + 0 * x, 0 * x, soft, fine)
        if top:
            c = mix(np.broadcast_to(hx("#2C2D33"), x.shape + (3,)), hx("#4A4238"), step(-.2, .5, soft) * .6)
            f1 = _spots(x, s, 12)
            c = mix(c, hx("#101116"), (1 - step(.27, .38, f1)) * .6)
            c = mix(c, hx("#E6EAEC"), 1 - step(.200, .245, f1 + .05 * fine))
            gillet = 0
        else:
            c = mix(np.broadcast_to(hx("#EDECE8"), x.shape + (3,)), hx("#CFC6BC"), step(0, .5, soft) * .5)
            c = mix(c, hx("#5A5A60"), np.maximum(step(.35, .5, s), step(.84, .98, v)) * .75)
            gillet = sum(line(distance(x, s, [(.17 + .022 * k, .045 - .004 * k), (.178 + .022 * k, .072 - .004 * k)]), .0022, .0015) for k in range(5))
            mouth = line(np.abs(x - .072 + .4 * s * s), .003, .002) * step(.045, .035, s)
            c = mix(c, hx("#4A3A3A"), np.clip(gillet + mouth, 0, 1) * .85)
        radials = np.sin(s * 520 + 6 * v) * step(.10, .2, s) * step(1.0, .7, v)          # the wing's fin rays show faintly
        return Skin(live(c, f, .8), rough=.42, metal=.02, height=.00035 * radials + .00025 * fine - .0025 * np.clip(gillet, 0, 1))
    return paint


def _tail():
    def surf(u, v):
        x = .545 + TAIL_LENGTH * u
        r = .0075 * (1 - u) ** .8 + .0014
        a = np.pi * v
        return np.stack([-r * np.sin(a), .008 * (1 - u) + r * np.cos(a) - .05 * u * u, x - Z0], -1)

    def paint(u, v, P):
        band = .5 + .5 * np.sin(u * 95)
        c = mix(np.broadcast_to(hx("#17181C"), u.shape + (3,)), hx("#4A4A50"), band * step(.6, .1, u) * .5)
        return Skin(c, rough=.5)
    return Part("tail", surf, paint, (90, 6), (TAIL_LENGTH * .5, .03), mirror=True)


def _dorsal():
    def surf(u, v):
        b = 1 - v
        x = .545 + .055 * u + .040 * b - .012 * b * u
        return np.stack([0 * u, .004 + .042 * b * (1 - .35 * u), x - Z0], -1)
    paint = lambda u, v, P: Skin(np.broadcast_to(hx("#26272C"), u.shape + (3,)) * 1.0, rough=.5)
    return Part("dorsal", surf, paint, (10, 5), (.06, .045), thick=lambda u, v: .0008 + .003 * v * np.sin(np.pi * np.clip(u, .05, .95)))


def _pelvic():
    def surf(u, v):
        s = .012 + .050 * v
        x = .535 + .085 * u * (1 - .35 * (2 * v - 1) ** 2)
        return np.stack([-s - .018 * u * v, -.006 - .006 * u + 0 * v, x - Z0], -1)
    skin = _paint(True)
    return Part("pelvic", surf, lambda u, v, P: skin(u, v * 0 + .5, P), (10, 8), (.09, .06), mirror=True,
                thick=lambda u, v: .0008 + .005 * (1 - u) * np.sin(np.pi * np.clip(v, .03, .97)))


def _eye():
    c, r = np.array([-.056, .016, .098 - Z0]), .0125
    look = iris("#B8A060", "#3A3428", "#16161A")

    def disc(u, v):
        px, py = 2 * u - 1, 1 - 2 * v
        return px * np.sqrt(1 - py * py / 2), py * np.sqrt(1 - px * px / 2)

    def surf(u, v):
        dx, dy = disc(u, v)
        d = np.minimum(np.hypot(dx, dy), 1)
        return np.stack([c[0] - .8 * r * np.sqrt(np.maximum(1 - (.98 * d) ** 2, 0)), c[1] + r * dy, c[2] + r * dx], -1)

    def paint(u, v, P):
        dx, dy = disc(u, v)
        d, a = np.hypot(dx, dy), np.arctan2(dy, dx)
        black = np.maximum(1 - step(.44, .48, d), step(.9, 1, d) * .7)[..., None]
        return Skin(look(d, a, N.fbm(np.stack([np.cos(a) * 9, np.sin(a) * 9, d], -1), 2, 3)) * (1 - black) + .004 * black, rough=.07)
    return Part("eye", surf, paint, (10, 10), (2 * r, 2 * r), mask=lambda u, v: (0., 0., 1.), mirror=True, detail=4)


def eagle_ray() -> list[Part]:
    wing = lambda u, v: (step(.10, .5, .5 * np.sin(u * np.pi / 2)) ** .8, 0.0, 0.0)
    disc = [Part(n, _disc(top), _paint(top), (64, 40), (.5, .56), mask=wing, mirror=True, displace=0) for n, top in (("back", True), ("belly", False))]
    belly = disc[1]
    surf, paint, mask = belly.surf, belly.paint, belly.mask           # run the belly's v forwards so that it faces down
    disc[1] = Part("belly", lambda u, v: surf(u, 1 - v), lambda u, v, P: paint(u, 1 - v, P), belly.cells, belly.size, mask=mask, mirror=True, displace=0)
    return [*disc, _tail(), _dorsal(), _pelvic(), _eye()]
