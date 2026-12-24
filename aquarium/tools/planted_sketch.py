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

The layout, the eye and how each water looks are read from aquarium/scene/planted.json (`tanks`, `eye_back`); nothing of them is written here.
Metres. Here a tank's own frame is u from its left end to its right, v up from its base, w back from its front glass; the file's is x from the
middle, y up, z behind the glass (negative): u = x + 0.825, w = -z.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import panes as PN
from aquarium.tools.common import renders

N_WATER = 1.333                    # air to water at the front glass
SCENE = Path(__file__).resolve().parents[1] / "scene" / "planted.json"
NUMBERS = json.loads(SCENE.read_text())
EYE = dict(scale=1.0, eye_back=NUMBERS["eye_back"], eye_drop=NUMBERS["eye_drop"], strength=NUMBERS["eye_strength"])
ASPECT = 9 / 16
WIDE, HIGH = 1.65, 1.65 * ASPECT                                      # the glass is the whole of the TV's picture
SAND, LITTER, CARPET, WOOD, STONE, PLANT, FISH = range(7)
GREY = {SAND: .66, LITTER: .40, CARPET: .50, WOOD: .30, STONE: .56, PLANT: .44, FISH: .12}
SCREENS = {"south-screen": "LEFT TV (south)", "north-screen": "RIGHT TV (north)"}

KIND = {"wood": WOOD, "stone": STONE, "plant": PLANT, "leaf": LITTER}


def _tank(t: dict) -> dict:
    """One tank of the file, as the drawing below has its numbers. The water stands at the picture's top edge (`air` 0), so the surface shows from below."""
    g, u = t["grey"], lambda x: round(x + WIDE / 2, 4)
    return dict(key=t["key"], name=t["name"], width=WIDE, height=HIGH, depth=t["shell"]["depth"], air=0.0, sand=tuple(t["shell"]["substrate"]), loss=g["loss"],
                veil=tuple(g["veil"]), back=tuple(g["back"]), floor=t["floor"], set=t["set"],
                lamp=dict(u=tuple(u(x) for x in g["lamp"]["x"]), w=tuple(-z for z in g["lamp"]["z"]), above=g["lamp"]["above"], point=g["lamp"]["point"]))


TANKS = {t["screen"]: _tank(t) for t in NUMBERS["tanks"]}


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
        f = self.t["floor"]
        on = KIND.get(f["on"], CARPET)
        if "bare" in f:                                     # a patch of open sand
            x, z, a, b = f["bare"]
            bare = ((u - WIDE / 2 - x) / a) ** 2 + ((w + z) / b) ** 2 < 1
        else:                                               # a sand path up the valley, narrowing as it climbs
            k = np.clip(w / self.t["depth"], 0, 1)
            x, over, half, less = f["path"]
            bare = np.abs(u - (x + WIDE / 2 + over * k)) < half - less * k
        return np.where(bare, SAND, on)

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


def build(tank: dict, fish: bool = False) -> Set:
    """The file's set of one tank; with `fish`, stand-ins placed by hand, for size only."""
    s = Set(tank)
    here = lambda p: np.asarray(p, float) * (1, 1, -1) + (WIDE / 2, 0, 0)                            # noqa: E731
    s.mounds += [(x + WIDE / 2, -z, sx, sz, a) for x, z, sx, sz, a in tank["floor"]["mounds"]]
    for l in tank["set"]["limbs"]:
        s.limb(here(l["at"]), l["r"][0], l["r"][1], KIND[l["what"]])
    for b in tank["set"]["balls"]:
        s.ball(here(b["at"]), b["half"], KIND[b["what"]], b.get("yaw", 0.0))
    rng = np.random.default_rng(7)
    if fish and tank["key"] == "discus":
        for u, v, w, yaw in ((0.76, 0.44, 0.22, 10), (1.01, 0.58, 0.38, 172), (1.25, 0.48, 0.28, -20), (1.36, 0.64, 0.40, 200),
                             (0.60, 0.33, 0.40, 35), (1.48, 0.40, 0.20, 160), (0.95, 0.30, 0.15, -70)):
            s.ball((u, v, w), (.081, .076, .014), FISH, yaw)                                          # a discus: 16 cm long, 15 tall, 2.8 thick
        for _ in range(40):                                                                          # cardinals, a loose cloud low among the back roots
            s.ball((1.14, 0.36, 0.42) + rng.normal(0, 1, 3) * (.24, .05, .05), (.016, .0055, .0035), FISH, rng.normal(0, 40) + rng.choice((0, 180)))
    elif fish:
        for _ in range(60):
            s.ball((0.70, 0.50, 0.26) + rng.normal(0, 1, 3) * (.20, .05, .06), (.016, .0055, .0035), FISH, rng.normal(15, 14))
    return s.freeze()


BUILD = {"discus": build, "green": build}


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
