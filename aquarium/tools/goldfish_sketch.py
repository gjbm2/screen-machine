"""The two goldfish tanks as plain grey solids, seen through both real TVs from the room's eye: for composing their layouts. No Unreal.

    chrt -i 0 taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.goldfish_sketch
        [--out sketch.jpg] [--width 800] [--eye room|centre] [--tank 1.56x0.72x0.55] [--no-fish]

A tank per screen (docs/AQUARIUM_VIEWS.md): each TV is a pane, at life size, onto a niche in the wall. In the niche stands a rimless glass tank
smaller than the pane, so its ends, its waterline, the lamp over it and the lit wall behind it are in the picture. The south TV (on the left)
has the castle tank, the north TV the stone tank.

The windows and the eye come from the room as recorded (aquarium/service/views.py), at life size as aquarium/tools/bigtank_tank.py panes()
takes them. Rays go from the eye through the pane. Inside the water a ray runs on with its depth stretched by K: the same picture as squashing
the water's depth by 1/K and leaving the eye alone (research_notes/Aquarium views/gaps-and-answers.md, section 2). Air is not squashed.

Prints, for each window, the share of the picture that is gravel floor, open water, water surface, set, and walls or rim. The fish are life-size
stand-ins and are left out of the shares. The layout's numbers are this file's constants until the tank shell and the scene's own file exist.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import smconfig
from aquarium.service import views
from aquarium.tools.common import renders

K = 1.36                      # how much shallower water looks from the room (one constant for every tank view)

# The tank, life size, metres. Outside measurements; the same shell for both screens, a different layout in each.
TANK = {
    "width": 1.56, "height": 0.72, "depth": 0.55,
    "glass": 0.012,           # pane thickness: the edge that shows at each end and along the top
    "base": 0.02,             # the bottom pane and its mat
    "sill": 0.03,             # the tank's foot above the picture's lower edge: a strip of shelf shows
    "waterline": 0.035,       # the water's surface below the top edge of the glass
    "offset": 0.0,            # the tank's middle to the right of the pane's middle
    "behind": 0.12,           # from the tank's back to the niche's wall
}
LAMP = {"over": 0.10, "thick": 0.03, "inset": 0.16, "deep": (0.25, 0.75)}     # a bar hung over the water: its gap, size, and how far in from each end and the front

SCREENS = ("south-screen", "north-screen")        # the left TV, the right TV
TITLES = {"south-screen": "LEFT TV: the castle tank", "north-screen": "RIGHT TV: the stone tank"}      # for the sketch's labels only
KINDS = ("floor", "water", "surface", "set", "ends", "rim", "lamp", "surround", "fish")
WATER_TINT = np.array([.34, .44, .50])
FOG = 0.55                    # per metre of water: a sketch's haze, not the scene's water


# ---------------------------------------------------------------- the solids

def _rot(turn: float = 0.0, lean: float = 0.0) -> np.ndarray:
    """Lean (degrees, the upright tips towards its own right), then turn about the upright (degrees, anticlockwise seen from above)."""
    t, l = np.radians(turn), np.radians(lean)
    ry = np.array([[np.cos(t), 0, np.sin(t)], [0, 1, 0], [-np.sin(t), 0, np.cos(t)]])
    rz = np.array([[np.cos(l), -np.sin(l), 0], [np.sin(l), np.cos(l), 0], [0, 0, 1]])
    return ry @ rz


def solid(shape: str, c, r, grey: float, kind: str = "set", turn: float = 0.0, lean: float = 0.0) -> dict:
    """A ball, box or tube (upright axis) of half-sizes r at c, in the tank's own metres: u along the front from its left end, v up from the
    inside bottom, q back from the front glass."""
    return {"shape": shape, "c": np.asarray(c, float), "r": np.asarray(r, float), "R": _rot(turn, lean), "grey": grey, "kind": kind}


def group(c, turn: float, lean: float, parts: list[dict]) -> list[dict]:
    """Parts written about their own origin, stood at c, leaning and turned together."""
    R = _rot(turn, lean)
    return [{**p, "c": np.asarray(c, float) + R @ p["c"], "R": R @ p["R"]} for p in parts]


def _hit(s: dict, o: np.ndarray, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(how far along each ray the solid is met, inf where it is not; its outward direction there)."""
    oo, dd = ((o - s["c"]) @ s["R"]) / s["r"], (d @ s["R"]) / s["r"]
    t, n = np.full(len(o), np.inf), np.zeros_like(o)
    with np.errstate(divide="ignore", invalid="ignore"):
        if s["shape"] == "ball":
            a, b, c = (dd * dd).sum(1), (oo * dd).sum(1), (oo * oo).sum(1) - 1
            disc = b * b - a * c
            tt = (-b - np.sqrt(np.maximum(disc, 0))) / a
            ok = (disc > 0) & (tt > 1e-6)
            t[ok] = tt[ok]
            n[ok] = oo[ok] + tt[ok, None] * dd[ok]
        elif s["shape"] == "box":
            t1, t2 = (-1 - oo) / dd, (1 - oo) / dd
            lo, hi = np.minimum(t1, t2), np.maximum(t1, t2)
            near, far = np.nanmax(lo, 1), np.nanmin(hi, 1)
            ok = (far > near) & (near > 1e-6)
            t[ok] = near[ok]
            ax = np.nanargmax(lo, 1)[ok]
            n[ok, ax] = -np.sign(dd[ok, ax])
        else:                                                     # tube: its side, then the end that faces the ray
            a, b, c = dd[:, 0] ** 2 + dd[:, 2] ** 2, oo[:, 0] * dd[:, 0] + oo[:, 2] * dd[:, 2], oo[:, 0] ** 2 + oo[:, 2] ** 2 - 1
            disc = b * b - a * c
            tt = (-b - np.sqrt(np.maximum(disc, 0))) / a
            ok = (disc > 0) & (tt > 1e-6) & (np.abs(oo[:, 1] + tt * dd[:, 1]) <= 1)
            t[ok] = tt[ok]
            side = oo[ok] + tt[ok, None] * dd[ok]
            side[:, 1] = 0
            n[ok] = side
            end = -np.sign(dd[:, 1])
            tc = (end - oo[:, 1]) / dd[:, 1]
            pc = oo + tc[:, None] * dd
            ok = (tc > 1e-6) & (tc < t) & (pc[:, 0] ** 2 + pc[:, 2] ** 2 <= 1)
            t[ok] = tc[ok]
            n[ok] = 0
            n[ok, 1] = end[ok]
    n = (n / s["r"]) @ s["R"].T
    return t, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


# ---------------------------------------------------------------- what stands in a tank

def stone(u, q, r, grey=.34, turn=0.0, lean=0.0, sunk=0.3):
    """A smooth river stone, a part of it under the gravel."""
    return ("on", u, q, [solid("ball", (0, r[1] * (1 - 2 * sunk), 0), r, grey, "set", turn, lean)])


def grass(u, q, n, tall, seed, spread=0.05, grey=.46):
    """A clump of ribbon grass: n limp blades, each leaning its own way."""
    g = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        h = tall * g.uniform(.6, 1.0)
        b = solid("ball", (0, h / 2, 0), (.008, h / 2, .003), grey * g.uniform(.85, 1.1), "set", lean=g.uniform(-14, 14))
        out += group((g.normal(0, spread), -.01, g.normal(0, spread * .5)), g.uniform(-80, 80), 0, [b])
    return ("on", u, q, out)


def leaves(u, q, up, n, seed, size=.055, grey=.50):
    """A broad-leaved plant (an anubias) tied to a stone: n stiff oval leaves fanning from a point up above the gravel."""
    g = np.random.default_rng(seed)
    out = []
    for k in range(n):
        s = size * g.uniform(.75, 1.15)
        stem = g.uniform(.03, .07)
        leaf = [solid("ball", (0, stem / 2, 0), (.004, stem / 2, .004), grey * .8), solid("ball", (0, stem + s * .9, 0), (s * .55, s, .004), grey * g.uniform(.9, 1.1))]
        out += group((0, up, 0), 360 * k / n + g.uniform(-20, 20), g.uniform(25, 60), leaf)
    return ("on", u, q, out)


def castle(u, q, turn, lean, grey=.66):
    """The ornament, 0.39 m wide and 0.34 high above the gravel: two round towers, a wall between them, and an arch that a goldfish only just
    fits through (0.14 m wide, 0.14 high above the gravel; a ryukin is 0.07 wide and 0.13 tall with its fins). Its foot is buried."""
    p = [solid("tube", (-.135, .175, 0), (.055, .175, .055), grey), solid("tube", (.135, .125, 0), (.047, .125, .047), grey * .95),
         solid("tube", (-.135, .365, 0), (.066, .018, .066), grey * 1.05), solid("tube", (.135, .265, 0), (.057, .016, .057), grey),
         solid("box", (-.083, .09, 0), (.013, .09, .04), grey * .85), solid("box", (.083, .09, 0), (.013, .09, .04), grey * .85),
         solid("box", (0, .215, 0), (.096, .035, .04), grey * .85),
         solid("box", (-.06, .262, 0), (.016, .013, .04), grey), solid("box", (0, .262, 0), (.016, .013, .04), grey), solid("box", (.06, .262, 0), (.016, .013, .04), grey)]
    return ("on", u, q, group((0, -.04, 0), turn, lean, p))


def pot(u, q, turn, grey=.50):
    """A clay pot on its side, a third sunk: the other tank's thing to swim into. The darker disc is its mouth."""
    p = [solid("tube", (0, 0, 0), (.075, .085, .075), grey), solid("tube", (0, .081, 0), (.06, .006, .06), .12)]
    return ("on", u, q, group((0, .045, 0), turn, 90, p))


def bubbles(u, q):
    """The air stone's column, from the gravel to the surface."""
    return ("column", u, q, .016)


def fish(u, q, up, turn, pitch=0.0, size=1.0):
    """A stand-in ryukin at life size: 11.5 cm of body, 10.5 deep with its hump, 7 wide, a short double tail. Not counted in the shares."""
    s = size
    p = [solid("ball", (0, 0, 0), (.058 * s, .052 * s, .034 * s), .74, "fish"), solid("ball", (.045 * s, -.008 * s, 0), (.026 * s, .03 * s, .026 * s), .74, "fish"),
         solid("ball", (-.078 * s, .004 * s, 0), (.034 * s, .042 * s, .022 * s), .66, "fish"), solid("ball", (-.012 * s, .058 * s, 0), (.03 * s, .028 * s, .004 * s), .66, "fish")]
    return ("on", u, q, group((0, up, 0), turn, pitch, p))


# u and q are fractions of the tank's inside width (from its left end) and depth (from the front glass), so a change of tank keeps the layout.
LAYOUT = {
    # Seen from its right (the room's middle): the far, left end shows its inside. The castle a third of the way along; open gravel in front
    # and to the right, where the fish browse; the air stone in the near back corner.
    "south-screen": {
        "gravel": (0.05, 0.19),           # its depth at the front glass and at the back, metres
        "mounds": [(0.22, 0.85, (.30, .06, .16)), (0.82, 0.92, (.22, .04, .12))],
        "things": [
            castle(0.33, 0.62, 24, 5),
            grass(0.08, 0.84, 12, 0.56, 3, spread=.055), grass(0.50, 0.92, 7, 0.34, 4), grass(0.20, 0.94, 6, 0.44, 8),
            stone(0.47, 0.40, (.075, .05, .055), turn=20), stone(0.16, 0.36, (.055, .038, .045), .30, turn=-30),
            stone(0.66, 0.76, (.12, .075, .08), turn=10), stone(0.75, 0.66, (.055, .038, .05), .30),
            stone(0.89, 0.84, (.09, .055, .065), .38, turn=40), stone(0.58, 0.20, (.035, .02, .03), .30),
            leaves(0.66, 0.78, 0.09, 7, 5, size=.06),
            bubbles(0.955, 0.90),
        ],
        "fish": [fish(0.76, 0.30, 0.075, 180, 35), fish(0.52, 0.50, 0.30, 15, 0)],
    },
    # Seen from its left: the far, right end shows its inside. No castle: a group of big smooth stones two thirds along with a broad-leaved
    # plant on it, a tall stand of ribbon grass at the far end, a clay pot on its side, and the open gravel at the left and front.
    "north-screen": {
        "gravel": (0.045, 0.17),
        "mounds": [(0.74, 0.75, (.32, .07, .18)), (0.12, 0.92, (.20, .04, .10))],
        "things": [
            stone(0.68, 0.58, (.15, .115, .10), .36, turn=-15), stone(0.81, 0.66, (.10, .07, .075), .32, turn=30),
            stone(0.59, 0.44, (.06, .04, .05), .30, turn=10), stone(0.75, 0.38, (.04, .025, .035), .32), stone(0.52, 0.70, (.045, .03, .04), .34),
            leaves(0.68, 0.60, 0.16, 8, 11, size=.065), leaves(0.55, 0.80, 0.03, 6, 17, size=.05),
            grass(0.91, 0.86, 15, 0.60, 12, spread=.06), grass(0.08, 0.88, 7, 0.28, 13), grass(0.79, 0.93, 6, 0.44, 14),
            pot(0.30, 0.60, 35),
            stone(0.15, 0.34, (.07, .03, .05), .30, turn=15), stone(0.40, 0.84, (.05, .03, .04), .34),
        ],
        "fish": [fish(0.44, 0.28, 0.075, 0, -35), fish(0.24, 0.52, 0.26, 200, 0)],
    },
}


# ---------------------------------------------------------------- the windows

def panes() -> dict[str, dict]:
    """Each TV at life size: the middle of its glass, its width and height, and the eye that looks through it. As bigtank_tank.panes()."""
    room = smconfig.deep_merge(*(smconfig.read_data(smconfig.path("lights", n)) or {} for n in ("space.added.yaml", "space.yaml")))
    point = room["points"][views.VIEWPOINT]["at"]
    tv = {f: a for f, a in room["appliances"].items() if a.get("plane")}
    height = float(np.mean([a["at"][2] for a in tv.values()]))
    back = abs(point[0] - next(iter(tv.values()))["at"][0])
    out = {}
    for s, w in views.windows().items():
        w = {k: np.array(v) / views.SCALE for k, v in w.items()}
        width = float(w["lr"][0] - w["ll"][0])
        out[s] = {"mid": (w["lr"] + w["ul"]) / 2, "width": width, "height": width * views.ASPECT,
                  "eye": np.array([w["eye"][0], point[2] - height, back]), "floor": -height}
    return out


def build(screen: str, tank: dict) -> tuple[list[dict], list[dict], tuple[float, float]]:
    """(the set's solids, the stand-in fish, the gravel's depth front and back), all in the tank's own metres."""
    lay, g = LAYOUT[screen], tank["glass"]
    w, d = tank["width"] - 2 * g, tank["depth"] - 2 * g
    front, back = lay["gravel"]
    top = tank["height"] - tank["base"] - tank["waterline"]

    def place(item):
        u, q = g + item[1] * w, g + item[2] * d
        ground = front + (back - front) * item[2]
        if item[0] == "column":
            return [solid("tube", (u, (ground + top) / 2, q), (item[3], (top - ground) / 2, item[3]), .80)]
        return [{**p, "c": p["c"] + (u, ground, q)} for p in item[3]]
    things = [p for item in lay["things"] for p in place(item)]
    things += [solid("ball", (g + u * w, front + (back - front) * q - r[1] * .45, g + q * d), r, .70, "floor") for u, q, r in lay["mounds"]]
    return things, [p for item in lay["fish"] for p in place(item)], (front, back)


def look(screen: str, pane: dict, tank: dict, width: int = 800, eye: str = "room", with_fish: bool = True, full: bool = False):
    """(the grey picture through this TV, each kind's share of it). With `full`, a third value for whoever draws a moving animal into the
    picture (goldfish_motion.py): {"t": how far along its sight line each point of the picture meets something in the water, as a multiple of
    the eye-to-glass stretch of that line (inf outside the water), "kind": the index in KINDS of what is seen there}."""
    n = width, round(width * views.ASPECT)
    x, y = (a.ravel() for a in np.meshgrid(((np.arange(n[0]) + .5) / n[0] - .5) * pane["width"], (.5 - (np.arange(n[1]) + .5) / n[1]) * pane["height"]))
    e = pane["eye"] - pane["mid"]
    if eye == "centre":
        e = np.array([tank["offset"], e[1], e[2]])
    W, H, D, g = tank["width"], tank["height"], tank["depth"], tank["glass"]
    x0, yb = tank["offset"] - W / 2, -pane["height"] / 2 + tank["sill"]
    y0 = yb + tank["base"]                                          # the inside bottom
    top = H - tank["base"] - tank["waterline"]                      # the water's surface, above the inside bottom
    things, fishes, (front, back) = build(screen, tank)
    slope = (back - front) / (D - 2 * g)

    kind = np.full(len(x), KINDS.index("surround"))
    grey = np.zeros(len(x))
    tint = np.zeros(len(x))                                         # how much of the water's own colour lies over it
    d3 = np.stack([x - e[0], y - e[1], np.full(len(x), -e[2])], 1)   # from the eye through the pane, the room's axes

    # ---- outside the tank: the niche, in air
    wall = -(D + tank["behind"])
    tw = wall / d3[:, 2]
    lamp_y = yb + H + LAMP["over"]
    glow = np.exp(-(((y + tw * d3[:, 1]) - lamp_y) / .30) ** 2)
    grey[:] = .22 + .40 * glow                                      # the wall behind, lit by the lamp
    shelf = (d3[:, 1] < 0) & ((yb - y) / np.minimum(d3[:, 1], -1e-9) < tw) & (y > yb)
    grey[shelf] = .30
    grey[y <= yb] = .10                                             # the shelf's front edge
    lamp = solid("box", (x0 + W / 2, lamp_y + LAMP["thick"] / 2, -D * sum(LAMP["deep"]) / 2),
                 (W / 2 - LAMP["inset"], LAMP["thick"] / 2, D * (LAMP["deep"][1] - LAMP["deep"][0]) / 2), .12, "lamp")
    tl, nl = _hit(lamp, np.stack([x, y, np.zeros(len(x))], 1), d3)
    on = tl < tw
    kind[on], grey[on] = KINDS.index("lamp"), np.where(nl[on, 1] < -.5, .95, .12)
    for edge, sign in ((x0, 1), (x0 + W, -1)):                       # an end pane from outside, past the front corner
        te = (edge - x) / np.where(d3[:, 0] * sign > 1e-9, d3[:, 0], np.nan)
        ok = (sign * (edge - x) > 0) & (te > 0) & (te < tw) & (te * d3[:, 2] > -D) & (np.abs(y + te * d3[:, 1] - (yb + H / 2)) < H / 2)
        kind[ok], grey[ok] = KINDS.index("rim"), .40

    # ---- the tank's front
    face = (x > x0) & (x < x0 + W) & (y > yb) & (y < yb + H)
    kind[face], grey[face] = KINDS.index("rim"), .16                 # the base, then the glass edges
    edge = face & (y >= y0) & ((x < x0 + g) | (x > x0 + W - g) | (y > yb + H - .004))
    grey[edge] = .62
    dry = face & ~edge & (y >= y0 + top)
    grey[dry] = .46 + .25 * np.exp(-((y[dry] - lamp_y) / .30) ** 2)   # the back glass above the water
    wet = np.flatnonzero(face & (y >= y0) & (y < y0 + top) & (x >= x0 + g) & (x <= x0 + W - g))

    # ---- in the water: the tank's own metres, depth stretched by K
    o = np.stack([x[wet] - x0, y[wet] - y0, np.zeros(len(wet))], 1)
    d = np.stack([d3[wet, 0], d3[wet, 1], -d3[wet, 2] * K], 1)
    L = np.array([.15, .93, -.33]) / np.linalg.norm([.15, .93, -.33])
    with np.errstate(divide="ignore", invalid="ignore"):
        cand = [((front - o[:, 1] + slope * (o[:, 2] - g)) / (d[:, 1] - slope * d[:, 2]), "floor", .70, np.array([0, 1, -slope])),
                ((top - o[:, 1]) / d[:, 1], "surface", .90, None), ((D - g - o[:, 2]) / d[:, 2], "water", .44, None),
                ((g - o[:, 0]) / d[:, 0], "ends", .36, None), ((W - g - o[:, 0]) / d[:, 0], "ends", .36, None)]
    best, k, c, lit = np.full(len(wet), np.inf), np.zeros(len(wet), int), np.zeros(len(wet)), np.ones(len(wet))
    for t, name, col, normal in cand:
        ok = (t > 1e-6) & (t < best)
        best[ok], k[ok], c[ok] = t[ok], KINDS.index(name), col
        lit[ok] = 1.0 if normal is None else .38 + .62 * max(float(normal @ L) / np.linalg.norm(normal), 0)
    p = o + best[:, None] * d
    plain = k != KINDS.index("floor")
    lit[plain] = .70 + .30 * np.clip(p[plain, 1] / top, 0, 1)        # walls and the back: brighter towards the lamp
    surf = k == KINDS.index("surface")
    lit[surf] = .80 + .20 * np.sin(p[surf, 0] * 55 + p[surf, 2] * 30) * np.sin(p[surf, 2] * 70 - p[surf, 0] * 20)

    dn = d / np.linalg.norm(d, axis=1, keepdims=True)

    def cast(solids, best, k, c, lit):
        for s in solids:
            v = s["c"] - o
            along = (v * dn).sum(1)
            near = np.flatnonzero((v * v).sum(1) - along * along < float(s["r"] @ s["r"]))     # the rays that pass within its reach
            if not len(near):
                continue
            t, nn = _hit(s, o[near], d[near])
            ok = t < best[near]
            i = near[ok]
            best[i], k[i], c[i] = t[ok], KINDS.index(s["kind"]), s["grey"]
            lit[i] = .38 + .62 * np.clip(nn[ok] @ L, 0, 1)
        return best, k, c, lit
    best, k, c, lit = cast(things, best, k, c, lit)
    share = np.bincount(np.concatenate([kind[np.setdiff1d(np.arange(len(x)), wet)], k]), minlength=len(KINDS)) / len(x)
    if with_fish:
        best, k, c, lit = cast(fishes, best, k, c, lit)
    keep = np.exp(-FOG * best * np.linalg.norm(d, axis=1))
    kind[wet], grey[wet], tint[wet] = k, c * lit * keep, 1 - keep
    line = face & (np.abs(y - (y0 + top)) < .003) & (x >= x0 + g) & (x <= x0 + W - g)
    grey[line], tint[line] = .92, 0                                  # the waterline on the glass

    img = grey[:, None] * np.ones(3) + tint[:, None] * WATER_TINT
    isfish = kind == KINDS.index("fish")
    img[isfish] = img[isfish] * np.array([1.08, .93, .78])           # the stand-ins are marked warm, so nobody takes them for set
    shares = dict(zip(KINDS, share))
    shares["surface"] += line.mean()                                 # the waterline counts as surface, not as glass
    shares["rim"] -= line.mean()
    if full:
        t = np.full(len(x), np.inf)
        t[wet] = best
        return np.clip(img, 0, 1).reshape(n[1], n[0], 3), shares, {"t": t.reshape(n[1], n[0]), "kind": kind.reshape(n[1], n[0])}
    return np.clip(img, 0, 1).reshape(n[1], n[0], 3), shares


def report(shares: dict[str, float]) -> str:
    walls = shares["ends"] + shares["rim"] + shares["lamp"] + shares["surround"]
    return (f"floor {shares['floor']:.1%}, open water {shares['water']:.1%}, surface {shares['surface']:.1%}, set {shares['set']:.1%}, "
            f"walls or rim {walls:.1%} (tank ends {shares['ends']:.1%}, glass edges and dry band {shares['rim']:.1%}, lamp {shares['lamp']:.1%}, "
            f"wall and shelf around {shares['surround']:.1%})")


def _font(px: int):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if Path(f).is_file():
            return ImageFont.truetype(f, px)
    return ImageFont.load_default()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=800, help="pixels across each window")
    ap.add_argument("--out", default="")
    ap.add_argument("--eye", choices=("room", "centre"), default="room", help="room: as recorded. centre: straight in front of each tank (the cheap other choice)")
    ap.add_argument("--tank", default="", help="width x height x depth in metres, in place of this file's")
    ap.add_argument("--no-fish", action="store_true")
    a = ap.parse_args()
    tank = dict(TANK)
    if a.tank:
        tank["width"], tank["height"], tank["depth"] = (float(v) for v in a.tank.lower().split("x"))
    all_panes = panes()
    shots, lines = [], []
    for s in SCREENS:
        pane = all_panes[s]
        img, shares = look(s, pane, tank, a.width, a.eye, not a.no_fish)
        e = pane["eye"] - pane["mid"]
        print(f"{s} ({TITLES[s]}): pane {pane['width']:.2f} x {pane['height']:.2f} m, eye {e[0]:+.2f} m to the side, {e[1]:+.3f} up, {e[2]:.2f} back"
              + (" (drawn from straight in front)" if a.eye == "centre" else ""))
        print("   " + report(shares), flush=True)
        shots.append(img)
        walls = shares["ends"] + shares["rim"] + shares["lamp"] + shares["surround"]
        lines.append(f"gravel {shares['floor']:.0%}  open water {shares['water']:.0%}  surface {shares['surface']:.0%}  set {shares['set']:.0%}  walls, rim, lamp, surround {walls:.0%}")
    print(f"tank {tank['width']:.2f} x {tank['height']:.2f} x {tank['depth']:.2f} m: its front is "
          f"{tank['width'] * tank['height'] / (all_panes[SCREENS[0]]['width'] * all_panes[SCREENS[0]]['height']):.0%} of the picture")
    h, w = shots[0].shape[:2]
    gap, band = 16, max(20, w // 30)
    sheet = Image.new("RGB", (2 * w + gap, h + 2 * band + 8), (16, 16, 16))
    draw, f = ImageDraw.Draw(sheet), _font(max(11, w // 46))
    for k, s in enumerate(SCREENS):
        sheet.paste(Image.fromarray((255 * shots[k]).astype(np.uint8)), (k * (w + gap), band))
        draw.text((k * (w + gap) + 6, 2), TITLES[s] + f"  ({s}; life size; tank {tank['width']:.2f} x {tank['height']:.2f} x {tank['depth']:.2f} m)", fill=(235, 235, 235), font=f)
        draw.text((k * (w + gap) + 6, band + h + 4), lines[k], fill=(200, 200, 200), font=f)
    out = Path(a.out) if a.out else renders() / "goldfish_sketch.jpg"
    sheet.save(out, quality=90)
    print(out)


if __name__ == "__main__":
    main()
