"""look-local (the keeper's local-contrast trial, 25 Dec): the engine's own local exposure on every post-process volume of the OPEN level, in memory only.
Never saves anything: a level left changed is discarded when the scene leaves (LevelEditorSubsystem.LoadLevel's default policy is Discard), and back()
puts the volumes as they were. Run inside the build session:

    exec(open(r'C:\\Users\\Greg\\sm-aquarium\\assets\\look-local\\look_local_ue.py').read(), {'__name__': 'll', 'DO': "le(1.6, 0.0)"})
    ... DO: "back()"
"""
import unreal

KEYS = ("local_exposure_method", "local_exposure_detail_strength", "local_exposure_blurred_luminance_blend",
        "local_exposure_highlight_contrast_scale", "local_exposure_shadow_contrast_scale")


def _vols():
    return [a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a, unreal.PostProcessVolume)]


def _open():
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    return w.get_path_name() if w else "?"


def _state(s):
    return " ".join("%s=%s%s" % (k.replace("local_exposure_", ""), s.get_editor_property(k), "" if s.get_editor_property("override_" + k) else "(off)") for k in KEYS)


def le(detail=1.0, blend=0.0, highlight=1.0, shadow=1.0):
    if not hasattr(unreal, "_ll_orig"):
        unreal._ll_orig = {}
    vols = _vols()
    bil = getattr(unreal.LocalExposureMethod, "BILATERAL", None)
    for pp in vols:
        s = pp.get_editor_property("settings")
        key = pp.get_path_name()
        if key not in unreal._ll_orig:
            unreal._ll_orig[key] = {k: (s.get_editor_property("override_" + k), s.get_editor_property(k)) for k in KEYS}
        for k, v in (("local_exposure_method", bil), ("local_exposure_detail_strength", float(detail)), ("local_exposure_blurred_luminance_blend", float(blend)),
                     ("local_exposure_highlight_contrast_scale", float(highlight)), ("local_exposure_shadow_contrast_scale", float(shadow))):
            if v is None:
                continue
            s.set_editor_property("override_" + k, True)
            s.set_editor_property(k, v)
        pp.set_editor_property("settings", s)
        unreal.log("AQ: look-local: %s %s: %s" % (_open(), pp.get_name(), _state(pp.get_editor_property("settings"))))
    if not vols:
        unreal.log("AQ: FAILED look-local: no post-process volume in " + _open())


def back():
    orig = getattr(unreal, "_ll_orig", {})
    for pp in _vols():
        was = orig.get(pp.get_path_name())
        if not was:
            continue
        s = pp.get_editor_property("settings")
        for k, (ov, v) in was.items():
            s.set_editor_property(k, v)
            s.set_editor_property("override_" + k, ov)
        pp.set_editor_property("settings", s)
        unreal.log("AQ: look-local: put back %s %s: %s" % (_open(), pp.get_name(), _state(pp.get_editor_property("settings"))))
    unreal._ll_orig = {}


def show():
    for pp in _vols():
        unreal.log("AQ: look-local: %s %s: %s" % (_open(), pp.get_name(), _state(pp.get_editor_property("settings"))))


if "DO" in globals():
    exec(DO)
