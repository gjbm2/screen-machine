"""The jellies in Unreal: their materials (M_Jelly...), MPC_Jellies, the level /Game/Aquarium/Jellies/Jellies, and a still without the live service.
What is agreed with the world, the meshes and the plug-in: aquarium/handover/jellies-contract.md.

Nothing here runs unless it is called, and nothing here touches the reef or the big tank. From WSL, with the session up: aquarium/tools/jellies_still.py.

  bring()              import the meshes with their levels of detail and the drawings (<workspace>/assets/jellies/jellies.json, tools/jellies_export.py)
  points()             T_JellyPoints, which the plug-in fills
  collection()         MPC_Jellies
  materials(only)      M_JellyMoon M_JellyCrystal M_JellySpecks M_JellyWater M_JellyGrade, and the first three on their meshes
  level(screen)        black, no lights, no fog: the far wall's water, the specks, the grade; the plug-in brings the animals and its own cameras
  level(screen, still=True), still(out, w, h)     a second level with the animals of assets/jellies/still.json standing in it, and its picture
  leave()              back to the level that was open before
"""
import json
import os

import unreal
import aq_import
import aq_level
import aq_lib
from aq_lib import PROJECT, ROOT, WORK, Graph, eal, ensure, instance, log, mel, save, setp, tools
from aq_quality import QUALITY

OWN = ROOT + "/Jellies"
LEVEL, STILL = OWN + "/Jellies", OWN + "/JelliesStill"
MPC, SEQ = OWN + "/MPC_Jellies", "Seq_Jellies"
aq_lib.MAT = aq_level.MAT = aq_import.TEX = OWN      # where the shared helpers put things; every session command loads them afresh first
SM = unreal.MaterialShadingModel
les = lambda: unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)      # noqa: E731

# ---------------------------------------------------------------- the look: plain numbers, read by tools/jellies_shader_check.py too
# Lengths in open bell radii. Light is what a sheet gives off seen square on, in the lamp's colour; 1.0 is as blue as the screen goes.
TINT = (0.0402, 0.1500, 1.0, 1.0)       # the lamp until the service says otherwise (service/glow.py)
FAR = 0.8                               # how fast an animal fades with the water in front of it, per metre
WALL = 600.0                            # cm: the far wall that carries the water's own light
SPECK = 1.2
GRAIN = 1.0                             # steps of 8 bits
BLOOM = 0.13
MOON = {
    "Form": (0.30, 0.012, 1.0, 1.0),            # the gel's thickness in the middle and at the rim; how strongly the rim folds, and its eight lobes
    "Strand": (0.005, 0.35, 1.25, 0.15),        # the fringe: width; shortest and longest against the simulated ones; brightness at the tip
    "Rim": (0.006, 0.25, 0.0, 0.0),             # the rim's line: width, light, the green dashes' light
    "Arm": (0.27, 1.0, 0.0, 0.0),               # mouth arms: half their width, how ruffled
    "Power": (0.072, 0.17, 0.30, 0.82),         # light: gel, edge of the skin, canals, horseshoes
    "Power2": (0.30, 0.20, 0.0, 0.0),           # light: strands, arms, the mouth's skirt
    "Hue": (1.0, 1.0, 1.0, 0.0),                # the lamp's colour times this
    "Draw": (0.10, 0.0, 0.0, 1.0),              # the drawing: its blue against its red; its green as light of its own; turned by quarters from animal to animal
    "Own": (0.0, 0.0, 0.0, 0.0),                # the colour of what glows by itself
}
CRYSTAL = {
    "Form": (0.40, 0.012, 0.8, 0.35),
    "Strand": (0.0035, 0.85, 1.15, 0.06),
    "Rim": (0.012, 0.03, 1.1, 0.0),
    "Arm": (0.10, 1.0, 0.0, 0.0),
    "Power": (0.024, 0.11, 0.26, 0.0),
    "Power2": (0.20, 0.0, 0.14, 0.0),
    "Hue": (2.8, 0.40, 1.0, 0.0),
    "Draw": (0.8, 0.4, 0.0, 0.0),
    "Own": (0.01, 0.95, 0.38, 0.0),
}
# ---------------------------------------------------------------- what is brought in

def spec():
    with open(os.path.join(WORK, "..", "assets", "jellies", "jellies.json")) as f:
        return json.load(f)


def bring():
    """The meshes, each with its farther levels of detail (which come in as meshes of their own), and the drawings."""
    sp = spec()
    aq_import.run({"textures": sp["textures"], "meshes": sp["meshes"]})
    wrap = {"wrap": unreal.TextureAddress.TA_WRAP, "clamp": unreal.TextureAddress.TA_CLAMP}
    for name, t in sp["textures"].items():
        x, y = (wrap[a] for a in t.get("address", ("wrap", "clamp")))
        tx = eal.load_asset(OWN + "/" + name)
        if (tx.get_editor_property("address_x"), tx.get_editor_property("address_y")) != (x, y):
            setp(tx, address_x=x, address_y=y)
            save(tx)
    ed = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)

    def exact(sm, i):
        """Coordinates in full precision (a strand's place round the rim, a speck's texel), and not one corner merged or dropped."""
        how = ed.get_lod_build_settings(sm, i)
        setp(how, use_full_precision_u_vs=True, remove_degenerates=False, recompute_normals=False, generate_lightmap_u_vs=False)
        ed.set_lod_build_settings(sm, i, how)

    for name in sp["meshes"]:
        sm = eal.load_asset(OWN + "/" + name)
        exact(sm, 0)
        more = sp.get("lods", {}).get(name)
        if more:
            for i, src in enumerate(more["from"], 1):
                far = eal.load_asset(OWN + "/" + src)
                far.set_material(0, sm.get_material(0))          # the same one, so that it takes the same slot
                if ed.set_lod_from_static_mesh(sm, i, far, 0, True) != i:
                    log("FAILED level", i, "of", name)
                exact(sm, i)
            if not ed.set_lod_screen_sizes(sm, more["screen"]):
                log("FAILED screen sizes of", name)
        box = sp.get("bounds", {}).get(name)
        if box:
            setp(sm, negative_bounds_extension=unreal.Vector(*box["extend_negative"]), positive_bounds_extension=unreal.Vector(*box["extend_positive"]))
        save(sm)
        n = ed.get_lod_count(sm)
        log("jellies:", name, "triangles", [sm.get_num_triangles(i) for i in range(n)], "coordinate sets", ed.get_num_uv_channels(sm, 0), "slots", len(sm.static_materials))


def points():
    """T_JellyPoints. An older plug-in has no such class: the still's points then stand in, so that materials and stills can be made before the plug-in is."""
    if hasattr(unreal, "SMPointsTexture"):
        t = ensure("T_JellyPoints", OWN, unreal.SMPointsTexture, None)
        save(t)
        return t
    log("jellies: this session's plug-in has no SMPointsTexture; the materials read T_JellyPointsStill until it has")
    return still_points()


def still_points():
    """The points of one moment, from assets/jellies/still.exr (tools/jellies_still.py): 576 x 160, four 32-bit floats."""
    f = os.path.abspath(os.path.join(WORK, "..", "assets", "jellies", "still.exr"))
    if not aq_import.import_texture("T_JellyPointsStill", f, "hdr"):
        raise RuntimeError("no still.exr: run jellies_still --steps points")
    t = eal.load_asset(OWN + "/T_JellyPointsStill")
    setp(t, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_HDR_F32, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
         filter=unreal.TextureFilter.TF_NEAREST, never_stream=True, address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
    save(t)
    if (t.blueprint_get_size_x(), t.blueprint_get_size_y()) != (576, 160):
        log("FAILED the still's points are", t.blueprint_get_size_x(), "x", t.blueprint_get_size_y())
    return t


def collection():
    """What the service sets, by name (mpc:Jellies.Tint and so on). Built at 1: its day and night multiply that."""
    m = ensure("MPC_Jellies", OWN, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    for prop, cls, want in (("vector_parameters", unreal.CollectionVectorParameter, {"Tint": TINT}),
                            ("scalar_parameters", unreal.CollectionScalarParameter, dict.fromkeys(("Body", "Glow", "Specks", "Water", "Green"), 1.0))):
        have = [p for p in m.get_editor_property(prop) if str(p.get_editor_property("parameter_name")) in want]
        names = {str(p.get_editor_property("parameter_name")) for p in have}
        have += [setp(cls(), parameter_name=k, default_value=unreal.LinearColor(*v) if isinstance(v, tuple) else v) for k, v in want.items() if k not in names]
        m.set_editor_property(prop, have)
    save(m)


# ---------------------------------------------------------------- materials

def code(*names):
    out = []
    for n in names:
        with open(os.path.join(PROJECT, "Shaders", n + ".hlsl"), encoding="utf-8") as f:
            out.append(f.read())
    return "\n".join(out)


class Jelly(Graph):
    """A graph on MPC_Jellies, with what these shaders share. Everything adds light and hides nothing."""

    ADDED = dict(blend_mode=unreal.BlendMode.BLEND_ADDITIVE, shading_model=SM.MSM_UNLIT, two_sided=True, translucency_pass=unreal.MaterialTranslucencyPass.MTP_BEFORE_DOF,
                 use_translucency_vertex_fog=False, always_evaluate_world_position_offset=True, max_world_position_offset_displacement=0.0)

    def mpc(self, name):
        return self.once("CollectionParameter", collection=eal.load_asset(MPC), parameter_name=name)

    def colour(self, name):
        """All four of a vector there."""
        return self.mpc(name), ""

    def raw(self, name, body, width):
        if name not in self.shared:
            self.shared[name] = self.custom(name, body, {}, width)
        return self.shared[name]

    def calm(self):
        """Where the vertex would be if no shader moved it."""
        return self.once("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)

    def pixel(self):
        """The tangent of half a pixel."""
        return self.raw("Px", "return ResolvedView.ClipToView[1][1] * ResolvedView.ViewSizeAndInvSize.w;", 1)

    def old(self):
        """0 this frame; 80, where the points of the frame before are, in the pass that works out how things moved."""
        if "old" not in self.shared:
            s = self.node("PreviousFrameSwitch")
            self.wire(self.node("Constant", r=0.0), "", s, "Current Frame")
            self.wire(self.node("Constant", r=80.0), "", s, "Previous Frame")
            self.shared["old"] = s
        return self.shared["old"]

    def uv(self, i):
        return self.once("TextureCoordinate", coordinate_index=i)


def points_asset():
    for n in ("T_JellyPoints", "T_JellyPointsStill"):
        if eal.does_asset_exist(OWN + "/" + n):
            return OWN + "/" + n
    raise RuntimeError("no points to read: call points() first")


def animal(name, look, drawing, velocity=False):
    """velocity: also write how each point moved, for the upscaler, at the price of writing depth: to be tried with two bells one behind the other."""
    g = Jelly(name, used_with_instanced_static_meshes=True, output_translucent_velocity=velocity, **Jelly.ADDED)
    v = {k: g.vector(k, x) for k, x in look.items()}
    move = g.custom("jelly", code("jellies_move", "jellies_place"),
                    {"LP": g.node("LocalPosition"), "WP": g.calm(), "Eye": g.once("CameraPositionWS"), "Px": g.pixel(), "UV0": g.uv(0), "UV1": g.uv(1), "VC": g.vertex_colour(),
                     "Row": g.once("PerInstanceCustomData", data_index=11, const_default_value=0.0), "Old": g.old(),
                     "Points": g.texture("Points", points_asset(), "LINEAR_COLOR"), **{k: v[k] for k in ("Form", "Strand", "Rim", "Arm")}, "Far": g.scalar("Far", FAR)},
                    3, [("Nrm", 3), ("Tell", 4)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    light = g.custom("jelly light", code("jellies_light"),
                     {"WP": g.once("WorldPosition"), "Eye": g.once("CameraPositionWS"), "N": g.vertex(move, "Nrm"), "Tell": g.vertex(move, "Tell"), "UV0": g.uv(0), "UV1": g.uv(1),
                      "DrawTex": g.texture("DrawTex", OWN + "/" + drawing, "LINEAR_COLOR"), "Tint": g.colour("Tint"), **{k: g.mpc(k) for k in ("Body", "Glow", "Green")},
                      **{k: v[k] for k in ("Form", "Strand", "Rim", "Power", "Power2", "Hue", "Draw", "Own")}}, 3)
    g.to(light, "", "EMISSIVE_COLOR")
    return g.done()


def specks():
    g = Jelly("M_JellySpecks", used_with_instanced_static_meshes=True, **Jelly.ADDED)
    move = g.custom("speck", code("jellies_speck_move"),
                    {"WP": g.calm(), "Eye": g.once("CameraPositionWS"), "Px": g.pixel(), "UV0": g.uv(0), "UV1": g.uv(1), "Old": g.old(),
                     "Points": g.texture("Points", points_asset(), "LINEAR_COLOR"), "Right": g.raw("Right", "return ResolvedView.ViewRight;", 3),
                     "Up": g.raw("Up", "return ResolvedView.ViewUp;", 3), "Far": g.scalar("Far", FAR)}, 3, [("Tell", 2)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    g.to(g.custom("speck light", code("jellies_speck_light"), {"UV0": g.uv(0), "Tell": g.vertex(move, "Tell"), "Tint": g.colour("Tint"), "Specks": g.mpc("Specks"),
                                                               "Glow": g.mpc("Glow"), "Bright": g.scalar("Bright", SPECK)}, 3), "", "EMISSIVE_COLOR")
    return g.done()


def water():
    g = Jelly("M_JellyWater", shading_model=SM.MSM_UNLIT, two_sided=True)
    g.to(g.custom("water", code("jellies_water"), {"WP": g.once("WorldPosition"), "Tint": g.colour("Tint"), "Water": g.mpc("Water")}, 3), "", "EMISSIVE_COLOR")
    return g.done()


def grade():
    """Runs on the finished picture at the screen's own size, before the bloom; the engine's tone curve is off (post), so this is the only one."""
    g = Jelly("M_JellyGrade", material_domain=unreal.MaterialDomain.MD_POST_PROCESS, blendable_location=unreal.BlendableLocation.BL_SCENE_COLOR_BEFORE_BLOOM)
    seen = g.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    g.to(g.custom("grade", code("jellies_grade"), {"Scene": (seen, "Color"), "Pixel": g.custom("Pixel", "return Parameters.SvPosition.xy;", {}, 2),
                                                   "Grain": g.scalar("Grain", GRAIN)}, 3), "", "EMISSIVE_COLOR")
    return g.done()


def materials(only=(), velocity=False):
    make = {"moon": lambda: animal("M_JellyMoon", MOON, "T_JellyMoonDrawing", velocity), "crystal": lambda: animal("M_JellyCrystal", CRYSTAL, "T_JellyCrystalDrawing", velocity),
            "specks": specks, "water": water, "grade": grade}
    for n, do in make.items():
        if not only or n in only:
            m = do()
            sm = eal.load_asset("%s/SM_Jelly%s" % (OWN, n.capitalize())) if n in ("moon", "crystal", "specks") else None
            if sm is not None and sm.get_material(0) != m:       # the plug-in puts up the mesh as it is
                sm.set_material(0, m)
                save(sm)
    log("jellies: materials built", ", ".join(only) if only else "all")


# ---------------------------------------------------------------- the level

def post(st):
    """No exposure, no tone curve, a little bloom. What the reef's grade has and black water has not: bounced light, fog, reflections."""
    pp = st.actor(unreal.PostProcessVolume, "grade")
    pp.set_editor_property("unbound", True)
    s = pp.get_editor_property("settings")
    for k, v in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=0.0, auto_exposure_apply_physical_camera_exposure=False,
                     bloom_intensity=BLOOM, bloom_threshold=-1.0, vignette_intensity=0.0, motion_blur_amount=0.0, expand_gamut=0.0, blue_correction=0.0, tone_curve_amount=0.0,
                     film_grain_intensity=0.0, scene_fringe_intensity=0.0, ambient_occlusion_intensity=0.0,
                     dynamic_global_illumination_method=unreal.DynamicGlobalIlluminationMethod.NONE, reflection_method=unreal.ReflectionMethod.NONE).items():
        s.set_editor_property("override_" + k, True)
        s.set_editor_property(k, v)
    s.set_editor_property("weighted_blendables", unreal.WeightedBlendables(array=[unreal.WeightedBlendable(weight=1.0, object=eal.load_asset(OWN + "/M_JellyGrade"))]))
    pp.set_editor_property("settings", s)


def cameras():
    """One pane's camera for each screen, from views.windows() (tools/jellies_still.py writes them with the still's points)."""
    with open(os.path.join(WORK, "..", "assets", "jellies", "still.json")) as f:
        return json.load(f)


def level(screen="south-screen", still=False):
    sc, path = cameras(), STILL if still else LEVEL
    enter()
    if eal.does_asset_exist(path):
        les().load_level(path)
    else:
        les().new_level(path)
    if not is_open().startswith(path + "."):                     # or all of this would land in, and be saved over, whatever is open
        raise RuntimeError("the jellies' level did not open; %s is open" % is_open())
    st = aq_level.Stage()
    st.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if not isinstance(a, unreal.WorldSettings)])
    st.mesh("water", "/Engine/BasicShapes/Plane", "M_JellyWater", (WALL, 0, 0), (60, 60, 1), (90, 0, 0))
    c = st.mesh("specks", OWN + "/SM_JellySpecks", "M_JellySpecks")
    setp(c, bounds_scale=4.0)                                    # they are wherever the texture says
    if still:
        read = {"Points": OWN + "/T_JellyPointsStill"}
        still_points()
        c.set_material(0, instance("MI_JellySpecksStill", eal.load_asset(OWN + "/M_JellySpecks"), textures=read, path=OWN))
        for name, rows in sc["animals"].items():                 # [x y z] in centimetres and the row in the texture
            own = [[*r[:3], 0, 0, 0, 1] + [0.0] * 11 + [float(r[3])] for r in rows]
            c = st.instanced("still " + name, eal.load_asset("%s/SM_Jelly%s" % (OWN, name)), own, 12, mobility=unreal.ComponentMobility.MOVABLE)
            c.set_material(0, instance("MI_Jelly%sStill" % name, eal.load_asset("%s/M_Jelly%s" % (OWN, name)), textures=read, path=OWN))
            setp(c, cast_shadow=False)
    post(st)
    aq_level.camera(st, sc["cameras"][screen])
    if not les().save_current_level():
        log("FAILED to save the jellies' level")
    log("jellies:", "still" if still else "level", "built for", screen, "with", len(st.acts.get_all_level_actors()), "actors")


def is_open():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()


def ours():
    return is_open().startswith((LEVEL + ".", STILL + "."))


def enter():
    """Remember which level was open, for leave()."""
    if not ours():
        unreal._aq_jellies_before = is_open()


def leave():
    """The level that was open before, or the engine's empty one, and the card's memory given back."""
    if ours():
        before = getattr(unreal, "_aq_jellies_before", "")
        les().load_level(aq_level.LEVEL if before.startswith(aq_level.LEVEL + ".") else "/Engine/Maps/Entry")
    unreal._aq_jellies = None
    aq_lib.MAT = aq_level.MAT = ROOT + "/Mat"                    # the shared helpers' own folders again, for whoever runs next without reloading them
    aq_import.TEX = ROOT + "/Tex"
    unreal.SystemLibrary.collect_garbage()
    log("jellies: left; open now:", is_open())


# ---------------------------------------------------------------- the picture

# over the shared settings: whole pixels, no light that is not there, and colour in 16 bits (three of the reef's 11-bit steps show in dark blue)
OVER = {"r.ScreenPercentage": 100, "r.SceneColorFormat": 4, "r.VolumetricFog": 0, "r.Lumen.DiffuseIndirect.Allow": 0, "r.AmbientOcclusionLevels": 0}


def still(out_dir, width=1920, height=1080, warmup=8, cvars=None):
    """Movie Render Queue, one picture of the still's level; returns at once, done.txt says when."""
    if not is_open().startswith(STILL + "."):
        enter()
        les().load_level(STILL)
    if eal.does_asset_exist(OWN + "/" + SEQ):
        eal.delete_asset(OWN + "/" + SEQ)
    seq = tools.create_asset(SEQ, OWN, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(60, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(1)
    cam = next(a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a, unreal.CineCameraActor))
    b = seq.add_spawnable_from_instance(cam)
    cut = seq.add_track(unreal.MovieSceneCameraCutTrack).add_section()
    cut.set_range(-600, 1)
    cut.set_camera_binding_id(unreal.MovieSceneSequenceExtensions.get_portable_binding_id(seq, seq, b))
    eal.save_loaded_asset(seq)
    sub = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    q = sub.get_queue()
    for j in list(q.get_jobs()):
        q.delete_job(j)
    job = q.allocate_new_job(unreal.MoviePipelineExecutorJob)
    setp(job, map=unreal.SoftObjectPath(STILL + ".JelliesStill"), sequence=unreal.SoftObjectPath("%s/%s.%s" % (OWN, SEQ, SEQ)), job_name="jellies")
    cfg = job.get_configuration()
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
         output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
         output_frame_rate=unreal.FrameRate(60, 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=1)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting), spatial_sample_count=1, temporal_sample_count=1,
         override_anti_aliasing=False, engine_warm_up_count=warmup, render_warm_up_count=warmup, use_camera_cut_for_warm_up=False)
    cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
    for k, v in {**QUALITY["laptop"], **OVER, **(cvars or {})}.items():
        cv.add_or_update_console_variable(k, float(v))

    def finished(executor, success):
        with open(os.path.join(out_dir, "done.txt"), "w") as f:
            f.write("ok" if success else "failed")
        log("RENDER_DONE", success)

    ex = unreal.MoviePipelinePIEExecutor()
    ex.on_executor_finished_delegate.add_callable_unique(finished)
    unreal._aq_jellies = (ex, finished)                          # alive past this script
    sub.render_queue_with_executor_instance(ex)
    log("RENDER_STARTED")
