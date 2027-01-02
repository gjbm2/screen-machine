"""The moon jellies in Unreal, on the shared scene module (aq_scene.py). From WSL, with the session up: aquarium/tools/jellies_still.py.
What is agreed with the world, the meshes and the plug-in: aquarium/handover/jellies-contract.md, section 0.

  bring()              the mesh with its levels of detail and the specks (<workspace>/assets/jellies/jellies.json, tools/jellies_export.py)
  materials(only)      T_JellyPoints (the plug-in fills it), MPC_Jellies, M_JellyMoon M_JellySpecks M_JellyWater M_JellyGrade, and each mesh wears its own
  level(screen)        /Game/Aquarium/Jellies/Jellies: black, no lights, no fog; the far water, the specks, the grade. The plug-in brings the animals
  live(need)           the same, and whether the plug-in has all it needs
  level(screen, True)  /Game/Aquarium/Jellies/JelliesStill: with the animals of one real moment (assets/jellies/still.exr, still.json) standing in it
  still(out, w, h)     that level's picture
  leave()              the reef's level again

Everything the animal is made of only adds, and hides nothing: what it adds is optical depth in colour, and the grade turns the sum into light once
(jellies_light.hlsl, jellies_grade.hlsl). The drawing is in the shaders (Shaders/jellies_*.hlsl); its numbers are in jellies.json."""
import os

import unreal
import aq_import
import aq_level
import aq_scene
from aq_lib import eal, ensure, log, save, setp

SM, BLEND, PASS = unreal.MaterialShadingModel, unreal.BlendMode, unreal.MaterialTranslucencyPass
WEARS = {"SM_JellyMoon": "M_JellyMoon", "SM_JellySpecks": "M_JellySpecks"}
WIDE, HIGH, OLD = 2048, 160, 80.0         # the points: their texture, and how many rows further down the frame before lies
ROW = 11                                  # the instance's number that says which row is its own (Variant, SMSchool.h)
REACH = 120.0                             # cm: the furthest the shader takes a point of the mesh. The renderer stops it there, and the plug-in asks for wpo_cm at least
NEED = {"/Game/Aquarium/Jellies/SM_JellyMoon": 90.0}      # wpo_cm in aquarium/scene/jellies.json
# a still's own settings: whole pixels, no light that is not there, and colour in 16 bits (the live picture's 11 show steps in dark blue)
CLEAN = {"r.SceneColorFormat": 4, "r.VolumetricFog": 0, "r.Lumen.DiffuseIndirect.Allow": 0, "r.AmbientOcclusionLevels": 0}


class Jellies(aq_scene.Scene):
    """The scene. `level`: which of its two levels; both use one folder, one collection and one set of materials."""

    def __init__(self, level="Jellies"):
        aq_scene.Scene.__init__(self, "Jellies", vectors={"Tint": (0.0402, 0.15, 1.0, 1.0)}, scalars=dict.fromkeys(("Body", "Glow", "Specks", "Water"), 1.0))
        self.name, self.map = level, self.folder + "/" + level
        self._still = None

    @property
    def spec(self):
        """jellies.json, its meshes in the words that aq_scene reads."""
        if self._spec is None:
            d = self._read("jellies.json")
            lods = {n: [{"mesh": m, "screen": s} for m, s in zip(r["from"], r["screen"][1:])] for n, r in d["lods"].items()}
            self._spec = {**d, "meshes": {n: {**r, "uv_sets": 2, "lods": lods.get(n, []), "material": WEARS.get(n)} for n, r in d["meshes"].items()}}
        return self._spec

    @property
    def moment(self):
        """The still's animals and the screens' cameras: jellies_still --steps points."""
        if self._still is None:
            d = self._read("still.json")
            if d.get("wide") != WIDE:
                raise RuntimeError("still.json is of an older animal: run jellies_still --steps points")
            self._still = d
        return self._still

    def camera(self, screen):
        cams = self.moment["cameras"]                              # this scene's own eye, further back than most (service/panes.py)
        if screen not in cams:
            raise KeyError("no camera for %r; there are %s" % (screen, sorted(cams)))
        return cams[screen]

    def _mesh(self, name, r, fresh):
        """Not one corner merged or dropped, whole coordinates (a thread's place round the rim, a speck's texel), and room round it for what the shader does."""
        ed, sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem), eal.load_asset(self.path(name)) if eal.does_asset_exist(self.path(name)) else None
        if sm is None:
            return log("FAILED jellies: no mesh", name)
        lods, more = r["lods"], self.spec["lods"].get(name)
        whole = ed.get_lod_build_settings(sm, 0).get_editor_property("use_full_precision_u_vs")
        if not whole or ed.get_lod_count(sm) != len(lods) + 1 or fresh & {name, *(l["mesh"] for l in lods)}:
            exact(ed, sm, 0)
            for i, l in enumerate(lods, 1):
                far = eal.load_asset(self.path(l["mesh"])) if eal.does_asset_exist(self.path(l["mesh"])) else None
                if far is None:
                    log("FAILED jellies: no", l["mesh"], "for level", i, "of", name)
                    continue
                exact(ed, far, 0)
                far.set_material(0, sm.get_material(0))            # the same one, so that it takes the same slot
                if ed.set_lod_from_static_mesh(sm, i, far, 0, True) != i:
                    log("FAILED jellies: level", i, "of", name)
                exact(ed, sm, i)
            if lods and not ed.set_lod_screen_sizes(sm, [float(x) for x in more["screen"]]):
                log("FAILED jellies: screen sizes of", name)
        box = self.spec["bounds"].get(name)
        if box:
            setp(sm, negative_bounds_extension=unreal.Vector(*box["extend_negative"]), positive_bounds_extension=unreal.Vector(*box["extend_positive"]))
        save(sm)
        want = [r["triangles"]] + [self.spec["meshes"][l["mesh"]]["triangles"] for l in lods]
        got, uvs = [sm.get_num_triangles(i) for i in range(len(want))], ed.get_num_uv_channels(sm, 0)
        log("FAILED" if _differs(got, want) else "", "jellies:", name, "has", got, "triangles and should have", want, ";", uvs, "coordinate sets, needs 2")
        if isinstance(uvs, int) and uvs < 2:
            log("FAILED jellies:", name, "lost a coordinate set")

    def collection(self):
        """What the service sets by name (mpc:Jellies.Tint). Built at 1 and the lamp's own blue: its day and night multiply that."""
        self.vectors["Tint"] = (*self.spec["scene"]["Tint"], 1.0)
        return aq_scene.Scene.collection(self)


def exact(ed, sm, i):
    how = ed.get_lod_build_settings(sm, i)
    setp(how, use_full_precision_u_vs=True, remove_degenerates=False, recompute_normals=False, generate_lightmap_u_vs=False)
    ed.set_lod_build_settings(sm, i, how)


def _differs(got, want):
    return all(isinstance(x, int) for x in got) and list(got) != list(want)


S, T = Jellies(), Jellies("JelliesStill")


# ---------------------------------------------------------------- the points

def points():
    """T_JellyPoints: the plug-in's own kind of texture, nought until it is fed."""
    if not hasattr(unreal, "SMPointsTexture"):
        raise RuntimeError("this session's plug-in has no SMPointsTexture: the project needs the day's plug-in build")
    t = ensure("T_JellyPoints", S.folder, unreal.SMPointsTexture, None)
    save(t)
    return S.path("T_JellyPoints")


def still_points():
    """The points of one moment as a picture of whole floats: no smaller copies, nothing between two texels, nothing thrown out of memory."""
    f = os.path.abspath(os.path.join(aq_import.WORK, "..", "assets", "jellies", "still.exr"))
    with aq_scene._inside(S.folder):
        if not aq_import.import_texture("T_JellyPointsStill", f, "hdr"):
            raise RuntimeError("no still.exr: run jellies_still --steps points")
    t = eal.load_asset(S.path("T_JellyPointsStill"))
    setp(t, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_HDR_F32, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
         filter=unreal.TextureFilter.TF_NEAREST, lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D, max_texture_size=0, never_stream=True,
         address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
    save(t)
    got = [t.blueprint_get_size_x(), t.blueprint_get_size_y()]
    log("FAILED" if _differs(got, [WIDE, HIGH]) else "", "jellies: the still's points are", got, "and should be", [WIDE, HIGH])
    return S.path("T_JellyPointsStill")


# ---------------------------------------------------------------- materials

# A Custom node with one output has it as "", one with more has "return".

def added(name, velocity):
    """A material that only adds light. After the depth-of-field pass, because that pass keeps signed colours whatever the scene's format is: a jelly's
    sheets add and take away their distance, and what is left is the way through the gel. velocity: a second pass that tells an upscaler how each point
    moved, and the only thing that puts these sheets into the scene's depth. The TVs' picture is smoothed within each frame and uses neither: it is the
    same picture to the last pixel without it, and 1.4 ms of the P4000's 4K frame cheaper (1 Jan, look3-plan.md, stage 0). Since stage 3 of the realism
    pass the animals have it again, for the depth: the grade's lens softens each pixel by how far back its nearest sheet is (jellies_grade.hlsl). The
    specks never have it: what is not in the depth counts as sharp, so they stay points."""
    return S.graph(name, blend_mode=BLEND.BLEND_ADDITIVE, shading_model=SM.MSM_UNLIT, two_sided=True, used_with_nanite=False, translucency_pass=PASS.MTP_AFTER_DOF,
                   allow_negative_emissive_color=True, use_translucency_vertex_fog=False, always_evaluate_world_position_offset=True, output_translucent_velocity=bool(velocity))


def shared(g):
    """What both kinds of moving point read: the still place, the eye, half a pixel's tangent, the mesh's two coordinate sets, the points and their frame."""
    return {"WP": g.calm(), "Eye": g.once("CameraPositionWS"), "Px": g.raw("Px", "return ResolvedView.ClipToView[1][1] * ResolvedView.ViewSizeAndInvSize.w;", 1),
            "UV0": g.once("TextureCoordinate", coordinate_index=0), "UV1": g.once("TextureCoordinate", coordinate_index=1),
            "Old": g.was(g.node("Constant", r=0.0), g.node("Constant", r=OLD)), "Points": g.texture("Points", "T_JellyPoints", "LINEAR_COLOR")}


def moon(velocity=True):
    g = added("M_JellyMoon", velocity)
    k = {n: g.vector(n, v) for n, v in S.spec["look"].items()}
    ins = shared(g)
    # The second pass (added(), velocity) asks every vertex twice: where it is, and where it was. The engine writes a Custom node out as another
    # function wherever the text of one of its inputs differs, and for "where it was" the nodes for the place, the local place and the eye all read
    # last frame's (HLSLMaterialTranslator.cpp, CustomExpression() and bCompilingPreviousFrame), as did Old: so the whole of jellies_place ran again
    # from last frame's points, 0.5 to 0.9 ms of the P4000's 4K frame, for movement vectors that nothing reads (the TVs smooth within each frame, no motion
    # blur). Here the vertex gets those three as text that is the same in both (what the nodes write for this frame: MaterialTemplate.ush), and Old
    # stays 0: "where it was" is then the same function, which hands back the answer it kept (jellies_place.hlsl), and the vectors say how the
    # animal as a whole drifted, not how it beat. The picture is the same to the last bit; the depth is this frame's as before. (The realism pass's
    # stage 9. If an upscaler that reads movement is ever turned on and the beat smears: "Old": ins["Old"] and the three nodes back, at that price.)
    still = {"LP": g.raw("vertex place", "return GetPositionInstanceSpace(Parameters);", 3), "WP": g.raw("vertex home", "return WSDemote(GetWorldPosition(Parameters));", 3),
             "Eye": g.raw("vertex eye", "return WSDemote(GetWorldCameraOrigin(Parameters));", 3), "Old": g.node("Constant", r=0.0)}
    move = g.custom("jelly", S.code("jellies_noise", "jellies_move", "jellies_place"),
                    {"LP": still["LP"], **{n: still.get(n, e) for n, e in ins.items()}, "Row": g.own(ROW), "Body": g.mpc("Body"), **{n: k[n] for n in ("Gel", "Fold", "Thread", "Arm", "Rim", "Power", "Lamp", "Depth", "Shade", "Own")}},
                    3, [("Nrm", 4), ("Tell", 4), ("Lit", 4)])
    g.moved(move, REACH, "return")
    # What the vertex carries to the pixel rides in the mesh's six spare coordinate sets (2 to 7), two numbers each, not in the engine's "vertex
    # interpolators". The engine writes each interpolator's input out in a scope of its own (HLSLMaterialTranslator.cpp,
    # GatherCustomVertexInterpolators(): AssignTempScope), and a Custom node is another function in every scope, with its own kept answer: so
    # the whole of jellies_place ran four times a vertex, once for the place and once for each of the three carried values, and the same again
    # in the second pass (VelocityShader.usf works the carried values out too): 3.4 ms of the P4000's 4K frame. The coordinate sets are written in the place's own scope: one function, one run a vertex (the realism pass's stage 9).
    # The numbers and how they are interpolated are the same.
    setp(g.m, num_customized_u_vs=8)

    def carried(name, first):
        for i, mask in enumerate((dict(r=True, g=True, b=False, a=False), dict(r=False, g=False, b=True, a=True))):
            half = g.node("ComponentMask", **mask)
            g.wire(move, name, half, "")
            g.to(half, "", "CUSTOMIZED_U_VS%d" % (first + i))
        whole = g.node("AppendVector")
        g.wire(g.once("TextureCoordinate", coordinate_index=first), "", whole, "A")
        g.wire(g.once("TextureCoordinate", coordinate_index=first + 1), "", whole, "B")
        return whole

    # Side: 1, or -1 if the engine calls the other face the front
    front = g.custom("front", "return Sign * Side;", {"Sign": g.node("TwoSidedSign"), "Side": g.scalar("Side", 1.0)}, 1)
    light = g.custom("jelly light", S.code("jellies_noise", "jellies_light"),
                     {"WP": g.once("WorldPosition"), "Eye": ins["Eye"], "N": carried("Nrm", 2), "Tell": carried("Tell", 4), "Lit": carried("Lit", 6),
                      "UV0": ins["UV0"], "UV1": ins["UV1"], "Front": front, "Glow": g.mpc("Glow"), "Px": ins["Px"],
                      **{n: k[n] for n in ("Gel", "Fold", "Thread", "Arm", "Rim", "Power", "Lamp", "Depth", "Film", "Shade", "Own", "Gonad", "Milk", "Line")}}, 3)
    g.outputs(light, EMISSIVE_COLOR="")
    return g.done()


def specks(velocity=False):
    g, sc = added("M_JellySpecks", velocity), S.spec["scene"]
    ins = shared(g)
    move = g.custom("speck", S.code("jellies_speck_move"),
                    {**ins, "Right": g.raw("Right", "return ResolvedView.ViewRight;", 3), "Up": g.raw("Up", "return ResolvedView.ViewUp;", 3),
                     "Far": g.scalar("Far", S.spec["look"]["Depth"][0]), "Focus": g.scalar("Focus", sc["Focus"]), "Time": g.once("Time")}, 3, [("Tell", 2)])
    g.moved(move, 0, "return")                                     # 0: no limit. A speck is wherever the points say
    light = g.custom("speck light", S.code("jellies_speck_light"),
                     {"UV0": ins["UV0"], "Tell": g.vertex(move, "Tell"), **{n: g.mpc(n) for n in ("Specks", "Glow")}, "Bright": g.scalar("Bright", sc["Speck"])}, 3)
    g.outputs(light, EMISSIVE_COLOR="")
    return g.done()


def water():
    g = S.graph("M_JellyWater", shading_model=SM.MSM_UNLIT, two_sided=True, used_with_nanite=False, used_with_instanced_static_meshes=False)
    g.outputs(g.custom("water", S.code("jellies_water"), {"WP": g.once("WorldPosition"), "Tint": g.mpc("Tint"), "Water": g.mpc("Water")}, 3), EMISSIVE_COLOR="")
    return g.done()


def grade():
    """On the finished picture at the screen's own size, before the bloom; the engine's tone curve is off (post), so this is the only one. It is also
    where the animals get their colour: the sheets add up three sums and never a colour (jellies_light.hlsl), so the lamp's colour and the look's
    colour numbers are read here. They are the material's own values: another value of Hue, Film, Pale, Warm or Lens needs `materials(["grade"])`, and
    the still's `--vector` does not reach them (Film.w and Depth excepted, which the animals' material reads too: here they are the grade's own copy).
    And it is the camera's lens (stage 3 of the realism pass): it reads the picture round each pixel and the scene's depth there, which holds the
    animals only when their material was built with the second pass (moon(velocity=True)); without it nothing is softened and only the halo is left.
    The two scene textures are wired in so that the engine gives the material both; the text reads their neighbours by the engine's own functions."""
    g = S.graph("M_JellyGrade", material_domain=unreal.MaterialDomain.MD_POST_PROCESS, blendable_location=unreal.BlendableLocation.BL_SCENE_COLOR_BEFORE_BLOOM)
    seen = g.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    far = g.custom("far", "return In.r;", {"In": (g.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_SCENE_DEPTH), "Color")}, 1)
    g.outputs(g.custom("grade", S.code("jellies_grade"), {"Scene": (seen, "Color"), "Far": far, "Pixel": g.raw("Pixel", "return Parameters.SvPosition.xy;", 2),
                                                          "Grain": g.scalar("Grain", S.spec["scene"]["Grain"]), "Tint": g.mpc("Tint"), "Eye": g.once("CameraPositionWS"),
                                                          "Px": g.raw("Px", "return ResolvedView.ClipToView[1][1] * ResolvedView.ViewSizeAndInvSize.w;", 1),
                                                          "Wall": g.scalar("Wall", S.spec["scene"]["Wall"]),
                                                          **{n: g.vector(n, S.spec["look"][n]) for n in ("Hue", "Film", "Pale", "Warm", "Depth", "Lens")}}, 3), EMISSIVE_COLOR="")
    return g.done()


# ---------------------------------------------------------------- the levels

def post(st):
    """No exposure, no tone curve, and of the engine's bloom only its first, smallest size, as a tight halo (stage 3 of the realism pass): scene "Bloom"
    is the share of the light that goes into it, "Halo" its diameter in hundredths of the picture's width (0.625: within 12 pixels of a 4K picture). The
    engine gives each size a sixth of the intensity times its tint, and leaves out a size that is 0 (PostProcessBloomSetup.cpp); until then all six
    were on at their own sizes, which reach far across the black water. What a lit scene has and black water has not is off: bounced light,
    reflections, shade in corners."""
    pp = st.actor(unreal.PostProcessVolume, "grade")
    pp.set_editor_property("unbound", True)
    s = pp.get_editor_property("settings")
    for k, v in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=0.0, auto_exposure_apply_physical_camera_exposure=False,
                     bloom_intensity=6.0 * S.spec["scene"]["Bloom"], bloom_threshold=-1.0, bloom_size_scale=1.0, bloom1_size=S.spec["scene"]["Halo"],
                     bloom1_tint=unreal.LinearColor(1.0, 1.0, 1.0, 1.0), bloom2_size=0.0, bloom3_size=0.0, bloom4_size=0.0, bloom5_size=0.0, bloom6_size=0.0, vignette_intensity=0.0, motion_blur_amount=0.0, expand_gamut=0.0, blue_correction=0.0,
                     tone_curve_amount=0.0, film_grain_intensity=0.0, scene_fringe_intensity=0.0, ambient_occlusion_intensity=0.0,
                     dynamic_global_illumination_method=unreal.DynamicGlobalIlluminationMethod.NONE, reflection_method=unreal.ReflectionMethod.NONE).items():
        s.set_editor_property("override_" + k, True)
        s.set_editor_property(k, v)
    s.set_editor_property("weighted_blendables", unreal.WeightedBlendables(array=[unreal.WeightedBlendable(weight=1.0, object=eal.load_asset(S.path("M_JellyGrade")))]))
    pp.set_editor_property("settings", s)


def dress(st, screen, jelly=None, speck="M_JellySpecks"):
    """The far water, the specks and the grade. jelly: the still's material, on the still's animals."""
    st.mesh("water", "/Engine/BasicShapes/Plane", "M_JellyWater", (S.spec["scene"]["Wall"], 0, 0), (60, 60, 1), (90, 0, 0))
    c = st.mesh("specks", "SM_JellySpecks", speck)
    setp(c, bounds_scale=4.0, world_position_offset_writes_velocity=True)      # they are wherever the points say, and move
    if jelly:                                                      # [x y z] in centimetres and the row of the points; the instance's own numbers as the plug-in gives them
        rows = [[*a[:3], 0.0, 0.0, 0.0, 1.0] + [float(a[3]) if i == ROW else 0.0 for i in range(ROW + 1)] for a in T.moment["animals"]]
        st.instanced("animals", "SM_JellyMoon", rows, ROW + 1, material=jelly, mobility=unreal.ComponentMobility.MOVABLE, cast_shadow=False,
                     affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False)
    post(st)


bring, _materials, _level, _, _live, leave = S.steps(dress, {})


def materials(only=(), velocity=True):
    """only: of moon, specks, water, grade. velocity: the animals with the second pass that writes them into the scene's depth, which the grade's lens
    reads (1.4 ms on the P4000; False: nothing is soft with distance, the halo stays). The specks never: out of the depth they stay points."""
    points()
    S._materials({"moon": lambda: moon(velocity), "specks": lambda: specks(False), "water": water, "grade": grade}, only)
    if not only:
        S.wear()


def level(screen="south-screen", still=False, scalars=None, vectors=None):
    """still: the level with one moment's animals. scalars, vectors: other numbers for its jelly, to be tried without building a material again:
    scalars={"Side": -1}, vectors={"Gel": (.17, .66, .75, 0)}."""
    if not still:
        return _level(screen)
    cam = T.camera(screen)                                         # before anything is opened: a wrong name, or no still, changes nothing
    read = {"Points": still_points()}
    jelly = S.instance("MI_JellyMoonStill", "M_JellyMoon", dict({"Side": 1.0}, **(scalars or {})), {**S.spec["look"], **(vectors or {})}, read)
    speck = S.instance("MI_JellySpecksStill", "M_JellySpecks", textures=read)
    T.level(lambda st, tv: dress(st, tv, jelly, speck), screen)
    log("jellies: the still has", len(T.moment["animals"]), "animals, seen from", [round(x) for x in cam["loc"]])


def live(need=None, screen="south-screen"):
    _live(need or NEED, screen)


def still(out_dir, width=1920, height=1080, percent=100, warmup=16, clean=True, **more):
    """clean False: with the service's own settings, as the live picture is drawn."""
    T.still(out_dir, width, height, percent=percent, warmup=warmup, cvars={**(CLEAN if clean else {}), **more.pop("cvars", {})}, **more)
