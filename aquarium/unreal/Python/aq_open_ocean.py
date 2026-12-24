"""The open ocean's fish in Unreal: the mesh of three levels, its one material, and a trial level that times and pictures thousands of them.
Nothing runs unless it is called; everything lies in /Game/Aquarium/OpenOcean/. The scene's own level, water and sharks are not here.

    bring()                          the meshes; the three levels joined in SM_OpenOcean_Sardine18 (18 cm long: scale it by length / 0.18), which casts no shadow
    materials()                      M_OpenOcean_Sardine (unlit: its look is Shaders/open_ocean_fish_skin.hlsl), M_OpenOcean_TrialSea (the plain sea behind the trial)
    level(screen, show)              the trial level /Game/Aquarium/OpenOcean/FishTrial. show: which of the schools in SCHOOLS is seen
    still(out, w, h, percent=, show=)        one picture of it
    cost(out, w, h, percents=)       every school of SCHOOLS in turn in one run, each timed by the engine's own profiler into a file of its own
    live(need)                       the mesh wears its material and may move a point as far as the row asks
    leave()                          the reef's level again

What it reads: <workspace>/assets/open-ocean/open-ocean-fish.json and .bin (aquarium/tools/open_ocean_fish.py export). How to run it: aquarium/tools/open_ocean_cost.py.
A scene uses only `sardine(...)`: one call that builds the material, in a graph of its own or ours.
"""
import array
import json
import os

import unreal
import aq_import
import aq_level
import aq_lib
from aq_lib import PROJECT, ROOT, WORK, Graph, eal, log, mel, save, setp, tools
from aq_quality import QUALITY

OWN = ROOT + "/OpenOcean"
LEVEL, SEQ = OWN + "/FishTrial", "Seq_FishTrial"
FISH, SEA = "M_OpenOcean_Sardine", "M_OpenOcean_TrialSea"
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

def bring():
    sp = spec()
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

def text(v):
    return ", ".join("%.6g" % x for x in v) if isinstance(v, (tuple, list)) else "%.6g" % v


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


def sardine(numbers=None, name=FISH, water=None):
    """The fish's one material, unlit and opaque, without a texture. `water`: the scene's aq_open_water.Water: then the material is made in that scene's own
    folder (M_<Scene><name>) and the flanks mirror that sea. Without one, the trial's own light (`numbers`: other OO_ numbers for it)."""
    props = dict(shading_model=SM.MSM_UNLIT, two_sided=True, used_with_instanced_static_meshes=True, used_with_nanite=True)
    g = water.S.graph(name, **props) if water else graph(name, **props)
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

    u0 = g.node("TextureCoordinate", coordinate_index=0)
    along = g.custom("along", "return U0.x;", {"U0": u0}, 1)
    move = g.custom("sardine move", code("open_ocean_fish_move", numbers=numbers), {"LP": g.node("LocalPosition"), "S": along, "Phase": pair(0), "Amp": pair(2), "Bend": pair(4)}, 3, [("Turn", 1)])
    g.to(world(move, "return"), "", "WORLD_POSITION_OFFSET")
    # worked out at the corners, read at every pixel: the slice's own right, the back, the place on the skin
    side = g.vertex(world(g.custom("slice right", "return float3(sin(Turn), cos(Turn), 0);", {"Turn": (move, "Turn")}, 3)))
    up = g.vertex(world(g.node("Constant3Vector", constant=unreal.LinearColor(0, 0, 1, 0))))
    u1 = g.node("TextureCoordinate", coordinate_index=1)
    more = g.vertex(g.custom("seed and shade", "return float2(Seed, Shade);", {"Seed": own(10), "Shade": own(8)}, 2))
    sees = ({"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS"), "Fwd": g.custom("Fwd", "return ResolvedView.ViewForward;", {}, 3),
                     "Near": g.custom("Near", "return ResolvedView.NearPlane;", {}, 1), "UpW": up, "SideW": side, "U0": u0, "U1": u1, "More": more})
    look = ("open_ocean_fish_pixel", "open_ocean_fish_skin")
    if water:
        skin = water.custom(g, "sardine skin", (look[0], "open_ocean_fish_water", look[1]), sees, 3, **spec()["numbers"])
    else:
        skin = g.custom("sardine skin", code("open_ocean_light", *look, numbers=numbers), sees, 3)
    g.to(skin, "", "EMISSIVE_COLOR")
    setp(g.m, max_world_position_offset_displacement=MOVES_CM)
    return g.done()


def materials():
    m = sardine()
    for name in spec()["meshes"]:
        sm = eal.load_asset(OWN + "/" + name)
        if sm is not None and sm.get_material(0) != m:
            sm.set_material(0, m)
            save(sm)
    g = graph(SEA, shading_model=SM.MSM_UNLIT, two_sided=True)
    g.to(g.custom("trial sea", code("open_ocean_light") + "\nreturn oo.sea(normalize(WP - Cam));", {"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS")}, 3), "", "EMISSIVE_COLOR")
    g.done()
    log("open ocean: materials built")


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
    """One component, of the plug-in's own class where the project has it: then the engine treats it as it does live."""
    a = st.actor(unreal.Actor, label)
    root = st.sub.k2_gather_subobject_data_for_instance(a)[0]
    cls = unreal.load_class(None, "/Script/SMAquarium.SMSchoolComponent") or unreal.InstancedStaticMeshComponent
    h, why = st.sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=cls))
    c = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(st.sub.k2_find_subobject_data_from_handle(h))
    if c is None:
        raise RuntimeError("no component for %s: %s" % (label, why))
    setp(c, static_mesh=eal.load_asset(OWN + "/" + mesh), mobility=unreal.ComponentMobility.MOVABLE)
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


def level(screen="south-screen", show="lod10"):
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


def _render(out_dir, width, height, frames, warmup, percent, cvars, before=None, after=None, jpg=False):
    if not is_open().startswith(LEVEL + "."):
        les().load_level(LEVEL)
    if eal.does_asset_exist(OWN + "/" + SEQ):
        eal.delete_asset(OWN + "/" + SEQ)
    seq = tools.create_asset(SEQ, OWN, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(60, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(frames)
    cam = next(a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a, unreal.CineCameraActor))
    b = seq.add_spawnable_from_instance(cam)
    cut = seq.add_track(unreal.MovieSceneCameraCutTrack).add_section()
    cut.set_range(-600, frames)
    cut.set_camera_binding_id(unreal.MovieSceneSequenceExtensions.get_portable_binding_id(seq, seq, b))
    eal.save_loaded_asset(seq)
    sub = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    q = sub.get_queue()
    for j in list(q.get_jobs()):
        q.delete_job(j)
    job = q.allocate_new_job(unreal.MoviePipelineExecutorJob)
    setp(job, map=unreal.SoftObjectPath(LEVEL + ".FishTrial"), sequence=unreal.SoftObjectPath("%s/%s.%s" % (OWN, SEQ, SEQ)), job_name="open ocean")
    cfg = job.get_configuration()
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
         output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
         output_frame_rate=unreal.FrameRate(60, 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=frames)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting), use_lod_zero=False)      # or a film draws every fish at its finest, which live does not
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_JPG if jpg else unreal.MoviePipelineImageSequenceOutput_PNG)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting), spatial_sample_count=1, temporal_sample_count=1,
         override_anti_aliasing=False, engine_warm_up_count=warmup, render_warm_up_count=warmup, use_camera_cut_for_warm_up=False)
    cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
    for k, v in {**QUALITY["laptop"], "r.VolumetricFog": 0, "r.ScreenPercentage": percent, **(cvars or {})}.items():
        cv.add_or_update_console_variable(k, float(v))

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


def still(out_dir, width=2560, height=1440, percent=67, warmup=40, cvars=None):
    _render(out_dir, width, height, 1, warmup, percent, cvars)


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
    _render(out_dir, width, height, t.frames() + 20, 30, percents[0], {"t.MaxFPS": 0, "r.VSync": 0}, t.begin, t.end, jpg=True)


# ---------------------------------------------------------------- live, and going away

def live(need=None):
    ok, mesh = True, OWN + "/SM_OpenOcean_Sardine18"
    sm, m = eal.load_asset(mesh), eal.load_asset(OWN + "/" + FISH)
    if sm is None or m is None:
        log("FAILED open ocean live: no mesh or no material")
        return
    if sm.get_material(0) != m:
        sm.set_material(0, m)
        save(sm)
    asked = float((need or {}).get("SM_OpenOcean_Sardine18", 0))
    if asked > float(m.get_editor_property("max_world_position_offset_displacement")):
        ok = False
        log("FAILED open ocean live: the row asks", asked, "cm, the material allows", MOVES_CM)
    log("open ocean live:", "ready" if ok else "NOT ready")


def leave():
    if is_open().startswith(LEVEL + "."):
        les().load_level(aq_level.LEVEL if eal.does_asset_exist(aq_level.LEVEL) else "/Engine/Maps/Entry")
    unreal._aq_open_ocean = None
    unreal.SystemLibrary.collect_garbage()
    log("open ocean: left; open now:", is_open())
