"""The penguins' pool in Unreal: London Zoo's pool seen through a curved acrylic panel before each TV, bulging out into the water, and its Humboldt penguins
(aquarium/handover/penguins.md).

    bring(only)  materials(only)  level(screen, animals)  still(out, w, h, ...)  live()  leave()       aq_scene.Scene's own
    grid(screen)     a checked board in the pool, 1.5 m beyond that TV's glass, for judging the picture's sharpness (a test only: level() clears it)

On the shared parts: the water, its surface, sun, shafts and specks are aq_open_water's from the `water` block of aquarium/scene/penguins.json; the air the birds
drag under is aq_bubbles'; the post is aq_level.post's (put in by the water's dress), with no Film* value of this scene's own. This scene's own: the bird (its one
soft skin moved by penguins_move.hlsl, coloured by penguins_skin.hlsl, its coat of air by bubbles_coat.hlsl), the pool's floor and rocks (penguins_set.hlsl), and
the window (28 Dec): the camera is somebody's standing in front of the TV (the scene's `eye`, the TV's pane its picture), and every material of this scene's
own folder, the shared water's and bubbles' included, moves each point it draws to where the panel shows it (penguins_lens.hlsl, put on by `_lensed`): the
bent view is drawn at the picture's own pixels, never enlarged after. A post-process pass (penguins_panel.hlsl) adds only the glass's own light: the room in the
acrylic, the joint round the edge, the frame's corners.

What it reads in <workspace>/assets/penguins/ is written by aquarium/tools/penguins_spec.py (penguins.json: the meshes, the maps, and in `numbers`: where every piece
of the set stands, each TV's eye and pane, the bird's movement numbers, the band colours), by penguins_bird.py and penguins_window.py (the meshes and maps)."""
import unreal
import aq_bubbles
import aq_open_water
import aq_scene
from aq_lib import log

S = aq_scene.Scene("Penguins")
W = aq_open_water.Water(S)
A = aq_bubbles.Air(S, water=W, quads=128)        # the air the birds drag under: 128 quads a point, not 256. 27 Dec, P4000, the live view: its 40 rows of 256 cost 7.4 ms of
                                                 # 20.5 (translucency 3.0, velocity 4.4), all of them in use; through the bubble the birds are small (platform/bubbles.md: Q128 for a small or far scene)
LOOKS = {"Bird_A": "A", "Bird_B": "B", "Bird_C": "C", "Bird_Young": "Young"}          # the spec's looks: a skin each
FAR_CM = (150.0, 450.0)          # a bird further than these from the camera walks its middle line in 20, then 10 steps, not 80 (penguins_move.hlsl; penguins_move_check: within
                                 # 0.4 and 0.8 mm of the 80 steps' on a 65 cm bird). 27 Dec, 80 birds: the walk was most of the movement's cost
LENS_CM = 1800.0                 # how far the panel moves a point at most (aquarium/service/world/penguins_set.Glass.seen over the whole pool: 6.6 m for the
                                 # farthest thing in view, 16 m for one out of view, brought to the frame's edge): the engine culls by it
SPECKS = ("Bubbles", "Specks", "Bird")          # the lens without Newton's step, the table alone (p90 1.6 px, smooth): a speck or a swimming bird a
                                                # pixel or two out is not seen; 28 Dec, live: the birds' bend in the velocity pass was most of what was left
LAMP = 1.0                       # the viewing room's ceiling strips (penguins_panel.hlsl), times the pre-exposure: in the acrylic, 4 % of it face on
STONE = 0.40                     # the rocks' map is 0.30, 0.25, 0.18 linear; wet rock is 0.06 to 0.12 (docs/AQUARIUM_PLATFORM.md, "Light and tone"): engine.md, round 2


def _n():
    return S.spec["numbers"]


def lens(g, node=None, out="", steps=1):
    """For a material graph `g` of this scene: the node for WORLD_POSITION_OFFSET that draws each point where the TV's panel shows it (penguins_lens.hlsl),
    with the material's own offset `node` (or (node, output)) added in, and the bend taken where the point has moved to. steps: Newton's steps after the
    table in the picture's passes; shadows take none (a shadow a pixel out is not seen)."""
    n = _n()
    moved = (node, out) if node is not None else g.node("Constant3Vector", constant=unreal.LinearColor(0.0, 0.0, 0.0, 0.0))
    if "lens map" not in g.shared:
        g.shared["lens map"] = g.texture("Lens", lens_map(), "LINEAR_COLOR")
    ins = {"P": g.calm(), "Moved": moved, "Cam": g.once("CameraPositionWS"), "Fwd": g.raw("Fwd", "return ResolvedView.ViewForward;", 3), "Lens": g.shared["lens map"]}
    full = g.custom("penguins lens", S.code("penguins_lens", **_lens_numbers(n), PL_STEPS=steps), ins, 3)
    if not steps:
        return full
    shadow = g.custom("penguins lens shadow", S.code("penguins_lens", **_lens_numbers(n), PL_STEPS=0), ins, 3)
    switch = g.node("ShadowReplace")
    g.wire(full, "", switch, "Default")
    g.wire(shadow, "", switch, "Shadow")
    return switch


def lens_map():
    """T_Penguins_Lens (aquarium/tools/penguins_lens.py, brought with the scene's maps): whole floats, read texel by texel, never smaller."""
    t = unreal.EditorAssetLibrary.load_asset(S.path("T_Penguins_Lens"))
    if t is None:
        raise RuntimeError("no T_Penguins_Lens: bring first (the spec makes lens.exr)")
    want = dict(srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_HDR_F32, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                filter=unreal.TextureFilter.TF_NEAREST, lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D, max_texture_size=0, never_stream=True,
                address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
    if any(t.get_editor_property(k) != v for k, v in want.items()):
        for k, v in want.items():
            t.set_editor_property(k, v)
        unreal.EditorAssetLibrary.save_loaded_asset(t)
    return "T_Penguins_Lens"


def _lens_numbers(n):
    w, tv, eyes = n["window"], n["tvs"][0], n["eyes"]
    return {"PL_FORM": 1 if w.get("form") == "pillow" else 0, "PL_A": tv[2] / 2, "PL_B": tv[3] / 2, "PL_D": w["depth"], "PL_P": w["roll"], "PL_Q": w.get("corner", 2.0), "PL_RIM": w["rim_deep"], "PL_MY": tv[1],
            "PL_EA": eyes[0], "PL_EB": eyes[1], "PL_SEAL": w["seal"], "PL_THICK": w["thick"], "PL_LAMP": LAMP, **n["lens"]}


def _lensed(name, **props):
    """S.graph, with the panel's bend on every surface material: on the material's own offset when it gives one (its limit kept, the bend's added; none
    stays none, as for the bubbles that go anywhere), or alone when it gives none. Volumes, light functions and post passes are left as they are."""
    g = _plain_graph(name, **props)
    if props.get("material_domain", unreal.MaterialDomain.MD_SURFACE) != unreal.MaterialDomain.MD_SURFACE:
        return g
    plain_moved, plain_done = g.moved, g.done

    def moved(node, cm, out=""):
        if isinstance(node, tuple):
            node, out = node
        plain_moved((lens(g, node, out, steps=0 if any(k in name for k in SPECKS) else 1), ""), 0.0 if (node is not None and not cm) else float(cm) + LENS_CM)
        g._lens = True

    def done():
        if not getattr(g, "_lens", False):
            moved(None, 0.0)
        return plain_done()
    g.moved, g.done = moved, done
    return g


_plain_graph = S.graph
S.graph = _lensed


# ---------------------------------------------------------------- materials

def bird():
    """The bird: its movement on every vertex (penguins_move.hlsl, the world's own maths: aquarium/tools/penguins_move_check.py), its skin, its coat of air.
    One material, four instances: a skin for each look."""
    n = _n()
    g = S.graph("Bird", always_evaluate_world_position_offset=True)
    r, x = g.record(), [g.extra(i) for i in range(15)]
    four = lambda name, *q: g.custom(name, "return float4(A, B, C, D);", dict(zip("ABCD", q)), 4)      # noqa: E731
    lp, nw = g.node("LocalPosition"), g.node("VertexNormalWS")
    ex, ey, ez = g.axis(1, 0, 0), g.axis(0, 1, 0), g.axis(0, 0, 1)
    # far or near: by the instance's own origin (the point less its offset along the instance's axes), so that every point of one bird agrees
    far = g.custom("bird far", "float3 o = WP - (Ex * LP.x + Ey * LP.y + Ez * LP.z); float d = length(o - Cam); return d > %.1f ? 2.0 : d > %.1f ? 1.0 : 0.0;" % (FAR_CM[1], FAR_CM[0]),
                   {"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS"), "LP": lp, "Ex": ex, "Ey": ey, "Ez": ez}, 1)
    far = g.was(far, g.node("Constant", r=2.0))         # where it was last frame (the velocity pass only): 10 steps, within 0.8 mm, a quarter of a pixel at 1 m; the drawn
                                                        # pose keeps its own steps, so the passes' depths still agree (27 Dec, P4000: the velocity pass was the most)
    move = g.custom("bird move", S.code("penguins_move", **n["move"]),
                    {"LP": lp, "Nw": nw, "Part": g.node("TextureCoordinate", coordinate_index=1), "More": g.node("TextureCoordinate", coordinate_index=2), "VC": g.vertex_colour(),
                     "Ex": ex, "Ey": ey, "Ez": ez, "Bend": r["Bend"], "K": r["K"], "WL": four("wing left", *x[0:4]), "WR": four("wing right", *x[5:9]),
                     "T7": g.custom("twist out", "return float2(A, B);", {"A": x[4], "B": x[9]}, 2), "Legs": four("legs", *x[10:14]), "Far": far}, 3, [("Nrm", 3)])
    g.moved(move, float(n["wpo_cm"]), "return")         # its shadow is the resting bird's: penguins_move.hlsl, SHADOW_DEPTH_SHADER
    # the coat (bubbles_coat.hlsl): the point on the resting body in cm, x toward the tail, z up, as if 65 cm long: the mesh is made so
    rest = g.custom("rest", "return float3(-LP.x, LP.y, LP.z);", {"LP": lp}, 3)
    rest_n = g.custom("rest normal", "float s = max(length(Ez), 1e-6); return normalize(float3(-dot(N, Ex), dot(N, Ey), dot(N, Ez)) / s);", {"N": nw, "Ex": ex, "Ey": ey, "Ez": ez}, 3)
    coat = g.custom("coat", S.code("bubbles_coat"), {"P": g.vertex(rest), "N": g.vertex(rest_n), "Coat": g.vertex(x[14])}, 1)
    bands = {"Band%d" % i: g.vector("Band%d" % i, (*c, 1.0)) for i, c in enumerate(n["bands"][:6])}
    maps = {"BodyC": g.texture("BodyC", "T_Penguins_Body_A_C"), "BodyN": g.texture("BodyN", "T_Penguins_Body_N", "NORMAL"), "BodyM": g.texture("BodyM", "T_Penguins_Body_M", "MASKS"),
            "LimbsC": g.texture("LimbsC", "T_Penguins_Limbs_C"), "LimbsN": g.texture("LimbsN", "T_Penguins_Limbs_N", "NORMAL"), "LimbsM": g.texture("LimbsM", "T_Penguins_Limbs_M", "MASKS")}
    c = g.custom("bird skin", S.code("penguins_skin"), {"UV": g.node("TextureCoordinate"), "VC": g.vertex_colour(), "Moved": g.vertex(move, "Nrm"), "WP": g.once("WorldPosition"), "Nose": ex, "Seed": g.seed(),
                                                         "Coat": coat, **bands, **maps}, 3, [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1)])
    W.wet(g, BASE_COLOR=(c, "return"))
    g.outputs(c, NORMAL="Nrm", ROUGHNESS="Rough", SPECULAR="Spec", AMBIENT_OCCLUSION="Ao")
    m = g.done()
    for look, k in LOOKS.items():
        S.instance(look, m, textures={"BodyC": "T_Penguins_Body_%s_C" % k})
    log("penguins: the bird and its", len(LOOKS), "skins")


def bird_lods(sizes=None):
    """The bird mesh's levels of detail: says their points and switch sizes; with `sizes` (one per level below the first), sets and saves them
    (aq_scene only sets them when the mesh is brought in again; aquarium/tools/penguins_spec.py carries the same numbers)."""
    ed = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    path = S.path("SM_Penguins_Humboldt")
    sm = unreal.load_asset(path)
    if sizes:
        ed.set_lod_screen_sizes(sm, [1.0] + [float(s) for s in sizes])
        unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    got = ed.get_lod_screen_sizes(sm) if hasattr(ed, "get_lod_screen_sizes") else "?"
    log("penguins: bird lods", ed.get_lod_count(sm), [ed.get_number_verts(sm, i) for i in range(ed.get_lod_count(sm))], got, "radius", sm.get_bounds().sphere_radius)


def set_():
    """The floor and the stone of the rocks, lit by the water's sun and sky, wet; they never move."""
    g = S.graph("Set", tangent_space_normal=True, used_with_nanite=False)
    c = g.custom("set", S.code("penguins_set"), {"UV": g.node("TextureCoordinate"), "Tile": g.vector("Tile", (1.0, 0, 0, 0)), "Tone": g.vector("Tone", (1, 1, 1, 1)),
                                                 "C": g.texture("C", "T_Penguins_Floor_C"), "N": g.texture("N", "T_Penguins_Floor_N", "NORMAL"), "M": g.texture("M", "T_Penguins_Floor_M", "MASKS")},
                 3, [("Nrm", 3), ("Rough", 1)])
    W.wet(g, BASE_COLOR=(c, "return"))
    g.outputs(c, NORMAL="Nrm", ROUGHNESS="Rough")
    g.moved(None, 0)
    m = g.done()
    S.instance("Floor", m, textures={"C": "T_Penguins_Floor_C", "N": "T_Penguins_Floor_N", "M": "T_Penguins_Floor_M"})
    S.instance("Stone", m, vectors={"Tone": (STONE, STONE, STONE, 1.0)}, textures={"C": "T_Penguins_Stone_C", "N": "T_Penguins_Stone_N", "M": "T_Penguins_Stone_M"})
    S.instance("Iron", m, vectors={"Tone": (.035, .037, .036, 1.0)}, textures={"C": "T_Penguins_Stone_C", "N": "T_Penguins_Stone_N", "M": "T_Penguins_Stone_M"})


def leaf():
    """The leaf on the surface: its colour is in its vertices."""
    g = S.graph("Leaf", two_sided=True, used_with_nanite=False)
    c = g.custom("leaf", "return VC.rgb;", {"VC": g.vertex_colour()}, 3)
    W.wet(g, BASE_COLOR=c)
    g.to(g.node("Constant", r=0.6), "", "ROUGHNESS")
    g.moved(None, 0)
    g.done()


def panel():
    """The glass's own light on the finished picture, before the bloom (penguins_panel.hlsl): the level's post volume carries it. It reads each pixel at
    its own place: the bend is in the geometry (lens())."""
    n = _n()
    g = _plain_graph("Panel", material_domain=unreal.MaterialDomain.MD_POST_PROCESS, blendable_location=unreal.BlendableLocation.BL_SCENE_COLOR_BEFORE_BLOOM)
    seen = g.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    sp = g.node("ScreenPosition")
    c = g.custom("panel", S.code("penguins_panel", **_lens_numbers(n)), {"UV": (sp, "ViewportUV"), "Scene": (seen, "Color"), "Cam": g.once("CameraPositionWS"),
                                                                        "Fwd": g.raw("Fwd", "return ResolvedView.ViewForward;", 3), "Fade": g.node("Constant", r=1.0)}, 3)
    g.outputs(c, EMISSIVE_COLOR="")
    return g.done()


def grid_material():
    """The test board: unlit, a black and white check of 5 cm squares with a thin red line every 25 cm, bent like everything else."""
    g = S.graph("Grid", shading_model=unreal.MaterialShadingModel.MSM_UNLIT, used_with_nanite=False, used_with_instanced_static_meshes=False)
    c = g.custom("grid", "float2 q = UV * float2(60.0, 36.0); float2 k = floor(q); float v = fmod(k.x + k.y, 2.0) < 0.5 ? 0.9 : 0.04;"
                 " float2 f = abs(frac(q / 5.0) - 0.5); return (min(f.x, f.y) > 0.49 ? float3(0.9, 0.05, 0.03) : float3(v, v, v)) * 0.35;",
                 {"UV": g.node("TextureCoordinate")}, 3)
    g.to(c, "", "EMISSIVE_COLOR")
    g.done()


def grid(screen="north-screen", out=1.5):
    """The test board in the open level: 3 m by 1.8 m, facing that TV, its middle on the TV's middle and `out` m beyond the glass's front."""
    n = _n()
    tv = n["tvs"][0 if screen.startswith("south") else 1]
    at = S.row((tv[0], tv[1], -(n["window"]["rim_deep"] + n["window"]["depth"] + out)))
    st = aq_scene.Stage(S)
    st.mesh("test grid", "SM_Penguins_Grid", "M_Penguins_Grid", loc=tuple(at[:3]), r=(0.0, 0.0, 0.0))
    log("penguins: test grid before", screen, "at", at[:3])


# ---------------------------------------------------------------- the level

SET = {"SM_Penguins_Floor": "MI_Penguins_Floor", "SM_Penguins_Grille": "MI_Penguins_Iron", "SM_Penguins_Inlet": "MI_Penguins_Iron", "SM_Penguins_Leaf": "M_Penguins_Leaf"}


def dress(st, screen):
    """Both windows, the pool and its water: live, they are one level, and each TV's camera looks through its own window."""
    W.dress(st)
    A.dress(st)
    # the set never moves: its bend (the panel's) is the same every frame, so it draws no movement (the velocity pass: the bend twice a point) and its
    # shadow's pages are kept (28 Dec, live on the P4000: the set in the velocity pass was most of what the bend still cost)
    fixed = dict(aq_scene.LIT, world_position_offset_writes_velocity=False, shadow_cache_invalidation_behavior=unreal.ShadowCacheInvalidationBehavior.RIGID)
    for mesh, at in _n()["placed"].items():
        rows = [S.row(p[:3], *p[3:]) for p in at]                                   # a place, and for a rock its size and turn
        if mesh.startswith("SM_Penguins_Rock_"):
            st.instanced(mesh.lower(), mesh, rows, material="MI_Penguins_Stone", **fixed)
        else:
            st.instanced(mesh.lower(), mesh, rows, material=SET[mesh], **fixed)
    pp = next(a for a in st.acts.get_all_level_actors() if isinstance(a, unreal.PostProcessVolume))          # the water's (aq_level.post)
    s = pp.get_editor_property("settings")
    s.set_editor_property("weighted_blendables", unreal.WeightedBlendables(array=[unreal.WeightedBlendable(weight=1.0, object=unreal.load_asset(S.path(S.called("Panel"))))]))
    pp.set_editor_property("settings", s)


_bring, materials, level, _still, live, leave = S.steps(dress, {**W.materials, **A.materials, "bird": bird, "set": set_, "leaf": leaf, "panel": panel, "grid": grid_material})


def bring(only=()):
    """The scene's own bring; the lens's table then made whole floats again (an import gives it half floats: 0.5 mm, a pixel, out)."""
    _bring(only)
    if unreal.EditorAssetLibrary.does_asset_exist(S.path("T_Penguins_Lens")):
        lens_map()


def still(out_dir, width=1280, height=720, cvars=None, exr=False, **more):
    """One picture; the sea's wind as the scene's water has it (live, the breeze says it). exr: a scene-linear EXR with no tone curve beside the PNG, for
    the HDR headroom (docs/AQUARIUM_PLATFORM.md, "Light and tone"; as aq_tank_shell.still makes it). aq_scene.still has no such switch, so the job's
    configuration is given the EXR output as aq_scene sets the job up (its first setp is on the job)."""
    if not exr:
        return _still(out_dir, width, height, cvars={**W.cvars, **(cvars or {})}, **more)
    plain = aq_scene.setp

    def setp(obj, **kw):
        plain(obj, **kw)
        if isinstance(obj, unreal.MoviePipelineExecutorJob):
            cfg = obj.get_configuration()
            plain(cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_EXR), compression=unreal.EXRCompressionFormat.ZIP, multilayer=False)
            cfg.find_or_add_setting_by_class(unreal.MoviePipelineColorSetting).set_editor_property("disable_tone_curve", True)
    aq_scene.setp = setp
    try:
        _still(out_dir, width, height, cvars={**W.cvars, **(cvars or {})}, **more)
    finally:
        aq_scene.setp = plain
