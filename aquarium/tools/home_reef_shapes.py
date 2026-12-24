"""home-reef, Run 2, "shapes": the anemone, the clownfish and the anemone's rock as real shapes and skins, drawn on the processor beside
the film and the photographs, and written out for the engine.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes round N [hero] [anemone] [fish] [rock] [tv]
        # the pictures of a round of looking, into <workspace>/assets/home-reef/shapes/ (roundN-hero.jpg, -anemone.jpg, -fish.jpg, -tv.jpg)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes export     # the meshes and maps, into <workspace>/assets/home-reef/
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes contact N  # <workspace>/review/home-reef-shapes/shapes.jpg

hero: the film's twelve frames above ours, laid out the same: the motion's world (home_reef_motion, seed 1) at the same four moments and
spacing that its own sheet used, in the film's framing, but with the real shapes in place of the grey ones.
anemone, fish: each from the sides the glass will show, under the photograph or film frame of the same side.
tv: a piece of the real left TV at its own size (2,286 pixels a metre, as 4K has), the anemone at its place, a fish close to the glass and
one at the far end of the tank.

The drawing is aquarium/tools/scene_film.py: one lamp from above, no shadows, no light through flesh. It shows shape, size and markings,
not the look.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from aquarium.tools import home_reef_anemone as A
from aquarium.tools import home_reef_clownfish as C
from aquarium.tools import home_reef_motion as M
from aquarium.tools import home_reef_rock as K

I3 = np.eye(3)
# the left island's rocks, from the scene file through the motion's own frame: the anemone's shoulder first (the nearest rock under its disc)
_ROCKS = [(c, r) for k, c, r in M.SOLIDS if k == "rock" and c[0] < 0]
ROCKS = sorted(_ROCKS, key=lambda q: np.hypot(q[0][0] - M.AX, q[0][2] - M.AZ))
ROCK_SEEDS = (2, 5, 5, 2)
SMALL = (576, 324)                              # a round's hero frames; the last round's are (768, 432)
MOMENTS = (8.45, 38.63, 22.83, 46.03)           # the motion stage's four moments, in its world of seed 1
FRAME = .30                                     # metres across, the film's framing (the crown fills it as the film's does)
STRANDS = 170                                   # fingers of the anemone in the portraits (the motion's world has 170)


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def folder():
    from aquarium.tools.common import assets
    p = assets() / "home-reef" / "shapes"
    p.mkdir(parents=True, exist_ok=True)
    return p


def refs():
    from aquarium.tools.common import assets
    return assets() / "home-reef" / "references"


def photo(n):
    """Photograph n of the hero sheet (references/sources-hero.json), with its credit."""
    from PIL import Image
    for e in json.loads((refs() / "sources-hero.json").read_text()):
        if e["n"] == n:
            return Image.open(refs() / e["file"]).convert("RGB"), f"{e['author']} · {e['licence']}"
    raise KeyError(n)


def film_frame(row, col):
    """One of the film's twelve frames, cut from its sheet."""
    from PIL import Image
    im = Image.open(refs() / "film-sheet.jpg").convert("RGB")
    x0, y0 = 8 + col * 768, (94, 595, 1096, 1597)[row]
    return im.crop((x0, y0, x0 + 760, y0 + 427))


# ---------------------------------------------------------------------------------------------------------------- the shapes

class Kit:
    """The shapes and their skins, made once for one anemone."""

    def __init__(self, nem, like=None):
        """`like`: a kit made for another anemone, whose fish and rocks this one shares."""
        self.crown = A.Crown.of(nem)
        self.crown_skin = self.crown.skin()
        if like is not None:
            self.fish, self.fish_skin, self.rocks, self.rock_skins = like.fish, like.fish_skin, like.rocks, like.rock_skins
            return
        self.fish = C.Fish()
        self.fish_skin = self.fish.skin()
        self.rocks = rocks()
        self.rock_skins = [r.skin() for r in self.rocks]

    def fits(self, nem):
        return self.crown.n == len(nem.x) and np.allclose(self.crown.root, nem.root)

    def set(self):
        return [(s, r.points, I3) for s, r in zip(self.rock_skins, self.rocks)]

    def anemone(self, x):
        return (self.crown_skin, self.crown.points(x), I3)

    def swimmer(self, clown, i):
        """Fish i of the motion's world, as it is now."""
        line = [q[0] for q in clown.spine[i].line()]
        R = clown.swim.R[i]
        return (self.fish_skin, self.fish.posed(clown.L[i], line, clown.fin[i]) @ R.T + clown.swim.X[i], R.copy())

    def model(self, metres, at, R=I3):
        """A fish that is not moving: straight, its side fins as the photographs have them."""
        return (self.fish_skin, self.fish.rest(metres) @ np.asarray(R).T + np.asarray(at, float), np.asarray(R, float))

    def world(self, w):
        return self.set() + [self.anemone(w.nem.x)] + [self.swimmer(w.fish, i) for i in range(w.fish.f)]


def rocks():
    """The left island: the anemone's shoulder, with the socket its foot sits in, then the rocks round it."""
    hero = (np.array([M.AX, M.AY, M.AZ]), M.DISC)
    return [K.Rock(c, r, ROCK_SEEDS[n % len(ROCK_SEEDS)], sockets=[hero] if n == 0 else []) for n, (c, r) in enumerate(ROCKS)]


CACHE = Path.home() / ".cache" / "sm-aquarium-film" / "home_reef_shapes"


def world_at(t, seed=1, strands=170, keep=5.0):
    """The motion's world at second `t`, as home_reef_motion.world_at gives it, for any number of fingers. It reads that stage's kept moments
    (they were written with the motion module run as a program, hence the names lent to __main__) and keeps its own in its own folder."""
    import pickle
    import __main__
    for name in ("World", "Flow", "Anemone", "Clown", "Mind"):
        if not hasattr(__main__, name):
            setattr(__main__, name, getattr(M, name))
    CACHE.mkdir(parents=True, exist_ok=True)
    stamp = int(Path(M.__file__).stat().st_mtime)
    mine = lambda at: CACHE / f"w{seed}-{strands}-{stamp}-{at:07.1f}.pkl"
    k, w = int(t // keep), None
    while k > 0 and w is None:
        for f in [mine(k * keep)] + ([M.CACHE / f"w{seed}-{stamp}-{k * keep:07.1f}.pkl"] if strands == 170 else []):
            if f.exists():
                w = pickle.loads(f.read_bytes())
                break
        k -= 1
    w = w or M.World(seed, strands)
    while w.t < t - 1e-9:
        nxt = min((int(w.t / keep + 1e-6) + 1) * keep, t)
        w.run(nxt - w.t, note=False)
        if abs(w.t / keep - round(w.t / keep)) < 1e-6:
            mine(w.t).write_bytes(pickle.dumps(w))
    return w


def settled(strands=STRANDS, seed=1, seconds=4.0):
    """The motion's anemone alone in the tank's slow water (no gust, no fish), after it has found its set."""
    rng = np.random.default_rng(seed)
    flow = M.Flow(rng)
    nem = M.Anemone(rng, strands=strands)
    for k in range(int(seconds / M.DT)):
        nem.step(M.DT, k * M.DT, flow)
    return nem


# ---------------------------------------------------------------------------------------------------------------- the pictures

def camera(at, toward, width, back=.8, up=(0, 1, 0), aspect=16 / 9):
    """A pane `width` metres across with its middle at `at`, facing an eye `back` metres off in the direction `toward`."""
    out = _unit(toward)
    right = _unit(np.cross(up, out))
    high = np.cross(out, right)
    at, w, h = np.asarray(at, float), width, width / aspect
    return {"eye": at + out * back, "ll": at - right * w / 2 - high * h / 2, "lr": at + right * w / 2 - high * h / 2, "ul": at - right * w / 2 + high * h / 2}


def film_pane(width=FRAME):
    """The film's framing, as the motion stage's `close()` has it: a camera in the water in front of the anemone, a little above it."""
    w, h = width, width * 9 / 16
    c = np.array([M.AX + .005, M.AY + .05, M.AZ])
    return {"eye": c + [0.0, .09, .80], "ll": c + [-w / 2, -h / 2, 0], "lr": c + [w / 2, -h / 2, 0], "ul": c + [-w / 2, h / 2, 0]}


def blue(top=(.012, .050, .34), bottom=(.006, .026, .22)):
    """The film's background: the tank's blue back panel, out of focus."""
    def background(size, t, pane):
        g = np.linspace(0, 1, size[1])[:, None, None]
        img = np.ascontiguousarray(np.broadcast_to(np.array(top) * (1 - g) + np.array(bottom) * g, (size[1], size[0], 3)))
        return img, img
    return background


def white():
    """Plain white light and clear water (the brief's first test)."""
    from aquarium.tools import scene_film as F
    return F.Water(np.array([.80, .80, .80]), np.array([.008, .035, .25]), np.array([.30, .12, .08]))


def shot(things, pane, size=(768, 432), t=0.0, ss=2):
    from aquarium.tools import scene_film as F
    return F.picture(things, pane, t, blue(), white(), size, ss)


def _font(px, bold=False):
    from PIL import ImageFont
    return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf", px)


def _fit(im, size):
    """A picture scaled to fill a cell, cut at the middle."""
    from PIL import Image
    k = max(size[0] / im.width, size[1] / im.height)
    im = im.resize((max(round(im.width * k), size[0]), max(round(im.height * k), size[1])), Image.LANCZOS)
    x, y = (im.width - size[0]) // 2, (im.height - size[1]) // 2
    return im.crop((x, y, x + size[0], y + size[1]))


def beside(path, title, pairs, cell=(640, 480)):
    """A sheet of pairs: the real thing above, ours below. pairs: (what, the real picture (PIL), its credit, ours (array or PIL))."""
    from PIL import Image, ImageDraw
    gap, head, cap = 8, 40, 26
    n = len(pairs)
    img = Image.new("RGB", (n * cell[0] + (n + 1) * gap, head + 2 * (cell[1] + cap) + gap), (16, 16, 16))
    dr = ImageDraw.Draw(img)
    dr.text((gap, 8), title, fill=(240, 240, 240), font=_font(22, True))
    for k, (what, real, credit, ours) in enumerate(pairs):
        x = gap + k * (cell[0] + gap)
        img.paste(_fit(real, cell), (x, head))
        dr.text((x + 2, head + cell[1] + 3), f"{what}   ({credit})", fill=(255, 214, 150), font=_font(16))
        ours = ours if isinstance(ours, Image.Image) else Image.fromarray(ours)
        img.paste(_fit(ours, cell), (x, head + cell[1] + cap))
        dr.text((x + 2, head + 2 * cell[1] + cap + 3), "ours", fill=(230, 230, 230), font=_font(16))
    img.save(path, quality=92)
    print("wrote", path, flush=True)


def hero(path, kit=None, size=SMALL):
    """The film's sheet above ours: the motion's world at the motion stage's four moments, the film's spacing and framing, the real shapes."""
    from PIL import Image, ImageDraw
    pane = film_pane()
    order = sorted(range(4), key=lambda r: MOMENTS[r])
    shots, w = {}, None
    for r in order:
        for c, dt in enumerate(M.SPACING[r]):
            t = MOMENTS[r] + dt
            if w is None or t < w.t - 1e-6:
                w = world_at(t)
            else:
                w.run(t - w.t, note=False)
            kit = kit if kit is not None and kit.fits(w.nem) else Kit(w.nem, kit)
            shots[r, c] = shot(kit.world(w), pane, size, w.t)
            Image.fromarray(shots[r, c]).save(Path(path).with_name(f"{Path(path).stem}-{r}{c}.png"))
            print(f"  frame {r}{c} at {w.t:.2f} s", flush=True)
    if size[0] < 768:
        from PIL import Image as _I
        size = (768, 432)
        shots = {k: np.asarray(_I.fromarray(v).resize(size, _I.LANCZOS)) for k, v in shots.items()}
    gap, head, foot, top = 8, 34, 28, 44
    wide = 3 * size[0] + 4 * gap
    img = Image.new("RGB", (wide, top + 4 * (head + size[1] + foot)), (16, 16, 16))
    dr = ImageDraw.Draw(img)
    dr.text((gap, 10), f"Ours: the motion's world at the same four moments and spacing, the film's framing ({FRAME * 100:.0f} cm across), the real shapes",
            fill=(240, 240, 240), font=_font(22, True))
    for r in range(4):
        y = top + r * (head + size[1] + foot)
        dr.text((gap, y + 4), M.TITLES[r], fill=(255, 214, 150), font=_font(22, True))
        for c in range(3):
            x = gap + c * (size[0] + gap)
            img.paste(Image.fromarray(shots[r, c]), (x, y + head))
            dr.text((x + 4, y + head + size[1] + 3), f"{MOMENTS[r] + M.SPACING[r][c]:.2f} s", fill=(230, 230, 230), font=_font(18))
    a = Image.open(refs() / "film-sheet.jpg").convert("RGB")
    a = a.resize((wide, round(a.height * wide / a.width)), Image.LANCZOS)
    both = Image.new("RGB", (wide, a.height + img.height), (16, 16, 16))
    both.paste(a, (0, 0))
    both.paste(img, (0, a.height))
    both.save(path, quality=90)
    print("wrote", path, flush=True)
    return kit


def anemone_sheet(path, kit=None, strands=STRANDS):
    nem = settled(strands)
    kit = kit if kit is not None and kit.fits(nem) else Kit(nem, kit)
    things = kit.set() + [kit.anemone(nem.x)]
    c = np.array([M.AX, M.AY + .05, M.AZ])
    cell = (640, 480)
    views = [
        ("the film's own frame, the crown at rest", film_frame(3, 2), "the film, 55:22", shot(things, film_pane(), (854, 480))),
        ("fingers close: the swelling and the tip", film_frame(3, 1).crop((110, 190, 430, 430)), "the film, 55:21, enlarged",
         shot(things, camera(c + [-.085, -.015, .05], (-.25, .12, 1), .12, aspect=4 / 3), cell)),
        ("finger form, close", photo(3)[0], photo(3)[1], shot(things, camera(c + [.07, .02, .04], (.3, .15, 1), .14, aspect=4 / 3), cell)),
        ("the whole crown from above", photo(7)[0], photo(7)[1], shot(things, camera(c, (0, 1, .001), .34, up=(0, 0, -1), aspect=4 / 3), cell)),
        ("on its rock, from the side and above", photo(1)[0], photo(1)[1], shot(things, camera(c + [0, -.02, 0], (.35, .45, 1), .40, aspect=4 / 3), cell)),
    ]
    beside(path, "home-reef: the anemone beside the film and the photographs", views, cell)
    return kit


FISH_VIEWS = [   # what, the photograph, the way to the eye in the fish's own frame (nose -Z, back +Y, its right +X), the picture's up, metres across
    ("side", 9, (-1, .05, -.12), (0, 1, 0), .11),
    ("three-quarter front", 10, (-.62, .08, -.78), (0, 1, 0), .10),
    ("head on, from below", 11, (.12, -.42, -.9), (0, 1, 0), .09),
    ("face", 12, (.42, .05, -.9), (0, 1, 0), .075),
    ("from above", 13, (0, 1, .001), (0, 0, -1), .11),
    ("from behind", 14, (.35, .15, .92), (0, 1, 0), .10),
]


def fish_sheet(path, kit, metres=.08):
    at = np.array([0.0, 1.0, 0.0])                                         # well away from everything else
    things = [kit.model(metres, at)]
    cell = (560, 420)
    pairs = [(what, photo(n)[0], photo(n)[1], shot(things, camera(at, toward, across, .6, up, 4 / 3), cell)) for what, n, toward, up, across in FISH_VIEWS]
    pairs.append(("the belly, from below", photo(11)[0], photo(11)[1], shot(things, camera(at, (0, -1, .001), .11, .6, (0, 0, -1), 4 / 3), cell)))
    beside(path, f"home-reef: the clownfish ({metres * 100:.0f} cm) beside the photographs", pairs, cell)


def eye():
    """The view's eye, if the scene file gives one (eye_back, eye_drop); otherwise the room's own, as aquarium/service/panes.py has it."""
    from aquarium.tools import home_reef_sketch as SK
    sc = json.loads(SK.SCENE.read_text())
    return {k: float(sc[k]) for k in ("eye_back", "eye_drop") if k in sc}


def tv_piece(middle=(-.13, -.07), width=.56, size=(1280, 720)):
    """A piece of the real left TV at its own size: (pane, place). `middle`: metres from the TV's middle. `place` puts the tank's own
    coordinates (home_reef_motion's) behind that TV as the layout has it, the water drawn 1/1.36 as deep."""
    from aquarium.service import panes
    from aquarium.tools import home_reef_sketch as SK
    p = panes.panes(scale=1.0, **eye())[SK.TVS[0]]
    right, up = _unit(p["lr"] - p["ll"]), _unit(p["ul"] - p["ll"])
    out = np.cross(right, up)
    out = out if (p["eye"] - p["mid"]) @ out > 0 else -out
    base = -p["height"] / 2 + M.TANK["foot"]
    place = lambda P: p["mid"] + (P[:, :1] + M.TANK["x"]) * right + (P[:, 1:2] + base) * up + P[:, 2:] / SK.SQUASH * out
    c = p["mid"] + middle[0] * right + middle[1] * up
    w, h = width, width * size[1] / size[0]
    pane = {"eye": p["eye"], "ll": c - right * w / 2 - up * h / 2, "lr": c + right * w / 2 - up * h / 2, "ul": c - right * w / 2 + up * h / 2}
    return pane, place


def tv_sheet(path, kit):
    """Through the real pane at life size: the anemone and its two fish at their place, one fish 5 cm behind the glass, one at the far end."""
    from PIL import Image, ImageDraw
    pane, place = tv_piece()
    w = world_at(MOMENTS[0] + .5)
    kit = kit if kit.fits(w.nem) else Kit(w.nem, kit)
    side = np.array([[0, 0, 1.0], [0, 1, 0], [-1.0, 0, 0]])               # nose to the viewer's left, its flank to the glass
    things = kit.world(w) + [kit.model(.08, (-.02, .44, -.05), side), kit.model(.08, (-.40, .52, -.55), side)]
    pic = shot([(s, place(P), R) for s, P, R in things], pane, (1280, 720), w.t)
    img = Image.fromarray(pic)
    dr = ImageDraw.Draw(img)
    dr.text((10, 8), "A piece of the left TV at its own size (56 cm of its 165 cm, 2,286 pixels a metre). Right: a fish 5 cm behind the glass. "
                     "Left: one at the far end, 55 cm back.", fill=(240, 240, 240), font=_font(16))
    img.save(path, quality=93)
    print("wrote", path, flush=True)


def set_photo(n):
    """Photograph n of the set sheet (references/sources-set.json), with its credit."""
    from PIL import Image
    for e in json.loads((refs() / "sources-set.json").read_text()):
        if e["n"] == n:
            return Image.open(refs() / e["file"]).convert("RGB"), f"{e['author']} · {e['licence']}"
    raise KeyError(n)


def rock_sheet(path, kit):
    c = np.array([M.AX, .24, M.AZ])
    cell = (640, 480)
    things = kit.set()
    pairs = [
        ("the film's rock, enlarged", film_frame(2, 1).crop((470, 110, 760, 330)), "the film, 45:01", shot(things, camera(c + [.10, .0, .08], (.25, .2, 1), .20, aspect=4 / 3), cell)),
        ("the film's rock under the crown", film_frame(3, 2).crop((330, 300, 760, 427)).resize((860, 254)), "the film, 55:22", shot(things, camera(c + [-.04, .02, .05], (0, .1, 1), .34, aspect=4 / 3), cell)),
        ("live rock in a home tank", set_photo(2)[0], set_photo(2)[1], shot(things, camera(c + [-.14, -.04, -.1], (0, .12, 1), .70, aspect=4 / 3), cell)),
    ]
    beside(path, "home-reef: the anemone's rock beside the film and the photographs", pairs, cell)


# ---------------------------------------------------------------------------------------------------------------- for the engine

def _outward(P, F):
    """Faces wound so that the solid's inside is inside (a closed or nearly closed mesh)."""
    c = P.mean(0)
    vol = np.einsum("ij,ij->", P[F[:, 0]] - c, np.cross(P[F[:, 1]] - c, P[F[:, 2]] - c))
    return F if vol > 0 else F[:, ::-1]


def export(px=2048):
    """The meshes and their maps into <workspace>/assets/home-reef/, and home-reef-shapes.json: what each is and what the motion needs of it."""
    from PIL import Image
    from aquarium.tools import scene_glb as G
    from aquarium.tools.assets_gltf import linear_to_srgb
    out = G.folder("home-reef")
    png = lambda a, name: Image.fromarray(a).save(out / name)
    srgb = lambda a: np.rint(linear_to_srgb(a) * 255).astype(np.uint8)
    done = {}

    def report(path, **extra):
        c = G.check(path)
        size = np.round(np.array(c["max"]) - np.array(c["min"]), 3).tolist()
        done[path.name] = {"points": c["points"], "triangles": c["faces"], "size_m": size, "winding_agrees": c["winding_agrees"],
                           "ok": bool(c["finite"] and c["flat_faces"] == 0 and c["winding_agrees"] > .99), **extra}
        print(path.name, done[path.name]["points"], done[path.name]["triangles"], size, c["winding_agrees"], c["flat_faces"], flush=True)

    # ---- the anemone, at rest in the tank's slow water, about its disc's middle
    nem = settled(STRANDS)
    crown = A.Crown.of(nem)
    P = crown.points(nem.x) - crown.centre
    n, per = len(P), A.PER
    F = crown.faces.copy()
    tubes = F.max(1) < crown.n * per
    one = F[tubes][:len(F[tubes]) // crown.n]                                 # the first finger tells which way all of them are wound
    if not np.array_equal(_outward(P[:per], one), one):
        F[tubes] = F[tubes][:, ::-1]
    F[~tubes] = _outward(P, F[~tubes])
    swell = np.concatenate([np.repeat(crown.swell, per), np.zeros(n - crown.n * per)])
    col = np.stack([np.clip(crown.radius / .012, 0, 1), crown.turn, swell, crown.part / 2], 1)
    G.glb(out / "SM_HomeReefAnemone.glb", "SM_HomeReefAnemone", P, F, G.smooth(P, F), [crown.uv, np.stack([crown.finger, crown.along], 1)], col)
    report(out / "SM_HomeReefAnemone.glb", fingers=crown.n, vertices_a_finger=per, map="T_HomeReefAnemone_BC.png",
           origin="the middle of the disc; y up; the scene file's `anemones[].at` puts it in its tank",
           vertex_data={"UV0": "its place on the map", "UV1": "x: which finger (0..fingers-1, -1 the column, disc and mouth, which never move); y: how far along it, 0 root .. 1 tip",
                        "colour": "r: its distance from the finger's middle line over 12 mm; g: how far round the finger, 0..1; b: that finger's swelling, 0..1; a: 0 column, 0.5 finger, 1 disc"},
           moves="each finger is laid along the nine points the world gives for it (World.fingers()): a smooth line through them (Catmull-Rom, the ends "
                 "carried straight on), its ring at `along` turned round that line by `g` and pushed out by `r`, the side vector carried along the finger "
                 "without twisting from the finger's own `side` (home-reef-anemone-fingers.json). home_reef_anemone.Crown.points() is exactly this")
    png(srgb(A.maps(px // 2)), "T_HomeReefAnemone_BC.png")
    (out / "home-reef-anemone-fingers.json").write_text(json.dumps({
        "what": "one row a finger, in the order of the mesh (UV1.x): where the motion's nine points go, and what the mesh was built with",
        "disc_radius": crown.disc, "points_a_finger": A.N, "rings_at": A.RING_S.round(5).tolist(), "sides": A.SIDES, "root_sunk": A.SINK,
        "root": (crown.root - crown.centre).round(5).tolist(), "side": crown.side.round(5).tolist(), "length": crown.len.round(5).tolist(),
        "radius": crown.rad.round(5).tolist(), "swell": crown.swell.round(3).tolist(), "shift": crown.shift.round(3).tolist(), "kind": crown.kind.tolist(),
        "rest_points": (nem.x - crown.centre).round(5).tolist()}))

    # ---- the clownfish: one length long (the reef's way: an instance is scaled to its size)
    fish = C.Fish(px)
    G.glb(out / "SM_HomeReefClownfish.glb", "SM_HomeReefClownfish", fish.verts, fish.faces, fish.normals,
          [fish.uv, np.stack([fish.s, fish.part], 1), np.stack([fish.fan, fish.reach], 1), np.stack([fish.side, fish.face * fish.thick], 1)],
          np.concatenate([fish.mask, np.ones((len(fish.verts), 1))], 1))
    hinges = {}
    for name, side in (("left", -1.0), ("right", 1.0)):
        m = fish.pect & (fish.side == side)
        root = fish.verts[m & (fish.reach < 1e-4)]
        top, low = root[root[:, 1].argmax()], root[root[:, 1].argmin()]
        tip = fish.verts[m][fish.reach[m].argmax()]
        hinges[name] = {"root": ((top + low) / 2).round(5).tolist(), "axis": ((top - low) / np.linalg.norm(top - low)).round(5).tolist(),
                        "rest_points_to": ((tip - (top + low) / 2) / np.linalg.norm(tip - (top + low) / 2)).round(5).tolist()}
    report(out / "SM_HomeReefClownfish.glb", parts={name: int((fish.part == k).sum()) for k, name in enumerate(C.PARTS)}, texels_a_length=float(fish.density),
           maps=["T_HomeReefClownfish_BC.png", "T_HomeReefClownfish_N.png", "T_HomeReefClownfish_ORM.png"],
           origin="one length long: nose -Z, back +Y, the fish's right +X, z = s - 0.5 with s from the snout; an instance is scaled to its length",
           vertex_data={"UV0": "its place on the maps", "UV1": "x: s, its place along the spine from the snout, 0..1; y: its part: " + ", ".join(f"{k} {v}" for k, v in enumerate(C.PARTS)),
                        "UV2": "a side fin's point: x: its ray, 0 the upper .. 1 the lower; y: how far out along the ray, lengths",
                        "UV3": "x: -1 the fish's left, +1 its right; y: which face of a fin's sheet, times its half thickness (lengths)",
                        "colour": "the reef's: r: how far out a side fin; g: how free a fin's membrane is (0 at its root); b: 1 on the eye"},
           side_fin_hinges=hinges, side_fin_fan_half_angle=C.SPREAD, side_fin_root_height=C.BASE,
           moves="body, eye, back, anal, tail and belly fins lie along the spine's middle line by s (the reef's bend in the shader, or a bone chain). Each side "
                 "fin (part 5) is a fan hinged on the flank: the world gives its root, the way it points and its chord each tick, and a vertex is at "
                 "root + chord * (0.5 - ray) * root_height + (cos(a) * points + sin(a) * chord) * out, a = fan_half_angle * (1 - 2 * ray). "
                 "home_reef_clownfish.Fish.posed() is exactly this")
    for name, a in (("BC", fish.base_srgb), ("N", fish.normal), ("ORM", fish.orm)):
        png(a, f"T_HomeReefClownfish_{name}.png")

    # ---- the left island's rocks, in the scene file's frame (the tank shell's: from the inside of the front glass, on the inside floor)
    g = float(json.loads(SKSCENE().read_text())["tanks"][0]["glass"])
    painted = set()
    for name, r in zip("ABCD", rocks()):
        Pr = r.points - [0, g, -g]
        Fr = _outward(Pr, r.faces)
        G.glb(out / f"SM_HomeReefRock{name}.glb", f"SM_HomeReefRock{name}", Pr, Fr, G.smooth(Pr, Fr), [r.uv], np.ones((len(Pr), 4)))
        report(out / f"SM_HomeReefRock{name}.glb", maps=[f"T_HomeReefRock{r.seed}_BC.png", f"T_HomeReefRock{r.seed}_H.png"],
               origin="the anemone tank's own frame, as the scene file has it: nothing moves", height_map_m=float((r.height.max() - r.height.min()) * r.radii.mean()),
               is_the_anemones=bool(name == "A"))
        if r.seed not in painted:
            painted.add(r.seed)
            png(srgb(r.colour), f"T_HomeReefRock{r.seed}_BC.png")
            png(np.rint((r.height - r.height.min()) / (r.height.max() - r.height.min()) * 255).astype(np.uint8), f"T_HomeReefRock{r.seed}_H.png")
    (out / "home-reef-shapes.json").write_text(json.dumps(done, indent=1))
    print("wrote", out / "home-reef-shapes.json")


def SKSCENE():
    from aquarium.tools import home_reef_sketch as SK
    return SK.SCENE


def contact(n):
    """The keeper's picture: the latest round's sheets, one under the other, 2,560 pixels wide."""
    from PIL import Image
    from aquarium.tools.common import workspace
    parts = [Image.open(folder() / f"round{n}-{k}.jpg").convert("RGB") for k in ("anemone", "fish", "rock", "tv") if (folder() / f"round{n}-{k}.jpg").exists()]
    parts = [im.resize((2560, round(im.height * 2560 / im.width)), Image.LANCZOS) for im in parts]
    img = Image.new("RGB", (2560, sum(im.height for im in parts)), (16, 16, 16))
    y = 0
    for im in parts:
        img.paste(im, (0, y))
        y += im.height
    out = workspace() / "review" / "home-reef-shapes"
    out.mkdir(parents=True, exist_ok=True)
    img.save(out / "shapes.jpg", quality=90)
    print("wrote", out / "shapes.jpg")


def round_(n, which):
    import time
    out, t0 = folder(), time.time()
    kit = Kit(settled())
    for name, make in (("fish", lambda: fish_sheet(out / f"round{n}-fish.jpg", kit)), ("rock", lambda: rock_sheet(out / f"round{n}-rock.jpg", kit)),
                       ("anemone", lambda: anemone_sheet(out / f"round{n}-anemone.jpg", kit)), ("tv", lambda: tv_sheet(out / f"round{n}-tv.jpg", kit)),
                       ("hero", lambda: hero(out / f"round{n}-hero.jpg", kit, (768, 432) if "full" in which else SMALL))):     # the cheap ones first
        if name in which:
            make()
            print(f"  {name}: done at {time.time() - t0:.0f} s", flush=True)


def main():
    a = sys.argv[1:]
    if a and a[0] == "round":
        round_(int(a[1]), a[2:] or ["hero", "anemone", "fish", "rock", "tv"])
    elif a and a[0] == "export":
        export()
    elif a and a[0] == "contact":
        contact(int(a[1]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
