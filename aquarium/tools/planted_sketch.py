"""The planted view's two tanks as plain grey solids, through both real TVs from the room's eye, without Unreal: for composing them.

    PYTHONPATH=. chrt -i 0 taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
        ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.planted_sketch [--width 960] [--fish] [--eye own] [--lower 0.5] [--out file.jpg]

A tank per screen (docs/AQUARIUM_VIEWS.md): discus among roots and leaf litter behind one TV, the green planted tank with tetras behind
the other. Each is a glass box at life size, smaller than the TV, so that its ends, its waterline and its lamp are in the picture.
Rays from the eye bend at the front glass as they do in a real tank (water 1.333), then meet a few capsules, ellipsoids and a sloping floor.
The surface from below and the end walls are mirrors, as in a real tank at these angles. Water by distance.

Prints, for each window, what share of the picture is floor, open water, water surface, set, and walls or rim.
--fish adds life-size stand-ins (discus 15 cm, tetras 3 cm) to show size: they are placed by hand, mean nothing, and are left out of the shares.
--eye own looks at each tank from straight in front of its own pane instead of from the room's eye (the owner's other choice).
--lower 0.5 puts the eye that far below the room's recorded point: somebody sitting. Then the surface grows and the floor shrinks.

This is the view's own plain box until the tank shell lands; the numbers below are the layout, to be moved into the scene's file.
Metres. A tank's own frame: u from its left end to its right, v up from its base, w back from its front glass.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import smconfig
from aquarium.service import views
from aquarium.tools.common import renders

N_WATER = 1.333                    # air to water at the front glass
GLASS = 0.012                      # the panes' thickness: what shows of their edges
WALL_GAP = 0.08                    # from the tank's back pane to the lit wall of the room behind it
ASPECT = 9 / 16
SAND, LITTER, CARPET, WOOD, STONE, PLANT, FISH = range(7)
GREY = {SAND: .66, LITTER: .40, CARPET: .50, WOOD: .30, STONE: .56, PLANT: .44, FISH: .12}
SCREENS = {"south-screen": "LEFT TV (south)", "north-screen": "RIGHT TV (north)"}

# Which tank stands behind which TV, and its glass: width, height, depth (front to back). `foot`: its base above the pane's lower edge (a strip
# of the stand shows); `air`: from the rim down to the waterline; `sand`: the floor's height at the front glass and at the back.
# `loss`: of a thing's own light per metre of water; `veil`: what the water itself looks like; `back`: the tank's back pane.
TANKS = {
    "south-screen": dict(key="discus", name="discus among roots and leaf litter", width=1.56, height=0.70, depth=0.60, foot=0.02, air=0.03,
                         sand=(0.04, 0.17), loss=1.15, veil=(.37, .33, .26), back=(.33, .29, .23),
                         lamp=dict(u=(0.22, 0.96), w=(0.14, 0.34), above=0.09, thick=0.04, point=True)),
    "north-screen": dict(key="green", name="the green planted tank with tetras", width=1.54, height=0.65, depth=0.55, foot=0.02, air=0.025,
                         sand=(0.05, 0.24), loss=0.30, veil=(.66, .70, .66), back=(.80, .84, .82),
                         lamp=dict(u=(0.17, 1.37), w=(0.10, 0.45), above=0.15, thick=0.03, point=False)),
}


def panes() -> dict[str, dict]:
    """Each TV at life size: the middle of its glass, its width, and the room's eye for it. As aquarium/tools/bigtank_tank.py panes()."""
    room = smconfig.deep_merge(*(smconfig.read_data(smconfig.path("lights", n)) or {} for n in ("space.added.yaml", "space.yaml")))
    point = room["points"][views.VIEWPOINT]["at"]
    tv = {f: a for f, a in room["appliances"].items() if a.get("plane")}
    height = float(np.mean([a["at"][2] for a in tv.values()]))
    back = abs(point[0] - next(iter(tv.values()))["at"][0])                      # the TVs hang on the west wall: x is the way to it
    out = {}
    for s, w in views.windows().items():
        if s not in SCREENS:
            continue
        w = {k: np.array(v) / views.SCALE for k, v in w.items()}
        mid = (w["lr"] + w["ul"]) / 2
        out[s] = {"mid": mid, "width": float(w["lr"][0] - w["ll"][0]), "eye": np.array([w["eye"][0], point[2] - height, back])}
    return out


# ---------------------------------------------------------------------------------------------------------------- the two sets

class Set:
    """Capsules that taper (roots, branches, blades), ellipsoids turned about the upright (stones, leaves, bushes, fish), and a floor."""

    def __init__(self, tank: dict):
        self.t = tank
        self.cap: list[tuple] = []
        self.ell: list[tuple] = []
        self.mounds: list[tuple] = []
        self.water = tank["height"] - tank["air"]

    def limb(self, points, r0, r1, kind=WOOD):
        p = np.asarray(points, float)
        r = np.linspace(r0, r1, len(p))
        self.cap += [(p[i], p[i + 1], r[i], r[i + 1], kind) for i in range(len(p) - 1)]

    def ball(self, c, r, kind, yaw=0.0):
        self.ell.append((np.asarray(c, float), np.asarray(r, float), np.radians(yaw), kind))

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
            bare = ((u - 1.16) / 0.30) ** 2 + ((w - 0.02) / 0.15) ** 2 < 1
            return np.where(bare, SAND, LITTER)
        k = np.clip(w / self.t["depth"], 0, 1)              # a sand path up the valley, narrowing as it climbs; carpet everywhere else
        path = np.abs(u - (0.60 + 0.12 * k)) < 0.13 - 0.09 * k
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
    """Seen from the right (the room's middle): the root mass in the left third, in front of the end wall that shows; one root arching over
    to the sand right of the middle; thin roots hanging from the surface at the back; the right half open water for the discus."""
    s = Set(tank)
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
    s.limb([crown, (0.22, 0.36, 0.24), (0.14, 0.16, 0.15), (0.10, 0.03, 0.12)], .030, .014)
    s.limb([crown, (0.16, 0.40, 0.46), (0.06, 0.16, 0.52)], .028, .014)
    s.limb([crown, (0.46, 0.34, 0.44), (0.58, 0.12, 0.50)], .026, .012)
    s.limb([crown, (0.38, 0.30, 0.30), (0.42, 0.05, 0.26)], .020, .010)
    for u, w, low, r in ((0.74, 0.56, 0.38, .008), (1.12, 0.56, 0.42, .007), (1.24, 0.52, 0.30, .009), (1.33, 0.47, 0.12, .011), (1.43, 0.55, 0.36, .008)):
        s.limb([(u, 0.74, w), (u - 0.015, (0.74 + low) / 2, w - 0.01), (u + 0.01, low, w - 0.02)], r, r * 0.55)   # roots hanging from above
    s.limb([(0.92, 0.075, 0.11), (1.20, 0.10, 0.16), (1.44, 0.14, 0.21)], .022, .010)                   # a fallen branch on the sand
    s.limb([(1.20, 0.10, 0.16), (1.30, 0.20, 0.10)], .008, .004)
    s.mounds += [(0.20, 0.42, 0.26, 0.16, 0.05)]
    rng = np.random.default_rng(3)
    for _ in range(16):                                                                              # big leaves lying loose on top
        u, w = rng.uniform(0.05, 1.50), rng.uniform(0.03, 0.50)
        s.ball((u, float(s.floor(u, w)) + 0.004, w), (rng.uniform(.04, .07), .005, rng.uniform(.022, .038)), LITTER, rng.uniform(0, 180))
    if fish:
        for u, v, w, yaw in ((0.72, 0.33, 0.22, 10), (0.95, 0.44, 0.38, 172), (1.18, 0.36, 0.28, -20), (1.30, 0.50, 0.40, 200),
                             (0.56, 0.24, 0.40, 35), (1.42, 0.30, 0.20, 160), (0.88, 0.20, 0.15, -70)):
            s.ball((u, v, w), (.075, .070, .013), FISH, yaw)                                          # a discus: 15 cm long, 14 tall, 2.6 thick
        for _ in range(40):                                                                          # cardinals, a loose cloud low among the back roots
            s.ball((1.08, 0.27, 0.42) + rng.normal(0, 1, 3) * (.24, .05, .05), (.016, .0055, .0035), FISH, rng.normal(0, 40) + rng.choice((0, 180)))
    return s.freeze()


def green_set(tank: dict, fish: bool) -> Set:
    """Seen from the left (the room's middle): two planted mounds of stone and wood, the larger at the right in front of the end wall that
    shows, a path of pale sand climbing the valley between them to a bright back, stems behind, a carpet falling to the glass."""
    s = Set(tank)
    s.mounds += [(1.08, 0.34, 0.26, 0.16, 0.09), (0.22, 0.40, 0.20, 0.14, 0.06), (0.62, 0.20, 0.14, 0.30, -0.02)]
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
    for u in np.arange(0.03, 1.48, 0.042):                                                           # stems behind: tall at both ends, low in the valley
        w = rng.uniform(0.43, 0.52)
        edge = min(abs(u - 0.66) / 0.5, 1.0)
        if edge < 0.30:                                                                              # nothing tall at the head of the valley: the bright back shows
            continue
        top = 0.27 + 0.28 * edge ** 1.5 + rng.uniform(-0.03, 0.03)
        base = float(s.floor(u, w))
        s.ball((u, (base + top) / 2, w), (.032, (top - base) / 2 + 0.02, .032), PLANT)
    for k in range(6):                                                                               # ribbons to the surface, folding over along it
        u, w = 1.38 + 0.02 * k, 0.50 - 0.012 * k
        s.limb([(u, 0.20, w), (u + 0.01, s.water - 0.01, w), (u - 0.10 - 0.03 * k, s.water - 0.004, w - 0.05)], .006, .005, PLANT)
    if fish:
        for _ in range(60):                                                                          # tetras: one shoal over the path, all much one way
            s.ball((0.64, 0.34, 0.24) + rng.normal(0, 1, 3) * (.20, .05, .06), (.016, .0055, .0035), FISH, rng.normal(15, 14))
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
        to, power = to / r, 1.25 / (1 + (r[:, 0] / 0.75) ** 2)
    else:                                                     # a broad panel: even light from above and a little from the front
        to, power = np.broadcast_to(np.array([0.05, 0.96, -0.27]), p.shape), np.full(len(p), 0.85)
    room = (s.water - p[:, 1]) / np.maximum(to[:, 1], 0.05)
    lit = ~march(p + 0.006 * n, to, np.minimum(room, 0.9), s.dist, 36)[1]
    return tone(s, p, kind) * (0.30 + 0.12 * n[:, 1] + power * lit * np.clip(np.einsum("ij,ij->i", n, to), 0, 1))


def trace(s: Set, o, d, path, bounce=True):
    """Colour and first thing met by rays already in the water. Things: a kind (0..6), 10 back pane, 11 end wall, 12 surface, 13 front or floor glass."""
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
        again, _ = trace(s, q[m] + 1e-4 * r, r, path[m] + far[m], bounce=False)
        col[m] = again * (0.90 if which == 12 else 0.82)
        keep[m] = 1.0
    return col * keep + veil * (1 - keep), what


def window(pane: dict, tank: dict, size: tuple[int, int], fish: bool, own_eye: bool, lower: float = 0.0):
    """(the picture, a map of what each pixel shows, the tank's place in it)."""
    nx, ny = size
    wide, high = pane["width"], pane["width"] * ASPECT
    eye = pane["eye"].copy()
    if own_eye:
        eye[0] = pane["mid"][0]
    eye[1] -= lower
    gx, gy = np.meshgrid((np.arange(nx) + .5) / nx - .5, .5 - (np.arange(ny) + .5) / ny)
    o = np.stack([pane["mid"][0] + gx.ravel() * wide, pane["mid"][1] + gy.ravel() * high, np.zeros(nx * ny)], 1)
    d = o - eye
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    W, H, D = tank["width"], tank["height"], tank["depth"]
    x0, y0 = pane["mid"][0] - W / 2, pane["mid"][1] - high / 2 + tank["foot"]
    u, v = o[:, 0] - x0, o[:, 1] - y0
    s = BUILD[tank["key"]](tank, fish)
    img = np.zeros((nx * ny, 3))
    what = np.full(nx * ny, 20)                                              # 20 the room's wall behind, 21 lamp, 22 stand, 15 rim and glass edges
    # the room behind and above the tank, in air: the lit wall, the lamp, the stand, and the near end pane seen from outside
    lamp = tank["lamp"]
    zw = -(D + WALL_GAP)
    hit_w = o + (zw / d[:, 2:3]) * d
    lx, ly = x0 + (lamp["u"][0] + lamp["u"][1]) / 2, y0 + H + lamp["above"]
    glow = np.exp(-((hit_w[:, 0] - lx) / (0.55 * (lamp["u"][1] - lamp["u"][0]) + 0.25)) ** 2) * np.exp(-np.abs(hit_w[:, 1] - ly) / 0.35)
    img[:] = (0.34 + 0.40 * glow)[:, None]
    lo = np.array([x0 + lamp["u"][0], y0 + H + lamp["above"], -lamp["w"][1]])
    hi = np.array([x0 + lamp["u"][1], y0 + H + lamp["above"] + lamp["thick"], -lamp["w"][0]])
    with np.errstate(divide="ignore", invalid="ignore"):
        a, b = (lo - eye) / d, (hi - eye) / d
    near, far = np.minimum(a, b).max(1), np.maximum(a, b).min(1)
    m = near < far
    under = m & (np.minimum(a, b).argmax(1) == 1)                            # entered through the lamp's underside: its lit face
    img[m], what[m] = 0.10, 21
    img[under] = 0.97
    m = v < 0
    img[m], what[m] = 0.07, 22
    for side, x in ((0, x0), (1, x0 + W)):                                   # an end pane seen from outside, when the eye is beyond that end
        with np.errstate(divide="ignore", invalid="ignore"):
            te = (x - eye[0]) / d[:, 0]
        pe = eye + te[:, None] * d
        m = (te > 0) & (pe[:, 2] < 0) & (pe[:, 2] > -D) & (pe[:, 1] > y0) & (pe[:, 1] < y0 + H) & ((u > W) if side else (u < 0))
        img[m], what[m] = 0.42 - 0.18 * (-pe[m, 2] / D)[:, None], 15
    # the tank's face
    face = (u >= 0) & (u <= W) & (v >= 0) & (v <= H)
    edge = face & ((u < GLASS) | (u > W - GLASS) | (v < GLASS) | (v > H - 0.004))
    above = face & ~edge & (v > s.water)
    img[above], what[above] = img[above] * 0.86 + 0.06, 15                   # the strip of glass above the waterline
    line = face & ~edge & (np.abs(v - s.water) < 0.003)
    img[edge], what[edge] = (.62, .70, .66), 15
    wet = face & ~edge & (v <= s.water)
    dw = d[wet] / np.array([N_WATER, N_WATER, 1.0])                           # Snell at a flat pane: the sideways parts shrink by 1.333
    dw[:, 2] = -np.sqrt(1 - dw[:, 0] ** 2 - dw[:, 1] ** 2)
    col, hits = trace(s, np.stack([u[wet], v[wet], np.zeros(wet.sum())], 1), dw * (1, 1, -1), np.zeros(wet.sum()))
    img[wet], what[wet] = col, hits
    img[line], what[line] = 0.20, 15
    place = dict(face=float(face.mean()), eye_off=float(eye[0] - pane["mid"][0]))
    return np.clip(img, 0, 1).reshape(ny, nx, 3), what.reshape(ny, nx), place


def shares(what: np.ndarray) -> dict[str, float]:
    n = what.size
    f = lambda *k: float(np.isin(what, k).sum()) / n
    return {"floor": f(SAND, LITTER, CARPET), "open water": f(10, 13), "water surface": f(12), "set": f(WOOD, STONE, PLANT),
            "walls or rim": f(11, 15), "outside the tank": f(20, 21, 22),
            "floor: leaf litter": f(LITTER), "floor: carpet": f(CARPET), "floor: bare sand": f(SAND), "set: wood": f(WOOD), "set: stone": f(STONE),
            "set: plants": f(PLANT), "walls: end wall (a mirror)": f(11), "walls: rim and glass edges": f(15), "outside: lit wall": f(20),
            "outside: lamp": f(21), "outside: stand": f(22), "fish (stand-ins)": f(FISH)}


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
    ap.add_argument("--eye", choices=("room", "own"), default="room")
    ap.add_argument("--lower", type=float, default=0.0, help="the eye this many metres below the room's point: 0.5 is somebody sitting")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    size = a.width, a.width * 9 // 16
    pn, shots = panes(), []
    for screen in SCREENS:                                                   # the left TV first
        tank = TANKS[screen]
        img, what, place = window(pn[screen], tank, size, a.fish, a.eye == "own", a.lower)
        sh = shares(what)
        print(f"{screen} ({SCREENS[screen]}): {tank['name']}. Tank {tank['width']:.2f} x {tank['height']:.2f} x {tank['depth']:.2f} m, "
              f"its face {place['face']:.0%} of the picture; eye {place['eye_off']:+.2f} m from the pane's middle, {pn[screen]['eye'][2]:.2f} m back, {pn[screen]['eye'][1] - a.lower:+.2f} m from its height")
        print("  " + ", ".join(f"{k} {sh[k]:.1%}" for k in ("floor", "open water", "water surface", "set", "walls or rim", "outside the tank")))
        print("  " + ", ".join(f"{k} {v:.1%}" for k, v in sh.items() if ":" in k and v > 0)
              + (f", fish stand-ins {sh['fish (stand-ins)']:.1%} (run without --fish for the shares)" if a.fish else ""), flush=True)
        shots.append((screen, tank, img))
    gap, strip = 14, max(26, a.width // 22)
    sheet = Image.new("RGB", (2 * size[0] + gap, size[1] + strip), (18, 18, 18))
    pen = ImageDraw.Draw(sheet)
    for i, (screen, tank, img) in enumerate(shots):
        x = i * (size[0] + gap)
        sheet.paste(Image.fromarray((255 * img ** (1 / 2.2)).astype(np.uint8)), (x, 0))
        note = (f"{SCREENS[screen]}: {tank['name']}. Glass {tank['width']:.2f} x {tank['height']:.2f} x {tank['depth']:.2f} m, life size"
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
