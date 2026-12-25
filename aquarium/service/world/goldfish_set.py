"""What stands in the two goldfish tanks: one description for the world (what a fish meets), the sketch, the films and the meshes. Numbers: aquarium/scene/goldfish.json.

Everything is in a tank's own frame: the origin in the middle of the picture's bottom edge, x to the viewer's right, y up, the water at z < 0; metres.

    bed(tank, x, z)     the gravel's height: it climbs to the back, and is banked up where `mounds` says
    parts(tank)         [{"form": ellipsoid | block | capsule, "at", "half", "turn" (3 x 3, columns the shape's axes), "what", "name"}]: what stands on it
    ways(tank)          the two mouths of each way through (the castle's arch): (m, 2, 3)
    grass(tank), leaves(tank)      each blade and leaf: its foot, height, lean ... for the drawing (they give way to a fish: no shapes of the world's)
"""
from __future__ import annotations

import math

import numpy as np

STONE, CASTLE, POT, CLUMP = 1, 2, 3, 4          # `what` a solid is
SUNK = 0.3                                      # of a stone's height that is under the gravel


def bed(tank: dict, x, z):
    lo, hi = tank["shell"]["substrate"]
    x, z = np.asarray(x, float), np.asarray(z, float)
    h = lo + (hi - lo) * np.clip(-z / tank["shell"]["depth"], 0, 1)
    for m in tank["mounds"]:
        h = h + m["high"] * np.exp(-1.6 * (((x - m["x"]) / m["wide"][0]) ** 2 + ((z - m["z"]) / m["wide"][1]) ** 2))
    return h


def bed_grid(tank: dict, width: float, cell=.025) -> dict:
    """The gravel as solids.make takes a bed, in the tank's own frame; it reaches one cell past the glass on every side."""
    nx, nz = math.ceil(width / cell) + 3, math.ceil(tank["shell"]["depth"] / cell) + 3
    x0, z0 = -width / 2 - cell, -tank["shell"]["depth"] - cell
    X, Z = np.meshgrid(x0 + cell * np.arange(nx), z0 + cell * np.arange(nz))
    return {"x0": x0, "z0": z0, "cell": cell, "h": bed(tank, X, Z)}


def turn(yaw=0.0, lean=0.0) -> np.ndarray:
    """Lean (degrees, the top towards its own right), then turn about the upright (degrees, anticlockwise from above)."""
    t, k = math.radians(yaw), math.radians(lean)
    ry = np.array([[math.cos(t), 0, math.sin(t)], [0, 1, 0], [-math.sin(t), 0, math.cos(t)]])
    return ry @ np.array([[math.cos(k), math.sin(k), 0], [-math.sin(k), math.cos(k), 0], [0, 0, 1]])


# the castle about the middle of its foot, before its `size`: name, form, middle, half sizes. An upright tube is a capsule with a flat end above and below: its half is (radius, half its height, radius)
CASTLE_PARTS = [("tower", "tube", (-.135, .175, 0), (.055, .175, .055)), ("tower", "tube", (.135, .125, 0), (.047, .125, .047)),
                ("crown", "tube", (-.135, .365, 0), (.066, .018, .066)), ("crown", "tube", (.135, .265, 0), (.057, .016, .057)),
                ("wall", "block", (-.083, .09, 0), (.013, .09, .04)), ("wall", "block", (.083, .09, 0), (.013, .09, .04)), ("wall", "block", (0, .215, 0), (.096, .035, .04)),
                ("merlon", "block", (-.06, .262, 0), (.016, .013, .04)), ("merlon", "block", (0, .262, 0), (.016, .013, .04)), ("merlon", "block", (.06, .262, 0), (.016, .013, .04))]
ARCH = (.070, .150)                             # half its width, its height at the crown, before `size`
BURIED = .04


def castle_frame(tank: dict):
    """(where the castle's foot is, its axes, its size)"""
    c = tank["castle"]
    return np.array([c["x"], float(bed(tank, c["x"], c["z"])) - BURIED * c["size"], c["z"]]), turn(c["turn"], c["lean"]), c["size"]


def pot_frame(tank: dict):
    """(the pot's middle, its axes: its y runs from its foot to its mouth, its radius, its length)"""
    p = tank["pot"]
    at = np.array([p["x"], float(bed(tank, p["x"], p["z"])) + .45 * p["radius"], p["z"]])
    y = np.array([math.sin(math.radians(p["turn"])), .06, math.cos(math.radians(p["turn"]))])      # it looks towards the glass, a little up
    y /= np.linalg.norm(y)
    x = np.cross([0, 1.0, 0], y)
    x /= np.linalg.norm(x)
    return at, np.stack([x, y, np.cross(x, y)], 1), p["radius"], p["long"]


def parts(tank: dict) -> list[dict]:
    out = []
    for x, z, a, b, c, deg in tank["stones"]:
        out.append({"form": "ellipsoid", "at": np.array([x, float(bed(tank, x, z)) + b * (1 - 2 * SUNK), z]), "half": np.array([a, b, c]), "turn": turn(deg), "what": STONE, "name": "stone"})
    if "castle" in tank:
        at, R, size = castle_frame(tank)
        for name, form, mid, half in CASTLE_PARTS:
            half = np.array(half) * size
            if form == "tube":                                           # eight-sided: two blocks turned by an eighth, for a round tower
                for k in (0, 45):
                    side = half[0] * .92
                    out.append({"form": "block", "at": at + R @ (np.array(mid) * size), "half": np.array([side, half[1], side * .414]), "turn": R @ turn(k), "what": CASTLE, "name": name})
                    out.append({"form": "block", "at": at + R @ (np.array(mid) * size), "half": np.array([side * .414, half[1], side]), "turn": R @ turn(k), "what": CASTLE, "name": name})
            else:
                out.append({"form": "block", "at": at + R @ (np.array(mid) * size), "half": half, "turn": R, "what": CASTLE, "name": name})
    if "pot" in tank:
        at, R, r, long = pot_frame(tank)
        thick, n = .006, 10
        for k in range(n):                                               # ten staves round an empty middle
            a = 2 * math.pi * k / n
            S = R @ np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
            out.append({"form": "block", "at": at + S[:, 2] * (r - thick), "half": np.array([r * math.tan(math.pi / n) * 1.03, long / 2, thick]), "turn": S, "what": POT, "name": "pot"})
        out.append({"form": "block", "at": at - R[:, 1] * (long / 2 - thick), "half": np.array([r * .9, thick, r * .9]), "turn": R, "what": POT, "name": "pot"})
    for g in tank["grass"]:                                              # the thick of a clump, which a goldfish goes round; the blades' ends it brushes through
        y = float(bed(tank, g["x"], g["z"]))
        out.append({"form": "ellipsoid", "at": np.array([g["x"], y + .3 * g["tall"], g["z"]]), "half": np.array([.8 * g["spread"], .36 * g["tall"], .55 * g["spread"]]), "turn": np.eye(3), "what": CLUMP, "name": "grass"})
    for p in tank["leaves"]:
        y = float(bed(tank, p["x"], p["z"])) + p["up"]
        out.append({"form": "ellipsoid", "at": np.array([p["x"], y + .07, p["z"]]), "half": np.array([1.0 * p["size"], .075, .8 * p["size"]]), "turn": np.eye(3), "what": CLUMP, "name": "leaves"})
    return out


def ways(tank: dict) -> np.ndarray:
    """Before and behind the castle's arch, at half the arch's height."""
    if "castle" not in tank:
        return np.zeros((0, 2, 3))
    at, R, size = castle_frame(tank)
    c = at + R @ np.array([0, (BURIED + .5 * (ARCH[1] - .01)) * size, 0])
    return np.array([[c + R[:, 2] * .04 * size, c - R[:, 2] * .04 * size]])


def grass(tank: dict) -> list[dict]:
    """Every blade: foot (3), tall, the way its flat face looks (yaw), how far its head leans over (radians), how it curls; and its share of the clump's green."""
    out = []
    for c, g in enumerate(tank["grass"]):
        rng = np.random.default_rng(g["seed"])
        for _ in range(g["n"]):
            x, z = g["x"] + rng.normal(0, g["spread"] * .7), g["z"] + rng.normal(0, g["spread"] * .4)
            z = float(np.clip(z, -tank["shell"]["depth"] + .01, -.02))
            out.append({"at": np.array([x, float(bed(tank, x, z)) - .01, z]), "tall": g["tall"] * rng.uniform(.55, 1.0), "yaw": rng.uniform(0, 2 * math.pi), "lean": rng.normal(0, .16), "curl": rng.normal(0, .5),
                        "wide": rng.uniform(.007, .011), "shade": rng.uniform(.8, 1.15), "clump": c})
    return out


def leaves(tank: dict) -> list[dict]:
    """Every leaf of the broad-leaved plants: where its stalk starts, which way and how steeply it goes, stalk and blade lengths."""
    out = []
    for c, p in enumerate(tank["leaves"]):
        rng = np.random.default_rng(p["seed"])
        y = float(bed(tank, p["x"], p["z"])) + p["up"]
        for k in range(p["n"]):
            out.append({"at": np.array([p["x"] + rng.normal(0, .012), y, p["z"] + rng.normal(0, .008)]), "yaw": 2 * math.pi * k / p["n"] + rng.uniform(-.35, .35), "steep": rng.uniform(.55, 1.15),
                        "stalk": rng.uniform(.03, .08), "blade": p["size"] * rng.uniform(1.1, 1.7), "roll": rng.normal(0, .25), "shade": rng.uniform(.8, 1.2), "plant": c})
    return out
