"""The cichlid tanks as plain grey solids through both real TVs, without Unreal: for composing the two layouts (24 Dec 2026; the glass is the
whole picture since the owner's correction of 24 Dec, 09:25).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_sketch [--out both.jpg] [--width 960] [--plain]

The screen IS the tank's front glass: 1.65 x 0.93 m, edge to edge, life size. Nothing in front of it or round it is drawn. What shows that it is
a tank is inside: both end walls starting at the picture's edges, the back wall and its corners, the sand meeting the glass along the bottom,
the water's surface from below along the top. A tank per screen (owner, 23 Dec), each with its own heap of stones.

Metres, per pane: x to the viewer's right from the pane's middle, y up from the TV's middle, the glass at z = 0 and the tank behind it (z < 0).
The windows come from aquarium/service/panes.py at life size, with this view's eye (EYE below: written here once, until
aquarium/scene/cichlid.json exists; cichlid_draw takes its panes from here). Water looks 1.36 times shallower than it is (gaps-and-answers.md,
section 2): the eye stays where it is and everything behind the glass is drawn at depth / K.

Prints for each window the share of the picture that is floor (sand), open water (the tank's back seen through water), the water's surface
from below, set (rock), and the two end walls.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import panes as PANES
from aquarium.tools.common import renders

# This view's eye, written here once: somebody standing in front of the screen, square to its middle (owner, 24 Dec, 09:35), not the room's
# centre. Metres back from the glass and below the TV's middle; strength 0 puts each TV's eye in front of its own glass.
EYE = {"eye_back": 1.5, "eye_drop": .065, "strength": 0.0}


def panes():
    """Each TV's window (aquarium/service/panes.py) for this view's eye. Everything of this view is drawn through these."""
    return PANES.panes(scale=1.0, **EYE)


K = 1.36                    # how much shallower water looks from the room
# The tank of both screens: its front glass is the pane itself (width, height), and this deep front to back.
TANK = {"w": 1.65, "h": 1.65 * 9 / 16, "d": 0.65}
WATER = TANK["h"]           # the surface meets the glass at the picture's top edge, the tank's floor at its bottom edge: no dry band, no rim
SAND = (0.018, 0.105)       # sand's depth at the front glass and at the back: it climbs away from the viewer

# The two layouts. A mound is a heap of rounded boulders: where (x across from the tank's middle, z back from the glass), how wide the heap is,
# how high it may reach above the tank's floor, how many stones and their half-widths. A stone is one boulder set by hand:
# (x, z, half-width, half-height, half-depth); it rests on whatever is under it. Each tank has one tall stone in its front third whose face
# is at the eye's height: a fish that works it is near the glass, at the size it is in life.
LAYOUTS = {
    # Left TV. One long slope: high against the far (left) end, running down to open sand on the right, the tall stone at its front.
    "south-screen": {
        "name": "the slope", "seed": 5,
        "mounds": [
            {"x": -0.55, "z": 0.44, "spread": 0.25, "top": 0.66, "n": 26, "size": (0.080, 0.180)},
            {"x": -0.06, "z": 0.48, "spread": 0.23, "top": 0.52, "n": 22, "size": (0.070, 0.150)},
            {"x": 0.36, "z": 0.52, "spread": 0.19, "top": 0.32, "n": 14, "size": (0.055, 0.120)},
            {"x": -0.48, "z": 0.17, "spread": 0.10, "top": 0.18, "n": 5, "size": (0.050, 0.085)},
        ],
        "stones": [(-0.16, 0.23, 0.125, 0.235, 0.105), (0.10, 0.17, 0.095, 0.065, 0.080), (0.55, 0.25, 0.125, 0.085, 0.100), (0.69, 0.38, 0.075, 0.055, 0.070)],
    },
    # Right TV. An island in the middle built on one standing stone, a low reef at the near (left) end and a corner heap at the far end:
    # three grounds with sand channels between them.
    "north-screen": {
        "name": "the island and two channels", "seed": 11,
        "mounds": [
            {"x": 0.12, "z": 0.44, "spread": 0.21, "top": 0.60, "n": 23, "size": (0.075, 0.165)},
            {"x": -0.58, "z": 0.48, "spread": 0.21, "top": 0.40, "n": 17, "size": (0.060, 0.135)},
            {"x": 0.62, "z": 0.48, "spread": 0.17, "top": 0.33, "n": 10, "size": (0.060, 0.120)},
        ],
        "stones": [(0.05, 0.25, 0.115, 0.225, 0.100), (-0.22, 0.18, 0.110, 0.060, 0.085), (0.40, 0.17, 0.070, 0.048, 0.060)],
    },
}

GREY = {"floor": .78, "water": .30, "surface": .62, "set": .55, "walls": .46}   # plain greys by kind, before the light
NAMES = ("floor", "open water", "surface", "set", "end walls")


def boulders(layout: dict, tank: dict) -> np.ndarray:
    """Every boulder of a layout as (x, y, z, half-width, half-height, half-depth), y from the tank's floor, z negative behind the glass.
    Each rests on the sand or on the stones already there, sunk well into them; none leaves the tank or breaks the surface."""
    rng = np.random.default_rng(layout["seed"])
    want = []
    for m in layout["mounds"]:
        for _ in range(m["n"]):
            r = rng.uniform(*m["size"])
            off = rng.normal(0, m["spread"] / 2, 2)
            want.append((m["x"] + off[0], m["z"] + 0.75 * off[1], r, r * rng.uniform(.58, .92), r * rng.uniform(.72, 1.0), m))
    want.sort(key=lambda b: -b[2])                                  # big ones first: the small ones lodge on and between them
    done: list[tuple] = [(x, 0.0, -z, a, b, c) for x, z, a, b, c in layout["stones"]]
    done = [_rest(s, done[:i], tank) for i, s in enumerate(done)]
    for x, z, a, b, c, m in want:
        x = float(np.clip(x, -tank["w"] / 2 + a + .015, tank["w"] / 2 - a - .015))
        z = -float(np.clip(z, c + .02, tank["d"] - c - .02))
        s = _rest((x, 0.0, z, a, b, c), done, tank)
        far = np.hypot(x - m["x"], -z - m["z"]) / m["spread"]
        if s[1] + b <= min(m["top"] * np.exp(-.5 * far * far) + 2.2 * b, WATER - .16):
            done.append(s)
    return np.array(done)


def _sand(z: float | np.ndarray, tank: dict):
    return SAND[0] + (SAND[1] - SAND[0]) * np.clip(-z / tank["d"], 0, 1)


def _rest(s: tuple, under: list[tuple], tank: dict) -> tuple:
    x, _, z, a, b, c = s
    top = float(_sand(z, tank)) - .30 * b
    for ux, uy, uz, ua, ub, uc in under:
        q = ((x - ux) / ua) ** 2 + ((z - uz) / uc) ** 2
        if q < 1:
            top = max(top, uy + ub * np.sqrt(1 - q))
    return (x, top + .62 * b, z, a, b, c)


def _ellipsoids(o: np.ndarray, d: np.ndarray, e: np.ndarray, lo: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """(how far along each ray the first boulder is, or inf; which one). e rows: centre and half-axes."""
    best, which = np.full(len(d), np.inf), np.full(len(d), -1)
    for i, (c, r) in enumerate(zip(e[:, :3], e[:, 3:])):
        oc, dr = (o - c) / r, d / r
        A, B, C = (dr * dr).sum(1), (oc * dr).sum(1), (oc * oc).sum(1) - 1
        disc = B * B - A * C
        t = np.where(disc > 0, (-B - np.sqrt(np.maximum(disc, 0))) / A, np.inf)
        ok = (t > lo) & (t < best)
        best[ok], which[ok] = t[ok], i
    return best, which


def box(tank: dict = TANK) -> dict[str, float]:
    """The tank in the pane's own metres (y from the TV's middle): its floor, its surface, its two ends and its back. True depth."""
    return {"floor": -tank["h"] / 2, "surface": tank["h"] / 2, "left": -tank["w"] / 2, "right": tank["w"] / 2, "back": -tank["d"]}


def window(pane: dict, layout: dict, tank: dict, size: tuple[int, int], rocks_too: bool = True) -> tuple[np.ndarray, dict[str, float], dict[str, float]]:
    """(the grey picture, the shares of the picture by kind, a few more measures). `rocks_too` False: the empty tank, its shadows kept."""
    w, h = size
    half_w, half_h = pane["width"] / 2, pane["width"] * h / w / 2
    eye = pane["eye"] - pane["mid"]
    X, Y = (g.ravel() for g in np.meshgrid(((np.arange(w) + .5) / w - .5) * 2 * half_w, (.5 - (np.arange(h) + .5) / h) * 2 * half_h))
    P = np.stack([X, Y, np.zeros_like(X)], 1)
    d = P - eye                                                      # t = 1 at the glass; behind it, z = -eye_z (t - 1)
    n = len(X)
    b = box(tank)
    floor, dk = b["floor"], tank["d"] / K                            # the tank's depth as it looks
    o = np.broadcast_to(eye, (n, 3))
    rocks = boulders(layout, tank)
    e = rocks.copy()
    e[:, 1] += floor
    e[:, 2] /= K
    e[:, 5] /= K
    climb = (SAND[1] - SAND[0]) / dk
    with np.errstate(divide="ignore", invalid="ignore"):
        cand = {"back": (-dk - eye[2]) / d[:, 2], "left": (b["left"] - eye[0]) / d[:, 0], "right": (b["right"] - eye[0]) / d[:, 0],
                "top": (b["surface"] - eye[1]) / d[:, 1],
                # the sand: y = floor + s0 - climb * z (z as it looks): a plane that climbs to the back
                "sand": (floor + SAND[0] - eye[1] - climb * eye[2]) / (d[:, 1] + climb * d[:, 2])}
    far, kind = np.full(n, np.inf), np.full(n, 1)
    look = {"back": 1, "left": 4, "right": 4, "top": 2, "sand": 0}
    for name, t in cand.items():
        t = np.where(np.isfinite(t) & (t > 1.0005), t, np.inf)
        ok = t < far
        far[ok], kind[ok] = t[ok], look[name]
    shade = np.choose(kind, [GREY["floor"], GREY["water"], GREY["surface"], GREY["set"], GREY["walls"]]).astype(float)
    if rocks_too:
        te, which = _ellipsoids(o, d, e, 1.0005)
        rock = te < far
        far[rock], kind[rock] = te[rock], 3
    else:
        rock = np.zeros(n, bool)
    cut = Y < floor + SAND[0]                                        # the sand's own edge against the front glass
    far[cut], kind[cut], rock[cut], shade[cut] = 1.0, 0, False, GREY["floor"]
    p = o + far[:, None] * d
    # light from the lamps above: the boulders' own roundness, and what stands between them and the lamps
    up = np.array([0.12, 1.0, 0.10]) / np.linalg.norm([0.12, 1.0, 0.10])
    norm = np.zeros((n, 3))
    norm[kind == 0] = (0, 1, 0)
    if rock.any():
        c, r = e[which[rock], :3], e[which[rock], 3:]
        g = (p[rock] - c) / r ** 2
        norm[rock] = g / np.linalg.norm(g, axis=1, keepdims=True)
        shade[rock] = GREY["set"]
    lit = np.flatnonzero((kind == 0) | (kind == 3))
    shadow = np.isfinite(_ellipsoids(p[lit] + .004 * norm[lit], np.broadcast_to(up, (len(lit), 3)), e, 1e-4)[0])
    light = np.clip(norm[lit] @ up, 0, 1) * np.where(shadow, .45, 1.0)
    shade[lit] *= .30 + .85 * light
    wall = kind == 4
    shade[wall] *= .80 + .35 * np.clip((p[wall, 1] - floor) / tank["h"], 0, 1)      # brighter toward the lamps
    wave = np.sin(p[:, 0] * 46) * np.sin(p[:, 2] * K * 52 + 1.3)
    top = kind == 2
    shade[top] = GREY["surface"] + .16 * wave[top]                   # a ruffled mirror, seen from below
    through = np.linalg.norm((p - (o + d)) * (1, 1, K), axis=1)      # true metres of water
    veil = 1 - np.exp(-.55 * through)
    shade = shade * (1 - veil) + .36 * veil

    share = {NAMES[k]: float((kind == k).mean()) for k in range(5)}
    more = {"boulders": len(rocks), "highest": float((rocks[:, 1] + rocks[:, 4]).max()), "eye_x": float(eye[0]), "eye_y": float(eye[1]), "eye_back": float(eye[2])}
    return shade.reshape(h, w), share, more


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=960, help="of one window's picture")
    ap.add_argument("--out", default="")
    ap.add_argument("--plain", action="store_true", help="the two pictures only, no words under them")
    a = ap.parse_args()
    p = panes()
    size = a.width, a.width * 9 // 16
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(13, a.width // 52))
    except OSError:
        font = ImageFont.load_default()
    bar, gap = (0 if a.plain else 2 * (font.size + 6) + 8), 14
    print(f"tank {TANK['w']:.2f} x {TANK['h']:.2f} x {TANK['d']:.2f} m (looks {TANK['d'] / K:.2f} m deep), {TANK['w'] * TANK['d'] * WATER * 1000:.0f} litres; its front glass is the whole picture")
    both = Image.new("RGB", (2 * size[0] + gap, size[1] + bar), (0, 0, 0))
    for k, (screen, tv) in enumerate((("south-screen", "LEFT TV"), ("north-screen", "RIGHT TV"))):
        img, share, more = window(p[screen], LAYOUTS[screen], TANK, size)
        line = ", ".join(f"{q} {v:.0%}" for q, v in share.items())
        print(f"{tv} ({screen}), \"{LAYOUTS[screen]['name']}\": {line}")
        print(f"    {more['boulders']} boulders, the highest {more['highest']:.2f} m above the tank's floor; "
              f"eye {more['eye_x']:+.2f} m across, {more['eye_y']:+.2f} m up, {more['eye_back']:.2f} m back", flush=True)
        at = k * (size[0] + gap)
        both.paste(Image.fromarray((255 * np.clip(img, 0, 1) ** (1 / 1.6)).astype(np.uint8)).convert("RGB"), (at, 0))
        if bar:
            dr = ImageDraw.Draw(both)
            dr.text((at + 6, size[1] + 5), f"{tv} ({screen}): {LAYOUTS[screen]['name']}", fill=(240, 240, 240), font=font)
            dr.text((at + 6, size[1] + 5 + font.size + 6), line, fill=(200, 200, 200), font=font)
    out = Path(a.out) if a.out else renders() / "cichlid_sketch.jpg"
    both.save(out, quality=90)
    print(out)


if __name__ == "__main__":
    main()
