"""The planted tanks in Unreal: each TV the front glass of its own tank (aquarium/handover/planted.md). Left (south): seven wild discus among roots, leaf
litter and Anubias, under a narrow warm bar, a dark painted back. Right (north): a green planted tank, stems, moss, fern, a carpet and stones, a shoal of
neons and one of cardinals, under a broad white lamp, a lit back.

    bring(only)  materials(only)  level(screen, animals)  still(out, w, h, ...)  live()  leave()       aq_scene.Scene's own

What it reads in <workspace>/assets/planted/ is written by aquarium/tools/planted_export.py (meshes, maps, shapes.json) and planted_engine.py (tank_shell.json,
planted.json, the poses). animals: "none", "hand" (the shapes stage's seven discus), or a moment of the world "a", "b" (planted_engine.py moments), or "moment".

The set never moves, so it is not squashed by its material: the instance itself is 1 / K as deep as it is wide, as the cichlid's stones are. Its materials are
one graph (planted_set.hlsl) with the kind of thing as a number, in five instances. The falling leaf is an animal of the world, placed by the plug-in: its own
material takes the squash. Light and tone: the shell's lamps and fill, the shared post (aq_level.post, through aq_scene); nothing of its own."""
import unreal
import aq_scene
import aq_scene_fish
import aq_tank_shell
from aq_lib import eal, log, save

WHOLE = 0xFFFFFFFF          # Nanite's word for: the entire mesh stays

S = aq_scene.Scene("Planted", tank=True, cvars=aq_tank_shell.WATER_MOVES)
K = S.tank["k"]
SET = {"Wood": 0, "Leaf": 1, "Sand": 2, "Plant": 3, "Stone": 4}          # planted_set.hlsl's Kind
MAPS = {"Wood": "Wood", "Leaf": "Leaf", "Sand": "Sand", "Plant": "Leaf", "Stone": "Sand"}     # whose tiles each takes (a stone its grain from the sand's)
THIN = ("Leaf", "Plant")                                                  # seen from both sides, light through them
# which TV's tank each set mesh stands in (planted_export.py's names)
TV = {"south-screen": ("SM_Planted_Wood", "SM_Planted_Leaves", "SM_Planted_Twigs", "SM_Planted_Sand", "SM_Planted_DiscusAnubias"),
      "north-screen": ("SM_Planted_GreenBed", "SM_Planted_GreenCarpet", "SM_Planted_GreenStones", "SM_Planted_GreenWood", "SM_Planted_GreenMoss",
                       "SM_Planted_GreenBushes", "SM_Planted_GreenStems", "SM_Planted_GreenFern")}


# ---------------------------------------------------------------- materials

def _set_graph(g, kind, tile="Wood"):
    vc = g.vertex_colour()
    c = g.custom("planted set", "float Kind = KindV.x;\n" + S.code("planted_set"),
                 {"KindV": g.vector("Kind", (kind, 0, 0, 0)), "UV": g.node("TextureCoordinate"), "Id": g.node("TextureCoordinate", coordinate_index=1), "VC": vc,
                  "BaseTex": g.texture("BaseTex", "T_Planted_%s_BC" % tile), "NormalTex": g.texture("NormalTex", "T_Planted_%s_N" % tile, "NORMAL"),
                  "OrmTex": g.texture("OrmTex", "T_Planted_%s_ORM" % tile, "LINEAR_COLOR")}, 3,
                 [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Sss", 3)])
    return c


def set_():
    """Two parents: solid (wood, sand, stone) and thin (leaves, plants: two sided, light through). An instance each kind."""
    made = {}
    for thin in (False, True):
        name = "SetThin" if thin else "Set"
        props = dict(shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, two_sided=True) if thin else {}
        g = S.graph(name, **props)
        c = _set_graph(g, 0.0)
        g.outputs(c, BASE_COLOR="return", NORMAL="Nrm", ROUGHNESS="Rough", SPECULAR="Spec", AMBIENT_OCCLUSION="Ao", **({"SUBSURFACE_COLOR": "Sss"} if thin else {}))
        made[thin] = g.done()
    for kind, k in SET.items():
        t = MAPS[kind]
        S.instance("Set_" + kind, made[kind in THIN], vectors={"Kind": (float(k), 0, 0, 0)},
                   textures={"BaseTex": "T_Planted_%s_BC" % t, "NormalTex": "T_Planted_%s_N" % t, "OrmTex": "T_Planted_%s_ORM" % t})


def falling():
    """The leaf that falls: a litter leaf (Kind 1) that the plug-in places; its material squashes it as the tank draws it."""
    g = S.graph("FallingLeaf", shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
    c = _set_graph(g, 1.0, "Leaf")
    g.outputs(c, BASE_COLOR="return", NORMAL="Nrm", ROUGHNESS="Rough", SPECULAR="Spec", AMBIENT_OCCLUSION="Ao", SUBSURFACE_COLOR="Sss")
    g.moved(None, 0.0)
    g.done()


def discus_move(g):
    """Its long back and belly fins, laid back or raised (x[3]) and pressed (x[4]): planted_discus_move.hlsl."""
    n = _first("Discus")
    return {"code": "planted_discus_move", "inputs": {"Raised": g.extra(3), "Press": g.extra(4), "Back": g.vector("Back", n["Back"]), "Belly": g.vector("Belly", n["Belly"])}}


def discus_skin(g):
    """Its upright bars, darker as it is uneasy (x[2]): planted_discus_skin.hlsl."""
    n = _first("Discus")
    return {"code": "planted_discus_skin", "inputs": {"Bars": g.vertex(g.extra(2)), "Flat": g.vertex(g.node("LocalPosition")),
                                                      **{q: g.vector(q, n[q]) for q in ("Lines0", "Lines1", "Much0", "Much1")}}}


def tetra_skin(g):
    """The stripe's platelets mirror the lit surface above: planted_tetra_skin.hlsl."""
    return {"code": "planted_tetra_skin", "inputs": {"Stripe": g.vector("Stripe", _first("Cardinal")["Stripe"])}}


def _first(mesh):
    return S.spec["numbers"]["fish"][mesh]["vectors"]


def _wpo(name):
    """How far a kind's own movement takes a point, cm: its row in the scene file (the plug-in checks the material against it, live())."""
    return float(next(r["wpo_cm"] for r in S.species() if r["name"] == name))


def fish():
    aq_scene_fish.fish(S, "DiscusFish", own_move=discus_move, own_skin=discus_skin, cm=_wpo("discus"), clear=True)     # the discus's fins are clear at their edges
    aq_scene_fish.fish(S, "TetraFish", own_skin=tetra_skin, cm=max(_wpo("cardinal"), _wpo("neon")))
    instances()


def instances():
    aq_scene_fish.instances(S)


# ---------------------------------------------------------------- the level

def dress(st, screen):
    S.shells(st)
    aq_tank_shell.post(st)            # the tanks' own exposure (aq_tank_shell.EXPOSURE), not open water's -0.75: lit by lamps (tank-shell.md, "For the views")
    for tv, names in TV.items():
        at = S.row((0.0, 0.0, 0.0), tv=tv)[:6] + [1.0 / K, 1.0, 1.0]
        for name in names:
            mat = S.spec["meshes"][name]["material"]
            st.instanced(name[len("SM_Planted_"):].lower() + " " + tv.split("-")[0], name, [at], sizes=3, material="MI_Planted_" + mat, **aq_scene.LIT)


_bring, materials, level, still, live, leave = S.steps(dress, {"set": set_, "falling": falling, "fish": fish, "instances": instances})


def bring(only=()):
    """And every Nanite mesh wholly in the graphics card's memory from the moment it is there (the cichlid's lesson, 24 Dec: otherwise chopped stones and
    wood in the first seconds of a still)."""
    _bring(only)
    edit = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for name in S.spec["meshes"]:
        if not eal.does_asset_exist(S.path(name)):
            continue
        sm = eal.load_asset(S.path(name))
        n = edit.get_nanite_settings(sm)
        if n.get_editor_property("enabled") and n.get_editor_property("target_minimum_residency_in_kb") != WHOLE:
            n.set_editor_property("target_minimum_residency_in_kb", WHOLE)
            edit.set_nanite_settings(sm, n, True)
            save(sm)
            log("planted: never streams:", name)
