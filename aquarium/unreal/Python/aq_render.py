"""Stills and clips from the running session: Movie Render Queue plays the level off-screen and writes PNGs."""
import os

import unreal
from aq_lib import ROOT, eal, log, setp, tools
from aq_fish import Play
from aq_level import LEVEL
from aq_quality import QUALITY

SEQ = ROOT + "/Seq_Reef"


def sequence(frames, fps):
    if eal.does_asset_exist(SEQ):
        eal.delete_asset(SEQ)
    seq = tools.create_asset("Seq_Reef", ROOT, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(fps, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(frames)
    cam = next(a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a, unreal.CineCameraActor))
    b = seq.add_spawnable_from_instance(cam)
    cut = seq.add_track(unreal.MovieSceneCameraCutTrack).add_section()
    cut.set_range(-600, frames)
    cut.set_camera_binding_id(unreal.MovieSceneSequenceExtensions.get_portable_binding_id(seq, seq, b))
    eal.save_loaded_asset(seq)


def render(out_dir, width, height, frames=1, fps=60, warmup=60, percent=60, quality="laptop", cvars=None, fish=True):
    sequence(frames, fps)
    play = Play() if fish else None
    if play:
        play.place()
    sub = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    q = sub.get_queue()
    for j in list(q.get_jobs()):
        q.delete_job(j)
    job = q.allocate_new_job(unreal.MoviePipelineExecutorJob)
    setp(job, map=unreal.SoftObjectPath(LEVEL + ".Reef"), sequence=unreal.SoftObjectPath(SEQ + ".Seq_Reef"), job_name="reef")
    cfg = job.get_configuration()
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
         output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
         output_frame_rate=unreal.FrameRate(fps, 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=frames)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting), spatial_sample_count=1, temporal_sample_count=1,
         override_anti_aliasing=False, engine_warm_up_count=warmup, render_warm_up_count=warmup, use_camera_cut_for_warm_up=False)
    cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
    for k, v in {**QUALITY[quality], "r.ScreenPercentage": percent, **(cvars or {})}.items():
        cv.add_or_update_console_variable(k, float(v))
    done = os.path.join(out_dir, "done.txt")

    def finished(executor, success):
        if play:
            play.end()
        with open(done, "w") as f:
            f.write("ok" if success else "failed")
        log("RENDER_DONE", success)

    ex = unreal.MoviePipelinePIEExecutor()
    ex.on_executor_finished_delegate.add_callable_unique(finished)
    unreal._aq_executor, unreal._aq_finished = ex, finished      # alive past this script
    if play:
        play.begin()
    sub.render_queue_with_executor_instance(ex)
    log("RENDER_STARTED")
