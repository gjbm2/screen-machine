"""The terrarium's fish as recipes for the shared small-fish tool (aquarium/tools/scene_fish.py): the silver dollar (Metynnis) and a small silver tetra
with a black bar in its tail (Astyanax). 24 Dec 2026, stage "shapes".

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_fish OUT.jpg        # both beside their photographs
    from aquarium.tools import terrarium_fish as Q;  fish = Q.build("dollar")            # Q.LOOKS: dollar, dollar_spotted, tetra, tetra_pale

Outlines and marks were read off side-on photographs laid on a grid of body lengths (snout 0, tail's edge 1): dollar 011, tetra 009 in
<workspace>/assets/terrarium/references/photos (credits in each rows.json). Movement: the scene row's numbers, the ones that push them.
"""
from __future__ import annotations

import sys
from functools import lru_cache

import numpy as np

from aquarium.service.world import base
from aquarium.tools import noise as N
from aquarium.tools import scene_fish as F
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, tail
from aquarium.tools.assets_fish_shape import Fin, Paired, Shape, distance
from aquarium.tools.assets_surface import Skin

step = N.smoothstep
SIDE = [(.20, .035), (.27, .052), (.34, .050), (.45, .030), (.60, .006), (.78, -.018)]          # the dollar's side line


def dollar_shape() -> Shape:
    return Shape(
        top=[(0, .000), (.004, .018), (.018, .040), (.040, .064), (.072, .090), (.11, .114), (.156, .143), (.225, .183), (.294, .222), (.364, .243), (.44, .251), (.503, .217), (.558, .182), (.600, .152),
             (.6625, .114), (.711, .066), (.753, .030), (.785, .018), (.815, .020)],
        bottom=[(0, -.014), (.005, -.032), (.024, -.056), (.054, -.082), (.114, -.128), (.156, -.176), (.225, -.236), (.294, -.271), (.378, -.292), (.461, -.296), (.551, -.290), (.607, -.260), (.6625, -.200),
                (.697, -.145), (.725, -.086), (.752, -.060), (.785, -.058), (.815, -.062)],
        width=[(0, .002), (.006, .014), (.03, .028), (.07, .041), (.12, .051), (.19, .059), (.28, .061), (.38, .056), (.48, .046), (.58, .034), (.68, .022), (.76, .014), (.815, .008)],
        eye=(.103, .022, .038),
        dorsal=[Fin([(.444, .653, .346), (.468, .650, .318), (.50, .636, .283), (.535, .618, .238), (.565, .607, .195), (.589, .600, .168)], soft=14),
                Fin([(.668, .705, .128), (.70, .742, .098), (.735, .752, .046)], soft=3)],
        anal=[Fin([(.546, .642, -.357), (.59, .667, -.318), (.63, .704, -.257), (.67, .732, -.200), (.70, .756, -.146), (.725, .756, -.110)], soft=26)],
        tail=tail([(0, .985, .150), (0, 1.0, .128), (0, .962, .070), (0, .935, .010), (0, .926, -.028), (0, .930, -.066), (0, .952, -.130), (0, .985, -.200), (0, .970, -.215)], soft=19),
        pectoral=Paired(((.211, -.118), (.222, -.146)), [(.335, -.118), (.348, -.136), (.336, -.160), (.300, -.176)], out=22, soft=12),
        pelvic=Paired(((.40, -.288), (.425, -.290)), [(.485, -.312), (.465, -.318), (.440, -.312)], out=12, soft=6),
        gill=(.215, -.040, .100, .045), mouth=(.018, -.016), scale=.0125, scaled_from=.19, detail=1.6, ridge=(1.05, 1.02))


def tetra_shape() -> Shape:
    return Shape(
        top=[(0, .000), (.005, .014), (.017, .031), (.069, .065), (.134, .090), (.21, .108), (.315, .117), (.43, .115), (.52, .094), (.61, .078), (.70, .062), (.79, .046), (.84, .046)],
        bottom=[(0, -.008), (.006, -.026), (.043, -.063), (.134, -.108), (.237, -.130), (.34, -.133), (.445, -.122), (.55, -.097), (.65, -.062), (.73, -.030), (.795, -.024), (.84, -.028)],
        width=[(0, .002), (.006, .013), (.02, .024), (.06, .039), (.12, .049), (.2, .055), (.3, .056), (.42, .050), (.55, .037), (.68, .023), (.78, .014), (.84, .008)],
        eye=(.100, .014, .036),
        dorsal=[Fin([(.43, .605, .182), (.45, .605, .168), (.475, .590, .145), (.50, .570, .118), (.52, .550, .102)], soft=9), Fin([(.69, .720, .080), (.705, .732, .074), (.72, .738, .060)], soft=3)],
        anal=[Fin([(.555, .652, -.146), (.58, .662, -.128), (.62, .675, -.095), (.66, .698, -.066), (.705, .730, -.042)], soft=18)],
        tail=tail([(0, .985, .122), (0, 1.0, .112), (0, .982, .065), (0, .930, .020), (0, .905, .003), (0, .930, -.028), (0, .975, -.080), (0, .996, -.127), (0, .970, -.132)], soft=18),
        pectoral=Paired(((.214, -.066), (.222, -.086)), [(.350, -.070), (.360, -.088), (.345, -.106), (.315, -.114)], out=24, soft=10),
        pelvic=Paired(((.40, -.124), (.43, -.122)), [(.500, -.145), (.478, -.152), (.450, -.146)], out=12, soft=6),
        gill=(.205, -.015, .078, .032), mouth=(.022, -.020), scale=.0225, scaled_from=.19, detail=1.5, ridge=(1.0, 1.0))


def cheek(c, f, eye, r, gill):
    """The bony plates of a characin's head as the photographs show them: silver under and behind the eye, dark seams between, a dark slit at the gill.
    eye: its place; r: from it to the seam behind the cheek; gill: x of the gill's edge. Gives the colour and how much more metal there is."""
    x, y = f.x, f.y
    a, b = x - eye[0], y - eye[1]
    d = np.hypot(a, b * .85)
    plate = step(.62 * r, .72 * r, d) * step(.35 * r, -.1 * r, b) * (1 - step(gill - .012, gill, x + .10 * np.maximum(b, 0)))
    shine = np.clip(.62 + .45 * f.soft + .35 * f.fine, 0, 1) * plate
    c = mix(c, hx("#CFCEBE"), .72 * shine)
    seam = line(np.abs(d - r), .0016, .0028) * step(-.3 * r, .1 * r, a) * step(.9 * r, .5 * r, b)
    cross = line(np.abs(b + .62 * r + .30 * (a - r)), .0013, .0024) * step(.95 * r, 1.05 * r, d) * (1 - step(gill - .02, gill - .01, x))
    under = line(np.abs(d - .70 * r), .0011, .0022) * step(.2 * r, -.2 * r, b)
    slit = line(np.abs(x - gill + .16 * np.abs(b) + .5 * b * b), .0022, .0042) * step(1.3 * r, .7 * r, np.abs(b))
    c = mix(c, hx("#26241A"), np.clip(.62 * seam + .45 * cross + .35 * under + .70 * slit, 0, .85))
    top = step(.4 * r, .9 * r, b)
    return mix(c, hx("#2A2C1C"), .35 * top * step(gill, gill - .03, x)), .35 * shine


def dollar_paint(q):
    def colour(part, f):
        x, y, t = f.x, f.y, f.t
        if part == "body":
            c = mix(fill(f, hx(q["back"])), hx(q["flank"]), step(.06, .44, t + .06 * f.soft))
            c = c * (1 + .22 * f.soft * step(.2, .3, x))[..., None]                       # broad glints: the silver is never even
            c = mix(c, hx(q["belly"]), step(.48, .78, t + .05 * f.soft))
            pleat = np.sin(2 * np.pi * (x + .10 * y + .004 * f.soft) / .021) * step(.40, .55, t) * step(.24, .32, x) * (1 - step(.60, .70, x))      # the ribs show through behind the belly
            c = c * (1 + .06 * pleat + .09 * f.soft + .22 * (f.each - .5) * step(.17, .22, x))[..., None]
            c = mix(c, hx("#4A4A30"), .42 * f.rim * step(.18, .24, x) * (1 - .45 * step(.5, .8, t)))
            c = mix(c, hx("#F4F4E6"), .32 * f.spot * step(.18, .24, x) * f.each)
            head = 1 - step(.175, .225, x + .25 * np.maximum(y - .05, 0) + .008 * f.soft)
            c = mix(c, mix(fill(f, hx("#2E3220")), hx("#74766C"), step(.05, -.03, y + .010 * f.soft)), head * .85)
            c, extra = cheek(c, f, (.103, .022), .072, .212)
            lips = line(np.hypot((x - .010) / .020, (y + .013) / .006) * .006, .0030, .0040)
            c = mix(c, hx("#2A221C"), .75 * lips * step(.05, .03, x))
            c = mix(c, hx("#5A4438"), .55 * step(.055, .02, x) * step(-.01, .03, y))
            side = line(np.abs(y - np.interp(x, *np.array(SIDE).T)), .0016, .0022) * step(.20, .23, x)
            c = mix(c, hx("#5C5838"), .55 * side)
            spot = 1 - step(.7, 1.25, np.hypot((x - .335) / .021, (y - .066) / .031) + .25 * f.fine + .4 * (f.each - .5))
            c = mix(c, hx("#1C1C18"), .82 * spot * q["spot"])
            if q["spots"]:                                                 # faint round spots over the flank
                g = np.floor((x + .5 * (np.floor(y / .052) % 2) * .062) / .062), np.floor(y / .052)
                h = N._cellhash(np.stack([g[0], g[1], 0 * x], -1).astype(np.int64), 5)
                cx, cy = (g[0] + .5) * .062 - .5 * (g[1] % 2) * .062 + .018 * (h[..., 0] - .5), (g[1] + .5) * .052 + .016 * (h[..., 1] - .5)
                c = mix(c, hx("#3E3C28"), q["spots"] * (1 - step(.5, 1.1, np.hypot(x - cx, y - cy) / .0145 + .3 * f.fine)) * step(.24, .30, x) * step(.80, .60, t) * step(.08, .16, t))
            back = step(.10, .0, t)
            c = mix(c, hx("#3C3E26"), .5 * back)
            metal = np.clip(.12 + .48 * step(.10, .50, t) + .45 * (f.each - .5) + .22 * f.soft - .5 * spot - .2 * f.rim + extra, 0, .9)
            return Skin(live(c, f, .4), rough=.33 + .12 * f.rim, metal=metal)
        c = mix(fill(f, hx("#B9BCA8")), hx("#7E826C"), .5 * f.rim)
        if part == "dorsal":
            c = mix(c, hx("#8A6A54"), .5 * step(.35, .02, f.t))
            c = mix(c, hx("#3A3C30"), .55 * step(.72, .98, f.t + .1 * f.soft))
        if part == "anal":
            front = 1 - step(.25, .85, f.spot + .15 * f.soft)              # orange, strongest at its front
            c = mix(c, hx(q["anal"]), np.clip(front * (.55 + .5 * f.t), 0, 1))
            c = mix(c, hx("#3A3428"), .55 * step(.86, .99, f.t))
        if part == "tail":
            c = mix(c, hx("#30332C"), .75 * step(.84, .98, f.t + .05 * f.soft))
        if part == "pelvic":
            c = mix(c, hx(q["anal"]), .5)
        return Skin(c, rough=.38)
    return colour


def tetra_paint(q):
    def colour(part, f):
        x, y, t = f.x, f.y, f.t
        if part == "body":
            c = mix(fill(f, hx(q["back"])), hx("#A2A596"), step(.12, .40, t + .04 * f.soft))
            c = mix(c, hx("#B4B7B0"), step(.55, .80, t))
            c = c * (1 + .16 * (f.each - .5) * step(.17, .22, x) + .06 * f.soft)[..., None]
            c = mix(c, hx("#4E4A34"), .62 * f.rim * step(.18, .24, x) * (1 - .75 * step(.35, .6, t)))
            band = line(np.abs(y - (.016 - .014 * step(.3, .8, x))), .007, .010) * step(.24, .34, x)
            c = mix(c, hx("#D6CC8A"), .55 * band * (1 - step(.66, .74, x)))                        # a pale brass band, and the dark line under it
            dark = line(np.abs(y - (.004 - .008 * step(.3, .8, x))), .0035, .0045) * step(.30, .50, x) * q["line"]
            bar = line(np.abs(y - .000), .0135, .006) * step(.68, .76, x + .02 * f.soft + .03 * (f.each - .5))
            c = mix(c, hx("#14130F"), np.clip(.55 * dark + .92 * bar, 0, 1))
            pepper = step(.35, .75, N.perlin(np.stack([x * 230, y * 230, 0 * x], -1), 4)) * step(.05, .0, np.abs(x - .245)) * step(-.03, .02, y)
            c = mix(c, hx("#2A281E"), .5 * pepper)
            head = 1 - step(.17, .21, x + .006 * f.soft)
            c = mix(c, mix(fill(f, hx("#6A6242")), hx("#A8AAA4"), step(.035, -.010, y + .008 * f.soft)), head * .85)
            c, extra = cheek(c, f, (.100, .014), .060, .203)
            metal = np.clip(extra + .62 * step(.20, .42, t) + .08 + .30 * (f.each - .5) - .7 * np.maximum(.5 * dark, bar), 0, .85)
            return Skin(live(c, f, .4), rough=.34 + .10 * f.rim, metal=metal)
        c = mix(fill(f, hx("#D6D8C4")), hx("#B4B498"), .4 * f.rim)
        if part == "tail":
            c = mix(c, hx("#C9BC62"), .55 * (1 - step(.45, .95, f.t)) * q["yellow"])
            c = mix(c, hx("#14130F"), .92 * step(.0105, .004, np.abs(y)) * (1 - step(.30, .55, f.t)))
        if part == "anal":
            c = mix(c, hx("#C98E5A"), .5 * (1 - step(.3, .8, f.spot)))
        return Skin(c, rough=.36)
    return colour


DOLLAR = dict(back="#3A4022", flank="#85875F", belly="#A3A29C", anal="#E07A1A", spot=1.0, spots=0.0)
SPOTTED = dict(DOLLAR, back="#443E20", flank="#8E8450", belly="#A89C80", anal="#D8541A", spot=.8, spots=.38)
TETRA = dict(back="#7A6E48", line=.8, yellow=1.0)
TETRA_PALE = dict(back="#8A8262", line=.45, yellow=.5)


def _look(name, shape, paint, q, eye):
    def recipe():
        return shape(), paint(q), iris(*eye[:3], streaks=eye[3])
    recipe.__name__ = recipe.__qualname__ = name
    return recipe


@lru_cache(None)
def _rows():
    return {s["name"]: s["body"] for s in base.read("terrarium")["species"] if s["name"] in ("dollar", "tetra")}


def kinds():
    clear = {"pectoral": .06, "tail": lambda t: 1 - .62 * step(.10, .55, t), "dorsal": lambda t: 1 - .55 * step(.10, .5, t), "anal": lambda t: 1 - .35 * step(.3, .9, t), "pelvic": .2}
    glass = {"pectoral": .03, "dorsal": .10, "anal": .14, "tail": lambda t: .10 + .85 * (1 - step(.10, .45, t)), "pelvic": .08}
    k = lambda name, row, shape, paint, q, eye, L, c, size, sheen: F.Kind(_look(name, shape, paint, q, eye), **F.from_row(_rows()[row]), length=L, sheen=sheen, clear=c, size=size)      # noqa: E731
    de, te = ("#B8A028", "#9A9C88", "#5A5C48", .3), ("#B4AC70", "#A6A890", "#6A6A58", .2)
    return {"dollar": k("dollar", "dollar", dollar_shape, dollar_paint, DOLLAR, de, .115, clear, 1024, (1.0, .20, .45, .85)),
            "dollar_spotted": k("dollar_spotted", "dollar", dollar_shape, dollar_paint, SPOTTED, de, .115, clear, 1024, (1.0, .20, .45, .85)),
            "tetra": k("tetra", "tetra", tetra_shape, tetra_paint, TETRA, te, .05, glass, 512, (1.0, .25, .35, .95)),
            "tetra_pale": k("tetra_pale", "tetra", tetra_shape, tetra_paint, TETRA_PALE, te, .05, glass, 512, (1.0, .25, .35, .95))}


LOOKS = ("dollar", "dollar_spotted", "tetra", "tetra_pale")


@lru_cache(None)
def build(name):
    return F.build(kinds()[name])


def sheet(out):
    from aquarium.tools import terrarium_draw as D
    from aquarium.tools.common import workspace
    ph = workspace() / "assets" / "terrarium" / "references" / "photos"
    see = lambda n, v=(90, 0), **k: F.picture(build(n), (820, 560), view=v, water=(.012, .030, .020), light=2.6, room=(1.2, .07, .09, 5.0), **k)      # a planted tank's room: dark walls, a dark bed      # noqa: E731
    print(D.beside([[see("dollar"), (ph / "dollar" / "011.jpg", (.05, .10, .85, .86)), (ph / "dollar" / "007.jpg", (.1, .1, .95, .95))],
                    [see("dollar_spotted", (60, 10)), see("dollar", (15, 0)), (ph / "dollar" / "012.jpg", (0, 0, 1, 1))],
                    [see("tetra"), (ph / "tetra" / "009.jpg", (.05, .1, .9, .8)), see("tetra", (40, -10))]], out, 460, ["the silver dollar, photographs", "from other sides, a photograph", "the tetra, a photograph"]))


def export():
    """SM_Terrarium_SilverDollar_*, SM_Terrarium_Tetra_* and their maps, and the rows for the scene's Unreal script (assets/terrarium/fish-rows.json)."""
    import json
    from aquarium.tools import scene_glb as G
    rows = {}
    for kind, a, b in (("SilverDollar", "dollar", "dollar_spotted"), ("Tetra", "tetra", "tetra_pale")):
        q = F.write("Terrarium", kind, build(a), looks={1: build(b)}, material="FishClear")
        print(kind, "side", build(a).side(), "wpo_cm", build(a).wpo_cm(.125 if a == "dollar" else .056))
        for k, v in q.items():
            if k == "numbers":
                rows.setdefault(k, {}).setdefault("fish", {}).update(v["fish"])
            else:
                rows.setdefault(k, {}).update(v)
    (G.folder("terrarium") / "fish-rows.json").write_text(json.dumps(rows, indent=1, default=lambda x: np.asarray(x).tolist()))


if __name__ == "__main__":
    export() if sys.argv[1:] == ["export"] else sheet(sys.argv[1])
