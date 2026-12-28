"""The terrarium's two enclosures as solid things: the ground, the wood, the rock, the leaves, from aquarium/scene/terrarium.json and nowhere else.
The world, the sketch tool and the films all read them here.

Each enclosure has its own frame: u to the viewer's right from the middle of its glass, y up from the glass's middle, d back from the glass
(a point is (u, y, -d)). In the scene's file heights are `h`, metres above the waterline, and places are (u, h, d). The front glass is the TV's
whole picture (owner, 24 Dec), so the frame is the pane's own.

    tanks[k]: ground {edge: {base, steps, bumps, waves}, land, deep, slope, cut, cut_below, level_to}   where the water ends (metres behind the glass, along u), and the
              bank's and the pool's shape from there: `height()`
              solids [{name, from, to, r}] a round limb, [{name, at, half}] a rock; plants [{at, size, n, seed, lean}], vines [{at, width, n, top, seed}]: leaves and hanging roots, which stop nobody
"""
from __future__ import annotations

import numpy as np

FLOOR, WATER, SURFACE, SET, WALL, RIM, ANIMAL, LAMP, SECTION, LID = range(10)       # what a thing is, for the sketch tool and the films


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def smooth_floor(x):
    """0 well below 0, x well above it, a smooth bend between -.5 and .5."""
    x = np.asarray(x, float)
    return np.where(x < -.5, 0.0, np.where(x > .5, x, (x + .5) ** 2 / 2))


def edge(e: dict, u):
    """Where the water ends, metres behind the glass, at u: a sum of smooth steps, bumps and a wave."""
    u = np.asarray(u, float)
    out = e["base"] + 0 * u
    for much, start, wide in e.get("steps", ()):
        out = out + much * smooth((u - start) / wide)
    for much, at, wide in e.get("bumps", ()):
        out = out + much * np.exp(-((u - at) / wide) ** 2)
    for much, per, ph in e.get("waves", ()):
        out = out + much * np.sin(per * u + ph)
    return out


def rise(s, land, deep, slope, cut=0.05, below=None):
    """Height above the waterline, from the distance s inland of the water's edge: a cut bank, then land rising; a shelf, then the pool's floor.
    `below`: the cut's depth under the water where it differs from its height above (v2 of the turtles' legs: the south bank's lip above the water
    softened so that they walk out, the drop under it kept, where the fish turn)."""
    below = cut if below is None else below
    up = cut * smooth(s / 0.05) + land * smooth((s - 0.04) / 0.7)
    down = -below * smooth(-s / 0.05) - np.minimum(deep - below, slope * np.maximum(-s - 0.03, 0))
    return np.where(s >= 0, up, down)


def cap(a, b, r, cls=SET):
    return {"k": "cap", "a": np.array(a, float), "b": np.array(b, float), "r": r, "cls": cls}


def ell(c, r, cls=SET, yaw=0.0, pitch=0.0):
    cy, sy, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    rot = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[cp, -sp, 0], [sp, cp, 0], [0, 0, 1]])
    return {"k": "ell", "c": np.array(c, float), "r": np.array(r, float), "rot": rot, "cls": cls}


def quad(p, e1, e2, cls=WALL):
    return {"k": "quad", "p": np.array(p, float), "e1": np.array(e1, float), "e2": np.array(e2, float), "cls": cls}


def plant(at, size, n, seed, lean=0.0):
    """A clump as broad leaves: thin ellipsoids fanned about a foot."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        yaw, tilt = rng.uniform(0, 2 * np.pi), rng.uniform(0.5, 1.25)
        reach = size * rng.uniform(0.55, 1.0)
        tip = np.array([np.cos(yaw) * np.cos(tilt) + lean, np.sin(tilt), np.sin(yaw) * np.cos(tilt)]) * reach
        out.append(ell(np.array(at) + tip * 0.62, (reach * 0.42, reach * 0.035, reach * 0.20), SET, -yaw, tilt * 0.75))
    return out


def vines(at, width, n, top, seed):
    """Thin hanging roots down the back wall, from `top` above the waterline to near the water."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        u = at[0] + rng.uniform(-0.5, 0.5) * width
        out.append(cap((u, at[1] + top, at[2]), (u + rng.uniform(-0.08, 0.08), at[1] + rng.uniform(0.02, 0.30), at[2] + rng.uniform(0.0, 0.12)), rng.uniform(0.008, 0.016)))
    return out


def level(scene: dict, height: float) -> float:
    """The waterline in the enclosure's frame, for a pane this high."""
    return float(-height / 2 + scene["water_share"] * height)


class Enclosure:
    """One tank's ground and solids in its own frame. `wl`: the waterline there."""

    def __init__(self, tank: dict, wl: float):
        self.tank, self.wl, self.g = tank, float(wl), tank["ground"]
        self.depth = float(tank["shell"]["depth"])

    def at(self, p):
        """(u, h, d) of the scene's file -> a point of the enclosure's frame."""
        return np.array([p[0], self.wl + p[1], -p[2]], float)

    def height(self, P):
        """The ground's height under points (m, 3)."""
        g = self.g
        d, near = -P[:, 2], g.get("level_to", 0.0)
        if near:                                              # the bed runs level up to the glass: a bank that fell to it made a slot a turtle could stand in on its edge
            d = np.where(d < near + .06, near + .12 * smooth_floor((d - near) / .12), d)
        return self.wl + rise(d - edge(g["edge"], P[:, 0]), g["land"], g["deep"], g["slope"], g["cut"], g.get("cut_below"))

    def solids(self, leaves=True) -> list[dict]:
        """Wood and rock, in the file's order; then, with `leaves`, the plants and the hanging roots."""
        out = [cap(self.at(s["from"]), self.at(s["to"]), s["r"]) if "from" in s else ell(self.at(s["at"]), s["half"]) for s in self.tank["solids"]]
        if leaves:
            for p in self.tank.get("plants", ()):
                out += plant(self.at(p["at"]), p["size"], p["n"], p["seed"], p.get("lean", 0.0))
            for v in self.tank.get("vines", ()):
                out += vines(self.at(v["at"]), v["width"], v["n"], v["top"], v["seed"])
        return out

    def named(self, name: str) -> dict:
        return next(s for s in self.tank["solids"] if s["name"] == name)
