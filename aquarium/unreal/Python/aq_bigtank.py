"""The big tank in Unreal: its own materials (M_BigTank...), its own water and lamps, its own level /Game/Aquarium/BigTank, one manta, and a still.

Nothing here runs unless it is called, and nothing here touches the reef: not its level, its materials, its LOOK or MPC_Aquarium. Everything it needs is
in <workspace>/assets/big-tank/bigtank.json (aquarium/tools/bigtank_export.py). From WSL, with the session up: aquarium/tools/bigtank_still.py.

  bring()              import the meshes and textures that have changed
  materials(only)      M_BigTankManta M_BigTankSand M_BigTankRock M_BigTankWater M_BigTankSurface L_BigTankLamp
  level(screen)        the level, with the camera of that TV
  still(out, w, h)     Movie Render Queue, one picture; writes done.txt like aq_render
  leave()              back to the level that was open before, and the textures out of memory
"""
import json
import math
import os

import unreal
import aq_import
import aq_level
import aq_lib
from aq_lib import PROJECT, ROOT, WORK, Graph, eal, log, save, setp, tools
from aq_quality import QUALITY

LEVEL = ROOT + "/BigTank"
OWN = ROOT + "/BigTank"     # the folder beside the level: every mesh, texture, material and sequence of the big tank
MESH, TEX, MAT, SEQ = OWN + "/", OWN, OWN, "Seq_BigTank"
aq_lib.MAT = aq_level.MAT = aq_import.TEX = OWN      # where the shared helpers put things; every session command loads them afresh first
SM = unreal.MaterialShadingModel
LAMPS = 2.0                 # a white card under the lamps, near the glass, in the picture's light. First still (24 Dec) at 2.3: the belly was 1.25 times the film's
AROUND = 0.55               # the light from all round, against that
BEAMS = 0.3                 # the lamps' light scattered by the water. At 1.0 it added more than the water's own light: the water read 2 to 2.5 times the film's

les = lambda: unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)      # noqa: E731


def spec():
    with open(os.path.join(WORK, "..", "assets", "big-tank", "bigtank.json")) as f:
        return json.load(f)


def bring():
    sp = spec()
    aq_import.run({"textures": sp["textures"], "meshes": sp["meshes"]})
    ed = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    sm = eal.load_asset(MESH + "SM_BigTankManta")
    how = ed.get_lod_build_settings(sm, 0)
    if not how.get_editor_property("use_full_precision_u_vs"):               # 16-bit coordinates are two texels coarse on a 4096 sheet
        setp(how, use_full_precision_u_vs=True)
        ed.set_lod_build_settings(sm, 0, how)
        save(sm)
    log("big tank: manta has", sm.get_num_triangles(0), "triangles,", sm.get_num_nanite_triangles(), "in Nanite,", ed.get_num_uv_channels(sm, 0), "coordinate sets")


# ---------------------------------------------------------------- materials

def text(v):
    return ", ".join("%.8g" % x for x in v) if isinstance(v, (tuple, list)) else "%.8g" % v


def code(sp, *names):
    out = []
    for n in names:
        with open(os.path.join(PROJECT, "Shaders", n + ".hlsl"), encoding="utf-8") as f:
            out.append(f.read())
    s = "\n".join(out).replace("@BT_WAVES@", "\n".join("\t\tWAVE(%.6g, %.6g, %.6g, %.6g, %.6g)" % tuple(w) for w in sp["waves"]))
    for k, v in sp["numbers"].items():
        s = s.replace("@%s@" % k, text(v))
    if "@" in s:
        raise ValueError("unfilled token: " + s[s.index("@"):][:40])
    return s


class Tank(Graph):
    """A graph with what the big tank's shaders share; it reads no parameter collection."""

    def place(self):
        return {"WP": self.once("WorldPosition"), "Cam": self.once("CameraPositionWS"),
                "Fwd": self.raw("Fwd", "return ResolvedView.ViewForward;", 3), "Near": self.raw("Near", "return ResolvedView.NearPlane;", 1)}

    def raw(self, name, body, width):
        if name not in self.shared:
            self.shared[name] = self.custom(name, body, {}, width)
        return self.shared[name]

    def own(self, i, default=0.0):
        return self.once("PerInstanceCustomData", data_index=i, const_default_value=default)

    def pair(self, i, default=0.0):
        """Float i this frame, float i + 1 in the pass that works out where things were last frame."""
        s = self.node("PreviousFrameSwitch")
        self.wire(self.own(i, default), "", s, "Current Frame")
        self.wire(self.own(i + 1, default), "", s, "Previous Frame")
        return s

    def axis(self, x, y, z):
        """This instance's own axis in the world, as long as its scale."""
        t = self.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                      transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        self.wire(self.node("Constant3Vector", constant=unreal.LinearColor(x, y, z, 0)), "", t, "")
        return t


def manta(sp):
    """Instance floats, as the plug-in lays them out: 0-1 phase, 2-3 amp (1 = `full` times the stroke), 4-5 bend (the left wing's more than the right's),
    8-9 held (the record's pamp), 12-13 and 14-15 the towed tail's curve to its right and upwards (the record's k)."""
    g = Tank("M_BigTankManta", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, tangent_space_normal=False,
             used_with_instanced_static_meshes=True, used_with_nanite=True)
    amp = g.custom("amp", "return A * Full;", {"A": g.pair(2, 1 / sp["full"]), "Full": g.scalar("Full", sp["full"])}, 1)
    move = g.custom("manta stroke", code(sp, "bigtank_manta_move"),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Line": g.node("TextureCoordinate", coordinate_index=1),
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1), "Phase": g.pair(0), "Amp": amp,
                     "Bend": g.pair(4), "Held": g.pair(8), "TailX": g.pair(12), "TailY": g.pair(14)}, 3, [("V0", 3), ("V1", 3), ("V2", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    skin = g.custom("manta skin", code(sp, "bigtank", "bigtank_manta_skin"),
                    {**g.place(), "UV": g.node("TextureCoordinate", coordinate_index=0), "VC": g.vertex_colour(),
                     "ColourTex": g.texture("ColourTex", TEX + "/T_BigTankMantaColour"), "NormalTex": g.texture("NormalTex", TEX + "/T_BigTankMantaNormal", "NORMAL"),
                     "SurfTex": g.texture("SurfTex", TEX + "/T_BigTankMantaSurf", "LINEAR_COLOR"), "GrainTex": g.texture("GrainTex", TEX + "/T_BigTankGrain", "NORMAL"),
                     **{v: g.vertex(move, v) for v in ("V0", "V1", "V2")}, "Skin": g.vector("Skin", (1.0, 0.35, 0.35, 1.0))}, 3,
                    [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Sss", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"), ("Sss", "SUBSURFACE_COLOR")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=float(sp["wpo_cm"]))        # this material's own: the reef's fish keep theirs
    return g.done()


def ground(sp, name, tex, tint, face):
    g = Tank(name, shading_model=SM.MSM_DEFAULT_LIT, tangent_space_normal=False, used_with_nanite=True)
    c = g.custom(name, code(sp, "bigtank", "bigtank_ground"),
                 {**g.place(), "ColourTex": g.texture("ColourTex", TEX + "/" + tex), "NormalTex": g.texture("NormalTex", TEX + "/" + tex + "Normal", "NORMAL"),
                  "VC": g.vertex_colour(), "Tint": g.vector("Tint", tint), "Face": g.vector("Face", face)}, 3, [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION")):
        g.to(c, out, prop)
    return g.done()


def water(sp):
    g = Tank("M_BigTankWater", blend_mode=unreal.BlendMode.BLEND_ADDITIVE, material_domain=unreal.MaterialDomain.MD_VOLUME)     # in this order: a new one compiles between the two
    c = g.custom("water", code(sp, "bigtank", "bigtank_water"), g.place(), 3, [("Albedo", 3)])
    g.to(c, "return", "EMISSIVE_COLOR")
    g.to(c, "Albedo", "BASE_COLOR")
    g.to(g.node("Constant", r=sp["numbers"]["BT_LOSS_FOG"]), "", "SUBSURFACE_COLOR")
    return g.done()


def surface(sp):
    g = Tank("M_BigTankSurface", shading_model=SM.MSM_UNLIT, two_sided=True)
    g.to(g.custom("surface", code(sp, "bigtank", "bigtank_surface"), {**g.place(), "Time": g.once("Time")}, 3), "", "EMISSIVE_COLOR")
    return g.done()


def lamp(sp):
    g = Tank("L_BigTankLamp", material_domain=unreal.MaterialDomain.MD_LIGHT_FUNCTION)
    g.to(g.custom("lamp", code(sp, "bigtank", "bigtank_lamp"), {"WP": g.once("WorldPosition"), "Time": g.once("Time")}, 3), "", "EMISSIVE_COLOR")
    return g.done()


def materials(only=()):
    sp = spec()
    make = {"manta": lambda: manta(sp), "sand": lambda: ground(sp, "M_BigTankSand", "T_BigTankSand", sp["sand"], (1.0, 0.92, 0.25, 0.12)),
            "rock": lambda: ground(sp, "M_BigTankRock", "T_BigTankRock", sp["rock"], (1.4, 0.88, 0.6, 0.15)),
            "water": lambda: water(sp), "surface": lambda: surface(sp), "lamp": lambda: lamp(sp)}
    for n, do in make.items():
        if not only or n in only:
            do()
    log("big tank: materials built", ", ".join(only) if only else "all")


# ---------------------------------------------------------------- the level

def level(screen="south-screen", pose="sweep"):
    """pose: one of the spec's `poses` (bigtank_export.spec): sweep (belly to the room, across the south TV), belly (with the camera `belly`), raised."""
    sp = spec()
    enter()
    if eal.does_asset_exist(LEVEL):
        les().load_level(LEVEL)
    else:
        les().new_level(LEVEL)
    now = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()
    if not now.startswith(LEVEL + "."):                          # or all of this would land in, and be saved over, whatever is open: the reef
        raise RuntimeError("the big tank's level did not open; %s is open" % now)
    st = aq_level.Stage()
    st.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if not isinstance(a, unreal.WorldSettings)])
    lit = dict(cast_shadow=True, affect_dynamic_indirect_lighting=True, affect_distance_field_lighting=True)
    for n in ("Sand", "Rock"):
        setp(st.mesh("tank " + n.lower(), MESH + "SM_BigTank" + n, "M_BigTank" + n), **lit)
    low, high, back = sp["floor"] * 100, sp["deep"] * 100, sp["back"] * 100
    st.mesh("tank surface", "/Engine/BasicShapes/Plane", "M_BigTankSurface", (back / 2, 0, high), (back / 100 + 4, 36, 1), (180, 0, 0))
    st.mesh("tank water", "/Engine/BasicShapes/Cube", "M_BigTankWater", (back / 2 + 100, 0, (low + high) / 2 - 15), (back / 100 + 2, 36, (high - low) / 100 + 0.3))
    body = eal.load_asset(MESH + "SM_BigTankManta")
    row = sp["poses"][pose]
    c = st.instanced("tank manta", body, [row], len(row) - 7, mobility=unreal.ComponentMobility.MOVABLE)
    c.set_material(0, eal.load_asset(MAT + "/M_BigTankManta"))
    f = st.actor(unreal.ExponentialHeightFog, "tank fog").get_component_by_class(unreal.ExponentialHeightFogComponent)
    setp(f, fog_density=0.00001, fog_height_falloff=0.001, start_distance=0.0, enable_volumetric_fog=True, volumetric_fog_scattering_distribution=0.4,
         volumetric_fog_distance=2300.0, volumetric_fog_start_distance=0.0, volumetric_fog_near_fade_in_distance=0.0,
         fog_inscattering_luminance=unreal.LinearColor(0, 0, 0, 1), directional_inscattering_luminance=unreal.LinearColor(0, 0, 0, 1))
    d = [-v for v in sp["to_lamp"]]
    r = (math.degrees(math.asin(d[2])), math.degrees(math.atan2(d[1], d[0])), 0)
    lc = st.actor(unreal.DirectionalLight, "tank lamps", (0, 0, 1000), r).get_component_by_class(unreal.DirectionalLightComponent)
    setp(lc, intensity=math.pi * LAMPS * sp["numbers"]["BT_GAIN"], mobility=unreal.ComponentMobility.MOVABLE, light_source_angle=5.0,
         light_function_material=eal.load_asset(MAT + "/L_BigTankLamp"), light_function_scale=unreal.Vector(1, 1, 1), light_function_fade_distance=1e7,
         atmosphere_sun_light=False, volumetric_scattering_intensity=BEAMS, cast_volumetric_shadow=True)
    lc.set_light_color(unreal.LinearColor(*sp["light"], 1), False)
    sc = st.actor(unreal.SkyLight, "tank ambient", (0, 0, 200)).get_component_by_class(unreal.SkyLightComponent)
    setp(sc, mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, cubemap=eal.load_asset(TEX + "/T_BigTankSky"),
         intensity=AROUND, volumetric_scattering_intensity=0.0, real_time_capture=False, lower_hemisphere_is_black=False)
    sc.recapture_sky()
    aq_level.post(st)
    aq_level.camera(st, sp["cameras"][screen])
    if not les().save_current_level():
        log("FAILED to save the big tank's level")
    log("big tank: level built for", screen, "pose", pose, "with", len(st.acts.get_all_level_actors()), "actors")


def is_open():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()


def enter():
    """Remember which level was open, for leave()."""
    if not is_open().startswith(LEVEL + "."):
        unreal._aq_bigtank_before = is_open()


def leave():
    """The level that was open before, or the engine's empty one, and the card's memory given back: it is short and shared."""
    if is_open().startswith(LEVEL + "."):
        before = getattr(unreal, "_aq_bigtank_before", "")
        # the reef's level is what the shared session is left on (its lead, 24 Dec); loaded, never saved
        les().load_level(aq_level.LEVEL if eal.does_asset_exist(aq_level.LEVEL) or before.startswith(aq_level.LEVEL + ".") else "/Engine/Maps/Entry")
    unreal._aq_bigtank = None
    aq_lib.MAT = aq_level.MAT = ROOT + "/Mat"                    # the shared helpers' own folders again, for whoever runs next without reloading them
    aq_import.TEX = ROOT + "/Tex"
    unreal.SystemLibrary.collect_garbage()
    log("big tank: left; open now:", is_open())


# ---------------------------------------------------------------- the picture

def still(out_dir, width=1920, height=1080, warmup=60, percent=60, quality="laptop", cvars=None):
    """As aq_render.render, for this level and one frame; returns at once, done.txt says when. The animal does not move, so nothing is played."""
    now = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()
    if not now.startswith(LEVEL + "."):
        enter()
        les().load_level(LEVEL)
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
    setp(job, map=unreal.SoftObjectPath(LEVEL + ".BigTank"), sequence=unreal.SoftObjectPath("%s/%s.%s" % (OWN, SEQ, SEQ)), job_name="big tank")
    cfg = job.get_configuration()
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
         output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
         output_frame_rate=unreal.FrameRate(60, 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=1)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting), spatial_sample_count=1, temporal_sample_count=1,
         override_anti_aliasing=False, engine_warm_up_count=warmup, render_warm_up_count=warmup, use_camera_cut_for_warm_up=False)
    cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
    for k, v in {**QUALITY[quality], "r.ScreenPercentage": percent, **(cvars or {})}.items():
        cv.add_or_update_console_variable(k, float(v))

    def finished(executor, success):
        with open(os.path.join(out_dir, "done.txt"), "w") as f:
            f.write("ok" if success else "failed")
        log("RENDER_DONE", success)

    ex = unreal.MoviePipelinePIEExecutor()
    ex.on_executor_finished_delegate.add_callable_unique(finished)
    unreal._aq_bigtank = (ex, finished)                          # alive past this script
    sub.render_queue_with_executor_instance(ex)
    log("RENDER_STARTED")
