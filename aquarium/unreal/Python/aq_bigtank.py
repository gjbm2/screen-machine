"""The big tank in Unreal: its own materials (M_BigTank...), its own water and lamps, its own level /Game/Aquarium/BigTank, its animals, and a still.

Nothing here runs unless it is called, and nothing here touches the reef: not its level, its materials, its LOOK or MPC_Aquarium. Everything it needs is
in <workspace>/assets/big-tank/: bigtank.json (aquarium/tools/bigtank_export.py: the set and the manta), bigtank_sharks.json (bigtank_export_shark.py),
bigtank_turtle.json (bigtank_export_turtle.py). From WSL, with the session up: aquarium/tools/bigtank_still.py.

  bring(only)          import the meshes and textures that have changed: manta (the set with it) sandtiger blacktip turtle
  materials(only)      manta sand rock water surface lamp sandtiger blacktip turtle show
                       (M_BigTankManta ... L_BigTankLamp, M_BigTankSandtiger, M_BigTankBlacktip, M_BigTankTurtle, M_BigTankShow)
  level(screen, pose)  the level, with the camera of that TV and the animals of that pose; pose "none": no animals, as the service opens it
  live(need)           what the plug-in needs to run it live: each animal's mesh wears its own material, and the level is saved with no animals in it
  still(out, w, h)     Movie Render Queue, one picture; writes done.txt like aq_render
  leave()              back to the level that was open before, and the textures out of memory
"""
import json
import math
import os

import unreal
import aq_import
import aq_level
import aq_lib
from aq_lib import PROJECT, ROOT, WORK, Graph, eal, log, save, setp, tools
from aq_quality import QUALITY

LEVEL = ROOT + "/BigTank"
OWN = ROOT + "/BigTank"     # the folder beside the level: every mesh, texture, material and sequence of the big tank
MESH, TEX, MAT, SEQ = OWN + "/", OWN, OWN, "Seq_BigTank"
aq_lib.MAT = aq_level.MAT = aq_import.TEX = OWN      # where the shared helpers put things; every session command loads them afresh first
SM = unreal.MaterialShadingModel
LAMPS = 3.6                 # a white card under a spot, near the glass, in the picture's light (the spots: bigtank_lamp.hlsl). First still (24 Dec) at 2.3: the belly was 1.25 times the film's
AROUND = 0.20               # the light from all round, against that. At 0.55 every underside was lit and nothing had a shade side (owner, 24 Dec: "weirdly flat")
BEAMS = 0.4                 # the lamps' light scattered by the water. 0.6 (24 Dec) gave no shafts and veiled what is near the glass. At 1.0 it added more than the water's own light: the water read 2 to 2.5 times the film's

les = lambda: unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)      # noqa: E731


def spec():
    with open(os.path.join(WORK, "..", "assets", "big-tank", "bigtank.json")) as f:
        return json.load(f)


def other(name):
    """One of the other animals' own spec files, or None before its export has run."""
    p = os.path.join(WORK, "..", "assets", "big-tank", name)
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def sharks():
    return other("bigtank_sharks.json")


def turtle_spec():
    return other("bigtank_turtle.json")


def jack_spec():
    """The trevally's (aquarium/tools/bigtank_export_jack.py): laid out as the sharks', one kind, `jack`, with its other looks."""
    return other("bigtank_jack.json")


def with_numbers(sp, more):
    """The spec with another animal's shader numbers beside the tank's own, for code()."""
    return {**sp, "numbers": {**sp["numbers"], **more["numbers"]}}


def kept(label, name, sets):
    """After an import: whole-precision coordinates, and what the mesh kept. `sets`: how many coordinate sets its shader reads."""
    ed = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    sm = eal.load_asset(MESH + name) if eal.does_asset_exist(MESH + name) else None
    if sm is None:
        log("FAILED big tank:", label, "has no mesh", MESH + name)
        return False
    how = ed.get_lod_build_settings(sm, 0)
    if not how.get_editor_property("use_full_precision_u_vs"):               # 16-bit coordinates are two texels coarse on a 4096 sheet
        setp(how, use_full_precision_u_vs=True)
        ed.set_lod_build_settings(sm, 0, how)
        save(sm)
    have, colours = ed.get_num_uv_channels(sm, 0), unreal.EditorStaticMeshLibrary.has_vertex_colors(sm)
    log("big tank:", label, "has", sm.get_num_triangles(0), "triangles,", sm.get_num_nanite_triangles(), "in Nanite,", have, "coordinate sets, vertex colours", colours)
    if have < sets or not colours:
        # the move shader reads them: without them nothing moves. The colour's alpha cannot be read from here: `--pose <one> --show` pictures it
        log("FAILED big tank:", label, "needs", sets, "coordinate sets and vertex colours; the importer kept", have, "and", colours)
        return False
    return True


def bring(only=()):
    """only: manta (the set and the shared maps come with it), sandtiger, blacktip, turtle. Nothing named: all. Only what has changed is imported."""
    sp, sk, tu = spec(), sharks(), turtle_spec()
    want = lambda n: not only or n in only                                    # noqa: E731
    if want("manta"):
        aq_import.run({"textures": sp["textures"], "meshes": sp["meshes"]})
        kept("manta", "SM_BigTankManta", 2)
        for kind, look in sp.get("looks", {}).items():
            kept(kind + " manta", look["mesh"], 2)
    for kind, k in (sk["kinds"] if sk else {}).items():
        if want(kind):
            aq_import.run({"textures": {n: t for n, t in sk["textures"].items() if n.startswith("T_BigTank" + k["name"])},
                           "meshes": {k["mesh"]: sk["meshes"][k["mesh"]]}})
            kept(kind, k["mesh"], 2)
    if tu and want("turtle"):
        aq_import.run({"textures": tu["textures"], "meshes": tu["meshes"]})
        kept("turtle", tu["mesh"], 3)                                         # the third set and the colour's alpha say which part a point is in
    jk = jack_spec()
    if jk and want("jack"):
        aq_import.run({"textures": jk["textures"], "meshes": jk["meshes"]})
        for name in jk["meshes"]:
            kept("jack", name, 2)
    for n, have in (("sandtiger", sk), ("blacktip", sk), ("turtle", tu), ("jack", jk)):
        if n in only and not have:
            log("FAILED big tank: no spec file for", n)
    log("big tank: brought", ", ".join(only) if only else "all")


# ---------------------------------------------------------------- materials

def text(v):
    return ", ".join("%.8g" % x for x in v) if isinstance(v, (tuple, list)) else "%.8g" % v


def code(sp, *names):
    out = []
    for n in names:
        with open(os.path.join(PROJECT, "Shaders", n + ".hlsl"), encoding="utf-8") as f:
            out.append(f.read())
    s = "\n".join(out).replace("@BT_WAVES@", "\n".join("\t\tWAVE(%.6g, %.6g, %.6g, %.6g, %.6g)" % tuple(w) for w in sp["waves"]))
    for k, v in sp["numbers"].items():
        s = s.replace("@%s@" % k, text(v))
    if "@" in s:
        raise ValueError("unfilled token: " + s[s.index("@"):][:40])
    return s


class Tank(Graph):
    """A graph with what the big tank's shaders share; it reads no parameter collection."""

    def place(self):
        return {"WP": self.once("WorldPosition"), "Cam": self.once("CameraPositionWS"),
                "Fwd": self.raw("Fwd", "return ResolvedView.ViewForward;", 3), "Near": self.raw("Near", "return ResolvedView.NearPlane;", 1)}

    def raw(self, name, body, width):
        if name not in self.shared:
            self.shared[name] = self.custom(name, body, {}, width)
        return self.shared[name]

    def own(self, i, default=0.0):
        return self.once("PerInstanceCustomData", data_index=i, const_default_value=default)

    def pair(self, i, default=0.0):
        """Float i this frame, float i + 1 in the pass that works out where things were last frame."""
        s = self.node("PreviousFrameSwitch")
        self.wire(self.own(i, default), "", s, "Current Frame")
        self.wire(self.own(i + 1, default), "", s, "Previous Frame")
        return s

    def axis(self, x, y, z):
        """This instance's own axis in the world, as long as its scale."""
        t = self.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                      transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        self.wire(self.node("Constant3Vector", constant=unreal.LinearColor(x, y, z, 0)), "", t, "")
        return t


def manta(sp):
    """Instance floats, as the plug-in lays them out: 0-1 phase, 2-3 amp (1 = `full` times the stroke), 4-5 bend (the left wing's more than the right's),
    8-9 held (the record's pamp), 12-13 and 14-15 the towed tail's curve to its right and upwards (the record's k)."""
    g = Tank("M_BigTankManta", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, tangent_space_normal=False,
             used_with_instanced_static_meshes=True, used_with_nanite=True)
    amp = g.custom("amp", "return A * Full;", {"A": g.pair(2, 1 / sp["full"]), "Full": g.scalar("Full", sp["full"])}, 1)
    move = g.custom("manta stroke", code(sp, "bigtank_manta_move"),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Line": g.node("TextureCoordinate", coordinate_index=1),
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1), "Phase": g.pair(0), "Amp": amp,
                     "Bend": g.pair(4), "Held": g.pair(8), "TailX": g.pair(12), "TailY": g.pair(14)}, 3, [("V0", 3), ("V1", 3), ("V2", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    span = g.custom("span", "return length(E);", {"E": g.axis(0, 1, 0)}, 1)      # the instance's scale: the mesh is 1 m of span
    skin = g.custom("manta skin", code(sp, "bigtank", "bigtank_manta_skin"),
                    {**g.place(), "UV": g.node("TextureCoordinate", coordinate_index=0), "VC": g.vertex_colour(),
                     "ColourTex": g.texture("ColourTex", TEX + "/T_BigTankMantaColour"), "NormalTex": g.texture("NormalTex", TEX + "/T_BigTankMantaNormal", "NORMAL"),
                     "SurfTex": g.texture("SurfTex", TEX + "/T_BigTankMantaSurf", "LINEAR_COLOR"), "GrainTex": g.texture("GrainTex", TEX + "/T_BigTankGrain", "NORMAL"),
                     **{v: g.vertex(move, v) for v in ("V0", "V1", "V2")}, "Span": g.vertex(span), "Skin": g.vector("Skin", (1.0, 0.35, 0.35, 1.0))}, 3,
                    [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Sss", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"), ("Sss", "SUBSURFACE_COLOR")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=float(sp["wpo_cm"]))        # this material's own: the reef's fish keep theirs
    return g.done()


def shark(sp, sk, kind):
    """Instance floats: 0-1 phase, 2-3 amp, 4-5 bend (1 = sk["bend"] rad from snout to tail tip, to the right). aquarium/handover/big-tank-sharks.md."""
    k, both = sk["kinds"][kind], with_numbers(sp, sk)
    g = Tank(k["material"], shading_model=SM.MSM_DEFAULT_LIT, tangent_space_normal=False, used_with_instanced_static_meshes=True, used_with_nanite=True)
    part = g.node("TextureCoordinate", coordinate_index=1)
    move = g.custom("shark stroke", code(both, "bigtank_shark_move"),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Kind": part,
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1),
                     "Phase": g.pair(0), "Amp": g.pair(2, 1.0), "Bend": g.pair(4), "Wave": g.scalar("Wave", k["wave"])}, 3, [("V0", 3), ("V1", 3), ("V2", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    t = TEX + "/T_BigTank" + k["name"]
    skin = g.custom("shark skin", code(both, "bigtank", "bigtank_shark_skin"),
                    {**g.place(), "UV": g.node("TextureCoordinate", coordinate_index=0), "Kind": g.node("TextureCoordinate", coordinate_index=1), "VC": g.vertex_colour(),
                     "ColourTex": g.texture("ColourTex", t + "Colour"), "NormalTex": g.texture("NormalTex", t + "Normal", "NORMAL"),
                     "SurfTex": g.texture("SurfTex", t + "Surf", "LINEAR_COLOR"), "GrainTex": g.texture("GrainTex", TEX + "/T_BigTankGrain", "NORMAL"),
                     **{v: g.vertex(move, v) for v in ("V0", "V1", "V2")}, "Skin": g.vector("Skin", k.get("skin", (1.0, 0.35, 0.5, 1.0))),
                     # the look worked out in the shader (bigtank_shark_skin.hlsl): a kind that names neither keeps the picture it had
                     "LP": g.vertex(g.node("LocalPosition")), "Detail": g.vector("Detail", k.get("detail", (0.0, 0.0, 0.0, 0.0))),
                     "Wet": g.vector("Wet", k.get("wet", (0.28, 0.5, 0.2, 0.0)))}, 3,
                    [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=float(k["wpo_cm"]))
    return g.done()


def jack(sp, jk):
    """The trevally: the sharks' material and shaders filled in with the trevally's own numbers (its spec file is laid out as theirs), and an
    instance of it for each other look on the same body: the golden trevally, with its own colour sheet, worn by the mesh's variant 1."""
    m = shark(sp, jk, "jack")
    for look in jk["kinds"]["jack"].get("looks", {}).values():
        aq_lib.instance(look["material"], m, textures={k: TEX + "/" + v for k, v in look["textures"].items()}, path=MAT)
    return m


def turtle(sp, tu):
    """Instance floats: 0-1 phase, 2-3 amp, 4-5 bend, 6-7 pect, 8-9 pamp, 12-17 k (the head's look right and up, the rudder), as
    aquarium/handover/big-tank-turtle.md has them. HasK is 1: the plug-in sends k (24 Dec) and the world sends the turtle's own. At 0 the head
    looks straight on and the rudder is guessed from the bend."""
    both = with_numbers(sp, tu)
    g = Tank(tu["material"], shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, tangent_space_normal=False,
             used_with_instanced_static_meshes=True, used_with_nanite=True)
    k = g.custom("k", "return float3(A, B, C);", {"A": g.pair(12), "B": g.pair(14), "C": g.pair(16)}, 3)
    move = g.custom("turtle stroke", code(both, "bigtank_turtle_move"),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Par": g.node("TextureCoordinate", coordinate_index=1),
                     "Par2": g.node("TextureCoordinate", coordinate_index=2), "Kind": (g.once("VertexColor"), "A"),
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1), "Phase": g.pair(0), "Amp": g.pair(2), "Bend": g.pair(4),
                     "Pect": g.pair(6, 0.5), "PAmp": g.pair(8), "K": k, "HasK": g.scalar("HasK", 1.0)}, 3, [("V0", 3), ("V1", 3), ("V2", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    t = TEX + "/T_BigTankTurtle"
    skin = g.custom("turtle skin", code(both, "bigtank", "bigtank_turtle_skin"),
                    {**g.place(), "UV": g.node("TextureCoordinate", coordinate_index=0), "VC": g.vertex_colour(),
                     "ColourTex": g.texture("ColourTex", t + "Colour"), "NormalTex": g.texture("NormalTex", t + "Normal", "NORMAL"),
                     "SurfTex": g.texture("SurfTex", t + "Surf", "LINEAR_COLOR"), "GrainTex": g.texture("GrainTex", TEX + "/T_BigTankGrain", "NORMAL"),
                     **{v: g.vertex(move, v) for v in ("V0", "V1", "V2")}, "Skin": g.vector("Skin", (1.0, 0.15, 0.35, 1.0)),
                     "Wet": g.vector("Wet", tu.get("wet", (0.10, 0.40, 0.14, 0.0)))}, 3,
                    [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Sss", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"), ("Sss", "SUBSURFACE_COLOR")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=float(tu["wpo_cm"]) * float(tu["metres"]))
    return g.done()


def show(sp):
    """What a mesh kept through the import, as colours, for one still (`level(..., show=True)`): red the vertex colour's alpha (the turtle's parts:
    shell 0, front flipper 1/7, hind 2/7, head 3/7 and 4/7, lids, claws, eyes up to 1), green the second coordinate set's x (its fraction), blue the
    third set's y (1 or -1, as 1 or 0). One flat red, or one flat blue, over the whole turtle: the importer dropped it and its flippers cannot move."""
    g = Tank("M_BigTankShow", shading_model=SM.MSM_UNLIT, two_sided=True, used_with_instanced_static_meshes=True, used_with_nanite=True)
    c = g.custom("show", "return float3(A, frac(abs(P.x)), P2.y * 0.5 + 0.5);",
                 {"A": (g.once("VertexColor"), "A"), "P": g.node("TextureCoordinate", coordinate_index=1), "P2": g.node("TextureCoordinate", coordinate_index=2)}, 3)
    g.to(c, "", "EMISSIVE_COLOR")
    return g.done()


def ground(sp, name, tex, tint, face):
    g = Tank(name, shading_model=SM.MSM_DEFAULT_LIT, tangent_space_normal=False, used_with_nanite=True)
    c = g.custom(name, code(sp, "bigtank", "bigtank_ground"),
                 {**g.place(), "ColourTex": g.texture("ColourTex", TEX + "/" + tex), "NormalTex": g.texture("NormalTex", TEX + "/" + tex + "Normal", "NORMAL"),
                  "VC": g.vertex_colour(), "Tint": g.vector("Tint", tint), "Face": g.vector("Face", face)}, 3, [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION")):
        g.to(c, out, prop)
    return g.done()


def water(sp):
    g = Tank("M_BigTankWater", blend_mode=unreal.BlendMode.BLEND_ADDITIVE, material_domain=unreal.MaterialDomain.MD_VOLUME)     # in this order: a new one compiles between the two
    c = g.custom("water", code(sp, "bigtank", "bigtank_water"), g.place(), 3, [("Albedo", 3)])
    g.to(c, "return", "EMISSIVE_COLOR")
    g.to(c, "Albedo", "BASE_COLOR")
    g.to(g.node("Constant", r=sp["numbers"]["BT_LOSS_FOG"]), "", "SUBSURFACE_COLOR")
    return g.done()


def surface(sp):
    """The underside of the surface, and with it the back wall (M_BigTankWall): painted the water's colour, so not seen."""
    g = Tank("M_BigTankWall", shading_model=SM.MSM_UNLIT, two_sided=True)
    g.to(g.custom("wall", code(sp, "bigtank", "bigtank_wall"), g.place(), 3), "", "EMISSIVE_COLOR")
    g.done()
    g = Tank("M_BigTankSurface", shading_model=SM.MSM_UNLIT, two_sided=True)
    g.to(g.custom("surface", code(sp, "bigtank", "bigtank_surface"), {**g.place(), "Time": g.once("Time")}, 3), "", "EMISSIVE_COLOR")
    return g.done()


def lamp(sp):
    g = Tank("L_BigTankLamp", material_domain=unreal.MaterialDomain.MD_LIGHT_FUNCTION)
    g.to(g.custom("lamp", code(sp, "bigtank", "bigtank_lamp"), {"WP": g.once("WorldPosition"), "Time": g.once("Time")}, 3), "", "EMISSIVE_COLOR")
    return g.done()


def materials(only=()):
    """only: any of manta sand rock water surface lamp sandtiger blacktip turtle show. Nothing named: all but `show` (it is asked for by name)."""
    sp, sk, tu = spec(), sharks(), turtle_spec()
    def mantas():
        m = manta(sp)
        for look in sp.get("looks", {}).values():                # the other kinds: the same shader, their own three maps
            aq_lib.instance(look["material"], m, textures={k: TEX + "/" + v for k, v in look["textures"].items()}, path=MAT)

    make = {"manta": mantas, "sand": lambda: ground(sp, "M_BigTankSand", "T_BigTankSand", sp["sand"], (1.0, 0.92, 0.25, 0.12)),
            "rock": lambda: ground(sp, "M_BigTankRock", "T_BigTankRock", sp["rock"], (1.4, 0.88, 0.6, 0.15)),
            "water": lambda: water(sp), "surface": lambda: surface(sp), "lamp": lambda: lamp(sp)}
    for kind in (sk["kinds"] if sk else {}):
        make[kind] = lambda kind=kind: shark(sp, sk, kind)
    if tu:
        make["turtle"] = lambda: turtle(sp, tu)
    jk = jack_spec()
    if jk:
        make["jack"] = lambda: jack(sp, jk)
    built = []
    for n, do in make.items():
        if not only or n in only:
            do()
            built.append(n)
    if "show" in only:
        show(sp)
        built.append("show")
    for n in only:
        if n not in built:
            log("FAILED big tank: no material", n, "(its spec file is missing, or the name is wrong)")
    log("big tank: materials built", ", ".join(built))


# ---------------------------------------------------------------- the level

def posed(sp, pose):
    """A pose's name -> (label, mesh, material, row). The manta's are the spec's `poses`: sweep (belly to the room, across the south TV), belly (with
    the camera `belly`), raised, curled. The others' are <animal>_<pose> of their own spec files: sandtiger_side, sandtiger_turn, blacktip_side,
    blacktip_turn, turtle_beat, turtle_turn, turtle_along (all through the south TV). The manta's other kinds: <kind>_<pose>, oceanic_belly."""
    if pose in sp["poses"]:
        return "tank manta", "SM_BigTankManta", "M_BigTankManta", sp["poses"][pose]
    who, _, name = pose.partition("_")
    if who in sp.get("looks", {}) and name in sp["poses"]:
        return "tank manta " + who, sp["looks"][who]["mesh"], sp["looks"][who]["material"], sp["poses"][name]
    sk, tu = sharks(), turtle_spec()
    if sk and who in sk["kinds"] and name in sk["kinds"][who]["poses"]:
        k = sk["kinds"][who]
        return "tank " + who, k["mesh"], k["material"], k["poses"][name]
    if tu and who == "turtle" and name in tu["poses"]:
        return "tank turtle", tu["mesh"], tu["material"], tu["poses"][name]
    jk = jack_spec()                                             # the trevally: jack_a jack_b jack_c jack_d jack_turn; its other look: golden_<the same>
    k = jk["kinds"]["jack"] if jk else None
    if k and who in ("jack", *k.get("looks", {})) and name in k["poses"]:
        look = k if who == "jack" else k["looks"][who]
        return "tank %s %s" % (who, name), look["mesh"], look["material"], k["poses"][name]
    raise ValueError("no pose %r" % pose)


GRADE = dict(bloom_intensity=0.45)       # film_slope 0.95, film_toe 0.62, contrast 1.08 together (24 Dec) put the whole picture in the toe: night


def grade(st):
    """The tank's own picture, over the shared post volume's: a firmer curve with a real toe (no lift in the darks), a little more bloom for the
    surface. What the plug-in finds in the level is what the TVs get."""
    for pp in st.acts.get_all_level_actors():
        if isinstance(pp, unreal.PostProcessVolume):
            s = pp.get_editor_property("settings")
            for k, v in GRADE.items():
                try:
                    s.set_editor_property("override_" + k, True)
                    s.set_editor_property(k, v)
                except Exception as e:                            # a name this engine does not have: say so, keep the rest
                    log("FAILED big tank grade:", k, e)
            pp.set_editor_property("settings", s)


def level(screen="south-screen", pose="sweep", show=False):
    """pose: see posed(); several joined by + stand in one picture (sweep+sandtiger_turn). show: the animals wear M_BigTankShow (what the import kept).
    pose "none": nobody, which is the level the service opens with -game (the plug-in makes the animals and the views; it takes the first lamp, sky
    light, fog and post volume it finds, and a camera in the level is not in its way: the reef's has one too). Whatever is saved last must be that."""
    sp = spec()
    cast = [] if pose == "none" else [posed(sp, p) for p in pose.split("+")]         # before anything is opened or cleared: a wrong name changes nothing
    enter()
    if eal.does_asset_exist(LEVEL):
        les().load_level(LEVEL)
    else:
        les().new_level(LEVEL)
    now = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()
    if not now.startswith(LEVEL + "."):                          # or all of this would land in, and be saved over, whatever is open: the reef
        raise RuntimeError("the big tank's level did not open; %s is open" % now)
    st = aq_level.Stage()
    st.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if not isinstance(a, unreal.WorldSettings)])
    lit = dict(cast_shadow=True, affect_dynamic_indirect_lighting=True, affect_distance_field_lighting=True)
    for n in ("Sand", "Rock"):
        setp(st.mesh("tank " + n.lower(), MESH + "SM_BigTank" + n, "M_BigTank" + n), **lit)
    low, high, back = sp["floor"] * 100, sp["deep"] * 100, sp["back"] * 100
    st.mesh("tank surface", "/Engine/BasicShapes/Plane", "M_BigTankSurface", (back / 2, 0, high), (back / 100 + 4, 36, 1), (180, 0, 0))
    st.mesh("tank water", "/Engine/BasicShapes/Cube", "M_BigTankWater", (back / 2 + 100, 0, (low + high) / 2 - 15), (back / 100 + 2, 36, (high - low) / 100 + 0.3))
    if eal.does_asset_exist(MAT + "/M_BigTankWall"):             # the back wall, standing: the water's colour (surface() builds it)
        st.mesh("tank wall", "/Engine/BasicShapes/Plane", "M_BigTankWall", (back, 0, (low + high) / 2), ((high - low) / 100 + 2, 36, 1), (90, 0, 0))
    else:
        log("FAILED big tank: no M_BigTankWall (materials --only surface): the tank has no back")
    for label, mesh, material, row in cast:
        wear = MAT + "/" + ("M_BigTankShow" if show else material)
        if not (eal.does_asset_exist(MESH + mesh) and eal.does_asset_exist(wear)):
            log("FAILED big tank:", label, "is not in the picture: missing", MESH + mesh, "or", wear)
            continue
        c = st.instanced(label, eal.load_asset(MESH + mesh), [row], len(row) - 7, mobility=unreal.ComponentMobility.MOVABLE)
        c.set_material(0, eal.load_asset(wear))
    f = st.actor(unreal.ExponentialHeightFog, "tank fog").get_component_by_class(unreal.ExponentialHeightFogComponent)
    setp(f, fog_density=0.00001, fog_height_falloff=0.001, start_distance=0.0, enable_volumetric_fog=True, volumetric_fog_scattering_distribution=0.4,
         volumetric_fog_distance=(sp["back"] + 8) * 100.0, volumetric_fog_start_distance=0.0, volumetric_fog_near_fade_in_distance=0.0,
         fog_inscattering_luminance=unreal.LinearColor(0, 0, 0, 1), directional_inscattering_luminance=unreal.LinearColor(0, 0, 0, 1))
    d = [-v for v in sp["to_lamp"]]
    r = (math.degrees(math.asin(d[2])), math.degrees(math.atan2(d[1], d[0])), 0)
    lc = st.actor(unreal.DirectionalLight, "tank lamps", (0, 0, 1000), r).get_component_by_class(unreal.DirectionalLightComponent)
    setp(lc, intensity=math.pi * LAMPS * sp["numbers"]["BT_GAIN"], mobility=unreal.ComponentMobility.MOVABLE, light_source_angle=5.0,
         light_function_material=eal.load_asset(MAT + "/L_BigTankLamp"), light_function_scale=unreal.Vector(1, 1, 1), light_function_fade_distance=1e7,
         atmosphere_sun_light=False, volumetric_scattering_intensity=BEAMS, cast_volumetric_shadow=True)
    lc.set_light_color(unreal.LinearColor(*sp["light"], 1), False)
    sc = st.actor(unreal.SkyLight, "tank ambient", (0, 0, 200)).get_component_by_class(unreal.SkyLightComponent)
    setp(sc, mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, cubemap=eal.load_asset(TEX + "/T_BigTankSky"),
         intensity=AROUND, volumetric_scattering_intensity=0.0, real_time_capture=False, lower_hemisphere_is_black=False)
    sc.recapture_sky()
    aq_level.post(st)
    grade(st)
    aq_level.camera(st, sp["cameras"][screen])
    if not les().save_current_level():
        log("FAILED to save the big tank's level")
    log("big tank: level built for", screen, "pose", pose, "with", len(st.acts.get_all_level_actors()), "actors")


def live(need=None, screen="south-screen"):
    """What the plug-in needs (SMSubsystem.cpp, MakeSpecies): it draws a species with its mesh's OWN material slots, and warns when a slot's material
    may move a point less far than the species' row asks. need: {mesh name: the row's wpo_cm}. Then the level, saved with no animals in it."""
    sp, sk, tu = spec(), sharks(), turtle_spec()
    wear = [("SM_BigTankManta", "M_BigTankManta")] + [(k["mesh"], k["material"]) for k in sp.get("looks", {}).values()]
    wear += [(k["mesh"], k["material"]) for k in (sk["kinds"] if sk else {}).values()] + ([(tu["mesh"], tu["material"])] if tu else [])
    for k in (jack_spec() or {"kinds": {}})["kinds"].values():       # the trevally, and its golden look on the mesh's variant 1
        wear += [(k["mesh"], k["material"])] + [(v["mesh"], v["material"]) for v in k.get("looks", {}).values()]
    ok = True
    for mesh, material in wear:
        if not (eal.does_asset_exist(MESH + mesh) and eal.does_asset_exist(MAT + "/" + material)):
            log("FAILED big tank live:", mesh, "or", material, "is not in the project")
            ok = False
            continue
        sm, m = eal.load_asset(MESH + mesh), eal.load_asset(MAT + "/" + material)
        if sm.get_material(0) != m:
            sm.set_material(0, m)
            save(sm)
        base = m.get_base_material()
        far = float(base.get_editor_property("max_world_position_offset_displacement"))
        asked = (need or {}).get(mesh.split("_v")[0])
        short = asked is not None and far < float(asked)
        ok = ok and not short
        log("FAILED big tank live:" if short else "big tank live:", mesh, "wears", sm.get_material(0).get_name(), "in slot 0 of", len(sm.get_editor_property("static_materials")),
            "; may move", far, "cm, the row asks", asked, "; the plug-in would warn" if short else "")
    level(screen, "none")
    log("big tank: live", "ready" if ok else "NOT ready")


def is_open():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()


def enter():
    """Remember which level was open, for leave()."""
    if not is_open().startswith(LEVEL + "."):
        unreal._aq_bigtank_before = is_open()


def leave():
    """The level that was open before, or the engine's empty one, and the card's memory given back: it is short and shared."""
    if is_open().startswith(LEVEL + "."):
        before = getattr(unreal, "_aq_bigtank_before", "")
        # the reef's level is what the shared session is left on (its lead, 24 Dec); loaded, never saved
        les().load_level(aq_level.LEVEL if eal.does_asset_exist(aq_level.LEVEL) or before.startswith(aq_level.LEVEL + ".") else "/Engine/Maps/Entry")
    unreal._aq_bigtank = None
    aq_lib.MAT = aq_level.MAT = ROOT + "/Mat"                    # the shared helpers' own folders again, for whoever runs next without reloading them
    aq_import.TEX = ROOT + "/Tex"
    unreal.SystemLibrary.collect_garbage()
    log("big tank: left; open now:", is_open())


# ---------------------------------------------------------------- the picture

def still(out_dir, width=1920, height=1080, warmup=60, percent=60, quality="laptop", cvars=None):
    """As aq_render.render, for this level and one frame; returns at once, done.txt says when. The animal does not move, so nothing is played."""
    now = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()
    if not now.startswith(LEVEL + "."):
        enter()
        les().load_level(LEVEL)
    if eal.does_asset_exist(OWN + "/" + SEQ):
        eal.delete_asset(OWN + "/" + SEQ)
    seq = tools.create_asset(SEQ, OWN, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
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
    setp(job, map=unreal.SoftObjectPath(LEVEL + ".BigTank"), sequence=unreal.SoftObjectPath("%s/%s.%s" % (OWN, SEQ, SEQ)), job_name="big tank")
    cfg = job.get_configuration()
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
         output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
         output_frame_rate=unreal.FrameRate(60, 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=1)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting), spatial_sample_count=1, temporal_sample_count=1,
         override_anti_aliasing=False, engine_warm_up_count=warmup, render_warm_up_count=warmup, use_camera_cut_for_warm_up=False)
    cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
    for k, v in {**QUALITY[quality], "r.ScreenPercentage": percent, **(cvars or {})}.items():
        cv.add_or_update_console_variable(k, float(v))

    def finished(executor, success):
        with open(os.path.join(out_dir, "done.txt"), "w") as f:
            f.write("ok" if success else "failed")
        log("RENDER_DONE", success)

    ex = unreal.MoviePipelinePIEExecutor()
    ex.on_executor_finished_delegate.add_callable_unique(finished)
    unreal._aq_bigtank = (ex, finished)                          # alive past this script
    sub.render_queue_with_executor_instance(ex)
    log("RENDER_STARTED")
