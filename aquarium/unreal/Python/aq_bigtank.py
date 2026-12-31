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
AROUND = 0.24               # the light from all round, against that. At 0.55 every underside was lit and nothing had a shade side (owner, 24 Dec: "weirdly flat");
                            # at 0.34 four fifths of the light on a shark's flank and nearly all under it was this fill ("still a bit too translucent"); at 0.20
                            # a flank was as dark as a belly
KEPT_KB = 16384              # of each rock's and each animal's mesh, never streamed out (loaded(): the rocks are 4 to 9 MB, the animals 0.1 to 7)
BOUNCE = 0.5                # the lamps' light coming back up off the sand and rock (Lumen), against what the engine works out from their colour. 1.0 until 25 Dec:
                            # on the reef, halving it took shaded coral down a third of a stop (look/light.md). Here, with the sky light's lower half at sand
                            # and the shared tone (25 Dec): right window 3.58 -> 4.91 stops, darkest 1% 0.062 -> 0.019; the manta's belly no longer brighter than the water
SOURCE = 10.0               # the lamps' width from below (degrees), which is how soft every shadow's edge is (level())
BEAMS = 0.10                # the lamps' light scattered by the water. 0.3 until the lamps stood over the tank (24 Dec): the fog throws light on the way it was going, so lamps that lean away from the room put half as much again of it in front of everything (a black card 10 m in read .30 of the water beside it, most of it this). 0.6 (24 Dec) gave no shafts and veiled what is near the glass. At 1.0 it added more than the water's own light: the water read 2 to 2.5 times the film's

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


SMALL = ("fusilier", "sardine")                                  # the small schooling fish: one builder, `fusilier`, and one spec file each


def small(name):
    """A small schooling fish's (aquarium/tools/bigtank_export_fusilier.py, bigtank_export_sardine.py): laid out as the trevally's, one kind, its own
    name, with its other looks. None before its export has run."""
    return other("bigtank_%s.json" % name)


def grouper_spec():
    """The giant grouper's (aquarium/tools/bigtank_export_grouper.py): laid out as the sharks', one kind, `grouper`."""
    return other("bigtank_grouper.json")


def with_numbers(sp, more):
    """The spec with another animal's shader numbers beside the tank's own, for code()."""
    return {**sp, "numbers": {**sp["numbers"], **more["numbers"]}}


def loaded(name, kept=KEPT_KB):
    """Keep the whole mesh in memory. Otherwise its coarsest form is drawn until the rest has streamed in: flat facets on the rocks, and fins cut from
    card on a shark (24 Dec), for as long as the first look at it lasts."""
    ed, sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem), eal.load_asset(MESH + name)
    try:
        how = ed.get_nanite_settings(sm)
        if how.get_editor_property("target_minimum_residency_in_kb") < kept:
            how.set_editor_property("target_minimum_residency_in_kb", kept)
            ed.set_nanite_settings(sm, how, True)
            save(sm)
        log("big tank:", name, "keeps", ed.get_nanite_settings(sm).get_editor_property("target_minimum_residency_in_kb"), "KB loaded,", sm.get_num_nanite_triangles(), "triangles")
    except Exception as e:                                                    # it is right without it, but for the first moment
        log("FAILED big tank:", name, "is not kept loaded:", e)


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
    if "rockwork" in only:                                                    # the new rocks and the sand banked against them; only when asked for
        aq_import.run({"textures": {}, "meshes": sp["rockwork"]["meshes"]})
        for name in sp["rockwork"]["meshes"]:                                 # all of them always loaded: from the coarsest, the first second had flat facets
            loaded(name, 65536 if "wears" in sp["rockwork"] else KEPT_KB)         # (the ledges are up to 1.2 million triangles: some 40 MB)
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
    for fish in SMALL:
        fk = small(fish)
        if fk and want(fish):
            aq_import.run({"textures": fk["textures"], "meshes": fk["meshes"]})
            for name in fk["meshes"]:
                kept(fish, name, 2)
        if fish in only and not fk:
            log("FAILED big tank: no spec file for", fish)
    gk = grouper_spec()
    if gk and want("grouper"):
        aq_import.run({"textures": gk["textures"], "meshes": gk["meshes"]})
        for name in gk["meshes"]:
            kept("grouper", name, 3)                                          # the third set says which side fin a point is in; the colour's alpha, the jaw
    if "grouper" in only and not gk:
        log("FAILED big tank: no spec file for grouper")
    mo = sp.get("motes")                                                      # the specks in the water: one mesh, no maps
    if mo and want("motes"):
        aq_import.run({"textures": {}, "meshes": {mo["mesh"]: mo["entry"]}})
    for n, have in (("sandtiger", sk), ("blacktip", sk), ("turtle", tu), ("jack", jk)):
        if n in only and not have:
            log("FAILED big tank: no spec file for", n)
    stay()
    log("big tank: brought", ", ".join(only) if only else "all")


def stay():
    """The big tank's own textures never stream (rock, sand, sky, grain, the animals' maps: a few dozen). After a cold change to the scene the set
    stood blurred for about six seconds while they came in (live, 24 Dec). It is a flag on each texture asset and costs only their memory, which
    this logs (at most: a byte a pixel and the smaller copies; half of that where there is no alpha). Every bring ends with it, so a map that is
    imported again gets it again."""
    held, changed = 0.0, []
    found = unreal.AssetRegistryHelpers.get_asset_registry().get_assets_by_path(OWN, recursive=True)
    for d in found or []:
        if not str(d.asset_class_path.asset_name).startswith("Texture"):
            continue
        path = str(d.package_name)
        t = eal.load_asset(path)
        if not isinstance(t, unreal.Texture):
            continue
        try:
            if isinstance(t, unreal.Texture2D):
                held += t.blueprint_get_size_x() * t.blueprint_get_size_y() * 4 / 3 / 1e6
            if not t.get_editor_property("never_stream"):
                t.set_editor_property("never_stream", True)
                save(t)
                changed.append(t.get_name())
        except Exception as e:                                                # one map that will not take it must not stop a bring
            log("FAILED big tank: a texture still streams:", path, e)
    log("big tank: %d textures set never to stream now (%s); all of them hold at most %.0f MB" % (len(changed), ", ".join(changed) or "none new", held))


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
    8-9 held (the record's pamp), 18 to 41 the towed tail's six arcs from root to tip, each its curve to the right, then upwards, and 42 to 65 the
    same again in 127ths (the record's own 24 numbers, the scene row's `extra`: bigtank_tail.wire; 12 to 15 carry the tail as one arc, which nothing here reads). The two steering twists of
    a manta that swims by its own wings (bigtank_manta_swim.SwimManta.record): 6-7 the roll twist, radians as turns (the record's pect; 0 is
    none, so the old motion's records mean none), 16-17 the pitch twist, 1 = half a radian (the record's third k)."""
    g = Tank("M_BigTankManta", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, tangent_space_normal=False,
             used_with_instanced_static_meshes=True, used_with_nanite=True)
    amp = g.custom("amp", "return A * Full;", {"A": g.pair(2, 1 / sp["full"]), "Full": g.scalar("Full", sp["full"])}, 1)
    move = g.custom("manta stroke", code(sp, "bigtank_manta_move"),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Line": g.node("TextureCoordinate", coordinate_index=1),
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1), "Phase": g.pair(0), "Amp": amp,
                     "Bend": g.pair(4), "Held": g.pair(8),
                     **{"Tail%d" % (j + 1): g.custom("tail %d" % (j + 1), "return float2(X + Xf / 127.0, Y + Yf / 127.0);",
                                                 {"X": g.pair(18 + 4 * j), "Y": g.pair(20 + 4 * j), "Xf": g.pair(42 + 4 * j), "Yf": g.pair(44 + 4 * j)}, 2) for j in range(6)},
                     "PitchTrim": g.custom("pitch twist", "return K;", {"K": g.pair(16)}, 1),
                     "RollTrim": g.custom("roll twist", "float p = frac(P); return 2.0 * (p > 0.5 ? p - 1.0 : p);", {"P": g.pair(6)}, 1)},
                    3, [("V0", 3), ("V1", 3), ("V2", 3)])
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
                     "Wet": g.vector("Wet", k.get("wet", (0.28, 0.5, 0.2, 0.0))),
                     # a silver fish's mirror flank (the trevally): none for a kind that names none
                     "Sheen": g.vector("Sheen", k.get("sheen", (0.0, 0.0, 0.0, 0.0))), "Up": g.axis(0, 0, 1),
                     # each animal's own scars, blotches and spots: by the instance's seed (float 10)
                     "WearTex": g.texture("WearTex", t + "Wear", "LINEAR_COLOR"), "Wear": g.vector("Wear", k.get("wear", (0.0, 0.0, 0.0, 0.0))),
                     "Seed": g.vertex(g.own(10))}, 3,
                    [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Metal", 1), ("Glow", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"), ("Metal", "METALLIC"), ("Glow", "EMISSIVE_COLOR")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=float(k["wpo_cm"]))
    return g.done()


def jack(sp, jk):
    """The trevally: the sharks' stroke filled in with its own numbers (its spec file is laid out as theirs) under its own skin (24 Dec;
    bigtank_jack_skin.hlsl: the mirror is where its surface sheet says and returns the tank by where each plate faces, the eye is drawn in the
    shader, and the lamps come through its fins, which is why the shading is two-sided foliage's), and an instance of it for each other look
    on the same body: the golden trevally, with its own colour sheet, worn by the mesh's variant 1. Instance floats as the sharks': 0-1
    phase, 2-3 amp, 4-5 bend."""
    k, both = jk["kinds"]["jack"], with_numbers(sp, jk)
    g = Tank(k["material"], shading_model=SM.MSM_TWO_SIDED_FOLIAGE, tangent_space_normal=False, used_with_instanced_static_meshes=True, used_with_nanite=True)
    move = g.custom("jack stroke", code(both, "bigtank_shark_move"),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Kind": g.node("TextureCoordinate", coordinate_index=1),
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1),
                     "Phase": g.pair(0), "Amp": g.pair(2, 1.0), "Bend": g.pair(4), "Wave": g.scalar("Wave", k["wave"])}, 3, [("V0", 3), ("V1", 3), ("V2", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    t = TEX + "/T_BigTank" + k["name"]
    skin = g.custom("jack skin", code(both, "bigtank", "bigtank_jack_skin"),
                    {**g.place(), "Pix": g.raw("Pix", "return 2.0 / max(ResolvedView.ViewToClip[0][0] * ResolvedView.ViewSizeAndInvSize.x, 1.0);", 1), "UV": g.node("TextureCoordinate", coordinate_index=0), "Kind": g.node("TextureCoordinate", coordinate_index=1), "VC": g.vertex_colour(),
                     "ColourTex": g.texture("ColourTex", t + "Colour"), "NormalTex": g.texture("NormalTex", t + "Normal", "NORMAL"),
                     "SurfTex": g.texture("SurfTex", t + "Surf", "LINEAR_COLOR"), "GrainTex": g.texture("GrainTex", TEX + "/T_BigTankGrain", "NORMAL"),
                     **{v: g.vertex(move, v) for v in ("V0", "V1", "V2")}, "Skin": g.vector("Skin", k["skin"]), "LP": g.vertex(g.node("LocalPosition")),
                     "Up": g.axis(0, 0, 1), "Wet": g.vector("Wet", k["wet"]), "Sheen": g.vector("Sheen", k["sheen"]), "Mirror": g.vector("Mirror", k["mirror"]),
                     "Fin": g.vector("Fin", k["fin"]), "Eye": g.vector("Eye", k["eye"])}, 3,
                    [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Metal", 1), ("Glow", 3), ("Sss", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"), ("Metal", "METALLIC"),
                      ("Glow", "EMISSIVE_COLOR"), ("Sss", "SUBSURFACE_COLOR")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=float(k["wpo_cm"]))
    m = g.done()
    for look in k.get("looks", {}).values():
        aq_lib.instance(look["material"], m, textures={n: TEX + "/" + v for n, v in look["textures"].items()}, path=MAT)
    return m


def fusilier(sp, fk, fish="fusilier"):
    """The fusilier, and the sardine, which is the same build with its own numbers: the sharks' stroke filled in with its own numbers (its spec file is laid out as theirs) under its own skin
    (bigtank_fusilier_skin.hlsl: the mirror is where its surface sheet says, and the lamps come through its fins, which is why the shading is
    two-sided foliage's), and an instance of it for the other look on the same body: the blue-and-gold fusilier, with its own colour and surface
    sheets, worn by the mesh's variant 1. Instance floats as the sharks': 0-1 phase, 2-3 amp, 4-5 bend."""
    k, both = fk["kinds"][fish], with_numbers(sp, fk)
    g = Tank(k["material"], shading_model=SM.MSM_TWO_SIDED_FOLIAGE, tangent_space_normal=False, used_with_instanced_static_meshes=True, used_with_nanite=True)
    move = g.custom("fusilier stroke", code(both, "bigtank_shark_move"),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Kind": g.node("TextureCoordinate", coordinate_index=1),
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1),
                     "Phase": g.pair(0), "Amp": g.pair(2, 1.0), "Bend": g.pair(4), "Wave": g.scalar("Wave", k["wave"])}, 3, [("V0", 3), ("V1", 3), ("V2", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    t = TEX + "/T_BigTank" + k["name"]
    skin = g.custom("fusilier skin", code(both, "bigtank", "bigtank_fusilier_skin"),
                    {**g.place(), "UV": g.node("TextureCoordinate", coordinate_index=0), "Kind": g.node("TextureCoordinate", coordinate_index=1), "VC": g.vertex_colour(),
                     "ColourTex": g.texture("ColourTex", t + "Colour"), "NormalTex": g.texture("NormalTex", t + "Normal", "NORMAL"),
                     "SurfTex": g.texture("SurfTex", t + "Surf", "LINEAR_COLOR"), "GrainTex": g.texture("GrainTex", TEX + "/T_BigTankGrain", "NORMAL"),
                     **{v: g.vertex(move, v) for v in ("V0", "V1", "V2")}, "Skin": g.vector("Skin", k["skin"]), "LP": g.vertex(g.node("LocalPosition")),
                     "Wet": g.vector("Wet", k["wet"]), "Sheen": g.vector("Sheen", k["sheen"]), "Fin": g.vector("Fin", k["fin"]), "Up": g.axis(0, 0, 1)}, 3,
                    [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Metal", 1), ("Sss", 3), ("Glow", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"), ("Metal", "METALLIC"),
                      ("Sss", "SUBSURFACE_COLOR"), ("Glow", "EMISSIVE_COLOR")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=float(k["wpo_cm"]))
    m = g.done()
    for look in k.get("looks", {}).values():
        aq_lib.instance(look["material"], m, textures={n: TEX + "/" + v for n, v in look["textures"].items()}, path=MAT)
    return m


def grouper(sp, gk):
    """The giant grouper. Instance floats: 0-1 phase (the tail's beat), 2-3 amp (its strength; the side fins are swept back by as much), 4-5 bend,
    6-7 pect (the side fins' sculling beat), 8-9 pamp (the yawn), 12-17 k (the left fin's rowing, the right's, both fins' flapping): as
    bigtank_export_grouper.py's head has them."""
    k, both = gk["kinds"]["grouper"], with_numbers(sp, gk)
    g = Tank(k["material"], shading_model=SM.MSM_TWO_SIDED_FOLIAGE, tangent_space_normal=False, used_with_instanced_static_meshes=True, used_with_nanite=True)
    kk = g.custom("k", "return float3(A, B, C);", {"A": g.pair(12), "B": g.pair(14), "C": g.pair(16)}, 3)
    move = g.custom("grouper move", code(both, "bigtank_grouper_move"),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Kind": g.node("TextureCoordinate", coordinate_index=1),
                     "Fin": g.node("TextureCoordinate", coordinate_index=2), "Jaw": (g.once("VertexColor"), "A"),
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1),
                     "Phase": g.pair(0), "Amp": g.pair(2), "Bend": g.pair(4), "Pect": g.pair(6), "Yawn": g.pair(8), "K": kk}, 3, [("V0", 3), ("V1", 3), ("V2", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    t = TEX + "/T_BigTank" + k["name"]
    skin = g.custom("grouper skin", code(both, "bigtank", "bigtank_grouper_skin"),
                    {**g.place(), "UV": g.node("TextureCoordinate", coordinate_index=0), "Kind": g.node("TextureCoordinate", coordinate_index=1), "VC": g.vertex_colour(),
                     "ColourTex": g.texture("ColourTex", t + "Colour"), "NormalTex": g.texture("NormalTex", t + "Normal", "NORMAL"),
                     "SurfTex": g.texture("SurfTex", t + "Surf", "LINEAR_COLOR"), "GrainTex": g.texture("GrainTex", TEX + "/T_BigTankGrain", "NORMAL"),
                     **{v: g.vertex(move, v) for v in ("V0", "V1", "V2")}, "Skin": g.vector("Skin", k["skin"]), "LP": g.vertex(g.node("LocalPosition")),
                     "Detail": g.vector("Detail", k["detail"]), "Wet": g.vector("Wet", k["wet"]),
                     "Clock": g.once("Time"), "Seed": g.vertex(g.once("PerInstanceCustomData", data_index=10, const_default_value=.3)),
                     "Turn": g.vertex(g.custom("turning", "return 0.5 * (K.x - K.y);", {"K": kk}, 1))}, 3,
                    [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Sss", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"), ("Sss", "SUBSURFACE_COLOR")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=float(k["wpo_cm"]))
    return g.done()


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
                     **{v: g.vertex(move, v) for v in ("V0", "V1", "V2")}, "Skin": g.vector("Skin", tu.get("skin", (1.0, 0.15, 0.35, 1.0))),
                     "LP": g.vertex(g.node("LocalPosition")), "Wet": g.vector("Wet", tu.get("wet", (0.10, 0.40, 0.14, 0.0)))}, 3,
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


def ground(sp, name, tex, tint, face, rock=0.0, ledge=0.0):
    g = Tank(name, shading_model=SM.MSM_DEFAULT_LIT, tangent_space_normal=False, used_with_nanite=True)
    c = g.custom(name, code(sp, "bigtank", "bigtank_ground"),
                 {**g.place(), "ColourTex": g.texture("ColourTex", TEX + "/" + tex), "NormalTex": g.texture("NormalTex", TEX + "/" + tex + "Normal", "NORMAL"),
                  "VC": g.vertex_colour(), "Tint": g.vector("Tint", tint), "Face": g.vector("Face", face), "More": g.vector("More", (rock, ledge, 0.0, 0.0))}, 3, [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION")):
        g.to(c, out, prop)
    return g.done()


def water(sp):
    g = Tank("M_BigTankWater", blend_mode=unreal.BlendMode.BLEND_ADDITIVE, material_domain=unreal.MaterialDomain.MD_VOLUME)     # in this order: a new one compiles between the two
    c = g.custom("water", code(sp, "bigtank", "bigtank_water"), {**g.place(), "Time": g.once("Time")}, 3, [("Albedo", 3)])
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


def shafts(sp):
    """The shafts of the lamps' light in the water: one sheet just behind the glass that adds light (bigtank_shafts.hlsl). It is see-through so
    that it can read how far the scene is behind each pixel: a shaft stops at whatever is seen there."""
    g = Tank("M_BigTankShafts", shading_model=SM.MSM_UNLIT, blend_mode=unreal.BlendMode.BLEND_ADDITIVE, two_sided=True)
    c = g.custom("shafts", code(sp, "bigtank", "bigtank_shafts"),
                 {**g.place(), "Time": g.once("Time"), "Depth": g.once("SceneDepth"), "Sv": g.raw("Sv", "return Parameters.SvPosition.xy;", 2),
                  "Frame": g.raw("Frame", "return float(ResolvedView.StateFrameIndexMod8);", 1)}, 3)
    g.to(c, "", "EMISSIVE_COLOR")
    return g.done()


def motes(sp):
    """The specks that hang in the water (bigtank_motes_move.hlsl, bigtank_motes.hlsl), made as the reef's snow is: one mesh of quads that the
    material places, moves and turns to the eye."""
    g = Tank("M_BigTankMotes", shading_model=SM.MSM_UNLIT, two_sided=True, blend_mode=unreal.BlendMode.BLEND_ADDITIVE)
    uv, pl = g.node("TextureCoordinate"), g.place()
    m = g.custom("drift", code(sp, "bigtank_motes_move"),
                 {"UV": uv, "VC": g.vertex_colour(), "Time": g.once("Time"), "Cam": pl["Cam"], "Fwd": pl["Fwd"],
                  "Right": g.raw("Right", "return ResolvedView.ViewRight;", 3), "Up": g.raw("Up", "return ResolvedView.ViewUp;", 3), "Near": pl["Near"],
                  "Px": g.raw("Px", "return ResolvedView.ClipToView[1][1] * ResolvedView.ViewSizeAndInvSize.w;", 1)}, 3, [("Light", 1)])
    off = g.custom("offset", "return To - WP;", {"To": (m, "return"), "WP": g.node(
        "WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)}, 3)
    g.to(off, "", "WORLD_POSITION_OFFSET")
    g.to(g.custom("speck", code(sp, "bigtank", "bigtank_motes"), {**pl, "UV": uv, "Light": g.vertex(m, "Light")}, 3), "", "EMISSIVE_COLOR")
    return g.done()


CARDS = ((2, .125), (5, .25), (10, .375), (15, .5), (20, .625), (25, .75), (30, .875))     # the look's distance check (pose `cards`): black cards, metres in and where across the picture
CARD_AT = (.48, .05)                               # how far down the picture they stand (30 m in the surface is at .40 and the floor at .63), and their width as a share of its width (bigtank_look.py: cards)


BALLS = ((1.0, 7.0, .12), (3.0, 6.0, .42), (4.4, 9.0, .72))       # the fill light's check (pose `balls`): grey balls; m under the surface, m in, where across. The last is 0.6 m over the sand
BALL = (80.0, .17)                                                # a ball's width (cm), and how far to its right (of the picture's width) its black twin stands: the water's light in front of it
PLATES = ((0.5, 9.0, .25), (2.0, 6.0, .5), (4.0, 4.0, .75))      # the dapple's check (pose `plates`): grey plates leaning to the eye; m under the surface, m in, where across


def plate(sp):
    """A plain grey plate that takes the lamps' light as a back does: what the net of light does at its depth is read off it (bigtank_look.py: plates)."""
    g = Tank("M_BigTankPlate", shading_model=SM.MSM_DEFAULT_LIT, two_sided=True)
    g.to(g.custom("plate", "return 0.30 + 0.0 * WP;", {"WP": g.once("WorldPosition")}, 3), "", "BASE_COLOR")
    return g.done()


def card(sp):
    """A card that gives no light at all: what is seen where it stands is the water's own light in front of it and nothing else."""
    g = Tank("M_BigTankCard", shading_model=SM.MSM_UNLIT, two_sided=True, used_with_instanced_static_meshes=True, used_with_nanite=True)
    g.to(g.custom("card", "return 0.0 * WP;", {"WP": g.once("WorldPosition")}, 3), "", "EMISSIVE_COLOR")
    return g.done()


def materials(only=()):
    """only: any of manta sand rock water surface lamp shafts motes sandtiger blacktip turtle show card. Nothing named: all but `show` and `card` (asked for by name)."""
    sp, sk, tu = spec(), sharks(), turtle_spec()
    def mantas():
        m = manta(sp)
        for look in sp.get("looks", {}).values():                # the other kinds: the same shader, their own three maps
            aq_lib.instance(look["material"], m, textures={k: TEX + "/" + v for k, v in look["textures"].items()}, path=MAT)

    make = {"manta": mantas, "sand": lambda: ground(sp, "M_BigTankSand", "T_BigTankSand", sp["sand"], (1.0, 0.92, 0.25, 0.12)),
            "rock": lambda: ground(sp, "M_BigTankRock", "T_BigTankRock", sp["rock"], (1.4, 0.88, 0.6, 0.15), 1.0),
            "ledge": lambda: ground(sp, "M_BigTankLedge", "T_BigTankRock", sp.get("ledge", sp["crag"]), (1.4, 0.88, 0.6, 0.12), 1.0, 1.0),       # the ledges': darker, no pink
            "crag": lambda: ground(sp, "M_BigTankCrag", "T_BigTankRock", sp["crag"], (1.4, 0.88, 0.6, 0.15), 1.0),       # the new rocks' (their vertices carry more)
            "water": lambda: water(sp), "surface": lambda: surface(sp), "lamp": lambda: lamp(sp)}
    if "BT_SHAFT" in sp["numbers"]:                              # the second look round's (a spec written before it has neither)
        make.update(shafts=lambda: shafts(sp), motes=lambda: motes(sp))
    for kind in (sk["kinds"] if sk else {}):
        make[kind] = lambda kind=kind: shark(sp, sk, kind)
    if tu:
        make["turtle"] = lambda: turtle(sp, tu)
    jk = jack_spec()
    if jk:
        make["jack"] = lambda: jack(sp, jk)
    for fish in SMALL:
        fk = small(fish)
        if fk:
            make[fish] = lambda fk=fk, fish=fish: fusilier(sp, fk, fish)
    gk = grouper_spec()
    if gk:
        make["grouper"] = lambda: grouper(sp, gk)
    built = []
    for n, do in make.items():
        if n in only or not only and n != "rock":                # the first rocks keep the look they have: the shader now reads what only the new ones carry
            do()
            built.append(n)
    if "show" in only:
        show(sp)
        built.append("show")
    if "card" in only:
        card(sp)
        plate(sp)
        built.append("card")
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
    for fish in SMALL:                                           # fusilier_side fusilier_a .. fusilier_turn, fusilier_g00 .. (the group); its other look: bluegold_<the same>; sardine_<the same>
        fk = small(fish)
        k = fk["kinds"][fish] if fk else None
        if k and who in (fish, *k.get("looks", {})) and name in k["poses"]:
            look = k if who == fish else k["looks"][who]
            return "tank %s %s" % (who, name), look["mesh"], look["material"], k["poses"][name]
    gk = grouper_spec()                                          # the giant grouper: grouper_side grouper_head grouper_yawn grouper_swim grouper_far
    k = gk["kinds"]["grouper"] if gk else None
    if k and who == "grouper" and name in k["poses"]:
        return "tank grouper " + name, k["mesh"], k["material"], k["poses"][name]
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
    # a pose's name may end @<m>: the animal stands that far under the surface instead (far@0.6); `cards`, `plates` and angle<degrees> are the look's checks
    # trials of the light from all round (bigtank_look.py: balls): sky<x> is the sky light at x times AROUND, bounce<x> the lamps' light off the sand and rock at x times BOUNCE
    # `black` dresses the animals as the black cards (what is seen on one is the water's light in front of it), `noshafts` leaves the shafts' sheet out
    trial = ("angle", "sky", "bounce")
    names = [p for p in pose.split("+") if p not in ("none", "rockwork", "before", "cards", "plates", "balls", "black", "noshafts") and not p.startswith(trial)]
    cast = []
    for p in names:                                              # before anything is opened or cleared: a wrong name changes nothing
        name, *moved = p.partition("@")[0].split("~")                # <pose>~<m in>~<m across>: the same animal somewhere else (turtle_beat~5~-1)
        label, mesh, material, row = posed(sp, name)
        row = [*[float(v) * 100 for v in moved], *row[len(moved):]]
        if "@" in p:
            row = [*row[:2], sp["deep"] * 100 - float(p.partition("@")[2]) * 100, *row[3:]]
        cast.append((label, mesh, material, row))
    angle = next((float(p[5:]) for p in pose.split("+") if p.startswith("angle")), SOURCE)
    sky = next((float(p[3:]) for p in pose.split("+") if p.startswith("sky")), 1.0)
    bounce = next((float(p[6:]) for p in pose.split("+") if p.startswith("bounce")), 1.0)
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
    # `rockwork`: the new rocks, before the live level has them (bigtank_export.ROCKWORK switches that)
    work = sp.get("rockwork") or {}
    if work.get("on") or "rockwork" in pose.split("+"):
        here = lambda w: all(eal.does_asset_exist(MESH + n) for n in [w["sand"], *w["rocks"]]) and eal.does_asset_exist(MAT + "/" + w.get("wears", "M_BigTankCrag"))      # noqa: E731
        if "before" in pose.split("+") and "first" in work:      # a still of the set before this one, to compare
            work = work["first"]
        while "first" in work and not here(work):
            work = work["first"]                                 # this version has not been brought: the one before it
        ground_set = [(work["sand"], "M_BigTankSand")] + [(r, work.get("wears", "M_BigTankCrag")) for r in work["rocks"]]
        log("big tank: rockwork", work["rocks"][0], "and its like")
    else:
        ground_set = [("SM_BigTankSand", "M_BigTankSand"), ("SM_BigTankRock", "M_BigTankRock")]
    for n, wears in ground_set:
        if eal.does_asset_exist(MESH + n):
            setp(st.mesh("tank " + n[10:].lower(), MESH + n, wears), **lit)
        else:
            log("FAILED big tank:", n, "is not in the project: bring it (--only manta)")
    low, high, back = sp["floor"] * 100, sp["deep"] * 100, sp["back"] * 100
    ACROSS = sp.get("across", 48)                                     # how wide the set is, m: what the windows see at the back wall (bigtank_tank.across)
    st.mesh("tank surface", "/Engine/BasicShapes/Plane", "M_BigTankSurface", (back / 2, 0, high), (back / 100 + 4, ACROSS, 1), (180, 0, 0))
    st.mesh("tank water", "/Engine/BasicShapes/Cube", "M_BigTankWater", (back / 2 + 100, 0, (low + high) / 2 - 15), (back / 100 + 2, ACROSS, (high - low) / 100 + 0.3))
    if eal.does_asset_exist(MAT + "/M_BigTankWall"):             # the back wall, standing: the water's colour (surface() builds it)
        st.mesh("tank wall", "/Engine/BasicShapes/Plane", "M_BigTankWall", (back, 0, (low + high) / 2), ((high - low) / 100 + 2, ACROSS, 1), (90, 0, 0))
    else:
        log("FAILED big tank: no M_BigTankWall (materials --only surface): the tank has no back")
    # the shafts' sheet just behind the glass, and the specks in the water; either number at 0 leaves its thing out (BT_SHAFT, BT_MOTE: bigtank_export.py)
    if "noshafts" not in pose.split("+") and sp["numbers"].get("BT_SHAFT", [0])[0] > 0 and eal.does_asset_exist(MAT + "/M_BigTankShafts"):
        st.mesh("tank shafts", "/Engine/BasicShapes/Plane", "M_BigTankShafts", (4, 0, (low + high) / 2), ((high - low) / 100 + 2, ACROSS, 1), (90, 0, 0))
    mo = sp.get("motes")
    if mo and sp["numbers"].get("BT_MOTE", [0])[0] > 0 and eal.does_asset_exist(MESH + mo["mesh"]) and eal.does_asset_exist(MAT + "/M_BigTankMotes"):
        setp(st.mesh("tank motes", MESH + mo["mesh"], "M_BigTankMotes", tuple(sp["numbers"]["BT_MOTE_AT"])), bounds_scale=1.5)
    if "cards" in pose.split("+") and eal.does_asset_exist(MAT + "/M_BigTankCard"):        # the black cards (materials: card), each the same size in the picture
        cam = sp["cameras"][screen]
        ey, ez, near = cam["loc"][1], cam["loc"][2], cam["near"]
        wide, tall = cam["sensor"][0] / cam["focal"] * near, cam["sensor"][1] / cam["focal"] * near          # the pane, cm
        for m, u in CARDS:
            grow = (m * 100 + near) / near
            y, z = cam["shift"][0] * wide / 2 + (u - .5) * wide, cam["shift"][1] * tall / 2 + (.5 - CARD_AT[0]) * tall   # on the pane, from the eye
            side = CARD_AT[1] * wide * grow / 100
            st.mesh("tank card %d" % m, "/Engine/BasicShapes/Plane", "M_BigTankCard", (m * 100, ey + y * grow, ez + z * grow), (side, side, 1), (90, 0, 0))
    if "plates" in pose.split("+") and eal.does_asset_exist(MAT + "/M_BigTankPlate"):
        cam = sp["cameras"][screen]
        ey, ez, near = cam["loc"][1], cam["loc"][2], cam["near"]
        wide = cam["sensor"][0] / cam["focal"] * near
        for under, m, u in PLATES:
            grow = (m * 100 + near) / near
            side = CARD_AT[1] * wide * grow / 100
            st.mesh("tank plate %g" % under, "/Engine/BasicShapes/Plane", "M_BigTankPlate",
                    (m * 100, ey + (cam["shift"][0] * wide / 2 + (u - .5) * wide) * grow, high - under * 100), (side, side, 1), (50, 0, 0))
    if "balls" in pose.split("+") and eal.does_asset_exist(MAT + "/M_BigTankPlate") and eal.does_asset_exist(MAT + "/M_BigTankCard"):
        cam = sp["cameras"][screen]
        ey, near = cam["loc"][1], cam["near"]
        wide = cam["sensor"][0] / cam["focal"] * near
        for under, m, u in BALLS:
            grow = (m * 100 + near) / near
            for wear, du in (("M_BigTankPlate", 0.0), ("M_BigTankCard", BALL[1])):
                st.mesh("tank ball %g %s" % (under, wear[-4:].lower()), "/Engine/BasicShapes/Sphere", wear,
                        (m * 100, ey + (cam["shift"][0] * wide / 2 + (u + du - .5) * wide) * grow, high - under * 100), (BALL[0] / 100,) * 3)
    for label, mesh, material, row in cast:
        wear = MAT + "/" + ("M_BigTankShow" if show else "M_BigTankCard" if "black" in pose.split("+") else material)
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
    setp(lc, intensity=math.pi * LAMPS * sp["numbers"]["BT_GAIN"], mobility=unreal.ComponentMobility.MOVABLE, light_source_angle=angle,
         light_function_material=eal.load_asset(MAT + "/L_BigTankLamp"), light_function_scale=unreal.Vector(1, 1, 1), light_function_fade_distance=1e7,
         atmosphere_sun_light=False, volumetric_scattering_intensity=BEAMS, cast_volumetric_shadow=True)
    lc.set_light_color(unreal.LinearColor(*sp["light"], 1), False)
    lc.set_editor_property("indirect_lighting_intensity", BOUNCE * bounce)
    # Shadows with soft edges, as light through a moving surface gives (live, 24 Dec: straight-cut). The edge is as wide as the thing is high over what
    # it shades times the source's angle (SOURCE): at 5 degrees a turtle half a metre up had 4 cm; at 10 it is 17 cm for an animal 1 m over the sand.
    # shadow_source_angle_factor (which would leave the highlights alone) changed no edge here: the engine's virtual shadow maps do not read it
    sc = st.actor(unreal.SkyLight, "tank ambient", (0, 0, 200)).get_component_by_class(unreal.SkyLightComponent)
    setp(sc, mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, cubemap=eal.load_asset(TEX + "/T_BigTankSky"),
         intensity=AROUND * sky, volumetric_scattering_intensity=0.0, real_time_capture=False)
    aq_level.below(sc)                  # bellies and crevices: nothing from below but the sand at a few percent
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
    # The fusilier, and its blue-and-gold look on the mesh's variant 1: once its mesh has been brought, or once a row of the scene asks for it
    # (as the grouper below. 24 Dec: its spec file was written minutes before its meshes were imported, and in between this check failed two other
    # builders' jobs over a fish that was in no scene)
    # (and the sardine the same way)
    for k in [k for fish in SMALL for k in (small(fish) or {"kinds": {}})["kinds"].values()]:
        for mesh, material in [(k["mesh"], k["material"])] + [(v["mesh"], v["material"]) for v in k.get("looks", {}).values()]:
            if eal.does_asset_exist(MESH + mesh) or mesh.split("_v")[0] in (need or {}):
                wear += [(mesh, material)]
    for k in (grouper_spec() or {"kinds": {}})["kinds"].values():    # the giant grouper, once its mesh has been brought: until then it is in no scene file
        if eal.does_asset_exist(MESH + k["mesh"]):
            wear += [(k["mesh"], k["material"])]
    ok = True
    for mesh, material in wear:
        if not (eal.does_asset_exist(MESH + mesh) and eal.does_asset_exist(MAT + "/" + material)):
            log("FAILED big tank live:", mesh, "or", material, "is not in the project")
            ok = False
            continue
        loaded(mesh)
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

def still(out_dir, width=1920, height=1080, warmup=60, percent=60, quality="laptop", cvars=None, frames=1, fps=60, cost=False):
    """As aq_render.render, for this level and one frame, or a clip of `frames` (the water and its light move; the animals stand); returns at once,
    done.txt says when. cost: the engine's own CSV profile of those frames, pass by pass (bigtank_still says where it lies)."""
    now = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()
    if not now.startswith(LEVEL + "."):
        enter()
        les().load_level(LEVEL)
    if eal.does_asset_exist(OWN + "/" + SEQ):
        eal.delete_asset(OWN + "/" + SEQ)
    seq = tools.create_asset(SEQ, OWN, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(fps, 1))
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
    setp(job, map=unreal.SoftObjectPath(LEVEL + ".BigTank"), sequence=unreal.SoftObjectPath("%s/%s.%s" % (OWN, SEQ, SEQ)), job_name="big tank")
    cfg = job.get_configuration()
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
         output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
         output_frame_rate=unreal.FrameRate(fps, 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=frames)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting), spatial_sample_count=1, temporal_sample_count=1,
         override_anti_aliasing=False, engine_warm_up_count=warmup, render_warm_up_count=warmup, use_camera_cut_for_warm_up=False)
    cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
    for k, v in {**QUALITY[quality], "r.ScreenPercentage": percent, **(cvars or {})}.items():
        cv.add_or_update_console_variable(k, float(v))
    if cost:
        cv.add_or_update_console_variable("r.GPUCsvStatsEnabled", 1.0)
        setp(cv, start_console_commands=["csvprofile start"], end_console_commands=["csvprofile stop"])

    def finished(executor, success):
        with open(os.path.join(out_dir, "done.txt"), "w") as f:
            f.write("ok" if success else "failed")
        log("RENDER_DONE", success)

    ex = unreal.MoviePipelinePIEExecutor()
    ex.on_executor_finished_delegate.add_callable_unique(finished)
    unreal._aq_bigtank = (ex, finished)                          # alive past this script
    sub.render_queue_with_executor_instance(ex)
    log("RENDER_STARTED")
