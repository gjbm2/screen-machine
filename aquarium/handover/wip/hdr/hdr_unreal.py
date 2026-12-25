"""Run inside the shared Unreal session, after aq_open_ocean has been loaded by scene_still (see film.sh). The open ocean's recorded world, played as
aq_open_ocean.clip() plays it, but written as scene-linear half floats: everything the engine's tonemapper is given (exposure and bloom in it), no tone curve.
All it makes in the project is in OpenOcean/Trial/Hdr: its own recording, the two materials that read it, its level, its sequence. Nothing of the scene's own
is written, nor the builders' recording.

    prepare()                                             the recording (record.py) and the two materials that read it
    level(screen)                                         the level, five fish drawn for each, as live
    film(out, w, h, first, frames, curve=False, ...)      EXR; curve=True: PNG through the engine's own tonemapper, to hold the grade's copy of it against
"""
import json
import os

import unreal
import aq_import
import aq_scene
import aq_open_ocean as O
from aq_lib import WORK, eal, log, save, setp, tools
from aq_quality import QUALITY

S, HOME = O.S, O.OWN + "/Trial/Hdr"
HERE = os.path.abspath(os.path.join(WORK, "..", "assets", "open-ocean-hdr"))
MINE = ("T_OpenOcean_Tape", "M_OpenOcean_SardineTape", "M_OpenOcean_WhalerTape", "MI_OpenOcean_SardineTapeTry")

with open(os.path.join(HERE, "tape.json"), encoding="utf-8") as _f:
    REC = json.load(_f)
# this load of the module only: scene_still loads it afresh at every run
S._spec = {**json.loads(json.dumps(S.spec)), "numbers": {"tape": REC["tape"]}, "meshes": {}}
_path, _graph, _instance = type(S).path, type(S).graph, type(S).instance


def _at(fn, name, *a, **k):
    was, S.folder = S.folder, HOME if S.called(name) in MINE or S.called(name, "MI") in MINE else S.folder
    try:
        return fn(S, name, *a, **k)
    finally:
        S.folder = was


S.path = lambda name: HOME + "/" + name if name in MINE else _path(S, name)
S.graph = lambda name, **k: _at(_graph, name, **k)
S.instance = lambda name, parent, *a, **k: _at(_instance, name, eal.load_asset(S.path(S.called(parent))), *a, **k)
O.TRIAL = HOME + "/" + S.name


def prepare():
    with aq_scene._inside(HOME):
        aq_import.run({"textures": {"T_OpenOcean_Tape": REC["texture"]}, "meshes": {}})
    x, r = eal.load_asset(S.path("T_OpenOcean_Tape")), REC["tape"]
    edge = unreal.TextureAddress.TA_CLAMP
    setp(x, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_HDR_F32, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
         filter=unreal.TextureFilter.TF_NEAREST, lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D, max_texture_size=16384, never_stream=True, address_x=edge, address_y=edge)
    save(x)
    log("hdr: the recording is", (x.blueprint_get_size_x(), x.blueprint_get_size_y()), "and should be", (r["wide"], r["rows"] * r["frames"]))
    O.sardine(name="SardineTape", water=O.W, tape=True)
    O.whaler(tape=True)


def level(screen="north-screen", turn=None):
    if turn:                                                     # the same place, looking elsewhere: degrees up, degrees round
        cam = json.loads(json.dumps(S.camera(screen)))
        cam["rot"] = [turn[0], cam["rot"][1] + turn[1], 0.0]
        S.camera = lambda name: cam
    O.level(screen, "tape", many=None)


def film(out_dir, width, height, first=0, frames=1, percent=100, warmup=60, curve=False, samples=1, cvars=None, cost=False):
    r, seq_name = REC["tape"], "Seq_OpenOceanHdr"
    if not O.is_open().startswith(O.TRIAL + "."):
        O.les().load_level(O.TRIAL)
    if not O.is_open().startswith(O.TRIAL + "."):
        raise RuntimeError("the level %s did not open; %s is open" % (O.TRIAL, O.is_open()))
    if eal.does_asset_exist(HOME + "/" + seq_name):
        eal.delete_asset(HOME + "/" + seq_name)
    seq = tools.create_asset(seq_name, HOME, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(r["rate"], 1))
    seq.set_playback_start(0)
    seq.set_playback_end(frames)
    cam = next(a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a, unreal.CineCameraActor))
    b = seq.add_spawnable_from_instance(cam)
    cut = seq.add_track(unreal.MovieSceneCameraCutTrack).add_section()
    cut.set_range(-600, frames)
    cut.set_camera_binding_id(unreal.MovieSceneSequenceExtensions.get_portable_binding_id(seq, seq, b))
    t = seq.add_track(unreal.MovieSceneMaterialParameterCollectionTrack)            # the recording's pages, as aq_open_ocean.clip turns them
    t.set_editor_property("mpc", eal.load_asset(S.path("MPC_OpenOcean")))
    s, res = t.add_section(), seq.get_tick_resolution()
    s.set_range(-600, frames)
    for f in [-600, *range(frames)]:
        key = unreal.FrameNumber(int(round(f * res.numerator / res.denominator / r["rate"])))
        for name, v in (("Moment", first + max(f, 0)), ("Step", 1.0 if f > 0 else 0.0)):
            s.add_scalar_parameter_key(name, key, float(v), unreal.MovieSceneKeyInterpolation.CONSTANT)
    eal.save_loaded_asset(seq)
    sub = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    q = sub.get_queue()
    for j in list(q.get_jobs()):
        q.delete_job(j)
    job = q.allocate_new_job(unreal.MoviePipelineExecutorJob)
    setp(job, map=unreal.SoftObjectPath("%s.%s" % (O.TRIAL, S.name)), sequence=unreal.SoftObjectPath("%s/%s.%s" % (HOME, seq_name, seq_name)), job_name="open ocean hdr")
    cfg = job.get_configuration()
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
         output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
         output_frame_rate=unreal.FrameRate(r["rate"], 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=frames)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting), use_lod_zero=False)
    if curve:
        cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    else:
        setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_EXR), compression=unreal.EXRCompressionFormat.ZIP, multilayer=False)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineColorSetting), disable_tone_curve=not curve)
    aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    setp(aa, spatial_sample_count=samples, temporal_sample_count=1, override_anti_aliasing=samples > 1, engine_warm_up_count=warmup, render_warm_up_count=warmup,
         use_camera_cut_for_warm_up=False)
    if samples > 1:                                              # every point drawn several times and nothing smoothed over time
        setp(aa, anti_aliasing_method=unreal.AntiAliasingMethod.AAM_NONE)
    cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
    for k, v in {**QUALITY["laptop"], "r.ScreenPercentage": percent, **O.W.cvars, **(cvars or {})}.items():
        cv.add_or_update_console_variable(k, float(v))
    if cost:
        cv.add_or_update_console_variable("r.GPUCsvStatsEnabled", 1.0)
        setp(cv, start_console_commands=["csvprofile start"], end_console_commands=["csvprofile stop"])

    def finished(executor, success):
        with open(os.path.join(out_dir, "done.txt"), "w") as f:
            f.write("ok" if success else "failed")
        log("RENDER_DONE", success)

    ex = unreal.MoviePipelinePIEExecutor()
    ex.on_executor_finished_delegate.add_callable_unique(finished)
    unreal._aq_open_ocean = (ex, finished, None)                 # alive past this script
    sub.render_queue_with_executor_instance(ex)
    log("RENDER_STARTED")


if globals().get("DO"):                                          # what film.py asks for: "prepare()", "level()", "film(OUT, ...)"
    eval(DO)
