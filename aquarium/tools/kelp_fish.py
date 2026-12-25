"""The kelp forest's seven fish: six that hover on their side fins (blacksmith, surfperch, senorita, blue rockfish, garibaldi, gopher rockfish) and the leopard
shark. One recipe for each, in the platform's words (aquarium/tools/scene_fish.py makes mesh, maps and material numbers of them); this file is their outlines and
their paint. Each outline was measured on one side-on photograph laid on a grid of body lengths (`GRID`: which, and how it was laid; credits in the folder's
rows.json). The stroke and the side fins' numbers are the scene rows' own (aquarium/scene/kelp.json): the drawn fish swims by the numbers that push it.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_fish look OUT.jpg [kind ...]        # each beside its photograph, from five sides
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_fish sides OUT.jpg [kind ...]       # life size, at the glass and 2 and 6 m behind it
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_fish outlines                       # the drawn outlines into the scene's rows: what pushes the water is what is seen
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_fish cards OUT.jpg                  # all eight beside their photographs, for the contact picture
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_fish write                          # meshes, maps and numbers into <workspace>/assets/kelp/
"""
from __future__ import annotations

import json
import re
import sys

import numpy as np

from aquarium.service.world import base
from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, tail
from aquarium.tools.assets_fish_shape import Fin, Paired, Shape, distance, inside
from aquarium.tools.assets_surface import Skin
from aquarium.tools.common import workspace

step = N.smoothstep
# kind: the photograph under <workspace>/assets/kelp/references/, "!" mirrored; the snout and the middle of the tail's end on it, in hundredths of its width; half the height shown
GRID = {"blacksmith": ("photos/blacksmith-043.jpg!", 23, 52.5, 84.5, 34, .28), "perch": ("animals/surfperch/005.jpg", 14, 39.5, 93, 37.8, .30),
        "senorita": ("animals/senorita/024.jpg!", 6, 21.3, 95.5, 30.5, .18), "rockfish": ("animals/rockfish/038.jpg", 4, 42, 98, 38.5, .26),
        "garibaldi": ("photos/garibaldi-034.jpg!", 16, 37.5, 95, 43, .30), "gopher": ("animals/gopher/025.jpg!", 10, 51.5, 95, 36, .32),
        "shark": ("photos/shark-128.jpg!", 7.2, 33, 97, 38.7, .17)}


def grown(k, base, rays):
    """A side fin's margin `k` times as far from its root: the generator folds a fin that stands out, and the photographs show it folded."""
    x, y = (base[0][0] + base[1][0]) / 2, (base[0][1] + base[1][1]) / 2
    return base, [(x + k * (a - x), y + k * (b - y)) for a, b in rays]


def between(x, pts):
    p = np.asarray(pts, float)
    return np.interp(x, p[:, 0], p[:, 1])


def cloud(f, size, seed, stretch=1.0):
    """Soft blotches `size` body lengths across, about -1..1."""
    p = np.stack([f.x / size / stretch, f.y / size, 0 * f.x + seed], -1)
    return N.fbm(p, 3, seed)


def dots(f, size, seed, jitter=.8, stretch=1.0):
    """Distance to the nearest of scattered points `size` apart, 0 at one."""
    return N.cells(f.x / size / stretch, f.y / size, seed, jitter)[0]


# ---------------------------------------------------------------------------------------------------------------- blacksmith, Chromis punctipinnis

def blacksmith():
    s = Shape(
        top=[(0, -.0110), (.006, .004), (.02, .022), (.05, .052), (.08, .084), (.12, .116), (.2, .147), (.3, .157), (.4, .150), (.5, .128), (.6, .096), (.7, .060), (.76, .038), (.80, .034), (.83, .036)],
        bottom=[(0, -.0130), (.006, -.028), (.02, -.042), (.05, -.068), (.1, -.110), (.15, -.133), (.2, -.145), (.3, -.153), (.4, -.150), (.5, -.136), (.6, -.112), (.68, -.080), (.76, -.055), (.83, -.052)],
        width=[(0, .0015), (.006, .014), (.02, .026), (.06, .045), (.12, .062), (.2, .073), (.3, .076), (.42, .068), (.55, .050), (.68, .030), (.78, .016), (.83, .010)],
        eye=(.070, .012, .025),
        dorsal=[Fin([(.235, .25, .160), (.27, .30, .176), (.35, .39, .180), (.45, .50, .168), (.55, .61, .146), (.62, .70, .128), (.66, .775, .108), (.69, .785, .083), (.715, .76, .058)], spines=13, spiny=.66, soft=11, notch=.16)],
        anal=[Fin([(.53, .56, -.158), (.57, .63, -.176), (.62, .72, -.155), (.67, .765, -.115), (.715, .755, -.075)], spines=2, spiny=.2, soft=11)],
        tail=tail([(0, .985, .082), (0, 1.0, .072), (0, .96, .045), (0, .915, .005), (0, .905, -.015), (0, .92, -.045), (0, .965, -.085), (0, .99, -.107), (0, .97, -.110)], soft=17, bow=.02),
        pectoral=Paired(*grown(1.3, ((.215, -.030), (.222, -.075)), [(.345, .0), (.385, -.030), (.385, -.075), (.350, -.110), (.300, -.130)]), out=30, soft=17),
        pelvic=Paired(((.25, -.145), (.28, -.150)), [(.425, -.200), (.405, -.208), (.365, -.196), (.335, -.178)], out=18, soft=5),
        gill=(.205, -.010, .100, .040), mouth=(.045, -.032), scale=.0225, scaled_from=.13, detail=1.4)
    back, slate, belly, pale, black = hx("#12161C"), hx("#222B36"), hx("#3E4A55"), hx("#5F6F7C"), hx("#040506")

    def colour(part, f):
        x, y = f.x, f.y
        spots = 1 - step(.18, .32, dots(f, .0145, 3) + .10 * f.fine)
        if part == "body":
            c = mix(fill(f, back), slate, step(.05, .42, f.t + .06 * f.soft))
            c = mix(c, belly, step(.58, .98, f.t + .07 * f.soft) * .75)
            c = mix(c, pale, .20 * f.spot * step(.18, .4, f.t))
            c = mix(c, back, .40 * f.rim)
            c = mix(c, black, spots * step(.50, .72, x + .10 * (.5 - f.t)) * step(.62, .30, f.t) * .85)          # its name: the back half finely spotted
            c = mix(c, back * .6, line(np.hypot(x - .205, y + .045), .020, .016) * .8)                            # the dark root of the side fin
            c = mix(c, hx("#46566A"), step(.10, .02, x) * .25)
            return Skin(live(c, f, .5), rough=.42 + .10 * f.rim, metal=.16 * step(.25, .8, f.t))
        c = mix(fill(f, slate), back, .5)
        if part in ("dorsal", "tail"):
            far = step(.35, .9, f.t if part == "dorsal" else (x - .83) / .17)
            c = mix(c, hx("#9FB08A"), far * (.75 if part == "tail" else .25))
            c = mix(c, black, spots * (.8 if part == "tail" else .6 * step(.5, .65, x)))
        elif part == "pectoral":
            c = mix(fill(f, hx("#9AA6A8")), back, (1 - step(.0, .16, f.t)) * .8)
        return Skin(live(c, f, .4), rough=.46)
    return s, colour, iris("#8C8A74", "#2C343C", "#0C1014", streaks=.25)


# ---------------------------------------------------------------------------------------------------------------- black surfperch, Embiotoca jacksoni

def perch():
    s = Shape(
        top=[(0, .0030), (.006, .015), (.02, .032), (.05, .062), (.08, .098), (.12, .137), (.17, .172), (.22, .196), (.3, .206), (.38, .200), (.46, .174), (.52, .142), (.58, .108), (.62, .083), (.68, .066), (.74, .065), (.79, .078)],
        bottom=[(0, .0010), (.006, -.018), (.02, -.034), (.05, -.048), (.1, -.078), (.15, -.104), (.2, -.128), (.26, -.150), (.32, -.160), (.4, -.163), (.46, -.162), (.52, -.150), (.58, -.116), (.63, -.082), (.68, -.067), (.73, -.068), (.79, -.082)],
        width=[(0, .0015), (.006, .014), (.02, .026), (.05, .040), (.1, .055), (.2, .068), (.3, .070), (.42, .062), (.54, .044), (.66, .024), (.74, .015), (.79, .010)],
        eye=(.072, .022, .030),
        dorsal=[Fin([(.235, .240, .232), (.26, .275, .262), (.30, .330, .282), (.36, .405, .278), (.42, .485, .290), (.47, .545, .276), (.52, .605, .232), (.56, .635, .183), (.59, .648, .140), (.615, .655, .100), (.625, .640, .086)], spines=10, spiny=.46, soft=21, notch=.18)],
        anal=[Fin([(.455, .462, -.180), (.48, .505, -.202), (.52, .545, -.214), (.56, .610, -.180), (.60, .655, -.142), (.63, .668, -.104), (.645, .652, -.083)], spines=3, spiny=.15, soft=25)],
        tail=tail([(0, .975, .126), (0, 1.0, .118), (0, .955, .07), (0, .912, .025), (0, .902, 0), (0, .917, -.03), (0, .950, -.07), (0, .965, -.108), (0, .93, -.118)], soft=17),
        pectoral=Paired(*grown(1.35, ((.205, -.028), (.215, -.062)), [(.37, .005), (.40, -.020), (.395, -.060), (.35, -.105), (.295, -.125)]), out=30, soft=20),
        pelvic=Paired(((.28, -.157), (.31, -.160)), [(.430, -.215), (.405, -.228), (.365, -.220), (.345, -.195)], out=16, soft=5),
        gill=(.192, -.005, .105, .045), mouth=(.045, -.020), scale=.0205, scaled_from=.12, detail=1.4)
    back, brown, gold, belly, dark = hx("#3E2A1A"), hx("#6A4826"), hx("#9A7440"), hx("#A5814A"), hx("#20160E")
    BARS = ((.275, .020), (.345, .021), (.415, .021), (.485, .020), (.555, .018), (.625, .016), (.690, .014))

    def colour(part, f):
        x, y = f.x, f.y
        if part == "body":
            glint = (1 - step(.12, .36, dots(f, .0150, 5, .45))) * step(.13, .19, x) * step(.80, .74, x)                                                        # one small round light on a scale, as the photograph has them
            c = mix(fill(f, back), brown, step(.05, .35, f.t + .05 * f.soft))
            c = mix(c, belly, step(.62, .98, f.t + .06 * f.soft) * .8)
            bars = sum(line(np.abs(x + .05 * (y - .02) - b + .006 * f.soft), w, .012) for b, w in BARS) * step(.95, .72, f.t) * step(.03, .12, f.t)
            c = mix(c, dark, np.clip(bars, 0, 1) * .45)
            c = mix(c, hx("#9DB9C8"), .48 * glint * (.10 + .90 * f.each) * step(.16, .24, x) * step(.80, .60, f.t) * step(.70, .5, x))        # a blue glint on each scale of the flank
            c = mix(c, hx("#E4DCC0"), .62 * glint * (.10 + .90 * f.each) * step(.46, .24, f.t))
            c = mix(c, back, .30 * f.rim)
            c = mix(c, hx("#C98A48"), (1 - step(.02, .055, x)) * .8)                                                 # its thick brown lips
            c = mix(c, dark, line(distance(x, y, [(.050, -.022), (.085, -.045)]), .007, .008) * .55)                  # a moustache
            c = mix(c, gold, line(np.abs(np.hypot(x - .145, y - .02) - .06), .016, .02) * .22)
            return Skin(live(c, f, .5), rough=.38 + .10 * f.rim, metal=.22 * step(.15, .5, f.t))
        c = mix(fill(f, hx("#6A3A2A")), hx("#8E5A40"), step(.1, .9, f.t) * .6)
        if part == "tail":
            c = mix(fill(f, brown), hx("#A08A62"), step(.79, .92, x) * .7)
        elif part == "anal":
            c = mix(mix(fill(f, brown), hx("#7FA6B8"), line(np.abs(f.t - .16), .07, .06) * .7), hx("#8C7A5A"), step(.4, 1, f.t) * .6)       # the blue line along its foot
        elif part == "pectoral":
            c = mix(fill(f, hx("#B08A5A")), dark, (1 - step(.0, .12, f.t)) * .6)
        elif part == "pelvic":
            c = fill(f, hx("#4A3222"))
        return Skin(live(c, f, .4), rough=.45)
    return s, colour, iris("#C8703A", "#3A2A20", "#1A1210", streaks=.20)


# ---------------------------------------------------------------------------------------------------------------- senorita, Oxyjulis californica

def senorita():
    s = Shape(
        top=[(0, .0015), (.006, .010), (.02, .025), (.05, .048), (.1, .073), (.15, .094), (.2, .108), (.3, .124), (.4, .126), (.5, .118), (.6, .105), (.7, .089), (.78, .073), (.84, .070)],
        bottom=[(0, -.0005), (.006, -.010), (.02, -.022), (.05, -.040), (.1, -.062), (.15, -.075), (.2, -.083), (.3, -.088), (.4, -.085), (.5, -.076), (.6, -.066), (.7, -.054), (.78, -.044), (.84, -.044)],
        width=[(0, .0015), (.006, .010), (.02, .020), (.06, .036), (.12, .048), (.2, .056), (.3, .059), (.45, .054), (.6, .042), (.72, .028), (.80, .018), (.84, .012)],
        eye=(.061, .018, .0170),
        dorsal=[Fin([(.21, .225, .128), (.26, .29, .150), (.4, .43, .157), (.55, .59, .146), (.68, .73, .124), (.74, .785, .104), (.765, .785, .081)], spines=9, spiny=.45, soft=13, notch=.08)],
        anal=[Fin([(.43, .45, -.096), (.47, .50, -.112), (.6, .64, -.097), (.70, .745, -.078), (.745, .775, -.056)], spines=3, spiny=.15, soft=13)],
        tail=tail([(0, .95, .058), (0, .985, .040), (0, .995, .014), (0, 1.0, -.010), (0, .995, -.034), (0, .978, -.048), (0, .94, -.052)], soft=15),
        pectoral=Paired(*grown(1.3, ((.175, .012), (.195, -.028)), [(.275, .060), (.320, .035), (.335, -.005), (.315, -.040), (.275, -.055)]), out=34, soft=12),
        pelvic=Paired(((.205, -.080), (.23, -.084)), [(.31, -.112), (.30, -.119), (.27, -.112), (.255, -.102)], out=14, soft=5),
        gill=(.160, -.005, .072, .030), mouth=(.022, -.012), scale=.0270, scaled_from=.13, detail=1.3)
    back, orange, amber, cream, black = hx("#59351C"), hx("#96542A"), hx("#BE8042"), hx("#DDD2CE"), hx("#0D0B0E")

    def colour(part, f):
        x, y = f.x, f.y
        if part == "body":
            c = mix(fill(f, back), orange, step(.02, .26, f.t + .05 * f.soft))
            c = mix(c, amber, line(np.abs(y - between(x, [(.12, .030), (.3, .042), (.5, .036), (.84, .018)])), .006, .012) * .6)       # a paler thread along the flank
            low = between(x, [(0, -.040), (.10, -.040), (.16, -.026), (.4, -.026), (.6, -.022), (.84, -.012)])
            c = mix(c, cream, step(low + .012, low - .014, y + .006 * f.soft + .006 * (f.each - .5)))
            c = mix(c, back, .28 * f.rim * step(.7, .4, f.t))
            c = mix(c, hx("#8C5A30"), .35 * line(np.abs(y - between(x, [(0, -.004), (.05, .014), (.16, .012)])), .005, .006) * (1 - step(.14, .18, x)))    # a thin line through the eye
            c = mix(c, black, np.clip(line(np.hypot((x - .855) / .9, y - .012), .056, .010) * step(.822, .838, x), 0, 1))        # the great spot on its tail's root
            return Skin(live(c, f, .4), rough=.36 + .08 * f.rim, metal=.12 + .20 * step(low + .01, low - .01, y))
        c = fill(f, hx("#C9A27A"))
        if part == "tail":
            c = mix(fill(f, hx("#B9C2CC")), black, line(np.hypot((x - .855) / 1.15, (y - .010) * .85), .050, .010))
        elif part == "pectoral":
            c = mix(fill(f, hx("#D8C49A")), hx("#E0A828"), 1 - step(.0, .16, f.t))
            c = mix(c, black, (1 - step(.0, .05, f.t)) * .7)
        elif part == "dorsal":
            c = mix(fill(f, orange), hx("#8FA0B8"), step(.35, .9, f.t) * .7)
        elif part == "anal":
            c = mix(fill(f, hx("#D89A40")), hx("#B8C0CC"), step(.3, .7, f.t))
        return Skin(live(c, f, .4), rough=.42)
    return s, colour, iris("#F0C040", "#8E6A20", "#3A2A12", streaks=.30)


# ---------------------------------------------------------------------------------------------------------------- blue rockfish, Sebastes mystinus

def rockfish():
    s = Shape(
        top=[(0, .0010), (.006, .015), (.02, .036), (.05, .066), (.08, .090), (.12, .115), (.18, .145), (.24, .167), (.3, .177), (.4, .175), (.5, .158), (.58, .138), (.65, .104), (.72, .058), (.78, .025), (.82, .018), (.86, .026)],
        bottom=[(0, -.0010), (.006, -.018), (.02, -.035), (.06, -.055), (.1, -.066), (.15, -.078), (.2, -.090), (.3, -.108), (.4, -.107), (.5, -.102), (.58, -.103), (.64, -.094), (.7, -.079), (.76, -.067), (.82, -.068), (.86, -.078)],
        width=[(0, .0015), (.006, .014), (.02, .028), (.06, .050), (.12, .070), (.2, .083), (.3, .086), (.42, .078), (.55, .060), (.68, .036), (.78, .020), (.86, .011)],
        eye=(.088, .056, .0265),
        dorsal=[Fin([(.275, .285, .180), (.30, .325, .212), (.34, .365, .230), (.38, .405, .234), (.43, .460, .228), (.48, .510, .212), (.53, .560, .184), (.57, .590, .160), (.60, .635, .172), (.63, .690, .182), (.665, .745, .140), (.70, .785, .075), (.725, .775, .036)],
                    spines=13, spiny=.64, soft=15, notch=.24)],
        anal=[Fin([(.57, .60, -.132), (.60, .655, -.162), (.63, .720, -.172), (.67, .745, -.128), (.71, .750, -.072)], spines=3, spiny=.30, soft=9)],
        tail=tail([(0, .985, .100), (0, .992, .085), (0, .985, .03), (0, .975, -.01), (0, .976, -.045), (0, .988, -.080), (0, 1.0, -.108), (0, .970, -.112)], soft=17),
        pectoral=Paired(*grown(1.12, ((.265, .005), (.285, -.065)), [(.435, .015), (.485, -.020), (.500, -.060), (.475, -.095), (.405, -.118)]), out=36, soft=18),
        pelvic=Paired(((.30, -.107), (.335, -.108)), [(.425, -.195), (.445, -.180), (.435, -.150), (.415, -.125)], out=18, soft=5),
        gill=(.245, -.005, .110, .045), mouth=(.088, -.040), scale=.0125, scaled_from=.12, detail=1.4, stretch=1.2)
    black, blue, slate, pale = hx("#121417"), hx("#272E37"), hx("#4A5058"), hx("#96978A")

    def colour(part, f):
        x, y = f.x, f.y
        blot = .7 * cloud(f, .050, 4, 1.7) + .8 * cloud(f, .017, 7, 1.5) + .45 * cloud(f, .008, 8, 1.3)
        if part == "body":
            c = mix(fill(f, black), blue, step(.08, .42, f.t + .08 * f.soft))
            c = mix(c, slate, step(.45, .85, f.t + .06 * f.soft) * .85)
            c = mix(c, pale, step(-.05, .50, blot) * step(.10, .42, f.t) * step(.16, .30, x) * .66)               # marbled, pale on dark
            c = mix(c, pale, step(.86, 1.0, f.t) * .55)
            c = mix(c, black, step(.05, .45, -blot) * step(.20, .32, x) * .70)
            for a, b in (((.105, .035), (.205, -.020)), ((.095, .025), (.165, -.055)), ((.110, .062), (.215, .050))):       # dark bands that run back from the eye
                c = mix(c, black, line(distance(x, y, [a, b]), .010, .012) * .60)
            c = mix(c, blue, .25 * f.rim)
            return Skin(live(c, f, .6), rough=.44 + .06 * f.rim, metal=.12 * step(.3, .8, f.t))
        c = mix(fill(f, black), blue, .55 + .35 * f.soft)
        if part == "dorsal":
            c = mix(c, slate, step(.62, .5, x) * step(.2, .8, f.t) * .5)
        if part == "pectoral":
            c = mix(c, slate, step(.1, .7, f.t) * .45)
        return Skin(live(c, f, .5), rough=.46)
    return s, colour, iris("#A8A48C", "#2C3038", "#12161C", streaks=.2)


# ---------------------------------------------------------------------------------------------------------------- garibaldi, Hypsypops rubicundus

def garibaldi():
    s = Shape(
        top=[(0, .0010), (.006, .015), (.02, .036), (.04, .066), (.07, .112), (.1, .150), (.14, .183), (.2, .203), (.28, .211), (.36, .212), (.45, .202), (.55, .172), (.62, .130), (.68, .090), (.73, .075), (.78, .078)],
        bottom=[(0, -.0010), (.006, -.014), (.02, -.032), (.05, -.055), (.1, -.088), (.15, -.115), (.2, -.137), (.3, -.155), (.4, -.155), (.5, -.136), (.58, -.106), (.64, -.062), (.69, -.044), (.74, -.040), (.78, -.048)],
        width=[(0, .0015), (.006, .016), (.02, .030), (.06, .054), (.12, .074), (.2, .086), (.3, .089), (.42, .080), (.54, .060), (.66, .034), (.74, .018), (.78, .012)],
        eye=(.089, .027, .0215),
        dorsal=[Fin([(.19, .205, .220), (.23, .260, .240), (.3, .340, .250), (.4, .440, .245), (.5, .555, .222), (.57, .670, .214), (.62, .790, .197), (.655, .835, .172), (.68, .765, .118), (.70, .715, .090)], spines=12, spiny=.62, soft=15, notch=.12)],
        anal=[Fin([(.53, .56, -.130), (.56, .65, -.146), (.59, .72, -.164), (.63, .775, -.158), (.655, .745, -.100), (.67, .70, -.056)], spines=2, spiny=.12, soft=13)],
        tail=tail([(0, .945, .104), (0, .978, .092), (0, .995, .055), (0, .985, .012), (0, .940, -.020), (0, .925, -.032), (0, .945, -.052), (0, .988, -.080), (0, .998, -.115), (0, .965, -.142), (0, .92, -.140)], soft=17, bow=.03),
        pectoral=Paired(*grown(1.15, ((.235, -.055), (.262, -.100)), [(.385, -.020), (.430, -.050), (.440, -.100), (.405, -.155), (.345, -.180)]), out=32, soft=20),
        pelvic=Paired(((.26, -.150), (.30, -.155)), [(.475, -.195), (.450, -.210), (.405, -.200), (.365, -.180)], out=18, soft=5),
        gill=(.205, -.020, .110, .050), mouth=(.040, -.028), scale=.0310, scaled_from=.13, detail=1.4)
    orange, deep, gold = hx("#FF7208"), hx("#F85606"), hx("#FF9A2A")

    def colour(part, f):
        x, y = f.x, f.y
        c = mix(fill(f, deep), orange, step(.0, .35, f.t + .05 * f.soft)) if part == "body" else fill(f, orange)
        if part == "body":
            c = mix(c, gold, step(.30, .75, f.t + .10 * f.soft) * .45)
            c = mix(c, deep, .08 * f.rim)
            c = mix(c, gold, .10 * f.spot)
            c = mix(c, hx("#F0A030"), (1 - step(.015, .06, x)) * .5)
            c = mix(c, deep, (line(np.abs(y - between(x, [(.05, .078), (.12, .108), (.20, .098)])), .004, .010) * step(.05, .08, x) * (1 - step(.16, .20, x))) * .55)       # the folds over the brow
            return Skin(live(c, f, .35), rough=.44 + .06 * f.rim)
        c = mix(c, gold, line(np.abs(N.perlin(np.stack([x * 60, y * 60, 0 * x], -1), 3)), .10, .10) * .25)
        c = mix(c, gold, .35)
        c = mix(c, deep, step(.7, 1.0, f.t) * .45)
        return Skin(live(c, f, .4), rough=.46)
    return s, colour, iris("#E9E4D4", "#B9B4A2", "#6E6A5C", streaks=.20)


# ---------------------------------------------------------------------------------------------------------------- gopher rockfish, Sebastes carnatus

FLESH = [                                       # its pale patches, as the photograph has them
    [(.345, .185), (.365, .160), (.415, .145), (.420, .165), (.390, .185), (.375, .215), (.350, .215)], [(.485, .180), (.500, .150), (.525, .138), (.515, .165), (.510, .185)],
    [(.605, .150), (.625, .165), (.640, .145), (.630, .095), (.612, .110)], [(.535, .095), (.560, .085), (.570, .055), (.545, .050), (.532, .070)],
    [(.355, .060), (.385, .070), (.420, .010), (.435, -.035), (.400, -.040), (.375, -.010)], [(.450, .010), (.480, .030), (.540, .020), (.560, -.010), (.530, -.030), (.480, -.025)],
    [(.235, -.030), (.290, -.020), (.340, .015), (.370, .035), (.350, -.010), (.315, -.070), (.290, -.075), (.255, -.045)], [(.200, .070), (.235, .080), (.270, .100), (.245, .055), (.230, .010), (.205, .035)],
    [(.245, .045), (.290, .050), (.300, .030), (.260, .022)], [(.215, .140), (.245, .125), (.240, .100), (.220, .110)], [(.150, -.040), (.200, -.045), (.265, -.085), (.255, -.100), (.200, -.080), (.155, -.055)],
    [(.120, -.075), (.170, -.080), (.180, -.092), (.140, -.092)], [(.600, .050), (.640, .055), (.690, .025), (.745, .010), (.730, -.005), (.670, .005), (.620, .010), (.590, -.010), (.580, .010)],
    [(.735, .060), (.755, .055), (.745, .010), (.725, .020)], [(.440, .115), (.455, .110), (.448, .078), (.436, .095)]]


def gopher():
    s = Shape(
        top=[(0, -.0110), (.006, .006), (.02, .022), (.05, .048), (.08, .074), (.12, .102), (.18, .134), (.24, .158), (.3, .171), (.38, .172), (.46, .165), (.54, .155), (.62, .138), (.68, .108), (.74, .072), (.8, .050), (.83, .054)],
        bottom=[(0, -.0130), (.006, -.030), (.02, -.052), (.05, -.078), (.1, -.101), (.15, -.112), (.2, -.117), (.3, -.118), (.4, -.110), (.5, -.088), (.58, -.060), (.64, -.040), (.7, -.026), (.76, -.018), (.83, -.022)],
        width=[(0, .0020), (.006, .020), (.02, .040), (.06, .064), (.12, .083), (.2, .096), (.3, .097), (.42, .084), (.55, .058), (.68, .034), (.78, .019), (.83, .012)],
        eye=(.142, .028, .0310),
        dorsal=[Fin([(.30, .330, .225), (.34, .410, .275), (.40, .475, .285), (.46, .530, .275), (.51, .575, .255), (.55, .600, .228), (.59, .625, .200), (.62, .645, .180), (.645, .695, .200), (.67, .755, .208), (.70, .805, .170), (.73, .825, .105), (.755, .80, .060)],
                    spines=13, spiny=.68, soft=12, notch=.50)],
        anal=[Fin([(.565, .630, -.100), (.60, .690, -.108), (.64, .735, -.085), (.69, .735, -.030)], spines=3, spiny=.35, soft=6)],
        tail=tail([(0, .95, .092), (0, .985, .075), (0, 1.0, .03), (0, .995, -.02), (0, .975, -.06), (0, .93, -.082), (0, .885, -.080)], soft=14),
        pectoral=Paired(*grown(1.12, ((.310, -.040), (.335, -.105)), [(.470, .000), (.530, -.030), (.560, -.075), (.540, -.120), (.470, -.150)]), out=40, soft=17),
        pelvic=Paired(((.32, -.118), (.36, -.118)), [(.450, -.200), (.475, -.185), (.480, -.155), (.460, -.130)], out=24, soft=5),
        gill=(.290, -.010, .115, .050), mouth=(.115, -.072), scale=.0135, scaled_from=.16, detail=1.5, stretch=1.2)
    dark, brown, flesh, rust = hx("#260D0C"), hx("#4C1C18"), hx("#E9BCAA"), hx("#7C3422")

    def pale(f):
        out = 0.0
        x, y = f.x + .012 * cloud(f, .040, 15) + .010 * cloud(f, .012, 16), f.y + .012 * cloud(f, .036, 5) + .011 * cloud(f, .011, 6)
        for q in FLESH:
            out = np.maximum(out, inside(x, y, q, .004))
        more = step(.20, .34, cloud(f, .032, 21, 1.4) + .5 * cloud(f, .010, 22)) * step(.42, .60, f.t) * step(.14, .20, f.x)      # crumbs of it low on the flank
        return np.maximum(out, more * .9)

    def colour(part, f):
        x, y = f.x, f.y
        grain = cloud(f, .018, 9)
        if part == "body":
            c = mix(fill(f, dark), brown, step(-.2, .5, grain + .3 * f.soft))
            c = mix(c, rust, step(.05, .5, cloud(f, .055, 3)) * .35)
            c = mix(c, hx("#B98A78"), step(.90, 1.0, f.t) * .6)
            c = mix(c, flesh, np.clip(pale(f) * (1 - .35 * step(.2, .6, grain)), 0, 1))
            c = mix(c, hx("#7E8C9C"), line(distance(x, y, [(.0, -.016), (.05, -.058), (.115, -.082)]), .010, .006) * .9)       # blue-grey upper lip, yellow under it
            c = mix(c, hx("#D8A038"), line(distance(x, y, [(.004, -.036), (.05, -.077), (.10, -.097)]), .0055, .004) * .75 * step(.98, .93, f.t))
            c = mix(c, rust, line(np.hypot(x - .142, y - .028) - .034, .006, .008) * .5)
            return Skin(live(c, f, .5), rough=.50 + .06 * f.rim)
        c = mix(fill(f, brown), rust, .35 + .4 * grain)
        if part == "dorsal":
            blade_ = (step(.335, .345, x) - step(.400, .425, x)) + (step(.485, .495, x) - step(.525, .540, x)) * .9
            streak = step(.1, .5, N.perlin(np.stack([(x - .5 * y) * 38, y * 6, 0 * x], -1), 5))
            c = mix(c, hx("#F2E2D8"), np.clip(blade_ * step(.62, .60, x) * .9 + streak * step(.62, .60, x) * step(.35, .8, f.t) * .8, 0, 1))
            c = mix(c, hx("#9A5630"), step(.63, .66, x) * step(.1, .6, f.t) * .5)
        elif part in ("pectoral", "tail"):
            c = mix(c, hx("#A8683A"), step(.15, .8, f.t if part == "pectoral" else (x - .83) / .17) * .55)
            if part == "pectoral":
                c = mix(c, flesh, step(.32, .12, f.t) * .75)
        else:
            c = mix(c, hx("#94502C"), .4)
        return Skin(live(c, f, .5), rough=.50)
    return s, colour, iris("#E8904A", "#20284A", "#141826", streaks=.12)


# ---------------------------------------------------------------------------------------------------------------- the leopard shark, Triakis semifasciata

# where along it, half its width, how far down the flank (0 back .. 1 belly) it comes
SADDLES = [(.262, .016, .34, .45), (.345, .021, .40, .8), (.415, .020, .42, .9), (.480, .021, .44, 1), (.566, .024, .46, 1), (.655, .021, .44, 1), (.728, .017, .46, 1), (.778, .012, .5, .9)]
SPOTS = [(.375, .000, .021), (.440, .000, .022), (.300, .004, .012), (.408, -.020, .008), (.480, -.002, .007), (.500, .003, .008), (.522, .006, .009), (.545, -.008, .008), (.522, -.012, .007), (.566, -.004, .008),
         (.590, -.006, .009), (.612, .003, .010), (.628, -.010, .007), (.650, -.006, .008), (.672, -.008, .008), (.692, -.002, .009), (.712, -.014, .007), (.735, -.014, .007), (.755, -.016, .007), (.335, .000, .008), (.352, -.018, .006)]


def shark():
    s = Shape(
        top=[(0, .0015), (.008, .010), (.025, .019), (.05, .028), (.1, .037), (.15, .048), (.2, .060), (.27, .074), (.32, .080), (.42, .069), (.5, .058), (.58, .050), (.64, .046), (.70, .032), (.75, .014), (.80, -.004)],
        bottom=[(0, -.0010), (.008, -.007), (.03, -.016), (.06, -.030), (.1, -.038), (.18, -.046), (.26, -.055), (.34, -.057), (.44, -.047), (.55, -.036), (.62, -.031), (.68, -.032), (.75, -.036), (.80, -.040)],
        width=[(0, .0020), (.008, .018), (.025, .032), (.05, .043), (.09, .052), (.14, .057), (.2, .061), (.27, .063), (.34, .060), (.42, .052), (.5, .042), (.58, .033), (.66, .025), (.72, .019), (.77, .014), (.80, .010)],
        eye=(.063, .021, .0085),
        dorsal=[Fin([(.300, .345, .100), (.315, .385, .137), (.335, .418, .151), (.365, .436, .146), (.395, .436, .112), (.420, .447, .084), (.440, .470, .064)], soft=60),
                Fin([(.635, .665, .062), (.650, .700, .088), (.670, .722, .097), (.692, .727, .080), (.712, .732, .045), (.728, .745, .020)], soft=50)],
        anal=[Fin([(.685, .705, -.046), (.695, .725, -.064), (.712, .745, -.075), (.730, .750, -.062), (.745, .760, -.044)], soft=40)],
        tail=Fin([(0, .870, .001), (0, .930, .008), (0, .980, .015), (0, 1.0, -.006), (0, .985, -.027), (0, .952, -.026), (0, .943, -.044), (0, .905, -.062), (0, .878, -.076), (0, .862, -.102), (0, .846, -.096), (0, .826, -.066)], soft=60, bow=.02),
        pectoral=Paired(((.205, -.030), (.290, -.036)), [(.322, -.080), (.358, -.090), (.386, -.082), (.366, -.052)], out=82, soft=60, curl=.05),
        pelvic=Paired(((.470, -.040), (.530, -.036)), [(.530, -.072), (.552, -.078), (.566, -.066), (.562, -.046)], out=60, soft=40),
        gill=(.150, .002, .024, .0), gills=5, mouth=(.075, -.027), scale=0.0, ridge=(.94, .78), detail=1.2)
    grey, bronze, pale, dark = hx("#403B37"), hx("#6B6158"), hx("#CBCDBF"), hx("#161312")

    def marks(f):
        """Saddles over the back that come down as round spots, a little paler at their hearts, and round spots strewn low on the flank."""
        x, y = f.x + .004 * f.soft + .002 * f.fine, f.y + .002 * f.fine
        out = 0.0
        for at, half, down, dark_ in SADDLES:
            foot = down - .13                                                            # its lower end is a half circle
            q = np.hypot((x - at) / half, np.maximum(f.t - foot, 0) / .13)
            heart = (1 - step(.25, .75, q)) * step(.05, .2, f.t)
            out = np.maximum(out, (1 - step(.84, 1.06, q)) * dark_ * (1 - .16 * heart))
        for a, b, r in SPOTS:
            out = np.maximum(out, (1 - step(.75, 1.1, np.hypot(x - a, y - b) / r)) * .9)
        return out

    def colour(part, f):
        x, y = f.x, f.y
        m = marks(f)
        if part == "body":
            c = mix(fill(f, grey), bronze, step(.02, .40, f.t))
            c = mix(c, grey * .62, (1 - step(.16, .30, x)) * .7)                             # head and nape darker, without marks
            c = mix(c, grey * .8, step(.40, .60, f.t) * .5)
            c = mix(c, pale, step(.66, .84, f.t + .05 * f.soft + .03 * f.fine) * step(.82, .66, x))
            c = mix(c, dark, m * .86)
            return Skin(live(c, f, .5), rough=.50, metal=.03, height=.00020 * f.fine)
        c = mix(fill(f, grey), bronze, .25)
        if part == "dorsal":
            c = mix(c, bronze, line(np.abs(x - np.where(x < .55, .36, .64)), .010, .012) * step(.35, .05, f.t) * .5)
            c = mix(c, dark, step(.3, 1, f.t) * .5)
        elif part == "tail":
            c = mix(c, dark, np.clip(sum(1 - step(.7, 1.0, np.hypot((x - a) / .013, (y - b) / .016)) for a, b in ((.835, -.012), (.885, -.006), (.930, -.002), (.985, -.012))), 0, 1) * .75)
        elif part in ("pectoral", "pelvic"):
            c = mix(c, dark, step(.05, .6, f.t) * .45)
        return Skin(live(c, f, .4), rough=.52)
    return s, colour, iris("#A8A890", "#5A5A4C", "#1A1816", streaks=.12)


# ---------------------------------------------------------------------------------------------------------------- the kinds, by the scene's own rows

RECIPES = {"blacksmith": blacksmith, "perch": perch, "senorita": senorita, "rockfish": rockfish, "garibaldi": garibaldi, "gopher": gopher, "shark": shark}
MESH = {"blacksmith": "Blacksmith", "perch": "Surfperch", "senorita": "Senorita", "rockfish": "BlueRockfish", "garibaldi": "Garibaldi", "gopher": "GopherRockfish", "shark": "LeopardShark"}
CLEAR = {"blacksmith": {"pectoral": .25, "tail": .75}, "perch": {"pectoral": .35}, "senorita": {"pectoral": .15, "tail": .35, "dorsal": .5, "anal": .5}, "garibaldi": {"pectoral": .8}}
SHEEN = {"blacksmith": (1.0, .12, .5, 1.0), "perch": (1.0, .25, .6, 1.0), "senorita": (1.0, .20, .7, 1.0), "rockfish": (.8, .08, .4, 1.0), "garibaldi": (.6, .05, .8, 1.0), "gopher": (.5, .05, .5, 1.0), "shark": (.6, .04, .3, 1.0)}
SIZE = {"blacksmith": 1024, "perch": 1024, "senorita": 1024, "rockfish": 2048, "garibaldi": 2048, "gopher": 2048, "shark": 4096}


def build(name: str, size: int | None = None):
    """A kind's mesh and maps, moving by its own row's numbers."""
    from aquarium.tools import scene_fish as F
    row = next(s for s in base.read("kelp")["species"] if s["name"] == name)
    by = F.from_row(row["body"])
    fish = F.build(RECIPES[name], stroke=by["stroke"], row=None if name == "shark" else by["row"], clear=CLEAR.get(name, {}), sheen=SHEEN[name], size=size or SIZE[name],
                   length=float(np.mean(row["length_range"])))
    if name == "shark":                                                       # its side fins are wings that stand out: part of the body to the shader, or it would fold them as a rower's
        fish.level = [{**m, "uv2": 0 * m["uv2"]} for m in fish.level]
    n = fish.maps["normal"].astype(np.float32) / 127.5 - 1                     # the generator's scales stand out like tiles: a wet fish under water is smoother
    n[..., :2] *= RELIEF.get(name, .6)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    fish.maps = {**fish.maps, "normal": np.rint((n + 1) * 127.5).clip(0, 255).astype(np.uint8)}
    return fish


RELIEF = {"garibaldi": .35, "senorita": .35, "perch": .5, "shark": 1.0, "gopher": .8, "rockfish": .8}


def photograph(name: str, width: int, lines=False):
    """The kind's photograph laid on the grid of body lengths: snout at the left, tail tip at the right, x -0.04 .. 1.04."""
    from PIL import Image, ImageDraw, ImageOps
    f, sx, sy, tx, ty, up = GRID[name]
    im = ImageOps.exif_transpose(Image.open(workspace() / "assets" / "kelp" / "references" / f.rstrip("!"))).convert("RGB")
    im = ImageOps.mirror(im) if f.endswith("!") else im
    k = im.width / 100
    S = np.array([sx, sy]) * k
    e = np.array([tx, ty]) * k - S
    n, sc = np.array([e[1], -e[0]]), width / 1.08
    H = int(2 * up * sc)
    g = im.transform((width, H), Image.AFFINE, (e[0] / sc, -n[0] / sc, S[0] - .04 * e[0] + up * n[0], e[1] / sc, -n[1] / sc, S[1] - .04 * e[1] + up * n[1]), Image.BICUBIC)
    if lines:
        d = ImageDraw.Draw(g)
        for i in range(51):
            d.line([((i * .02 + .04) * sc, 0), ((i * .02 + .04) * sc, H)], fill=(255, 255, 0) if i % 5 == 0 else (120, 120, 40))
        for i in range(-20, 21):
            d.line([(0, (up - i * .02) * sc), (width, (up - i * .02) * sc)], fill=(0, 255, 255) if i % 5 == 0 else (40, 120, 120))
    return g


FROM = {n: f"the drawn fish itself (kelp_fish.py outlines; traced on {GRID[n][0].rstrip('!')}, credits in the references' rows.json): [share of the length, back, belly, width, soft fins], body lengths. "
        "swing: the tail's half travel a0 + a1 s + a2 s^2, a tenth of the length at the tip (Videler 1993). drag: skin friction with form drag. upright: how far its buoyancy sits over its weight, lengths: next to nothing "
        "in a fish that keeps its back up with its fins (Webb 2002)" for n in GRID}
FROM["gopher"] += "; more here, for its lower fins prop it on the rock it lies on. heavy: its weight in water as a share of that in air, a guess"
FROM["seal"] = ("the drawn seal itself (kelp_fish.py outlines, kelp_seal.py: measured on the film, Kelp Forest Seal Encounter, 0:01.6 to 0:09): [share of the length, back, belly, width, soft fins], body lengths. "
                "swing: its hind flippers swept from side to side like a tail (Fish, Innes and Ronald 1988)")


def outlines() -> None:
    """The drawn outlines and side fins into kelp.json, a row at a time, nothing else touched."""
    p = base.SCENES / "kelp.json"
    text = p.read_text()
    rows = {s["name"]: s for s in json.loads(text)["species"]}
    for name in [*RECIPES, "seal"]:
        from aquarium.tools import kelp_seal
        fish, was = (kelp_seal.build(1024) if name == "seal" else build(name, 256)), rows[name]["body"]
        out = [[round(float(v), 4) for v in q] for q in (kelp_seal.outline() if name == "seal" else fish.outline())]
        text = text.replace('"outline": ' + json.dumps(was["outline"]), '"outline": ' + json.dumps(out), 1)
        print(name, "outline", out)
        text = re.sub(r'(?s)("name": "%s".*?"outline_from": )"(?:[^"\\]|\\.)*"' % name, lambda m: m.group(1) + json.dumps(FROM[name]), text, count=1)
        if name not in ("shark", "seal"):
            side = {**was["side"], **{k: round(float(v), 4) for k, v in fish.side().items() if k in ("at", "up", "long", "area")}}
            text = text.replace('"side": ' + json.dumps(was["side"]), '"side": ' + json.dumps(side), 1)
            print(name, "side", side, "wpo_cm", round(fish.wpo_cm(rows[name]["length_range"][1]), 1))
        text = re.sub(r'(?s)("name": "%s".*?"wpo_cm": )[0-9.]+' % name, lambda m: m.group(1) + str(round(float(fish.wpo_cm(rows[name]["length_range"][1])) + .5, 1)), text, count=1)
    json.loads(text)
    p.write_text(text)


def look(out, names) -> None:
    """Each kind: its photograph on the grid, ours from the same side under it, then from ahead, below, above and behind a little."""
    from PIL import Image
    from aquarium.tools import scene_fish as F
    rows = []
    for n in names:
        fish, W = build(n), 900
        photo = photograph(n, W)
        H = photo.height
        ours = F.picture(fish, (W, H), state=(.1, .15, 0, .25, .25, (0, 0, 0), (0, 0)), view=(90, 0), fill=1 / 1.08, water=(.02, .06, .07))
        more = [F.picture(fish, (450, H), state=(.1, .3, .2, .30, .3, (.2, .2, 0), (0, 0)), view=v, fill=.8, water=(.02, .06, .07)) for v in ((2, 0), (40, -25), (60, 30), (90, -88))]
        top = np.concatenate([np.asarray(photo), ours], 1)
        rows.append(np.concatenate([top, np.concatenate(more, 1)], 0))
        print(n, fish.side() if n != "shark" else "", round(fish.wpo_cm(.3), 2), flush=True)
    Image.fromarray(np.concatenate(rows).astype(np.uint8)).save(out, quality=90)
    print("wrote", out)


def cards(out) -> None:
    """All eight for the keeper: the photograph, ours from the same side, ours from ahead and a little below; two to a row, 2560 px wide."""
    from PIL import Image
    from aquarium.tools import kelp_seal
    from aquarium.tools import scene_fish as F
    cells, W, H = [], 420, 250
    for n in [*RECIPES, "seal"]:
        fish = kelp_seal.build(2048) if n == "seal" else build(n, min(SIZE[n], 2048))
        ph = kelp_seal.frame_picture(W, 0) if n == "seal" else photograph(n, W)
        ph = np.asarray(ph)[:, :, :3]
        a = max((ph.shape[0] - H) // 2, 0)
        ph = ph[a:a + H]
        ph = np.pad(ph, (((H - ph.shape[0]) // 2, H - ph.shape[0] - (H - ph.shape[0]) // 2), (0, 0), (0, 0)))
        ours = [F.picture(fish, (W, H), state=(.1, .15, 0, .25, .25, (0, 0, 0), (0, 0)), view=(-90 if n == "seal" else 90, 0), fill=1 / 1.08, water=(.02, .06, .07)),
                F.picture(fish, (W, H), state=(.1, .3, .15, .30, .3, (.2, .2, 0), (0, 0)), view=(38, -8), fill=.88, water=(.02, .06, .07))]
        cells.append(np.pad(np.concatenate([ph, *ours], 1), ((0, 6), (0, 20), (0, 0))))
        del fish
        print(n, flush=True)
    rows = [np.concatenate(cells[i:i + 2], 1)[:, :2560] for i in range(0, 8, 2)]
    Image.fromarray(np.concatenate(rows).astype(np.uint8)).save(out, quality=92)
    print("wrote", out)


PX = 3840 / 1.65                                          # the TV's own pixels to a metre at the glass
VEIL, LOSS = np.array([.030, .30, .44]), np.array([.22, .100, .085])                   # as kelp_look.py's: the water's own light, and what a metre of it takes


def through_water(fish, size, behind, view, state=(.1, .25, .1, .3, .3, (.2, .2, 0), (0, 0)), roll=0.0):
    """The fish in the TV's own pixels, `behind` metres behind the glass, in this forest's water (0: at the glass)."""
    from aquarium.tools import scene_fish as F
    k = PX * 2.5 / (2.5 + behind)
    ss = 2
    pic = F.picture(fish, size, state=state, view=view, fill=(size[0] / k * 100,), water=(0, 0, 0), light=2.4, room=(2.4, .34, .34, 5.0), roll=roll, ss=ss).astype(float) / 255
    lin = np.where(pic <= .04045, pic / 12.92, ((pic + .055) / 1.055) ** 2.4)
    on = F.picture(fish, size, state=state, view=view, fill=(size[0] / k * 100,), water=(9, 0, 9), light=2.4, room=(2.4, .34, .34, 5.0), roll=roll, ss=ss).astype(float) / 255
    solid = 1 - np.clip(np.abs(on - pic).max(-1, keepdims=True) * 1.15, 0, 1)
    left = np.exp(-LOSS * behind)
    far = np.linspace(1.25, .75, size[1])[:, None, None] * VEIL
    out = (lin * left + far * (1 - left)) * solid + far * (1 - solid)
    return (np.where(out <= .0031308, out * 12.92, 1.055 * np.maximum(out, 1e-9) ** (1 / 2.4) - .055).clip(0, 1) * 255).astype(np.uint8)


def sides(out, names) -> None:
    """Life size: each kind's photograph, then ours at the glass, 2 m and 6 m behind it, in the TV's own pixels (one of the picture is one of the TV; the
    shark and the seal are 2 m and 6 m off, and the shark's head at the glass)."""
    from PIL import Image
    from aquarium.tools import kelp_seal
    rows = []
    for n in names:
        fish = kelp_seal.build() if n == "seal" else build(n)
        L = fish.kind.length
        big = L > 1
        W = int(L * PX * 1.12) if not big else int(L * PX * 2.5 / 4.5 * 1.08)
        ph = photograph(n, W) if n != "seal" else kelp_seal.frame_picture(W)
        H = ph.height
        cells = [np.asarray(ph)]
        for d in ((2.0, 6.0) if big else (0.0, 2.0, 6.0)):
            w = int(L * PX * 2.5 / (2.5 + d) * 1.12)
            cells.append(through_water(fish, (w // 2 * 2, H // 2 * 2), d, (90, 0)))
        cells.append(through_water(fish, (H // 2 * 2, H // 2 * 2), 2.0 if big else .3, (28, 6)))
        h = max(c.shape[0] for c in cells)
        rows.append(np.concatenate([np.pad(c, ((0, h - c.shape[0]), (0, 6), (0, 0))) for c in cells], 1))
        print(n, "%.2f m" % L, rows[-1].shape, flush=True)
    w = max(r.shape[1] for r in rows)
    Image.fromarray(np.concatenate([np.pad(r, ((0, 6), (0, w - r.shape[1]), (0, 0))) for r in rows]).astype(np.uint8)).save(out, quality=90)
    print("wrote", out)


def write() -> dict:
    """Every kind's meshes, maps and numbers (scene_glb.write_spec's own words, joined) into <workspace>/assets/kelp/, and what they are into kelp-animals.json there."""
    from aquarium.tools import kelp_seal
    from aquarium.tools import scene_fish as F
    from aquarium.tools import scene_glb as G
    out, got = {"meshes": {}, "maps": {}, "numbers": {"fish": {}}}, []
    for n in [*RECIPES, "seal"]:
        fish, mesh = (kelp_seal.build(), "HarbourSeal") if n == "seal" else (build(n), MESH[n])
        r = F.write("Kelp", mesh, fish, material="FishClear" if n in CLEAR else "Fish")
        out["meshes"].update(r["meshes"]), out["maps"].update(r["maps"]), out["numbers"]["fish"].update(r["numbers"]["fish"])
        L, P = fish.kind.length, fish.level[0]["points"]
        got.append({"name": n, "mesh": f"SM_Kelp_{mesh}", "at_length_m": L, "size_m": [round(float(v) * L, 3) for v in np.ptp(P, 0)], "triangles": [len(m["faces"]) for m in fish.level],
                    "maps": list(fish.maps["base"].shape[:2]), "clear": n in CLEAR})
        print(got[-1], flush=True)
    doc = {"made_by": "aquarium/tools/kelp_fish.py write", "spec": out, "list": got,
           "vertex_data": "One body length long, nose -Z, back +Y, the origin where it turns about. UV0 the maps; UV1 (how far along the body, which part); UV2 (how far along a side fin, which side: 0 "
                          "is the body); what moves them is fins_move.hlsl with the numbers here (docs: aquarium/handover/platform/fish-drawing.md)"}
    (G.folder("kelp") / "kelp-animals.json").write_text(json.dumps(doc, indent=1))
    return out


if __name__ == "__main__":
    from aquarium.tools import kelp_fish as me                       # by its own name, so that the kept meshes are this file's
    a = sys.argv[1:]
    if a[:1] == ["look"] and len(a) > 1:
        me.look(a[1], a[2:] or list(RECIPES))
    elif a[:1] == ["sides"] and len(a) > 1:
        me.sides(a[1], a[2:] or [*RECIPES, "seal"])
    elif a == ["outlines"]:
        me.outlines()
    elif a[:1] == ["cards"] and len(a) == 2:
        me.cards(a[1])
    elif a == ["write"]:
        me.write()
    else:
        raise SystemExit(__doc__)
