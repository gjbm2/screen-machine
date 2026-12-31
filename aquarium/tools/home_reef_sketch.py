"""The living-room reef tanks as plain grey solids through both real TVs, in a few seconds and without Unreal: for composing the layout.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_sketch [--swap] [--width 960] [--out sketch.png]

The TV's whole picture IS each tank's front glass (the owner, 24 Dec 2026): 1.65 x 0.93 m, edge to edge, in the pane's own plane. Nothing in
front of or round the glass is drawn. The container shows from inside: the end walls from the picture's edges, the back wall and its corners, the
bed meeting the glass along the bottom, the surface from below along the top.

Metres. Each tank in its own frame, the scene file's: x to the viewer's right from the picture's middle, y up from the picture's bottom edge (the
tank's inside floor), the glass at z = 0 and the water at z < 0. The panes come from the room as recorded and the eye from the scene file
(aquarium/service/panes.py), never from numbers here. What is under water is drawn 1/1.36 as deep as it is (research_notes/Aquarium
views/gaps-and-answers.md, section 2): the eye stays where it is.

Rays against boxes, ellipsoids, upright posts and a sloping sand bed; plain greys, the water by distance. Prints what share of each picture
is floor, open water, water surface, set, and walls. The layout's numbers are the scene's own file, aquarium/scene/home-reef.json.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import panes as PN
from aquarium.service.world import tank_shell as TS
from aquarium.tools.common import renders

TVS = ("south-screen", "north-screen")          # the left TV, the right TV
GLASS = 0.0                     # nothing of the glass itself is drawn: the TV is the glass
TRIM = 0.0                      # nor any strip along it
FOG = 0.9                       # per metre of water: little, a tank is clear
SCENE = Path(__file__).resolve().parents[1] / "scene" / "home-reef.json"
_SCENE = json.loads(SCENE.read_text())
SQUASH = TS.K                                   # water behind flat glass looks this much shallower


# Each tank as this tool and home_reef_motion draw it: "size": its inside, wide, high (to the water's surface), deep; "water": the surface below that
# (0); "sand": the bed's height at the front glass and at the back; "x", "foot": its middle and its floor from the pane's (0). Its solids:
#   ("e", kind, (x, y, z), (rx, ry, rz))   an ellipsoid
#   ("b", kind, (x0, y0, z0), (x1, y1, z1))  a box
#   ("p", kind, (x, y, z), radius, height)   an upright post
def tanks(path=SCENE) -> list[dict]:
    """The scene file's tanks as this tool draws them, in the file's order."""
    scene = json.loads(Path(path).read_text())
    out = []
    for n, t in enumerate(scene["tanks"]):
        solids = []
        for q in t["solids"]:
            if q["shape"] == "p":
                solids.append(("p", q["kind"], tuple(q["at"]), q["radius"], q["height"]))
            else:
                solids.append((q["shape"], q["kind"], tuple(q["at"]), tuple(q["r"])))
        for a in t.get("anemones", []):                 # an anemone, as a mound over its disc
            k = a["size"]
            solids.append(("e", "anemone", (a["at"][0], a["at"][1] + .035 * k, a["at"][2]), (.125 * k, .085 * k, .12 * k)))
        for m in scene.get("scale_marks", {}).get(str(n), []):
            solids.append(("e", "animal", tuple(m[:3]), tuple(m[3:])))
        out.append(dict(name=t["name"], size=(TS.Shell.width, TS.Shell.height, t["shell"]["depth"]), x=0.0, foot=0.0, water=0.0, sand=tuple(t["shell"]["substrate"]), solids=solids,
                        screen=t["screen"], hero=[tuple(a["at"]) for a in t.get("anemones", [])]))
    return out


_TANKS = sorted(tanks(), key=lambda t: t["screen"])
ANEMONE, SEAHORSE = _TANKS[0], _TANKS[1]
HERO = ANEMONE["hero"][0]                       # the middle of the hero anemone's disc
LAYOUT = {"south-screen": ANEMONE, "north-screen": SEAHORSE}     # which TV has which tank is the owner's choice: --swap shows the other way

# what a ray can end on -> (the share it counts towards, its grey)
KINDS = {
    "sand": ("floor", .62), "back": ("open water", .09), "surface": ("water surface", .50),
    "rock": ("set", .33), "anemone": ("set", .52), "coral": ("set", .45), "fan": ("set", .40), "plant": ("set", .42),
    "animal": ("animals (scale only)", .92), "end": ("end walls", .17),
}
ORDER = list(KINDS)
SHARES = ("floor", "open water", "water surface", "set", "end walls", "animals (scale only)")


def eye() -> dict:
    """What panes.panes takes for this view's eye: the scene file's numbers."""
    return dict(scale=1.0, eye_back=_SCENE["eye_back"], eye_drop=_SCENE["eye_drop"], strength=_SCENE["eye_strength"])


def panes(_=None) -> dict[str, dict]:
    """Each TV's glass and eye at life size, in its own frame (x and y from the pane's middle)."""
    out = {}
    for s, p in PN.panes(**eye()).items():
        if s in TVS:
            out[s] = {"wide": p["width"], "high": p["height"], "eye": p["eye"] - p["mid"]}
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
    # the glass point of every ray in the tank's own frame: x from its middle, y from its floor
    o = np.stack([u * pane["wide"], (v + .5) * pane["high"], np.zeros(len(u))], 1)
    d = (o - (pane["eye"] + [0, pane["high"] / 2, 0])) * [1, 1, SQUASH]        # the ray in true metres, the water's depth un-squashed
    K = {k: i for i, k in enumerate(ORDER)}
    with np.errstate(divide="ignore", invalid="ignore"):
        ts = [(-D) / d[:, 2],
              np.where(d[:, 0] < 0, (-W / 2 - o[:, 0]) / d[:, 0], np.inf), np.where(d[:, 0] > 0, (W / 2 - o[:, 0]) / d[:, 0], np.inf),
              np.where(d[:, 1] > 0, (H - o[:, 1]) / d[:, 1], np.inf)]
    best = np.min(ts, 0)
    kind = np.array([K["back"], K["end"], K["end"], K["surface"]])[np.argmin(ts, 0)]
    nrm = np.array([[0, 0, 1.0], [1, 0, 0], [-1, 0, 0], [0, 1, 0]])[np.argmin(ts, 0)]
    s0, s1 = tank["sand"]
    g = (s1 - s0) / D
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(o[:, 1] < s0, 0.0, (s0 - o[:, 1]) / (d[:, 1] + g * d[:, 2]))
    m = (t >= 0) & (t < best)
    best[m], kind[m], nrm[m] = t[m], K["sand"], (0, 1, g)
    for sol in tank["solids"]:
        if sol[0] == "e":
            t, nn = _ellipsoid(o, d, np.array(sol[2], float), np.array(sol[3], float))
        elif sol[0] == "b":
            t, nn = _box(o, d, np.array(sol[2], float), np.array(sol[3], float))
        else:
            t, nn = _post(o, d, np.array(sol[2], float), sol[3], sol[4])
        m = t < best
        best[m], kind[m], nrm[m] = t[m], K[sol[1]], nn[m]
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    light = 0.38 + 0.62 * np.clip(nrm @ np.array([0.15, 0.95, 0.27]), 0, 1)        # one lamp overhead, a little in front
    light[(kind == K["sand"]) & (o[:, 1] < s0)] = .62                              # the bed's cut face against the glass
    x, y, z = (o + best[:, None] * d).T
    top = kind == K["surface"]
    light[top] = 0.75 + 0.25 * np.sin(38 * x[top] + 21 * z[top]) * np.sin(27 * z[top] - 9 * x[top])
    wall = (kind == K["back"]) | (kind == K["end"])
    light[wall] = .55 + .75 * np.clip(y[wall] / H, 0, 1)                           # the lamps' light on the walls, stronger toward the surface
    corner = np.exp(-(W / 2 - np.abs(x)) / .02) * (kind == K["back"]) + np.exp(-(D + z) / .02) * (kind == K["end"])
    light *= 1 - .5 * np.clip(corner, 0, 1)
    grey = np.array([KINDS[k][1] for k in ORDER])[kind] * light
    keep = np.exp(-FOG * best * np.linalg.norm(d, axis=1))[:, None]
    img = grey[:, None] * [.86, .98, 1.08] * keep + np.array([.05, .11, .17]) * (1 - keep)
    share = {s: float(np.mean([KINDS[ORDER[i]][0] == s for i in kind])) for s in SHARES}
    share.update({"kind " + k: float((kind == i).mean()) for i, k in enumerate(ORDER)})
    return np.clip(img, 0, 1).reshape(n[1], n[0], 3), share


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--swap", action="store_true", help="the seahorse tank on the left TV")
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    ps = panes()
    lay = dict(zip(TVS, [LAYOUT[s] for s in (reversed(TVS) if a.swap else TVS)]))
    font = ImageFont.load_default()
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
        if Path(f).is_file():
            font = ImageFont.truetype(f, max(13, a.width // 60))
    shots = []
    for s in TVS:
        tank, pane = lay[s], ps[s]
        W, H, D = tank["size"]
        img, share = look(tank, pane, a.width)
        side = "left TV" if s == TVS[0] else "right TV"
        print(f"{s} ({side}): {tank['name']} {W:.2f} x {H:.2f} x {D:.2f} m; pane {pane['wide']:.2f} x {pane['high']:.2f} m, "
              f"eye {pane['eye'][0]:+.2f} m to the side, {pane['eye'][1]:+.3f} up, {pane['eye'][2]:.2f} back")
        print("   " + "; ".join(f"{k} {share[k]:.1%}" for k in SHARES))
        print("   of which: " + ", ".join(f"{k} {share['kind ' + k]:.1%}" for k in ORDER if share["kind " + k] > 0.0005), flush=True)
        im = Image.fromarray((255 * img ** (1 / 2.2)).astype(np.uint8))
        both = Image.new("RGB", (im.width, im.height + font.size + 12), (24, 24, 24))
        both.paste(im, (0, 0))
        ImageDraw.Draw(both).text((8, im.height + 4), f"{side.upper()}: {tank['name']}   " + "  ".join(f"{k} {share[k]:.0%}" for k in SHARES[:5]), fill=(230, 230, 230), font=font)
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
