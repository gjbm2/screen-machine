"""The big tank for its films: a room full of water right behind the wall (owner, 23 Dec 2026). The TVs are its windows, animals are life size
at the glass, and the floor under the water is the room's own floor.

Metres; the glass is the plane z = 0 and the water z < 0; x runs to the viewer's right, 0 midway between the two TVs; y = 0 is the TVs' middle.
The windows, the floor and the eye come from the room as recorded (aquarium/service/views.py).
"""
from __future__ import annotations

import numpy as np
from numba import njit

import smconfig
from aquarium.service import views

# Red (24 Dec): at .38 with the lamps' red at .50 nothing in the tank had any (sand 8 m off 0 to 34 of 255, a sand tiger at the glass grey-green).
# Tried on the sand and rock alone: .24 gave lit sand 2 to 52, .18 gave 29 to 68 (its pools 64 to 107); the note asks 40 to 110.
# All three went up by .032 (24 Dec, owner on the live tank: "not quite murky enough ... too pristine"): a big public tank's water. By the same amount,
# because the materials hold only the difference from the clearest (bt.tint): the haze itself is the engine's fog, and no skin needs building again.
LOSS = np.array([.252, .132, .100])           # of a thing's own light, per metre of water
WATER = np.array([.0006, .14, .47])            # the water's own light straight ahead. Deep blue, not cyan (owner, 24 Dec, beside his photo: green to blue 1 to 4)
LIGHT = np.array([.70, .90, 1.0])             # what is left of the lamps' light near the glass (red: 2 m or so of water at LOSS's rate, under white lamps)
# To the back wall; from the TVs' middle up to the surface. The wall is painted the water's colour and is not seen (as zoos do). At 15 m the top sight
# line (it rises 0.21 a metre) met the surface 13.6 m in and had 1.4 m of it: 5% of the picture. At 20 m it has 6 m: a sixth of the picture. 33 m
# since the owner's word that afternoon ("make the tank deeper ... retreat into the gloom"): the animals' own back wall is 22.5 m in, 30 at the most.
# The set is as wide as the windows see at the wall (`across`), whatever this is.
BACK, DEEP = 33.0, 3.35


def panes() -> tuple[dict[str, dict], float]:
    """Each TV: the middle of its glass, its width, and the eye that looks through it; and the floor's height."""
    room = smconfig.deep_merge(*(smconfig.read_data(smconfig.path("lights", n)) or {} for n in ("space.added.yaml", "space.yaml")))
    point = room["points"][views.VIEWPOINT]["at"]
    tv = {f: a for f, a in room["appliances"].items() if a.get("plane")}
    height = float(np.mean([a["at"][2] for a in tv.values()]))
    back = abs(point[0] - next(iter(tv.values()))["at"][0])                      # the TVs hang on the west wall: x is the way to it
    out = {}
    for s, w in views.windows().items():
        w = {k: np.array(v) / views.SCALE for k, v in w.items()}
        mid = (w["lr"] + w["ul"]) / 2
        out[s] = {"mid": mid, "width": float(w["lr"][0] - w["ll"][0]), "eye": np.array([w["eye"][0], point[2] - height, back])}
    return out, -height


def standing() -> dict[str, dict]:
    """The same windows as somebody sees them who stands in front of the screen (owner, 24 Dec): 1.5 m back, straight on to each TV, 0.065 m below its
    middle. The look's stills and its measures are made from here. The live eye is not this function's business: bigtank.eye() (the world's) reads
    ``panes`` above."""
    from aquarium.service import panes as P
    return P.panes(scale=1.0, eye_back=1.5, eye_drop=.065, strength=0.0)


def across(spare: float = 1.5) -> float:
    """How wide the set must be, metres: twice the furthest that any window sees to the side at the back wall, from wherever the "Where you stand"
    slider or the stills put the eye, and some to spare."""
    from aquarium.service import panes as P
    far = 0.0
    for w in [w for v in ([P.panes("big-tank", strength=s) for s in (0.0, 0.5, 1.0)] + [standing()]) for w in v.values()]:
        for side in ("ll", "lr"):
            far = max(far, abs(w["eye"][0] + (w[side][0] - w["eye"][0]) * (w["eye"][2] + BACK) / (w["eye"][2] - w[side][2])))
    return float(np.ceil(2 * (far + spare)))


_RAND = np.random.default_rng(11).uniform(0, 1, (256, 256))


@njit(cache=True, fastmath=True)
def noise(x, y):
    """Smooth random 0..1, one change a metre; repeats after 256."""
    fi, fj = np.floor(x), np.floor(y)
    u, v = x - fi, y - fj
    i, j = int(fi) & 255, int(fj) & 255
    i1, j1 = (i + 1) & 255, (j + 1) & 255
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    a, b, c, d = _RAND[i, j], _RAND[i1, j], _RAND[i, j1], _RAND[i1, j1]
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


@njit(cache=True)
def _coarse(out, veil, t, mid, eye, width, floor, deep, back, water, loss):
    h, w = out.shape[:2]
    for y in range(h):
        for x in range(w):
            dx = (mid[0] + ((x + .5) / w - .5) * width - eye[0]) / eye[2]
            dy = (mid[1] + (.5 - (y + .5) / h) * width * h / w - eye[1]) / eye[2]
            # the water's own light by direction: brighter upwards, a broad pool of lamplight, slow soft beams leaning across
            g = .74 + 1.5 * dy + .30 * np.exp(-((dx + .05) / .28) ** 2)
            lean = dx * 9 + dy * 3.2
            beam = noise(lean + t * .05, 3.1) * .65 + noise(lean * 2.7 - t * .07, 7.7) * .35
            g *= 1 + (.55 * max(beam - .45, 0.0) * 2 - .10) * min(max(.55 + 2.4 * dy, 0.0), 1.0)
            hit, kind = eye[2] + back + 1.2 * noise(dx * 9, 2.2) + .5 * noise(dx * 31, 5.1), 3      # the wall's foot is not a line
            if dy < 0 and (floor - eye[1]) / dy < hit:
                hit, kind = (floor - eye[1]) / dy, 1
            if dy > 0 and (deep - eye[1]) / dy < hit:
                hit, kind = (deep - eye[1]) / dy, 2
            X, Q, d = eye[0] + dx * hit, hit, hit - eye[2]
            if kind == 1:
                rip = noise(X * 1.7 + 9, Q * 2.3) * .6 + noise(X * 6 + 2, Q * 5) * .4
                net = 1 - abs(2 * noise(X * 1.6 + t * .22, Q * 1.6 - t * .17) - 1)
                own = .42 * (.7 + .4 * rip) * (.72 + .75 * net ** 3)
            elif kind == 2:
                a = noise(X * 2.3 + t * .55, Q * .85 - t * .35) * .5 + .5 * noise(X * 5.3 - t * .8, Q * 1.9 + t * .7)
                own = .2 + 2.6 * max(a - .5, 0.0)
            else:                                                    # the back wall: built rock, seen only as shade
                Y = eye[1] + dy * hit
                own = .20 * (.3 + noise(X * .5, Y * .8 + 4) * .8 + noise(X * 1.7, Y * 2.2) * .4) * (.6 + .14 * (Y - floor))
            for k in range(3):
                keep = np.exp(-loss[k] * d)
                veil[y, x, k] = water[k] * g
                out[y, x, k] = own * (.32, .82, 1.0)[k] * keep + water[k] * g * (1 - keep)


@njit(cache=True)
def _enlarge(small, big, n):
    h, w = big.shape[:2]
    sh, sw = small.shape[:2]
    for y in range(h):
        fy = min(max((y + .5) / n - .5, 0.0), sh - 1.001)
        j = int(fy)
        for x in range(w):
            fx = min(max((x + .5) / n - .5, 0.0), sw - 1.001)
            i = int(fx)
            u, v = fx - i, fy - j
            for k in range(3):
                big[y, x, k] = (small[j, i, k] * (1 - u) + small[j, i + 1, k] * u) * (1 - v) + (small[j + 1, i, k] * (1 - u) + small[j + 1, i + 1, k] * u) * v


def background(size, t, pane, floor):
    """(what is seen where no animal is, the water's own light: what an animal fades into)"""
    w, h = size
    small, thin, big, veil = np.empty((h // 2, w // 2, 3)), np.empty((h // 2, w // 2, 3)), np.empty((h, w, 3)), np.empty((h, w, 3))
    _coarse(small, thin, t, pane["mid"], pane["eye"], pane["width"], floor, DEEP, BACK, WATER, LOSS)
    _enlarge(small, big, 2)
    _enlarge(thin, veil, 2)
    return big, veil
