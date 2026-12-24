"""The terrarium's shapes and skins: the pictures the rounds were judged by, the export for the engine, the keeper's contact picture (24 Dec 2026).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_shapes OUT [turtle] [wood] [ground] [glass]      # OUT-turtle.jpg and so on: each beside its photographs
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
    p = T.pose(m, **{**T.REST, **pose}) * size
    return D.Thing(p @ np.asarray(R).T + np.asarray(at), m["faces"], m["uv"], K.maps(n), wet=wet, waterline=waterline, tint=tint)


def head_of(**pose):
    """The middle of a head, metres, of a .36 m turtle at the origin."""
    m = T.build()
    p = T.pose(m, **{**T.REST, **pose})[m["kind"] == T.HEAD] * .36
    return (p.max(0) + p.min(0)) / 2


def ground(y=-.0705, half=.7, n=256, color=(.16, .13, .095)):
    """A plain floor to stand on."""
    g = np.linspace(-half, half, 12)
    x, z = np.meshgrid(g, g)
    rng = np.random.default_rng(1)
    maps = {"color": np.clip(np.array(color) * (1 + .10 * D.noise((n, n), 3, rng) + .06 * D.noise((n, n), 30, rng))[..., None], 0, 1), "relief": .0006 * D.noise((n, n), 3, rng), "rough": np.full((n, n), .9)}
    return D.Thing(np.stack([x, 0 * x + y, z], -1).reshape(-1, 3), T.quads(12, 12), np.stack([(x + half) / (2 * half), (z + half) / (2 * half)], -1).reshape(-1, 2), maps)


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


def contact(run="r5"):
    """The keeper's picture: each thing beside its photograph, cut from the last round's sheets (no drawing: quick)."""
    from PIL import Image
    here = HOME / "shapes"
    cut = lambda sheet, *box: np.asarray(Image.open(here / f"{run}-{sheet}.jpg").convert("RGB").crop(box))      # noqa: E731
    w, t = 630, lambda k: 28 + 450 * k                   # turtle sheet: rows 420 high under a 28 px title line; ours is the first 630 px
    row = lambda k, x=0: cut("turtle", x, t(k), x + w, t(k) + 420)      # noqa: E731
    out = workspace() / "review" / "terrarium-shapes"
    out.mkdir(parents=True, exist_ok=True)
    rows = [
        [row(0), (IN / "turtle_inat_021.jpg", (.05, .35, 1, 1)), row(1), (TU / "turtle_020.jpg", (.05, .1, .98, .85))],
        [row(4), (IN / "turtle_inat_012.jpg", (.1, .1, .75, .85)), row(5), (TU / "turtle_008.jpg", (0, 0, 1, 1)), row(3), (TU / "turtle_023.jpg", (.1, .05, 1, 1))],
        [cut("glass", 0, 28, 1280, 748), (IN / "turtle_inat_049.jpg", (0, 0, 1, 1))],
        [cut("wood", 0, 28, 1066, 628), (TU / "turtle_015.jpg", (0, .3, 1, .95)), np.asarray(film_frame(34.0))],
        [cut("ground", 0, 28, 1102, 648), cut("ground", 1108, 28, 2210, 648), (SET / "set_002.jpg", (0, 0, 1, 1))],
    ]
    print(D.beside(rows, out / "shapes.jpg", [420, 420, 560, 420, 420], ["the river turtle: side, three quarters", "head, face, below", "at life size close behind the glass (dry), and a photograph",
                   "the log with the motion run's turtles, a photograph, the film", "the two tanks' ground through the real TVs (no water, walls or plants yet), and a zoo's"], 2540))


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
    jobs = {"turtle": turtle_sheet, "wood": wood_sheet, "ground": ground_sheet, "glass": glass_sheet}
    if a == ["contact"]:
        contact()
        raise SystemExit
    if len(a) < 2 or not all(x in jobs for x in a[1:]):
        raise SystemExit(__doc__)
    for x in a[1:]:
        jobs[x](f"{a[0]}-{x}.jpg")
        print("%s %.0f s" % (x, time.time() - t0), flush=True)
