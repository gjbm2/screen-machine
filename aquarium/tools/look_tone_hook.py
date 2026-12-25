"""Try post-process values on a still without touching any level (aquarium/handover/platform/look/tone.md). Not a queue tool: a file that a job's
`unreal_server py` step executes inside the build session, with HOOK its path as Windows sees it (//wsl.localhost/Ubuntu/...) and OUT a folder for the report:

    unreal_server py "g={}; exec(open(HOOK).read(), g); g['arm'](NAME, {'bloom_threshold': 1.0}, exr=False, out=OUT)"     # just before a still step
    <the scene's still step>                    # the PIE world's post volumes get the values; with exr=True also a scene-linear EXR
    unreal_server py "g={}; exec(open(HOOK).read(), g); g['disarm']()"                                                    # last step of the job

Arm it before a scene's `level` step, not between `level` and `still`: some drivers' still step alone draws from another camera (big tank, 25 Dec).

arm() replaces unreal.MoviePipelinePIEExecutor by a factory for the NEXT render only (and only within 5 minutes). When the scene's own
still() creates its executor, the factory puts the real class back at once, adds a scene-linear EXR output (MRQ colour setting
disable_tone_curve: the HDR_LinearNoToneCurve picture, the one the HDR plan takes live) if asked, and registers a tick that sets the given
post-process values on every PostProcessVolume of the PIE world (the copy MRQ renders), never on the editor's level. Nothing is saved;
the PIE world goes away with the render. What was set is written to <here>/out/<NAME>.json.
"""
import json
import os
import time

import unreal

OUT = None                                  # set by arm()
WINDOW_S = 300.0


def _real():
    return getattr(unreal, "_look_real_executor", None) or unreal.MoviePipelinePIEExecutor


def disarm():
    real = getattr(unreal, "_look_real_executor", None)
    if real is not None:
        unreal.MoviePipelinePIEExecutor = real
        unreal._look_real_executor = None
    h = getattr(unreal, "_look_tick", None)
    if h is not None:
        unreal.unregister_slate_post_tick_callback(h)
        unreal._look_tick = None
    print("LOOK disarmed")


def _patch_pie(name, values, report):
    state = {"seen": False, "done": False, "t0": time.time()}

    def tick(dt):
        try:
            world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
            if world is None:
                if state["seen"] or time.time() - state["t0"] > WINDOW_S:
                    unreal.unregister_slate_post_tick_callback(unreal._look_tick)
                    unreal._look_tick = None
                    report["ended"] = time.time()
                    with open(os.path.join(OUT, name + ".json"), "w") as f:
                        json.dump(report, f, indent=1, default=str)
                return
            state["seen"] = True
            vols = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.PostProcessVolume)
            for v in vols:
                s = v.get_editor_property("settings")
                for k, x in values.items():
                    s.set_editor_property("override_" + k, True)
                    s.set_editor_property(k, x)
                v.set_editor_property("settings", s)
            if not state["done"]:
                state["done"] = True
                read = []
                for v in vols:
                    s = v.get_editor_property("settings")
                    read.append({"volume": v.get_name(), "priority": v.get_editor_property("priority"),
                                 **{k: str(s.get_editor_property(k)) for k in values},
                                 "auto_exposure_bias": s.get_editor_property("auto_exposure_bias"),
                                 "bloom_intensity": s.get_editor_property("bloom_intensity"),
                                 "bloom_threshold": s.get_editor_property("bloom_threshold"),
                                 "film_toe": s.get_editor_property("film_toe"), "film_slope": s.get_editor_property("film_slope"),
                                 "auto_exposure_method": str(s.get_editor_property("auto_exposure_method")),
                                 "overridden": [k for k in ("auto_exposure_method", "auto_exposure_bias", "bloom_intensity", "bloom_threshold",
                                                            "film_toe", "film_slope", "color_saturation", "color_contrast")
                                                if s.get_editor_property("override_" + k)],
                                 "unbound": v.get_editor_property("unbound")})
                report["pie_world"] = world.get_name()
                report["volumes"] = read
        except Exception as e:                                   # never leave a broken tick behind
            report["error"] = repr(e)
            unreal.unregister_slate_post_tick_callback(unreal._look_tick)
            unreal._look_tick = None
            with open(os.path.join(OUT, name + ".json"), "w") as f:
                json.dump(report, f, indent=1, default=str)

    unreal._look_tick = unreal.register_slate_post_tick_callback(tick)


def arm(name, values, exr=False, out=None):
    global OUT
    OUT = out or os.environ.get("TEMP", ".")
    os.makedirs(OUT, exist_ok=True)
    disarm()
    real = unreal.MoviePipelinePIEExecutor
    unreal._look_real_executor = real
    armed_at = time.time()
    report = {"name": name, "values": values, "exr": exr, "armed": armed_at}

    def factory(*a, **k):
        unreal.MoviePipelinePIEExecutor = real                   # one shot
        unreal._look_real_executor = None
        if time.time() - armed_at > WINDOW_S:
            report["expired"] = True
            return real(*a, **k)
        if exr:
            q = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem).get_queue()
            for j in q.get_jobs():
                cfg = j.get_configuration()
                e = cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_EXR)
                e.set_editor_property("compression", unreal.EXRCompressionFormat.ZIP)
                e.set_editor_property("multilayer", False)
                cfg.find_or_add_setting_by_class(unreal.MoviePipelineColorSetting).set_editor_property("disable_tone_curve", True)
            report["exr_jobs"] = len(q.get_jobs())
        if values:
            _patch_pie(name, values, report)
        else:
            with open(os.path.join(OUT, name + ".json"), "w") as f:
                json.dump(report, f, indent=1, default=str)
        return real(*a, **k)

    unreal.MoviePipelinePIEExecutor = factory
    print("LOOK armed", name, values, "exr" if exr else "png")
