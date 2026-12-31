"""The terrarium's shapes and skins: the pictures the rounds were judged by, the export for the engine, the keeper's contact picture (24 Dec 2026).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_shapes OUT [turtle] [wood] [ground] [glass] [set] [leaves]      # OUT-turtle.jpg and so on: each beside its photographs
    python -m aquarium.tools.terrarium_shapes contact                     # the keeper's picture, from the last round's sheets
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.tools import terrarium_draw as D
from aquarium.tools import terrarium_turtle as T
from aquarium.tools import terrarium_turtle_skin as K
from aquarium.tools.common import workspace

HOME = workspace() / "assets" / "terrarium"
PHOTOS = HOME / "references" / "photos"
TU, IN = PHOTOS / "turtle", PHOTOS / "turtle_inat"


def turtle(size=.36, at=(0, 0, 0), R=np.eye(3), n=1024, wet=0.0, waterline=None, tint=(1, 1, 1), **pose):
    m = T.build()
    p = T.pose(m, **(pose if "ankle" in pose else T.stance(**{**T.REST, **pose}))) * size
    return D.Thing(p @ np.asarray(R).T + np.asarray(at), m["faces"], m["uv"], K.maps(n), wet=wet, waterline=waterline, tint=tint)


def head_of(**pose):
    """The middle of a head, metres, of a .36 m turtle at the origin."""
    m = T.build()
    p = T.pose(m, **T.stance(**{**T.REST, **pose}))[m["kind"] == T.HEAD] * .36
    return (p.max(0) + p.min(0)) / 2


def ground(y=-.0705, half=.7, n=256, color=(.16, .13, .095)):
    """A plain floor to stand on."""
    g = np.linspace(-half, half, 12)
    x, z = np.meshgrid(g, g)
    rng = np.random.default_rng(1)
    maps = {"color": np.clip(np.array(color) * (1 + .10 * D.noise((n, n), 3, rng) + .06 * D.noise((n, n), 30, rng))[..., None], 0, 1), "relief": .0006 * D.noise((n, n), 3, rng), "rough": np.full((n, n), .9)}
    return D.Thing(np.stack([x, 0 * x + y, z], -1).reshape(-1, 3), T.quads(12, 12), np.stack([(x + half) / (2 * half), (z + half) / (2 * half)], -1).reshape(-1, 2), maps)


def head_sheet(out, n=1024):
    f, lit = ground(), dict(light=D.Light(lamp=(-.52, .74, -.42)))
    t, h = turtle(n=n, look=(.0, .35), out=1.0, wet=.7), head_of(look=(.0, .35), out=1.0)
    from_ = lambda *d: view([t, f], h + np.array(d), h + np.array([0, 0, .01]), .15, (900, 600), **lit)      # noqa: E731
    up = dict(light=D.Light(lamp=(-.35, -.80, -.45), sky=(.16, .15, .11), ground=(.48, .53, .52)))
    print(D.beside([[from_(-.6, .06, -.12), from_(-.02, -.05, -.6), (IN / "turtle_inat_012.jpg", (.1, .1, .75, .85)), (TU / "turtle_008.jpg", (0, 0, 1, 1))],
                    [view([turtle(n=n, held=np.zeros(4), foot=T.SWIM["foot"], az=T.SWIM["az"], out=.3)], (0, -1.3, .02), (0, 0, 0), .56, (900, 600), **up), view([t, f], (-1.0, .3, -.6), (0, 0, -.05), .5, (900, 600), **lit)]], out, 460, ["the head again, wet", "below; wet"]))


def yaw(deg, pitch=0.0):
    from aquarium.tools.terrarium_motion import yawed
    return yawed(np.radians(deg), np.radians(pitch))


def view(things, frm, at, wide, size, **kw):
    return D.draw(things, D.look(at, frm, wide, size), size, **kw)


def turtle_sheet(out, n=1024):
    S = (900, 600)
    f = ground()
    left = turtle(n=n, look=(.0, .35), out=1.0)
    h = head_of(look=(.0, .35), out=1.0)
    # the photographs are lit from the photographer's side: so are these
    lit, up = dict(light=D.Light(lamp=(-.52, .74, -.42))), dict(light=D.Light(lamp=(-.35, -.80, -.45), sky=(.16, .15, .11), ground=(.48, .53, .52)))
    rows = [
        [view([left, f], (-1.2, .16, -.12), (0, .0, -.035), .56, S, **lit), (IN / "turtle_inat_021.jpg", (.05, .35, 1, 1))],
        [view([left, f], (-.85, .22, -.85), (0, .0, -.06), .50, S, **lit), (TU / "turtle_020.jpg", (.05, .1, .98, .85))],
        [view([left], (0, 1.3, .02), (0, 0, .0), .60, S, **lit), (IN / "turtle_inat_052.jpg", (.2, .0, .85, 1))],
        [view([turtle(n=n, held=np.zeros(4), foot=T.SWIM["foot"], az=T.SWIM["az"], out=.3)], (0, -1.3, .02), (0, 0, 0), .56, S, **up), (TU / "turtle_023.jpg", (.1, .05, 1, 1))],
        [view([left, f], h + np.array([-.6, .06, -.12]), h + np.array([0, 0, .015]), .16, S, **lit), (IN / "turtle_inat_010.jpg", (0, 0, 1, 1)), (IN / "turtle_inat_012.jpg", (.1, .1, .75, .85))],
        [view([left, f], h + np.array([-.02, -.05, -.6]), h + np.array([0, 0, .015]), .16, S, **lit), (TU / "turtle_008.jpg", (0, 0, 1, 1)), view([left, f], h + np.array([-.25, .5, -.35]), h + np.array([0, 0, .015]), .18, S, **lit)],
        [view([left, f], (.05, .05, -1.2), (0, .01, 0), .46, S, **lit), view([left, f], (-.25, .12, 1.2), (0, 0, 0), .46, S, **lit), (TU / "turtle_026.jpg", (0, 0, 1, 1))],
    ]
    print(D.beside(rows, out, 420, ["side", "three quarters", "above", "below", "head", "face; head from above", "in front, behind"]))


MOTION = HOME / "motion"


def climbers(run="clip12.npz", at=30.0, room=0, n=1024, wet_below=True):
    """The turtles of one enclosure as they are at second `at` of a run of the motion model."""
    from aquarium.tools import terrarium_wood as W
    d = dict(np.load(MOTION / run))
    f = min(int(round(at * float(d["fps"]))), len(d["X"]) - 1)
    out = []
    for i in np.flatnonzero(d["room"] == room):
        p, X, R, L = T.of_trace(d, f, i)
        out.append(turtle(L, X, R, n, waterline=W.level() if wet_below else None, **p))
    return out


def tv(crop=(0, 0, 1, 1), screen=0):
    """The TV's own window, or a part of it (x0, y0, x1, y1, shares of the picture from its top left)."""
    from aquarium.tools import terrarium_sketch as S
    p = S.panes()[S.SCREENS[screen]]
    w, h = p["width"], p["height"]
    x0, y0, x1, y1 = crop
    return {"eye": p["eye"], "ll": np.array([(x0 - .5) * w, (.5 - y1) * h, 0]), "lr": np.array([(x1 - .5) * w, (.5 - y1) * h, 0]), "ul": np.array([(x0 - .5) * w, (.5 - y0) * h, 0])}


def log_thing(n=2048):
    from aquarium.tools import terrarium_wood as W
    m = W.log(n)
    return D.Thing(m["points"], m["faces"], m["uv"], m["maps"])


def ground_thing(screen=0, n=2048):
    from aquarium.tools import terrarium_ground as GR
    m = GR.ground(screen, n)
    return D.Thing(m["points"], m["faces"], m["uv"], m["maps"])


def litter_thing(screen=0):
    from aquarium.tools import terrarium_litter as LI
    m = LI.litter(screen)
    return D.Thing(m["points"], m["faces"], m["uv"], m["maps"])


def set_things(screen=0, n=2048, moss=True):
    """Everything in one enclosure that does not move."""
    from aquarium.tools import terrarium_plants as PL
    from aquarium.tools import terrarium_rest as RE
    thing = lambda m, **kw: D.Thing(m["points"], m["faces"], m["uv"], m["maps"], tile=m.get("tile", False), **kw)      # noqa: E731
    wl = enclosure_level()
    out = [ground_thing(screen, n), litter_thing(screen), thing(RE.limbs(screen), waterline=wl), thing(RE.rocks(screen), waterline=wl), thing(RE.wall(screen, n)), thing(PL.plants(screen), thin=.55)]
    return out + ([thing(RE.moss(screen), thin=.4)] if moss else []) + ([log_thing(n)] if screen == 0 else [])


def enclosure_level():
    from aquarium.tools import terrarium_wood as W
    return W.level()


SHADE = D.Light(lamp=(.18, .88, .44), sky=(.46, .50, .44), side=(.17, .20, .15), ground=(.07, .06, .045), power=(8.2, 7.6, 6.5))


def set_sheet(out, n=1024, tn=512):
    """Both enclosures whole through the real TVs with everything that grows in them, beside the zoo's."""
    a = D.draw([*set_things(0, n), boa_thing(1024)[0], *climbers(at=34.0, n=tn)], tv(), (1280, 720), light=SHADE)
    b = D.draw(set_things(1, n), tv(screen=1), (1280, 720), light=SHADE)
    print(D.beside([[a, b], [(p, (0, 0, 1, 1)) for p in GROUND_PHOTOS]], out, [700, 560], ["the two TVs, whole, without the water", "photographs"]))


PLANTS = PHOTOS / "plants"


def boa_thing(n=2048, at=None):
    from aquarium.tools import terrarium_boa as B
    m = B.build()
    at = at or B.still()
    return D.Thing(B.pose(m, *at), m["faces"], B.uv_of(m, at[0]), B.maps(n), tile=True), at


def boa_sheet(out, n=2048):
    """The coil on its branch, and its head, beside photographs."""
    from aquarium.tools import terrarium_rest as RE
    boa, (line, _, at, axes) = boa_thing(n)
    m = RE.limbs(0)
    set_ = [boa, D.Thing(m["points"], m["faces"], m["uv"], m["maps"], tile=True)]
    c = (line.min(0) + line.max(0)) / 2
    lit = dict(light=D.Light(lamp=(.2, .8, .55)))
    h = at + axes[:, 2] * .03
    see = lambda frm, at_, wide: view(set_, at_ + np.array(frm), at_, wide, (900, 600), **lit)      # noqa: E731
    BO = PHOTOS / "boa"
    print(D.beside([[see((.1, -.12, 1.5), c, .42), (BO / "boa_016.jpg", (0, 0, 1, 1)), (BO / "boa_022.jpg", (0, 0, 1, 1))],
                    [see(tuple(axes[:, 0] * .5 + axes[:, 1] * .12 - axes[:, 2] * .22), h, .12), see(tuple(axes[:, 1] * .5 - axes[:, 2] * .22), h, .14), (BO / "boa_030.jpg", (0, 0, 1, 1)), (BO / "boa_013.jpg", (0, 0, 1, 1))]],
                   out, 520, ["the coil as the glass shows it, photographs", "the head: side, above; photographs"]))


def leaves_sheet(out, n=1024):
    """Parts of the TV's picture, near a pixel a pixel, beside photographs of the same plants."""
    v = lambda t, box, k: D.draw(t, tv(box, k), (960, 540), light=SHADE)      # noqa: E731
    s = [*set_things(0, n), boa_thing(n)[0]]
    a, b = v(s, (.70, .30, 1.0, .60), 0), v(s, (.02, .0, .32, .30), 0)
    del s
    r = set_things(1, n)
    rows = [[a, (PLANTS / "011.jpg", (0, 0, 1, 1)), (PLANTS / "077.jpg", (0, 0, 1, 1))],
            [b, (PLANTS / "031.jpg", (0, 0, 1, 1)), (PLANTS / "059.jpg", (0, 0, 1, 1))],
            [v(r, (.08, .28, .38, .58), 1), v(r, (.68, .25, .98, .55), 1), (PLANTS / "010.jpg", (0, 0, 1, 1))]]
    print(D.beside(rows, out, 540, ["left TV: right side", "left TV: the wall's top, the boa's branch", "right TV: the stump; the rocks and the beach"]))


def contact():
    """The keeper's picture: each thing beside its photographs, cut from the last round's sheets (no drawing: quick)."""
    from PIL import Image
    here = HOME / "shapes"
    cut = lambda sheet, x, y, w, h: np.asarray(Image.open(here / f"{sheet}.jpg").convert("RGB").crop((x, y, x + w, y + h)))      # noqa: E731
    turtle = lambda k, x=0: cut("r6-turtle", x, 28 + 450 * k, 630, 420)      # noqa: E731
    out = workspace() / "review" / "terrarium-shapes"
    out.mkdir(parents=True, exist_ok=True)
    whole = (0, 0, 1, 1)
    ph = PHOTOS
    rows = [
        [cut("s5-set", 0, 28, 1244, 700), cut("s5-set", 1250, 28, 1244, 700)],
        [turtle(0), (IN / "turtle_inat_021.jpg", (.05, .35, 1, 1)), turtle(1), (TU / "turtle_020.jpg", (.05, .1, .98, .85))],
        [cut("r6-head", 0, 28, 690, 460), (IN / "turtle_inat_012.jpg", (.1, .1, .75, .85)), cut("r6-head", 696, 28, 690, 460), (TU / "turtle_008.jpg", whole)],
        [cut("b3-boa", 0, 28, 780, 519), (ph / "boa" / "boa_016.jpg", whole), cut("b3-boa", 0, 578, 780, 519), (ph / "boa" / "boa_030.jpg", whole)],
        [cut("f5-fish", 0, 28, 674, 460), (ph / "dollar" / "011.jpg", (.05, .10, .85, .86)), cut("f5-fish", 0, 1008, 674, 460), (ph / "tetra" / "009.jpg", (.05, .1, .9, .8))],
        [cut("g2-frog", 0, 28, 706, 520), (ph / "frog" / "023.jpg", (.15, .3, .85, 1)), cut("g2-frog", 0, 578, 706, 520), (ph / "frog" / "009.jpg", (.15, .25, .85, .95))],
    ]
    print(D.beside(rows, out / "shapes.jpg", [640, 380, 380, 380, 360, 380], ["the two tanks through the real TVs (no water is drawn), the boa hung on its branch at the left", "the river turtle, and photographs", "its head, wet", "the emerald tree boa",
                   "the silver dollar; the tetra", "the dart frog, two looks"], 2540))


def film_frame(second):
    from aquarium.tools import terrarium_motion_film as MF
    return MF.film_frames([second], 640)[0]


def wood_sheet(out, n=2048, tn=1024):
    log = log_thing(n)
    a = D.draw([log, *climbers(at=34.0, n=tn)], tv((.12, .28, .72, .88)), (1280, 720))
    b = D.draw([log, *climbers(at=16.0, n=tn)], tv((.12, .28, .72, .88)), (1280, 720))
    c = D.draw([log], tv((.22, .50, .52, .80)), (1280, 720))
    print(D.beside([[a, b], [c, (TU / "turtle_015.jpg", (0, .3, 1, .95))], [(IN / "turtle_inat_015.jpg", (0, 0, 1, 1)), (IN / "turtle_inat_014.jpg", (0, .3, 1, 1)), np.asarray(film_frame(34.0))]],
                   out, [600, 560, 420], ["through the left TV, a part of it: the motion run at 34 s and 16 s", "the butt, close; weathered wood", "photographs, and the film"]))


SET = PHOTOS / "set"
GROUND_PHOTOS = (IN / "turtle_inat_021.jpg", SET / "set_001.jpg", SET / "set_002.jpg")


def glass_sheet(out, n=2048, tn=1536):
    """Through the real pane at life size, a pixel a pixel of the TV (a third of its picture): one turtle swimming close behind the glass, one on the bank at the back."""
    from aquarium.tools import terrarium_wood as W
    set_ = [ground_thing(0, n), litter_thing(0), log_thing(n)]
    near = turtle(.33, (-.37, -.315, -.25), yaw(228, 6), tn, waterline=W.level(), **T.SWIM)
    far = turtle(.33, (.42, bank(.42, -.78), -.78), yaw(115), tn, look=(.3, .3), out=.9)
    a = D.draw([*set_, near], tv((.06, .64, .3933, .9733)), (1280, 720))
    b = D.draw([*set_, far], tv((.55, .36, .8833, .6933)), (1280, 720))
    print(D.beside([[a, (IN / "turtle_inat_049.jpg", (0, 0, 1, 1))], [b, (IN / "turtle_inat_021.jpg", (0, 0, 1, 1))]], out, [720, 720], ["close behind the glass, a pixel a TV pixel (dry: no water is drawn)", "on the bank at the back"]))


def bank(x, z):
    """How high a standing turtle's middle is over the ground there."""
    from aquarium.tools import terrarium_wood as W
    return float(W.enclosure(0).height(np.array([[x, 0, z]]))[0]) + .185 * .33


def ground_sheet(out, n=2048, tn=512):
    """The two enclosures' ground through the real TVs, whole and near the glass. No water is drawn: that is the shell's and the world's."""
    from PIL import Image
    from aquarium.tools import terrarium_wood as W
    south, north = [ground_thing(0, n), litter_thing(0), log_thing(n), *climbers(at=34.0, n=tn)], [ground_thing(1, n), litter_thing(1)]
    a, b = D.draw(south, tv(), (1280, 720)), D.draw(north, tv(screen=1), (1280, 720))
    c, d = D.draw(south, tv((.62, .52, .94, .84)), (1280, 720)), D.draw(north, tv((.05, .52, .37, .84), 1), (1280, 720))
    print("water at", W.level())
    print(D.beside([[a, b], [c, d], [(p, (0, 0, 1, 1)) for p in GROUND_PHOTOS]], out, [620, 620, 420], ["the two TVs, whole, without the water", "near the glass", "photographs"]))


if __name__ == "__main__":
    import time
    a, t0 = sys.argv[1:], time.time()
    from aquarium.tools import terrarium_wood
    terrarium_wood.MOST = 2048
    jobs = {"turtle": turtle_sheet, "wood": wood_sheet, "ground": ground_sheet, "glass": glass_sheet, "set": set_sheet, "leaves": leaves_sheet, "head": head_sheet, "boa": boa_sheet}
    if a == ["contact"]:
        contact()
        raise SystemExit
    if len(a) < 2 or not all(x in jobs for x in a[1:]):
        raise SystemExit(__doc__)
    for x in a[1:]:
        jobs[x](f"{a[0]}-{x}.jpg")
        print("%s %.0f s" % (x, time.time() - t0), flush=True)
