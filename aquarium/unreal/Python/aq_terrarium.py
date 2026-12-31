"""The terrarium in Unreal: each TV the front glass of its own enclosure (aquarium/handover/terrarium.md). Left (south): a pool a third of the way up the
glass, a bank, a log under the lamp where river turtles lie, the emerald tree boa on its branch. Right (north): the same kind of enclosure with turtles,
silver dollars, tetras and two dart frogs on the bank.

    bring(only)  materials(only)  level(screen, animals)  still(out, w, h, ...)  live()  leave()       aq_scene.Scene's own (level: see below)

What it reads in <workspace>/assets/terrarium/ is written by aquarium/tools/terrarium_export.py, terrarium_fish.py and terrarium_frog.py (meshes and maps)
and terrarium_engine.py (tank_shell.json, terrarium.json, moments.json and points.exr). animals: "none", a moment of the world "a", "b"
(terrarium_engine.py moments), or "moment".

The set's meshes are in each enclosure's own frame (the middle of the glass); they stand at the shell's (0, height / 2, 0) and are not squashed by their
instance, because the bank, the log and the rocks cross the waterline and must show the break a real one shows: the water's squash is baked into their
points (terrarium_export.squash, the shader's own sum). Until 25 Dec it was their material's offset, which made every lamp draw the set's shadows again
every frame (wip/terrarium/engine.md, "Cost"). Light and tone: the shell's lamps (the scene file's, tank by tank) and its weak fill from above, the shared post (aq_level.post,
through aq_scene); nothing of its own.

Animals: the turtle (terrarium_turtle.hlsl, its pose from the record; terrarium_turtle_skin.hlsl), the frog (terrarium_frog.hlsl), the boa
(terrarium_boa.hlsl: its body laid along SHAPE row 0, the plug-in's points; in a still, T_TerrariumPointsStill, the moment's), and the fish (the
platform's, aq_scene_fish). Each move shader is the world's own drawing (aquarium/tools/terrarium_move_check.py lays them side by side).
"""
import os

import unreal
import aq_import
import aq_scene
import aq_scene_fish
import aq_tank_shell
from aq_lib import WORK, eal, ensure, log, save, setp

S = aq_scene.Scene("Terrarium", tank=True, cvars=aq_tank_shell.WATER_MOVES)
SM = unreal.MaterialShadingModel
# the set's meshes (SM_Terrarium_<name>): which TV's enclosure each stands in, and its maps and material (MI_Terrarium_<map>)
SET = {"south-screen": ("Log", "Ground_South", "Litter_South", "Limbs_South", "Rocks_South", "Wall_South", "Plants_South", "Moss_South"),
       "north-screen": ("Ground_North", "Litter_North", "Limbs_North", "Rocks_North", "Wall_North", "Plants_North", "Moss_North")}
THIN = ("Leaves", "Moss")                                     # single sheets: two sided, light through them
GAIN = {"Leaves": (1.0, .55), "Moss": (1.0, .30)}             # (the colour's gain, light through it); the rest (1, 0)
DAMP = 2.5                                                    # cm above the waterline that stays damp
EXPOSURE = aq_tank_shell.EXPOSURE                             # the shell's number for lamp-lit tanks; a still says which it had
# the ground's section against the front glass (terrarium_ground.ground): where it begins in the map's V, depth / (depth + SKIRT), and its height, SKIRT
SKIRT = {"Ground_South": (0.95 / 1.32, 0.37, 1.0), "Ground_North": (0.95 / 1.32, 0.37, 1.0)}


def _record(name, default):
    return S.spec["numbers"].get(name, default)


def _water():
    """(level A, level B, middle A, middle B), cm: from the tank record's squash vectors."""
    a, b = [e["squash"] for e in S.tank["screens"].values()][:2]
    return (a[1], b[1], a[2], b[2])


# ---------------------------------------------------------------- materials

def set_():
    """Two parents, solid (ground, litter, bark, stone, walls, the log) and thin (leaves, moss: two sided, light through); an instance each map."""
    made = {}
    for thin in (False, True):
        name = "SetThin" if thin else "Set"
        props = dict(shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, tangent_space_normal=False) if thin else dict(tangent_space_normal=False)
        g = S.graph(name, **props)
        c = g.custom("terrarium set", S.code("terrarium_set", DAMP=DAMP),
                     {"UV": g.node("TextureCoordinate"), "WP": g.once("WorldPosition"), "Water": g.vector("Water", _water()), "Gain": g.vector("Gain", (1.0, 0.0)),
                      "BaseTex": g.texture("BaseTex", "T_Terrarium_Log_C"), "NormalTex": g.texture("NormalTex", "T_Terrarium_Log_N", "NORMAL"),
                      "RoughTex": g.texture("RoughTex", "T_Terrarium_Log_R", "LINEAR_COLOR"), "Skirt": g.vector("Skirt", (0.0, 0.0, 0.0)),
                      "Level": g.once("CollectionParameter", collection=eal.load_asset(aq_tank_shell.OWN + "/MPC_TankShell"), parameter_name="Lamp")}, 3,
                     [("Nrm", 3), ("Rough", 1), ("Sss", 3), ("Glow", 3)])
        g.outputs(c, BASE_COLOR="return", NORMAL="Nrm", ROUGHNESS="Rough", EMISSIVE_COLOR="Glow", **({"SUBSURFACE_COLOR": "Sss"} if thin else {}))
        made[thin] = g.done()                                 # no offset: the squash is in the meshes (terrarium_export.squash)
    for m in sorted(set(_maps().values())):
        S.instance(m, made[m in THIN], vectors={"Gain": GAIN.get(m, (1.0, 0.0)), "Water": _water(), "Skirt": SKIRT.get(m, (0.0, 0.0, 0.0))},
                   textures={"BaseTex": "T_Terrarium_%s_C" % m, "NormalTex": "T_Terrarium_%s_N" % m, "RoughTex": "T_Terrarium_%s_R" % m})


def _maps():
    """mesh name -> its material (terrarium.json's rows)."""
    return {n[len("SM_Terrarium_"):]: r["material"] for n, r in S.spec["meshes"].items() if n[len("SM_Terrarium_"):] in [m for v in SET.values() for m in v]}


def _vec3(g, name, a, b, c):
    return g.custom(name, "return float3(A, B, C);", {"A": g.extra(a), "B": g.extra(b), "C": g.extra(c)}, 3)


def turtle():
    """The record's 41 numbers pose the one mesh (terrarium_turtle.hlsl); its skin is the map, wet and lids from the record (terrarium_turtle_skin.hlsl)."""
    g = S.graph("Turtle", tangent_space_normal=False, used_with_nanite=False)
    r = g.record()
    spread = g.custom("spread", "return float4(K, B);", {"K": r["K"], "B": r["Bend"]}, 4)
    ins = {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), **{"UV%d" % i: g.node("TextureCoordinate", coordinate_index=i) for i in (1, 2, 3, 4)},
           "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1), "Out": g.extra(0),
           "Look": g.custom("look", "return float2(A, B);", {"A": g.extra(1), "B": g.extra(2)}, 2),
           **{"%s%d" % (c, j): _vec3(g, "%s%d" % (c, j), at + 3 * j, at + 3 * j + 1, at + 3 * j + 2) for c, at in (("A", 3), ("T", 15), ("P", 27)) for j in range(4)},
           "Spread": spread}
    move = g.custom("turtle move", S.code("terrarium_turtle", **_record("turtle", {})), ins, 3, [("Nrm", 3)])
    g.moved((move, "return"), 16.0)
    vc = g.once("VertexColor")
    c = g.custom("turtle skin", S.code("terrarium_turtle_skin"),
                 {"UV": g.node("TextureCoordinate"), "VC": (vc, "RGB"), "Posed": g.vertex(move, "Nrm"), "Wet": g.vertex(g.extra(39)), "Lids": g.vertex(g.extra(40)),
                  "BaseTex": g.texture("BaseTex", "T_Terrarium_Turtle_C"), "NormalTex": g.texture("NormalTex", "T_Terrarium_Turtle_N", "NORMAL"),
                  "RoughTex": g.texture("RoughTex", "T_Terrarium_Turtle_R", "LINEAR_COLOR")}, 3, [("Nrm", 3), ("Rough", 1), ("Spec", 1)])
    g.outputs(c, BASE_COLOR="return", NORMAL="Nrm", ROUGHNESS="Rough", SPECULAR="Spec")
    return g.done()


FROG = {"TILT": 0.593411945678072, "GROUND": .27, "THIGH": .37, "SHANK": .36, "FOOT": .34, "UPPER": .20, "FORE": .20}   # terrarium_frog.py's (move_check.frog_numbers)


def frog():
    """Its two numbers (amp: reach, bend: crouch) pose the one skin (terrarium_frog.hlsl); colour and roughness are on its points."""
    g = S.graph("Frog", tangent_space_normal=False, used_with_nanite=False)
    r = g.record()
    move = g.custom("frog move", S.code("terrarium_frog", **_record("frog", FROG)),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), **{"UV%d" % i: g.node("TextureCoordinate", coordinate_index=i) for i in (0, 1, 2, 3)},
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1), "Reach": r["Amp"], "Crouch": r["Bend"]}, 3, [("Nrm", 3)])
    g.moved((move, "return"), 3.0)
    c = g.custom("frog skin", "Nrm = normalize(Posed) * Parameters.TwoSidedSign; Rough = lerp(Made.y, 0.08, Eye.y); return VC;",
                 {"VC": (g.once("VertexColor"), "RGB"), "Posed": g.vertex(move, "Nrm"), "Made": g.node("TextureCoordinate", coordinate_index=3),
                  "Eye": g.node("TextureCoordinate", coordinate_index=1)}, 3, [("Nrm", 3), ("Rough", 1)])
    g.outputs(c, BASE_COLOR="return", NORMAL="Nrm", ROUGHNESS="Rough")
    return g.done()


def points():
    """T_TerrariumPoints: the plug-in's own kind of texture, nought until it is fed (the boa's line, SHAPE row 0)."""
    if not hasattr(unreal, "SMPointsTexture"):
        raise RuntimeError("this session's plug-in has no SMPointsTexture: the project needs the day's plug-in build")
    t = ensure("T_TerrariumPoints", S.folder, unreal.SMPointsTexture, None)
    save(t)
    return S.path("T_TerrariumPoints")


def still_points():
    """The boa's line in a moment (terrarium_engine.py moments: points.exr), as a picture of whole floats, for a still: nothing feeds the plug-in's then."""
    f = os.path.abspath(os.path.join(WORK, "..", "assets", "terrarium", "points.exr"))
    with aq_scene._inside(S.folder):
        if not aq_import.import_texture("T_TerrariumPointsStill", f, "hdr"):
            raise RuntimeError("no points.exr: run terrarium_engine moments")
    t = eal.load_asset(S.path("T_TerrariumPointsStill"))
    setp(t, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_HDR_F32, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
         filter=unreal.TextureFilter.TF_NEAREST, lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D, max_texture_size=0, never_stream=True,
         address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
    save(t)
    return S.path("T_TerrariumPointsStill")


def boa():
    """Its body laid along the plug-in's points, its head the record's (terrarium_boa.hlsl); MI_Terrarium_BoaStill reads a moment's points instead."""
    g = S.graph("Boa", tangent_space_normal=False, used_with_nanite=False)
    move = g.custom("boa move", S.code("terrarium_boa", **_record("boa", {})),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "UV1": g.node("TextureCoordinate", coordinate_index=1),
                     "UV2": g.node("TextureCoordinate", coordinate_index=2), "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1), "WP": g.calm(),
                     "Old": g.was(g.node("Constant", r=0.0), g.node("Constant", r=80.0)), "Points": g.texture("Points", points(), "LINEAR_COLOR")}, 3, [("Nrm", 3)])
    g.moved((move, "return"), 200.0)
    c = g.custom("boa skin", S.code("terrarium_turtle_skin"),
                 {"UV": g.node("TextureCoordinate"), "VC": g.vector("NoHorn", (0.0, 0.0, 0.0)), "Posed": g.vertex(move, "Nrm"), "Wet": g.node("Constant", r=0.0),
                  "Lids": g.node("Constant", r=0.0), "BaseTex": g.texture("BaseTex", "T_Terrarium_Boa_C"), "NormalTex": g.texture("NormalTex", "T_Terrarium_Boa_N", "NORMAL"),
                  "RoughTex": g.texture("RoughTex", "T_Terrarium_Boa_R", "LINEAR_COLOR")}, 3, [("Nrm", 3), ("Rough", 1), ("Spec", 1)])
    g.outputs(c, BASE_COLOR="return", NORMAL="Nrm", ROUGHNESS="Rough", SPECULAR="Spec")
    m = g.done()
    try:
        S.instance("BoaStill", m, textures={"Points": still_points()})
    except RuntimeError as e:
        log("FAILED", "terrarium: no still boa:", e)
    return m


def fish():
    aq_scene_fish.fish(S, "FishClear", cm=3.0, clear=True)
    instances()


def instances():
    aq_scene_fish.instances(S)


# ---------------------------------------------------------------- the level

def dress(st, screen):
    S.shells(st)
    aq_tank_shell.fill(S.tank, st)                            # until aq_scene's shells() makes the fill itself; twice is safe
    aq_tank_shell.post(st, EXPOSURE)                          # the tanks' own exposure, not open water's -0.75 (tank-shell.md, "For the views")
    mats = _maps()
    for tv, names in SET.items():
        high = S.tank["screens"][S.tank.get("stands_in", {}).get(tv, tv)]["params"]["Box"][1]
        at = S.row((0.0, high / 2, 0.0), tv=tv)
        for name in names:
            st.instanced(name.lower() + " " + tv.split("-")[0], "SM_Terrarium_" + name, [at], material="MI_Terrarium_" + mats[name], **aq_scene.LIT)


_bring, materials, _level, still, live, leave = S.steps(dress, {"set": set_, "turtle": turtle, "frog": frog, "boa": boa, "fish": fish, "instances": instances})


def level(screen="south-screen", animals="none"):
    """aq_scene's, and a posed boa wears MI_Terrarium_BoaStill: in a still nothing feeds the plug-in's points."""
    _level(screen, animals)
    if animals in ("none", ""):
        return
    acts = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    still_boa = S.path("MI_Terrarium_BoaStill")
    for a in acts.get_all_level_actors():
        if a.get_actor_label() == "SM_Terrarium_Boa" and eal.does_asset_exist(still_boa):
            for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
                c.set_material(0, eal.load_asset(still_boa))
            log("terrarium: the posed boa wears its still's points")
    aq_scene.les().save_current_level()


def still_exr(out_dir, width=1280, height=720, warmup=60, percent=60, quality="laptop"):
    """aq_scene's still as a scene-linear EXR with no tone curve, for the HDR headroom (docs/AQUARIUM_PLATFORM.md, "Light and tone"): Scene.still writes
    PNGs only. Otherwise the same settings as Scene.still."""
    import aq_scene as A
    from aq_lib import tools
    here = "%s.%s" % (S.map, S.map.rsplit("/", 1)[-1])
    if not A.is_open().startswith(here):
        raise RuntimeError("no picture: %s is open, not %s" % (A.is_open(), here))
    name = "Seq_" + S.name
    if eal.does_asset_exist(S.path(name)):
        eal.delete_asset(S.path(name))
    seq = tools.create_asset(name, S.folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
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
    setp(job, map=unreal.SoftObjectPath(here), sequence=unreal.SoftObjectPath("%s.%s" % (S.path(name), name)), job_name=S.view)
    cfg = job.get_configuration()
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
         output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
         output_frame_rate=unreal.FrameRate(60, 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=1)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_EXR), compression=unreal.EXRCompressionFormat.ZIP, multilayer=False)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineColorSetting).set_editor_property("disable_tone_curve", True)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting), spatial_sample_count=1, temporal_sample_count=1,
         override_anti_aliasing=False, engine_warm_up_count=warmup, render_warm_up_count=warmup, use_camera_cut_for_warm_up=False)
    cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
    for k, v in {**A.QUALITY[quality], "r.ScreenPercentage": percent, **aq_tank_shell.LUMEN, **S.cvars}.items():
        cv.add_or_update_console_variable(k, float(v))

    def finished(executor, success):
        with open(os.path.join(out_dir, "done.txt"), "w") as f:
            f.write("ok" if success else "failed")
        log("RENDER_DONE", success)

    ex = unreal.MoviePipelinePIEExecutor()
    ex.on_executor_finished_delegate.add_callable_unique(finished)
    unreal._aq_scene = (ex, finished)
    sub.render_queue_with_executor_instance(ex)
    log("RENDER_STARTED")


def cost_probe(out_dir, width=1280, height=720, probe="", **kw):
    """For timing only: changes the open level in memory (never saved), then aq_scene's still with **kw (frames=120, cost=True). probe, comma separated:
    rigid (the set's shadows cached whatever its material), far (the other TV's lamps off), noshade (no lamp casts shadows),
    nolf (no lamp's light function), still_animals (the animals cast no shadows), dark=WORD (the animals whose mesh has WORD in its name cast none),
    uncap (the lamps' max draw distance off: aq_tank_shell.reach)."""
    acts = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    tags = probe.split(",")
    sets = {(n.lower() + " " + tv.split("-")[0]) for tv, names in SET.items() for n in names}
    for a in acts:
        label = a.get_actor_label()
        for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            if "rigid" in tags and label in sets:
                c.set_editor_property("shadow_cache_invalidation_behavior", unreal.ShadowCacheInvalidationBehavior.RIGID)
            if label.startswith("SM_Terrarium_") and ("still_animals" in tags or any(t.startswith("dark=") and t[5:] in label for t in tags)):
                c.set_editor_property("cast_shadow", False)
        for c in a.get_components_by_class(unreal.RectLightComponent):
            if "far" in tags and label.startswith("tank " + probe_far):
                c.set_editor_property("intensity", 0.0)
                c.set_visibility(False)
            if "noshade" in tags:
                c.set_editor_property("cast_shadows", False)
            if "nolf" in tags:
                c.set_editor_property("light_function_material", None)
            if "uncap" in tags:
                c.set_editor_property("max_draw_distance", 0.0)
    log("terrarium: cost probe", probe, "(in memory only)")
    return S.still(out_dir, width, height, **kw)


probe_far = "north"                                         # cost_probe's "far": the TV not in the picture (the probes take the south TV)


def bring(only=()):
    """aq_scene's; the set's Nanite meshes wholly in the card's memory from the start (the cichlid's lesson: no chopped wood in a still's first seconds)."""
    _bring(only)
    edit = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for name in S.spec["meshes"]:
        if not eal.does_asset_exist(S.path(name)):
            continue
        sm = eal.load_asset(S.path(name))
        n = edit.get_nanite_settings(sm)
        if n.get_editor_property("enabled") and n.get_editor_property("target_minimum_residency_in_kb") != 0xFFFFFFFF:
            n.set_editor_property("target_minimum_residency_in_kb", 0xFFFFFFFF)
            edit.set_nanite_settings(sm, n, True)
            save(sm)
            log("terrarium: never streams:", name)

