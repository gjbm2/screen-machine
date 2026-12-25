"""The planted view's small fish as recipes for the shared small-fish tool (aquarium/tools/scene_fish.py): the cardinal tetra (Paracheirodon axelrodi, the discus
tank's) in two looks, and the neon tetra (P. innesi, the green tank's), the same outline in the neon's paint.

    from aquarium.tools import planted_tetra as T, scene_fish as F
    F.picture(F.build(T.cardinal))               # T.duller: its second look; T.neon, T.neon_pale

Outline and marks: photograph 038 (CHUCAO, CC BY-SA 3.0), side on, laid on a grid of body lengths; begun from the shared tool's own trial cardinal
(aquarium/handover/wip/platform/fish/kinds.py). Movement: the scene row's numbers, the ones that push it.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import fill, hx, iris, line, live, mix, tail
from aquarium.tools.assets_fish_shape import Fin, Paired, Shape, distance
from aquarium.tools.assets_surface import Skin
from aquarium.tools.scene_fish import Kind

step = N.smoothstep
SCENE = Path(__file__).resolve().parents[1] / "scene" / "planted.json"           # the world's: only read here
LOW = [(.09, .030), (.2, .026), (.35, .016), (.5, .026), (.7, .036), (.775, .044)]           # the blue stripe's two edges
HIGH = [(.09, .046), (.15, .072), (.25, .088), (.35, .094), (.5, .086), (.6, .077), (.7, .061), (.775, .050)]


def between(x, pts):
    p = np.asarray(pts, float)
    return np.interp(x, p[:, 0], p[:, 1])


def shape() -> Shape:
    return Shape(
        top=[(0, -.0075), (.006, .001), (.02, .02), (.05, .045), (.1, .070), (.14, .087), (.2, .107), (.25, .118), (.3, .126), (.4, .133), (.45, .128), (.5, .115), (.55, .105), (.6, .095), (.65, .082), (.7, .070), (.75, .058), (.8, .055), (.84, .057)],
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


def paint(q):
    """q: the look. `red_from`: where the red below the stripe begins and is full; `silver`: how much of the belly is silver."""
    back, blue, red, white, glass = (hx(q[k]) for k in ("back", "blue", "red", "white", "glass"))
    ends = q.get("ends", .775)

    def colour(part, f):
        x, y = f.x, f.y
        lo, hi = between(x, LOW), between(x, HIGH)
        if part == "body":
            c = mix(fill(f, back), hx("#62543A"), step(.0, .30, f.t))
            c = mix(c, back * .30, .80 * f.rim * step(.20, .28, x))                                        # the back's dark net of scales
            low = between(x, q["low"])                                                                      # above this it is red, below silver
            under = step(.002, -.004, y - lo)
            coming = step(*q["red_from"], x + .03 * f.soft + .015 * f.fine)
            c = mix(c, white, under * (1 - coming))
            c = mix(c, red, under * coming)
            c = mix(c, hx("#7E0604"), under * coming * np.clip(.80 * f.rim + .55 * step(.35, .8, f.each) * step(-.3, .5, f.soft) + .30 * step(.50, .72, x), 0, .8))   # the red's own darker scales
            silver = step(.008, -.014, y - low + .010 * f.soft + .010 * f.fine + .010 * (f.each - .5)) * under
            c = mix(c, white, silver)
            c = mix(c, hx("#FF4A34"), under * coming * (1 - silver) * .30 * f.spot)
            face = 1 - step(.105, .165, x + .03 * f.soft + .015 * f.fine)
            c = mix(c, mix(fill(f, hx("#10141C")), hx("#B7AEB0"), step(.012, -.030, y + .008 * f.soft)), face * .92)     # a black crown over a silver cheek
            c = mix(c, hx("#1C74DC"), line(np.abs(y - (.040 + .10 * (x - .09))), .005, .008) * step(.03, .07, x) * (1 - step(.10, .14, x)) * .6)   # the blue goes on over the eye
            rise = np.clip((y - lo) / np.maximum(hi - lo, 1e-4), 0, 1)
            stripe = step(-.004, .004, y - lo) * step(-.004, .004, hi - y) * step(.085, .11, x) * (1 - step(ends - .010, ends + .010, x))
            bright = mix(mix(fill(f, hx(q["cyan"])), blue, step(.30, .80, rise + .20 * (f.each - .5))), hx("#062478"), step(.72, 1.0, rise + .12 * f.soft))
            c = mix(c, mix(bright, hx("#9CF0FF"), np.maximum(.45 * f.spot * step(.3, .8, f.each), .7 * step(.12, .30, N.perlin(np.stack([x * 260, y * 330, 0 * x], -1), 9))) * (1 - .8 * rise)), stripe)
            spark = line(np.abs(y - lo + .004), .007, .005) * step(.14, .2, x) * (1 - step(.44, .56, x)) * step(.35, .7, f.each)
            c = mix(c, hx("#C9B8F0"), .75 * spark)                                                          # violet-white glints along its lower edge
            c = mix(c, hx("#1A0C08"), line(distance(x, y, [(.54, -.105), (.62, -.080), (.70, -.044)]), .0035, .003) * .55)
            metal = np.maximum(np.maximum(.97 * stripe, .80 * np.maximum(silver, under * (1 - coming))), np.maximum(.8 * spark, .55 * face * step(.03, -.03, y)))      # the stripe at 0.97: planted_tetra_skin.hlsl knows it by that
            return Skin(live(c, f, .45), rough=.36 + .10 * f.rim, metal=metal)
        c = mix(fill(f, glass), hx("#B9BEB4"), .4 * f.rim)
        if part == "tail":
            c = mix(c, red, (1 - step(.14, .48, f.t + .06 * f.soft)) * q["tail"])
        if part == "anal":
            c = mix(c, red, (1 - step(.05, .40, f.t)) * .7)
        return Skin(c, rough=.35)
    return colour


CARDINAL = dict(back="#3C3220", blue="#0A62E0", red="#DE1408", white="#E8EAF0", glass="#D8E0E2", cyan="#18B4F8", tail=.90, red_from=(.10, .17),
                low=[(.1, -.02), (.15, -.066), (.3, -.082), (.42, -.102), (.52, -.2), (.9, -.2)])
DULLER = dict(CARDINAL, back="#4A3C24", blue="#1470C8", red="#C4240E", cyan="#2EC4E0", tail=.75, low=[(.1, -.02), (.15, -.056), (.3, -.070), (.42, -.090), (.54, -.2), (.9, -.2)])
NEON = dict(CARDINAL, back="#4C4A34", blue="#0C6CD8", red="#D81C10", white="#DCE2E0", cyan="#20C8F0", tail=.45, red_from=(.40, .52), ends=.70,
            low=[(.1, .0), (.38, -.02), (.46, -.092), (.54, -.2), (.9, -.2)])
PALE = dict(NEON, back="#5C5A40", blue="#1E7CCC", red="#C83020", tail=.35)


def _look(name, q):
    def recipe():
        return shape(), paint(q), iris("#EEF2F2", "#C8D4D8", "#2E4A5C", streaks=.20)
    recipe.__name__ = recipe.__qualname__ = f"tetra_{name}"
    return recipe


BODY = next(r for r in json.loads(SCENE.read_text())["species"] if r["name"] == "cardinal")["body"]
STROKE = {"swing": tuple(BODY["swing"]), "wave": BODY["wave"], "pivot": BODY["pivot"], "bend_full": BODY["bend_most"], "amp_full": BODY["amp_most"]}
CLEAR = {"pectoral": .02, "dorsal": .05, "anal": .10, "tail": lambda t: .05 + .90 * (1 - step(.16, .50, t)), "pelvic": .06}
_kind = lambda name, q: Kind(_look(name, q), STROKE, {"swing": .7}, length=.030, sheen=(1.0, .25, .35, 1.25), clear=CLEAR, size=512)      # noqa: E731
cardinal, duller, neon, neon_pale = (_kind(n, q) for n, q in (("cardinal", CARDINAL), ("duller", DULLER), ("neon", NEON), ("neon_pale", PALE)))
LOOKS = {"cardinal": cardinal, "duller": duller, "neon": neon, "neon_pale": neon_pale}


@lru_cache(None)
def build(name):
    """A look, ready to draw or write: its fins clear, rays and all."""
    from aquarium.tools.planted_discus import clearer
    from aquarium.tools.scene_fish import build as made
    return clearer(made(LOOKS[name]), .42, 7)


STRIPE = (1.0, .4, .7, 0.0)                                        # planted_tetra_skin.hlsl: how much of the surface's light the stripe mirrors, its own gain, how blue (run 5 round 2: .55 and no blue left it blotchy and pale)


def own_numbers(name):
    """The vector of planted_tetra_skin.hlsl."""
    return {"Stripe": STRIPE}


def shaders(name=None):
    """scene_fish.picture's `runs`: fins_move.hlsl, and fish_skin.hlsl with the stripe's own piece in it, run as they stand."""
    from aquarium.tools import scene_fish as F
    from aquarium.tools.shader_run import compiled, text
    code = text("fins_tank_water", "fish_skin")
    for a, b in (("max(fwidth(LP.x), fwidth(LP.z))", "Wide"), ("Parameters.TangentToWorld", "TBN"), ("Parameters.TwoSidedSign", "1.0"), ("float3 orm = ", text("planted_tetra_skin") + "\nfloat3 orm = ")):
        assert a in code, a
        code = code.replace(a, b, 1)
    skin = compiled(code, {**F.SKIN_IN, "Stripe": 4}, F.SKIN_OUT, ["BaseTex", "NormalTex", "OrmTex"])
    return {"move": F.mover(), "skin": lambda **k: skin(**k, Stripe=STRIPE)}
