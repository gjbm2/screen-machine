"""The two goldfish tanks as plain grey solids, seen through both real TVs by somebody standing in front of each: for composing their layouts. No Unreal.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_sketch
        [--out sketch.jpg] [--width 800] [--depth 0.60] [--no-fish]

A tank per screen, and the screen IS the tank's front glass (owner, 24 Dec; docs/AQUARIUM_VIEWS.md): the TV's picture and the front pane are one
rectangle, edge to edge, at life size. Nothing in front of or around the glass is drawn. What shows that it is a container is behind the glass: the
two end walls running back from the picture's edges, the back wall and its corners, the bed meeting the glass at the bottom, the surface from below
along the top. The south TV (on the left) has the castle tank, the north TV the stone tank.

The windows and the eye are aquarium/service/panes.py's and nothing else: panes.panes(scale=1.0, **EYE), the eye's numbers written once, below
(until aquarium/scene/goldfish.json exists): a standing person 1.5 m in front of the middle of each TV (owner, 24 Dec, 09:35). Rays go from the eye
through the pane. Inside the water a ray runs on with its depth stretched by K: the same picture as squashing the water's depth by 1/K and
leaving the eye alone (research_notes/Aquarium views/gaps-and-answers.md, section 2). Air is not squashed.

Prints, for each window, the share of the picture that is gravel floor, open water, water surface, set, and end walls. The fish are life-size
stand-ins and are left out of the shares. The layout's numbers are this file's constants until the tank shell and the scene's own file exist.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import views
from aquarium.tools.common import renders

K = 1.36                      # how much shallower water looks from the room (one constant for every tank view)
EYE = {"eye_back": 1.5, "eye_drop": 0.065, "strength": 0.0}      # this view's eye, for both TVs alike: metres back from the glass, below its middle, and none
                              # of the room's sideways lean. Written here ONCE until aquarium/scene/goldfish.json exists; goldfish_motion.py uses panes().

# The tank, life size, metres: the inside of the glass. Its front is the pane itself (panes() checks that), so only the depth is this view's choice.
TANK = {"width": 1.65, "height": 0.928, "depth": 0.60}

SCREENS = ("south-screen", "north-screen")        # the left TV, the right TV
TITLES = {"south-screen": "LEFT TV: the castle tank", "north-screen": "RIGHT TV: the stone tank"}      # for the sketch's labels only
KINDS = ("floor", "water", "surface", "set", "ends", "fish")
WATER_TINT = np.array([.34, .44, .50])
FOG = 0.45                    # per metre of water: a sketch's haze, not the scene's water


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


def castle(u, q, turn, lean, grey=.66, size=1.25):
    """The ornament, 0.39 m wide and 0.34 high above the gravel, times `size`: two round towers, a wall between them, and an arch that a goldfish only just
    fits through (0.14 m wide, 0.14 high above the gravel; a ryukin is 0.07 wide and 0.13 tall with its fins). Its foot is buried."""
    p = [solid("tube", (-.135, .175, 0), (.055, .175, .055), grey), solid("tube", (.135, .125, 0), (.047, .125, .047), grey * .95),
         solid("tube", (-.135, .365, 0), (.066, .018, .066), grey * 1.05), solid("tube", (.135, .265, 0), (.057, .016, .057), grey),
         solid("box", (-.083, .09, 0), (.013, .09, .04), grey * .85), solid("box", (.083, .09, 0), (.013, .09, .04), grey * .85),
         solid("box", (0, .215, 0), (.096, .035, .04), grey * .85),
         solid("box", (-.06, .262, 0), (.016, .013, .04), grey), solid("box", (0, .262, 0), (.016, .013, .04), grey), solid("box", (.06, .262, 0), (.016, .013, .04), grey)]
    p = [{**x, "c": x["c"] * size, "r": x["r"] * size} for x in p]
    return ("on", u, q, group((0, -.04 * size, 0), turn, lean, p))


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


# u and q are fractions of the tank's width (from its left end) and depth (from the front glass).
LAYOUT = {
    # The castle a third of the way along; open gravel in front
    # and to the right, where the fish browse; the air stone in the near back corner.
    "south-screen": {
        "gravel": (0.075, 0.23),          # its depth at the front glass and at the back, metres
        "mounds": [(0.22, 0.85, (.32, .06, .17)), (0.82, 0.92, (.24, .04, .12))],
        "things": [
            castle(0.33, 0.66, 24, 5),
            grass(0.08, 0.86, 13, 0.74, 3, spread=.06), grass(0.52, 0.93, 8, 0.46, 4), grass(0.19, 0.94, 7, 0.60, 8),
            stone(0.49, 0.48, (.085, .058, .06), turn=20), stone(0.15, 0.40, (.065, .045, .05), .30, turn=-30),
            stone(0.67, 0.80, (.14, .10, .09), turn=10), stone(0.77, 0.72, (.065, .045, .055), .30),
            stone(0.90, 0.87, (.11, .07, .07), .38, turn=40), stone(0.59, 0.30, (.035, .02, .03), .30),
            leaves(0.67, 0.82, 0.13, 8, 5, size=.08),
            bubbles(0.955, 0.90),
        ],
        "fish": [fish(0.76, 0.22, 0.075, 180, 20), fish(0.52, 0.45, 0.34, 15, 0)],
    },
    # No castle: a group of big smooth stones two thirds along with a broad-leaved
    # plant on it, a tall stand of ribbon grass at the right end, a clay pot on its side, and the open gravel at the left and front.
    "north-screen": {
        "gravel": (0.07, 0.21),
        "mounds": [(0.74, 0.75, (.34, .07, .19)), (0.12, 0.92, (.22, .04, .11))],
        "things": [
            stone(0.69, 0.66, (.18, .15, .12), .36, turn=-15), stone(0.83, 0.70, (.12, .085, .085), .32, turn=30),
            stone(0.58, 0.52, (.07, .048, .055), .30, turn=10), stone(0.77, 0.46, (.045, .028, .038), .32), stone(0.52, 0.76, (.05, .035, .045), .34),
            leaves(0.69, 0.68, 0.21, 9, 11, size=.085), leaves(0.54, 0.86, 0.04, 7, 17, size=.065),
            grass(0.91, 0.88, 16, 0.80, 12, spread=.065), grass(0.07, 0.90, 9, 0.46, 13), grass(0.80, 0.94, 7, 0.62, 14),
            pot(0.29, 0.70, 35),
            stone(0.13, 0.46, (.075, .035, .055), .30, turn=15), stone(0.40, 0.88, (.055, .035, .045), .34),
        ],
        "fish": [fish(0.44, 0.22, 0.075, 0, -20), fish(0.24, 0.48, 0.30, 200, 0)],
    },
}


# ---------------------------------------------------------------- the windows

def panes() -> dict[str, dict]:
    """Each TV at life size, from aquarium/service/panes.py: {"eye", "ll", "lr", "ul", "mid", "width", "height"}, and the room's floor."""
    from aquarium.service import panes as P
    out = P.panes(scale=1.0, **EYE)
    floor = P.floor(scale=1.0)
    for p in out.values():
        p["floor"] = floor
        assert abs(p["width"] - TANK["width"]) < .005 and abs(p["height"] - TANK["height"]) < .005, "the tank's front glass is the pane: put its size in TANK"
    return out


def build(screen: str, tank: dict) -> tuple[list[dict], list[dict], tuple[float, float]]:
    """(the set's solids, the stand-in fish, the gravel's depth front and back), all in the tank's own metres."""
    lay = LAYOUT[screen]
    w, d = tank["width"], tank["depth"]
    front, back = lay["gravel"]
    top = tank["height"]

    def place(item):
        u, q = item[1] * w, item[2] * d
        ground = front + (back - front) * item[2]
        if item[0] == "column":
            return [solid("tube", (u, (ground + top) / 2, q), (item[3], (top - ground) / 2, item[3]), .80)]
        return [{**p, "c": p["c"] + (u, ground, q)} for p in item[3]]
    things = [p for item in lay["things"] for p in place(item)]
    things += [solid("ball", (u * w, front + (back - front) * q - r[1] * .45, q * d), r, .70, "floor") for u, q, r in lay["mounds"]]
    return things, [p for item in lay["fish"] for p in place(item)], (front, back)


def look(screen: str, pane: dict, tank: dict, width: int = 800, with_fish: bool = True, full: bool = False, crop=None):
    """(the grey picture through this TV, each kind's share of it). With `full`, a third value for whoever draws a moving animal into the
    picture (goldfish_motion.py): {"t": how far along its sight line each point of the picture meets something in the water, as a multiple of
    the eye-to-glass stretch of that line (0 where the gravel lies against the glass), "kind": the index in KINDS of what is seen there,
    "at": where, in the tank's own metres}. `crop`: (right, up, wide): only this part of the pane, its middle in metres from the pane's middle: the
    same eye and the same picture, a piece of it enlarged."""
    n = width, round(width * views.ASPECT)
    cx, cy, wide = crop or (0.0, 0.0, pane["width"])
    x, y = (a.ravel() for a in np.meshgrid(cx + ((np.arange(n[0]) + .5) / n[0] - .5) * wide, cy + (.5 - (np.arange(n[1]) + .5) / n[1]) * wide * pane["height"] / pane["width"]))
    e = pane["eye"] - pane["mid"]
    W, D, top = tank["width"], tank["depth"], tank["height"]
    things, fishes, (front, back) = build(screen, tank)
    slope = (back - front) / D
    d3 = np.stack([x - e[0], y - e[1], np.full(len(x), -e[2])], 1)   # from the eye through the pane, the room's axes; the pane is the front glass

    # ---- in the water: the tank's own metres, depth stretched by K
    o = np.stack([x + W / 2, y + top / 2, np.zeros(len(x))], 1)
    d = np.stack([d3[:, 0], d3[:, 1], -d3[:, 2] * K], 1)
    L = np.array([.15, .93, -.33]) / np.linalg.norm([.15, .93, -.33])
    with np.errstate(divide="ignore", invalid="ignore"):
        cand = [((front - o[:, 1]) / (d[:, 1] - slope * d[:, 2]), "floor", .70, np.array([0, 1, -slope])),
                ((top - o[:, 1]) / d[:, 1], "surface", .90, None), ((D - o[:, 2]) / d[:, 2], "water", .44, None),
                ((0 - o[:, 0]) / d[:, 0], "ends", .36, None), ((W - o[:, 0]) / d[:, 0], "ends", .36, None)]
    n0 = len(x)
    best, k, c, lit = np.full(n0, np.inf), np.zeros(n0, int), np.zeros(n0), np.ones(n0)
    face = o[:, 1] < front                                           # the bed itself, against the front glass: grains pressed on the pane
    best[face], k[face], c[face] = 0.0, KINDS.index("floor"), .46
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
    share = np.bincount(k, minlength=len(KINDS)) / n0
    if with_fish:
        best, k, c, lit = cast(fishes, best, k, c, lit)
    keep = np.exp(-FOG * best * np.linalg.norm(d, axis=1))
    img = (c * lit * keep)[:, None] * np.ones(3) + (1 - keep)[:, None] * WATER_TINT
    isfish = k == KINDS.index("fish")
    img[isfish] = img[isfish] * np.array([1.08, .93, .78])           # the stand-ins are marked warm, so nobody takes them for set
    shares = dict(zip(KINDS, share))
    if full:
        return np.clip(img, 0, 1).reshape(n[1], n[0], 3), shares, {"t": best.reshape(n[1], n[0]), "kind": k.reshape(n[1], n[0]), "at": (o + best[:, None] * d).reshape(n[1], n[0], 3)}
    return np.clip(img, 0, 1).reshape(n[1], n[0], 3), shares


def report(shares: dict[str, float]) -> str:
    return (f"gravel {shares['floor']:.1%}, open water {shares['water']:.1%}, surface {shares['surface']:.1%}, set {shares['set']:.1%}, end walls {shares['ends']:.1%}")


def _font(px: int):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if Path(f).is_file():
            return ImageFont.truetype(f, px)
    return ImageFont.load_default()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=800, help="pixels across each window")
    ap.add_argument("--out", default="")
    ap.add_argument("--depth", type=float, default=TANK["depth"], help="front to back, metres (the front glass is the TV's)")
    ap.add_argument("--no-fish", action="store_true")
    a = ap.parse_args()
    tank = {**TANK, "depth": a.depth}
    all_panes = panes()
    shots, lines = [], []
    for s in SCREENS:
        pane = all_panes[s]
        img, shares = look(s, pane, tank, a.width, not a.no_fish)
        e = pane["eye"] - pane["mid"]
        print(f"{s} ({TITLES[s]}): pane {pane['width']:.2f} x {pane['height']:.2f} m, eye {e[0]:+.2f} m to the side, {e[1]:+.3f} up, {e[2]:.2f} back")
        print("   " + report(shares), flush=True)
        shots.append(img)
        lines.append(report(shares))
    h, w = shots[0].shape[:2]
    gap, band = 16, max(20, w // 30)
    sheet = Image.new("RGB", (2 * w + gap, h + 2 * band + 8), (16, 16, 16))
    draw, f = ImageDraw.Draw(sheet), _font(max(11, w // 46))
    for k, s in enumerate(SCREENS):
        sheet.paste(Image.fromarray((255 * shots[k]).astype(np.uint8)), (k * (w + gap), band))
        draw.text((k * (w + gap) + 6, 2), TITLES[s] + f"  (life size; the TV is the front glass; {tank['depth']:.2f} m deep)", fill=(235, 235, 235), font=f)
        draw.text((k * (w + gap) + 6, band + h + 4), lines[k], fill=(200, 200, 200), font=f)
    out = Path(a.out) if a.out else renders() / "goldfish_sketch.jpg"
    sheet.save(out, quality=90)
    print(out)


if __name__ == "__main__":
    main()
