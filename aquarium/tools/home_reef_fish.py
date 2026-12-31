"""home-reef: its three rowing fish as shapes and skins: the clownfish, the yellow tang and the mandarin fish. The mesh, the maps, the movement and the
material are the platform's (aquarium/tools/scene_fish.py, handover/platform/fish-drawing.md); here are the outlines and the paint, and each swims by the
numbers that push it (`body` in aquarium/scene/home-reef.json).

    from aquarium.tools import home_reef_fish as FI
    fish = FI.fish("tang")                                                # a scene_fish.Fish: .posed(metres, **record), .skin(), .maps, .level[0]
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_fish [tang mandarin clown]      # what its outline measures, beside the scene file's

Lengths of the body from the snout to the tail's tip; x from the snout, y up. The photographs: <workspace>/assets/home-reef/references/<animal>/ (their numbers below).
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.tools import home_reef_clownfish
from aquarium.tools import noise as N
from aquarium.tools import scene_fish as F
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, tail
from aquarium.tools.assets_fish_shape import Fin, Paired, Shape, distance
from aquarium.tools.assets_surface import Skin

step = N.smoothstep


def clown():
    return home_reef_clownfish.recipe()


# ------------------------------------------------------------------------------------------------ the yellow tang

def tang():
    """Zebrasoma flavescens: a tall thin disc with a small mouth on a drawn-out snout, sail-like back and anal fins, a white knife before the tail. Traced point by
    point on photograph 8 (black ground, side on, fins up), the forehead on the side view of the round's sheet, which rises more steeply; 10, 22 and 2 for the fins folded, the face and the colour."""
    shape = Shape(
        top=[(0, -.012), (.008, .000), (.03, .016), (.052, .038), (.076, .076), (.096, .124), (.115, .172), (.14, .218), (.175, .256), (.216, .281), (.26, .295), (.33, .301), (.404, .299), (.502, .276), (.583, .232), (.651, .170), (.708, .098), (.745, .056), (.78, .040), (.82, .038)],
        bottom=[(0, -.030), (.008, -.038), (.03, -.045), (.062, -.049), (.092, -.064), (.125, -.100), (.155, -.135), (.209, -.180), (.262, -.206), (.33, -.228), (.404, -.243), (.489, -.248), (.577, -.222), (.67, -.147), (.737, -.068), (.78, -.044), (.82, -.040)],
        width=[(0, .0015), (.008, .010), (.03, .018), (.07, .028), (.13, .042), (.20, .055), (.30, .063), (.42, .060), (.54, .048), (.66, .032), (.76, .018), (.82, .012)],
        eye=(.146, .124, .0235),
        dorsal=[Fin([(.165, .160, .252), (.215, .225, .300), (.28, .315, .352), (.36, .42, .390), (.45, .54, .412), (.54, .645, .408), (.62, .715, .372), (.68, .760, .305), (.72, .790, .200), (.745, .805, .090)], spines=5, spiny=.24, soft=25, notch=.05)],
        anal=[Fin([(.29, .30, -.228), (.35, .395, -.262), (.43, .506, -.298), (.51, .605, -.310), (.59, .705, -.288), (.655, .770, -.234), (.70, .808, -.170), (.73, .812, -.104), (.745, .795, -.062)], spines=3, spiny=.12, soft=20, notch=.05)],
        tail=tail([(0, 1.0, .150), (0, .992, .10), (0, .985, .04), (0, .984, 0), (0, .985, -.04), (0, .992, -.10), (0, 1.0, -.150)], soft=16),
        pectoral=Paired(((.219, -.002), (.262, -.056)), [(.322, .180), (.388, .204), (.424, .148), (.422, .054), (.384, -.034)], out=26, soft=15),
        pelvic=Paired(((.250, -.196), (.285, -.210)), [(.375, -.318), (.360, -.326), (.335, -.306), (.305, -.268)], out=9, soft=5),
        gill=(.226, .030, .105, .060), mouth=(.020, -.026), scale=.0085, scaled_from=.12, detail=1.6, ridge=(1.10, 1.06), stretch=1.2)
    lemon, bright, deep, pale, white = hx("#FFCE00"), hx("#FFDC08"), hx("#E09C00"), hx("#FFEA50"), hx("#FBFAF2")

    def colour(part, f):
        x, y = f.x, f.y
        if part == "body":
            c = mix(fill(f, lemon), bright, step(.10, .55, f.t + .08 * f.soft))
            c = mix(c, deep, .30 * (1 - step(.02, .16, f.t)))
            c = mix(c, deep, .16 * f.rim + .10 * step(.2, .7, f.fine))
            c = mix(c, pale, .20 * step(.35, .8, f.t) * step(.2, .8, f.soft))
            for pts in ([(.045, .012), (.085, .070), (.122, .102)], [(.040, -.034), (.11, -.020), (.19, .050)]):      # the face's faint furrows
                c = mix(c, deep, line(distance(x, y, pts), .003, .006) * .30)
            c = mix(c, hx("#E8A23A"), (1 - step(.004, .022, x)) * .45)                                               # the lips
            knife = line(distance(x, y, [(.735, -.004), (.782, -.002)]), .0058, .0022)                                   # its spine, in a groove
            groove = line(distance(x, y, [(.725, -.004), (.788, -.002)]), .0098, .004)
            c = mix(c, deep, .55 * groove)
            c = mix(c, white, knife)
            return Skin(live(c, f, .30), rough=.54 + .05 * f.rim, metal=.0)
        c = live(mix(fill(f, lemon), bright, .5 * f.t), f, .35)
        if part in ("dorsal", "anal", "tail"):                                                                  # thinner outward: a little green in it, the rays standing out yellow
            c = mix(c, hx("#C2BE10"), .45 * step(.25, .95, f.t) * (1 - .6 * f.rim))
            c = mix(c, deep, .30 * (1 - step(.0, .35, f.t)))
        if part == "pectoral":
            c = mix(c, hx("#F7A81E"), .45 * (1 - .5 * f.t))                                                       # a touch of orange (photographs 8 and 10)
        return Skin(c, rough=.46)
    return shape, colour, iris("#F0D24A", "#C89A18", "#8A6A10", streaks=.12)


# ------------------------------------------------------------------------------------------------ the mandarin fish

def _drops(x, y, size, seed, big=.34, jitter=.45):
    """Round drops about `size` apart, none on a line with the next: 0..1."""
    q = np.stack([x / size, y / size, 0 * x + .5], -1)
    f = N.worley(q.reshape(-1, 3), seed, jitter=jitter)[0].reshape(x.shape)
    return step(big + .06, big - .06, f)


def _bands(x, y, seed, wide):
    """The mandarin's drawing: how far a place is from the nearest band's middle, 0 .. 1 halfway to the next. The bands are the contour lines of a smooth hill
    and valley land: they run side by side at one width, turn together, and close into rings round every top, as the fish's own do."""
    q = np.stack([x / .115, y / .105, 0 * x + .37 * seed], -1)
    land = N.fbm(q, 1, seed) + .30 * N.fbm(q * 1.9 + 5.0, 1, seed + 1)
    e = .003
    gx = (N.fbm(q + [e / .115, 0, 0], 1, seed) + .30 * N.fbm((q + [e / .115, 0, 0]) * 1.9 + 5.0, 1, seed + 1) - land) / e
    gy = (N.fbm(q + [0, e / .105, 0], 1, seed) + .30 * N.fbm((q + [0, e / .105, 0]) * 1.9 + 5.0, 1, seed + 1) - land) / e
    level = land / .47                                                    # a band every so much height
    off = np.abs(level - np.round(level)) * .47 / np.maximum(np.hypot(gx, gy), 1.2)      # how far, in lengths, from the nearest one's middle
    return off / wide


def mandarin():
    """Synchiropus splendidus: no scales, a broad blunt head with eyes on top, a square deep body, big round side fins, belly fins like a second pair of hands.
    Photographs 2 and 15 (the sides), 11 and 18 (the face), 3 (from in front)."""
    shape = Shape(
        top=[(0, -.014), (.004, .012), (.012, .036), (.026, .064), (.048, .090), (.08, .107), (.12, .112), (.18, .107), (.26, .110), (.35, .110), (.45, .104), (.55, .092), (.65, .076), (.72, .062), (.77, .054), (.80, .052)],
        bottom=[(0, -.026), (.005, -.044), (.015, -.056), (.04, -.070), (.08, -.082), (.13, -.090), (.20, -.096), (.30, -.100), (.40, -.098), (.50, -.088), (.60, -.074), (.70, -.060), (.77, -.053), (.80, -.052)],
        width=[(0, .003), (.005, .030), (.015, .047), (.04, .064), (.08, .080), (.14, .094), (.22, .100), (.32, .094), (.45, .076), (.58, .054), (.70, .034), (.80, .020)],
        eye=(.106, .078, .0265),
        dorsal=[Fin([(.255, .225, .330), (.285, .280, .262), (.32, .345, .225), (.355, .405, .190), (.385, .440, .140)], spines=4, spiny=.88, soft=2, notch=.12),
                Fin([(.44, .435, .235), (.48, .500, .275), (.53, .575, .282), (.58, .645, .262), (.63, .700, .222), (.67, .730, .150)], soft=8)],
        anal=[Fin([(.48, .50, -.165), (.53, .57, -.188), (.58, .64, -.186), (.63, .70, -.165), (.68, .735, -.112)], soft=7)],
        tail=tail([(0, .935, .145), (0, .975, .105), (0, .995, .055), (0, 1.0, 0), (0, .995, -.055), (0, .975, -.105), (0, .935, -.145)], soft=10),
        pectoral=Paired(((.285, .020), (.300, -.055)), [(.420, .125), (.485, .070), (.505, .0), (.480, -.075), (.415, -.120)], out=44, soft=16),
        pelvic=Paired(((.185, -.078), (.270, -.094)), [(.475, -.150), (.480, -.225), (.425, -.275), (.340, -.275), (.262, -.225)], out=46, soft=6),
        gill=(.225, .040, .030, .012), mouth=(.034, -.034), scale=0.0, detail=1.7, ridge=(.86, .86))
    blue, teal, green, orange, rust, brown, gold, night = hx("#1D38C8"), hx("#0C8A8E"), hx("#16A884"), hx("#CC5812"), hx("#9A3E12"), hx("#5E3218"), hx("#F2C024"), hx("#0A1238")

    def colour(part, f):
        x, y = f.x, f.y
        if part == "body":
            off = _bands(x + .003 * f.fine, y * .95, 11, .0108)
            ground = mix(mix(fill(f, rust), orange, step(.1, .6, f.soft + .3)), brown, .75 * step(.40, .05, f.t) + .3 * step(.0, .6, -f.soft))
            c = mix(ground, orange, .35 * step(1.9, 1.35, off))                                                     # a brighter seam beside each band
            c = mix(c, night, step(1.42, 1.16, off) * .95)                                                         # a dark line round it
            c = mix(c, mix(mix(fill(f, teal), green, step(-.3, .4, f.soft)), hx("#2FC4B8"), .55 * step(.55, .15, off)), step(1.04, .88, off))
            c = mix(c, hx("#5E86B8"), .60 * step(.86, 1.0, f.t))                                                    # the belly pales to blue
            face = 1 - step(.172, .196, x + .010 * f.soft + .25 * np.maximum(y - .05, 0))
            sweep = np.hypot((x + .005) * .80, (y + .050) * 1.05)                                                   # the face: olive, green at the cheeks, blue lines edged in yellow that sweep back over the brow
            head = mix(mix(fill(f, hx("#1F6A54")), hx("#4C5420"), step(.40, .05, f.t + .15 * f.soft)), hx("#58B4B4"), step(.50, .72, f.t))
            for r in (.064, .102, .140):
                off = np.abs(sweep - r - .004 * f.soft)
                head = mix(head, hx("#B4A81E"), .75 * line(off, .0068, .0022))
                head = mix(head, night, line(off, .0046, .0014) * .8)
                head = mix(head, blue, line(off, .0032, .0014))
            head = mix(head, hx("#8CCBEA"), step(-.030, -.040, y) * step(.02, .045, x) * .85)                       # the pale blue cheek, and the yellow streak over it, from the lips to the gill
            streak = distance(x, y, [(.030, -.036), (.085, -.034), (.135, -.022), (.165, .002)])
            head = mix(mix(head, blue, line(streak, .0066, .0016)), gold, line(streak, .0040, .0014))
            c = mix(c, head, face)
            gill = step(.054, .042, np.hypot((x - .214) * 1.0, (y + .034) * .9 + .004 * f.soft)) * step(.040, .015, y)      # the gill cover: midnight blue with yellow drops
            c = mix(c, hx("#101070"), gill)
            c = mix(c, gold, gill * _drops(x, y, .0165, 41, .33))
            return Skin(live(c, f, .30), rough=.46, metal=0.0)
        edge = step(.84, .90, f.t + .02 * f.soft)
        if part == "tail":                                                                                       # dark rust, its rays drawn in fire orange, a midnight blue edge
            ray = N.fbm(np.stack([y / .012, x / .20, 0 * x], -1), 1, 33)
            c = mix(fill(f, hx("#5A2412")), orange, .85 * step(.05, .30, ray) * step(.05, .25, f.t))
            c = mix(c, night, .5 * step(-.05, -.30, ray))
            c = mix(c, hx("#1A2EA8"), edge)
        elif part in ("dorsal", "anal"):                                                                         # orange with teal drops ringed in the dark, a midnight blue edge
            c = mix(fill(f, orange), rust, .7 * step(-.2, .4, f.soft))
            c = mix(c, brown, .6 * (1 - step(.0, .3, f.t)))
            big = .27 + .12 * step(.55, .15, f.t) + .06 * f.soft
            c = mix(c, night, _drops(x, .8 * y, .037, 35, big + .13, .8) * .92)
            c = mix(c, hx("#1C96A8"), _drops(x, .8 * y, .037, 35, big, .8))
            c = mix(c, night, step(.74, .80, f.t))
            c = mix(c, hx("#2440C8"), step(.90, .95, f.t) * .9)
        elif part == "pelvic":                                                                                   # wedges of teal between orange, and a broad blue edge
            wedge = N.fbm(np.stack([(x - .23) / np.maximum(np.abs(y + .06) + .06, .03) * 2.6, 0 * x, 0 * x + 3], -1), 1, 37)
            c = mix(fill(f, orange), rust, .7 * (1 - f.t))
            c = mix(c, night, step(-.10, -.03, wedge) * step(.10, .25, f.t) * .92)
            c = mix(c, hx("#1FA0C0"), step(.0, .08, wedge) * step(.18, .32, f.t))
            c = mix(c, hx("#1830B0"), edge)
        else:                                                                                                    # the side fins: blue rays on clear skin
            c = mix(fill(f, hx("#2C58A8")), hx("#4A9AB8"), .5 * step(-.1, .4, f.soft))
        return Skin(live(c, f, .30), rough=.50)
    return shape, colour, iris("#D8622A", "#6A3048", "#2A1838", streaks=.35)


KINDS = {      # name: recipe, how solid its fins are between the rays, metres for the sheets, (silver, rainbow, light through the fins, gain)
    "clown": (clown, {}, .08, (1.0, .10, .6, 1.0)),
    "tang": (tang, {}, .14, (1.0, .04, .8, .9)),
    "mandarin": (mandarin, {"pectoral": .12}, .07, (1.0, .05, .7, .9)),
}


def fish(name, **more) -> F.Fish:
    from aquarium.service.world import base
    row = next(s for s in base.read("home-reef")["species"] if s["name"] == name)
    recipe, clear, length, sheen = KINDS[name]
    return F.build(recipe, clear=clear, length=length, sheen=sheen, **F.from_row(row["body"]), **more)


def main():
    from aquarium.service.world import base
    rows = {s["name"]: s for s in base.read("home-reef")["species"]}
    for name in sys.argv[1:] or KINDS:
        f, body = fish(name), rows[name]["body"]
        print(f"\n{name}: {[len(q['faces']) for q in f.level]} triangles; its side fin {f.side()} (the scene file: { {k: body['side'].get(k) for k in ('at', 'up', 'long', 'area')} }); "
              f"wpo {f.wpo_cm(max(np.atleast_1d(rows[name]['length'])))} cm (the scene file: {rows[name]['wpo_cm']})")
        print("outline as drawn:", [[round(float(v), 3) for v in q] for q in f.outline()])


if __name__ == "__main__":
    main()
