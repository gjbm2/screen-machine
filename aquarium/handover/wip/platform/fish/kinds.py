"""Four small fish that prove aquarium/tools/scene_fish.py, and are there to be copied into a scene's own file: `clownfish` (home-reef's, by its own
recipe), `lab` (Labidochromis caeruleus, the yellow cichlid), `cardinal` (Paracheirodon axelrodi), `goldfish` (a common fantail). Each outline was
measured on one side-on photograph laid on a grid of body lengths; the photographs are in <workspace>/assets/<scene>/references/photos.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.scene_fish check aquarium/handover/wip/platform/fish/kinds.py:lab
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, tail
from aquarium.tools.assets_fish_shape import Fin, Paired, Shape, distance
from aquarium.tools.assets_surface import Skin
from aquarium.tools.scene_fish import Kind, pair

step = N.smoothstep


def between(x, pts):
    """A line of the photograph, (x, y) points, as y over x."""
    p = np.asarray(pts, float)
    return np.interp(x, p[:, 0], p[:, 1])


# ------------------------------------------------------------------------------------------------ the clownfish: home-reef's own recipe

def clown():
    from aquarium.tools.home_reef_clownfish import recipe
    return recipe()


clownfish = Kind(clown, {"swing": (.014, -.03, .105), "wave": 1.0, "pivot": .38, "bend_full": 1.2}, {"apart": .5}, length=.08, sheen=(1.0, .10, .6, 1.0))


# ------------------------------------------------------------------------------------------------ the yellow lab (318: Mike Peel, CC BY-SA 4.0)

def yellow():
    shape = Shape(
        top=[(0, .005), (.01, .02), (.03, .04), (.06, .065), (.1, .095), (.15, .122), (.2, .142), (.25, .152), (.3, .157), (.4, .155), (.5, .148), (.6, .122), (.7, .09), (.75, .062), (.8, .047), (.83, .046)],
        bottom=[(0, -.005), (.02, -.03), (.05, -.062), (.08, -.087), (.12, -.108), (.17, -.118), (.22, -.133), (.28, -.142), (.35, -.143), (.42, -.142), (.5, -.138), (.56, -.13), (.62, -.115), (.7, -.09), (.76, -.068), (.8, -.061), (.83, -.060)],
        width=[(0, .006), (.02, .026), (.06, .045), (.12, .062), (.2, .073), (.3, .076), (.42, .068), (.55, .05), (.68, .03), (.78, .017), (.83, .010)],
        eye=(.137, .053, .026),
        dorsal=[Fin([(.26, .29, .180), (.32, .355, .200), (.4, .44, .206), (.5, .54, .198), (.6, .64, .178), (.66, .715, .160), (.71, .80, .148), (.74, .845, .118), (.765, .80, .062)], spines=17, spiny=.78, soft=9, notch=.16)],
        anal=[Fin([(.56, .60, -.155), (.6, .68, -.168), (.65, .75, -.172), (.7, .81, -.150), (.735, .822, -.118), (.755, .79, -.078)], spines=3, spiny=.26, soft=8)],
        tail=tail([(0, .965, .140), (0, .985, .10), (0, .99, .04), (0, .99, -.02), (0, .998, -.08), (0, .99, -.13), (0, .97, -.150)], soft=16),
        pectoral=Paired(((.292, -.040), (.300, -.088)), [(.415, .018), (.448, -.012), (.462, -.050), (.45, -.092), (.415, -.125)], out=30, soft=14),
        pelvic=Paired(((.30, -.135), (.345, -.142)), [(.535, -.215), (.515, -.228), (.47, -.222), (.42, -.200), (.38, -.172)], out=20, soft=5),
        gill=(.28, -.02, .09, .040), mouth=(.045, -.014), scale=.0300, scaled_from=.17, detail=1.5)
    lemon, deep, belly, pale, black = hx("#F8E000"), hx("#F0C600"), hx("#F8EC92"), hx("#FFF3B0"), hx("#0C0A08")

    def colour(part, f):
        x, y = f.x, f.y
        if part == "body":
            c = mix(fill(f, deep), lemon, step(.04, .34, f.t + .05 * f.soft))
            c = mix(c, belly, step(.70, 1.0, f.t + .05 * f.soft) * .80 * step(.02, .16, x))
            c = mix(c, hx("#E9B96A"), (1 - step(.02, .11, x)) * .35)                                       # the lips and the snout, a touch of flesh
            c = mix(c, pale, .38 * f.spot * step(.34, .60, x) * step(.95, .70, f.t) * step(.40, .60, f.t))      # pale dots in rows, low on the rear flank
            c = mix(c, deep, .30 * f.rim)
            c = mix(c, hx("#C98E12"), line(distance(x, y, [(.128, .024), (.118, .0), (.108, -.02)]), .004, .004) * .25)
            return Skin(live(c, f, .30), rough=.40 + .06 * f.rim, metal=.10 * step(.2, .8, f.t))
        c = live(mix(fill(f, lemon), pale, .25 * f.rim), f, .45)
        if part == "dorsal":
            on = step(.27, .33, x) * (1 - step(.80, .835, x))
            c = mix(c, black, step(.52, .62, f.t + .05 * f.soft) * (1 - step(.80, .86, f.t + .02 * f.fine)) * on * (1 - .45 * f.rim * step(.64, .74, x)) * .97)
            c = mix(c, pale, step(.86, .91, f.t))
        elif part == "anal":
            c = mix(fill(f, lemon), hx("#F2E4B4"), .35)
            c = mix(c, black, step(.64, .76, f.t + .05 * f.soft) * (1 - step(.90, .95, f.t)) * .35)
            c = mix(c, hx("#F8F2DC"), step(.93, .97, f.t))
        elif part == "pelvic":
            c = mix(c, black, line(distance(x, y, [(.32, -.140), (.42, -.19), (.525, -.214)]), .010, .006) * .75)      # its front edge
            c = mix(c, hx("#F8F0C4"), .50 * step(.2, .7, f.t))
        elif part == "pectoral":
            c = mix(c, hx("#F2DC78"), .55)
        return Skin(c, rough=.46)
    return shape, colour, iris("#D8C860", "#7C8A3A", "#3C4420", streaks=.25)


lab = Kind(yellow, {"swing": (.018, -.045, .115), "wave": 1.05, "pivot": .38, "bend_full": 1.3}, {}, length=.10, sheen=(1.0, .15, .6, 1.0), clear={"pectoral": .45})


# ------------------------------------------------------------------------------------------------ the cardinal tetra (038: CHUCAO, CC BY-SA 3.0)

LOW = [(.09, .030), (.2, .026), (.35, .016), (.5, .026), (.7, .036), (.775, .044)]           # the blue stripe's two edges
HIGH = [(.09, .046), (.15, .072), (.25, .088), (.35, .094), (.5, .086), (.6, .077), (.7, .061), (.775, .050)]


def tetra():
    shape = Shape(
        top=[(0, -.0075), (.006, .001), (.02, .02), (.05, .045), (.1, .068), (.14, .085), (.2, .112), (.25, .127), (.3, .135), (.4, .142), (.45, .135), (.5, .115), (.55, .105), (.6, .095), (.65, .082), (.7, .070), (.75, .058), (.8, .055), (.84, .057)],
        bottom=[(0, -.0095), (.006, -.017), (.02, -.03), (.05, -.055), (.1, -.078), (.15, -.093), (.2, -.104), (.25, -.119), (.3, -.128), (.35, -.128), (.45, -.119), (.52, -.110), (.56, -.10), (.6, -.085), (.65, -.065), (.7, -.043), (.75, -.028), (.8, -.024), (.84, -.029)],
        width=[(0, .0015), (.006, .011), (.02, .022), (.06, .036), (.12, .045), (.2, .051), (.3, .052), (.42, .046), (.55, .034), (.68, .021), (.78, .013), (.84, .008)],
        eye=(.074, .012, .034),
        dorsal=[Fin([(.41, .60, .192), (.43, .625, .192), (.46, .61, .165), (.49, .595, .135), (.52, .575, .115)], soft=9),
                Fin([(.735, .752, .080), (.75, .772, .085), (.765, .785, .070)], soft=3)],
        anal=[Fin([(.54, .66, -.175), (.56, .685, -.188), (.58, .675, -.155), (.62, .70, -.11), (.68, .73, -.065), (.74, .77, -.045)], soft=16)],
        tail=tail([(0, .99, .135), (0, 1.0, .125), (0, .96, .08), (0, .91, .03), (0, .90, 0), (0, .92, -.04), (0, .965, -.10), (0, 1.0, -.15), (0, .985, -.155)], soft=18),
        pectoral=Paired(((.205, -.062), (.215, -.086)), [(.325, -.055), (.345, -.080), (.340, -.112), (.31, -.130)], out=26, soft=10),
        pelvic=Paired(((.42, -.115), (.45, -.115)), [(.54, -.155), (.50, -.162), (.47, -.142)], out=12, soft=6),
        gill=(.205, -.015, .072, .030), mouth=(.028, -.022), scale=.0270, scaled_from=.18, detail=1.5, ridge=(1.0, 1.0))
    back, blue, red, white, glass = hx("#3C3220"), hx("#0A62E0"), hx("#DE1408"), hx("#E8EAF0"), hx("#D8E0E2")

    def colour(part, f):
        x, y = f.x, f.y
        lo, hi = between(x, LOW), between(x, HIGH)
        if part == "body":
            c = mix(fill(f, back), hx("#62543A"), step(.0, .30, f.t))
            c = mix(c, back * .35, .60 * f.rim * step(.20, .28, x))                                        # the back's dark net of scales
            low = between(x, [(.1, -.02), (.15, -.066), (.3, -.082), (.42, -.102), (.52, -.2), (.9, -.2)])  # above this it is red, below silver
            under = step(.002, -.004, y - lo)
            c = mix(c, red, under * step(.10, .17, x + .03 * f.soft + .015 * f.fine))
            c = mix(c, hx("#7E0604"), under * np.clip(.55 * f.rim + .45 * step(.35, .8, f.each) * step(-.3, .5, f.soft) + .30 * step(.50, .72, x), 0, .8))   # the red's own darker scales
            silver = step(.008, -.014, y - low + .010 * f.soft + .010 * f.fine + .010 * (f.each - .5)) * under
            c = mix(c, white, silver)
            c = mix(c, hx("#FF4A34"), under * (1 - silver) * .30 * f.spot)
            face = 1 - step(.105, .165, x + .03 * f.soft + .015 * f.fine)
            c = mix(c, mix(fill(f, hx("#10141C")), hx("#C4CCD2"), step(.012, -.030, y + .008 * f.soft)), face * .92)     # a black crown over a silver cheek
            c = mix(c, hx("#1C74DC"), line(np.abs(y - (.040 + .10 * (x - .09))), .005, .008) * step(.03, .07, x) * (1 - step(.10, .14, x)) * .6)   # the blue goes on over the eye
            rise = np.clip((y - lo) / np.maximum(hi - lo, 1e-4), 0, 1)
            stripe = step(-.004, .004, y - lo) * step(-.004, .004, hi - y) * step(.085, .11, x) * (1 - step(.765, .785, x))
            bright = mix(mix(fill(f, hx("#18B4F8")), blue, step(.30, .80, rise + .20 * (f.each - .5))), hx("#062478"), step(.72, 1.0, rise + .12 * f.soft))
            c = mix(c, mix(bright, hx("#9CF0FF"), np.maximum(.45 * f.spot * step(.3, .8, f.each), .7 * step(.12, .30, N.perlin(np.stack([x * 260, y * 330, 0 * x], -1), 9))) * (1 - .8 * rise)), stripe)
            spark = line(np.abs(y - lo + .004), .007, .005) * step(.14, .2, x) * (1 - step(.44, .56, x)) * step(.35, .7, f.each)
            c = mix(c, hx("#C9B8F0"), .75 * spark)                                                          # violet-white glints along its lower edge
            c = mix(c, hx("#1A0C08"), line(distance(x, y, [(.54, -.105), (.62, -.080), (.70, -.044)]), .0035, .003) * .55)
            metal = np.maximum(np.maximum(.42 * stripe, .80 * silver), np.maximum(.8 * spark, .55 * face * step(.03, -.03, y)))
            return Skin(live(c, f, .45), rough=.36 + .10 * f.rim, metal=metal)
        c = mix(fill(f, glass), hx("#B9BEB4"), .4 * f.rim)
        if part == "tail":
            c = mix(c, red, (1 - step(.14, .48, f.t + .06 * f.soft)) * .90)
        if part == "anal":
            c = mix(c, red, (1 - step(.05, .40, f.t)) * .7)
        return Skin(c, rough=.35)
    return shape, colour, iris("#E4E8EA", "#AEB9BE", "#5A6A70", streaks=.20)


cardinal = Kind(tetra, {"swing": (.012, -.03, .11), "wave": .95, "pivot": .36, "bend_full": 1.3}, {"swing": .7}, length=.045, sheen=(1.0, .25, .35, 1.25),
                clear={"pectoral": .02, "dorsal": .05, "anal": .10, "tail": lambda t: .05 + .90 * (1 - step(.16, .50, t)), "pelvic": .06})


# ------------------------------------------------------------------------------------------------ a fantail goldfish

def fantail():
    shape = Shape(
        top=[(0, -.0035), (.006, .010), (.02, .03), (.05, .052), (.1, .085), (.15, .10), (.22, .116), (.27, .145), (.33, .172), (.38, .183), (.43, .180), (.48, .155), (.53, .11), (.57, .05), (.60, .015)],
        bottom=[(0, -.0065), (.006, -.019), (.02, -.035), (.05, -.06), (.10, -.10), (.15, -.145), (.2, -.19), (.25, -.225), (.3, -.25), (.36, -.262), (.42, -.258), (.47, -.24), (.51, -.205), (.54, -.165), (.57, -.115), (.60, -.085)],
        width=[(0, .002), (.006, .021), (.02, .040), (.05, .066), (.1, .095), (.17, .120), (.25, .136), (.33, .140), (.42, .126), (.50, .086), (.56, .044), (.60, .020)],
        eye=(.09, .032, .033),
        dorsal=[Fin([(.35, .36, .20), (.37, .44, .235), (.42, .50, .246), (.47, .57, .24), (.52, .625, .205), (.56, .665, .13), (.59, .695, .045)], soft=17)],
        anal=[],
        tail=tail([(0, .97, .012), (0, 1.0, -.03), (0, .93, -.07), (0, .83, -.10), (0, .765, -.17), (0, .77, -.25), (0, .765, -.33), (0, .72, -.40), (0, .69, -.385)], soft=22, bow=.05),
        pectoral=Paired(((.250, -.125), (.262, -.175)), [(.375, -.130), (.405, -.165), (.405, -.210), (.375, -.250), (.335, -.265)], out=34, soft=16),
        pelvic=Paired(((.33, -.250), (.375, -.258)), [(.54, -.30), (.525, -.33), (.50, -.345), (.45, -.330), (.40, -.300)], out=22, soft=9),
        gill=(.23, -.03, .115, .050), mouth=(.028, -.022), scale=.0330, scaled_from=.24, detail=1.6, ridge=(1.0, .80))
    orange, deep, gold, head = hx("#F27A1A"), hx("#E4600E"), hx("#FFC98A"), hx("#DC4412")

    def colour(part, f):
        x, y = f.x, f.y
        if part == "body":
            c = mix(fill(f, deep), orange, step(.08, .42, f.t + .06 * f.soft))
            c = mix(c, gold, step(.55, .95, f.t + .08 * f.soft) * .85)
            c = mix(c, head, (1 - step(.19, .26, x)) * .65)
            c = mix(c, hx("#FFC36B"), line(np.hypot((x - .175), (y + .055)) - .035, .02, .03) * .30)        # the gill cover's brassy plate
            c = mix(c, hx("#FFE0B8"), step(.46, .80, f.t + .08 * f.soft) * step(.24, .36, x) * .32)            # the flank pales to brass
            c = mix(c, gold, .30 * f.spot)
            c = mix(c, deep, .30 * f.rim)
            return Skin(live(c, f, .55), rough=.33 + .12 * f.rim, metal=.22 + .58 * step(.35, .85, f.t) * step(.10, .24, x))
        c = mix(fill(f, hx("#FF9E48")), hx("#FFBE78"), .4 * f.rim)
        if part == "tail":
            c = mix(c, hx("#FFF0E2"), step(.45, .95, f.t + .10 * f.soft) * .80)
        elif part == "dorsal":
            c = mix(c, hx("#FFD2A0"), step(.55, 1.0, f.t) * .55)
        else:
            c = mix(c, hx("#FFE2C4"), step(.25, .95, f.t) * .70)
        return Skin(live(c, f, .5), rough=.42)
    return shape, colour, iris("#E8B050", "#8A5A1C", "#4A2A0C", streaks=.15)


def own_fins(shape, colour):
    """What a fantail has two of: its tail, hung like a tent from one upper edge, and its anal fin."""
    from aquarium.tools.assets_fish_shape import median_fin
    t = median_fin("tail", shape, shape.tail, 0, colour, 6)
    a = median_fin("anal", replace(shape), Fin([(.485, .53, -.255), (.50, .575, -.275), (.52, .605, -.262), (.54, .61, -.225), (.555, .60, -.180)], soft=8), -1, colour, 4)
    return [pair(t, ((.60, .010), (.97, .012)), 24), pair(a, ((.485, -.215), (.555, -.130)), 16)]


goldfish = Kind(fantail, {"swing": (.012, -.03, .13), "wave": 1.15, "pivot": .33, "bend_full": 1.1}, {"apart": .5, "swing": .7}, more=own_fins, without=("tail",),
                length=.14, sheen=(1.0, .12, .75, 1.0), clear={"pectoral": .30, "tail": .50, "dorsal": .80, "pelvic": .45, "anal": .45})
