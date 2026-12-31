"""M_Worm: the Christmas tree worms' one material. Every vertex is placed by Shaders/worm_move.hlsl from what its texture coordinates and
colour say it is; how far the worm has gone in comes in the floats of its instance, this frame's and the last one's. No textures."""
import unreal
from aq_lib import setp

SM = unreal.MaterialShadingModel


def worm(Aq, look):
    """Aq: aq_materials' graph class."""
    g = Aq("M_Worm", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, tangent_space_normal=False,
           used_with_instanced_static_meshes=True, used_with_nanite=True)
    uv0, uv1 = g.node("TextureCoordinate", coordinate_index=0), g.node("TextureCoordinate", coordinate_index=1)
    calm = g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)

    def axis(x, y, z):                                  # this instance's own axis in the world, as long as its scale
        t = g.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                   transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.wire(g.node("Constant3Vector", constant=unreal.LinearColor(x, y, z, 0)), "", t, "")
        return t

    move = g.shader("worm", ("worm_move", "worm_place"), look,
                    {"LP": g.node("LocalPosition"), "WP": calm, "UV0": uv0, "UV1": uv1, "VC": g.vertex_colour(),
                     "Ex": axis(1, 0, 0), "Ey": axis(0, 1, 0), "Ez": axis(0, 0, 1),
                     "Phase": g.was(g.own(0), g.own(1)), "Seed": g.own(10), "Form": g.own(11), "S0": g.mpc("Surge0"), "PhaseNow": g.swell()},
                    3, [("Nrm", 3), ("Tell", 4)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    skin = g.sea("worm skin", ("reef_common", "worm", "reef_end"), look, ("Caustic",),
                 {**g.place(), "WP": calm, "Time": g.clock(), "N": g.vertex(move, "Nrm"), "Tell": g.vertex(move, "Tell"),
                  "Fringe": g.scalar("Fringe", 0.55), "Light": g.vector("Light", (0.75, 0.02, 0, 0))},
                 3, [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Sss", 3), ("Glow", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"),
                      ("Sss", "SUBSURFACE_COLOR"), ("Glow", "EMISSIVE_COLOR")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=8.0)
    return g.done()
