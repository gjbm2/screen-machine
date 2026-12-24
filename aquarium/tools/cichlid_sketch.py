"""The cichlid tanks as plain grey solids through both real TVs, without Unreal: for composing the two layouts (24 Dec 2026, Run 1).

    chrt -i 0 taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=. \
        ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.cichlid_sketch [--out both.jpg] [--width 960] [--tank 1.5,0.6,0.55] [--central]

A tank per screen (owner, 23 Dec): each TV has its own enclosure with its own layout. Life size. The tank is smaller than the TV, so that its
ends, rim and lamp show; its front glass is in the plane of the screen. This file draws its own plain box until the shared tank shell exists.

Metres, per pane: x to the viewer's right from the pane's middle, y up from the TV's middle, the glass at z = 0 and the tank behind it (z < 0).
The windows come from the service's own aquarium/service/panes.py at life size, with this view's eye (EYE_BACK, EYE_DROP below: written
here once, until aquarium/scene/cichlid.json exists; cichlid_draw reads them from here); nothing here is a copied window number. Water looks 1.36 times shallower than it is (gaps-and-answers.md, section 2): the eye stays where it is and
everything under water is drawn at depth / K.

Prints for each window the share of the picture that is floor (sand), open water (the tank's back seen through water), the water's surface
from below, set (rock), and walls or rim (the tank's ends, trim, lamp and lid, the wall of the room round the tank).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import panes as PANES
from aquarium.tools.common import renders

EYE_BACK, EYE_DROP = 2.5, .065     # this view's eye: metres back from the glass, and below the TV's middle (the room's own eye: Run 1's layout card)


def panes():
    """Each TV's window (aquarium/service/panes.py) for this view's eye; and None where the big tank's tool gave the floor."""
    return PANES.panes(scale=1.0, eye_back=EYE_BACK, eye_drop=EYE_DROP), None


K = 1.36                    # how much shallower water looks from the room
# The tank proposed for both screens (width, height, depth front to back), and how it sits in the pane.
TANK = {"w": 1.56, "h": 0.72, "d": 0.55}
STAND = 0.03                # of the cabinet under the tank in view, from the pane's bottom edge
TRIM = 0.022                # the black frame along the glass's top and bottom edge
CORNER = 0.010              # the sealed corner at each end of the front glass
WATER = 0.665               # water's depth from the tank's floor: the waterline is 3.3 cm under the top trim's lower edge
SAND = (0.035, 0.095)       # sand's depth at the front glass and at the back: it climbs away from the viewer
ROOM_WALL = 0.10            # the room's wall this far behind the tank's back
LAMP = {"w": 1.20, "h": 0.035, "d": 0.16, "above": 0.085, "back": 0.20}   # a bar lamp hung over the tank; "back": its front edge behind the glass

# The two layouts. A mound is a heap of rounded boulders: where (x across from the tank's middle, z back from the glass), how wide the heap is,
# how high it may reach above the tank's floor, how many stones and their half-widths. A stone is one boulder set by hand:
# (x, z, half-width, half-height, half-depth); it rests on whatever is under it.
LAYOUTS = {
    # Left TV. One long slope: high against the far (left) end, running down to open sand on the right, with an outlier at the front.
    "south-screen": {
        "name": "the slope", "seed": 5,
        "mounds": [
            {"x": -0.52, "z": 0.36, "spread": 0.22, "top": 0.52, "n": 24, "size": (0.065, 0.150)},
            {"x": -0.10, "z": 0.40, "spread": 0.20, "top": 0.42, "n": 21, "size": (0.055, 0.125)},
            {"x": 0.28, "z": 0.43, "spread": 0.17, "top": 0.26, "n": 13, "size": (0.045, 0.100)},
            {"x": -0.30, "z": 0.15, "spread": 0.10, "top": 0.16, "n": 5, "size": (0.040, 0.075)},
        ],
        "stones": [(0.52, 0.22, 0.105, 0.075, 0.085), (0.62, 0.30, 0.060, 0.045, 0.055)],
    },
    # Right TV. An island in the middle with one standing stone, a low reef at the near (left) end and a corner heap at the far end:
    # three grounds with sand channels between them.
    "north-screen": {
        "name": "the island and two channels", "seed": 11,
        "mounds": [
            {"x": 0.08, "z": 0.33, "spread": 0.19, "top": 0.48, "n": 23, "size": (0.060, 0.140)},
            {"x": -0.52, "z": 0.40, "spread": 0.19, "top": 0.32, "n": 17, "size": (0.050, 0.115)},
            {"x": 0.58, "z": 0.40, "spread": 0.15, "top": 0.26, "n": 10, "size": (0.050, 0.105)},
        ],
        "stones": [(0.10, 0.30, 0.085, 0.190, 0.075), (-0.16, 0.15, 0.090, 0.035, 0.070), (0.40, 0.14, 0.050, 0.035, 0.045)],
    },
}

GREY = {"floor": .78, "water": .30, "surface": .62, "set": .55, "walls": .40}   # plain greys by kind, before the light
NAMES = ("floor", "open water", "surface", "set", "walls or rim")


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
        if s[1] + b <= min(m["top"] * np.exp(-.5 * far * far) + 2.2 * b, WATER - .07):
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


def window(pane: dict, layout: dict, tank: dict, size: tuple[int, int], central: bool = False) -> tuple[np.ndarray, dict[str, float], dict[str, float]]:
    """(the grey picture, the shares of the picture by kind, a few more measures)."""
    w, h = size
    half_w, half_h = pane["width"] / 2, pane["width"] * h / w / 2
    eye = pane["eye"] - pane["mid"]
    if central:
        eye = np.array([0.0, eye[1], eye[2]])
    X, Y = (g.ravel() for g in np.meshgrid(((np.arange(w) + .5) / w - .5) * 2 * half_w, (.5 - (np.arange(h) + .5) / h) * 2 * half_h))
    P = np.stack([X, Y, np.zeros_like(X)], 1)
    d = P - eye                                                      # t = 1 at the glass; behind it, z = -eye_z (t - 1)
    n = len(X)
    kind = np.full(n, 4)                                             # index into NAMES
    shade = np.full(n, GREY["walls"])
    dist = np.zeros(n)                                               # metres of water looked through

    y0 = -half_h + STAND                                             # the tank's outer bottom
    y1, x0, x1 = y0 + tank["h"], -tank["w"] / 2, tank["w"] / 2
    floor, line = y0 + .012, y0 + .012 + WATER                       # the tank's floor inside; the waterline
    dk = tank["d"] / K                                               # the tank's depth as it looks

    def at(t):
        return eye + t[:, None] * d

    # --- outside the tank: the room's wall, the lamp, the cabinet, the tank's outer end ---
    t_wall = 1 + (tank["d"] + ROOM_WALL) / eye[2]
    glow = np.exp(-((at(np.full(n, t_wall))[:, 1] - (y1 + LAMP["above"])) / .16) ** 2) * np.exp(-(at(np.full(n, t_wall))[:, 0] / .75) ** 2)
    shade[:] = .34 + .22 * glow                                      # the wall is lit by the lamp's spill
    best = np.full(n, t_wall)
    boxes = [("cabinet", (x0 - .02, -half_h - 1.0, -tank["d"] - .02), (x1 + .02, y0, 0.0), .16),
             ("tank", (x0, y0, -tank["d"]), (x1, y1, 0.0), .22),
             ("lamp", (-LAMP["w"] / 2, y1 + LAMP["above"], -LAMP["back"] - LAMP["d"]), (LAMP["w"] / 2, y1 + LAMP["above"] + LAMP["h"], -LAMP["back"]), .95)]
    for _, lo, hi, g in boxes:
        lo, hi = np.array(lo), np.array(hi)
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (lo - eye) / d, (hi - eye) / d
        a, b = np.where(np.isnan(a), -np.inf, a), np.where(np.isnan(b), np.inf, b)
        near, far = np.minimum(a, b).max(1), np.maximum(a, b).min(1)
        ok = (near < far) & (near > .999) & (near < best)
        best[ok], shade[ok] = near[ok], g

    # --- the front glass: trim, the air under the lid, and the water ---
    glass = (X > x0) & (X < x1) & (Y > y0) & (Y < y1)
    trim = glass & ((Y < y0 + TRIM) | (Y > y1 - TRIM) | (X < x0 + CORNER) | (X > x1 - CORNER))
    shade[trim] = .07
    lid = glass & ~trim & (Y >= line)
    shade[lid] = .70                                                 # bright air between the water and the lamp
    wet = np.flatnonzero(glass & ~trim & (Y < line))
    o, dw = np.broadcast_to(eye, (len(wet), 3)), d[wet]
    rocks = boulders(layout, tank)
    e = rocks.copy()
    e[:, 1] += floor
    e[:, 2] /= K
    e[:, 5] /= K
    with np.errstate(divide="ignore", invalid="ignore"):
        cand = {
            "back": (-dk - eye[2]) / dw[:, 2],
            "left": (x0 + .012 - eye[0]) / dw[:, 0], "right": (x1 - .012 - eye[0]) / dw[:, 0],
            "top": (line - eye[1]) / dw[:, 1],
            # the sand: y = floor + s0 - (s1 - s0) * z / dk (z as it looks): a plane that climbs to the back
            "sand": (floor + SAND[0] - eye[1] - (SAND[1] - SAND[0]) / dk * eye[2]) / (dw[:, 1] + (SAND[1] - SAND[0]) / dk * dw[:, 2]),
        }
    tb = np.full(len(wet), np.inf)
    kb = np.full(len(wet), 1)
    look = {"back": (1, GREY["water"]), "left": (4, .46), "right": (4, .46), "top": (2, GREY["surface"]), "sand": (0, GREY["floor"])}
    for name, t in cand.items():
        t = np.where(np.isfinite(t) & (t > 1.0005), t, np.inf)
        ok = t < tb
        tb[ok], kb[ok] = t[ok], look[name][0]
    gb = np.select([kb == 0, kb == 1, kb == 2], [GREY["floor"], GREY["water"], GREY["surface"]], .46)
    te, which = _ellipsoids(o, dw, e, 1.0005)
    rock = te < tb
    tb[rock], kb[rock] = te[rock], 3
    cut = Y[wet] < floor + SAND[0]                                   # the sand's own edge against the front glass
    tb[cut], kb[cut], rock[cut] = 1.0, 0, False
    p = o + tb[:, None] * dw
    # light from the lamp above: the boulders' own roundness, and what stands between them and the lamp
    up = np.array([0.12, 1.0, 0.10]) / np.linalg.norm([0.12, 1.0, 0.10])
    norm = np.zeros((len(wet), 3))
    norm[kb == 0] = (0, 1, 0)
    if rock.any():
        c, r = e[which[rock], :3], e[which[rock], 3:]
        g = (p[rock] - c) / r ** 2
        norm[rock] = g / np.linalg.norm(g, axis=1, keepdims=True)
    lit = np.flatnonzero((kb == 0) | (kb == 3))
    shadow = np.isfinite(_ellipsoids(p[lit] + .004 * norm[lit], np.broadcast_to(up, (len(lit), 3)), e, 1e-4)[0])
    light = np.clip(norm[lit] @ up, 0, 1) * np.where(shadow, .45, 1.0)
    gb[rock] = GREY["set"]
    gb[lit] = gb[lit] * (.30 + .85 * light)
    wave = np.sin(p[:, 0] * 46) * np.sin(p[:, 2] * K * 52 + 1.3)
    gb[kb == 2] = GREY["surface"] + .16 * wave[kb == 2]              # a ruffled mirror, seen from below
    through = np.linalg.norm((p - (o + dw)) * (1, 1, K), axis=1)     # true metres of water
    veil = 1 - np.exp(-.55 * through)
    shade[wet] = gb * (1 - veil) + .36 * veil
    kind[wet], dist[wet] = kb, through

    share = {NAMES[k]: float((kind == k).mean()) for k in range(5)}
    ends = np.zeros(n, bool)
    ends[wet] = (kb == 4)
    top = float((rocks[:, 1] + rocks[:, 4]).max())
    more = {"tank": float(glass.mean()), "end walls in the water": float(ends.mean()), "lid": float(lid.mean()), "trim": float(trim.mean()),
            "boulders": len(rocks), "highest": top, "eye_x": float(eye[0]), "eye_y": float(eye[1]), "eye_back": float(eye[2])}
    return shade.reshape(h, w), share, more


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=960, help="of one window's picture")
    ap.add_argument("--out", default="")
    ap.add_argument("--tank", default="", help="another box to try: width,height,depth")
    ap.add_argument("--central", action="store_true", help="each tank seen from straight in front (not what the room sees): to compare")
    a = ap.parse_args()
    tank = dict(TANK)
    if a.tank:
        tank = dict(zip("whd", (float(v) for v in a.tank.split(","))))
    p, _ = panes()
    size = a.width, a.width * 9 // 16
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(13, a.width // 52))
    except OSError:
        font = ImageFont.load_default()
    bar, gap = 3 * (font.size + 6) + 8, 14
    print(f"tank {tank['w']:.2f} x {tank['h']:.2f} x {tank['d']:.2f} m (looks {tank['d'] / K:.2f} m deep), {tank['w'] * tank['d'] * WATER * 1000:.0f} litres of water")
    shots = []
    for screen, tv in (("south-screen", "LEFT TV"), ("north-screen", "RIGHT TV")):
        img, share, more = window(p[screen], LAYOUTS[screen], tank, size, a.central)
        line = ", ".join(f"{k} {v:.0%}" for k, v in share.items())
        print(f"{tv} ({screen}), \"{LAYOUTS[screen]['name']}\": {line}")
        print(f"    the tank fills {more['tank']:.0%} of the picture; of the walls: tank ends seen through the water {more['end walls in the water']:.1%}, "
              f"lit air under the lid {more['lid']:.1%}, trim {more['trim']:.1%}; {more['boulders']} boulders, the highest {more['highest']:.2f} m above the tank's floor; "
              f"eye {more['eye_x']:+.2f} m across, {more['eye_y']:+.2f} m up, {more['eye_back']:.2f} m back", flush=True)
        card = Image.new("RGB", (size[0], size[1] + bar), (16, 16, 16))
        card.paste(Image.fromarray((255 * np.clip(img, 0, 1) ** (1 / 1.6)).astype(np.uint8)).convert("RGB"), (0, 0))
        dr = ImageDraw.Draw(card)
        dr.text((6, size[1] + 5), f"{tv} ({screen}): {LAYOUTS[screen]['name']}", fill=(240, 240, 240), font=font)
        dr.text((6, size[1] + 5 + font.size + 6), line, fill=(200, 200, 200), font=font)
        dr.text((6, size[1] + 5 + 2 * (font.size + 6)), f"tank {tank['w']:.2f} x {tank['h']:.2f} x {tank['d']:.2f} m, {more['tank']:.0%} of the picture, life size", fill=(160, 160, 160), font=font)
        shots.append(card)
    both = Image.new("RGB", (2 * size[0] + gap, size[1] + bar), (0, 0, 0))
    both.paste(shots[0], (0, 0))
    both.paste(shots[1], (size[0] + gap, 0))
    out = Path(a.out) if a.out else renders() / "cichlid_sketch.jpg"
    both.save(out, quality=90)
    print(out)


if __name__ == "__main__":
    main()
