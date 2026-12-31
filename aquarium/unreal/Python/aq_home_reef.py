"""The home reef in Unreal: each TV the front glass of its own home tank (aquarium/handover/home-reef.md). Left (south): a bubble-tip anemone on live rock with its
clownfish, two tangs and two cleaner shrimps. Right (north): seahorses holding on among fans, weed and rubble, a pair of mandarins on the bed.

    bring(only)  materials(only)  level(screen, animals)  still(out, w, h, ...)  live()  leave()       aq_scene.Scene's own

What it reads in <workspace>/assets/home-reef/ is written by aquarium/tools/home_reef_shapes.py `export` (meshes, maps, home-reef.json with the numbers) and
aquarium/tools/home_reef_engine.py (tank_shell.json; `moment`: moment.json and T_HomeReef_PointsStill.exr). animals: "none", or "moment".

The set never moves (the world holds its fans and weed still, and the seahorses' perches on them): as the goldfish's, each piece is one instance made 1 / K as
deep as it is wide, so the engine has it where it is drawn, and Nanite runs no vertex movement over it. Its colour is in its points.
The animals are the plug-in's, each species' mesh wearing its material, which moves it exactly as the world's Python does (home_reef_move_check.py):
  the clownfish, tangs, mandarins   the platform's fish (aq_scene_fish; the mandarin's fins clear)
  the seahorses                     Shaders/home_reef_seahorse_move.hlsl: the one skin bent along its middle line from the record
  the shrimps                       Shaders/home_reef_shrimp_move.hlsl: gait, rocking, feelers, swimming legs
  the anemones                      the plug-in places the foot (column, disc, mouth: it never moves); the fingers are this level's own meshes,
                                    SM_HomeReef_AnemoneA and B, each vertex laid on the world's nine points of its finger (the SHAPE message, which the
                                    plug-in keeps in T_HomeReef_Points): Shaders/home_reef_fingers_move.hlsl. A still has no plug-in: its level's fingers
                                    wear MI_HomeReef_Anemone_Still, which reads the moment's points (T_HomeReef_PointsStill, from home_reef_engine moment).
Light and tone: the shell's lamps (each tank's `shell.lamps` in the scene file: narrow pools from above), its fill and haze, and the shared post at the
tanks' own exposure (aq_tank_shell.post: 0, where open water takes -0.75); nothing of its own, no Film* value."""
import unreal
import aq_scene
import aq_scene_fish
import aq_tank_shell
from aq_lib import ensure, log, save, setp, eal

SM = unreal.MaterialShadingModel
S = aq_scene.Scene("HomeReef", tank=True, cvars=aq_tank_shell.WATER_MOVES)
K = S.tank["k"]
WET = 0.45                  # the stone's painted colour (white light, the film's cream) times this: AQUARIUM_PLATFORM.md asks wet rock of 0.06 to 0.12; the first still decides
MODE = {"still": False}     # level(..., "moment"): the fingers read the moment's points, not the plug-in's

SRGB = "float3 c = FromSrgb > 0.5 ? pow(max(VC.rgb, 0.0), 2.2) : VC.rgb;\n"     # a vertex colour written as sRGB (the exporters' linear_to_srgb); 0 if the importer made it linear


def numbers(what):
    return S.spec["numbers"]["shaders"][what]


# ---------------------------------------------------------------- the set

def rock():
    """Live rock and rubble: its colour, and how open it lies to the light (alpha: the shade of its own hollows)."""
    g = S.graph("Rock")
    c = g.custom("rock", SRGB + "Ao = lerp(0.20, 1.0, saturate(VC.a));\nreturn c * Wet;", {"VC": g.vertex_colour(), "FromSrgb": g.scalar("FromSrgb", 1.0),
                                                                                         "Wet": g.scalar("Wet", WET)}, 3, [("Ao", 1)])
    g.outputs(c, BASE_COLOR="return", AMBIENT_OCCLUSION="Ao")
    g.to(g.scalar("Rough", .78), "", "ROUGHNESS")
    return g.done()


def growth():
    """Fans, weed, the corals of the seahorses' tank: thin, seen from both sides, light through them."""
    g = S.graph("Growth", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    c = g.custom("growth", SRGB + "Through = c * float3(0.9, 0.75, 0.55) * 0.5;\nreturn c;", {"VC": g.vertex_colour(), "FromSrgb": g.scalar("FromSrgb", 1.0)}, 3,
                 [("Through", 3)])
    g.outputs(c, BASE_COLOR="return", SUBSURFACE_COLOR="Through")
    g.to(g.scalar("Rough", .55), "", "ROUGHNESS")
    return g.done()


# ---------------------------------------------------------------- the anemones

def points():
    """T_HomeReef_Points: the plug-in's own kind of texture (its shape message), nought until it is fed; and the still's copy, whole floats, never smoothed."""
    if not hasattr(unreal, "SMPointsTexture"):
        raise RuntimeError("this session's plug-in has no SMPointsTexture: the project needs the day's plug-in build")
    save(ensure("T_HomeReef_Points", S.folder, unreal.SMPointsTexture, None))
    full = S.path("T_HomeReef_PointsStill")
    if eal.does_asset_exist(full):
        t = eal.load_asset(full)
        setp(t, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_HDR_F32, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
             filter=unreal.TextureFilter.TF_NEAREST, lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D, max_texture_size=0, never_stream=True,
             address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
        save(t)
        log("home reef: the still's points are", [t.blueprint_get_size_x(), t.blueprint_get_size_y()], "and should be [2048, 160]")
    else:
        log("FAILED home reef: no T_HomeReef_PointsStill: bring() first")


def _flesh(g):
    """The anemone's flesh: its map, light through it (the engine stage's to judge)."""
    c = g.custom("flesh", "float3 c = Map.Sample(MapSampler, UV).rgb;\nThrough = c * float3(1.0, 0.55, 0.45) * 0.6;\nreturn c;",
                 {"Map": g.texture("Map", "T_HomeReef_Anemone_BC"), "UV": g.node("TextureCoordinate")}, 3, [("Through", 3)])
    g.outputs(c, BASE_COLOR="return", SUBSURFACE_COLOR="Through")
    g.to(g.scalar("Rough", .62), "", "ROUGHNESS")


def anemone():
    """The fingers: each vertex on the world's points (Shaders/home_reef_fingers_move.hlsl); the instance's own float 0 is the mesh's first column."""
    g = S.graph("Anemone", shading_model=SM.MSM_SUBSURFACE, used_with_nanite=False, always_evaluate_world_position_offset=True)
    move = g.custom("fingers move", S.code("home_reef_fingers_move", **numbers("fingers")),
                    {"Points": g.texture("Points", "T_HomeReef_Points", "LINEAR_COLOR"), "Old": g.was(g.node("Constant", r=0.0), g.node("Constant", r=numbers("fingers")["OLD"])),
                     "First": g.own(0), **{"UV%d" % i: g.once("TextureCoordinate", coordinate_index=i) for i in range(1, 6)}, "WP": g.calm()}, 3, [("Nrm", 3)])
    g.moved((move, "return"), next(q["wpo_cm"] for q in S.species() if q["name"] == "anemone"))
    _flesh(g)
    g.to(g.vertex(move, "Nrm"), "", "NORMAL")
    m = g.done()
    S.instance("Anemone_Still", m, textures={"Points": "T_HomeReef_PointsStill"})
    return m


def foot():
    """The column, disc and mouth: the plug-in's anemone; it never moves (the tank's squash only)."""
    g = S.graph("AnemoneFoot", shading_model=SM.MSM_SUBSURFACE, used_with_nanite=False)
    _flesh(g)
    g.moved(None, next(q["wpo_cm"] for q in S.species() if q["name"] == "anemone"))
    return g.done()


# ---------------------------------------------------------------- the seahorses and the shrimps

def _painted(name, code, inputs, cm, normal=False):
    """A skin painted in its points (rgb sRGB; a how solid: a fin's skin between its rays is a veil of dots, which the engine's smoothing makes soft)."""
    g = S.graph(name, shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, blend_mode=unreal.BlendMode.BLEND_MASKED, dither_opacity_mask=True)
    r = g.record()
    move = g.custom(name + " move", code, {**inputs(g, r), "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1)}, 3, [("Nrm", 3)] if normal else [])
    g.moved((move, "return"), cm)
    vc = g.vertex_colour()
    c = g.custom(name + " skin", SRGB + "Through = c * 0.45;\nSolid = saturate(VC.a);\nreturn c;", {"VC": vc, "FromSrgb": g.scalar("FromSrgb", 1.0)}, 3,
                 [("Through", 3), ("Solid", 1)])
    g.outputs(c, BASE_COLOR="return", SUBSURFACE_COLOR="Through", OPACITY_MASK="Solid")
    g.to(g.scalar("Rough", .5), "", "ROUGHNESS")
    if normal:
        g.to(g.vertex(move, "Nrm"), "", "NORMAL")
    return g.done()


def seahorse():
    def ins(g, r):
        return {"LP": g.node("LocalPosition"), "N0": g.node("PreSkinnedNormal"), **{"UV%d" % i: g.once("TextureCoordinate", coordinate_index=i) for i in (1, 2, 3)},
                "Phase": r["Phase"], "Amp": r["Amp"], "Bend": r["Bend"], "Pect": r["Pect"], "Pamp": r["Pamp"], "K": r["K"]}
    _painted("Painted_Seahorse", S.code("home_reef_seahorse_move", **numbers("seahorse")), ins, next(q["wpo_cm"] for q in S.species() if q["name"] == "seahorse"), True)


def shrimp():
    def ins(g, r):
        return {"LP": g.node("LocalPosition"), **{"UV%d" % i: g.once("TextureCoordinate", coordinate_index=i) for i in (1, 2)},
                "Phase": r["Phase"], "Amp": r["Amp"], "Pect": r["Pect"], "K": r["K"]}
    _painted("Painted_Shrimp", S.code("home_reef_shrimp_move", **numbers("shrimp")), ins, next(q["wpo_cm"] for q in S.species() if q["name"] == "shrimp"))


def fish():
    """The clownfish and tangs; the mandarins' fins clear."""
    rows = {q["name"]: q["wpo_cm"] for q in S.species()}
    aq_scene_fish.fish(S, "Fish", cm=max(rows["clown"], rows["tang"]))
    aq_scene_fish.fish(S, "FishClear", cm=rows["mandarin"], clear=True)
    aq_scene_fish.instances(S)


# ---------------------------------------------------------------- the level

def dress(st, screen):
    """Both tanks, whichever TV the camera is for: live they are one level."""
    S.shells(st)
    aq_tank_shell.post(st)                  # the tanks' own exposure (aq_tank_shell.EXPOSURE, 0), never the open water's -0.75: lamp-lit (tank-shell.md, "For the views")
    n = S.spec["numbers"]
    for tv in sorted(set(n["set"].values())):
        at = S.row((0.0, 0.0, 0.0), tv=tv)[:6] + [1.0 / K, 1.0, 1.0]          # drawn nearer the glass by 1 / K, as the water shows it
        for name in sorted(m for m, t in n["set"].items() if t == tv):
            st.instanced(name[len("SM_HomeReef_"):].lower() + " " + tv.split("-")[0], name, [at], sizes=3, **aq_scene.LIT)
    worn = "MI_HomeReef_Anemone_Still" if MODE["still"] else "M_HomeReef_Anemone"
    for a in n["anemones"]:                                                    # the fingers: placed where their disc is; the material puts every vertex
        st.instanced(a["mesh"][len("SM_HomeReef_"):].lower(), a["mesh"], [S.row(a["at"], tv=a["tv"]) + [float(a["first"])]], floats=1, material=worn,
                     mobility=unreal.ComponentMobility.MOVABLE, bounds_scale=1.6, **aq_scene.LIT)        # they lean up to 14 cm out of their rest shape


_bring, materials, _level, _still, _live, leave = S.steps(dress, {"points": points, "rock": rock, "growth": growth, "anemone": anemone, "foot": foot,
                                                                   "seahorse": seahorse, "shrimp": shrimp, "fish": fish})


def bring(only=()):
    _bring(only)


def level(screen="south-screen", animals="none"):
    """animals "moment" (home_reef_engine moment): the fingers read that moment's points; anything else, the plug-in's (the level the service opens)."""
    MODE["still"] = "moment" in animals.split("+")
    _level(screen, animals)


def live(need=None, screen="south-screen"):
    MODE["still"] = False
    _live(need, screen)


def still(out_dir, width=1280, height=720, exr=False, **more):
    """One picture. exr: a scene-linear EXR with no tone curve as well, for the light-and-tone check and the HDR headroom (docs/AQUARIUM_PLATFORM.md,
    "Light and tone": look_tone_sweep sweep EXR_DIR NAME --bias 0 --hdr --png DIR); the PNG of that run is then without the curve too.
    aq_scene.still has no such switch, so the job's configuration gets the EXR output as aq_scene sets the job up (as aq_penguins.still does)."""
    if not exr:
        return _still(out_dir, width, height, **more)
    plain = aq_scene.setp

    def setp(obj, **kw):
        plain(obj, **kw)
        if isinstance(obj, unreal.MoviePipelineExecutorJob):
            cfg = obj.get_configuration()
            plain(cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_EXR), compression=unreal.EXRCompressionFormat.ZIP, multilayer=False)
            cfg.find_or_add_setting_by_class(unreal.MoviePipelineColorSetting).set_editor_property("disable_tone_curve", True)
    aq_scene.setp = setp
    try:
        _still(out_dir, width, height, **more)
    finally:
        aq_scene.setp = plain
