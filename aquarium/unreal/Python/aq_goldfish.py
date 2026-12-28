"""The goldfish tanks in Unreal: each TV the front glass of its own home tank, the castle tank behind the left TV and the stone tank behind the right. v2 (27 Dec):
commons and comets among real-sized stones, a 22 cm castle, Vallisneria and broad leaves (aquarium/handover/goldfish.md; aquarium/handover/wip/goldfish/v2.md).

    bring(only)  materials(only)  level(screen, animals)  still(out, w, h, ...)  live()  leave()       aq_scene.Scene's own

What it reads in <workspace>/assets/goldfish/ is written by aquarium/tools/goldfish_props.py (meshes, maps; the fish by goldfish_v2_fish.py) and goldfish_engine.py
(tank_shell.json, goldfish.json with the poses). screen: a TV, or one of goldfish_engine's CLOSE windows of its glass. animals: "hero", "a", "b" ... joined by "+", or "none".

The fish are the platform's one fish material (aq_scene_fish, fins_move.hlsl): a wave down the spine, a single tail, two rowing fins, as every other fins.py
fish. v1's own movement (goldfish_move.hlsl: the ryukin's double tail and its cloth) is no longer used.
The set never moves: as the cichlids' stones, each tank's set is one instance made 1 / K as deep as it is wide, so the engine has it where it is drawn (shadows, bounced
light, what hides what) and Nanite runs no vertex movement over its triangles. Its colour is in its points (goldfish_props.py); the gravel also has a tiled
map of grains."""
import aq_scene
import aq_scene_fish
import aq_tank_shell
from aq_scene import number

S = aq_scene.Scene("Goldfish", tank=True, cvars=aq_tank_shell.WATER_MOVES)
K = S.tank["k"]
CM = 12.0                                   # the furthest a fish's own movement takes a point, cm: the scene file's largest wpo_cm
TANKS = (("south-screen", "Castle"), ("north-screen", "Stones"))
SET = {"Stone": .55, "Resin": .72, "Clay": .80}            # roughness of each plain set material


# ---------------------------------------------------------------- the fish

def fish():
    aq_scene_fish.fish(S, "Fish", cm=CM)              # opaque fins: a dithered clear fin frays as it moves at this size (the cichlid's round 6)
    aq_scene_fish.instances(S)


# ---------------------------------------------------------------- what stands in the tanks

def set_():
    """Stones, castle, pot: their colour is in their points; a little roughness each. Default lit, so the tank's lamps and its shade fall on them."""
    g = S.graph("Set")
    vc = g.vertex_colour()
    c = g.custom("set", "return VC.rgb;", {"VC": vc}, 3)
    rough = g.scalar("Rough", .6)
    ao = g.custom("open", "return lerp(0.35, 1.0, saturate(VC.a));", {"VC": vc}, 1)            # a: how open the point is to the light
    g.outputs(c, BASE_COLOR="return")
    g.to(rough, "", "ROUGHNESS")
    g.to(ao, "", "AMBIENT_OCCLUSION")
    m = g.done()
    for name, r in SET.items():
        S.instance("Set_" + name, m, scalars={"Rough": r})


def leaf():
    """Ribbon grass and broad leaves: thin, two-sided, light through them where the second UV says so (its y). They stand still for now: their sway (the colour's
    alpha is how freely a point sways, the second UV's x its own beat) is the next stage's."""
    g = S.graph("Set_Leaf", shading_model=aq_scene.SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    vc, two = g.vertex_colour(), g.node("TextureCoordinate", coordinate_index=1)
    c = g.custom("leaf", "Through = VC.rgb * float3(1.0, 1.05, 0.55) * saturate(T.y) * 0.8; return VC.rgb;", {"VC": vc, "T": two}, 3, [("Through", 3)])
    g.outputs(c, BASE_COLOR="return", SUBSURFACE_COLOR="Through")
    g.to(g.scalar("Rough", .38), "", "ROUGHNESS")
    g.done()


GRAVEL = """
// the gravel's grains: the points' own colour times the tiled map's (goldfish_props.py draws it so: colour x 1.6 x the tile), and the grains' relief laid on the
// bed's normal. The map is a glTF normal map imported with its green flipped; its slopes are (gx, gy) on the tile. On the face that lies against the glass
// (the second UV's x is 1) the tile stands upright. Unreal's frame from the tank's: X = -z, Y = x, Z = y.
float3 m = Nm.Sample(NmSampler, UV).xyz;
float gx = -m.x / max(m.z, 0.2), gy = m.y / max(m.z, 0.2);
float face = step(0.5, T.x);
float3 n = normalize(VN - float3(-(1.0 - face) * gy, gx, face * gy) * Relief);
float3 orm = Orm.Sample(OrmSampler, UV).rgb;
Nrm = n; Rough = orm.g; Ao = orm.r;
float3 c = VC.rgb * 1.6 * Bc.Sample(BcSampler, UV).rgb;
// the face against the glass (28 Dec, a near-black band on the TVs): the lamps stand above and behind it and the bed's own top shades it from them, but
// light comes down between the grains: as much as the lamps' level, most at the top and less every 3 cm down (its points' alpha is .50 + .42 k^2, k from
// the picture's bottom edge, 0, to the top, 1; the face is about 5.5 cm high), never black
float k = sqrt(saturate((VC.a - 0.50) / 0.42));
Glow = face * Level * c * 0.8 * (0.15 + 0.85 * exp(-(1.0 - k) * 0.055 / 0.03));
return c;
"""


def gravel():
    from aq_lib import eal
    g = S.graph("Set_Gravel")
    c = g.custom("gravel", GRAVEL, {"UV": g.node("TextureCoordinate"), "T": g.node("TextureCoordinate", coordinate_index=1), "VC": g.vertex_colour(),
                                     "VN": g.node("VertexNormalWS"), "Bc": g.texture("Bc", "T_Goldfish_Gravel_BC"), "Nm": g.texture("Nm", "T_Goldfish_Gravel_N", "NORMAL"),
                                     "Orm": g.texture("Orm", "T_Goldfish_Gravel_ORM", "LINEAR_COLOR"), "Relief": g.scalar("Relief", 1.0),
                                     "Level": g.once("CollectionParameter", collection=eal.load_asset(aq_tank_shell.OWN + "/MPC_TankShell"), parameter_name="Lamp")}, 3,
                 [("Nrm", 3), ("Rough", 1), ("Ao", 1), ("Glow", 3)])
    g.outputs(c, BASE_COLOR="return", NORMAL="Nrm", ROUGHNESS="Rough", AMBIENT_OCCLUSION="Ao", EMISSIVE_COLOR="Glow")
    g.done()


# ---------------------------------------------------------------- the level

EXPOSURE = aq_tank_shell.EXPOSURE        # the tanks' own (0): lamp-lit, not the shared -0.75 of open water (aquarium/handover/tank-shell.md, "For the views")
_EXPOSURE = [EXPOSURE]


def dress(st, screen):
    """Both tanks, whichever TV the camera is for: live they are one level."""
    S.shells(st)
    aq_tank_shell.post(st, _EXPOSURE[0])
    meshes = S.spec["meshes"]
    for tv, tag in TANKS:
        at = S.row((0.0, 0.0, 0.0), tv=tv)[:6] + [1.0 / K, 1.0, 1.0]           # drawn nearer the glass by 1 / K, as the water shows it
        for name in sorted(n for n in meshes if n.startswith("SM_Goldfish_%sTank_" % tag)):
            st.instanced(name[len("SM_Goldfish_"):].lower(), name, [at], sizes=3, **aq_scene.LIT)


_bring, materials, level, still, live, _leave = S.steps(dress, {"set": set_, "leaf": leaf, "gravel": gravel, "fish": fish})


def bring(only=()):
    """aq_scene's bring, but each kind's looks (SM_Goldfish_Common_v1 ...) are the same mesh as the kind's first, byte for byte, so they are copied in the
    project instead of imported again: an import cost minutes each on 25 Dec. Their paints (T_..._v1_BC ...) and the copies come only when `only`
    names a look ("_v"); otherwise everything of a look is passed by. Safe to run twice: a look already there is replaced."""
    import re
    import unreal
    from aq_lib import eal
    only = [only] if isinstance(only, str) else list(only)
    looks = any("_v" in w for w in only)
    spec = S.spec
    is_look = lambda n: re.search(r"_v\d(_|$)", n) is not None          # noqa: E731
    narrow = {**spec, "meshes": {n: r for n, r in spec["meshes"].items() if not is_look(n)},
              "textures": {n: r for n, r in spec["textures"].items() if is_look(n) == looks}}
    if looks:
        narrow["meshes"] = {}
    S._spec = narrow
    try:
        _bring(only)
    finally:
        S._spec = spec
    if looks:
        for n in sorted(n for n in spec["meshes"] if is_look(n)):
            first = re.sub(r"_v\d+$", "", n)
            base = S.path(first)
            if not eal.does_asset_exist(base):
                aq_scene.log("FAILED goldfish: no", first, "to copy into", n)
                continue
            if eal.does_asset_exist(S.path(n)):                        # a run may be made twice (the queue restarts a job): always the base as it is now
                eal.delete_asset(S.path(n))
            made = eal.duplicate_asset(base, S.path(n))
            aq_scene.log("goldfish: look", n, "copied from", first, "ok" if made else "FAILED")
            if made:
                eal.save_asset(S.path(n), only_if_is_dirty=False)


# ---------------------------------------------------------------- the world's own recording, played in the engine (the cichlid's way, read for the pattern)

FLOATS = 18 + 2 * 2                        # an instance's numbers: SMSchool.h's 18, then the fish's two own (fins.py's x), each now and before


class Play:
    """The plug-in's part, in Python: one component a fish, put where the recording (goldfish_engine.py tape) has it before each engine frame, as the
    plug-in does live, with this frame's numbers and the last frame's, so that the engine knows where each point was (no ghosts)."""

    def __init__(self):
        import array
        import json
        import os
        from aq_lib import WORK
        at = os.path.abspath(os.path.join(WORK, "..", "assets", S.view))
        with open(os.path.join(at, "tape.json")) as f:
            self.head = json.load(f)
        self.data = array.array("f")
        with open(os.path.join(at, "tape.bin"), "rb") as f:
            self.data.frombytes(f.read())
        self.who, self.wide, self.frames = self.head["who"], self.head["wide"], self.head["frames"]
        self.at, self.start, self.hold, self.handle, self.parts, self.had = 0, 0, "", None, {}, {}

    def place(self, st):
        import unreal
        for i, w in enumerate(self.who):
            c = st.instanced("tape %d" % i, w["mesh"], [[0, 0, 0, 0, 0, 0, 1] + [0] * FLOATS], FLOATS, mobility=unreal.ComponentMobility.MOVABLE,
                             affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False)
            c.get_owner().root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        self.find(st.acts.get_all_level_actors())
        self.pose(0)

    def find(self, actors):
        import unreal
        self.had, self.parts = {}, {int(str(a.get_actor_label())[5:]): (a, a.get_component_by_class(unreal.InstancedStaticMeshComponent))
                                    for a in actors if str(a.get_actor_label()).startswith("tape ")}

    def pose(self, frame):
        import unreal
        d, n = self.data, self.wide * len(self.who)
        for i, (a, c) in self.parts.items():
            at = self.start if "place" in self.hold else frame
            k, w = at * n + i * self.wide, self.who[i]
            s = w["scale"]
            a.set_actor_transform(unreal.Transform(unreal.Vector(d[k], d[k + 1], d[k + 2]), unreal.Quat(d[k + 3], d[k + 4], d[k + 5], d[k + 6]).rotator(),
                                                   unreal.Vector(s, s, s)), False, False)
            at = self.start if "record" in self.hold else frame
            k, b = at * n + i * self.wide, (at if "record" in self.hold else max(at - 1, 0)) * n + i * self.wide
            now = [d[q + 7 + j] for j in range(5) for q in (k, b)] + [w["seed"], float(w["variant"])] + [d[q + 12 + j] for j in range(self.wide - 12) for q in (k, b)]
            had = self.had.get(i, [None] * len(now))
            for j in range(len(now)):
                if now[j] != had[j]:                     # never "mark the render state dirty": the engine would then take each frame's last place to be this one
                    c.set_custom_data_value(0, j, now[j], False)
            self.had[i] = now

    def tick(self, dt):
        import unreal
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:
            if self.at:
                self.end()
            return
        if not self.at:
            self.find(unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor))
            aq_scene.log("goldfish: playing", len(self.parts), "fish")
        self.at += 1
        self.pose(min(self.start + self.at, self.frames - 1))

    def begin(self, start=0, hold=""):
        import unreal
        self.end()
        self.at, self.start, self.hold, self.handle = 0, start, hold, unreal.register_slate_pre_tick_callback(self.tick)

    def end(self):
        import unreal
        if self.handle:
            unreal.unregister_slate_pre_tick_callback(self.handle)
            self.handle = None
            aq_scene.log("goldfish: played", self.at, "of", self.frames, "frames")


def film(screen="south-screen"):
    """The level with the recording's fish in it. They are not saved: what is on disk stays the level as the service opens it."""
    import unreal
    level(screen, "none")
    unreal._aq_goldfish = Play()
    unreal._aq_goldfish.place(aq_scene.Stage(S))


def clip(out, w, h, frames=600, start=0, hold="", **more):
    """The recording played while Movie Render Queue renders it. start: a frame to begin at; hold: "place", "record" or both stand still."""
    import unreal
    p = unreal._aq_goldfish
    p.begin(start, hold)
    still(out, w, h, warmup=p.head["warm"], frames=frames, **more)


def leave():
    import unreal
    if getattr(unreal, "_aq_goldfish", None):
        unreal._aq_goldfish.end()
        unreal._aq_goldfish = None
    _leave()


def whole(only=()):
    """Every mesh that is in the project wholly in the graphics card's memory from the moment it is there: Nanite otherwise shows its coarsest parts until
    the finer ones have come from the disk (the cichlid's finding, 24 Dec: chopped stones in the first seconds). A mesh not brought yet is passed by."""
    import unreal
    from aq_lib import eal, save
    edit = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for name in S.spec["meshes"]:
        if only and not any(w.lower() in name.lower() for w in only) or not eal.does_asset_exist(S.path(name)):
            continue
        sm = eal.load_asset(S.path(name))
        n = edit.get_nanite_settings(sm)
        if n.get_editor_property("enabled") and n.get_editor_property("target_minimum_residency_in_kb") != 0xFFFFFFFF:
            n.set_editor_property("target_minimum_residency_in_kb", 0xFFFFFFFF)
            edit.set_nanite_settings(sm, n, True)
            save(sm)
            aq_scene.log("goldfish: never streams:", name)


def level_at(screen="south-screen", animals="none", exposure=EXPOSURE):
    """level() with the post volume's bias given, to lay two exposures side by side in one turn of the queue. The level saved is the one asked for:
    a job that tries another ends with a plain level()."""
    _EXPOSURE[0] = float(exposure)
    try:
        level(screen, animals)
    finally:
        _EXPOSURE[0] = EXPOSURE


def level_shadows(screen="south-screen", animals="none", keep="all"):
    """level(), then which pieces of each hood lamp under water cast a shadow: "all" (as the record says), "middle" (the middle piece of each bar
    only), "none". For measuring what the lamps' shadows cost on one card (28 Dec, the P4000); the level is not saved with it."""
    import re
    import unreal
    level(screen, animals)
    if keep == "all":
        return
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if not isinstance(a, unreal.RectLight):
            continue
        m = re.search(r"lamp (\d+) under water (\d+)$", str(a.get_actor_label()))
        c = a.get_component_by_class(unreal.RectLightComponent)
        if not m or not c.get_editor_property("cast_shadows"):
            continue
        on = keep == "middle" and m.group(2) == "1"
        c.set_editor_property("cast_shadows", on)
        aq_scene.log("goldfish: lamp", a.get_actor_label(), "casts a shadow" if on else "casts none")


def still_exr(out_dir, width=1280, height=720, warmup=60, percent=60, quality="laptop"):
    """still() as a scene-linear EXR with no tone curve, for the HDR headroom (docs/AQUARIUM_PLATFORM.md, "Light and tone"): aq_scene.Scene.still has no
    such switch (aq_tank_shell.still has, for its own level only). The rest is aq_scene's still, as it is."""
    import os
    import unreal
    from aq_lib import eal, setp, tools
    from aq_scene import QUALITY, les  # noqa: F401
    here = "%s.%s" % (S.map, S.map.rsplit("/", 1)[-1])
    if not aq_scene.is_open().startswith(here):
        raise RuntimeError("no picture: %s is open, not %s" % (aq_scene.is_open(), here))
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
    for k, v in {**QUALITY[quality], "r.ScreenPercentage": percent, **aq_tank_shell.LUMEN, **S.cvars}.items():
        cv.add_or_update_console_variable(k, float(v))

    def finished(executor, success):
        with open(os.path.join(out_dir, "done.txt"), "w") as f:
            f.write("ok" if success else "failed")
        aq_scene.log("RENDER_DONE", success)

    ex = unreal.MoviePipelinePIEExecutor()
    ex.on_executor_finished_delegate.add_callable_unique(finished)
    unreal._aq_scene = (ex, finished)
    sub.render_queue_with_executor_instance(ex)
    aq_scene.log("RENDER_STARTED")
