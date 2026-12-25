"""The cichlid view's shapes stage: the rounds' pictures (ours beside the photograph of the same side) and the export for the engine.

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_shapes"
    $CPU sides  OUT.jpg [NAME ...]          # each fish side on, beside its photograph straightened to the same framing (cichlid_fish.NAMES)
    $CPU faces  OUT.jpg                     # heads, backs, bellies beside photographs of those sides
    $CPU tv     OUT.jpg [--px=1280] [--step=.0035] [--bare]      # both TVs through the real pane, life size: stones, sand and sixteen fish each
    $CPU life   OUT.jpg [NAME ...]          # each fish at the TV's own pixels, near the glass and far, beside its photograph
    $CPU stones OUT.jpg                     # pieces of the TVs beside the film's frames
    $CPU ranks  OUT.jpg                     # fins laid back and raised, junior to senior
    $CPU keeper OUT.jpg                     # the contact picture
    $CPU export                             # every mesh and map into <workspace>/assets/cichlid, and shapes.json there (the import rows)

The fish are drawn with the engine's own skin shader under one lamp (scene_fish.picture). The photographs are in
<workspace>/assets/cichlid/references/photos (SOURCES.md there), never in the repo.
"""
from __future__ import annotations

import re
import sys

import numpy as np
from numba import njit
from PIL import Image, ImageDraw, ImageFont

from aquarium.tools import cichlid_fish as C
from aquarium.tools import cichlid_rock as R
from aquarium.tools import scene_fish as F
from aquarium.tools.common import workspace

PHOTOS = workspace() / "assets" / "cichlid" / "references" / "photos"
CELL = (760, 486)
WIDE = 1.12                                                          # body lengths across a side picture

# photograph -> the snout and the middle of the tail's edge, in pixels of a picture 700 high; how much its heights are shrunk
SIDES = {
    "cobalt": ("335_zebra.jpg", (112, 352), (825, 283)), "barred": ("341_zebra.jpg", (794, 390), (85, 335)), "red": ("355_red-zebra.jpg", (20, 348), (985, 560)),
    "pale": ("304_demasoni.jpg", (187, 393), (551, 334)), "demasoni": ("021_demasoni.jpg", (812, 262), (160, 385)), "junior": ("307_demasoni.jpg", (394, 345), (1000, 440)),
    "lab": ("318_yellow-lab.jpg", (165, 282), (835, 400))}
# photograph, its crop (its own pixels), the fish, the view (degrees round from the nose, and up), the middle along the body (snout 0), its height, how many body lengths across; state
STILL = (.1, .12, 0, .62, .10, (.1, .1, .1), (0, 0))
FACES = [
    ("332_zebra.jpg", (0, 0, 420, 420), "cobalt", (-62, 6), .13, .02, .46), ("300_demasoni.jpg", (60, 60, 560, 520), "junior", (58, 6), .17, .01, .44),
    ("053_yellow-lab.jpg", (120, 40, 420, 333), "lab", (-68, 4), .17, .01, .52), ("038_yellow-lab.jpg", (80, 120, 220, 290), "lab", (-10, 4), .20, .0, .56),
    ("113_mbuna.jpg", (100, 215, 330, 370), "barred", (62, 48), .45, .0, 1.15), ("114_mbuna.jpg", (70, 70, 260, 290), "barred", (100, 84), .45, .0, 1.1),
    ("301_demasoni.jpg", (380, 40, 900, 560), "demasoni", (-125, 8), .45, .0, 1.1), ("363_red-zebra.jpg", (480, 150, 960, 520), "red", (-80, 4), .17, .0, .52),
]


def kind(name):
    for mesh, names in C.NAMES.items():
        if name in names:
            return C.KINDS[mesh][names.index(name)]
    raise KeyError(name)


def straight(file, snout, tail, cell=CELL, wide=WIDE) -> Image.Image:
    """The photograph turned and scaled so that the snout lies at 0 and the tail's edge at 1, mirrored where the fish looks to the right."""
    p = Image.open(PHOTOS / file).convert("RGB")
    k = p.height / 700
    s, t = np.array(snout) * k, np.array(tail) * k
    e = t - s
    n = np.hypot(*e)
    e = e / n
    up = np.array([e[1], -e[0]]) * (1 if e[0] > 0 else -1)
    X, Y = np.meshgrid(np.arange(cell[0]) + .5, np.arange(cell[1]) + .5)
    x, y = X / cell[0] * wide - (wide - 1) / 2, (cell[1] / 2 - Y) / cell[0] * wide
    q = s + (x * n)[..., None] * e + (y * n)[..., None] * up
    a = np.asarray(p, float)
    u, v = np.clip(q[..., 0], 0, p.width - 1.01), np.clip(q[..., 1], 0, p.height - 1.01)
    i, j = v.astype(int), u.astype(int)
    fy, fx = (v - i)[..., None], (u - j)[..., None]
    o = (a[i, j] * (1 - fx) + a[i, j + 1] * fx) * (1 - fy) + (a[i + 1, j] * (1 - fx) + a[i + 1, j + 1] * fx) * fy
    return Image.fromarray(o.astype(np.uint8))


WASHED = {"Cobalt": (.30, .38, .50, .22), "Red": (.62, .42, .28, .24), "Demasoni": (.26, .32, .46, .16), "Lab": (.72, .62, .26, .52)}


def shaders(name, raised=1.0, shade=1.0) -> dict:
    """The engine's two shaders with this view's own pieces in their slots (cichlid_fins.hlsl, cichlid_shade.hlsl), joined as aq_scene_fish.fish joins them:
    raised: back, anal and belly fins, 1 up; shade: 1 a dark-barred senior, 0 a pale junior (the record's x[3] and x[2])."""
    from aquarium.tools.shader_run import SHADERS, compiled, text
    own = {n: (SHADERS / f"cichlid_{n}.hlsl").read_text(encoding="utf-8") for n in ("fins", "shade")}
    own["shade"] = re.sub(r"(dot\([^()]*\([^()]*\)\))\.xxx", r"float3(\1, \1, \1)", own["shade"])       # HLSL only (shader_run.py)
    if "own" not in _ran:
        skin = text("fins_tank_water", "fish_skin")
        for a, b in (("max(fwidth(LP.x), fwidth(LP.z))", "Wide"), ("Parameters.TangentToWorld", "TBN"), ("Parameters.TwoSidedSign", "1.0"), ("float3 orm = ", own["shade"] + "\nfloat3 orm = ")):
            assert a in skin, a
            skin = skin.replace(a, b, 1)
        _ran["own"] = (compiled(text("fins_move", OWN=own["fins"]), {**F.MOVE_IN, "Raised": 1, "Back": 4, "Belly": 4}, {"Turned": 4}),
                       compiled(skin, {**F.SKIN_IN, "Shade": 1, "Washed": 4, "Vivid": 4, "Tint": 4}, F.SKIN_OUT, ["BaseTex", "NormalTex", "OrmTex"]))
    mesh = next(m for m, names in C.NAMES.items() if name in names)
    lie = flesh(kind(name))
    return {"move": lambda **q: _ran["own"][0](Raised=raised, **lie, **q), "skin": lambda **q: _ran["own"][1](Shade=shade, Washed=WASHED[mesh], Vivid=(1, 1, 0, 0), Tint=(1, 1, 1, 0), **q)}


def shot(name, view, middle, height, wide, cell=CELL, state=STILL, raised=1.0, shade=1.0) -> Image.Image:
    fish = F.build(kind(name))
    L = fish.kind.length * 100
    return Image.fromarray(F.picture(fish, cell, view=view, state=state, runs=shaders(name, raised, shade), fill=(wide * L,), centre=((fish.numbers["Body"][0] - middle) * L, 0.0, height * L)))


def fit(p, cell=CELL):
    s = min(cell[0] / p.width, cell[1] / p.height)
    q = p.resize((round(p.width * s), round(p.height * s)), Image.LANCZOS)
    out = Image.new("RGB", cell, (12, 12, 12))
    out.paste(q, ((cell[0] - q.width) // 2, (cell[1] - q.height) // 2))
    return out


def font(size=17):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default()


def sheet(cells, across, out, cell=CELL) -> None:
    """cells: [(picture, words)]. A plain grid."""
    rows = -(-len(cells) // across)
    im = Image.new("RGB", (across * (cell[0] + 6), rows * (cell[1] + 6)), (0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, (p, words) in enumerate(cells):
        x, y = i % across * (cell[0] + 6), i // across * (cell[1] + 6)
        im.paste(p, (x, y))
        d.text((x + 9, y + 6), words, fill=(0, 0, 0), font=font())
        d.text((x + 8, y + 5), words, fill=(255, 255, 255), font=font())
    if im.width > 2560:
        im = im.resize((2560, round(im.height * 2560 / im.width)), Image.LANCZOS)
    im.save(out, quality=91)
    print("wrote", out, im.size, flush=True)


def sides(out, names) -> None:
    cells = []
    for n in names or SIDES:
        cells += [(straight(*SIDES[n]), "photograph " + SIDES[n][0][:3]), (shot(n, (90, 0), .5, .0, WIDE), "ours: " + n)]
        print(n, F.build(kind(n)).side(), flush=True)
    sheet(cells, 4, out)


def faces(out) -> None:
    cells = []
    for file, box, n, view, middle, height, wide in FACES:
        cells += [(fit(Image.open(PHOTOS / file).convert("RGB").crop(box)), "photograph " + file[:3]), (shot(n, view, middle, height, wide), "ours: " + n)]
    cells += [(shot("barred", (90, -60), .5, 0, 1.12), "ours from below: barred"), (shot("cobalt", (4, 3), .2, 0, .60), "ours head on: cobalt"),
              (shot("demasoni", (4, -20), .2, 0, .60), "ours head on, from below: demasoni"), (shot("red", (150, 10), .5, 0, 1.12), "ours from behind: red")]
    sheet(cells, 4, out)


# ------------------------------------------------------------------------------------------------- the tank through the real pane, at life size

UE = np.array([[0., 0, -1], [1, 0, 0], [0, 1, 0]])                   # the tank's frame (right, up, to the viewer) -> Unreal's (into the tank, right, up)
K = 1.36                                                             # water looks so much shallower than it is
WATER, LAMP_Y = .924, 1.12                                           # the surface; the bar lamp over it, metres above the tank's floor
STONE_IN = {"WP": 3, "VN": 3, "VC": 4, "Id": 2, "Tile": 4, "Tone": 4, "Floor": 4}
TONE, FLOOR = (1., 1., 1., 1.), (0., 1.8, 0., 0.)                      # the shader is the engine builder's (engine.md): its colour dial, and the tank's floor and the sand at the glass, cm
LIGHT, WARM = 4.4, np.array([1.0, .985, .94])
_ran = {}


def stone_skin():
    if "stone" not in _ran:
        from aquarium.tools.assets_gltf import srgb_to_linear
        from aquarium.tools.shader_run import compiled, text
        m = R.maps()
        one = lambda a: np.concatenate([a, np.ones((*a.shape[:2], 1))], 2).astype(np.float32)      # noqa: E731
        _ran["stone"] = compiled(text("cichlid_stone"), STONE_IN, {"Nrm": 3, "Rough": 1, "Spec": 1, "Ao": 1}, ["BaseTex", "ReliefTex"])
        _ran["maps"] = {k: (one(srgb_to_linear(m[f"{k}_BC"] / 255.0)), one(m[f"{k}_R"] / 255.0)) for k in ("stone", "sand")}
    return _ran["stone"], _ran["maps"]


@njit(cache=True, fastmath=True)
def _shade(P, c, r, M, lamps):
    """The share of the lamps that each place sees past the stones (ellipsoids)."""
    out = np.zeros(len(P))
    for i in range(len(P)):
        for k in range(len(lamps)):
            dx, dy, dz = lamps[k, 0] - P[i, 0], lamps[k, 1] - P[i, 1], lamps[k, 2] - P[i, 2]
            free = 1.0
            for j in range(len(c)):
                qx, qy, qz = P[i, 0] - c[j, 0], P[i, 1] - c[j, 1], P[i, 2] - c[j, 2]
                a = b = e = 0.0
                for q in range(3):
                    u = (M[j, 0, q] * qx + M[j, 1, q] * qy + M[j, 2, q] * qz) / r[j, q]
                    v = (M[j, 0, q] * dx + M[j, 1, q] * dy + M[j, 2, q] * dz) / r[j, q]
                    a += v * v
                    b += u * v
                    e += u * u
                e -= 1
                disc = b * b - a * e
                if disc > 0 and (-b + np.sqrt(disc)) / a > .02 and (e > 0 or b < 0):
                    free = 0.0
                    break
            out[i] += free / len(lamps)
    return out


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
                    q = np.sin(x * 12.9898 + y * 78.233 + n % 7) * 43758.5453
                    if solid[min(max(int(t * mh), 0), mh - 1), min(max(int(s * mw), 0), mw - 1)] < q - np.floor(q):
                        continue
                zb[y, x], ids[y, x] = z, mark
                bary[y, x, 0], bary[y, x, 1], bary[y, x, 2] = u, v, n


class View:
    """A piece of one TV's picture. window: (left, right, low, high) in metres on the glass, the tank's frame; None: all of it. px: its width in pixels."""

    def __init__(self, screen, px=1920, window=None, ss=2):
        from aquarium.service import panes as PANES
        p = PANES.panes(scale=1.0, eye_back=1.5, eye_drop=.065, strength=0.0)[screen]
        foot = p["mid"] - np.array([0, p["height"] / 2, 0])
        self.eye = p["eye"] - foot                                              # each TV's eye stands square to it: the axes are the world's own here
        x0, x1, y0, y1 = window or (-p["width"] / 2, p["width"] / 2, 0, p["height"])
        self.box, self.k, self.ss = (x0, x1, y0, y1), px * ss / (x1 - x0), ss
        self.w, self.h = px * ss, int(round((y1 - y0) * px / (x1 - x0))) * ss
        self.zb, self.ids, self.bary = np.full((self.h, self.w), 1e9), np.full((self.h, self.w), -1), np.zeros((self.h, self.w, 3))
        self.things = []

    def project(self, P):
        t = self.eye[2] / (self.eye[2] - P[:, 2] / K)
        x, y = self.eye[0] + (P[:, 0] - self.eye[0]) * t, self.eye[1] + (P[:, 1] - self.eye[1]) * t
        return np.stack([(x - self.box[0]) * self.k, (self.box[3] - y) * self.k], 1), 1 / t

    def add(self, P, faces, shade, uv=None, solid=None):
        scr, dep = self.project(P)
        F_ = np.ascontiguousarray(faces, np.int64)
        lo, hi = np.minimum.reduce([scr[F_[:, i]] for i in range(3)]), np.maximum.reduce([scr[F_[:, i]] for i in range(3)])
        F_ = F_[(hi[:, 0] > 0) & (hi[:, 1] > 0) & (lo[:, 0] < self.w) & (lo[:, 1] < self.h) & (np.minimum.reduce([P[F_[:, i], 2] for i in range(3)]) < .001)]
        _cover(scr, dep, F_, np.zeros((1, 2)) if uv is None else np.ascontiguousarray(uv, float), np.ones((2, 2), np.float32) if solid is None else solid, self.zb, self.ids, self.bary, len(self.things))
        self.things.append((F_, shade))

    def picture(self, tank) -> Image.Image:
        out = self.water(tank)
        for i, (F_, shade) in enumerate(self.things):
            y, x = np.nonzero(self.ids == i)
            if not len(y):
                continue
            b = self.bary[y, x]
            w = np.stack([b[:, 0], b[:, 1], 1 - b[:, 0] - b[:, 1]], 1)
            f = F_[b[:, 2].astype(np.int64)]
            c, P = shade(lambda a: (np.asarray(a)[f] * w[..., None]).sum(1), self)      # noqa: B023
            far = np.linalg.norm(P - self.glass(P), axis=1)
            out[y, x] = c * np.exp(-far[:, None] * np.array([.30, .10, .08])) + np.array([.030, .050, .080]) * .9 * (1 - np.exp(-far[:, None] * .8))
        pic = out.reshape(self.h // self.ss, self.ss, self.w // self.ss, self.ss, 3).mean((1, 3))
        pic = pic * (1 + pic / 9) / (1 + pic)
        return Image.fromarray((np.clip(np.where(pic <= .0031308, pic * 12.92, 1.055 * np.maximum(pic, 1e-9) ** (1 / 2.4) - .055), 0, 1) * 255).astype(np.uint8))

    def glass(self, P):
        t = (self.eye[2] / (self.eye[2] - P[:, 2] / K))[:, None]
        return self.eye + (P / (1, 1, K) - self.eye) * t

    def water(self, tank):
        """The empty tank behind: a deep blue back, two end walls that mirror it, the surface from below. Plain: the tank shell's part, not this stage's."""
        X, Y = np.meshgrid(self.box[0] + (np.arange(self.w) + .5) / self.k, self.box[3] - (np.arange(self.h) + .5) / self.k)
        d = np.stack([X - self.eye[0], Y - self.eye[1], 0 * X - self.eye[2]], -1)
        with np.errstate(divide="ignore", invalid="ignore"):
            t = {"back": 0 * X + (self.eye[2] + R.TANK["d"] / K) / self.eye[2], "end": (np.sign(d[..., 0]) * R.TANK["w"] / 2 - self.eye[0]) / d[..., 0], "top": np.where(d[..., 1] > 0, (WATER - self.eye[1]) / d[..., 1], 9)}
        first = np.minimum(np.minimum(t["back"], t["end"]), t["top"])
        p = self.eye + d * first[..., None]
        up = np.clip(p[..., 1] / WATER, 0, 1)
        c = np.array([.007, .016, .050]) * (.55 + 1.5 * up ** 2)[..., None]
        c = np.where((first == t["end"])[..., None], c * .75 + .008, c)
        wave = np.sin(p[..., 0] * 41 + 3 * np.sin(p[..., 2] * 60)) * np.sin(p[..., 2] * K * 55 + 1.3 + 2 * np.sin(p[..., 0] * 23))
        return np.where((first == t["top"])[..., None], np.array([.10, .16, .24]) * (1.2 + .9 * wave)[..., None] ** 2, c)


def lit(c, n, v, P, rough, spec, ao, sun, glow=0.0, through=0.0):
    """One bar lamp over the water and the tank's soft light, on the engine's kind of skin. P in the tank's frame; n, v too."""
    to = np.stack([np.clip(P[:, 0], -.66, .66) * .999, 0 * P[:, 0] + LAMP_Y, 0 * P[:, 0] - R.TANK["d"] / 2], 1) - P
    far = np.linalg.norm(to, axis=1)
    l = to / far[:, None]
    half = l + v
    half /= np.linalg.norm(half, axis=1, keepdims=True)
    nl, nv, nh = np.clip((n * l).sum(1), 0, 1), np.clip((n * v).sum(1), .02, 1), np.clip((n * half).sum(1), 0, 1)
    a2 = np.clip(rough, .05, 1) ** 4
    gloss = a2 / (np.pi * (nh * nh * (a2 - 1) + 1) ** 2) * (.08 * spec) / (4 * np.maximum(nl * .5 + .5, .1) * np.maximum(nv, .1)) * nl
    power = LIGHT * np.clip(.75 / far, .4, 1.6) * sun
    soft = (.13 + .60 * (n[:, 1] * .5 + .5) ** 1.5 + .12 * (.5 - .5 * n[:, 1])) * ao
    out = c * ((power * nl / np.pi)[:, None] * WARM + soft[:, None] * np.array([.86, .97, 1.08])) + (power * gloss)[:, None] * WARM + glow
    return out + through * (power * np.clip(-(n * l).sum(1), 0, 1) / np.pi)[:, None]


def set_of(screen, step):
    """The heap and the bed of a tank, and the shadows' stones, kept."""
    from aquarium.tools import scene_film

    def make():
        a, b = R.heap(screen, step), R.sand(screen)
        return {f"{n}_{k}": getattr(m, k) for n, m in (("stone", a), ("sand", b)) for k in ("points", "faces", "normals", "colours", "uv0", "uv1")}
    return scene_film.kept(f"cichlid_set_{screen}_{step}", make, R.__file__, str(R.FILE))


def lamps():
    return np.array([(x, LAMP_Y, -R.TANK["d"] / 2) for x in (-.55, -.28, 0, .28, .55)])


def furnish(view, screen, step=.0035) -> None:
    d = set_of(screen, step)
    around = R.ellipsoids(R.stones(screen))
    run, maps_ = stone_skin()
    for n, tile in (("stone", (1 / 50, .9, 1.0, 0)), ("sand", (1 / 20, .9, 0, 1))):
        def shade(at, eye, n=n, tile=tile):
            P, N_ = at(d[f"{n}_points"]), at(d[f"{n}_normals"])
            s = run(WP=P @ UE.T * 100, VN=N_ @ UE.T, VC=at(d[f"{n}_colours"]), Id=at(d[f"{n}_uv1"]), Tile=tile, Tone=TONE, Floor=FLOOR, BaseTex=maps_[n][0], ReliefTex=maps_[n][1])
            v = eye.eye - P
            v /= np.linalg.norm(v, axis=1, keepdims=True)
            nor = s["Nrm"] @ UE
            sun = _shade(P + .006 * N_, around[0], around[1] * .985, around[2], lamps())
            return lit(s["return"], nor, v, P, s["Rough"][:, 0], s["Spec"][:, 0], s["Ao"][:, 0], sun), P
        view.add(d[f"{n}_points"], d[f"{n}_faces"], shade)


def swim(view, name, metres, at, yaw, pitch=0.0, roll=0.0, state=STILL, around=None, level=0, raised=.35, shade=1.0) -> None:
    """One fish in the tank: `at` its middle (the tank's frame), yaw 0 into the tank, 90 to the viewer's right, degrees; pitch nose up."""
    fish = F.build(kind(name))
    m = fish.level[level]
    run = shaders(name, raised, shade)
    y, p, r = np.radians((yaw, pitch, roll))
    nose = np.array([np.sin(y) * np.cos(p), np.sin(p), -np.cos(y) * np.cos(p)])
    right = np.cross(nose, [0, 1.0, 0])
    right /= np.linalg.norm(right)
    up = np.cross(right, nose)
    right, up = right * np.cos(r) - up * np.sin(r), up * np.cos(r) + right * np.sin(r)
    turn = UE @ np.stack([nose, right, up], 1)                       # Unreal's axes of the fish (nose, right, back) in Unreal's world
    P, _, got = F._moved(run["move"], m, fish.numbers, turn, metres, state)
    W = (P @ F._UE.T) @ turn.T * metres @ UE + np.asarray(at)          # back to the tank's frame
    solid = fish.maps["base"][..., 3].astype(np.float32) / 255
    nor, tan, bit = (q @ F._UE.T @ turn.T for q in F._tangents(m))
    from aquarium.tools.assets_gltf import srgb_to_linear
    maps_ = {k: np.concatenate([a.astype(np.float32) / 255, np.ones((*a.shape[:2], 4 - a.shape[2]), np.float32)], 2) for k, a in fish.maps.items()}
    maps_["base"][..., :3] = srgb_to_linear(maps_["base"][..., :3])
    maps_["normal"][..., 1] = 1 - maps_["normal"][..., 1]

    def shade(at_, eye):
        un = lambda q: q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)      # noqa: E731
        Q, LP = at_(W), at_(m["points"] @ F._UE.T * 100)
        cam = UE @ eye.eye * 100
        scale = fish.numbers["Scales"][0]
        lamp = (-R.TANK["d"] / 2 * -100, 0.0, LAMP_Y * 100, 66.0)
        s = run["skin"](TBN=np.stack([un(at_(tan)), un(at_(bit)), un(at_(nor))], 1).reshape(-1, 9), Wide=.01, WP=Q @ UE.T * 100, Cam=cam, Fwd=(1.0, 0, 0), Near=0.0, UV=at_(m["uv0"]),
                         VC=at_(m["colours"][:, :3]), BaseTex=maps_["base"], NormalTex=maps_["normal"], OrmTex=maps_["orm"], UpTurn=at_(got["Turned"]), LP=LP * scale, Seed=.37,
                         Sheen=fish.numbers["Sheen"], LampA=lamp, LampB=lamp, Room=(1.4, .16, .35, 5.0), Warm=(*WARM, 1.0))
        v = un(eye.eye - Q)
        n = s["Nrm"] @ UE
        n = np.where((n * v).sum(1, keepdims=True) < -.05, -n, n)
        sun = np.ones(len(Q)) if around is None else _shade(Q, *around, lamps())
        return lit(s["return"], n, v, Q, s["Rough"][:, 0], s["Spec"][:, 0], 1.0, sun, s["Glow"], s["Sss"]), Q
    view.add(W, m["faces"], shade, m["uv0"], solid)


# a still of each tank with sixteen fish where the film's hang: near the stones, some over the open sand (the world puts the real ones)
CAST = {
    "south-screen": [("cobalt", .115, (-.05, .47, -.16), 250, -8), ("barred", .112, (.30, .36, -.30), 98, 12), ("cobalt", .100, (-.42, .63, -.30), 70, -20), ("demasoni", .068, (.16, .30, -.13), 275, -25),
                     ("demasoni", .064, (-.28, .33, -.09), 85, 8), ("junior", .060, (.44, .27, -.28), 290, -12), ("demasoni", .066, (.02, .60, -.35), 105, 25), ("lab", .092, (.22, .66, -.22), 82, 2),
                     ("lab", .088, (.50, .55, -.40), 265, 5), ("lab", .080, (.62, .72, -.45), 260, -3), ("lab", .085, (-.20, .76, -.38), 95, 0), ("red", .110, (.58, .40, -.20), 262, -6), ("pale", .078, (.36, .60, -.48), 80, 10),
                     ("pale", .066, (-.60, .76, -.42), 100, -10), ("pale", .070, (.08, .75, -.50), 280, 5), ("cobalt", .096, (.70, .25, -.40), 300, -30)],
    "north-screen": [("red", .114, (.20, .50, -.15), 262, -10), ("red", .104, (-.35, .40, -.26), 80, 15), ("barred", .110, (-.18, .62, -.34), 95, -6), ("lab", .094, (.45, .62, -.24), 272, 4), ("lab", .086, (.62, .74, -.42), 255, -4),
                     ("lab", .090, (-.55, .66, -.38), 88, 6), ("lab", .082, (-.66, .50, -.18), 78, -12), ("lab", .084, (-.05, .78, -.46), 280, 0), ("demasoni", .068, (-.12, .26, -.11), 100, -28), ("demasoni", .064, (.38, .24, -.13), 265, 10),
                     ("junior", .060, (-.30, .22, -.32), 60, 5), ("demasoni", .066, (.04, .40, -.13), 88, 20), ("cobalt", .108, (.52, .42, -.30), 100, -15), ("pale", .074, (.30, .74, -.44), 85, 8), ("pale", .066, (-.42, .74, -.50), 275, -5),
                     ("cobalt", .098, (-.70, .28, -.36), 70, 0)]}


def tv(screen, px=1280, window=None, fish=True, ss=2, step=.0035) -> Image.Image:
    v = View(screen, px, window, ss)
    furnish(v, screen, step)
    if fish:
        around = R.ellipsoids(R.stones(screen))
        for i, (n, metres, at, yaw, pitch) in enumerate(CAST[screen]):
            bend, t = np.sin(i * 2.4) * .28, (i * .37) % 1
            swim(v, n, metres, at, yaw, pitch, state=(t, .30, bend, (i * .29) % 1, .5, (.25, .15, .1), (0, 0)), around=around)
    return v.picture(R.TANK)


def stage(out, step, px, bare) -> None:
    """Both TVs, whole."""
    cells = [(tv(s, px, None, not bare, 1 if px < 900 else 2, step), t) for s, t in (("south-screen", "LEFT TV"), ("north-screen", "RIGHT TV"))]
    sheet(cells, 1 if px > 1000 else 2, out, (px, round(px * 9 / 16)))


def film(t, box, cell) -> Image.Image:
    import subprocess
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(FILM), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return fit(Image.fromarray(np.frombuffer(raw, np.uint8).reshape(720, 1280, 3)).crop(box), cell)


def keeper(out) -> None:
    """The contact picture: each animal and the stones beside their photograph, then both TVs whole."""
    cells, cell = [], (640, 400)
    for n in ("cobalt", "barred", "red", "pale", "demasoni", "lab"):
        cells += [(straight(*SIDES[n], cell=cell), "photograph " + SIDES[n][0][:3]), (shot(n, (90, 0), .5, .0, WIDE, cell, raised=1.0 if n != "barred" else .1), "ours: " + n)]
    for i in (0, 2, 5):
        file, box, n, view, middle, height, wide = FACES[i]
        cells += [(fit(Image.open(PHOTOS / file).convert("RGB").crop(box), cell), "photograph " + file[:3]), (shot(n, view, middle, height, wide, cell), "ours: " + n)]
    for t, box, screen, window in FACES_OF_STONE[:3]:
        wide = window[1] - window[0]
        cells += [(film(t, box, cell), f"the film, 0:{int(t):02d}"), (tv(screen, cell[0], (window[0], window[1], window[2], window[2] + wide * cell[1] / cell[0]), True), f"ours, {wide:.2f} m of the TV")]
    top = out.replace(".jpg", "_.png")
    sheet(cells, 4, top, cell)
    a = Image.open(top)
    both = [tv(s_, 1280) for s_ in ("south-screen", "north-screen")]
    im = Image.new("RGB", (2560, a.height * 2560 // a.width + both[0].height + 8))
    im.paste(a.resize((2560, a.height * 2560 // a.width), Image.LANCZOS), (0, 0))
    for i, b in enumerate(both):
        im.paste(b.resize((1277, b.height * 1277 // b.width), Image.LANCZOS), (i * 1283, im.height - both[0].height))
    im.save(out, quality=88)
    import os
    os.remove(top)
    print("wrote", out, im.size)


def ranks(out) -> None:
    """What the world's record changes in a fish: its fins from laid back to raised, its colour from a junior's to a senior's."""
    cells = [(shot(n, (90, 0), .5, 0, WIDE, raised=q, shade=1.0), f"{n}: fins raised {q}") for n in ("cobalt", "demasoni") for q in (0.0, .5, 1.0)]
    cells += [(shot(n, (90, 0), .5, 0, WIDE, raised=.35, shade=q), f"{n}: shade {q}") for n in ("barred", "demasoni", "red") for q in (0.0, .5, 1.0)]
    sheet(cells, 3, out)


def life(out, names=("cobalt", "barred", "red", "demasoni", "lab", "pale")) -> None:
    """Each fish as the TV shows it, pixel for pixel (3840 across 1.65 m): 7 cm behind the glass, and at the tank's far end; beside its photograph."""
    cells, cell = [], (760, 428)
    wide = cell[0] / 3840 * 1.65
    for i, n in enumerate(names):
        L = kind(n).length
        cells.append((fit(straight(*SIDES[n]), cell), "photograph " + SIDES[n][0][:3]))
        for screen, at, yaw, words in (("south-screen", (.46, .46, -.07), 264, "7 cm behind the glass"), ("south-screen", (.46, .56, -.56), 78, "56 cm behind it")):
            v = View(screen, cell[0], None, 2)
            t = v.eye[2] / (v.eye[2] - at[2] / K)
            x, y = v.eye[0] + (at[0] - v.eye[0]) * t, v.eye[1] + (at[1] - v.eye[1]) * t
            v = View(screen, cell[0], (x - wide / 2, x + wide / 2, y - wide * cell[1] / cell[0] / 2, y + wide * cell[1] / cell[0] / 2), 2)
            furnish(v, screen, .005)
            swim(v, n, L, at, yaw, -6 if yaw > 180 else 5, state=(.1 + .3 * i, .25, .10, .25, .5, (.2, .2, .1), (0, 0)))
            cells.append((v.picture(R.TANK), f"{n}, the TV's own pixels: {words}"))
    sheet(cells, 3, out, cell)


FILM = workspace() / "assets" / "cichlid" / "references" / "film" / "HKDAhA_sqyY.mp4"
FACES_OF_STONE = [(7.0, (380, 280, 1280, 720), "south-screen", (-.62, -.02, .02, .315)), (32.0, (150, 0, 1050, 440), "south-screen", (-.36, -.04, .10, .258)),
                  (19.0, (380, 280, 1280, 720), "north-screen", (-.10, .50, .02, .315)), (7.0, (0, 280, 520, 720), "north-screen", (-.80, -.35, .02, .24))]


def stones(out, step=.005) -> None:
    """Pieces of both TVs beside the film's frames: the stones' shapes and skin, the sand at their feet."""
    cells, cell = [], (960, 470)
    for t, box, screen, window in FACES_OF_STONE:
        cells.append((film(t, box, cell), f"the film, 0:{int(t):02d}"))
        wide = window[1] - window[0]
        cells.append((tv(screen, cell[0], (window[0], window[1], window[2], window[2] + wide * cell[1] / cell[0]), True, 1, step), f"ours, {wide:.2f} m of the TV"))
    sheet(cells, 2, out, cell)


# ----------------------------------------------------------------------------------------------------------------------------- the export

def flesh(k) -> dict:
    """Vectors of cichlid_fins.hlsl and cichlid_shade.hlsl for a kind: the outline of its back and belly under the fins, as cubics of s."""
    from aquarium.tools.assets_fish_shape import Body
    b = Body(k.recipe()[0])
    x = np.linspace(.20, .80, 40)
    return {n: tuple(round(float(q), 5) for q in np.polyfit(x, f(x), 3)[::-1]) for n, f in (("Back", b.top), ("Belly", b.bottom))}


def heaps(G, meshes) -> None:
    out = G.folder("cichlid")
    for screen, t in (("south-screen", "South"), ("north-screen", "North")):
        d = set_of(screen, .0035)
        for n, words in (("stone", "Heap"), ("sand", "Sand")):
            name = f"SM_Cichlid_{words}{t}"
            G.glb(out / f"{name}.glb", name, *(d[f"{n}_{k}"] for k in ("points", "faces", "normals")), [d[f"{n}_uv0"], d[f"{n}_uv1"]], d[f"{n}_colours"])
            print(name, G.check(out / f"{name}.glb"), flush=True)
            meshes[name] = {"material": n.capitalize(), "nanite": True, "uv_sets": 2}


def export(only="") -> None:
    """only "heaps": the stones' and the sand's meshes again, everything else as it was written."""
    from aquarium.tools import scene_glb as G
    if only == "heaps":
        return heaps(G, {})
    meshes, maps_, numbers = {}, {}, {}
    for mesh, looks in C.KINDS.items():
        fish = [F.build(k) for k in looks]
        row = F.write("Cichlid", mesh, fish[0], looks=dict(enumerate(fish[1:], 1)), material="FishClear")
        for v in row["numbers"]["fish"].values():
            v["vectors"] = {**v["vectors"], **flesh(looks[0]), "Washed": WASHED[mesh]}
        meshes |= row["meshes"]
        maps_ |= row["maps"]
        numbers |= row["numbers"]["fish"]
        L = looks[0].length
        print(f"SM_Cichlid_{mesh}: {[len(m['faces']) for m in fish[0].level]} triangles, {L:.3f} m; wpo_cm {fish[0].wpo_cm(1.08 * L):.0f}; side fin {fish[0].side()}", flush=True)
    out = G.folder("cichlid")
    for n, a in R.maps().items():
        kind_, sort = n.split("_")
        name = f"T_Cichlid_{kind_.capitalize()}_{sort}"
        Image.fromarray(a).save(out / f"{name}.png")
        maps_[name] = (f"{name}.png", "color" if sort == "BC" else "linear")
    heaps(G, meshes)
    import json
    spec = {"meshes": meshes, "maps": maps_, "numbers": {"fish": numbers, "stone": {"Tile": (1 / 50, .9, 1.0, 0)}, "sand": {"Tile": (1 / 20, .9, 0, 1)}}}
    (out / "shapes.json").write_text(json.dumps(spec, indent=1))
    print("wrote", out / "shapes.json")


def main() -> None:
    a = sys.argv[1:]
    if a[:1] == ["sides"] and len(a) > 1:
        return sides(a[1], a[2:])
    if a[:1] == ["faces"] and len(a) > 1:
        return faces(a[1])
    if a[:1] == ["life"] and len(a) > 1:
        return life(a[1], a[2:] or ("cobalt", "barred", "red", "demasoni", "lab", "pale"))
    if a[:1] == ["keeper"] and len(a) > 1:
        return keeper(a[1])
    if a[:1] == ["ranks"] and len(a) > 1:
        return ranks(a[1])
    if a[:1] == ["stones"] and len(a) > 1:
        return stones(a[1])
    if a[:1] == ["export"]:
        return export(*a[1:2])
    if a[:1] == ["tv"] and len(a) > 1:
        o = dict(q.lstrip("-").split("=") for q in a[2:] if "=" in q)
        return stage(a[1], float(o.get("step", .0035)), int(o.get("px", 1280)), "--bare" in a)
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
