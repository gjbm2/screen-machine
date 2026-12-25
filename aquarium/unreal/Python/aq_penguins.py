"""The penguins' pool in Unreal: London Zoo's pool behind two round windows, one in the face of each TV, and its Humboldt penguins (aquarium/handover/penguins.md).

    bring(only)  materials(only)  level(screen, animals)  still(out, w, h, ...)  live()  leave()       aq_scene.Scene's own

On the shared parts: the water, its surface, sun, shafts and specks are aq_open_water's from the `water` block of aquarium/scene/penguins.json; the air the birds
drag under is aq_bubbles'; the post is aq_level.post's (put in by the water's dress), with no Film* value of this scene's own. This scene's own: the bird (its one
soft skin moved by penguins_move.hlsl, coloured by penguins_skin.hlsl, its coat of air by bubbles_coat.hlsl), the pool's floor and rocks (penguins_set.hlsl), and
the rock wall and worn rim in the room's air before each window (penguins_room.hlsl).

What it reads in <workspace>/assets/penguins/ is written by aquarium/tools/penguins_spec.py (penguins.json: the meshes, the maps, and in `numbers`: where every piece
of the set stands, the bird's movement numbers, the band colours), by penguins_bird.py and penguins_window.py (the meshes and maps).

Not in this version: the dome's bend. The processor's films draw the pool through a glass dome 0.66 of a hemisphere; here the glass is flat, because the shared water,
specks and bubbles cannot be bent with it yet (aquarium/handover/wip/penguins/together.md)."""
import unreal
import aq_bubbles
import aq_open_water
import aq_scene
from aq_lib import log

S = aq_scene.Scene("Penguins")
W = aq_open_water.Water(S)
A = aq_bubbles.Air(S, water=W)
LOOKS = {"Bird_A": "A", "Bird_B": "B", "Bird_C": "C", "Bird_Young": "Young"}          # the spec's looks: a skin each
SHINE = (0.10, 0.42, 0.40)       # the pool's light through the middle of the glass, linear: what the wall and rim are lit by (penguins_look: `shine`, the film's 0:47.5)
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
    move = g.custom("bird move", S.code("penguins_move", **n["move"]),
                    {"LP": lp, "Nw": nw, "Part": g.node("TextureCoordinate", coordinate_index=1), "More": g.node("TextureCoordinate", coordinate_index=2), "VC": g.vertex_colour(),
                     "Ex": ex, "Ey": ey, "Ez": ez, "Bend": r["Bend"], "K": r["K"], "WL": four("wing left", *x[0:4]), "WR": four("wing right", *x[5:9]),
                     "T7": g.custom("twist out", "return float2(A, B);", {"A": x[4], "B": x[9]}, 2), "Legs": four("legs", *x[10:14])}, 3, [("Nrm", 3)])
    g.moved(move, float(n["wpo_cm"]), "return")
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


def room():
    """The wall and the rim, in the room's air before the glass: unlit, as the processor's window lights them."""
    w = S.file["window"]
    g = S.graph("Room", shading_model=unreal.MaterialShadingModel.MSM_UNLIT, used_with_nanite=False)
    tall = 1.65 * 9 / 16
    cy = tall / 2 - w["ring_top"] - w["ring"] / 2                                       # the opening's middle below the TV's (penguins_window.centre)
    c = g.custom("room", S.code("penguins_room"), {"UV": g.node("TextureCoordinate"), "VC": g.vertex_colour(), "LP": g.node("LocalPosition"), "Nw": g.node("VertexNormalWS"),
                                                   "C": g.texture("C", "T_Penguins_WallLeft_C"), "N": g.texture("N", "T_Penguins_WallLeft_N", "NORMAL"),
                                                   "Shine": g.vector("Shine", (*SHINE, 1.0)), "Room": g.vector("Room", (ROOM, GLOW, 0.0, 0.0)),
                                                   "Glass": g.vector("Glass", (100.0 * w["rim_deep"], 0.0, 100.0 * (cy - .10), 0.0))}, 3)
    g.to(c, "", "EMISSIVE_COLOR")
    m = g.done()
    for name, maps, rim in (("Wall_Left", "WallLeft", 0.0), ("Wall_Right", "WallRight", 0.0), ("Rim", "Rim", 1.0)):
        S.instance(name, m, vectors={"Room": (ROOM, GLOW, rim, RIM_GLOW * rim)}, textures={"C": "T_Penguins_%s_C" % maps, "N": "T_Penguins_%s_N" % maps})


# ---------------------------------------------------------------- the level

SET = {"SM_Penguins_Floor": "MI_Penguins_Floor", "SM_Penguins_Grille": "MI_Penguins_Iron", "SM_Penguins_Inlet": "MI_Penguins_Iron", "SM_Penguins_Leaf": "M_Penguins_Leaf"}
ROOMS = {"SM_Penguins_Wall_Left": "MI_Penguins_Wall_Left", "SM_Penguins_Wall_Right": "MI_Penguins_Wall_Right", "SM_Penguins_Rim": "MI_Penguins_Rim"}


def dress(st, screen):
    """Both windows, the pool and its water: live, they are one level, and each TV's camera looks through its own window."""
    W.dress(st)
    A.dress(st)
    for mesh, at in _n()["placed"].items():
        rows = [S.row(p) for p in at]
        if mesh in ROOMS:
            st.instanced(mesh.lower(), mesh, rows, material=ROOMS[mesh])
        elif mesh.startswith("SM_Penguins_Rock_"):
            st.instanced(mesh.lower(), mesh, rows, material="MI_Penguins_Stone", **aq_scene.LIT)
        else:
            st.instanced(mesh.lower(), mesh, rows, material=SET[mesh], **aq_scene.LIT)


bring, materials, level, _still, live, leave = S.steps(dress, {**W.materials, **A.materials, "bird": bird, "set": set_, "leaf": leaf, "room": room})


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
