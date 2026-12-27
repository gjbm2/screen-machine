"""The penguins' pool in Unreal: London Zoo's pool seen through its underwater viewing bubble, one in the rock before each TV, and its Humboldt penguins
(aquarium/handover/penguins.md).

    bring(only)  materials(only)  level(screen, animals)  still(out, w, h, ...)  live()  leave()       aq_scene.Scene's own

On the shared parts: the water, its surface, sun, shafts and specks are aq_open_water's from the `water` block of aquarium/scene/penguins.json; the air the birds
drag under is aq_bubbles'; the post is aq_level.post's (put in by the water's dress), with no Film* value of this scene's own. This scene's own: the bird (its one
soft skin moved by penguins_move.hlsl, coloured by penguins_skin.hlsl, its coat of air by bubbles_coat.hlsl), the pool's floor and rocks (penguins_set.hlsl), and
the window itself (penguins_bubble.hlsl): a post-process pass that draws, from the engine's close wide camera, what somebody standing in front of the TV sees: the
rock wall, the ochre lip, the acrylic's flange, and the pool through the hemisphere, bent where the light leaves the glass.

What it reads in <workspace>/assets/penguins/ is written by aquarium/tools/penguins_spec.py (penguins.json: the meshes, the maps, and in `numbers`: where every piece
of the set stands, the bird's movement numbers, the band colours), by penguins_bird.py and penguins_window.py (the meshes and maps).

The bend is drawn on the finished picture, so the shared water, specks and bubbles are bent with everything else (27 Dec)."""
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
ROOM = 1.1                       # the room's lamp (penguins_look.Porthole.picture's `room` is 0.8). Rounds 1-4 needed 4.5 because penguins_room.hlsl read its normal map
                                 # raw, which put the lamp's term at a flat 0.18 of what it is; unpacked, it is 0.90 on average, so 4.5 / 5 = 0.9 keeps round 4's wall, and
                                 # a little more goes toward the owner's picture of London's window: warm brown rock, 40,22,16 sRGB at the top to 78,61,58 low down (engine.md, run 6)
RIM_GLOW = 1.3                   # the rim carries the pool's light all over (penguins_room.hlsl, Room.w): the picture's rim is pale aqua, 115,170,160, nearly the water's
GLOW = 1.45                      # the glass throws more sideways than it shows straight on (penguins_look.GLOW)
STONE = 0.40                     # the rocks' map is 0.30, 0.25, 0.18 linear; wet rock is 0.06 to 0.12 (docs/AQUARIUM_PLATFORM.md, "Light and tone"): engine.md, round 2


def _n():
    return S.spec["numbers"]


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


def bubble():
    """The window, on the finished picture before the bloom (penguins_bubble.hlsl): the level's post volume carries it."""
    w, st, n = S.file["window"], S.file["set"], _n()
    from_tv = n["tvs"]
    g = S.graph("Bubble", material_domain=unreal.MaterialDomain.MD_POST_PROCESS, blendable_location=unreal.BlendableLocation.BL_SCENE_COLOR_BEFORE_BLOOM)
    seen = g.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    depth = g.node("SceneTexture", scene_texture_id=unreal.SceneTextureId.PPI_SCENE_DEPTH)
    sp = g.node("ScreenPosition")
    cm = lambda v: 100.0 * v                                                         # noqa: E731
    tv = lambda k: g.vector("Tv%d" % k, tuple(cm(v) for v in from_tv[k]))           # noqa: E731
    c = g.custom("bubble", S.code("penguins_bubble"), {"UV": (sp, "ViewportUV"), "Cam": g.once("CameraPositionWS"), "Scene": (seen, "Color"), "Depth": (depth, "Color"),
                                                       "C": g.texture("C", "T_Penguins_Stone_C"),
                                                       "Geo": g.vector("Geo", (cm(w["stand"]), cm(n["away"]), cm(w["glass"] / 2), 1.0 / 1.333)),
                                                       "Ring": g.vector("Ring", (cm(w["glass"] / 2 + w["flange"]), cm(n["outer"]), cm(S.file["eye"]["drop"]), 0.0)),
                                                       "Base": g.vector("Base", (cm(w["rim_deep"]), cm(w["middle"]), cm(w["middle"] + st["level"]), cm(w["middle"] - st["floor"] - 0.5 * st["trough"]))),
                                                       "Tv0": tv(0), "Tv1": tv(1), "Room": g.vector("Room", (ROOM, GLOW, 0.0, 0.0))}, 3)
    g.outputs(c, EMISSIVE_COLOR="")
    return g.done()


# ---------------------------------------------------------------- the level

SET = {"SM_Penguins_Floor": "MI_Penguins_Floor", "SM_Penguins_Grille": "MI_Penguins_Iron", "SM_Penguins_Inlet": "MI_Penguins_Iron", "SM_Penguins_Leaf": "M_Penguins_Leaf"}


def dress(st, screen):
    """Both windows, the pool and its water: live, they are one level, and each TV's camera looks through its own window."""
    W.dress(st)
    A.dress(st)
    for mesh, at in _n()["placed"].items():
        rows = [S.row(p[:3], *p[3:]) for p in at]                                   # a place, and for a rock its size and turn
        if mesh.startswith("SM_Penguins_Rock_"):
            st.instanced(mesh.lower(), mesh, rows, material="MI_Penguins_Stone", **aq_scene.LIT)
        else:
            st.instanced(mesh.lower(), mesh, rows, material=SET[mesh], **aq_scene.LIT)
    pp = next(a for a in st.acts.get_all_level_actors() if isinstance(a, unreal.PostProcessVolume))          # the water's (aq_level.post)
    s = pp.get_editor_property("settings")
    s.set_editor_property("weighted_blendables", unreal.WeightedBlendables(array=[unreal.WeightedBlendable(weight=1.0, object=unreal.load_asset(S.path(S.called("Bubble"))))]))
    pp.set_editor_property("settings", s)


bring, materials, level, _still, live, leave = S.steps(dress, {**W.materials, **A.materials, "bird": bird, "set": set_, "leaf": leaf, "bubble": bubble})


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
