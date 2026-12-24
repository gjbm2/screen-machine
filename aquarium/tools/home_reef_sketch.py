"""The living-room reef tanks as plain grey solids through both real TVs, in a few seconds and without Unreal: for composing the layout.

    chrt -i 0 taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=. \
        ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.home_reef_sketch [--eye room|own|point] [--swap] [--out sketch.png]

A tank per screen (owner, 23 Dec 2026): the anemone tank behind one TV, the seahorse tank behind the other. Life size: the TV is a hole in the
wall and the tank stands right behind it, smaller than the TV, so its ends, rim, waterline and lamp show.

Metres. Each tank in its own TV's frame: x to the viewer's right from the pane's middle, y up from the pane's middle, the glass at z = 0 and the
water at z < 0. The panes and the eye come from the room as recorded (aquarium/service/views.py), never from numbers here.
What is under water is drawn 1/1.36 as deep as it is (research_notes/Aquarium views/gaps-and-answers.md, section 2): the eye stays where it is.

Rays against boxes, ellipsoids, upright posts and a sloping sand bed; plain greys, the water by distance. Prints what share of each picture
is floor, open water, water surface, set, and walls or rim. Everything about the layout is in the constants below, for now.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import views
from aquarium.tools.common import renders

SQUASH = 1.36                   # water behind flat glass looks this much shallower
TVS = ("south-screen", "north-screen")          # the left TV, the right TV
GLASS = 0.012                   # the tank's glass, seen at the front corners
TRIM = 0.015                    # the dark strip at the top and the foot of the front pane
GAP = 0.12                      # from the tank's back to the room's wall behind it
LAMP_UP, LAMP_T = 0.08, 0.03    # the lamp bar: above the rim, and how thick
FOG = 0.9                       # per metre of water: little, a tank is clear

# Each tank: wide, high, deep (real metres); "x": its middle from the pane's middle; "foot": its base above the pane's bottom edge (the stand's
# top shows below it); "water": the waterline below the rim; "sand": the bed's height at the front glass and at the back.
# Solids, all in real metres, x from the tank's middle, y from the tank's base, z from the front glass (negative):
#   ("e", kind, (x, y, z), (rx, ry, rz))   an ellipsoid
#   ("b", kind, (x0, y0, z0), (x1, y1, z1))  a box
#   ("p", kind, (x, y, z), radius, height)   an upright post
ANEMONE = dict(
    name="anemone tank", size=(1.50, 0.74, 0.60), x=0.0, foot=0.03, water=0.03, sand=(0.05, 0.13), lamp=1.00,
    solids=[
        # the left island: a broad base, the shoulder the anemone sits on, a peak behind
        ("e", "rock", (-0.36, 0.14, -0.38), (0.30, 0.19, 0.17)),
        ("e", "rock", (-0.14, 0.20, -0.24), (0.17, 0.13, 0.12)),
        ("e", "rock", (-0.54, 0.33, -0.46), (0.15, 0.18, 0.11)),
        ("e", "rock", (-0.60, 0.11, -0.20), (0.11, 0.09, 0.10)),
        # the anemone: a bubble-tip, 30 cm across, its foot in the rock, a little left of the middle, 0.24 m behind the glass, its crown at
        # the eye's height so that it is seen from the side, as in the film; and a smaller one that has split off it, behind
        ("e", "anemone", (-0.14, 0.375, -0.24), (0.15, 0.09, 0.13)),
        ("e", "anemone", (-0.40, 0.36, -0.40), (0.09, 0.06, 0.08)),
        # the right island, lower and further back, with a gap of open water between the two
        ("e", "rock", (0.44, 0.14, -0.42), (0.23, 0.17, 0.14)),
        ("e", "rock", (0.56, 0.29, -0.48), (0.12, 0.14, 0.09)),
        ("e", "rock", (0.16, 0.07, -0.14), (0.10, 0.05, 0.07)),
        # torch and hammer coral heads on the right island; a patch of polyps on the left peak
        ("e", "coral", (0.36, 0.33, -0.40), (0.08, 0.07, 0.07)),
        ("e", "coral", (0.52, 0.45, -0.47), (0.07, 0.06, 0.06)),
        ("e", "coral", (-0.54, 0.52, -0.45), (0.08, 0.035, 0.06)),
        # for scale only: two clownfish (75 and 55 mm) at the anemone, two yellow tangs (12 cm) in the gap, two cleaner shrimps (5.5 cm)
        ("e", "animal", (-0.06, 0.48, -0.22), (0.037, 0.018, 0.009)),
        ("e", "animal", (-0.24, 0.45, -0.20), (0.027, 0.013, 0.007)),
        ("e", "animal", (0.14, 0.42, -0.30), (0.060, 0.045, 0.008)),
        ("e", "animal", (0.28, 0.56, -0.44), (0.060, 0.045, 0.008)),
        ("e", "animal", (0.30, 0.24, -0.34), (0.027, 0.008, 0.008)),
        ("e", "animal", (0.16, 0.128, -0.14), (0.027, 0.008, 0.008)),
    ])
SEAHORSE = dict(
    name="seahorse tank", size=(1.40, 0.78, 0.50), x=0.0, foot=0.03, water=0.03, sand=(0.04, 0.10), lamp=0.90,
    solids=[
        # low rubble along the floor: the mandarin fish's ground
        ("e", "rock", (-0.46, 0.07, -0.30), (0.21, 0.09, 0.13)),
        ("e", "rock", (-0.14, 0.06, -0.19), (0.14, 0.07, 0.09)),
        ("e", "rock", (0.18, 0.08, -0.34), (0.20, 0.10, 0.12)),
        ("e", "rock", (0.52, 0.06, -0.20), (0.12, 0.07, 0.09)),
        # one spire at the outer end, with a ledge
        ("e", "rock", (0.50, 0.24, -0.38), (0.14, 0.27, 0.10)),
        ("e", "rock", (0.37, 0.36, -0.36), (0.11, 0.04, 0.08)),
        # sea fans to hold on to, flat and facing the glass, 30 to 45 cm tall, each on its stem
        ("p", "fan", (-0.38, 0.12, -0.28), 0.008, 0.16), ("e", "fan", (-0.38, 0.40, -0.28), (0.17, 0.19, 0.008)),
        ("p", "fan", (0.04, 0.10, -0.22), 0.008, 0.12), ("e", "fan", (0.04, 0.33, -0.22), (0.13, 0.15, 0.008)),
        ("p", "fan", (0.22, 0.15, -0.40), 0.007, 0.10), ("e", "fan", (0.22, 0.36, -0.40), (0.10, 0.13, 0.008)),
        ("p", "fan", (-0.62, 0.10, -0.40), 0.006, 0.10), ("e", "fan", (-0.62, 0.28, -0.40), (0.07, 0.11, 0.008)),
        # seaweed in soft clumps
        ("e", "plant", (-0.16, 0.17, -0.38), (0.09, 0.13, 0.06)),
        ("e", "plant", (0.36, 0.48, -0.36), (0.07, 0.09, 0.05)),
        ("e", "plant", (-0.56, 0.16, -0.18), (0.05, 0.08, 0.04)),
        # for scale only: three seahorses (12 to 14 cm) on the fans, two mandarin fish (6 cm) on the rubble
        ("e", "animal", (-0.30, 0.40, -0.262), (0.018, 0.062, 0.012)),
        ("e", "animal", (-0.46, 0.30, -0.262), (0.017, 0.058, 0.012)),
        ("e", "animal", (0.07, 0.30, -0.202), (0.018, 0.066, 0.012)),
        ("e", "animal", (-0.12, 0.138, -0.16), (0.030, 0.012, 0.010)),
        ("e", "animal", (0.24, 0.186, -0.28), (0.028, 0.011, 0.010)),
    ])
LAYOUT = {"south-screen": ANEMONE, "north-screen": SEAHORSE}     # which TV has which tank is the owner's choice: --swap shows the other way

# what a ray can end on -> (the share it counts towards, its grey)
KINDS = {
    "sand": ("floor", .62), "back": ("open water", .09), "surface": ("water surface", .50),
    "rock": ("set", .33), "anemone": ("set", .52), "coral": ("set", .45), "fan": ("set", .40), "plant": ("set", .42),
    "animal": ("animals (scale only)", .92),
    "end": ("walls or rim", .17), "end outside": ("walls or rim", .22), "air": ("walls or rim", .24), "trim": ("walls or rim", .04),
    "glass edge": ("walls or rim", .30), "lamp": ("walls or rim", .88), "stand": ("walls or rim", .07), "wall": ("walls or rim", .26),
}
ORDER = list(KINDS)
SHARES = ("floor", "open water", "water surface", "set", "walls or rim", "animals (scale only)")


def panes(eye: str = "room") -> dict[str, dict]:
    """Each TV's glass and eye at life size, in its own frame (x and y from the pane's middle). The eye as the big tank takes it
    (bigtank_tank.panes): the room's true distance and height, and from side to side half way between the pane's middle and the room's point."""
    half, point = views.windows(scale=1.0), views.windows(scale=1.0, strength=1.0)
    out = {}
    for s in TVS:
        w = {k: np.array(v, float) for k, v in half[s].items()}
        mid = (w["lr"] + w["ul"]) / 2
        e = np.array(point[s]["eye"], float)
        x = {"room": w["eye"][0], "own": mid[0], "point": e[0]}[eye]
        out[s] = {"wide": float(w["lr"][0] - w["ll"][0]), "high": float(w["ul"][1] - w["ll"][1]), "eye": np.array([x - mid[0], e[1] - mid[1], e[2]])}
    return out


def _ellipsoid(o, d, c, r):
    p, q = (o - c) / r, d / r
    a, b, k = (q * q).sum(1), (p * q).sum(1), (p * p).sum(1) - 1
    disc = b * b - a * k
    t = (-b - np.sqrt(np.maximum(disc, 0))) / a
    t = np.where((disc > 0) & (t > 0), t, np.inf)
    n = (o + np.where(np.isfinite(t), t, 0)[:, None] * d - c) / (r * r)
    return t, n


def _box(o, d, lo, hi):
    with np.errstate(divide="ignore", invalid="ignore"):
        a, b = (lo - o) / d, (hi - o) / d
    near, far = np.minimum(a, b), np.maximum(a, b)
    k = np.argmax(near, 1)
    t0, t1 = near.max(1), far.min(1)
    t = np.where((t0 <= t1) & (t0 > 0), t0, np.inf)
    n = np.zeros_like(d)
    n[np.arange(len(d)), k] = -np.sign(d[np.arange(len(d)), k])
    return t, n


def _post(o, d, c, radius, height):
    p = o[:, [0, 2]] - np.array([c[0], c[2]])
    q = d[:, [0, 2]]
    a, b, k = (q * q).sum(1), (p * q).sum(1), (p * p).sum(1) - radius * radius
    disc = b * b - a * k
    t = (-b - np.sqrt(np.maximum(disc, 0))) / np.maximum(a, 1e-12)
    y = o[:, 1] + t * d[:, 1]
    t = np.where((disc > 0) & (t > 0) & (y > c[1]) & (y < c[1] + height), t, np.inf)
    n = np.zeros_like(d)
    n[:, [0, 2]] = p + np.where(np.isfinite(t), t, 0)[:, None] * q
    return t, n


def look(tank: dict, pane: dict, width: int) -> tuple[np.ndarray, dict[str, float]]:
    """(the picture through this TV, the share of it that each kind takes)."""
    W, H, D = tank["size"]
    n = width, round(width * pane["high"] / pane["wide"])
    u, v = (g.ravel() for g in np.meshgrid((np.arange(n[0]) + .5) / n[0] - .5, .5 - (np.arange(n[1]) + .5) / n[1]))
    base = -pane["high"] / 2 + tank["foot"]
    # the glass point of every ray in the tank's own frame: x from its middle, y from its base
    o = np.stack([u * pane["wide"] - tank["x"], v * pane["high"] - base, np.zeros(len(u))], 1)
    d = o - (pane["eye"] - [tank["x"], base, 0])
    wl = H - tank["water"]
    kind = np.full(len(u), ORDER.index("wall"))
    light, far = np.full(len(u), 0.75), np.zeros(len(u))
    K = {k: i for i, k in enumerate(ORDER)}

    front = (np.abs(o[:, 0]) < W / 2) & (o[:, 1] > 0) & (o[:, 1] < H)
    edge = front & ((np.abs(o[:, 0]) > W / 2 - GLASS) | (o[:, 1] < TRIM) | (o[:, 1] > H - TRIM))
    wet = front & ~edge & (o[:, 1] < wl)
    kind[front & ~edge] = K["air"]                                   # over the water, under the rim
    kind[front & (np.abs(o[:, 0]) > W / 2 - GLASS)] = K["glass edge"]
    kind[front & ((o[:, 1] < TRIM) | (o[:, 1] > H - TRIM))] = K["trim"]
    kind[o[:, 1] <= 0] = K["stand"]
    light[o[:, 1] <= 0] = 1.0

    # --- beside and above the tank, in air: the lamp, the near end from outside, the room's wall behind
    air = ~front & (o[:, 1] > 0)
    oa, da = o[air], d[air]
    t_wall = (-(D + GAP)) / da[:, 2]
    y_wall = oa[:, 1] + t_wall * da[:, 1]
    best, k_air = t_wall.copy(), np.full(air.sum(), K["wall"])
    lit = 0.45 + 0.75 * np.exp(-((y_wall - (H + LAMP_UP)) / 0.30) ** 2)        # the lamp's spill on the wall
    t, nn = _box(oa, da, np.array([-tank["lamp"] / 2, H + LAMP_UP, -0.72 * D]), np.array([tank["lamp"] / 2, H + LAMP_UP + LAMP_T, -0.28 * D]))
    m = t < best
    best[m], k_air[m] = t[m], K["lamp"]
    lit[m] = np.where(nn[m, 1] < 0, 1.0, 0.25)                                # its lit face is underneath
    t, nn = _box(oa, da, np.array([-W / 2, 0, -D]), np.array([W / 2, H, 0]))
    m = t < best
    best[m], k_air[m], lit[m] = t[m], K["end outside"], 0.9
    kind[air], light[air] = k_air, lit

    # --- through the front glass, under the waterline: the ray in real metres, the water's depth un-squashed
    ow = o[wet]
    dw = d[wet] * [1, 1, SQUASH]
    with np.errstate(divide="ignore", invalid="ignore"):
        ts = [(-D) / dw[:, 2],
              np.where(dw[:, 0] < 0, (-W / 2 - ow[:, 0]) / dw[:, 0], np.inf), np.where(dw[:, 0] > 0, (W / 2 - ow[:, 0]) / dw[:, 0], np.inf),
              np.where(dw[:, 1] > 0, (wl - ow[:, 1]) / dw[:, 1], np.inf)]
    best = np.min(ts, 0)
    k_w = np.array([K["back"], K["end"], K["end"], K["surface"]])[np.argmin(ts, 0)]
    nrm = np.array([[0, 0, 1.0], [1, 0, 0], [-1, 0, 0], [0, 1, 0]])[np.argmin(ts, 0)]
    s0, s1 = tank["sand"]
    g = (s1 - s0) / D
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(ow[:, 1] < s0, 0.0, (s0 - ow[:, 1]) / (dw[:, 1] + g * dw[:, 2]))
    m = (t >= 0) & (t < best)
    best[m], k_w[m], nrm[m] = t[m], K["sand"], (0, 1, g)
    for sol in tank["solids"]:
        if sol[0] == "e":
            t, nn = _ellipsoid(ow, dw, np.array(sol[2], float), np.array(sol[3], float))
        elif sol[0] == "b":
            t, nn = _box(ow, dw, np.array(sol[2], float), np.array(sol[3], float))
        else:
            t, nn = _post(ow, dw, np.array(sol[2], float), sol[3], sol[4])
        m = t < best
        best[m], k_w[m], nrm[m] = t[m], K[sol[1]], nn[m]
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    lw = 0.38 + 0.62 * np.clip(nrm @ np.array([0.15, 0.95, 0.27]), 0, 1)           # one lamp overhead, a little in front
    x_hit = ow[:, 0] + best * dw[:, 0]
    z_hit = best * dw[:, 2]
    top = k_w == K["surface"]
    lw[top] = 0.75 + 0.25 * np.sin(38 * x_hit[top] + 21 * z_hit[top]) * np.sin(27 * z_hit[top] - 9 * x_hit[top])
    lw[(k_w == K["back"]) | (k_w == K["end"])] = 1.0
    kind[wet], light[wet] = k_w, lw
    far[wet] = best * np.linalg.norm(dw, axis=1)

    grey = np.array([KINDS[k][1] for k in ORDER])[kind] * light
    keep = np.exp(-FOG * far)[:, None]
    wetc = np.zeros(len(u), bool)
    wetc[wet] = True
    img = np.where(wetc[:, None], grey[:, None] * [.86, .98, 1.08] * keep + np.array([.05, .11, .17]) * (1 - keep), grey[:, None] * [1.0, .98, .94])
    share = {s: float(np.mean([KINDS[ORDER[i]][0] == s for i in kind])) for s in SHARES}
    share.update({"kind " + k: float((kind == i).mean()) for i, k in enumerate(ORDER)})
    return np.clip(img, 0, 1).reshape(n[1], n[0], 3), share


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--eye", choices=("room", "own", "point"), default="room",
                    help="room: as the big tank takes it; own: straight in front of each TV; point: both TVs from the room's one point")
    ap.add_argument("--swap", action="store_true", help="the seahorse tank on the left TV")
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    ps = panes(a.eye)
    lay = dict(zip(TVS, [LAYOUT[s] for s in (reversed(TVS) if a.swap else TVS)]))
    font = ImageFont.load_default()
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
        if Path(f).is_file():
            font = ImageFont.truetype(f, max(13, a.width // 44))
    shots = []
    for s in TVS:
        tank, pane = lay[s], ps[s]
        W, H, D = tank["size"]
        img, share = look(tank, pane, a.width)
        side = "left TV" if s == TVS[0] else "right TV"
        print(f"{s} ({side}): {tank['name']} {W:.2f} x {H:.2f} x {D:.2f} m, {W * (H - tank['water']) * D * 1000:.0f} litres; "
              f"pane {pane['wide']:.2f} x {pane['high']:.2f} m, eye {pane['eye'][0]:+.2f} m to the side, {pane['eye'][1]:+.3f} up, {pane['eye'][2]:.2f} back")
        print("   " + "; ".join(f"{k} {share[k]:.1%}" for k in SHARES))
        print("   of which: " + ", ".join(f"{k} {share['kind ' + k]:.1%}" for k in ORDER if share["kind " + k] > 0.0005), flush=True)
        im = Image.fromarray((255 * img ** (1 / 2.2)).astype(np.uint8))
        bar = Image.new("RGB", (im.width, 3 * (font.size + 6) + 8), (24, 24, 24))
        dr = ImageDraw.Draw(bar)
        dr.text((8, 4), f"{side.upper()} ({s}): {tank['name']}, {W:.2f} x {H:.2f} x {D:.2f} m, life size", fill=(240, 240, 240), font=font)
        dr.text((8, 4 + font.size + 6), "  ".join(f"{k} {share[k]:.0%}" for k in SHARES[:3]), fill=(200, 200, 200), font=font)
        dr.text((8, 4 + 2 * (font.size + 6)), "  ".join(f"{k} {share[k]:.0%}" for k in SHARES[3:5]) + "   (white: animals, for scale)", fill=(200, 200, 200), font=font)
        both = Image.new("RGB", (im.width, im.height + bar.height))
        both.paste(im, (0, 0))
        both.paste(bar, (0, im.height))
        shots.append(both)
    gap = 24
    sheet = Image.new("RGB", (sum(s.width for s in shots) + gap, shots[0].height), (60, 60, 60))
    sheet.paste(shots[0], (0, 0))
    sheet.paste(shots[1], (shots[0].width + gap, 0))
    out = Path(a.out) if a.out else renders() / "home_reef_sketch.png"
    sheet.save(out)
    print(out)


if __name__ == "__main__":
    main()
