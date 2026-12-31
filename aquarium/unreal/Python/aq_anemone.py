"""M_Anemone: the sea anemones' one material. Every vertex is placed by Shaders/anemone_move.hlsl from what its texture coordinates and
colour say it is; what the world says (openness, touches) comes in the floats of its instance, this frame's and the last one's."""
import unreal
from aq_lib import TEX, setp

SM = unreal.MaterialShadingModel
FORMS = ("Column", "Foot", "Shaft", "Tip")


def anemone(Aq, look):
    """Aq: aq_materials' graph class."""
    g = Aq("M_Anemone", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=False, tangent_space_normal=False,
           used_with_instanced_static_meshes=True, used_with_nanite=True)
    pair = lambda i: g.was(g.own(i), g.own(i + 1))      # noqa: E731
    uv0, uv1 = g.node("TextureCoordinate", coordinate_index=0), g.node("TextureCoordinate", coordinate_index=1)
    calm = g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)

    def axis(x, y, z):                                  # this instance's own axis in the world, as long as its scale
        t = g.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                   transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.wire(g.node("Constant3Vector", constant=unreal.LinearColor(x, y, z, 0)), "", t, "")
        return t

    move = g.shader("anemone", ("anemone_move", "anemone_place"), look,
                    {"LP": g.node("LocalPosition"), "WP": calm, "UV0": uv0, "UV1": uv1, "VC": g.vertex_colour(),
                     "Ex": axis(1, 0, 0), "Ey": axis(0, 1, 0), "Ez": axis(0, 0, 1),
                     "Phase": pair(0), "Amp": pair(2), "Bend": pair(4), "Pect": pair(6), "Pamp": pair(8), "Seed": g.own(10),
                     "NestX": pair(12), "NestY": pair(14), "NestS": pair(16),
                     "S0": g.mpc("Surge0"), "PhaseNow": g.swell(), "Current": g.current(),
                     **{n: g.vector(n, v) for n, v in (("Shape", (26, 33, 24, .92)), ("Shut", (36, 6, 7.5, .85)), ("Kind", (17, 1, 10, 3)),
                                                       ("Ball", (21, 21.5, 15, 1)), ("Rest", (-40, 5.5, 1, 0)), ("Knob", (.42, .945, .045, .955)))}},
                    3, [("Nrm", 3), ("Tell", 4)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    place = g.vertex(g.custom("anemone place", "return float4(UV0.x, UV0.y * 6.2831853, UV1.x, VC.r);", {"UV0": uv0, "UV1": uv1, "VC": g.vertex_colour()}, 4))
    skin = g.sea("anemone skin", ("reef_common", "anemone", "reef_end"), look, ("Caustic",),
                 {**g.place(), "WP": calm, "Time": g.clock(), "N": g.vertex(move, "Nrm"), "Tell": g.vertex(move, "Tell"), "Place": place,
                  "Seed": g.vertex(g.own(10)), "Form": g.vertex(g.own(11)), "NoiseTex": g.texture("NoiseTex", TEX + "/T_Noise", "LINEAR_COLOR"),
                  "Fringe": g.scalar("Fringe", 0.55), "Knob": g.vector("Knob", (.42, .945, .045, .955)), "Nipple": g.vector("Nipple", (.3, .2, .2, 0)),
                  "Light": g.vector("Light", (0.8, 0.02, 0, 0)), **{f"{n}{k}": g.vector(f"{n}{k}", (.2, .15, .1, 0)) for n in FORMS for k in range(3)}},
                 3, [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Sss", 3), ("Glow", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"),
                      ("Sss", "SUBSURFACE_COLOR"), ("Glow", "EMISSIVE_COLOR")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=60.0)
    return g.done()
