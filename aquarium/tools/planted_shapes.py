"""The planted view's shapes stage: the rounds' pictures (ours beside the photograph of the same side) and the export for the engine.

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_shapes"
    $CPU sides OUT.jpg                      # the four discus side on, under their photographs laid straight to the same framing
    $CPU faces OUT.jpg                      # head on, three-quarter, the face, from above, below and behind; photographs above
    $CPU tetra OUT.jpg                      # the cardinal beside its photographs
    $CPU poses OUT.jpg                      # what moves, in its extremes: fins laid back and spread, bars faint and dark, a brake, a hard turn
    $CPU life  OUT.jpg                      # each animal at the TV's own pixels, near the glass and far, on a grey ground
    $CPU tv    OUT.jpg [--px=1280] [--window=x0,x1,y0,y1] [--bare] [--fine=1]       # the left TV through its real pane, life size
    $CPU set   OUT.jpg                      # wood and litter from near, beside the film's and a photograph's
    $CPU page  OUT.jpg SIDES FACES SET TETRA TV        # those five pictures on one page, for the keeper
    $CPU export                             # every mesh and map into <workspace>/assets/planted, and shapes.json there (the import rows)

Fish are drawn by the engine's own shader text (fins_move, fish_skin, this view's two pieces), the set by planted_set.hlsl, all under one lamp: a stand-in for the
engine's lighting, to judge shape, paint and size by, not the scene. Photographs: <workspace>/assets/planted/references/photos/raw, credits in planted_photo_sources.txt.
"""
from __future__ import annotations

import sys
from functools import lru_cache

import numpy as np
from numba import njit
from PIL import Image, ImageDraw, ImageFont

from aquarium.tools import planted_discus as D
from aquarium.tools import scene_fish as F
from aquarium.tools.common import workspace

PHOTOS = workspace() / "assets" / "planted" / "references" / "photos" / "raw"
STILL = (.1, .05, 0, .25, .40, (.15, .15, 0), (0, 0))

# photograph -> the snout and the middle of the tail's edge, in shares of its height from its left top corner; where those lie on the grid
SIDES = {"green": ("discus_029.jpg", (.2867, .5800), (1.1556, .5444)), "brown": ("discus_030.jpg", (.2311, .5722), (1.1500, .5333)),
         "blue": ("discus_031.jpg", (.0467, .5611), (.7222, .7111)), "barred": ("discus_007.jpg", (.3556, .5467), (1.1467, .4889))}


def font(size=17):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default()


def sheet(rows, out, cell) -> None:
    """rows of (picture, words), a plain grid."""
    im = Image.new("RGB", (max(len(r) for r in rows) * (cell[0] + 6), len(rows) * (cell[1] + 6)))
    d = ImageDraw.Draw(im)
    for j, r in enumerate(rows):
        for i, (p, words) in enumerate(r):
            p = p if isinstance(p, Image.Image) else Image.fromarray(p)
            if p.size != tuple(cell):
                k = min(cell[0] / p.width, cell[1] / p.height)
                p = p.resize((round(p.width * k), round(p.height * k)), Image.LANCZOS)
            x, y = i * (cell[0] + 6), j * (cell[1] + 6)
            im.paste(p, (x + (cell[0] - p.width) // 2, y + (cell[1] - p.height) // 2))
            d.text((x + 9, y + 6), words, fill=(0, 0, 0), font=font()), d.text((x + 8, y + 5), words, fill=(255, 255, 255), font=font())
    if im.width > 2560:
        im = im.resize((2560, round(im.height * 2560 / im.width)), Image.LANCZOS)
    im.save(out, quality=91)
    print("wrote", out, im.size, flush=True)


def straight(file, snout, tail, cell, wide, middle=.5, ys=(-.075, -.03)) -> Image.Image:
    """The photograph turned, scaled and mirrored so that the snout lies at (0, ys[0]) and the tail's edge at (1, ys[1]); `wide` body lengths across."""
    p = np.asarray(Image.open(PHOTOS / file).convert("RGB"), float)
    H, W = p.shape[:2]
    s, e = np.array(snout) * H, (np.array(tail) - np.array(snout)) * H
    m = 1 if e[0] > 0 else -1
    q = complex(e[0] * m, -e[1]) / complex(1, ys[1] - ys[0])
    X, Y = np.meshgrid((np.arange(cell[0]) + .5) / cell[0] * wide + middle - wide / 2, (cell[1] / 2 - np.arange(cell[1]) - .5) / cell[0] * wide)
    Z = (X + 1j * (Y - ys[0])) * q
    u, v = s[0] + m * Z.real, s[1] - Z.imag
    off = (u < 0) | (v < 0) | (u > W - 1.01) | (v > H - 1.01)
    u, v = np.clip(u, 0, W - 1.01), np.clip(v, 0, H - 1.01)
    i, j = v.astype(int), u.astype(int)
    a, b = (v - i)[..., None], (u - j)[..., None]
    o = (p[i, j] * (1 - b) + p[i, j + 1] * b) * (1 - a) + (p[i + 1, j] * (1 - b) + p[i + 1, j + 1] * b) * a
    return Image.fromarray(np.where(off[..., None], 20, o).astype(np.uint8))


def photo(file, box) -> Image.Image:
    return Image.open(PHOTOS / file).convert("RGB").crop(box)


@lru_cache(None)
def dress(name, raised=.6, press=0.0, dark=.35):
    return D.build(name), D.shaders(name, raised, press, dark)


def shot(name, view, middle, height, wide, cell, state=STILL, **how):
    """One discus: `middle` along the body and `height` at the picture's middle, `wide` body lengths across."""
    fish, runs = dress(name, **how)
    L = fish.kind.length * 100
    return F.picture(fish, cell, view=view, state=state, fill=(wide * L,), centre=((D.PIVOT - middle) * L, 0.0, height * L), runs=runs)


def sides(out) -> None:
    cell = (760, 760)
    sheet([[(straight(*SIDES[n], cell, 1.14), "photograph " + SIDES[n][0][7:10]) for n in SIDES], [(shot(n, (90, 0), .5, 0, 1.14, cell), "ours: " + n) for n in SIDES]], out, cell)


def faces(out, few=False) -> None:
    c = (600, 600)
    a = [(photo("discus_023.jpg", (60, 10, 370, 710)), "photograph 023"), (photo("discus_008.jpg", (200, 0, 760, 560)), "008"), (photo("discus_025.jpg", (470, 290, 790, 610)), "025"),
         (photo("discus_029.jpg", (195, 300, 395, 500)), "029"), (photo("discus_005.jpg", (330, 190, 640, 500)), "005: turning away")]
    b = [(("green", (3, 2), .4, -.02, 1.12), "ours, head on"), (("blue", (52, 4), .45, 0, 1.12), "ours, three-quarter"), (("green", (66, 0), .16, -.06, .42), "ours: green"),
         (("green", (90, 0), .12, -.04, .27), "ours: green"), (("blue", (128, 2), .5, 0, 1.12), "ours: blue"), (("brown", (90, 0), .72, .0, .62), "ours: brown, the rear"),
         (("barred", (74, 0), .16, -.06, .42), "ours: barred"), (("green", (20, 50), .45, 0, 1.12), "ours from above"), (("blue", (60, -45), .45, 0, 1.12), "ours from below"),
         (("brown", (175, 4), .55, 0, 1.12), "ours from behind")]
    b = [(shot(*q, c), words) for q, words in b[:5 if few else 10]]
    sheet([a, *(b[i:i + 5] for i in range(0, len(b), 5))], out, c)


def poses(out) -> None:
    """The parts that move, in their extremes: the shader's own text on the finished mesh."""
    c, rows = (500, 440), []
    say = [("fins laid back, bars faint", dict(raised=0.0, press=0.0, dark=0.0), STILL), ("fins spread, bars dark", dict(raised=1.0, press=0.0, dark=1.0), STILL),
           ("soft edges to one side", dict(raised=.7, press=1.0), (.3, .1, 0, .25, .4, (.15, .15, 0), (0, 0))), ("braking: side fins forward", dict(raised=1.0), (.1, .05, .1, .25, .2, (.2, .2, 0), (0, 1))),
           ("a hard turn", dict(raised=.9), (.2, .5, 1.0, .6, .7, (.6, -.6, .2), (0, 0)))]
    for view in ((90, 0), (30, 12)):
        rows.append([(shot("green", view, .5, 0, 1.24, c, state=st, **how), words) for words, how, st in say])
    sheet(rows, out, c)


# ------------------------------------------------------------------------------------------------- the tank through the real pane, at life size

UE = np.array([[0., 0, -1], [1, 0, 0], [0, 1, 0]])                   # the tank's frame (right, up, to the viewer) -> Unreal's (into the tank, right, up)
K = 1.36                                                             # water looks so much shallower than it is
LAMP = dict(x=(-.47, .42), y=1.014, z=-.24)                           # the scene's one narrow bar over the discus tank; use() sets the tank's own
TANK_OF = {"south-screen": "discus", "north-screen": "green"}
BACK = {"discus": (np.array([.030, .021, .012]), "painted"), "green": (np.array([.085, .105, .100]), "lit")}      # a back painted dark; a back lit from behind (Green Aqua)


def use(key):
    """The tank's own lamp, from the scene file: one View is drawn at a time."""
    from aquarium.tools.planted_green import TANKS, WATER
    l = TANKS[key]["shell"]["lamps"][0]
    global WARM, ROOM
    ROOM = ROOMS[key]
    LAMP.update(x=(l["x"] - l["length"] / 2, l["x"] + l["length"] / 2), y=WATER + l["above"], z=l["z"], power=l["power"] / 2.6)       # 2.6: the discus tank's, which LIGHT was set by
    WARM = np.array(l.get("colour", (1.0, .94, .82)), float)                                                                         # the lamp's own colour
    if TANKS[key]["shell"].get("back") == "painted":
        BACK[key] = (np.array(TANKS[key]["shell"]["paint"]) * .30, "painted")                                                   # the painted back as the shell has it, in the lamp's light far below it
    else:
        BACK[key] = (np.array((.78, .82, .84)) * 1.6 * LAMP["power"], "lit")      # a lit panel: the shell's (0.8 white, tank_shell_solid.hlsl, times the lamp's level), nearly
                                                                                  # white in the middle as in the film (run 5, round 3: the shell's wall paint read flat grey)
    return TANKS[key]
LIGHT, WARM = 9.0, np.array([1.0, .94, .82])
ROOM = (1.6, .25, .30, 5.0)                                          # what silver mirrors (aq_scene_fish.TANK["Room"]: surface, walls, bed, gain); use() sets the tank's own
ROOMS = {"discus": (1.6, .20, .85, 5.0), "green": (1.6, .35, .60, 5.0)}      # run 5: under the bar the pale sand is the brightest thing below a fish, not .30: a flank turned a little
                                                                     # down mirrors it, the film's moving pale sheen. planted_export gives each kind its tank's, for the engine
SET_IN = {"Kind": 1, "UV": 2, "Id": 2, "VC": 4, "TBN": 9}


# a clear fin is scattered dot by dot in an even order, so that the four dots of a pixel mix to its real clearness (the engine mixes them over time)
ORDER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + .5) / 16


@njit(cache=True, fastmath=True)
def _cover(scr, dep, faces, uv, solid, zb, ids, bary, mark):
    """Triangles into a picture that is already begun: the nearest wins. `solid`: the map of how solid a clear fin is (2 x 2: all of it)."""
    h, w = zb.shape
    mh, mw = solid.shape
    for n in range(len(faces)):
        a, b, c = faces[n]
        ax, ay, bx, by, cx, cy = scr[a, 0], scr[a, 1], scr[b, 0], scr[b, 1], scr[c, 0], scr[c, 1]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-12:
            continue
        for y in range(max(int(min(ay, by, cy)), 0), min(int(max(ay, by, cy)) + 1, h - 1) + 1):
            for x in range(max(int(min(ax, bx, cx)), 0), min(int(max(ax, bx, cx)) + 1, w - 1) + 1):
                px, py = x + .5, y + .5
                u = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
                v = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
                if u < 0 or v < 0 or u + v > 1:
                    continue
                z = dep[a] * u + dep[b] * v + dep[c] * (1 - u - v)
                if z >= zb[y, x]:
                    continue
                if mh > 2:
                    s, t = uv[a, 0] * u + uv[b, 0] * v + uv[c, 0] * (1 - u - v), uv[a, 1] * u + uv[b, 1] * v + uv[c, 1] * (1 - u - v)
                    if solid[min(max(int(t * mh), 0), mh - 1), min(max(int(s * mw), 0), mw - 1)] <= ORDER[y & 3, x & 3]:
                        continue
                zb[y, x], ids[y, x] = z, mark
                bary[y, x, 0], bary[y, x, 1], bary[y, x, 2] = u, v, n


def lamps(n=5):
    return np.array([(x, LAMP["y"], LAMP["z"]) for x in np.linspace(*LAMP["x"], n)])


class Shade:
    """What stands in the lamp's way: a map of depths from each of its places."""
    SIZE = 1100

    def __init__(self, things):
        self.maps = []
        for at in lamps():
            z = np.full((self.SIZE, self.SIZE), 9.0)
            for P, faces in things:
                scr, dep = self.look(at, P)
                _cover(scr, dep, np.ascontiguousarray(faces, np.int64), np.zeros((1, 2)), np.ones((2, 2), np.float32), z, np.zeros(z.shape, np.int64), np.zeros((*z.shape, 3)), 0)
            self.maps.append((at, z))

    def look(self, at, P):
        q = P - at
        far = np.maximum(-q[:, 1], 1e-3)
        return np.stack([(q[:, 0] / far / 2.6 + .5) * self.SIZE, (q[:, 2] / far / 2.6 + .5) * self.SIZE], 1), np.linalg.norm(q, axis=1)

    def light(self, P):
        out = np.zeros(len(P))
        for at, z in self.maps:
            s, d = self.look(at, P)
            i, j = np.clip(s[:, 1], 0, self.SIZE - 1).astype(int), np.clip(s[:, 0], 0, self.SIZE - 1).astype(int)
            out += d < z[i, j] + .004 + .006 * d
        return out / len(self.maps)


class View:
    """A piece of the left TV's picture. window: (left, right, low, high) in metres on the glass, the tank's frame; None: all of it. px: its width in pixels."""

    def __init__(self, px=1280, window=None, ss=2, screen="south-screen"):
        from aquarium.tools.planted_sketch import panes
        p = panes()[screen]
        self.key = TANK_OF[screen]
        self.tank = use(self.key)
        self.eye = p["eye"] - (p["mid"] - np.array([0, p["height"] / 2, 0]))
        x0, x1, y0, y1 = window or (-p["width"] / 2, p["width"] / 2, 0, p["height"])
        self.box, self.k, self.ss = (x0, x1, y0, y1), px * ss / (x1 - x0), ss
        self.w, self.h = px * ss, int(round((y1 - y0) * px / (x1 - x0))) * ss
        self.zb, self.ids, self.bary = np.full((self.h, self.w), 1e9), np.full((self.h, self.w), -1), np.zeros((self.h, self.w, 3))
        self.things, self.casts = [], []

    def project(self, P):
        t = self.eye[2] / (self.eye[2] - P[:, 2] / K)
        return np.stack([(self.eye[0] + (P[:, 0] - self.eye[0]) * t - self.box[0]) * self.k, (self.box[3] - self.eye[1] - (P[:, 1] - self.eye[1]) * t) * self.k], 1), 1 / t

    def add(self, P, faces, shade, uv=None, solid=None, mirrors=True, casts=True):
        """A thing, and its images in the two end walls and in the surface from below. Images lie outside the box: the glass shows them only past those edges."""
        from aquarium.tools.planted_set import WATER, WIDE
        F_ = np.ascontiguousarray(faces, np.int64)
        if casts:
            self.casts.append((P, F_))
        images = [((1, 1), (0, 0), 1.0)] + ([((-1, 1), (WIDE, 0), .80), ((-1, 1), (-WIDE, 0), .80), ((1, -1), (0, 2 * WATER), .62), ((-1, -1), (WIDE, 2 * WATER), .5), ((-1, -1), (-WIDE, 2 * WATER), .5)] if mirrors else [])
        for (sx, sy), (ox, oy), dim in images:
            Q = np.minimum(P, (9, WATER, 9)) * (sx, sy, 1) + (ox, oy, 0)       # what stands out of the water is not seen from below
            if sy < 0:                                              # the surface is never quite flat
                Q[:, 1] += .012 * np.sin(Q[:, 0] * 31 + 2 * np.sin(Q[:, 2] * 40)) * np.clip((Q[:, 1] - WATER) * 6, 0, 1.5)
            scr, dep = self.project(Q)
            lo, hi = np.minimum.reduce([scr[F_[:, i]] for i in range(3)]), np.maximum.reduce([scr[F_[:, i]] for i in range(3)])
            keep = (P[F_, 1].min(1) < WATER) & (hi[:, 0] > 0) & (hi[:, 1] > 0) & (lo[:, 0] < self.w) & (lo[:, 1] < self.h) & (np.maximum.reduce([Q[F_[:, i], 2] for i in range(3)]) <= .0005)
            if keep.any():
                f = F_[keep]
                _cover(scr, dep, f, np.zeros((1, 2)) if uv is None else np.ascontiguousarray(uv, float), np.ones((2, 2), np.float32) if solid is None else solid, self.zb, self.ids, self.bary, len(self.things))
                self.things.append((f, shade, Q, dim))

    def picture(self, plain=None) -> Image.Image:
        use(self.key)
        sun = Shade(self.casts) if self.casts else None
        loss, veil = np.array(self.tank["shell"]["loss"]), np.array(self.tank["shell"]["veil"])
        out = self.water() if plain is None else np.broadcast_to(np.asarray(plain, float), (self.h, self.w, 3)).copy()
        for i, (F_, shade, Q, dim) in enumerate(self.things):
            y, x = np.nonzero(self.ids == i)
            if not len(y):
                continue
            b = self.bary[y, x]
            w = np.stack([b[:, 0], b[:, 1], 1 - b[:, 0] - b[:, 1]], 1)
            f = F_[b[:, 2].astype(np.int64)]
            at = lambda a: (np.asarray(a)[f] * w[..., None]).sum(1)      # noqa: E731, B023
            c = shade(at, self, sun)
            P = at(Q)
            t = (self.eye[2] / (self.eye[2] - P[:, 2] / K))[:, None]
            far = np.linalg.norm(P - (self.eye + (P / (1, 1, K) - self.eye) * t), axis=1)[:, None]
            keep = np.exp(-far * loss)
            out[y, x] = c * dim * keep + veil * (1 - np.exp(-far * 1.2))
        pic = out.reshape(self.h // self.ss, self.ss, self.w // self.ss, self.ss, 3).mean((1, 3))
        pic = pic * (1 + pic / 9) / (1 + pic)
        return Image.fromarray((np.clip(np.where(pic <= .0031308, pic * 12.92, 1.055 * np.maximum(pic, 1e-9) ** (1 / 2.4) - .055), 0, 1) * 255).astype(np.uint8))

    def water(self):
        """The empty tank: a dark painted back, end walls and surface that mirror it, the lamp's glints. Plain: the tank shell's part, not this stage's."""
        from aquarium.tools.planted_set import DEEP, WATER, WIDE
        X, Y = np.meshgrid(self.box[0] + (np.arange(self.w) + .5) / self.k, self.box[3] - (np.arange(self.h) + .5) / self.k)
        d = np.stack([X - self.eye[0], Y - self.eye[1], 0 * X - self.eye[2]], -1)
        with np.errstate(divide="ignore", invalid="ignore"):
            back = 0 * X + (self.eye[2] + DEEP / K) / self.eye[2]
            end = (np.sign(d[..., 0]) * WIDE / 2 - self.eye[0]) / d[..., 0]
            top = np.where(d[..., 1] > 0, (WATER - self.eye[1]) / d[..., 1], 9)
        first = np.minimum(np.minimum(back, end), top)
        p = self.eye + d * first[..., None]
        # an end wall is a mirror of the tank (planted.md): it shows the back, round the corner, a little dimmer. Run 4 painted it flat at 0.72 of the back,
        # and the back read as a hard rectangle (the keeper, 24 Dec, 22:00)
        q = self.eye + d * back[..., None]
        bx = np.where(q[..., 0] > WIDE / 2, WIDE - q[..., 0], np.where(q[..., 0] < -WIDE / 2, -WIDE - q[..., 0], q[..., 0]))
        side = (first == end)
        px_, py_ = np.where(side, bx, p[..., 0]), np.where(side, np.minimum(q[..., 1], WATER), p[..., 1])
        up = np.clip(py_ / WATER, 0, 1)
        glow = np.exp(-((px_ + .02) / .55) ** 2)
        paint, how = BACK[self.key]
        if how == "painted":
            c = paint * (.22 + (1.3 * up ** 2) * (.25 + .95 * glow))[..., None]                       # dark, lit only high up and under the lamp
        else:
            c = paint * (.45 + .55 * glow + .55 * (1 - up) ** 2)[..., None]                              # a lit back: bright low, where it shows between the plants
        c = np.where(side[..., None], c * .80, c)
        u, w = p[..., 0], p[..., 2] * K
        wave = np.sin(u * 61 + 2.1 * np.sin(w * 47)) + np.sin(w * 83 - u * 29 + 1.7 * np.sin(u * 37))
        under = np.exp(-(np.maximum(np.maximum(LAMP["x"][0] - u, u - LAMP["x"][1]), 0) / .10) ** 2 - ((w - LAMP["z"]) / .12) ** 2)
        return np.where((first == top)[..., None], c * .7 + (under * (.03 + .25 * np.clip(wave - .9, 0, 1) ** 1.5))[..., None] * WARM, c)


def lit(c, n, v, P, rough, spec, ao, sun, glow=0.0, through=0.0):
    """The scene's bar lamp over the water and the tank's soft light, on the engine's kind of skin. P in the tank's frame; n, v too."""
    to = np.stack([np.clip(P[:, 0], *LAMP["x"]), 0 * P[:, 0] + LAMP["y"], 0 * P[:, 0] + LAMP["z"]], 1) - P
    far = np.linalg.norm(to, axis=1)
    l = to / far[:, None]
    half = l + v
    half /= np.linalg.norm(half, axis=1, keepdims=True)
    nl, nv, nh = np.clip((n * l).sum(1), 0, 1), np.clip((n * v).sum(1), .02, 1), np.clip((n * half).sum(1), 0, 1)
    a2 = np.clip(rough, .05, 1) ** 4
    gloss = a2 / (np.pi * (nh * nh * (a2 - 1) + 1) ** 2) * (.08 * spec) / (4 * np.maximum(nl * .5 + .5, .1) * np.maximum(nv, .1)) * nl
    power = LIGHT * LAMP.get("power", 1.0) * np.clip(.42 / far, .25, 1.5) * sun
    soft = (.10 + .42 * (n[:, 1] * .5 + .5) ** 1.5 + .14 * np.clip(n[:, 2], 0, 1)) * ao
    out = c * ((power * nl / np.pi)[:, None] * WARM + soft[:, None] * np.array([1.0, .93, .80])) + (power * gloss)[:, None] * WARM + glow
    return out + through * (power * np.clip(-(n * l).sum(1), 0, 1) / np.pi)[:, None]


@lru_cache(None)
def _set_skin():
    from aquarium.tools import planted_set as P
    from aquarium.tools.assets_gltf import srgb_to_linear
    from aquarium.tools.shader_run import compiled, text
    code = text("planted_set").replace("Parameters.TangentToWorld", "TBN").replace("Parameters.TwoSidedSign", "1.0")
    one = lambda a: np.concatenate([a, np.ones((*a.shape[:2], 1))], 2).astype(np.float32)      # noqa: E731
    m, maps = P.maps(), {}
    for k in ("wood", "leaf", "sand"):
        n = m[f"{k}_N"] / 255.0
        n[..., 1] = 1 - n[..., 1]                                    # the importer turns the green round
        maps[k] = (one(srgb_to_linear(m[f"{k}_BC"] / 255.0)), one(n), one(m[f"{k}_ORM"] / 255.0))
    return compiled(code, SET_IN, {"Nrm": 3, "Rough": 1, "Spec": 1, "Ao": 1, "Sss": 3}, ["BaseTex", "NormalTex", "OrmTex"]), maps


UNIT = lambda q: q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)      # noqa: E731
OF = {"wood": (0, "wood"), "twigs": (0, "wood"), "leaves": (1, "leaf"), "sand": (2, "sand"), "bed": (2, "sand"), "stones": (4, "sand")}


def furnish(view: View, names=("wood", "leaves", "twigs", "sand"), fine=1.0, shift=(0, 0, 0), green=None) -> None:
    """The set into the view: planted_set's meshes by `names`, and planted_green's by `green` (of the view's own tank)."""
    from aquarium.tools import planted_green as G
    from aquarium.tools import planted_set as P
    run, maps_ = _set_skin()
    got = {**(P.meshes(names, fine) if names else {}), **(G.meshes(view.key, green) if green else {})}
    for n, m in got.items():
        kind, skin = OF.get(n, (G.KIND.get(n, 3), "leaf"))
        pts = m.points + shift
        N_, T, B = F._tangents({"points": m.points, "faces": m.faces, "uv0": m.uv0, "normals": m.normals})

        def shade(at, eye, sun, m=m, kind=kind, skin=skin, T=T, B=B, pts=pts):
            Q, nn = at(pts), UNIT(at(m.normals))
            v = UNIT(eye.eye - Q)
            back = (nn * v).sum(1, keepdims=True) < 0 if kind in (1, 3) else np.zeros((len(Q), 1), bool)
            s = run(Kind=kind, UV=at(m.uv0), Id=at(m.uv1), VC=at(m.colours), TBN=np.stack([UNIT(at(T)), UNIT(at(B)), nn], 1).reshape(-1, 9), **dict(zip(("BaseTex", "NormalTex", "OrmTex"), maps_[skin])))
            nor = np.where(back, -s["Nrm"], s["Nrm"])
            away = np.where((nn * (np.array([0, LAMP["y"], LAMP["z"]]) - Q)).sum(1) > 0, 1.0, -1.0)[:, None]
            light = sun.light(Q + .004 * nn * away) if sun else 1.0
            return lit(s["return"], nor, v, Q, s["Rough"][:, 0], s["Spec"][:, 0], s["Ao"][:, 0], light, 0.0, s["Sss"])
        view.add(pts, m.faces, shade)


def swim(view: View, fish, runs, metres, at, yaw, pitch=0.0, roll=0.0, state=STILL, level=0) -> None:
    """One fish in the tank: `at` its turning place (the tank's frame), yaw 0 into the tank, 90 to the viewer's right, degrees; pitch nose up."""
    from aquarium.tools.assets_gltf import srgb_to_linear
    m = fish.level[level]
    y, p, r = np.radians((yaw, pitch, roll))
    nose = np.array([np.sin(y) * np.cos(p), np.sin(p), -np.cos(y) * np.cos(p)])
    right = UNIT(np.cross(nose, [0, 1.0, 0])[None])[0]
    up = np.cross(right, nose)
    right, up = right * np.cos(r) - up * np.sin(r), up * np.cos(r) + right * np.sin(r)
    turn = UE @ np.stack([nose, right, up], 1)
    P, _, got = F._moved(runs["move"], m, fish.numbers, turn, metres, state)
    W = (P @ F._UE.T) @ turn.T * metres @ UE + np.asarray(at)
    solid = fish.maps["base"][..., 3].astype(np.float32) / 255
    nor, tan, bit = (q @ F._UE.T @ turn.T for q in F._tangents(m))
    maps_ = {k: np.concatenate([a.astype(np.float32) / 255, np.ones((*a.shape[:2], 4 - a.shape[2]), np.float32)], 2) for k, a in fish.maps.items()}
    maps_["base"][..., :3] = srgb_to_linear(maps_["base"][..., :3])
    maps_["normal"][..., 1] = 1 - maps_["normal"][..., 1]
    scale, seed = fish.numbers["Scales"][0], (at[0] * 7.3 + at[1] * 3.1) % 1

    def shade(at_, eye, sun):
        Q = at_(W)
        lamp = (-LAMP["z"] * 100, np.mean(LAMP["x"]) * 100, LAMP["y"] * 100, np.ptp(LAMP["x"]) * 50)
        s = runs["skin"](TBN=np.stack([UNIT(at_(tan)), UNIT(at_(bit)), UNIT(at_(nor))], 1).reshape(-1, 9), Wide=.01, WP=Q @ UE.T * 100, Cam=UE @ eye.eye * 100, Fwd=(1.0, 0, 0), Near=0.0,
                         UV=at_(m["uv0"]), VC=at_(m["colours"][:, :3]), BaseTex=maps_["base"], NormalTex=maps_["normal"], OrmTex=maps_["orm"], UpTurn=at_(got["Turned"]),
                         LP=at_(m["points"] @ F._UE.T * 100) * scale, Seed=seed, Sheen=fish.numbers["Sheen"], LampA=lamp, LampB=lamp, Room=ROOM, Warm=(*WARM, 1.0))
        v = UNIT(eye.eye - Q)
        n = s["Nrm"] @ UE
        n = np.where((n * v).sum(1, keepdims=True) < -.05, -n, n)
        light = sun.light(Q + .006 * n) if sun else 1.0
        return lit(s["return"], n, v, Q, s["Rough"][:, 0], s["Spec"][:, 0], 1.0, light, s["Glow"], s["Sss"])
    view.add(W, m["faces"], shade, m["uv0"], solid)


# the first test's still: the animals where the film's hang (the world puts the real ones). look, metres, place, yaw, pitch, roll
CAST = [("green", .178, (.36, .52, -.20), 262, -8, 2), ("brown", .165, (.52, .42, -.34), 84, -12, -2), ("blue", .171, (.17, .41, -.13), 292, -10, 3), ("barred", .160, (.66, .60, -.42), 250, -6, 0),
        ("brown", .154, (.02, .56, -.44), 100, -4, 2), ("green", .148, (.40, .30, -.44), 200, -10, -2), ("barred", .141, (-.10, .33, -.24), 60, -14, 1)]


def tetras(n=30, seed=4):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        at = np.array([rng.normal(.22, .26), np.clip(rng.normal(.30, .07), .20, .5), np.clip(rng.normal(-.34, .13), -.55, -.07)])
        out.append((rng.uniform(.027, .034), at, rng.choice((90, 270)) + rng.normal(0, 24), rng.normal(-3, 8), rng.uniform(0, 1), rng.normal(0, .25)))
    return out


def tv(px=1280, window=None, ss=2, fine=1.0, fish=True, only=None, names=("wood", "leaves", "twigs", "sand"), screen="south-screen") -> Image.Image:
    v = View(px, window, ss, screen)
    from aquarium.tools import planted_green as G
    if v.key == "green":
        furnish(v, (), fine, green=G.NAMES["green"])
        if fish:
            from aquarium.tools import planted_tetra as T
            f, runs, rng = T.build("neon"), T.shaders(), np.random.default_rng(5)
            for k in range(60):                                   # a loose shoal in two bunches: the world puts the real ones
                c = (-.35, .55, -.30) if k % 3 else (.25, .62, -.22)
                at = np.array(c) + rng.normal(0, 1, 3) * (.13, .06, .09)
                swim(v, f, runs, rng.uniform(.027, .034), at, rng.choice((90, 270)) + rng.normal(0, 18), rng.normal(-2, 6), 0, (rng.uniform(), .2, 0, rng.uniform(), .3, (.1, .1, 0), (0, 0)), 1)
        return v.picture()
    furnish(v, names, fine, green=G.NAMES["discus"])
    if fish:
        for i, (n, metres, at, yaw, pitch, roll) in enumerate(CAST[:only]):
            f, runs = dress(n)
            swim(v, f, runs, metres, at, yaw, pitch, roll, ((i * .37) % 1, .10, .25 * np.sin(2.4 * i), (i * .29) % 1, .45, (.3 * np.sin(i), -.3 * np.sin(i), .1), (0, 0)), 0 if px > 900 else 1)
        from aquarium.tools import planted_tetra as T
        f = T.build("cardinal")
        runs = T.shaders()
        for metres, at, yaw, pitch, t, bend in tetras():
            swim(v, f, runs, metres, at, yaw, pitch, 0, (t, .3 * (abs(bend) > .2), bend, t, .3, (.1, .1, 0), (0, 0)), 1)
    return v.picture()


def life(out) -> None:
    """Each animal pixel for pixel as the TV has it (3840 across 1.65 m): 7 cm behind the glass and at the tank's far end, over the photograph shrunk to the same size."""
    from aquarium.tools import planted_tetra as T
    cell, rows = (620, 460), []
    wide = cell[0] / 3840 * 1.65
    who = [(n, *dress(n), .165) for n in D.LOOKS] + [("cardinal", T.build("cardinal"), T.shaders(), .032)]
    for z, words in ((-.07, "7 cm behind the glass"), (-.52, "52 cm behind it")):
        row = []
        for i, (n, f, runs, L) in enumerate(who):
            v = View(cell[0], (-wide / 2, wide / 2, .5 - wide * cell[1] / cell[0] / 2, .5 + wide * cell[1] / cell[0] / 2), 2)
            t = v.eye[2] / (v.eye[2] - z / K)
            at = (0.0, v.eye[1] + (.5 - v.eye[1]) / t, z)
            swim(v, f, runs, L, at, 268 if z > -.2 else 78, -6, 1)
            row.append((v.picture((.012, .010, .008)), f"{n}: {words}"))
        rows.append(row)
    top = [(straight(*SIDES[n], (440, 440), 1.14).resize((420, 420), Image.LANCZOS), "photograph " + SIDES[n][0][7:10]) for n in D.LOOKS] + [(photo("tetra_038.jpg", (0, 200, 960, 560)), "photograph 038")]
    sheet([top, *rows], out, cell)


def tetra(out) -> None:
    from aquarium.tools import planted_tetra as T
    c = (700, 420)
    rows = [[(photo("tetra_038.jpg", (40, 180, 940, 600)), "photograph 038"), (photo("tetra_044.jpg", (40, 60, 960, 420)), "photograph 044"), (photo("tetra_033.jpg", (380, 60, 780, 560)), "photograph 033")]]
    for f, n in ((T.build("cardinal"), "cardinal"), (T.build("neon"), "neon")):
        rows.append([(F.picture(f, c, view=v, state=(.1, .3, .1, .25, .3, (.1, .1, 0), (0, 0)), runs=T.shaders()), f"ours: {n}") for v in ((90, 0), (75, 12), (25, 6))])
    sheet(rows, out, c)


def set_(out) -> None:
    """Root wood and leaf litter from near, under the film's and a photograph's."""
    import io
    import subprocess
    film = next((PHOTOS.parents[1] / "film").glob("*pKf5hRhO_e8*"))
    got = subprocess.run(["ffmpeg", "-v", "error", "-ss", "6", "-i", str(film), "-frames:v", "1", "-threads", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True).stdout
    c = (840, 560)
    a = [(Image.open(io.BytesIO(got)).convert("RGB"), "the film, 0:06"), (Image.open(PHOTOS / "tetra_102.jpg").convert("RGB"), "photograph 102"),
         (Image.open(PHOTOS / "discus_010.jpg").convert("RGB"), "photograph 010")]
    b = [(tv(c[0], q, 2, fish=False), w) for q, w in (((-.80, .20, .26, .927), "ours: roots"), ((-.30, .30, 0, .40), "ours: litter"), ((.20, .82, .513, .926), "ours: roots through the surface"))]
    sheet([a, b], out, c)


def page(out, *files) -> None:
    w, ims = 2560, [Image.open(f).convert("RGB") for f in files]
    ims = [i.resize((w, round(i.height * w / i.width)), Image.LANCZOS) for i in ims]
    im, y = Image.new("RGB", (w, sum(i.height + 10 for i in ims))), 0
    for i in ims:
        im.paste(i, (0, y))
        y += i.height + 10
    im.save(out, quality=86)
    print("wrote", out, im.size, flush=True)


def main() -> None:
    a = sys.argv[1:]
    o = dict(q.lstrip("-").split("=") for q in a[2:] if "=" in q)
    if a[:1] == ["export"]:
        from aquarium.tools.planted_export import export
        return export()
    if a[:1] == ["page"]:
        return page(*a[1:])
    if a[:1] == ["set"]:
        return set_(a[1])
    if len(a) < 2 or a[0] not in ("sides", "faces", "tetra", "life", "poses", "tv"):
        raise SystemExit(__doc__)
    if a[0] != "tv":
        return globals()[a[0]](a[1])
    box = tuple(float(q) for q in o["window"].split(",")) if "window" in o else None
    px = int(o.get("px", 1280))
    tv(px, box, int(o.get("ss", 2)), float(o.get("fine", 1)), "--bare" not in a, int(o["only"]) if "only" in o else None, screen=o.get("screen", "south-screen")).save(a[1], quality=92)
    print("wrote", a[1], flush=True)


if __name__ == "__main__":
    main()
