"""The planted view's two tanks as plain grey solids, through both real TVs, without Unreal: for composing them.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_sketch [--width 960] [--fish] [--lower 0.5] [--out file.jpg]

The TV's picture IS the front glass of the tank (owner, 24 Dec), 1.65 x 0.93 m, edge to edge, and it is seen by somebody standing in front of
that TV. Nothing in front of or around the glass is drawn. What shows that it is a tank is behind the glass: both end walls from the
picture's edges, the back wall and its corners, the bed meeting the glass, the surface from below, the lamp's light coming through it.
Discus among roots and leaf litter behind the left TV, the green planted tank with tetras behind the right one.

Rays from the eye bend at the front glass as they do in a real tank (water 1.333), then meet a few capsules, ellipsoids and a sloping floor.
The surface from below and the end walls are mirrors, as in a real tank at these angles. Water by distance.

Prints, for each window, what share of the picture is floor, open water, water surface, set, and end walls.
--fish adds life-size stand-ins (discus 16 cm, tetras 3 cm) to show size: they are placed by hand, mean nothing, and are left out of the shares.
--lower 0.5 puts the eye that far lower: somebody sitting. Then the surface grows and the floor shrinks.

This is the view's own plain box until the tank shell lands; the numbers below are the layout, to be moved into the scene's file.
Metres. A tank's own frame: u from its left end to its right, v up from its base, w back from its front glass.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import panes as PN
from aquarium.tools.common import renders

N_WATER = 1.333                    # air to water at the front glass
EYE = dict(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)     # somebody standing in front of each TV (owner, 24 Dec, 09:35). Written here only, until aquarium/scene/planted.json exists
ASPECT = 9 / 16
WIDE, HIGH, DEEP = 1.65, 1.65 * ASPECT, 0.60                          # the glass is the whole of the TV's picture; front to back is ours
SAND, LITTER, CARPET, WOOD, STONE, PLANT, FISH = range(7)
GREY = {SAND: .66, LITTER: .40, CARPET: .50, WOOD: .30, STONE: .56, PLANT: .44, FISH: .12}
SCREENS = {"south-screen": "LEFT TV (south)", "north-screen": "RIGHT TV (north)"}

# Which tank is behind which TV. `sand`: the floor's height at the front glass and at the back. `loss`: of a thing's own light per metre of
# water; `veil`: what the water itself looks like; `back`: the tank's back pane. The lamp is above the water and never in the picture: only
# its light is. The water stands at the picture's top edge (`air` 0), so the surface shows from below.
TANKS = {
    "south-screen": dict(key="discus", name="discus among roots and leaf litter", width=WIDE, height=HIGH, depth=DEEP, air=0.0,
                         sand=(0.05, 0.19), loss=1.15, veil=(.37, .33, .26), back=(.33, .29, .23),
                         lamp=dict(u=(0.35, 1.25), w=(0.14, 0.34), above=0.09, point=True)),
    "north-screen": dict(key="green", name="the green planted tank with tetras", width=WIDE, height=HIGH, depth=DEEP, air=0.0,
                         sand=(0.06, 0.29), loss=0.30, veil=(.66, .70, .66), back=(.80, .84, .82),
                         lamp=dict(u=(0.17, 1.48), w=(0.10, 0.50), above=0.15, point=False)),
}


def panes() -> dict[str, dict]:
    """Each TV at life size with its own standing eye: aquarium/service/panes.py's, and nothing else."""
    p = PN.panes(**EYE)
    for s in SCREENS:
        assert abs(p[s]["width"] - WIDE) < 1e-3 and abs(p[s]["height"] - HIGH) < 1e-3, "the glass is not the TV's picture"
    return {s: p[s] for s in SCREENS}


# ---------------------------------------------------------------------------------------------------------------- the two sets

class Set:
    """Capsules that taper (roots, branches, blades), ellipsoids turned about the upright (stones, leaves, bushes, fish), and a floor."""

    def __init__(self, tank: dict):
        self.t = tank
        self.cap: list[tuple] = []
        self.ell: list[tuple] = []
        self.mounds: list[tuple] = []
        self.water = tank["height"] - tank["air"]
        self.grow, self.fat = np.ones(3), 1.0                       # what limb() and ball() enlarge their places and thicknesses by

    def limb(self, points, r0, r1, kind=WOOD):
        p = np.asarray(points, float) * self.grow
        r = np.linspace(r0, r1, len(p)) * self.fat
        self.cap += [(p[i], p[i + 1], r[i], r[i + 1], kind) for i in range(len(p) - 1)]

    def ball(self, c, r, kind, yaw=0.0):
        self.ell.append((np.asarray(c, float) * self.grow, np.asarray(r, float) * self.grow, np.radians(yaw), kind))

    def freeze(self):
        c = self.cap
        self.A, self.B = (np.array([k[i] for k in c]) for i in (0, 1))
        self.RA, self.RB, self.CK = (np.array([k[i] for k in c]) for i in (2, 3, 4))
        self.BA = self.B - self.A
        self.BB = np.einsum("ij,ij->i", self.BA, self.BA)
        e = self.ell
        self.C, self.R = (np.array([k[i] for k in e]) for i in (0, 1))
        self.COS, self.SIN, self.EK = np.cos([k[2] for k in e]), np.sin([k[2] for k in e]), np.array([k[3] for k in e])
        self.RMIN = self.R.min(1)
        return self

    def floor(self, u, w):
        s0, s1 = self.t["sand"]
        k = np.clip(w / self.t["depth"], 0, 1)
        h = s0 + (s1 - s0) * k * k * (3 - 2 * k)
        for uc, wc, su, sw, a in self.mounds:
            h = h + a * np.exp(-((u - uc) / su) ** 2 - ((w - wc) / sw) ** 2)
        return h

    def ground(self, u, w):
        """What lies on the floor there: SAND, LITTER or CARPET."""
        if self.t["key"] == "discus":                       # leaves over nearly all of it; a patch of open sand at the front right
            bare = ((u - 1.23) / 0.32) ** 2 + ((w - 0.02) / 0.15) ** 2 < 1
            return np.where(bare, SAND, LITTER)
        k = np.clip(w / self.t["depth"], 0, 1)              # a sand path up the valley, narrowing as it climbs; carpet everywhere else
        path = np.abs(u - (0.64 + 0.13 * k)) < 0.14 - 0.095 * k
        return np.where(path, SAND, CARPET)

    def dist(self, p, kinds=False):
        """Metres to the nearest solid from each point (a safe underestimate), and what it is if asked."""
        out = np.empty(len(p))
        kind = np.empty(len(p), int) if kinds else None
        for i in range(0, len(p), 16384):
            q = p[i:i + 16384]
            pa = q[:, None, :] - self.A[None]
            h = np.clip(np.einsum("mnk,nk->mn", pa, self.BA) / self.BB, 0, 1)
            dc = np.linalg.norm(pa - h[..., None] * self.BA[None], axis=2) - (self.RA + (self.RB - self.RA) * h)
            e = q[:, None, :] - self.C[None]
            eu = e[..., 0] * self.COS + e[..., 2] * self.SIN
            ew = -e[..., 0] * self.SIN + e[..., 2] * self.COS
            k = np.sqrt((eu / self.R[:, 0]) ** 2 + (e[..., 1] / self.R[:, 1]) ** 2 + (ew / self.R[:, 2]) ** 2)
            de = (k - 1) * self.RMIN
            df = 0.7 * (q[:, 1] - self.floor(q[:, 0], q[:, 2]))
            jc, je = dc.argmin(1), de.argmin(1)
            a, b = dc[np.arange(len(q)), jc], de[np.arange(len(q)), je]
            out[i:i + 16384] = np.minimum(np.minimum(a, b), df)
            if kinds:
                kk = np.where(a < b, self.CK[jc], self.EK[je])
                kind[i:i + 16384] = np.where(df < np.minimum(a, b), self.ground(q[:, 0], q[:, 2]), kk)
        return (out, kind) if kinds else out


def discus_set(tank: dict, fish: bool) -> Set:
    """The root mass in the left third, hiding most of that end wall; one root arching over to the sand right of the middle; thin roots hanging from the surface at the back; the right half open water for the discus."""
    s = Set(tank)
    s.grow, s.fat = np.array([1.06, 1.33, 1.0]), 1.22                       # composed in a tank 1.56 x 0.70: grown to this glass
    crown = (0.36, 0.56, 0.36)
    s.limb([(0.30, 0.74, 0.40), crown], .052, .046)                                                    # the stump, coming down through the surface
    s.limb([crown, (0.60, 0.55, 0.31), (0.84, 0.44, 0.27), (1.00, 0.26, 0.24), (1.07, 0.05, 0.22)], .046, .020)   # the arch
    s.limb([crown, (0.74, 0.61, 0.42), (1.08, 0.57, 0.46), (1.38, 0.49, 0.44)], .026, .009)             # a long branch across the upper right: the discus hang under it
    s.limb([(0.60, 0.55, 0.31), (0.66, 0.66, 0.24), (0.70, 0.74, 0.20)], .016, .008)
    s.limb([(0.48, 0.10, 0.46), (0.85, 0.21, 0.50), (1.24, 0.25, 0.52), (1.52, 0.36, 0.50)], .030, .011)   # a low branch along the back
    s.limb([(0.10, 0.74, 0.50), (0.13, 0.46, 0.48)], .044, .036)                                        # a second stump at the left end
    s.limb([(0.13, 0.46, 0.48), (0.03, 0.22, 0.40), (0.02, 0.08, 0.34)], .026, .012)
    s.limb([(0.13, 0.46, 0.48), (0.26, 0.24, 0.54), (0.32, 0.12, 0.56)], .024, .012)
    s.limb([(0.84, 0.44, 0.27), (0.90, 0.24, 0.40), (0.93, 0.09, 0.46)], .018, .010)
    s.limb([crown, (0.25, 0.44, 0.27), (0.22, 0.27, 0.17), (0.09, 0.15, 0.16), (0.05, 0.03, 0.10)], .030, .012)
    s.limb([crown, (0.16, 0.40, 0.46), (0.06, 0.16, 0.52)], .028, .014)
    s.limb([crown, (0.46, 0.34, 0.44), (0.58, 0.12, 0.50)], .026, .012)
    s.limb([crown, (0.41, 0.36, 0.27), (0.35, 0.21, 0.24), (0.43, 0.05, 0.19)], .020, .009)
    s.limb([(0.22, 0.27, 0.17), (0.33, 0.17, 0.11), (0.52, 0.12, 0.13)], .015, .006)                      # a tangle, not a trestle: roots that leave the big ones and cross
    s.limb([(0.25, 0.44, 0.27), (0.10, 0.41, 0.20), (0.02, 0.50, 0.16)], .014, .006)
    s.limb([(0.35, 0.21, 0.24), (0.22, 0.14, 0.30), (0.16, 0.05, 0.24)], .013, .007)
    s.limb([(0.41, 0.36, 0.27), (0.54, 0.31, 0.20), (0.62, 0.36, 0.13)], .012, .004)
    s.limb([(0.60, 0.55, 0.31), (0.55, 0.38, 0.38), (0.68, 0.24, 0.40), (0.70, 0.08, 0.44)], .016, .008)
    s.limb([crown, (0.28, 0.64, 0.24), (0.12, 0.66, 0.18), (0.03, 0.62, 0.20)], .017, .006)
    for u, w, low, r in ((0.74, 0.56, 0.38, .008), (1.12, 0.56, 0.42, .007), (1.24, 0.52, 0.30, .009), (1.33, 0.47, 0.12, .011), (1.43, 0.55, 0.36, .008)):
        s.limb([(u, 0.74, w), (u - 0.015, (0.74 + low) / 2, w - 0.01), (u + 0.01, low, w - 0.02)], r, r * 0.55)   # roots hanging from above
    s.limb([(0.92, 0.075, 0.11), (1.20, 0.10, 0.16), (1.44, 0.14, 0.21)], .022, .010)                   # a fallen branch on the sand
    s.limb([(1.20, 0.10, 0.16), (1.30, 0.20, 0.10)], .008, .004)
    s.mounds += [(0.21, 0.42, 0.28, 0.16, 0.06)]
    s.grow, s.fat = np.ones(3), 1.0
    rng = np.random.default_rng(3)
    for _ in range(18):                                                                              # big leaves lying loose on top
        u, w = rng.uniform(0.05, 1.60), rng.uniform(0.03, 0.50)
        s.ball((u, float(s.floor(u, w)) + 0.004, w), (rng.uniform(.04, .07), .005, rng.uniform(.022, .038)), LITTER, rng.uniform(0, 180))
    if fish:
        for u, v, w, yaw in ((0.76, 0.44, 0.22, 10), (1.01, 0.58, 0.38, 172), (1.25, 0.48, 0.28, -20), (1.36, 0.64, 0.40, 200),
                             (0.60, 0.33, 0.40, 35), (1.48, 0.40, 0.20, 160), (0.95, 0.30, 0.15, -70)):
            s.ball((u, v, w), (.081, .076, .014), FISH, yaw)                                          # a discus: 16 cm long, 15 tall, 2.8 thick
        for _ in range(40):                                                                          # cardinals, a loose cloud low among the back roots
            s.ball((1.14, 0.36, 0.42) + rng.normal(0, 1, 3) * (.24, .05, .05), (.016, .0055, .0035), FISH, rng.normal(0, 40) + rng.choice((0, 180)))
    return s.freeze()


def green_set(tank: dict, fish: bool) -> Set:
    """Two planted mounds of stone and wood, the larger at the right, a path of pale sand climbing the valley between them to a bright back, stems behind, a carpet falling to the glass."""
    s = Set(tank)
    s.grow, s.fat = np.array([1.07, 1.33, 1.09]), 1.2                       # composed in a tank 1.54 x 0.65 x 0.55: grown to this glass
    s.mounds += [(1.155, 0.37, 0.28, 0.17, 0.12), (0.235, 0.435, 0.21, 0.15, 0.08), (0.66, 0.22, 0.15, 0.33, -0.025)]
    for c, r in (((1.06, 0.25, 0.32), (.17, .15, .12)), ((1.26, 0.20, 0.26), (.11, .10, .09)), ((0.90, 0.16, 0.24), (.09, .07, .07)),
                 ((1.18, 0.13, 0.13), (.06, .045, .05)), ((0.24, 0.18, 0.36), (.12, .10, .09)), ((0.38, 0.13, 0.26), (.07, .055, .06)),
                 ((0.50, 0.075, 0.10), (.035, .025, .03)), ((0.75, 0.085, 0.13), (.03, .022, .028))):
        s.ball(c, r, STONE, 20)
    root = (1.10, 0.30, 0.34)
    s.limb([root, (0.86, 0.46, 0.26), (0.70, 0.54, 0.20)], .028, .009)
    s.limb([root, (1.30, 0.48, 0.30), (1.42, 0.56, 0.26)], .024, .009)
    s.limb([root, (0.98, 0.44, 0.44), (0.90, 0.56, 0.50)], .020, .008)
    s.limb([root, (1.20, 0.40, 0.18), (1.26, 0.50, 0.10)], .018, .007)
    s.limb([(0.26, 0.22, 0.36), (0.40, 0.38, 0.28), (0.50, 0.46, 0.24)], .022, .008)
    s.limb([(0.26, 0.22, 0.36), (0.12, 0.40, 0.42)], .018, .008)
    for c, r in (((0.86, 0.475, 0.26), (.065, .030, .04)), ((1.30, 0.495, 0.30), (.055, .030, .04)), ((0.40, 0.395, 0.28), (.05, .028, .035)),
                 ((0.98, 0.455, 0.44), (.045, .026, .035)), ((1.08, 0.40, 0.32), (.10, .035, .08))):
        s.ball(c, r, PLANT)                                                                          # moss on the wood and the stone's crown
    rng = np.random.default_rng(5)
    for a in np.linspace(-75, 75, 7):                                                                 # a fern's blades arching out of the big stone
        lean, far = np.radians(a + rng.normal(0, 6)), rng.uniform(0.15, 0.22)
        out, up = far * np.sin(lean), far * (0.35 + 0.55 * np.cos(lean))
        s.limb([(0.99, 0.36, 0.25), (0.99 + 0.55 * out, 0.36 + up, 0.22), (0.99 + out, 0.36 + 0.8 * up, 0.19)], .021, .009, PLANT)
    for c, r in (((0.80, 0.15, 0.31), (.08, .06, .06)), ((1.37, 0.21, 0.36), (.09, .08, .07)), ((0.11, 0.16, 0.28), (.08, .06, .06)),
                 ((0.46, 0.13, 0.39), (.07, .05, .05))):
        s.ball(c, r, PLANT)                                                                          # low bushes in the middle ground
    s.grow, s.fat = np.ones(3), 1.0
    for u in np.arange(0.03, 1.60, 0.044):                                                           # stems behind: tall at both ends, low in the valley
        w = rng.uniform(0.47, 0.57)
        edge = min(abs(u - 0.71) / 0.55, 1.0)
        if edge < 0.30:                                                                              # nothing tall at the head of the valley: the bright back shows
            continue
        top = 0.36 + 0.38 * edge ** 1.5 + rng.uniform(-0.04, 0.04)
        base = float(s.floor(u, w))
        s.ball((u, (base + top) / 2, w), (.034, (top - base) / 2 + 0.02, .034), PLANT)
    for k in range(6):                                                                               # ribbons to the surface, folding over along it
        u, w = 1.48 + 0.02 * k, 0.54 - 0.012 * k
        s.limb([(u, 0.27, w), (u + 0.01, s.water - 0.01, w), (u - 0.10 - 0.03 * k, s.water - 0.004, w - 0.05)], .006, .005, PLANT)
    if fish:
        for _ in range(60):                                                                          # tetras: one shoal over the path, all much one way
            s.ball((0.70, 0.50, 0.26) + rng.normal(0, 1, 3) * (.20, .05, .06), (.016, .0055, .0035), FISH, rng.normal(15, 14))
    return s.freeze()


BUILD = {"discus": discus_set, "green": green_set}


# ---------------------------------------------------------------------------------------------------------------- the picture

def march(o, d, far, dist, steps=110):
    """(metres along each ray to the first solid, whether there is one before `far`)."""
    t, live, hit = np.zeros(len(o)), np.arange(len(o)), np.zeros(len(o), bool)
    for _ in range(steps):
        if not len(live):
            break
        s = dist(o[live] + t[live, None] * d[live])
        done = s < 0.0012
        hit[live[done]] = True
        t[live[~done]] += np.maximum(0.92 * s[~done], 0.0015)
        live = live[~done]
        live = live[t[live] < far[live]]
    return t, hit


def tone(s: Set, p, kind):
    """A solid's own grey, with enough pattern to tell leaves from sand from carpet."""
    g = np.array([GREY[k] for k in range(7)])[kind]
    u, w = p[:, 0], p[:, 2]
    row = np.floor(w / 0.05)
    cell = np.floor(u / 0.075 + 0.5 * (row % 2)) * 57.0 + row * 131.0
    leaf = (np.sin(cell * 12.9898) * 43758.5453) % 1.0
    g = np.where(kind == LITTER, g * (0.62 + 0.75 * leaf), g)
    g = np.where(kind == CARPET, g * (0.86 + 0.14 * np.sin(u * 160) * np.sin(w * 190 + 1)), g)
    g = np.where(kind == PLANT, g * (0.88 + 0.12 * np.sin(p[:, 1] * 120 + u * 60)), g)
    return g


def shade(s: Set, p, kind):
    e = 0.002
    n = np.stack([s.dist(p + e * np.eye(3)[k]) - s.dist(p - e * np.eye(3)[k]) for k in range(3)], -1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    lamp = s.t["lamp"]
    at = np.array([(lamp["u"][0] + lamp["u"][1]) / 2, s.t["height"] + lamp["above"], (lamp["w"][0] + lamp["w"][1]) / 2])
    if lamp["point"]:                                         # one narrow lamp: a pool of light under it
        to = at - p
        r = np.linalg.norm(to, axis=1, keepdims=True)
        to, power = to / r, 1.25 / (1 + (r[:, 0] / 0.95) ** 2)
    else:                                                     # a broad panel: even light from above and a little from the front
        to, power = np.broadcast_to(np.array([0.05, 0.96, -0.27]), p.shape), np.full(len(p), 0.85)
    room = (s.water - p[:, 1]) / np.maximum(to[:, 1], 0.05)
    lit = ~march(p + 0.006 * n, to, np.minimum(room, 1.1), s.dist, 40)[1]
    return tone(s, p, kind) * (0.30 + 0.12 * n[:, 1] + power * lit * np.clip(np.einsum("ij,ij->i", n, to), 0, 1))


def trace(s: Set, o, d, path, bounce=True):
    """Colour, first thing met, and how far behind the glass that is (in a mirror: what it shows), for rays already in the water. Things: a kind (0..6), 10 back pane, 11 end wall, 12 surface, 13 front or floor glass."""
    t_, veil, back = s.t, np.array(s.t["veil"]), np.array(s.t["back"])
    big = np.full(len(o), 1e9)
    with np.errstate(divide="ignore", invalid="ignore"):
        tu = np.where(d[:, 0] < 0, -o[:, 0] / d[:, 0], np.where(d[:, 0] > 0, (t_["width"] - o[:, 0]) / d[:, 0], big))
        tv = np.where(d[:, 1] > 0, (s.water - o[:, 1]) / d[:, 1], np.where(d[:, 1] < 0, -o[:, 1] / d[:, 1], big))
        tw = np.where(d[:, 2] > 0, (t_["depth"] - o[:, 2]) / d[:, 2], np.where(d[:, 2] < 0, -o[:, 2] / d[:, 2], big))
    far = np.minimum(np.minimum(tu, tv), tw)
    plane = np.where(far == tu, 11, np.where(far == tv, np.where(d[:, 1] > 0, 12, 13), np.where(d[:, 2] > 0, 10, 13)))
    t, hit = march(o, d, far, s.dist)
    what = plane.copy()
    deep = np.maximum(o[:, 2] + np.where(hit, t, far) * d[:, 2], 1e-4)
    col = np.empty((len(o), 3))
    keep = np.exp(-t_["loss"] * (path + np.where(hit, t, far)))[:, None]
    if hit.any():
        p = o[hit] + t[hit, None] * d[hit]
        kind = s.dist(p, kinds=True)[1]
        what[hit] = kind
        col[hit] = shade(s, p, kind)[:, None] * np.ones(3)
    q = o + far[:, None] * d
    m = ~hit & (plane == 10)
    col[m] = back * (0.72 + 0.40 * (q[m, 1] / s.water))[:, None]             # the back pane: lit, brighter towards the lamp
    m = ~hit & (plane == 13)
    col[m] = veil * 0.8
    for which, axis in ((11, 0), (12, 1)):                                   # mirrors: the end walls and the surface from below
        m = ~hit & (plane == which)
        if not m.any():
            continue
        if not bounce:
            col[m] = veil
            continue
        r = d[m].copy()
        r[:, axis] *= -1
        if which == 12:                                                      # the surface is never quite flat
            r[:, 0] += 0.05 * np.sin(q[m, 0] * 37 + q[m, 2] * 23)
            r[:, 2] += 0.05 * np.sin(q[m, 2] * 41 - q[m, 0] * 17)
            r /= np.linalg.norm(r, axis=1, keepdims=True)
        again, _, deep[m] = trace(s, q[m] + 1e-4 * r, r, path[m] + far[m], bounce=False)
        col[m] = again * (0.90 if which == 12 else 0.80)
        if which == 12:                                                      # the lamp's own light in the ripples: glints, thickest under the lamp
            lamp = t_["lamp"]
            u, w = q[m, 0], q[m, 2]
            under = np.exp(-(np.maximum(np.maximum(lamp["u"][0] - u, u - lamp["u"][1]), 0) / .10) ** 2 - (np.maximum(np.maximum(lamp["w"][0] - w, w - lamp["w"][1]), 0) / .10) ** 2)
            wave = np.sin(u * 61 + 2.1 * np.sin(w * 47)) + np.sin(w * 83 - u * 29 + 1.7 * np.sin(u * 37))
            col[m] += (under * (0.10 + 0.75 * np.clip(wave - 1.0, 0, 1)))[:, None]
        keep[m] = 1.0
    return col * keep + veil * (1 - keep), what, deep


def window(pane: dict, tank: dict, size: tuple[int, int], fish: bool, lower: float = 0.0, part=(0.0, 0.0, 1.0, 1.0)):
    """(the picture, a map of what each pixel shows, how far behind the glass that is). Every pixel is the front glass.
    `part`: only this much of it, from the left and the top (u0, v0, u1, v1): a closer look from the same eye."""
    nx, ny = size
    eye = pane["eye"] - np.array([0.0, lower, 0.0])
    gx, gy = np.meshgrid(part[0] + (part[2] - part[0]) * (np.arange(nx) + .5) / nx, 1 - part[1] - (part[3] - part[1]) * (np.arange(ny) + .5) / ny)
    o = np.stack([gx.ravel() * WIDE, gy.ravel() * HIGH, np.zeros(nx * ny)], 1)       # on the glass, in the tank's own frame
    d = o - (eye - pane["ll"]) * (1, 1, -1)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    d = d / np.array([N_WATER, N_WATER, 1.0])                                        # Snell at a flat pane: the sideways parts shrink by 1.333
    d[:, 2] = np.sqrt(1 - d[:, 0] ** 2 - d[:, 1] ** 2)
    img, what, deep = trace(BUILD[tank["key"]](tank, fish), o, d, np.zeros(nx * ny))
    return np.clip(img, 0, 1).reshape(ny, nx, 3), what.reshape(ny, nx), deep.reshape(ny, nx)


def shares(what: np.ndarray) -> dict[str, float]:
    n = what.size
    f = lambda *k: float(np.isin(what, k).sum()) / n
    return {"floor": f(SAND, LITTER, CARPET), "open water": f(10, 13), "water surface": f(12), "set": f(WOOD, STONE, PLANT), "end walls": f(11),
            "floor: leaf litter": f(LITTER), "floor: carpet": f(CARPET), "floor: bare sand": f(SAND), "set: wood": f(WOOD), "set: stone": f(STONE),
            "set: plants": f(PLANT), "fish (stand-ins)": f(FISH)}


def _font(px: int):
    for name in ("DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            pass
    return ImageFont.load_default()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=640, help="of one window's picture")
    ap.add_argument("--fish", action="store_true", help="life-size stand-ins, for size only")
    ap.add_argument("--lower", type=float, default=0.0, help="the eye this many metres lower: 0.5 is somebody sitting")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    size = a.width, a.width * 9 // 16
    pn, shots = panes(), []
    for screen in SCREENS:                                                   # the left TV first
        tank = TANKS[screen]
        img, what, _ = window(pn[screen], tank, size, a.fish, a.lower)
        sh = shares(what)
        print(f"{screen} ({SCREENS[screen]}): {tank['name']}. {tank['width']:.2f} x {tank['height']:.2f} x {tank['depth']:.2f} m, its front glass the whole picture; "
              f"eye {pn[screen]['eye'][2]:.2f} m back, {pn[screen]['eye'][1] - a.lower:+.2f} m from the middle's height")
        print("  " + ", ".join(f"{k} {sh[k]:.1%}" for k in ("floor", "open water", "water surface", "set", "end walls")))
        print("  " + ", ".join(f"{k} {v:.1%}" for k, v in sh.items() if ":" in k and v > 0)
              + (f", fish stand-ins {sh['fish (stand-ins)']:.1%} (run without --fish for the shares)" if a.fish else ""), flush=True)
        shots.append((screen, tank, img))
    gap, strip = 14, max(26, a.width // 22)
    sheet = Image.new("RGB", (2 * size[0] + gap, size[1] + strip), (18, 18, 18))
    pen = ImageDraw.Draw(sheet)
    for i, (screen, tank, img) in enumerate(shots):
        x = i * (size[0] + gap)
        sheet.paste(Image.fromarray((255 * img ** (1 / 2.2)).astype(np.uint8)), (x, 0))
        note = (f"{SCREENS[screen]}: {tank['name']}. {tank['width']:.2f} x {tank['height']:.2f} x {tank['depth']:.2f} m, life size: the TV is its front glass"
                + (". Fish are stand-ins, for size" if a.fish else ""))
        px = int(strip * 0.55)
        while px > 7 and pen.textlength(note, font=_font(px)) > size[0] - 12:
            px -= 1
        pen.text((x + 6, size[1] + (strip - px) * 0.4), note, fill=(225, 225, 225), font=_font(px))
    out = Path(a.out) if a.out else renders() / "planted_sketch.jpg"
    sheet.save(out, quality=90)
    print(out)


if __name__ == "__main__":
    main()
