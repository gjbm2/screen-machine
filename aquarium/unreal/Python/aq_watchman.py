"""M_Pistol, the pistol shrimp's material, and M_Burrow, the sand at its hole (the goby itself wears M_Fish). Every joint and every heap of sand
is placed by Shaders/pistol_move.hlsl and burrow_move.hlsl from the floats of the instance, this frame's and the last one's."""
import unreal
from aq_lib import TEX, setp

SM = unreal.MaterialShadingModel


def _parts(g):
    """What both read of their instance, and its axes in the world, as long as its scale."""
    pair = lambda i: g.was(g.own(i), g.own(i + 1))      # noqa: E731

    def axis(x, y, z):
        t = g.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                   transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.wire(g.node("Constant3Vector", constant=unreal.LinearColor(x, y, z, 0)), "", t, "")
        return t

    k = g.custom("own three", "return float3(A, B, C);", {"A": pair(12), "B": pair(14), "C": pair(16)}, 3)
    return {"LP": g.node("LocalPosition"), "VC": g.vertex_colour(), "Phase": pair(0), "Amp": pair(2), "Bend": pair(4), "Pect": pair(6), "Pamp": pair(8),
            "K": k, "Seed": g.own(10), "Ex": axis(1, 0, 0), "Ey": axis(0, 1, 0), "Ez": axis(0, 0, 1)}


def pistol(Aq, look):
    g = Aq("M_Pistol", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, tangent_space_normal=False,
           used_with_instanced_static_meshes=True, used_with_nanite=True)
    move = g.shader("pistol", ("pistol_move", "pistol_place"), look, _parts(g), 3, [("Spin", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    skin = g.shader("shell", ("pistol_skin",), look,
                    {**g.place(), "UV": g.node("TextureCoordinate"), "VC": g.vertex_colour(), "BaseTex": g.texture("BaseTex", TEX + "/T_White"),
                     "NormalTex": g.texture("NormalTex", TEX + "/T_Flat", "NORMAL"), "OrmTex": g.texture("OrmTex", TEX + "/T_White", "LINEAR_COLOR"),
                     "Spin": g.vertex(move, "Spin"), "Seed": g.vertex(g.own(10))}, 3,
                    [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Sss", 3), ("Glow", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Sss", "SUBSURFACE_COLOR"), ("Glow", "EMISSIVE_COLOR")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=20.0)
    return g.done()


def burrow(Aq, look):
    """The reef's own sand (sand.hlsl, M_Sand's textures), so that nobody sees where the mesh ends."""
    g = Aq("M_Burrow", shading_model=SM.MSM_DEFAULT_LIT, two_sided=False, tangent_space_normal=False, used_with_instanced_static_meshes=True, used_with_nanite=True)
    own = _parts(g)
    move = g.shader("burrow", ("burrow_move", "burrow_place"), look, own, 3, [("Tell", 4)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    calm = g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    place = g.vertex(g.custom("burrow place", "return float4(VC.rgb, 0);", {"VC": g.vertex_colour()}, 4))
    c = g.sea("burrow sand", ("burrow_head", "reef_common", "sand", "burrow_sand", "reef_end"), look, ("Caustic",),
              {**g.place(), "WP": calm, "Time": g.clock(), "VC": g.vertex_colour(), "Place": place, "Tell": g.vertex(move, "Tell"),
               "Ex": g.vertex(own["Ex"]), "Ey": g.vertex(own["Ey"]), "BaseTex": g.texture("BaseTex", TEX + "/T_SandColor"),
               "NormalTex": g.texture("NormalTex", TEX + "/T_SandNormal", "NORMAL"), "NoiseTex": g.texture("NoiseTex", TEX + "/T_Noise", "LINEAR_COLOR"),
               "Fringe": g.scalar("Fringe", 0.55), "Tissue": g.vector("Tissue", (1, 1, 1, 1))}, 3,
              [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Sss", 3), ("Glow", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"), ("Glow", "EMISSIVE_COLOR")):
        g.to(c, out, prop)
    setp(g.m, max_world_position_offset_displacement=20.0)     # as its species says (watchman.py, wpo_cm)
    return g.done()


def watchman(Aq, look):
    return {"pistol": pistol(Aq, look), "burrow": burrow(Aq, look)}
