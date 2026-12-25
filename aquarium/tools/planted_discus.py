"""The planted view's hero: the discus, as recipes for the shared small-fish tool (aquarium/tools/scene_fish.py).

    from aquarium.tools import planted_discus as D, scene_fish as F
    fish = F.build(D.green)                      # or D.brown, D.blue, D.barred: one mesh, four looks (D.LOOKS)
    F.picture(fish, runs=D.shaders("green"))      # with its own movement and bars

Outline and marks were read off side-on photographs laid on a grid of body lengths (snout 0, tail's edge 1; height 0 is the middle of the disc,
as in planted_motion.py): 029 "Green Nanay" (Rmmoura, CC BY-SA 4.0), 030 "Symphysodon from Putumayo" (public domain), 007 a Heckel type (Biotopica,
CC BY-SA 4.0), 031 "Symphysodon tarzoo" (Pierdzig, CC BY-SA 4.0); thickness and face from 023 and 025 (Biotopica, CC BY-SA 4.0). The photographs
stay in <workspace>/assets/planted/references/photos.

The marks are grown, not drawn: a discus's lines and dots are a reaction pattern, so `maze` lets one settle from noise, with its lines led along
the back and the belly, its scale and its share of light and dark set place by place.

What moves: the side fins about their roots and the body's slight wave (scene_fish's own); the soft rear edges of the back and belly fins ripple, and both are laid
back or spread (planted_discus_move.hlsl); the bars darken (planted_discus_skin.hlsl). The record's extra numbers are the world's (service/world/planted.py): x[2] bars,
x[3] fins spread, x[4] the soft fins' press.
"""
from __future__ import annotations

import copy
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, tail
from aquarium.tools.assets_fish_shape import Body, Fin, Paired, Shape, distance
from aquarium.tools.assets_surface import Skin
from aquarium.tools import scene_fish as F
from aquarium.tools.scene_fish import Kind, from_row

step = N.smoothstep
SCENE = Path(__file__).resolve().parents[1] / "scene" / "planted.json"           # the world's: only read here

PIVOT = .44                                                        # the place it turns about: the scene row's own
EYE = (.098, -.004, .0345)
GAPE = [(0, -.076), (.018, -.084), (.036, -.092)]


def shape() -> Shape:
    return Shape(
        top=[(0, -.062), (.006, -.044), (.02, -.008), (.04, .054), (.06, .108), (.08, .152), (.11, .199), (.14, .233), (.18, .267), (.23, .303), (.29, .334), (.35, .358), (.42, .368), (.49, .362), (.56, .338),
             (.63, .298), (.69, .246), (.735, .188), (.77, .122), (.793, .078), (.812, .062), (.835, .061)],
        bottom=[(0, -.088), (.008, -.100), (.03, -.114), (.06, -.140), (.10, -.180), (.14, -.215), (.19, -.254), (.25, -.290), (.32, -.324), (.39, -.346), (.46, -.352), (.53, -.340), (.60, -.306), (.66, -.258),
                (.715, -.206), (.755, -.152), (.785, -.108), (.808, -.091), (.835, -.090)],
        width=[(0, .017), (.012, .030), (.035, .045), (.07, .064), (.11, .080), (.17, .091), (.24, .094), (.32, .091), (.41, .081), (.50, .067), (.60, .049), (.70, .032), (.77, .022), (.81, .015), (.835, .010)],
        eye=EYE,
        dorsal=[Fin([(.180, .186, .272), (.205, .214, .318), (.24, .258, .368), (.29, .322, .414), (.34, .386, .444), (.40, .462, .462), (.47, .550, .458), (.54, .636, .434), (.60, .722, .383), (.65, .800, .320), (.69, .863, .248), (.72, .884, .190), (.746, .872, .144), (.772, .845, .100), (.792, .815, .070)], spines=10, spiny=.40, soft=30, notch=.20)],
        anal=[Fin([(.290, .302, -.338), (.318, .342, -.382), (.36, .396, -.422), (.405, .450, -.454), (.46, .522, -.452), (.52, .607, -.442), (.575, .688, -.412), (.63, .766, -.358), (.68, .830, -.290), (.715, .862, -.227), (.742, .862, -.182), (.766, .840, -.139), (.788, .812, -.102)], spines=8, spiny=.34, soft=28, notch=.20)],
        tail=tail([(0, .946, .137), (0, .984, .112), (0, .998, .055), (0, 1.0, -.012), (0, .998, -.080), (0, .982, -.140), (0, .942, -.168)], soft=15),
        pectoral=Paired(((.262, -.082), (.270, -.140)), [(.395, .004), (.438, -.022), (.458, -.060), (.450, -.104), (.418, -.148), (.372, -.176)], out=30, soft=12),
        pelvic=Paired(((.205, -.262), (.245, -.286)), [(.520, -.505), (.430, -.462), (.378, -.424), (.342, -.385), (.318, -.350), (.300, -.322)], out=11, soft=5),
        gill=(.232, -.080, .118, .062), mouth=GAPE[-1], scale=.0128, scaled_from=.17, detail=1.7, ridge=(1.30, 1.08))


# -------------------------------------------------------------------------------------------------------------------------- the marks

SPAN, GRID = 1.28, 640                                             # the square of body lengths the marks are grown on: x -.12..1.16, y -.64...64


def _square():
    a = (np.arange(GRID) + .5) / GRID * SPAN
    return np.meshgrid(a - .12, a - .64)


def lead(x, y):
    """The way the lines run (radians): beside the outline they follow it, in the middle they lie level, and nowhere quite straight."""
    dx, dy = (x - .43) / .41, y / .37
    way = np.arctan2(-dx / .41 * np.sign(dy), np.abs(dy) / .37 + .25)
    far = step(.30, .95, np.hypot(dx, dy))
    p = np.stack([x, y, 0 * x], -1)
    return np.clip(way, -1.0, 1.0) * far + .55 * N.perlin(p * 7.5, 12) + .35 * N.perlin(p * 19, 13)


@lru_cache(None)
def maze(length=.034, long=1.9, seed=1, bias=0.0, how="body", rounds=34, turns=12):
    """A reaction pattern on the square: lines `length` apart led by `lead`; bias above 0 gives more of the light, and dark dots at last. -1..1."""
    x, y = _square()
    rng = np.random.default_rng(seed)
    u = rng.normal(0, 1, (GRID, GRID))
    px = SPAN / GRID
    f = np.fft.fftfreq(GRID)[:, None], np.fft.rfftfreq(GRID)[None]
    X, Y = np.meshgrid(np.fft.fftfreq(GRID) * GRID * px, np.fft.fftfreq(GRID) * GRID * px)
    way = lead(x, y) if how == "body" else level(x, y) if how == "level" else face(x, y)
    bins = np.mod(way / np.pi * turns, turns)
    lo = np.floor(bins).astype(int) % turns
    w = bins - np.floor(bins)
    ks = []
    for i in range(turns):
        a = i * np.pi / turns
        along, across = X * np.cos(a) + Y * np.sin(a), -X * np.sin(a) + Y * np.cos(a)
        s = length / 6.3                                           # the pair of blurs below favours waves of 6.3 of these
        g = np.exp(-(along / (long * s)) ** 2 / 2 - (across / s) ** 2 / 2)
        h = np.exp(-(along / (long * s * (1.35 if long > 1.01 else 1.9))) ** 2 / 2 - (across / (1.9 * s)) ** 2 / 2)
        ks.append(np.fft.rfft2(g / g.sum() - h / h.sum()))
    del f
    for _ in range(rounds):
        F_ = np.fft.rfft2(u)
        got = np.stack([np.fft.irfft2(F_ * k, s=u.shape) for k in ks])
        v = np.take_along_axis(got, lo[None], 0)[0] * (1 - w) + np.take_along_axis(got, (lo + 1)[None] % turns, 0)[0] * w
        u = np.tanh(2.6 * v / max(v.std(), 1e-9) + bias)
    return u.astype(np.float32)


def face(x, y):
    """On the head the lines run back from the snout over the brow, and round the eye on the cheek."""
    ex, ey, _ = EYE
    round_ = np.arctan2(x - ex, -(y - ey))
    brow = np.arctan2(y + .10, x + .10) * .55
    k = step(.02, -.05, y)
    return np.where(k > .5, round_, brow)


def level(x, y):
    return .10 * np.sin(x * 9) + y * -.12


def at(field, x, y):
    """The field at places of the photograph, between its points."""
    u, v = np.clip((np.asarray(x) + .12) / SPAN * GRID - .5, 0, GRID - 1.001), np.clip((np.asarray(y) + .64) / SPAN * GRID - .5, 0, GRID - 1.001)
    i, j = v.astype(int), u.astype(int)
    a, b = v - i, u - j
    return (field[i, j] * (1 - b) + field[i, j + 1] * b) * (1 - a) + (field[i + 1, j] * (1 - b) + field[i + 1, j + 1] * b) * a


BARS = (.268, .345, .452, .556, .650, .728)                        # where the upright bars cross the middle of the disc
HALF, FAINT = .013, .42                                             # half as wide as they are; how dark the map has them, of what a look's `bars` say: the shader adds the rest


def bars(f, much):
    """The upright bars: soft, uneven, bowed a little; the eye's and the tail root's are the painter's own. planted_discus_skin.hlsl has the same places."""
    x, y, out = f.x, f.y, np.zeros(f.x.shape)
    for i, at_ in enumerate(BARS):
        xb = at_ + .006 * (1 - y * y * 7.7) - .02 * y
        wide = HALF * (1 + .22 * N.perlin(np.stack([y * 11, 0 * y + i, 0 * y], -1), 7))
        out = np.maximum(out, much[i] * (1 - step(wide * .35, wide * 1.6, np.abs(x - xb) + .0035 * f.fine + .004 * (f.each - .5))))
    return np.clip(out, 0, 1)


# ------------------------------------------------------------------------------------------------------------------------------ the paint

def paint(look):
    q = {k: hx(v) if isinstance(v, str) and v[0] == "#" else v for k, v in look.items()}
    mz = {"body": maze(q.get("scale", .036), q.get("long", 1.55), 3, q.get("light", 0.0), q.get("how", "body")), "dots": maze(.031, 1.0, 5, -1.0),
          "holes": maze(q.get("scale", .036) * .95, 1.0, 7, .95, "level"), "face": maze(.0235, 1.7, 8, -.42, "face")}

    def body(f):
        x, y, t = f.x, f.y, f.t
        rough = .55 * (f.each - .5) + .14 * f.fine
        c = mix(fill(f, q["back"]), q["flank"], step(.06, .34, t + .05 * f.soft))
        c = mix(c, q["belly"], step(.58, .86, t + .06 * f.soft))
        c = mix(c, q["breast"], step(.46, .22, x + .5 * (y + .20) + .02 * f.soft) * step(-.02, -.16, y) * .85)
        head = 1 - step(.18, .245, x + .30 * np.maximum(y + .08, 0) + .10 * np.maximum(-.12 - y, 0) + .010 * f.soft)
        c = mix(c, q["face"], head * .85)
        c = mix(c, q["net"], f.rim * q.get("netted", .30) * (1 - head) * (.5 + .5 * f.each))
        c = mix(c, q["glint"], .30 * f.spot * (1 - head) * (.5 + .5 * f.each) * q.get("shine", .6))
        # the light marks: along the back in front, and along the belly behind; or everywhere
        back = step(.12, .24, y - .10 * step(.30, .62, x)) * (1 - step(.40, .56, x + .1 * f.soft))
        rim_low = step(.075, .035, y - _low(x)) * step(.36, .52, x)
        low = np.clip(step(.15, .05, y - _low(x) + .02 * f.soft) * step(.38, .60, x), 0, 1)
        where = np.maximum(np.maximum(back * q["over"], low * q["under"]), q["all"] * (1 - .55 * step(.30, .18, np.hypot(x - .30, y + .20)))) * (1 - head)
        low_down = step(.06, -.16, y + .10 * (.5 - x) + .05 * f.soft) if q["all"] else step(.30, .60, x) * step(-.05, -.15, y)
        low_down = low_down * q["holed"]
        m = at(mz["body"], x, y) * (1 - low_down) + at(mz["holes"], x, y) * low_down            # lines above, and below them a light ground with dark dots
        p = np.stack([x, y, 0 * x], -1)
        vary = q.get("vary", 0.0) * N.perlin(p * 7, 31)                                          # no line keeps its width: broad here, thin there (031)
        gaps = q.get("breaks", 0.0) * step(.28, .58, N.perlin(p * 21, 32) + .35 * N.perlin(p * 57, 34))      # and they break
        lit = step(-.25, .35, m + 1.1 * rough + q.get("fuller", 0) * rim_low + vary) * where * (1 - gaps)
        rimmed = mix(fill(f, q["mark"]), q["mark2"], step(-.35, .45, f.soft + .8 * (f.each - .5))) * (1 - .46 * f.rim)[..., None] * (.78 + .30 * f.spot + .30 * f.each)[..., None]
        c = c * (1 - lit[..., None]) + rimmed * lit[..., None]
        red = step(.30, .85, at(mz["dots"], x, y) + rough) * np.clip(np.maximum(low * step(.46, .60, x), q["dotted"] * step(.33, .10, np.abs(np.hypot((x - .40) / .9, y + .06)))) * q["reds"], 0, 1) * (1 - head)
        c = mix(c, q["red"], red * .85)
        dark = step(.35, -.55, m + rough) * np.maximum(back * q["over"], .8 * low * q["under"]) * (1 - head)      # between the light lines, reddish brown
        c = mix(c, q["red"], dark * .55)
        # the head: its own finer lines, a gill cover edged in light
        wx, wy = x + .0050 * N.perlin(p * 38, 21), y + .0050 * N.perlin(p * 38, 22)                                  # drawn by a living hand: no line keeps its width
        some = np.maximum(q["lined"], np.maximum(step(.10, .16, y) * .9, .9 * step(.050, .075, x - EYE[0]) * step(.09, .0, np.abs(y + .01))))      # a plain face still has them on the brow and behind the eye
        lines = step(-.05, .65, at(mz["face"], wx, wy) + .5 * N.perlin(p * 60, 24) + .12 * f.fine) * step(.004, .035, np.hypot(x, y + .076)) * head * some
        ring = np.hypot(x - EYE[0], y - EYE[1]) / EYE[2]
        c = mix(c, q["mark"], lines * .80)
        c = mix(c, q["mark"], np.exp(-(((ring - 1.32) / .13) ** 2)) * .75 * step(-.3, .7, (x - EYE[0]) / EYE[2]) * step(.95, .3, np.abs(y - EYE[1]) / EYE[2]))
        c = c * (1 + .16 * f.soft * (1 - head) + .10 * step(.10, -.02, np.abs(t - .30)) * (1 - head))[..., None]      # no flank is one even colour: lighter over the back, cloudy below
        c = live(c, f, .55)
        # the bars, over all but the light marks
        on = np.clip(bars(f, [FAINT * m for m in q["bars"]]) + q.get("bold", 0) * bars(f, (0, 0, 1, 0, 0, 0)), 0, 1) * step(.20, .26, x) * step(.02, .08, t) * (1 - step(.93, .99, t))
        c = mix(c, q["dark"], on * (1 - .55 * lit) * .85)
        eye = EYE[0] + .012 + .16 * np.maximum(y, 0) ** 1.35 + .10 * np.maximum(-y - .05, 0) + .004 * f.soft      # the bar through the eye, crown to throat
        k = 1 - step(.016, .037 + .010 * step(.05, .20, y), np.abs(x - eye) + .004 * f.fine)
        c = mix(c, q["dark"], k * q["mask"] * (1 - .45 * lines))
        root = line(np.abs(x - .806 - .06 * np.abs(y + .015)), .0165, .012)
        c = mix(c, q["dark"], root * q["tailbar"])
        edge = np.minimum(step(.030, .010, _top(x) - y), 1) * step(.36, .50, x) + step(.026, .008, y - _low(x)) * step(.42, .56, x)
        c = mix(c, q["mark"], np.clip(edge, 0, 1) * step(.79, .72, x) * q["edged"] * (.15 + .75 * step(-.1, .5, at(mz["dots"], x * 1.3, y * 1.3) + rough + .35)))      # the light line inside the black band
        lips_ = np.exp(-((distance(x, y, GAPE) / .012) ** 2)) * (1 - step(.030, .045, x))
        c = mix(c, q["lips"], .6 * lips_)
        slot = np.exp(-((distance(x, y, GAPE) / .0022) ** 2)) * (1 - step(.034, .040, x))
        c = c * (1 - .75 * slot)[..., None]
        silver = q.get("pearl", .34) + .48 * lit + .16 * step(.30, .60, t) * f.spot * (1 - head)      # a discus's whole flank is pearled; its light lines are silvered most
        height = .0030 * np.exp(-(((distance(x, y, GAPE) - .0085) / .0060) ** 2)) * (1 - step(.028, .042, x)) - .0018 * slot
        brow = np.exp(-(((ring - 1.34) / .20) ** 2)) * step(-.4, .8, (y - EYE[1]) / EYE[2])
        return Skin(c, rough=.40 + .10 * f.rim - .06 * lit, metal=np.clip(silver * q.get("shine", 1.0), 0, .9) * (1 - .8 * on) * (1 - .9 * k * q["mask"]), height=height + .0022 * brow)

    def fin(part, f):
        """Top and bottom fins. a: 0 in front .. 1 behind, along the foot (the tool hands it on as `spot`); t: 0 at the foot .. 1 at the edge; off: 0 on a ray .. 1 between."""
        a, t, off = f.spot, f.t, f.edge
        up = part == "dorsal"
        spiny, spines, soft = (.40, 10, 30) if up else (.34, 8, 28)                 # as shape() has them
        ray = np.where(a < spiny, a / spiny * spines, spines + (a - spiny) / (1 - spiny) * soft)
        odd = N._cellhash(np.stack([np.floor(ray + .5), 0 * ray + (3 if up else 4), 0 * ray], -1).astype(np.int64), 11)
        c = mix(fill(f, q["fin"]), .6 * q["finlight"] + .4 * hx("#C2C4AE"), step(.35, .85, t))
        # in front: light streaks that lie along the spines, reddish between
        reach = .55 + .35 * odd[..., 0]
        streak = (1 - step(.34, .62, off + .16 * (odd[..., 1] - .5))) * step(.10, .26, t) * (1 - step(reach, reach + .14, t))
        front = 1 - step(.70, .92, a) if up else 1 - step(.78, .97, a)
        between = step(.45, .80, off) * step(.06, .2, t)
        c = mix(c, q["red"], between * front * q["finred"])
        c = mix(c, q["mark"], streak * front * q["streaked"])
        # spots, behind, where the skin is clear
        spots = step(.15, .55, N.perlin(np.stack([f.x * 46, f.y * 46, 0 * t], -1), 17)) * step(.62, .80, a) * step(.25, .42, t)
        c = mix(c, q["spot"], spots * .85)
        # the black band along the foot, narrow in front and broad behind
        wide = .10 + q["broad"] * step(.34, .66, a) * (1 - .25 * step(.85, 1.0, a))
        band = (1 - step(wide * .80, wide * 1.10 + .02, t + .05 * f.soft + .05 * (odd[..., 2] - .5))) * step(.26, .42, a)
        c = mix(c, q["dark"], band * q["banded"])
        c = mix(c, q["mark"], band * streak * .05 * front * q["streaked"])
        lines = 0.0
        if q.get("finlines"):                                                                    # the body's lines run on into the fin's foot (031)
            lines = step(-.15, .45, at(mz["body"], f.x, f.y) + .9 * (f.each - .5) - .5 * step(.25, .60, t)) * step(.03, .08, t) * (1 - step(.38, .62, t + .1 * f.soft)) * q["finlines"]
            c = mix(c, q["mark"], lines * (.55 + .4 * front) * .9)
        # the edge
        rim = step(.80, .93, t + .03 * f.soft) * step(.12, .30, a) * (1 - step(.62, .82, a))
        c = mix(c, q["hem"], rim * q["hemmed"] * (1.0 if up else .5))
        foot = 1 - step(.02, .20, t)
        c = mix(c, q["back"] if up else q["belly"], foot * (1 - band) * .8)
        return Skin(live(c, f, .5), rough=.42, metal=.18 * streak * front + .45 * lines)

    def colour(part, f):
        if part == "body":
            return body(f)
        if part in ("dorsal", "anal"):
            return fin(part, f)
        if part == "tail":
            c = mix(fill(f, .45 * q["finlight"] + .55 * hx("#C9CCBC")), q["tail"], step(.62, .12, f.t))       # clear glass with a little of the body's colour at its root
            c = mix(c, .5 * q["fin"] + .5 * hx("#A8A890"), .5 * f.rim)
            c = mix(c, q["dark"], (1 - step(.12, .20, f.t + .03 * f.soft)) * q["tailbar"] * .9)
            c = mix(c, q["spot"], .45 * step(.2, .6, N.perlin(np.stack([f.x * 52, f.y * 52, 0 * f.t], -1), 23)) * step(.25, .4, f.t))
            return Skin(c, rough=.42)
        if part == "pelvic":
            c = mix(fill(f, q["thread"]), q["red"] * .7, step(.32, .12, np.abs(f.spot * 4 - np.floor(f.spot * 4) - .5)) * step(1.0, .5, f.t))
            c = mix(c, q["mark"], step(.18, .36, np.abs(f.spot * 4 - np.floor(f.spot * 4) - .5)) * step(.92, .45, f.t + .25 * f.spot) * .9)
            return Skin(c, rough=.42)
        c = mix(fill(f, .5 * q["finlight"] + .5 * q["flank"]), q["breast"], step(.35, .02, f.t) * .8)      # the side fins: clear, warm at the root
        return Skin(c, rough=.40)
    return colour


@lru_cache(None)
def _flesh():
    return Body(shape())


def _top(x):
    return _flesh().top(np.clip(x, 0, .835))


def _low(x):
    return _flesh().bottom(np.clip(x, 0, .835))


COMMON = dict(broad=.32, mark2="#A6C8A0", holed=1.0, dark="#15120F", lips="#C98A4A", lined=1.0, mask=1.0, tailbar=1.0, banded=1.0, streaked=1.0, edged=.9)
GREEN = dict(COMMON, lined=.10, back="#7C6A24", flank="#93882F", belly="#A08A30", breast="#B8782A", face="#A98A30", net="#5E5518", glint="#C2C46A", mark="#7CD2CC", red="#7E2A16", over=1.0, under=1.0, all=0.0, dotted=.35,
             reds=1.0, bars=(.55, .9, 1.0, .95, .85, .6), fuller=.55, fin="#8E7B32", finlight="#B4A25A", finred=.75, spot="#9A3A1E", hem="#B8331A", hemmed=.95, tail="#A89848", thread="#C4502A", light=.10)
BROWN = dict(COMMON, back="#8A5424", flank="#B87434", belly="#B9602A", breast="#A84E22", face="#B9843C", net="#7A4418", glint="#DDA45C", mark="#C2D2A8", red="#8A2E14", over=.35, under=.12, all=0.0, dotted=0.0,
             reds=.35, bars=(.6, .8, .9, .85, .8, .6), fin="#7E6A38", finlight="#B49A5E", finred=.30, spot="#A86A34", hem="#B23A1A", hemmed=.8, tail="#A88A50", thread="#C2401E", streaked=.45, edged=.75, lined=.45,
             light=-.2, broad=.27)
BLUE = dict(COMMON, back="#6E3A1E", flank="#7E4622", belly="#8A4E22", breast="#A8702A", face="#86582A", net="#4A2A14", glint="#A8743E", mark="#7FC2AE", mark2="#B4BE8C", red="#7E2A14", over=1.0, under=1.0, all=.92, dotted=.8,
            reds=.75, bars=(.5, .8, .9, .9, .8, .5), fuller=.7, scale=.029, broad=.36, vary=.55, breaks=.5, finlines=1.0, fin="#7A4A24", finlight="#B0793A", finred=.7, spot="#C8C49A", hem="#A83E1A", hemmed=.9, tail="#8A8440", thread="#B87A34", light=.12)
BARRED = dict(COMMON, back="#7C6468", flank="#A48C94", belly="#A89AA0", breast="#A68478", face="#B08A5C", net="#6E545C", glint="#D2C2CC", mark="#A9C4C6", mark2="#C6BCC4", red="#8E5230", over=0.0, under=.55, all=.55, dotted=0.0,
              reds=0.0, banded=.75, bars=(.75, .75, .9, .75, .75, .7), bold=.8, scale=.025, long=1.7, broad=.20, how="level", light=.10, holed=0.0, fin="#8A7446", finlight="#C2A24C", finred=.55, spot="#E4DFC4", hem="#B4922E", hemmed=.4, tail="#B0A47C",
              thread="#8A2C1A", lined=.8, streaked=.7, fine=.9)


def _look(name, q):
    def recipe():
        return shape(), paint(q), iris("#2A0E08", "#6A1F12", "#240D08", streaks=.45)
    recipe.__name__ = recipe.__qualname__ = f"discus_{name}"
    return recipe


ROW = next(r for r in json.loads(SCENE.read_text())["species"] if r["name"] == "discus")["body"]      # the scene's own row: the drawn fish moves by the numbers that push it
CLEAR = {"pectoral": .10, "tail": lambda t: 1 - .66 * step(.10, .60, t), "dorsal": lambda t: 1 - .50 * step(.66, .98, t), "anal": lambda t: 1 - .50 * step(.62, .97, t), "pelvic": .9}
_kind = lambda name, q: Kind(_look(name, q), **from_row(ROW), length=.16, sheen=(1.0, .18, .55, 1.0), clear=CLEAR, size=1024)      # noqa: E731
green, brown, blue, barred = (_kind(n, q) for n, q in (("green", GREEN), ("brown", BROWN), ("blue", BLUE), ("barred", BARRED)))
PAINT = {"green": GREEN, "brown": BROWN, "blue": BLUE, "barred": BARRED}
LOOKS = {"green": green, "brown": brown, "blue": blue, "barred": barred}


# ---------------------------------------------------------------------------------------------------------------------- how it is moved

def clearer(fish, most=.74, across=9):
    """Fins one sees through: the shared tool leaves every ray of a clear fin solid, and it reads as a comb. Where the fin about a ray is clear, the ray lets light by too."""
    from scipy.ndimage import uniform_filter
    a = fish.maps["base"][..., 3].astype(np.float32) / 255
    about = uniform_filter(a, across)
    k = most + (1 - most) * step(.60, .97, about)
    base = fish.maps["base"].copy()
    base[..., 3] = np.rint(np.where(a > 0, np.maximum(a * k, 1 / 255), 0) * 255)
    out = copy.copy(fish)
    out.maps = {**fish.maps, "base": base}
    return out


@lru_cache(None)
def build(name):
    """A look, ready to draw or write."""
    return clearer(F.build(LOOKS[name]))


def cubics():
    """The flesh's outline under the two long fins, behind the ripple's start: a + s (b + s (c + s d)), for the shader."""
    x = np.linspace(.20, .80, 40)
    return {n: tuple(round(float(q), 5) for q in np.polyfit(x, f(x), 3)[::-1]) for n, f in (("Back", _top), ("Belly", _low))}


def own_numbers(name):
    """The vectors of planted_discus_move.hlsl and planted_discus_skin.hlsl for a look."""
    q, b = PAINT[name], BARS
    return {**cubics(), "Lines0": (*b[:3], HALF), "Lines1": (*b[3:], PIVOT), "Much0": (*q["bars"][:3], 0.0), "Much1": (*q["bars"][3:], 0.0)}


def shaders(name, raised=.6, press=0.0, dark=.35):
    """scene_fish.picture's `runs` for a look: fins_move.hlsl and fish_skin.hlsl with this view's own pieces in them, run as they stand."""
    from aquarium.tools.shader_run import compiled, text
    own = lambda n: text(f"planted_discus_{n}")      # noqa: E731
    v = own_numbers(name)
    move = compiled(text("fins_move", OWN=own("move")), {**F.MOVE_IN, "VC": 3, "Raised": 1, "Press": 1, "Back": 4, "Belly": 4}, {"Turned": 4})
    code = text("fins_tank_water", "fish_skin")
    for a, b in (("max(fwidth(LP.x), fwidth(LP.z))", "Wide"), ("Parameters.TangentToWorld", "TBN"), ("Parameters.TwoSidedSign", "1.0"), ("float3 orm = ", own("skin") + "\nfloat3 orm = ")):
        assert a in code, a
        code = code.replace(a, b, 1)
    skin = compiled(code, {**F.SKIN_IN, "Bars": 1, "Flat": 3, "Lines0": 4, "Lines1": 4, "Much0": 4, "Much1": 4}, F.SKIN_OUT, ["BaseTex", "NormalTex", "OrmTex"])
    scale = F.build(LOOKS[name]).numbers["Scales"][0]
    return {"move": lambda **k: move(**k, VC=(0, 0, 0), Raised=raised, Press=press, Back=v["Back"], Belly=v["Belly"]),
            "skin": lambda **k: skin(**k, Bars=dark, Flat=np.asarray(k["LP"]) / scale, **{n: v[n] for n in ("Lines0", "Lines1", "Much0", "Much1")})}
