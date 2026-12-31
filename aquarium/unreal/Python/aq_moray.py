"""M_Moray: the moray's one material. Shaders/moray_move.hlsl lays the mesh along the neck's curve and works the jaw and the gill; the skin is the
fishes' own (fish_skin.hlsl), told of no scales and no silver, and darker the deeper in the hole it is. The numbers come from
aquarium/tools/moray_shape.py (VECTORS)."""
import unreal
from aq_lib import TEX, setp

SM = unreal.MaterialShadingModel
WHITE, FLAT = TEX + "/T_White", TEX + "/T_Flat"


def moray(Aq, look):
    """Aq: aq_materials' graph class."""
    g = Aq("M_Moray", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, tangent_space_normal=False,
           used_with_instanced_static_meshes=True, used_with_nanite=True)
    pair = lambda i: g.was(g.own(i), g.own(i + 1))      # noqa: E731
    vc = g.once("VertexColor")
    k = g.custom("bends", "return float3(A, B, C);", {"A": pair(12), "B": pair(14), "C": pair(16)}, 3)
    move = g.shader("moray", ("moray_move", "moray_place"), look,
                    {"LP": g.node("LocalPosition"), "VC": (vc, "RGB"), "Phase": pair(0), "Amp": pair(2), "Bend": pair(4), "Pect": pair(6), "Pamp": pair(8), "K": k,
                     **{n: g.vector(n, v) for n, v in (("Hinge", (10, -1.03, 23.3, -1.15)), ("Skull", (14, 24, 0.07, 0.3)), ("Reach", (-20, 90, 0, 0)),
                                                       ("Range", (0.9, 1.2, 0.8, 1.2)), ("Jaw", (0.05, 0.19, 0.6, 0)))}},
                    3, [("Spin", 4)])

    def out_of_the_instance(what, pin):
        t = g.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                   transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.wire(what, pin, t, "")
        return t
    g.to(out_of_the_instance(move, "return"), "", "WORLD_POSITION_OFFSET")
    # the turn as axis times angle: a direction with a length, made a unit axis again in the skin's node. The transform brings the instance's scale in.
    turn = g.custom("turn", "return Spin.xyz;", {"Spin": (move, "Spin")}, 3)
    one = g.node("Constant3Vector", constant=unreal.LinearColor(0, 0, 1, 0))
    spin = g.vertex(g.custom("axis", "return float4(Turn / max(length(One), 1e-6), Spin.w);",
                             {"Turn": out_of_the_instance(turn, ""), "One": out_of_the_instance(one, ""), "Spin": (move, "Spin")}, 4))
    up = g.custom("turned", "float a = length(Spin.xyz); return float4(a > 1e-4 ? Spin.xyz / a : float3(0, 0, 1), a);", {"Spin": spin}, 4)
    # Sheen: no silver, no colours in it, the fin's light, and how bright: in the hole the dark that a lit scene alone would not give
    sheen = g.custom("in the hole", "return float4(0, 0, 0.6, Gain.x * lerp(Gain.y, 1.0, smoothstep(-10.0, 5.0, Spin.w)));",
                     {"Spin": spin, "Gain": g.vector("Gain", (1.0, 0.12, 0, 0))}, 4)
    # LP: only the scales read it; a position that runs away from pixel to pixel shows none
    c = g.shader("skin", ("fish_skin",), look,
                 {**g.place(), "UV": g.node("TextureCoordinate"), "VC": (vc, "RGB"), "BaseTex": g.texture("BaseTex", WHITE),
                  "NormalTex": g.texture("NormalTex", FLAT, "NORMAL"), "OrmTex": g.texture("OrmTex", WHITE, "LINEAR_COLOR"),
                  "UpTurn": up, "LP": g.custom("no scales", "return LP * 1000.0;", {"LP": g.vertex(g.node("LocalPosition"))}, 3), "Seed": g.vertex(g.own(10)), "Sheen": sheen}, 3,
                 [("Nrm", 3), ("Rough", 1), ("Metal", 1), ("Spec", 1), ("Sss", 3), ("Glow", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Metal", "METALLIC"), ("Spec", "SPECULAR"), ("Glow", "EMISSIVE_COLOR"),
                      ("Sss", "SUBSURFACE_COLOR")):
        g.to(c, out, prop)
    setp(g.m, max_world_position_offset_displacement=60.0)
    return g.done()
