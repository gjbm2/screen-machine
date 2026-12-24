"""One material for every small fish of the new scenes: a wave down the spine, two rowing fins if it has them, and the reef's fish skin. A kind is an instance:
its maps and its vectors, made by aquarium/tools/scene_fish.py. How a scene uses it: aquarium/handover/platform/fish-drawing.md.

    def fish():
        aq_scene_fish.fish(S)                                           # a tank; in open water: water=W.fish (aq_open_water)
        aq_scene_fish.instances(S)                                      # one for each kind and look of the spec's numbers["fish"]
    bring, materials, level, still, live, leave = S.steps(dress, {"fish": fish})

Shaders: fins_move.hlsl (the movement), fish_skin.hlsl (the skin, the reef's own file, unchanged) behind the water's text: fins_tank_water.hlsl, or another
that ends with a struct `aq` of the same functions (aq.hlsl is one, open_water.hlsl another)."""
import os

import unreal
from aq_lib import PROJECT, ROOT, eal, log

SM = unreal.MaterialShadingModel
WHITE, FLAT = "/Engine/EngineResources/WhiteSquareTexture", "/Engine/EngineMaterials/DefaultNormal"
LIT_LEVEL = ROOT + "/TankShell/MPC_TankShell"                            # `Lamp`: the tanks' lamps, 0..1, which the service sets
# a kind that gives none of its own; scene_fish.py's Fish.numbers names them all
VECTORS = {"Stroke": (.02, -.05, .12, 1.05), "Body": (.38, 1.3, 1, 0), "Blade": (.6, .66, .5, 1.35), "Beat": (0, .42, .035, .35),
           "Root": (.05, 0, .25, .6), "Arm": (1, 0, 0, .2), "Chord": (0, 1, 0, .55)}
SKIN = {"Sheen": (1.0, .22, .6, 1.0), "Scales": (1e4, 0, 0, 0)}
TANK = {"LampA": (0, 0, 60, 40), "LampB": (0, 0, 60, 40), "Room": (1.6, .25, .30, 5.0), "Warm": (1.0, .97, .90, 1.0)}


def extra(g, i):
    """The record's own number i of a kind (x[i]), this frame's and the last one's."""
    return g.extra(i)


def _own(part, g):
    """A scene's own piece: {"code": text, or the name of a file in Shaders; "inputs": {name: node}}, or a function of the graph that gives it."""
    part = part(g) if callable(part) else part
    if not part:
        return "", {}
    code = part["code"]
    if "\n" not in code and ";" not in code:
        with open(os.path.join(PROJECT, "Shaders", code + ".hlsl"), encoding="utf-8") as f:
            code = f.read()
    return code, dict(part.get("inputs") or {})


def tank_water(g):
    """What silver shows inside a lamp-lit tank. The shell's own sheet takes the water's colour out afterwards."""
    level = g.once("CollectionParameter", collection=eal.load_asset(LIT_LEVEL), parameter_name="Lamp")
    warm = g.custom("lit", "return float4(Warm.rgb, Warm.w * Lamp);", {"Warm": g.vector("Warm", TANK["Warm"]), "Lamp": level}, 4)
    return {"code": "fins_tank_water", "inputs": {**{n: g.vector(n, TANK[n]) for n in ("LampA", "LampB", "Room")}, "Warm": (warm, "return")}}


def fish(S, name="Fish", water=None, own_move=None, own_skin=None, cm=60.0, clear=False):
    """The material, once a scene. water: the scene's (left out: a tank). own_move, own_skin: the scene's own piece of movement or paint (_own above; the page says
    what each may read and change). cm: the furthest any of its fish's own movement goes. clear: a second material for fins one sees through (the maps' fourth
    channel, scattered dot by dot): it costs more than a solid one, so only the kinds that need it take it."""
    g = S.graph(name, shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, **({"blend_mode": unreal.BlendMode.BLEND_MASKED, "dither_opacity_mask": True} if clear else {}))
    vc, r, ez = g.once("VertexColor"), g.record(), g.axis(0, 0, 1)
    code, more = _own(own_move, g)
    x = g.custom("extra", "return float2(A, B);", {"A": extra(g, 0), "B": extra(g, 1)}, 2)
    move = g.custom("fins move", S.code("fins_move", OWN=code),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Part": g.node("TextureCoordinate", coordinate_index=1),
                     "Fin": g.node("TextureCoordinate", coordinate_index=2), "VC": (vc, "RGB"), "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": ez, **r, "X": x,
                     **{n: g.vector(n, v) for n, v in VECTORS.items()}, **more}, 3, [("Turned", 4)])
    g.moved((move, "return"), cm)
    scales = g.vector("Scales", SKIN["Scales"])
    lp = g.custom("scales", "return LP * Scales.x;", {"LP": g.node("LocalPosition"), "Scales": scales}, 3)     # the skin's own lattice is some 42 to a body; so fine that it fades out where scales are painted
    head, seen = _own(water or tank_water, g)
    paint, more = _own(own_skin, g)
    skin = S.code("fish_skin")
    if paint:                                                              # after the water's own gain on the colour, before anything reads it
        at = "float3 orm = "
        if at not in skin:
            raise ValueError("fish_skin.hlsl has changed: no line begins %r" % at)
        skin = skin.replace(at, paint + "\n" + at, 1)
    maps = {"BaseTex": g.texture("BaseTex", WHITE), "NormalTex": g.texture("NormalTex", FLAT, "NORMAL"), "OrmTex": g.texture("OrmTex", WHITE, "LINEAR_COLOR")}
    c = g.custom("fins skin", head + "\n" + skin,
                 {**g.place(), "UV": g.node("TextureCoordinate"), "VC": (vc, "RGB"), **maps, "UpTurn": g.vertex(move, "Turned"), "LP": g.vertex(lp), "Seed": g.vertex(g.seed()),
                  "Sheen": g.vector("Sheen", SKIN["Sheen"]), **seen, **more}, 3,
                 [("Nrm", 3), ("Rough", 1), ("Metal", 1), ("Spec", 1), ("Sss", 3), ("Glow", 3)])
    g.outputs(c, BASE_COLOR="return", NORMAL="Nrm", ROUGHNESS="Rough", METALLIC="Metal", SPECULAR="Spec", EMISSIVE_COLOR="Glow", SUBSURFACE_COLOR="Sss")
    if clear:
        g.outputs(g.custom("clear", "return BaseTex.Sample(BaseTexSampler, UV).a;", {"BaseTex": maps["BaseTex"], "UV": g.node("TextureCoordinate")}, 1), OPACITY_MASK="return")
    return g.done()


def lamps(S):
    """The bar lamp of each TV's tank as the shell hangs it (the tank's record): LampA, LampB. A fish mirrors the nearer one."""
    out = []
    for e in S.tank["screens"].values():
        L = e["lights"]
        if L:
            y = [l["loc"][1] + s * max(l["width"], l["height"]) / 2 for l in L for s in (-1, 1)]
            out.append((sum(l["loc"][0] for l in L) / len(L), (min(y) + max(y)) / 2, sum(l["loc"][2] for l in L) / len(L), (max(y) - min(y)) / 2))
    return dict(zip(("LampA", "LampB"), (out * 2)[:2])) if out else {}


def instances(S, rows=None, **vectors):
    """MI_<Name>_<material>_<kind>[_v1] for each row of the spec's numbers["fish"] (scene_fish.write makes them). vectors: for all of them, e.g. Room=(...)."""
    seen = {**(lamps(S) if S.tank else {}), **vectors}
    made = {}
    for kind, r in (S.spec["numbers"]["fish"] if rows is None else rows).items():
        made[kind] = S.instance("%s_%s" % (r["material"], kind), r["material"], textures=r["textures"], vectors={**r["vectors"], **seen})
    log("fish of", S.name, ":", ", ".join(made) or "none")
    return made
