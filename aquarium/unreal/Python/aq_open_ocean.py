"""The open ocean in Unreal: its water, its surface, its thousands of sardines and its sharks, as one picture. Nothing runs unless it is called.

The scene (/Game/Aquarium/OpenOcean/OpenOcean, on aq_scene.py; run by aquarium/tools/scene_still.py):
    bring()                          the sardine's meshes, the daylight's map, a recording if there is one, and our own copy of the big tank's blacktip
    materials(only)                  the water's five, `sardine`, `whaler`; by name only: `sardine_tape`, `whaler_tape` (a recording's)
    level(screen, animals)           animals: "moment" or a kept one ("b"), from aquarium/tools/open_ocean_engine.py; "tape": the recording; "none"
    still(out, w, h)                 one picture
    clip(out, w, h, first, frames)   the recording played, frame by frame: the world as it moved
    live(need), leave()

The fish alone, and what thousands cost (level FishTrial; run by aquarium/tools/open_ocean_cost.py):
    bring_fish()                     the meshes; the three levels joined in SM_OpenOcean_Sardine18 (18 cm long: scale it by length / 0.18), which casts no shadow
    trial_materials(), trial_level(screen, show), trial_still(...), cost(...)

What it reads, in <workspace>/assets/open-ocean/: open-ocean-fish.json and .bin (open_ocean_fish.py export), open-ocean.json, moment.json (open_ocean_engine.py),
view.json (scene_still.py); and, never changing them, the big tank's bigtank.json and bigtank_sharks.json, its blacktip and that one's maps."""
import array
import json
import os

import unreal
import aq_import
import aq_level
import aq_lib
import aq_open_water
import aq_scene
from aq_lib import PROJECT, ROOT, WORK, Graph, eal, log, save, setp, tools
from aq_quality import QUALITY

OWN = ROOT + "/OpenOcean"
LEVEL, SEQ = OWN + "/FishTrial", "Seq_FishTrial"
FISH, SEA = "M_OpenOcean_TrialSardine", "M_OpenOcean_TrialSea"      # the scene's own is M_OpenOcean_Sardine
SM = unreal.MaterialShadingModel
FLOATS = 18                      # an instance's numbers, as the plug-in lays them out (docs/AQUARIUM.md section 3)
MOVES_CM = 14.0                  # the furthest a point goes on a fish of 20 cm: the tail's tips at a full bend and a full beat, and room to spare
# name: (mesh, first fish, how many, components). Those of one mesh share their fish: the first 5,000 of the 20,000 are the same everywhere
SCHOOLS = {"none": [],
           "lod5": [("SM_OpenOcean_Sardine18", 0, 5000)], "lod10": [("SM_OpenOcean_Sardine18", 0, 5000), ("SM_OpenOcean_Sardine18", 5000, 5000)],
           "lod20": [("SM_OpenOcean_Sardine18", 0, 5000), ("SM_OpenOcean_Sardine18", 5000, 5000), ("SM_OpenOcean_Sardine18", 10000, 10000)],
           "near5": [("SM_OpenOcean_SardineNear", 0, 5000)], "near10": [("SM_OpenOcean_SardineNear", 0, 5000), ("SM_OpenOcean_SardineNear", 5000, 5000)],
           "near20": [("SM_OpenOcean_SardineNear", 0, 5000), ("SM_OpenOcean_SardineNear", 5000, 5000), ("SM_OpenOcean_SardineNear", 10000, 10000)],
           "nanite10": [("SM_OpenOcean_SardineNanite", 0, 10000)], "nanite20": [("SM_OpenOcean_SardineNanite", 0, 10000), ("SM_OpenOcean_SardineNanite", 10000, 10000)]}
ALL = ["none", "lod5", "lod10", "lod20", "near5", "near10", "near20", "nanite10", "nanite20"]


def spec():
    with open(os.path.join(WORK, "..", "assets", "open-ocean", "open-ocean-fish.json")) as f:
        return json.load(f)


les = lambda: unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)      # noqa: E731
is_open = lambda: unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()      # noqa: E731


# ---------------------------------------------------------------- what is brought in

def bring_fish(only=()):
    """only: some of the meshes (their middle and far ones named too), when the rest have not changed."""
    sp = spec()
    sp = {**sp, "meshes": {k: v for k, v in sp["meshes"].items() if not only or k in only}}
    aq_import.run({"textures": {}, "meshes": sp["meshes"]})
    ed = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for name, m in sp["meshes"].items():
        sm = eal.load_asset(OWN + "/" + name)
        if sm is None:
            log("FAILED open ocean: no mesh", name)
            continue
        for i, far in enumerate(m.get("lods", []), 1):
            if ed.set_lod_from_static_mesh(sm, i, eal.load_asset(OWN + "/" + far), 0, True) != i:
                log("FAILED open ocean: level", i, "of", name)
        if m.get("lods") and not ed.set_lod_screen_sizes(sm, m["screen"]):
            log("FAILED open ocean: screen sizes of", name)
        for i in range(ed.get_lod_count(sm)):
            how = ed.get_lod_build_settings(sm, i)
            setp(how, use_full_precision_u_vs=True, recompute_normals=False, remove_degenerates=False, generate_lightmap_u_vs=False)
            ed.set_lod_build_settings(sm, i, how)
            ed.enable_section_cast_shadow(sm, False, i, 0)       # a school's shadow is in its own formula (Shade)
        save(sm)
        n = ed.get_lod_count(sm)
        log("open ocean:", name, "triangles", [sm.get_num_triangles(i) for i in range(n)], "of them Nanite", sm.get_num_nanite_triangles(),
            "coordinate sets", ed.get_num_uv_channels(sm, 0), "slots", len(sm.static_materials), "screen sizes", [round(x, 4) for x in ed.get_lod_screen_sizes(sm)])
        if ed.get_num_uv_channels(sm, 0) < 2:
            log("FAILED open ocean:", name, "lost its second coordinate set: nothing says what is flank and what is fin")


# ---------------------------------------------------------------- materials

NET = "ow.caustic(SeaCaustic, SeaCausticSampler, SeaSlope, SeaSlopeSampler, WP * 0.01, far * 0.01 * 0.0007)"      # the moving light where the fish is


# The skin's numbers as the scene's material has them: two parameters, so that level(look=...) can try others without a shader being compiled. The values are the export's
LOOK = {"Look": ("OF_CURVE", "OF_TILT", "OF_SILVER", "OF_EDGE"), "Shine": ("OF_SHARE", "OF_RIPPLE", "OF_DARK", "OF_WHITE"),
        "Edge": ("OF_RIM", "OF_LOBE", "OF_OVER"), "Follow": ("OF_BACK0", "OF_BACK1", "OF_BESIDE0", "OF_BESIDE1")}      # Follow: where the second and third fish of a shoal's mesh swim (open_ocean_fish_follow.hlsl)
SHOAL_CM = 50.0                 # and how far that may take them


def look_of(changed=None):
    n = {"OF_RIM": .75, "OF_LOBE": 0.0, "OF_OVER": 0.0, **spec()["numbers"], **(changed or {})}
    return {k: tuple(n[x] for x in names) for k, names in LOOK.items()}


def text(v):
    return v if isinstance(v, str) else ", ".join("%.6g" % x for x in v) if isinstance(v, (tuple, list)) else "%.6g" % v      # a string: a parameter's own name


def code(*names, numbers=None):
    """Shaders/<name>.hlsl joined, @TOKEN@ filled from the export's numbers, or from `numbers` over them (a scene's own water)."""
    out = []
    for n in names:
        with open(os.path.join(PROJECT, "Shaders", n + ".hlsl"), encoding="utf-8") as f:
            out.append(f.read())
    s = "\n".join(out)
    for k, v in {**spec()["numbers"], **(numbers or {})}.items():
        s = s.replace("@%s@" % k, text(v))
    if "@" in s:
        raise ValueError("unfilled token: " + s[s.index("@"):][:40])
    return s


def graph(name, **props):
    """A graph of ours in our own folder: the shared helper's folder is changed only while the material is made."""
    was, aq_lib.MAT = aq_lib.MAT, OWN
    try:
        return Graph(name, **props)
    finally:
        aq_lib.MAT = was


def sardine(numbers=None, name=FISH, water=None, tape=False, home=""):
    """The fish's one material, unlit and opaque, without a texture. `water`: the scene's aq_open_water.Water: then the material is made in that scene's own
    folder (M_<Scene><name>) and the flanks mirror that sea. Without one, the trial's own light (`numbers`: other OO_ numbers for it).
    tape: the fish are where the recording has them, not where their instances are (`recorded`)."""
    props = dict(shading_model=SM.MSM_UNLIT, two_sided=True, used_with_instanced_static_meshes=True, used_with_nanite=water is None)      # Nanite: only in the trial
    if water:                                                    # home: a folder of the scene's, for a trial that must not write over what is live
        sc, was = water.S, water.S.folder
        sc.folder = was + home
        try:
            g = sc.graph(name, **props)
        finally:
            sc.folder = was
    else:
        g = graph(name, **props)
    own = lambda i: g.once("PerInstanceCustomData", data_index=i, const_default_value=0.0)      # noqa: E731

    def pair(i):
        s = g.node("PreviousFrameSwitch")
        g.wire(own(i), "", s, "Current Frame")
        g.wire(own(i + 1), "", s, "Previous Frame")
        return s

    def world(e, out=""):
        t = g.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                   transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.wire(e, out, t, "")
        return t

    u0, lp, reach = g.node("TextureCoordinate", coordinate_index=0), g.node("LocalPosition"), MOVES_CM
    if tape:
        t = recorded(g)
        world, swim, shade, reach = t["turn"], {k: t[k] for k in ("Phase", "Amp", "Bend")}, t["Shade"], t["reach"]
    else:
        swim, shade = {"Phase": pair(0), "Amp": pair(2), "Bend": pair(4)}, own(8)
    along = g.custom("along", "return U0.x;", {"U0": u0}, 1)
    u1, seed = g.node("TextureCoordinate", coordinate_index=1), own(10)
    if water:                       # a mesh may hold several fish: each has its own beat, seed and place
        swim["Phase"] = g.custom("own beat", "float k = floor(U1.y * 0.5 + 0.25); return Phase + (k < 0.5 ? 0 : frac(Seed * 97.3 + k * 0.6180340));",
                                 {"U1": u1, "Seed": seed, "Phase": swim["Phase"]}, 1)
    move = g.custom("sardine move", code("open_ocean_fish_move", numbers=numbers), {"LP": lp, "S": along, **swim}, 3, [("Turn", 1)])
    if water:
        free = t["place"] if tape else g.custom("free place", "return float3(X, Y, Z);", {"X": pair(12), "Y": pair(14), "Z": pair(16)}, 3)
        move = g.custom("sardine follows", code("open_ocean_fish_follow", numbers={x: "Follow." + c for x, c in zip(LOOK["Follow"], "xyzw")}),
                        {"D": (move, "return"), "Turn": (move, "Turn"), "LP": lp, "S": along, "Copy": g.custom("copy", "return U1.y;", {"U1": u1}, 1), "Seed": seed,
                         "Bend": swim["Bend"], "Time": g.node("Time"), "Shade": shade, "K": free, "Follow": g.vector("Follow", look_of()["Follow"])}, 3, [("Turned", 1), ("Apart", 3)])
        reach += SHOAL_CM
    put = lambda p: g.custom("moved apart", "return P + A;", {"P": p, "A": (move, "Apart")}, 3)      # noqa: E731
    if tape:
        g.to(t["carry"](put(world(g.custom("moved", "return LP + D;", {"LP": lp, "D": (move, "return")}, 3)))), "", "WORLD_POSITION_OFFSET")
    else:
        g.to(put(world(move, "return")) if water else world(move, "return"), "", "WORLD_POSITION_OFFSET")
    # worked out at the corners, read at every pixel: the slice's own right, the back, the place on the skin
    side = g.vertex(world(g.custom("slice right", "return float3(sin(Turn), cos(Turn), 0);", {"Turn": (move, "Turned" if water else "Turn")}, 3)))
    up = g.vertex(world(g.node("Constant3Vector", constant=unreal.LinearColor(0, 0, 1, 0))))
    more = g.vertex(g.custom("seed and shade", "return float2(frac(Seed + floor(U1.y * 0.5 + 0.25) * 0.6180340), 1 - pow(saturate(1 - Shade), Crowd));",
                             {"Seed": seed, "Shade": shade, "U1": u1, "Crowd": g.scalar("Crowd", 1.0) if water else g.custom("alone", "return 1;", {}, 1)}, 2))      # Crowd: a school of more fish keeps more light off
    if water:
        u1 = g.custom("across and fin", "return float2(U1.x, saturate(U1.y - 2 * floor(U1.y * 0.5 + 0.25)));", {"U1": u1}, 2)
    sees = ({"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS"), "Fwd": g.custom("Fwd", "return ResolvedView.ViewForward;", {}, 3),
                     "Near": g.custom("Near", "return ResolvedView.NearPlane;", {}, 1), "UpW": up, "SideW": side, "U0": u0, "U1": u1, "More": more})
    look = ("open_ocean_fish_pixel", "open_ocean_fish_skin")
    if water:
        sees.update({k: g.vector(k, v) for k, v in look_of().items() if k != "Follow"})
        skin = water.custom(g, "sardine skin", (look[0], "open_ocean_fish_water", look[1]), sees, 3, sea=("Caustic", "Slope"),
                            **{**spec()["numbers"], "OF_NET": NET, **{x: "%s.%s" % (k, c) for k, names in LOOK.items() if k != "Follow" for x, c in zip(names, "xyzw")}})
    else:
        skin = g.custom("sardine skin", code("open_ocean_light", *look, numbers=numbers), sees, 3)
    g.to(skin, "", "EMISSIVE_COLOR")
    setp(g.m, max_world_position_offset_displacement=float(reach))
    return g.done()


def trial_materials():
    sardine()
    g = graph(SEA, shading_model=SM.MSM_UNLIT, two_sided=True)
    g.to(g.custom("trial sea", code("open_ocean_light") + "\nreturn oo.sea(normalize(WP - Cam));", {"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS")}, 3), "", "EMISSIVE_COLOR")
    g.done()
    log("open ocean: the trial's materials built")


# ---------------------------------------------------------------- the trial

def fish_rows(first, count, size):
    """[transform], [its numbers] of these fish of the exported school, for a mesh so many metres long."""
    d, w = array.array("f"), spec()["school"]["wide"]
    with open(os.path.join(WORK, "..", "assets", "open-ocean", "open-ocean-fish.bin"), "rb") as f:
        f.seek(first * w * 4)
        d.frombytes(f.read(count * w * 4))
    turns, floats = [], []
    for i in range(0, len(d), w):
        s = d[i + 7] / size
        turns.append(unreal.Transform(unreal.Vector(d[i], d[i + 1], d[i + 2]), unreal.Quat(d[i + 3], d[i + 4], d[i + 5], d[i + 6]).rotator(), unreal.Vector(s, s, s)))
        ph, amp, bend, seed, shade = d[i + 8:i + 13]
        floats.append([ph, ph - .03, amp, amp, bend, bend, 0.0, 0.0, shade, shade, seed] + [0.0] * (FLOATS - 11))
    return turns, floats


def school(st, label, mesh, first, count):
    """One component. (The plug-in places its own on the graphics card, from the service's records: a script cannot fill those.)"""
    a = st.actor(unreal.Actor, label)
    root = st.sub.k2_gather_subobject_data_for_instance(a)[0]
    cls = unreal.InstancedStaticMeshComponent
    h, why = st.sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=cls))
    c = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(st.sub.k2_find_subobject_data_from_handle(h))
    if c is None:
        raise RuntimeError("no component for %s: %s" % (label, why))
    setp(c, static_mesh=eal.load_asset(OWN + "/" + mesh), mobility=unreal.ComponentMobility.MOVABLE)
    c.set_material(0, eal.load_asset(OWN + "/" + FISH))
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_num_custom_data_floats(FLOATS)
    turns, floats = fish_rows(first, count, spec()["meshes"][mesh]["size"])
    c.add_instances(turns, False, True)
    for i, f in enumerate(floats):
        for k, v in enumerate(f):
            if v:
                c.set_custom_data_value(i, k, v, False)          # one at a time: the engine gives Python no other way
    return c, str(c.get_class().get_name())


def label_of(row):
    return "trial %s %d %d" % row


def trial_level(screen="south-screen", show="lod10"):
    sp = spec()
    if eal.does_asset_exist(LEVEL):
        les().load_level(LEVEL)
    else:
        les().new_level(LEVEL)
    if not is_open().startswith(LEVEL + "."):                    # or all of this would be saved over whatever is open: the reef
        raise RuntimeError("the trial level did not open; %s is open" % is_open())
    st = aq_level.Stage()
    st.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if not isinstance(a, unreal.WorldSettings)])
    was, aq_level.MAT = aq_level.MAT, OWN
    try:
        st.mesh("trial sea", "/Engine/BasicShapes/Sphere", SEA, (0, 0, 0), (110, 110, 110))
    finally:
        aq_level.MAT = was
    kinds = set()
    for row in sorted({r for s in SCHOOLS.values() for r in s}):
        c, kind = school(st, label_of(row), *row)
        c.set_visibility(row in SCHOOLS[show], False)
        kinds.add(kind)
    aq_level.post(st)
    for pp in st.acts.get_all_level_actors():                    # nothing here is lit: no bounced light, so that what is timed is the fish
        if isinstance(pp, unreal.PostProcessVolume):
            s = pp.get_editor_property("settings")
            s.set_editor_property("dynamic_global_illumination_method", unreal.DynamicGlobalIlluminationMethod.NONE)
            pp.set_editor_property("settings", s)
    aq_level.camera(st, sp["cameras"][screen])
    if not les().save_current_level():
        log("FAILED to save the open ocean's trial level")
    log("open ocean: trial level for", screen, "showing", show, "with components of class", sorted(kinds))


def _render(out_dir, width, height, frames, warmup, percent, cvars, before=None, after=None, jpg=False, at=LEVEL, SEQ=SEQ, fps=60, drive=None, cost=False):
    """at: the level. drive: a function of the sequence, for tracks of its own."""
    if not is_open().startswith(at + "."):
        les().load_level(at)
    home = OWN + "/Trial"                                        # nothing that is only for a film stands beside what the live level uses
    if eal.does_asset_exist(home + "/" + SEQ):
        eal.delete_asset(home + "/" + SEQ)
    seq = tools.create_asset(SEQ, home, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(fps, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(frames)
    cam = next(a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a, unreal.CineCameraActor))
    b = seq.add_spawnable_from_instance(cam)
    cut = seq.add_track(unreal.MovieSceneCameraCutTrack).add_section()
    cut.set_range(-600, frames)
    cut.set_camera_binding_id(unreal.MovieSceneSequenceExtensions.get_portable_binding_id(seq, seq, b))
    if drive:
        drive(seq)
    eal.save_loaded_asset(seq)
    sub = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    q = sub.get_queue()
    for j in list(q.get_jobs()):
        q.delete_job(j)
    job = q.allocate_new_job(unreal.MoviePipelineExecutorJob)
    setp(job, map=unreal.SoftObjectPath("%s.%s" % (at, at.rsplit("/", 1)[-1])), sequence=unreal.SoftObjectPath("%s/%s.%s" % (home, SEQ, SEQ)), job_name="open ocean")
    cfg = job.get_configuration()
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
         output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
         output_frame_rate=unreal.FrameRate(fps, 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=frames)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting), use_lod_zero=False)      # or a film draws every fish at its finest, which live does not
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_JPG if jpg else unreal.MoviePipelineImageSequenceOutput_PNG)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting), spatial_sample_count=1, temporal_sample_count=1,
         override_anti_aliasing=False, engine_warm_up_count=warmup, render_warm_up_count=warmup, use_camera_cut_for_warm_up=False)
    cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
    for k, v in {**QUALITY["laptop"], "r.ScreenPercentage": percent, **(cvars or {})}.items():
        cv.add_or_update_console_variable(k, float(v))
    if cost:                                                     # the engine's own profile of those pictures (scene_still --cost fetches it)
        cv.add_or_update_console_variable("r.GPUCsvStatsEnabled", 1.0)
        setp(cv, start_console_commands=["csvprofile start"], end_console_commands=["csvprofile stop"])

    def finished(executor, success):
        if after:
            after()
        with open(os.path.join(out_dir, "done.txt"), "w") as f:
            f.write("ok" if success else "failed")
        log("RENDER_DONE", success)

    ex = unreal.MoviePipelinePIEExecutor()
    ex.on_executor_finished_delegate.add_callable_unique(finished)
    unreal._aq_open_ocean = (ex, finished, before)               # alive past this script
    if before:
        before()
    sub.render_queue_with_executor_instance(ex)
    log("RENDER_STARTED")


PLAIN = {"r.VolumetricFog": 0}                                   # the trial's sea has no fog


def trial_still(out_dir, width=2560, height=1440, percent=67, warmup=40, cvars=None):
    _render(out_dir, width, height, 1, warmup, percent, {**PLAIN, **(cvars or {})})


class Turns:
    """Inside the play world of one run: each trial seen for SETTLE frames, then timed for READ frames into <name>.csv; `moving` ones are placed again every frame."""

    SETTLE, READ = 14, 30

    def __init__(self, trials):
        self.trials, self.n, self.parts, self.handle, self.at, self.moves = trials, 0, None, None, None, {}

    def frames(self):
        return len(self.trials) * (self.SETTLE + self.READ + 2)

    def begin(self):
        self.handle = unreal.register_slate_pre_tick_callback(self.tick)

    def end(self):
        if self.handle:
            unreal.unregister_slate_pre_tick_callback(self.handle)
            self.handle = None

    def say(self, world, line):
        unreal.SystemLibrary.execute_console_command(world, line)

    def tick(self, dt):
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:
            return
        try:
            self.step(world)
        except Exception as e:                                   # said once; the run goes on to its end and the empty files tell
            log("FAILED open ocean: a trial stopped:", repr(e))
            self.end()

    def step(self, world):
        if self.parts is None:
            self.parts = {}
            for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor):
                n = str(a.get_actor_label())
                if n.startswith("trial SM_"):
                    self.parts[n] = a.get_component_by_class(unreal.InstancedStaticMeshComponent)
            self.say(world, "r.GPUCsvStatsEnabled 1")
            self.say(world, "r.ForceLOD -1")
            log("open ocean: timing", len(self.trials), "trials with", len(self.parts), "components")
        span = self.SETTLE + self.READ + 2
        k, f = divmod(self.n, span)
        self.n += 1
        if k >= len(self.trials):
            return self.end()
        name, show, percent, moving, lines = self.trials[k]
        if f == 0:
            seen = {label_of(r) for r in SCHOOLS[show]}
            for n, c in self.parts.items():
                c.set_visibility(n in seen, False)
            self.say(world, "r.ScreenPercentage %g" % percent)
            for x in lines:
                self.say(world, x)
            if moving:
                for r in SCHOOLS[show]:
                    if r not in self.moves:
                        self.moves[r] = fish_rows(*r[1:], spec()["meshes"][r[0]]["size"])[0]
        if moving:
            for r in SCHOOLS[show]:
                self.parts[label_of(r)].batch_update_instances_transforms(0, self.moves[r], False, False, True)
        if f == self.SETTLE:
            self.say(world, "csvprofile STARTFILE=oo_%s.csv" % name)
            self.say(world, "csvprofile START")
        if f == self.SETTLE + self.READ:
            self.say(world, "csvprofile STOP")


def cost(out_dir, width, height, percents=(50, 67), shows=None, moving=(), extra=()):
    """`moving`: schools also placed again every frame, at the first percentage, for what that costs the processor. `extra`: (name, show, percent, [console lines])."""
    trials = [("%s_%dp_%d" % (s, height, p), s, p, False, []) for p in percents for s in (shows or ALL)]
    trials += [("moving_%s_%dp_%d" % (s, height, percents[0]), s, percents[0], True, []) for s in moving]
    trials += [(n, s, p, False, list(x)) for n, s, p, x in extra]
    trials += [("fine_%s_%dp_%d" % (s, height, percents[0]), s, percents[0], False, ["r.ForceLOD 0"]) for s in (shows or ALL) if s in ("lod10", "lod20")]      # every fish at its finest
    trials += [("%s-again_%dp_%d" % (s, height, percents[0]), s, percents[0], False, ["r.ForceLOD -1"]) for s in (shows or ALL) if s in ("none", "lod10")]      # the machine is shared: does it say the same twice?
    t = Turns(trials)
    _render(out_dir, width, height, t.frames() + 20, 30, percents[0], {**PLAIN, "t.MaxFPS": 0, "r.VSync": 0}, t.begin, t.end, jpg=True)


# ---------------------------------------------------------------- the scene

# Moment, Step: of a recording, which of its frames is shown, and how many it is past the picture before. Storm: a still's or a clip's storm (live, the swell says it)
S = aq_scene.Scene("OpenOcean", scalars={"Moment": 0.0, "Step": 0.0, "Storm": 0.0})
# The top of the wind is a gale (owner, 27 Dec: "at high winds would be nice to see proper stormy surface"): from twice the scene's own swell, which the
# breeze gives at about 0.75 (aquarium/scene/open-ocean-day.yaml, wind), to six times it at 1, the water storms: torn grey window, white water in patches,
# clouds of bubbles a metre or two down under it, its sun dimmed and broken (aq_open_water.py, `storm`; Shaders/open_water*.hlsl).
STORM = {"from": 1.6, "to": 6.0}
GOLD = {"from": 0.8, "to": 0.35}           # dawn and dusk: the low sun's colour in the window, its glints and the shafts near it
W = aq_open_water.Water(S, storm=STORM, gold=GOLD)
BIG, SHARK, SHARK_CM = ROOT + "/BigTank/", "SM_OpenOcean_Whaler", 100.0     # cm that the stroke takes a point of a shark of 2.3 m, and room to spare
_with = {"tape": False}


def recorded(g, fine=False):
    """Where the recording has this instance (its float 0: which animal; 1: its scale), for a graph of the scene. turn(v): a direction or place of the mesh's own in
    the world, about the animal's middle; carry(v): the material's movement that puts a point there; now and in the picture before."""
    r = S.spec["numbers"]["tape"]
    now, step = g.mpc("Moment"), g.mpc("Step")
    at = g.was(now, g.raw("moment before", "return M - D;", 1, {"M": now, "D": step}))
    t = g.custom("tape", S.code("open_ocean_tape", TP_WIDE=r["wide"], TP_ROWS=r["rows"], TP_FRAMES=r["frames"], TP_FINE=int(fine)),
                 {"Tape": g.texture("Tape", "T_OpenOcean_Tape", "LINEAR_COLOR"), "Who": g.own(0), "Size": g.own(1), "At": at}, 3, [("Ex", 3), ("Ey", 3), ("Ez", 3), ("Swim", 4), ("Place", 3)])

    def turn(e, out=""):
        return g.custom("turned", "return Ex * V.x + Ey * V.y + Ez * V.z;", {"V": (e, out), **{k: (t, k) for k in ("Ex", "Ey", "Ez")}}, 3)
    part = {k: g.raw("swim " + k, "return S.%s;" % c, 1, {"S": (t, "Swim")}) for k, c in zip(("Phase", "Amp", "Bend", "Shade"), "xyzw")}
    return {"turn": turn, "carry": lambda v: g.custom("carried", "return P + V - WP;", {"P": (t, "return"), "V": v, "WP": g.calm()}, 3),
            "reach": r["reach_cm"] + SHARK_CM, "axes": {k: (t, k) for k in ("Ex", "Ey", "Ez")}, "place": (t, "Place"), **part}


def whaler(tape=False):
    """The big tank's blacktip (its stroke, its skin, its maps: all read, none changed) in this water. Instance floats: 0-1 phase, 2-3 amp, 4-5 bend, 10 seed."""
    big, sk = (_big(f) for f in ("bigtank.json", "bigtank_sharks.json"))
    k, n = sk["kinds"]["blacktip"], {**big["numbers"], **sk["numbers"]}
    g = S.graph("WhalerTape" if tape else "Whaler", shading_model=SM.MSM_DEFAULT_LIT)
    lp, nl, kind = g.node("LocalPosition"), g.node("VertexNormalWS"), g.node("TextureCoordinate", coordinate_index=1)
    if tape:
        t = recorded(g, fine=True)
        axes, swim = t["axes"], {q: t[q] for q in ("Phase", "Amp", "Bend")}
        nl = g.custom("normal", "return normalize(V);", {"V": t["turn"](nl)}, 3)                    # the instance is not turned: the world's normal is the mesh's own
    else:
        axes, swim = {"Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1)}, {"Phase": g.pair(0), "Amp": g.pair(2, 1.0), "Bend": g.pair(4)}
    move = g.custom("shark stroke", S.code("bigtank_shark_move", **{q: v for q, v in n.items() if q.startswith("BT_SK_")}),
                    {"LP": lp, "Nl": nl, "Kind": kind, **axes, **swim, "Wave": g.scalar("Wave", k["wave"])}, 3, [("V0", 3), ("V1", 3), ("V2", 3)])
    if tape:
        g.moved(t["carry"](g.custom("moved", "return P + D;", {"P": t["turn"](lp), "D": (move, "return")}, 3)), t["reach"])
    else:
        g.moved(move, SHARK_CM, "return")
    m = BIG + "T_BigTank" + k["name"]
    skin = W.custom(g, "shark skin", ("open_ocean_shark_water", "bigtank_shark_skin"),
                    {**g.place(), "UV": g.once("TextureCoordinate", coordinate_index=0), "Kind": kind, "VC": g.vertex_colour(),
                     "ColourTex": g.texture("ColourTex", m + "Colour"), "NormalTex": g.texture("NormalTex", m + "Normal", "NORMAL"),
                     "SurfTex": g.texture("SurfTex", m + "Surf", "LINEAR_COLOR"), "GrainTex": g.texture("GrainTex", BIG + "T_BigTankGrain", "NORMAL"),
                     "WearTex": g.texture("WearTex", m + "Wear", "LINEAR_COLOR"), **{v: g.vertex(move, v) for v in ("V0", "V1", "V2")}, "LP": g.vertex(lp),
                     "Up": g.vertex(*axes["Ez"]) if tape else axes["Ez"], "Seed": g.vertex(g.own(10)), "Skin": g.vector("Skin", k["skin"]), "Detail": g.vector("Detail", k["detail"]),
                     "Wet": g.vector("Wet", k["wet"]), "Sheen": g.vector("Sheen", k.get("sheen", (0.0,) * 4)), "Wear": g.vector("Wear", k["wear"])}, 3,
                    [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Metal", 1), ("Glow", 3)], **{q: v for q, v in n.items() if q.startswith("BT_SK_")})
    steel = W.custom(g, "shark steel", ("open_ocean_shark_steel",), {**g.place(), "C": (skin, "return"), "N": (skin, "Nrm"), "Kind": kind}, 3, [("Light", 3)])
    g.outputs(steel, BASE_COLOR="return", EMISSIVE_COLOR="Light")
    g.outputs(skin, NORMAL="Nrm", ROUGHNESS="Rough", SPECULAR="Spec", AMBIENT_OCCLUSION="Ao")
    return g.done()


def _big(file):
    with open(os.path.join(WORK, "..", "assets", "big-tank", file), encoding="utf-8") as f:
        return json.load(f)


def _dress(st, screen):
    W.dress(st)
    if _with["tape"]:
        r = S.spec["numbers"]["tape"]
        for label, mesh, look, rows in (("sardines", "SM_OpenOcean_Sardine18", "SardineTape", r["fish"]), ("sharks", SHARK, "WhalerTape", r["sharks"])):
            st.instanced(label, mesh, [[*q[:3], 0.0, 0.0, 0.0, 1.0, q[3], q[4]] + [0.0] * 8 + [q[5]] for q in rows], 11, material="M_OpenOcean_" + look,
                         mobility=unreal.ComponentMobility.MOVABLE, affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False)


_bring, _materials, _level, _still, _live, _leave = S.steps(_dress, {
    **W.materials, "sardine": lambda: _school(sardine(name="Sardine", water=W)), "whaler": lambda: _worn(SHARK, whaler()),
    "sardine_tape": lambda: sardine(name="SardineTape", water=W, tape=True), "whaler_tape": lambda: whaler(tape=True)})


LIVE, TRIAL = S.map, S.folder + "/Trial/" + S.name      # (the still driver makes a level's path from the scene's name: another name crashed the session, 24 Dec) the level that is published holds no animal: whatever has some in it (a still, a recording) is built in the other


def _school(m):
    """The mesh of one fish, and those of several for each of the world's, which differ in how much light so many keep off each other."""
    _worn("SM_OpenOcean_Sardine18", m)
    for many in [k for k in range(2, 6) if eal.does_asset_exist(S.path("SM_OpenOcean_Shoal%d" % k))]:
        _worn("SM_OpenOcean_Shoal%d" % many, S.instance("SardineShoal%d" % many, "Sardine", scalars={"Crowd": crowd(many)}))


def live(need=None, screen="south-screen"):
    """The level that the service opens: no animal in it, the plug-in draws them from the world's records. The scene file's rows say which meshes."""
    S.map = LIVE
    _with["tape"] = False
    row = next(r for r in S.species() if r["name"] == "sardine")
    want = "SM_OpenOcean_Shoal%d" % many_for(row["count"]) if many_for(row["count"]) > 1 else "SM_OpenOcean_Sardine18"
    if not row["mesh"].endswith("/" + want):
        log("NOTE open ocean: the scene file has", row["count"], "sardines: its row should name", want, "with wpo_cm", MOVES_CM + SHOAL_CM, "; it names", row["mesh"])
    _live(need, screen)


def _worn(mesh, m):
    """The plug-in draws a species with its mesh's own material."""
    sm = eal.load_asset(S.path(mesh))
    if sm.get_material(0) != m:
        sm.set_material(0, m)
        save(sm)


def bring(only=()):
    """bring(["T_OpenOcean_Tape"]) after a new recording: the fish's meshes stay as they are."""
    fish = [n for n in only if n in spec()["meshes"]]
    if fish or not only:
        bring_fish(fish)
    only = [n for n in only if n not in fish]
    if only or not fish:
        _bring(only)
    if not eal.does_asset_exist(S.path(SHARK)):                 # a copy of our own: the big tank's keeps its own material
        if not eal.duplicate_asset(BIG + "SM_BigTankBlacktip", S.path(SHARK)):
            log("FAILED open ocean: no copy of the big tank's blacktip")
    if "T_OpenOcean_Tape" in S.spec["textures"]:                # numbers, not a picture: whole precision, no smaller copies, nothing between two texels
        x, r = eal.load_asset(S.path("T_OpenOcean_Tape")), S.spec["numbers"]["tape"]
        setp(x, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_HDR_F32, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
             filter=unreal.TextureFilter.TF_NEAREST, lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D, max_texture_size=16384, never_stream=True)
        save(x)
        log("open ocean: the recording is", (x.blueprint_get_size_x(), x.blueprint_get_size_y()), "and should be", (r["wide"], r["rows"] * r["frames"]))


def materials(only=()):
    """Nothing named: all but a recording's."""
    _materials(only or [*W.materials, "sardine", "whaler"])


def many_for(count):
    """How many fish to draw for each of the world's, for as many in all as the picture was judged with."""
    return max(1, min(5, int(spec()["drawn"] / count + .5)))


def level(screen="south-screen", animals="none", look=None, many=1):
    """look: {"OF_CURVE": .4, ...}: the sardines in this level wear a skin with these numbers instead (a trial: the mesh keeps its own).
    many: 2 to 5 fish drawn for each of the world's (open_ocean_fish_follow.hlsl); None: by the scene file's count (many_for)."""
    S.map = TRIAL
    many = many or many_for(next(r for r in S.species() if r["name"] == "sardine")["count"])
    _with["tape"] = animals == "tape"
    _level(screen, "none" if animals == "tape" else animals)
    if animals != "none":
        name, n = "SardineTape" if _with["tape"] else "Sardine", 0
        mi = S.instance(name + "Try", name, scalars={"Crowd": crowd(many)}, vectors=look_of(look))
        for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
            c = a.get_component_by_class(unreal.InstancedStaticMeshComponent)
            if c and any(w in c.get_editor_property("static_mesh").get_name() for w in ("Sardine", "_Shoal")):       # the row may name either: here `many` decides
                if many > 1:
                    c.set_mobility(unreal.ComponentMobility.MOVABLE)         # the followers drift: what stands still is not told to the upscaler as moving, and frays
                c.set_static_mesh(eal.load_asset(S.path("SM_OpenOcean_Shoal%d" % many if many > 1 else "SM_OpenOcean_Sardine18")))
                c.set_material(0, mi)
                n += c.get_instance_count()
        log("open ocean:", n, "sardines of the world,", many, "drawn for each")
        les().save_current_level()


ROOM_CM = 64.0                     # a follower swims up to so far from its instance. The engine must know it, or it drops a fish at the picture's edge while a follower still shows


def lean(mesh="SM_OpenOcean_Shoal5", many=5, at=(5.0, 9.0), home="/Trial", name=None, skin=None, look=None, room_cm=None):
    """The same school with its levels of detail at work. The engine picks a fish's level by the size of its box, WIDENED by the furthest its material may move a point
    (PrimitiveSceneProxy.cpp, PadInstanceLocalBounds): 64 cm made a sardine count as over a metre, and all 45,000 were drawn at their finest (24 Dec, 23:22). So the room is
    the mesh's own bounds here, which the engine's two halves agree on, the material sets no limit of its own (0: neither clamped nor widened), and the sizes at which the
    level changes are those of the wide box. at: metres from the eye where the middle and the far level begin. A copy: the mesh that is live is not touched."""
    name, folder = name or mesh + "Lean", OWN + home
    if not eal.does_asset_exist(folder + "/" + name) and not eal.duplicate_asset(OWN + "/" + mesh, folder + "/" + name):
        return log("FAILED open ocean: no copy of", mesh)
    sm, ed = eal.load_asset(folder + "/" + name), unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    room = unreal.Vector(*[room_cm or ROOM_CM] * 3)      # room_cm: for a recording, whose fish are drawn metres from their instances
    setp(sm, positive_bounds_extension=room, negative_bounds_extension=room)
    e = sm.get_bounds().box_extent
    corner = (e.x ** 2 + e.y ** 2 + e.z ** 2) ** .5 / 100
    sizes = [8.0] + [TALL * corner / m for m in at]              # the nearest is without limit; 8 is the most the card's own number holds
    if not ed.set_lod_screen_sizes(sm, sizes):
        log("FAILED open ocean: screen sizes of", name)
    import aq_lib
    mi = aq_lib.instance("MI_" + name[3:], eal.load_asset(skin or S.path("M_OpenOcean_Sardine")), {"Crowd": crowd(many)}, look_of(look), path=folder)
    o = mi.get_editor_property("base_property_overrides")
    setp(o, override_max_world_position_offset_displacement=True, max_world_position_offset_displacement=0.0)
    setp(mi, base_property_overrides=o)
    unreal.MaterialEditingLibrary.update_material_instance(mi)
    save(mi)
    sm.set_material(0, mi)
    save(sm)
    log("open ocean:", name, "box", [round(x) for x in (e.x, e.y, e.z)], "corner %.2f m" % corner, "levels from", at, "m: sizes", [round(x, 3) for x in ed.get_lod_screen_sizes(sm)],
        "; its material may move a point", mi.get_editor_property("base_property_overrides").get_editor_property("max_world_position_offset_displacement"), "cm (0: no limit)")
    if corner < 1.0 or [round(x, 2) for x in ed.get_lod_screen_sizes(sm)[:3]] != [round(x, 2) for x in sizes]:
        log("FAILED open ocean:", name, "has not taken its bounds or its sizes")


TALL = 2.37 * 1.04                 # how large one metre is at one metre: the windows' own projection (glass distance over half its height), and a sardine's middle scale


def swap(name):
    """The school of the level that is open (a posed one) drawn with a mesh of the trial folder, in that mesh's own material."""
    n = 0
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        c = a.get_component_by_class(unreal.InstancedStaticMeshComponent)
        if c and any(w in c.get_editor_property("static_mesh").get_name() for w in ("Sardine", "_Shoal")):
            sm = eal.load_asset(OWN + "/Trial/" + name)
            c.set_static_mesh(sm)
            c.set_material(0, sm.get_material(0))
            n += c.get_instance_count()
    les().save_current_level()
    log("open ocean:", n, "sardines of the world wear", name) if n else log("FAILED open ocean: no sardines to dress")


def crowd(many):
    """How much more light a school keeps off its own with so many fish for each: not `many` times, for they stand in one another's shadow."""
    return 1 + .5 * (many - 1)


def still(out_dir, width=2560, height=1440, cvars=None, light=None, built=None, storm=0.0, surge=None, **more):
    """light, built, storm, surge: the day and the weather in the picture (weather())."""
    S.map = TRIAL
    weather(light, built, storm, surge)
    _still(out_dir, width, height, cvars={**W.cvars, **(cvars or {})}, **more)


# ---------------------------------------------------------------- the day and the weather in a still or a clip

AQ_MPC = "/Game/Aquarium/MPC_Aquarium"


def weather(light=None, built=None, storm=0.0, surge=None):
    """What the plug-in does live, done in the play world of a still or a clip once a frame: the level's sun, sky and exposure as the day has them
    (light: aquarium/service/daylight.py's Day.light(hour); built: its `built`), the collection's Sun, Sky, SunColor, Caustics and Rays from them, the water's
    clock, the swell (surge: [x, y, cm, k / 100, rad/s], Surge0 and how fast its phase turns) and a storm, 0..1 (MPC_OpenOcean's Storm). Nothing saved is
    changed: the level and both collections stay as they are. Nothing given: as the level was built."""
    calm()
    if not (light or storm or surge):
        return
    light, built = dict(light or {}), dict(built or {})
    m, own = eal.load_asset(AQ_MPC), eal.load_asset(S.path("MPC_OpenOcean"))
    seen = {"world": None, "t": None}

    def tick(dt):
        w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not w:
            return
        lib = unreal.MaterialLibrary
        if light and seen["world"] != w.get_path_name():
            of = lambda c: unreal.GameplayStatics.get_all_actors_of_class(w, c)      # noqa: E731
            suns, skies, grades = of(unreal.DirectionalLight), of(unreal.SkyLight), of(unreal.PostProcessVolume)
            if not (suns and skies and grades):
                return
            seen["world"] = w.get_path_name()
            sun, sky = suns[0].get_component_by_class(unreal.DirectionalLightComponent), skies[0].get_component_by_class(unreal.SkyLightComponent)
            sun.set_intensity(light["sun.intensity"])
            sun.set_volumetric_scattering_intensity(light["sun.shafts"])
            sun.set_light_color(unreal.LinearColor(*light["sun.color"], 1), True)
            x, y, z = light["sun.dir"]
            suns[0].set_actor_rotation(unreal.MathLibrary.make_rot_from_x(unreal.Vector(z, -x, -y)), False)
            sky.set_intensity(light["sky.intensity"])
            sky.set_light_color(unreal.LinearColor(*light["sky.color"], 1))
            s = grades[0].get_editor_property("settings")
            s.set_editor_property("override_auto_exposure_bias", True)
            s.set_editor_property("auto_exposure_bias", light["exposure.bias"])
            grades[0].set_editor_property("settings", s)
            log("open ocean: the light is set:", light)
        t = float(unreal.GameplayStatics.get_time_seconds(w))
        if light:
            x, y, z = light["sun.dir"]
            for name, v in (("Sun", (-z, x, y, light["sun.intensity"] / built["sun.intensity"])), ("SunColor", (*light["sun.color"], 1.0)),
                            ("Sky", (*(a * b for a, b in zip(light["sky.color"], light["water.color"])), light["sky.intensity"] / built["sky.intensity"]))):
                lib.set_vector_parameter_value(w, m, name, unreal.LinearColor(*v))
            for p in ("mpc.Caustics", "mpc.Rays"):
                lib.set_scalar_parameter_value(w, m, p[4:], light[p])
            lib.set_vector_parameter_value(w, m, "Water", unreal.LinearColor(t % 3000.0, 1.0, 0.0, 0.0))      # the materials read the collection, as live
        if surge:
            was = t if seen["t"] is None else seen["t"]
            lib.set_vector_parameter_value(w, m, "Surge0", unreal.LinearColor(*surge[:4]))
            lib.set_vector_parameter_value(w, m, "Surge1", unreal.LinearColor((surge[4] * t) % 6.2831853, (surge[4] * was) % 6.2831853, 0.0, 0.0))
        seen["t"] = t
        lib.set_scalar_parameter_value(w, own, "Storm", float(storm))
    unreal._aq_open_ocean_weather = unreal.register_slate_pre_tick_callback(tick)
    log("open ocean: weather in the next picture:", "storm %.2f" % storm, "swell", surge, "light" if light else "as built")


def calm():
    """No more weather of weather()'s."""
    if getattr(unreal, "_aq_open_ocean_weather", None):
        unreal.unregister_slate_pre_tick_callback(unreal._aq_open_ocean_weather)
        unreal._aq_open_ocean_weather = None


def leave():
    calm()
    _leave()


def clip(out_dir, width=1280, height=720, first=0, frames=240, percent=60, warmup=60, cvars=None, cost=False, light=None, built=None, storm=0.0, surge=None):
    """The recording from its frame `first`, one of its frames a picture, at its own rate; built by level(..., "tape"). light ... surge: weather()."""
    r, S.map = S.spec["numbers"]["tape"], TRIAL
    weather(light, built, storm, surge)

    def drive(seq):
        t = seq.add_track(unreal.MovieSceneMaterialParameterCollectionTrack)
        t.set_editor_property("mpc", eal.load_asset(S.path("MPC_OpenOcean")))
        s, res = t.add_section(), seq.get_tick_resolution()
        s.set_range(-600, frames)
        for f in [-600, *range(frames)]:                        # it stands still while the engine warms up, and says so (Step), or the first pictures smear
            key = unreal.FrameNumber(int(round(f * res.numerator / res.denominator / r["rate"])))
            for name, v in (("Moment", first + max(f, 0)), ("Step", 1.0 if f > 0 else 0.0)):
                s.add_scalar_parameter_key(name, key, float(v), unreal.MovieSceneKeyInterpolation.CONSTANT)
    _render(out_dir, width, height, frames, warmup, percent, {**W.cvars, **(cvars or {})}, at=S.map, SEQ="Seq_OpenOcean", fps=r["rate"], drive=drive, cost=cost)
