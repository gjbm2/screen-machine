"""home-reef, Run 2, "shapes": the anemone, the clownfish and the anemone's rock as real shapes and skins, drawn on the processor beside
the film and the photographs, and written out for the engine.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes round N [hero] [anemone] [fish] [rock] [tv]
        # the pictures of a round of looking, into <workspace>/assets/home-reef/shapes/ (roundN-hero.jpg, -anemone.jpg, -fish.jpg, -tv.jpg)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes export     # the meshes and maps, into <workspace>/assets/home-reef/
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes contact N  # <workspace>/review/home-reef-shapes/shapes.jpg
    SCENE_FILM_SS=1 aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes film OUT.mp4 START SECONDS [close] [fps=15]
        # both TVs side by side at 640 x 360 each, the world in its real shapes and skins (together, 25 Dec): a film to judge movement by

hero: the film's twelve frames above ours, laid out the same: the world stage's world (aquarium/service/world/home_reef.py, seed 1) at the
film's four moments as that world has them, in the film's framing, with the real shapes in place of the grey ones.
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

from aquarium.service.world import home_reef_crown as HC
from aquarium.service.world import tank_shell as TS
from aquarium.tools import home_reef_anemone as A
from aquarium.tools import home_reef_fish as FI
from aquarium.tools import home_reef_rock as K

I3 = np.eye(3)
SCENE = json.loads((Path(__file__).resolve().parents[1] / "scene" / "home-reef.json").read_text())
TANK = SCENE["tanks"][0]                        # the anemone tank. Everything here is in its frame: from the middle of the bottom edge of the TV's picture
ANEMONES = TANK["anemones"]                     # each one's place, disc, tilt, fingers and the seed of its crown (home_reef_crown): the hero first
HERO = np.array(ANEMONES[0]["at"], float)
# the left island's rocks: the hero's shoulder first
ROCKS = sorted([(np.array(q["at"], float), np.array(q["r"], float)) for q in TANK["solids"] if q["kind"] == "rock" and q["at"][0] < 0],
               key=lambda q: np.hypot(q[0][0] - HERO[0], q[0][2] - HERO[2]))
RIGHT = [(np.array(q["at"], float), np.array(q["r"], float)) for q in TANK["solids"] if q["kind"] == "rock" and q["at"][0] >= 0]      # the rest of the tank's
SMALL = (576, 324)                              # a round's hero frames; the last round's are (768, 432)
FRAME = .24                                     # metres across, the film's framing (the crown fills it as the film's does)
SPACING = ((0, .5, 1.0), (0, .5, 1.0), (0, .66, 2.64), (0, .75, 1.75))          # the film's twelve frames, seconds
TITLES = ("1  It ploughs in and turns in its own length", "2  The tentacles close over it", "3  A gust throws the whole crown over, and it stands up again",
          "4  It lies in the hollow with tentacles across its back")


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
    """The shapes and their skins, made once."""

    def __init__(self):
        self.crowns = [crown(row) for row in range(len(ANEMONES))]
        self.crown_skins = [c.skin() for c in self.crowns]
        self.fish = FI.fish("clown")
        self.fish_skin = self.fish.skin()
        self.rocks = rocks()
        self.rock_skins = [r.skin() for r in self.rocks]

    def set(self):
        return [(s, r.points, I3) for s, r in zip(self.rock_skins, self.rocks)]

    def anemones(self, m):
        """Both anemones at a moment of `moments()`."""
        return [(s, c.points(m[f"fingers{k}"]), I3) for k, (s, c) in enumerate(zip(self.crown_skins, self.crowns))]

    def clowns(self, m):
        out = []
        for i, (L, X, R) in enumerate(zip(m["length"], m["X"], m["R"])):
            out.append((self.fish_skin, self.fish.posed(L, **{q[1:]: v[i] for q, v in m.items() if q[0] == "_"}) @ R.T + X, R.copy()))
        return out

    def model(self, metres, at, R=I3):
        """A fish that is not moving: straight, its side fins as the photographs have them."""
        return (self.fish_skin, self.fish.level[0]["points"] * metres @ np.asarray(R).T + np.asarray(at, float), np.asarray(R, float))

    def world(self, m):
        return self.set() + self.anemones(m) + self.clowns(m)


def plan(row):
    """An anemone's crown as the world lays it out (the same seed, so finger n is the same finger), and each finger's two side directions."""
    a = ANEMONES[row]
    c = HC.crown(np.random.default_rng(int(a["crown_seed"])), int(a["fingers"]), a["disc"], a["tilt"])
    e1 = np.cross(c["rest"], [0.0, 1.0, .3])
    e1 /= np.maximum(np.linalg.norm(e1, axis=1, keepdims=True), 1e-12)
    return c, np.stack([e1, np.cross(c["rest"], e1)], 1)


def crown(row):
    a, (c, side) = ANEMONES[row], plan(row)
    at = np.array(a["at"], float)
    return A.Crown(at + c["root"], side, c["len"], c["rad"], at, a["disc"], int(a["crown_seed"]), c["rho"], c["Q"])


def rocks():
    """The left island: each anemone's shoulder with the socket its foot sits in, and the rocks round them."""
    feet = [(np.array(a["at"], float), a["disc"], HC.frame(a["tilt"])) for a in ANEMONES]
    on = [min(range(len(ROCKS)), key=lambda n: np.linalg.norm((at - Q[:, 1] * disc - ROCKS[n][0]) / ROCKS[n][1])) for at, disc, Q in feet]      # which rock each stands on
    return [K.Rock(c, r, 2 + n, sockets=[f for f, m in zip(feet, on) if m == n], step=.0025 if n in on else .0045) for n, (c, r) in enumerate(ROCKS)]


CACHE = Path.home() / ".cache" / "sm-aquarium-film" / "home_reef_shapes"


def other_rocks():
    """The rocks of the tank's right half, the near ones finer."""
    return [K.Rock(c, r, 20 + n, step=.003 if c[2] > -.3 else .0045) for n, (c, r) in enumerate(RIGHT)]


def ledges(stones):
    """Where the scene file's `stations` (a rock, a way out from its middle) really meet the finished stone, and which way that stone faces."""
    out = []
    for q in TANK.get("stations", []):
        rock = TANK["solids"][q["rock"]]
        r = next(r for r in stones if np.allclose(r.centre, rock["at"]))
        way = _unit(np.array(q["way"], float) * r.radii)
        rel = r.points - r.centre
        far = rel @ way
        off = np.linalg.norm(rel - far[:, None] * way, axis=1)
        near = np.flatnonzero((far > 0) & (off < .006))
        k = near[far[near].argmax()]
        flat = np.linalg.norm(r.points - r.points[k], axis=1) < .015
        out.append({**q, "at": r.points[k].round(4).tolist(), "faces": _unit(r.normals[flat].mean(0)).round(3).tolist()})
    return out


def moments(seconds=60, seed=1):
    """Thirteen moments of the world stage's world: "rest" (quiet water, the crown at its set) and "00" .. "32", the film's four moments as that
    world has them, three frames each. Each is a dict of arrays in the tank's frame. Kept in a file, since that world is dear to step and
    still being worked on: made again only when the layout or the crown changes."""
    import hashlib
    from collections import defaultdict
    from aquarium.tools import home_reef_film as HF
    key = hashlib.sha1((Path(HC.__file__).read_text() + json.dumps(ANEMONES)).encode()).hexdigest()[:10]
    f = CACHE / f"moments{seed}-{key}.npz"
    CACHE.mkdir(parents=True, exist_ok=True)
    if not f.exists():
        best = HF.find(seconds, seed, quiet=True)
        at = [best["plough"][0][0] if best["plough"] else 12.0, best["closed"][0][0], best["gusts begin"][0] + .3, best["lying"][0][0]]
        out = {}

        def note(name, w):
            o = w.origin[0]
            out[f"{name}/t"] = np.array(w.t)
            for k, (lo, hi) in enumerate(w.nem_strands):
                out[f"{name}/fingers{k}"] = w.nx[lo:hi] - o
            who = w.cast.slots("clown")
            out[f"{name}/length"], out[f"{name}/X"], out[f"{name}/R"] = w.b.L[who].copy(), w.b.X[who] - o, w.b.R[who].copy()
            out.update({f"{name}/_{q}": np.array(v, float) for q, v in w.b.state(who).items()})
        note("rest", HF.world_at(9.0, seed))
        for r, t0 in enumerate(at):
            w = HF.world_at(t0, seed)
            for c, dt in enumerate(SPACING[r]):
                while w.tick < round((t0 + dt) * 60):
                    w.step()
                note(f"{r}{c}", w)
        np.savez(f, **out)
    out = defaultdict(dict)
    with np.load(f) as z:
        for k in z.files:
            a, b = k.split("/")
            out[a][b] = z[k]
    return out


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
    c = HERO + [.005, .026, .02]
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


def shot(things, pane, size=(768, 432), t=0.0, ss=None):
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


def hero(path, kit, size=SMALL):
    """The film's sheet above ours: the film's four moments as the world has them, the film's spacing and framing, the real shapes."""
    from PIL import Image, ImageDraw
    pane, M, shots = film_pane(), moments(), {}
    for r in range(4):
        for c in range(3):
            m = M[f"{r}{c}"]
            shots[r, c] = shot(kit.world(m), pane, size, float(m["t"]))
            Image.fromarray(shots[r, c]).save(Path(path).with_name(f"{Path(path).stem}-{r}{c}.png"))
    if size[0] < 768:
        from PIL import Image as _I
        size = (768, 432)
        shots = {k: np.asarray(_I.fromarray(v).resize(size, _I.LANCZOS)) for k, v in shots.items()}
    gap, head, foot, top = 8, 34, 28, 44
    wide = 3 * size[0] + 4 * gap
    img = Image.new("RGB", (wide, top + 4 * (head + size[1] + foot)), (16, 16, 16))
    dr = ImageDraw.Draw(img)
    dr.text((gap, 10), f"Ours: the world at the same four moments and spacing, the film's framing ({FRAME * 100:.0f} cm across), the real shapes",
            fill=(240, 240, 240), font=_font(22, True))
    for r in range(4):
        y = top + r * (head + size[1] + foot)
        dr.text((gap, y + 4), TITLES[r], fill=(255, 214, 150), font=_font(22, True))
        for c in range(3):
            x = gap + c * (size[0] + gap)
            img.paste(Image.fromarray(shots[r, c]), (x, y + head))
            dr.text((x + 4, y + head + size[1] + 3), f"{float(M[f'{r}{c}']['t']):.2f} s", fill=(230, 230, 230), font=_font(18))
    a = Image.open(refs() / "film-sheet.jpg").convert("RGB")
    a = a.resize((wide, round(a.height * wide / a.width)), Image.LANCZOS)
    both = Image.new("RGB", (wide, a.height + img.height), (16, 16, 16))
    both.paste(a, (0, 0))
    both.paste(img, (0, a.height))
    both.save(path, quality=90)
    print("wrote", path, flush=True)


def anemone_sheet(path, kit):
    things = kit.set() + kit.anemones(moments()["rest"])
    c = HERO + [0, .05, 0]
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


def tv_piece(middle=None, width=.56, size=(1280, 720), screen="south-screen"):
    """A piece of the real left TV at its own size: (pane, place). `middle`: metres from the TV's middle (where the anemone shows, if not
    given). `place` puts the tank's own coordinates behind that TV as the scene file has them (its origin is the middle of the bottom edge of
    the TV's picture: the TV is the tank's front glass), the water drawn 1/1.36 as deep. The eye is the scene file's."""
    from aquarium.service import panes
    sc = SCENE
    p = panes.panes(scale=1.0, eye_back=sc["eye_back"], eye_drop=sc["eye_drop"], strength=sc["eye_strength"])[screen]
    right, up = _unit(p["lr"] - p["ll"]), _unit(p["ul"] - p["ll"])
    out = np.cross(right, up)
    out = out if (p["eye"] - p["mid"]) @ out > 0 else -out
    place = lambda P: p["mid"] + P[:, :1] * right + (P[:, 1:2] - p["height"] / 2) * up + P[:, 2:] / TS.K * out
    if middle is None:                                                     # where the sight line to the crown's middle meets the glass
        at = place((HERO + [0, .03, 0])[None])[0]
        d = at - p["eye"]
        at = p["eye"] + d * ((p["mid"] - p["eye"]) @ out / (d @ out)) - p["mid"]
        middle = (at @ right, at @ up)
    c = p["mid"] + middle[0] * right + middle[1] * up
    w, h = width, width * size[1] / size[0]
    pane = {"eye": p["eye"], "ll": c - right * w / 2 - up * h / 2, "lr": c + right * w / 2 - up * h / 2, "ul": c - right * w / 2 + up * h / 2}
    return pane, place


def tv_sheet(path, kit):
    """Through the real pane at life size: the anemone and its two fish at their place, one fish 5 cm behind the glass, one at the far end."""
    from PIL import Image, ImageDraw
    pane, place = tv_piece()
    m = moments()["30"]
    side = np.array([[0, 0, 1.0], [0, 1, 0], [-1.0, 0, 0]])               # nose to the viewer's left, its flank to the glass
    things = kit.world(m) + [kit.model(.08, HERO * [1, 1, 0] + [.19, .10, -.05], side), kit.model(.08, HERO * [1, 1, 0] + [-.20, .14, -.55], side)]
    pic = shot([(s, place(P), R) for s, P, R in things], pane, (1280, 720), float(m["t"]))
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
    c = HERO * [1, 0, 1] + [0, .24, 0]
    cell = (640, 480)
    things = kit.set()
    pairs = [
        ("the film's rock, enlarged", film_frame(2, 1).crop((470, 110, 760, 330)), "the film, 45:01", shot(things, camera(c + [.10, .0, .08], (.25, .2, 1), .20, aspect=4 / 3), cell)),
        ("the film's rock under the crown", film_frame(3, 2).crop((330, 300, 760, 427)).resize((860, 254)), "the film, 55:22", shot(things, camera(c + [-.04, .02, .05], (0, .1, 1), .34, aspect=4 / 3), cell)),
        ("live rock in a home tank", set_photo(2)[0], set_photo(2)[1], shot(things, camera(c + [-.14, -.04, -.1], (0, .12, 1), .70, aspect=4 / 3), cell)),
    ]
    beside(path, "home-reef: the anemone's rock beside the film and the photographs", pairs, cell)


# ---- the four that came later (24 Dec, evening): each beside photographs of the same side, from references/<animal>/

ANIMALS = {     # what is seen, the photograph's number, the part of it (left, top, right, bottom), the eye: degrees round (90 its left side, 0 from in front), degrees up, its roll, metres across
    "tang": [("side", 10, (.30, .15, .95, .70), 90, 0, -17, None), ("the fins up", 8, (.2, .1, .72, .8), 90, 5, -42, None), ("from in front", 22, (.30, .15, .85, .75), 28, 8, 8, None), ("nose down, feeding", 2, (.25, .15, .82, .90), -90, 10, 48, None)],
    "mandarin": [("side", 2, (.25, .20, .90, .70), 90, 8, 0, None), ("side", 15, (.10, .15, .85, .85), -90, 6, 18, None), ("face", 11, (.40, .2, 1, 1), -48, 24, 0, .034), ("from in front", 3, (.15, .15, .95, .95), 32, 12, 0, None)],
    "shrimp": [("from above", 15, None, 178, 78, 0, .105), ("side", 19, None, -80, 8, 0, .085), ("on its legs", 2, None, -62, 12, 0, .115), ("face", 16, (.2, .2, .85, .9), 178, 62, 0, .050)],
    "seahorse": [("side, holding on", 18, (.30, .02, .68, 1), 90, 0, 0, .15), ("side, hanging", 13, None, 90, 0, 0, .19), ("head", 12, (.2, 0, .85, 1), 72, 0, 0, .062), ("three-quarter", 19, None, -130, 0, 0, .135)]}


def animal_photo(kind, n, box):
    from PIL import Image
    d = refs() / kind
    im = Image.open(d / f"{n:03d}.jpg").convert("RGB")
    row = next(r for r in json.loads((d / "rows.json").read_text()) if int(r.get("n", r.get("number", -1))) == n)
    credit = " \u00b7 ".join(str(row.get(k, "")) for k in ("credit", "licence") if row.get(k))
    import re
    credit = re.sub(r"<[^>]+>", "", credit)[:38]
    return (im.crop(tuple(int(b * im.size[j % 2]) for j, b in enumerate(box))) if box else im), credit


def _turned(az, el, roll=0.0):
    """The way to the eye in the animal's own frame (nose -Z, back +Y, its right +X), and the picture's up."""
    a, e = np.radians(az), np.radians(el)
    out = np.array([-np.sin(a) * np.cos(e), np.sin(e), -np.cos(a) * np.cos(e)])
    up = np.array([np.sin(a) * np.sin(e), np.cos(e), np.cos(a) * np.sin(e)])
    r = np.radians(roll)
    side = np.cross(up, out)
    return out, up * np.cos(r) + side * np.sin(r)


def animal(kind, look=0):
    """(its skin, its points in the body frame for a state of its record) of the two that are not fish."""
    from aquarium.tools import home_reef_seahorse as SH
    from aquarium.tools import home_reef_shrimp as SP
    return SP.Shrimp() if kind == "shrimp" else SH.Horse(look)


def animal_sheet(path, kind, cell=(560, 420)):
    from PIL import Image
    from aquarium.tools import scene_fish as SF
    pairs = []
    for k, (what, n, box, az, el, roll, across) in enumerate(ANIMALS[kind]):
        real, credit = animal_photo(kind, n, box)
        if kind in FI.KINDS:
            f, size = FI.fish(kind), FI.KINDS[kind][2]
            state = ((.1, .30, .0, .25, .35, (.2, .2, 0), (0, 0)), (.35, .25, .25, .6, .5, (-.2, .4, .2), (0, 0)))[k % 2]
            ours = SF.picture(f, cell, state=state, view=(az, el), roll=roll, **({} if across is None else {"fill": (across * 100, 0), "centre": (.31 * size * 100, 0, .01 * size * 100)}))
        else:
            it = animal(kind, (0, 1, 0, 1)[k])
            L = .055 if kind == "shrimp" else .15
            P = it.posed(L, feel=(.35, -.1), beat=.2) if kind == "shrimp" else it.posed(L, curl=(1, .12, 1, 1)[k], bow=(.1, 0, .5, -.2)[k], amp=.8, phase=.3)
            out, up = _turned(az, el, roll)
            mid = (P.min(0) + P.max(0)) / 2 if kind == "seahorse" and k != 2 else np.array([0, .06, -.02]) * L if kind == "shrimp" and k != 3 else np.array([0, .06, -.30]) * L if kind == "shrimp" else np.array([0, .26, -.13]) * L
            ours = shot([(it.skin(), P - mid + [0, 1.0, 0], I3)], camera([0, 1.0, 0], out, across, .6, up, cell[0] / cell[1]), cell)
        pairs.append((what, real, credit, ours))
    beside(path, f"home-reef: the {kind} beside photographs of the same side", pairs, cell)


def line_up(path):
    """All of the cast through the real pane at life size: close to the glass (5 cm behind it) above, at the far end of the tank (55 cm) below."""
    from PIL import Image, ImageDraw
    pane, place = tv_piece((0.0, .02), .84, (1920, 720))
    side = np.array([[0, 0, 1.0], [0, 1, 0], [-1.0, 0, 0]])
    rows = {s["name"]: s for s in SCENE["species"]}
    longest = {k: float(np.max(rows[k]["length"])) for k in ("clown", "tang", "mandarin", "shrimp", "seahorse")}
    pics = []
    for z in (-.05, -.55):
        things, x = [], -.36 * (1 if z > -.3 else 1.33)
        for kind in longest:
            L = longest[kind]
            if kind in FI.KINDS:
                f = FI.fish(kind)
                P, skin = f.posed(L, .1, .3, 0, .25, .35, (.2, .2, 0)), f.skin()
            else:
                it = animal(kind)
                P, skin = (it.posed(L, feel=(.4, .1)) if kind == "shrimp" else it.posed(L)), it.skin()
            x += (.075 if kind != "clown" else 0) + L * .5 * (.8 if kind == "seahorse" else 1)
            things.append((skin, place(P @ side.T + [x, .485, z]), side))
            x += L * .5 * (.6 if kind == "seahorse" else 1) + (.03 if kind == "shrimp" else 0)
        pics.append(shot(things, pane, (1920, 720)))
    img = Image.fromarray(np.concatenate(pics))
    dr = ImageDraw.Draw(img)
    dr.text((10, 8), "The TV's own pixels, 84 cm of its 165 cm: the cast 5 cm behind the glass, and below at the far end of the tank (55 cm)", fill=(240, 240, 240), font=_font(18))
    img.save(path, quality=93)
    print("wrote", path, flush=True)


def garden_rocks(k):
    """The stones of tank k: the anemone tank's are rocks() and other_rocks(); the seahorses' lie loose on the sand."""
    if k == 0:
        return rocks() + other_rocks()
    return [K.Rock(np.array(q["at"], float), np.array(q["r"], float), 40 + n, step=.003 if q["at"][2] > -.3 else .004) for n, q in enumerate(SCENE["tanks"][k]["solids"]) if q["kind"] == "rock"]


def _sand(k):
    """The bed, from the glass to the back wall: a stand-in for the shell's own, for the pictures only."""
    from aquarium.tools import noise as N
    from aquarium.tools import scene_film as F
    t = SCENE["tanks"][k]["shell"]
    a, b = np.meshgrid(np.linspace(-.825, .825, 420), np.linspace(0, 1, 130), indexing="ij")
    (s0, s1), z = t["substrate"], -b * t["depth"]
    P = np.stack([a, s0 + (s1 - s0) * b, z], -1)
    P[..., 1] += .004 * N.fbm(P / .06, 2, 5) + .0008 * N.fbm(P / .004, 1, 6)
    i = np.arange(420 * 130).reshape(420, 130)
    q = [i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()]
    c = np.array([.62, .55, .42]) * (1 + .35 * N.fbm(P / .0035, 1, 7))[..., None]
    fc = np.concatenate([np.stack([q[0], q[3], q[2]], 1), np.stack([q[0], q[2], q[1]], 1)])
    return F.Plain(P.reshape(-1, 3), fc, np.clip(c, 0, 1).reshape(-1, 3)), P.reshape(-1, 3)


def record_pose(kind, w, rec, i):
    """posed()'s numbers for animal slot i, from the records the world sends (w._write(); home_reef.RECORDS), whole numbers as the plug-in reads
    them, and nothing else: what the engine's shaders read (home_reef_seahorse_move.hlsl, home_reef_shrimp_move.hlsl). Together, 25 Dec: the film
    had drawn the shrimp's legs still (amp 0) and the seahorse's side fins at a fixed half."""
    r = rec[kind][i - w.cast.slots(kind).start]
    phase, amp, bend, pect, pamp = r["phase"] / 65536, r["amp"] / 255, r["bend"] / 127, r["pect"] / 65536, r["pamp"] / 255
    k = np.asarray(r["k"], float) / 127
    if kind == "shrimp":
        return {"phase": phase, "amp": amp, "rock": k[0], "feel": (k[1], k[2]), "rock_most": float(w.rock_most), "beat": pect}
    return {"curl": k[0], "bow": k[1], "head": bend, "snap": k[2], "phase": phase, "amp": amp, "pect": pect, "pamp": pamp}


def set_things(k):
    """What never moves in tank k, in its real shape (tank frame): its stones, its growth, a stand-in bed."""
    from aquarium.tools import home_reef_garden as GD
    return [(r.skin(), r.points, I3) for r in garden_rocks(k)] + [(p.skin(), p.points, I3) for p in GD.pieces(SCENE["tanks"][k], k)] + [(*_sand(k), I3)]


def tank_things(w, k, still, crowns=None):
    """Everything in tank k now (tank frame): `still` from set_things(k), the anemones' fingers on the world's points, and each animal posed from the records."""
    o, things = w.origin[k], list(still)
    if k == 0:
        crowns = crowns or [(crown(row), crown(row).skin()) for row in range(len(ANEMONES))]
        for row, (c, skin) in enumerate(crowns):
            a, b = w.nem_strands[row]
            things.append((skin, c.points(w.nx[a:b] - o), I3))
    rec, colour = w._write(), {}
    for s in w.cast.species:
        name = s["name"]
        if name == "anemone" or s["tank"] != k:
            continue
        who = w.cast.slots(name)
        for i in range(who.start, who.stop):
            if name in FI.KINDS:
                f, q = FI.fish(name), {n_: np.array(v, float)[0] for n_, v in w.b.state(slice(i, i + 1)).items()}
                P, R, skin, X = f.posed(w.b.L[i], **q), w.b.R[i], f.skin(), w.b.X[i]
            elif name == "shrimp":
                j = i - w.sh0
                it, R, X = animal("shrimp"), w.shrimp_axes(j), w.lX[i]
                P, skin = it.posed(w.sh_L[j], **record_pose("shrimp", w, rec, i)), it.skin()
            else:
                j = i - w.ho0
                it, R, X = animal("seahorse", colour.setdefault(j, (0, 1, 2, 0, 1)[j % 5])), w.hswim.R[j], w.hswim.X[j]
                P, skin = it.posed(w.Lh[j], **record_pose("seahorse", w, rec, i)), it.skin()
            things.append((skin, P @ np.asarray(R).T + X - o, np.asarray(R)))
    return things


def garden(path, k, seconds=30.0):
    """Tank k whole through its TV, everything in it in its real shape, at a moment of the world; and a piece of it at the TV's own pixels."""
    from PIL import Image
    from aquarium.tools import home_reef_film as HF
    w = HF.world_at(seconds, 1)
    things = tank_things(w, k, set_things(k))
    screen = list(HF.H.windows())[SCENE["tanks"][k]["screen"]]                 # the TVs from left to right
    pics = []
    for middle, width, size in (((0, 0), 1.65, (1600, 900)), (((-.33, .03) if k else (-.18, -.10)), .70, (1600, 900))):
        pane, place = tv_piece(middle, width, size, screen)
        pics.append(shot([(s, place(P), R) for s, P, R in things], pane, size, w.t))
    Image.fromarray(np.concatenate(pics)).save(path, quality=92)
    print("wrote", path, flush=True)


def film(path, start=30.0, seconds=8.0, fps=15, size=(640, 360), tanks=(0, 1), close=False):
    """A film to judge by (together, 25 Dec): both TVs side by side, everything in its real shape and skin, the world stepped between frames.
    close: each tank's piece of the glass where its animals live (0.70 m across) in place of the whole TV."""
    import subprocess
    import time
    from aquarium.tools import home_reef_film as HF
    w = HF.world_at(start, 1)
    stills = {k: set_things(k) for k in tanks}
    crowns = [(crown(row), crown(row).skin()) for row in range(len(ANEMONES))]
    screens = list(HF.H.windows())
    views = {k: tv_piece(((-.33, .03) if k else (-.18, -.10)) if close else (0, 0), .70 if close else 1.65, size, screens[SCENE["tanks"][k]["screen"]]) for k in tanks}
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0] * len(tanks)}x{size[1]}", "-r", str(fps), "-i", "-",
                           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(path)], stdin=subprocess.PIPE)
    began, per = time.time(), round(60 / fps)
    for f in range(int(seconds * fps)):
        pics = []
        for k in tanks:
            pane, place = views[k]
            things = tank_things(w, k, stills[k], crowns)
            pics.append(shot([(s, place(P), R) for s, P, R in things], pane, size, w.t))
        ff.stdin.write(np.concatenate(pics, 1).astype(np.uint8).tobytes())
        for _ in range(per):
            w.step()
        if f < 3 or f % 30 == 0:
            print(f"  frame {f}: {time.time() - began:.0f} s", flush=True)
    ff.stdin.close()
    ff.wait()
    print("wrote", path, flush=True)


# ---------------------------------------------------------------------------------------------------------------- for the engine

def _outward(P, F):
    """Faces wound so that the solid's inside is inside (a closed or nearly closed mesh)."""
    c = P.mean(0)
    vol = np.einsum("ij,ij->", P[F[:, 0]] - c, np.cross(P[F[:, 1]] - c, P[F[:, 2]] - c))
    return F if vol > 0 else F[:, ::-1]


def _shells_outward(P, F):
    """Each connected piece wound so that its enclosed volume is positive (its faces turned outward): a piece that is closed, or nearly."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(P)
    a = coo_matrix((np.ones(2 * len(F)), (np.concatenate([F[:, 0], F[:, 1]]), np.concatenate([F[:, 1], F[:, 2]]))), shape=(n, n))
    _, lab = connected_components(a, directed=False)
    piece = lab[F[:, 0]]
    vol = np.einsum("ij,ij->i", P[F[:, 0]], np.cross(P[F[:, 1]], P[F[:, 2]]))
    flip = np.bincount(piece, vol, minlength=lab.max() + 1) < 0
    F = F.copy()
    F[flip[piece]] = F[flip[piece]][:, ::-1]
    return F


def _tidy(P, F):
    """The faces that have a size."""
    return F[np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) > 1e-11]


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
                           "ok": bool(c["finite"] and c["flat_faces"] == 0 and c["winding_agrees"] > (.97 if "Rock" in path.name else .985)), **extra}
        print(path.name, done[path.name]["points"], done[path.name]["triangles"], size, c["winding_agrees"], c["flat_faces"], flush=True)

    # ---- the anemones, each at rest in the tank's slow water, about its disc's middle: the whole animal, and its foot alone (column, disc,
    #      mouth: what never moves) for an engine that draws the fingers from the world's points
    fingers = {}
    rest = moments()["rest"]
    for row, tag in enumerate("AB"[:len(ANEMONES)]):
        an, x = crown(row), rest[f"fingers{row}"]
        P = an.points(x) - an.centre
        n, per = len(P), A.PER
        F = an.faces.copy()
        tubes = F.max(1) < an.n * per
        one = F[tubes][:int((F[tubes].max(1) < per).sum())]                   # the first finger tells which way all of them are wound
        if not np.array_equal(_outward(P[:per], one), one):
            F[tubes] = F[tubes][:, ::-1]
        F[~tubes] = _outward(P, F[~tubes])
        swell = np.concatenate([np.repeat(an.swell, per), np.zeros(n - an.n * per)])
        col = np.stack([np.clip(an.radius / .012, 0, 1), an.turn, swell / 1.25, an.part / 2], 1)
        name = f"SM_HomeReef_Anemone{tag}"
        # the fingers alone (the column, disc and mouth are the foot, the plug-in's own mesh), and what the engine's shader needs of each vertex
        # (home_reef_fingers_move.hlsl): its ring's number and its turn round it, its radius, the finger's two side vectors
        k = an.n * per
        ring = np.tile(np.concatenate([np.repeat(np.arange(A.RINGS), A.SIDES), [A.RINGS]]).astype(float), an.n) + an.turn[:k]
        sides = np.repeat(an.side.reshape(an.n, 6), per, 0)
        F_f = F[tubes]
        G.glb(out / f"{name}.glb", name, P[:k], F_f, G.smooth(P[:k], F_f),
              [an.uv[:k], np.stack([an.finger[:k], an.along[:k]], 1), np.stack([ring, an.radius[:k]], 1), sides[:, 0:2], sides[:, 2:4], sides[:, 4:6]], col[:k])
        report(out / f"{name}.glb", fingers=an.n, vertices_a_finger=per, map="T_HomeReef_Anemone_BC.png", stands_at=ANEMONES[row],
               origin="the middle of the disc, already tipped as the scene file's `tilt` says; y up; the scene file's `anemones[].at` puts it in its tank",
               vertex_data={"UV0": "its place on the map", "UV1": "x: which finger (0..fingers-1); y: how far along it, 0 root .. 1 tip",
                            "UV2": "x: its ring's number (%d: the tip's pole) plus its turn round the ring (tenths); y: the ring's radius, metres" % A.RINGS,
                            "UV3, UV4, UV5": "the finger's two side vectors (scene axes): (s0.x, s0.y), (s0.z, s1.x), (s1.y, s1.z)",
                            "colour": "r: its distance from the finger's middle line over 12 mm; g: how far round the finger, 0..1; b: that finger's swelling, over 1.25; a: 0 column, 0.5 finger, 1 disc"},
               moves="each finger is laid along the nine points the world gives for it: a smooth line through them (Catmull-Rom, the ends carried straight on), "
                     "its ring at `along` turned round that line by `g` and pushed out by `r`, the side vector carried along the finger without twisting from the "
                     "finger's own `side` (home-reef-anemone-fingers.json). home_reef_anemone.Crown.points() is exactly this")
        foot = F[~tubes] - k
        base = "SM_HomeReef_AnemoneFoot" + ("" if row == 0 else f"_v{row}")      # the scene file's name; the plug-in finds other looks as <mesh>_v1 ..
        G.glb(out / f"{base}.glb", base, P[k:], foot, G.smooth(P[k:], foot), [an.uv[k:]], col[k:])
        report(out / f"{base}.glb", map="T_HomeReef_Anemone_BC.png", origin=f"as {name}: its column, disc and mouth alone")
        fingers[tag] = {"disc_radius": an.disc, "root": (an.root - an.centre).round(5).tolist(), "side": an.side.round(5).tolist(), "length": an.len.round(5).tolist(),
                        "radius": an.rad.round(5).tolist(), "swell": an.swell.round(3).tolist(), "shift": an.shift.round(3).tolist(), "kind": an.kind.tolist(),
                        "rest_points": (x - an.centre).round(5).tolist()}
    png(srgb(A.maps(px // 2)), "T_HomeReef_Anemone_BC.png")
    (out / "home-reef-anemone-fingers.json").write_text(json.dumps({
        "what": "for each anemone, one row a finger, in the order of its mesh (UV1.x): where the motion's nine points go, and what the mesh was built with. Made by "
                "aquarium/service/world/home_reef_crown.py, which a world can call for the same crown",
        "points_a_finger": A.N, "rings_at": A.RING_S.round(5).tolist(), "sides": A.SIDES, "root_sunk": A.SINK, "anemones": fingers}))

    # ---- the three rowing fish: the platform's mesh, maps and movement (aquarium/handover/platform/fish-drawing.md has every channel)
    from aquarium.tools import scene_fish as SF
    spec = {"meshes": {}, "maps": {"T_HomeReef_Anemone_BC": ("T_HomeReef_Anemone_BC.png", "color")}, "numbers": {"fish": {}}}
    rows = {q["name"]: q for q in SCENE["species"]}
    for kind in FI.KINDS:
        f, name = FI.fish(kind), kind.capitalize()
        w = SF.write("HomeReef", name, f, material="FishClear" if f.kind.clear else "Fish")
        for q in ("meshes", "maps"):
            spec[q].update(w[q])
        spec["numbers"]["fish"].update(w["numbers"]["fish"])
        report(out / f"SM_HomeReef_{name}.glb", maps=sorted(w["maps"]), origin="one length long, snout -Z, back +Y; the origin at `pivot` of its length: aquarium/tools/scene_fish.py",
               vertex_data="scene_fish.py's: UV1 x along the spine 0..1, y the part (0 body, 1 eye, 2 back fin, 3 anal, 4 tail, 5 side fin, 6 belly fin); UV2 x how far out a side fin, y its side",
               moves="fins_move.hlsl, from the record; the hinges are in home-reef.json, numbers.fish", side=f.side(), wpo_cm=f.wpo_cm(float(np.max(rows[kind]["length"]))))

    # ---- the shrimp: painted at its points (a point every 0.2 mm on a 5.5 cm animal: finer than the TV's pixels)
    from aquarium.tools import home_reef_seahorse as SH
    from aquarium.tools import home_reef_shrimp as SP
    it = SP.Shrimp()
    F = _tidy(it.P, it.faces)
    G.glb(out / "SM_HomeReef_Shrimp.glb", "SM_HomeReef_Shrimp", it.P, F, G.smooth(it.P, F), [it.uv, np.stack([it.along, it.part], 1), np.stack([it.side, it.limb], 1)],
          np.concatenate([linear_to_srgb(it.colour), it.solid[:, None]], 1))
    report(out / "SM_HomeReef_Shrimp.glb", parts=dict(enumerate(SP.PARTS)), origin="one length long, rostrum -Z, back +Y; the ground is 0.30 below the origin",
           vertex_data={"UV1": "x: how far along its limb, 0 the hip .. 1 the tip; y: the part", "UV2": "x: -1 its left, 1 its right, 0 the middle; y: which limb of its kind, front to back",
                        "colour": "rgb: its colour, sRGB; a: how solid"},
           hinges={"feelers": [.026, .066, -.35], "feet": "the ground under the origin, 0.30 down"}, moves="home_reef_shrimp.Shrimp.posed() is the exact rule: the gait, the feet that stand while the body rocks, the feelers' sweep, the swimming legs' beat")
    spec["meshes"]["SM_HomeReef_Shrimp"] = {"material": "Painted_Shrimp", "nanite": True, "uv_sets": 3}

    # ---- the seahorse: one skin; three paints
    for look in range(len(SH.LOOKS)):
        it = SH.Horse(look)
        P, name = it.posed(1.0, curl=1.0), "SM_HomeReef_Seahorse" + (f"_v{look}" if look else "")
        F = _shells_outward(P, _tidy(P, it.faces))                         # together (25 Dec): its skin was wound inward, its eyes outward (scene_glb.check, inside_out)
        G.glb(out / f"{name}.glb", name, P, F, G.smooth(P, F), [it.uv, np.stack([it.u, it.part], 1), np.stack([it.x, it.o], 1), np.stack([it.t, it.free], 1)],
              np.concatenate([linear_to_srgb(it.colour), it.solid[:, None]], 1))
        report(out / f"{name}.glb", parts=dict(enumerate(SH.PARTS)), origin="one body length high; right +X, up +Y, back +Z; the origin in the trunk's middle; drawn holding on (curl 1)",
               vertex_data={"UV1": "x: u, its place along the middle line from the lips (0) to the tail's tip (%.2f), body lengths; y: the part" % SH.END,
                            "UV2": "x: across (its right), y: out (toward its back) from that line, body lengths", "UV3": "x: along the line (the eyes only); y: how far out a fin, 0..1",
                            "colour": "rgb: its colour, sRGB; a: how solid (the fins' skin between the rays)"},
               moves="a vertex is at C(u) + across * X + out * N(u) + along * T(u); the line C and its axes are the bend home_reef_seahorse.Line adds up from the record's curl, bow, head and snap. "
                     "One skin: nothing hinges")
        spec["meshes"][name] = {"material": "Painted_Seahorse", "nanite": True, "uv_sets": 4}      # a look is a file of its own: its paint is in its points
    spec["numbers"]["seahorse"] = {"line": {"u": SH.Line().u[::14].round(4).tolist(), **{q: SH.Line(**a).h[::14].round(4).tolist() for q, a in
                                   (("rest", dict(curl=0)), ("curl", dict(curl=1)), ("bow", dict(curl=0, bow=1)), ("snap", dict(curl=0, snap=1)))}},
                                   "what": "the middle line's heading, radians (0 straight back, -pi/2 straight down), at places u: at rest, and with one number of the record at 1: "
                                           "a pose is rest plus each one's share of its difference from rest; the line is the running sum of (sin, cos) from u = %.2f" % SH.FIXED}

    # ---- the anemone tank's rocks, in the scene file's frame (its origin is the middle of the bottom edge of the TV's picture)
    from aquarium.tools import home_reef_garden as GD
    for k in range(len(SCENE["tanks"])):
        for p in GD.pieces(SCENE["tanks"][k], k):
            title, F = f"SM_HomeReef_{p.name}", _tidy(p.points, p.faces)
            G.glb(out / f"{title}.glb", title, p.points, F, G.smooth(p.points, F), [p.points[:, :2], p.sway], np.concatenate([linear_to_srgb(p.colours), np.ones((len(p.points), 1))], 1))
            report(out / f"{title}.glb", what=p.what, origin=f"the {SCENE['tanks'][k]['name']}'s own frame", vertex_data={"UV1": "x: how far it goes with the water, 0 its foot .. 1; y: its own number, 0..1", "colour": "rgb: its colour, sRGB"})
            spec["meshes"][title] = {"material": "Growth", "nanite": True, "uv_sets": 2}
    for name, r in zip("ABCDEFGHIJKL", garden_rocks(1)):
        title, F = f"SM_HomeReef_Rubble{name}", _tidy(r.points, _outward(r.points, r.faces))
        G.glb(out / f"{title}.glb", title, r.points, F, G.smooth(r.points, F), [r.points[:, [0, 1]], r.points[:, [2, 1]]], np.concatenate([linear_to_srgb(r.colours), r.open[:, None]], 1))
        report(out / f"{title}.glb", origin="the seahorse tank's own frame", vertex_data="as the rocks'")
        spec["meshes"][title] = {"material": "Rock", "nanite": True, "uv_sets": 2}
    stones = rocks() + other_rocks()
    for name, r in zip("ABCDEFGHIJKL", stones):
        F = _outward(r.points, r.faces)
        F = F[np.linalg.norm(np.cross(r.points[F[:, 1]] - r.points[F[:, 0]], r.points[F[:, 2]] - r.points[F[:, 0]]), axis=1) > 1e-10]      # no face without a size
        title = f"SM_HomeReef_Rock{name}"
        G.glb(out / f"{title}.glb", title, r.points, F, G.smooth(r.points, F), [r.points[:, [0, 1]], r.points[:, [2, 1]]],
              np.concatenate([linear_to_srgb(r.colours), r.open[:, None]], 1))
        report(out / f"{title}.glb", solid=next(n for n, q in enumerate(TANK["solids"]) if np.allclose(q["at"], r.centre)), seed=r.seed, origin="the anemone tank's own frame, as the scene file has it: nothing moves",
               vertex_data={"UV0": "x, y in metres", "UV1": "z, y in metres (for tiled rock maps laid on by place)", "colour": "rgb: its colour, sRGB; a: how open it lies to light, 0..1 (multiply the soft light by it)"})
        spec["meshes"][title] = {"material": "Rock", "nanite": True, "uv_sets": 2}
    for row, tag in enumerate("AB"[:len(ANEMONES)]):
        spec["meshes"][f"SM_HomeReef_Anemone{tag}"] = {"material": "Anemone", "nanite": False, "uv_sets": 6}
    spec["meshes"]["SM_HomeReef_AnemoneFoot"] = {"material": "AnemoneFoot", "nanite": False, "uv_sets": 1}
    if len(ANEMONES) > 1:
        spec["meshes"]["SM_HomeReef_AnemoneFoot_v1"] = dict(spec["meshes"]["SM_HomeReef_AnemoneFoot"])
    # ---- what the engine's script reads besides the meshes (aquarium/unreal/Python/aq_home_reef.py): which TV's tank each piece of the set stands in, the
    #      fingers' meshes and their first column of the points, the shaders' numbers, and a still's points (the rest moment's; home_reef_engine moment)
    from aquarium.tools import home_reef_engine as EN
    tv, first = EN.tv_of(), 0
    spec["numbers"]["set"] = {**{f"SM_HomeReef_Rock{n}": tv[0] for n in "ABCDEFGHIJKL"[:len(stones)]},
                              **{f"SM_HomeReef_Rubble{n}": tv[1] for n in "ABCDEFGHIJKL"[:len(garden_rocks(1))]},
                              **{f"SM_HomeReef_{p.name}": tv[k] for k in range(len(SCENE["tanks"])) for p in GD.pieces(SCENE["tanks"][k], k)}}
    spec["numbers"]["anemones"] = []
    for row, tag in enumerate("AB"[:len(ANEMONES)]):
        spec["numbers"]["anemones"].append({"mesh": f"SM_HomeReef_Anemone{tag}", "at": ANEMONES[row]["at"], "tv": tv[0], "first": first})
        first += int(ANEMONES[row]["fingers"])
    spec["numbers"]["shaders"] = EN.numbers()
    o = np.asarray(_origin(0), float)
    EN.points_exr(EN.world_points(np.concatenate([rest[f"fingers{row}"] for row in range(len(ANEMONES))]) + o))
    spec["maps"]["T_HomeReef_PointsStill"] = ("T_HomeReef_PointsStill.exr", "hdr")
    done["stations"] = {"what": "the scene file's `stations` on the finished stone: `at` where a shrimp's feet are, `faces` the way the stone faces there", "places": ledges(stones)}
    (out / "home-reef-shapes.json").write_text(json.dumps(done, indent=1))
    print("wrote", out / "home-reef-shapes.json")
    G.write_spec("home-reef", spec["meshes"], spec["maps"], spec["numbers"], strict=False)


def _origin(k):
    """Where tank k's frame lies in the world (the middle of the bottom edge of its TV's picture), as the world has it."""
    from aquarium.service import panes
    from aquarium.service.world import tank_shell as TS
    from aquarium.service.world.tanks import tanks
    return tanks(panes.as_views(TS.panes()), [TS.read(t["shell"]) for t in SCENE["tanks"]])[k].origin


def contact(n=None):
    """The keeper's picture, 2,560 pixels wide: the cast at the TV's own pixels, each animal beside its photographs, the anemone and the rock, both tanks. The newest sheet of each kind up to round n."""
    from PIL import Image
    from aquarium.tools.common import workspace

    def newest(kind):
        found = [(int(p.stem.split("-")[0][5:]), p) for p in folder().glob(f"round*-{kind}.jpg")]
        found = [f for f in found if n is None or f[0] <= n]
        return Image.open(max(found)[1]).convert("RGB") if found else None

    def wide(im, w):
        return im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    rows = [("cast",), ("tang", "mandarin"), ("shrimp", "seahorse"), ("fish",), ("anemone",), ("rock",), ("left",), ("right",)]
    lines = []
    for row in rows:
        ims = [im for im in map(newest, row) if im is not None]
        if ims:
            ims = [wide(im, 2560 // len(ims)) for im in ims]
            line = Image.new("RGB", (2560, max(im.height for im in ims)), (16, 16, 16))
            for k, im in enumerate(ims):
                line.paste(im, (k * 2560 // len(ims), 0))
            lines.append(line)
    img, y = Image.new("RGB", (2560, sum(im.height for im in lines)), (16, 16, 16)), 0
    for im in lines:
        img.paste(im, (0, y))
        y += im.height
    out = workspace() / "review" / "home-reef-shapes"
    out.mkdir(parents=True, exist_ok=True)
    img.save(out / "shapes.jpg", quality=88)
    print("wrote", out / "shapes.jpg", img.size)


def round_(n, which):
    import time
    out, t0 = folder(), time.time()
    for kind in ANIMALS:
        if kind in which:
            animal_sheet(out / f"round{n}-{kind}.jpg", kind)
    for k, name in enumerate(("left", "right")):
        if name in which:
            garden(out / f"round{n}-{name}.jpg", k)
    if "cast" in which:
        line_up(out / f"round{n}-cast.jpg")
    if not {"fish", "rock", "anemone", "tv", "hero"} & set(which):
        return
    kit = Kit()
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
        contact(int(a[1]) if a[1:] else None)
    elif a and a[0] == "film":                                             # film OUT.mp4 START SECONDS [close] [fps=N]
        o = dict(q.split("=") for q in a[4:] if "=" in q)
        film(a[1], float(a[2]), float(a[3]), fps=int(o.get("fps", 15)), close="close" in a[4:])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
