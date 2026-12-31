"""The tank shell in Unreal: the inside of a tank whose front glass is the TV, for five views (aquarium/handover/tank-shell.md, "For the views").

A view's level module calls it, once for each TV:

    import aq_tank_shell
    rec = aq_tank_shell.record("cichlid")                 # <workspace>/assets/cichlid/tank_shell.json, written by aquarium/tools/tank_shell_export.py
    made = aq_tank_shell.shell(rec, "south-screen", st)   # what is behind that TV's glass: end walls, back wall, bed, the surface from below, the water, the lamps' light

and, in each of its own materials for things under water, adds `aq_tank_shell.squash(g, rec, moved)` to the world position offset.

The front glass is the TV's pane, corner to corner, and nothing is in front of it or beside it. A lamp is a light and is never seen.

Nothing here runs unless it is called. It never touches the reef's level, materials or collection, nor a view's own. The shell's materials
are six, built once for every view (`materials()`), under /Game/Aquarium/TankShell; an enclosure is an instance of each with its own numbers,
kept in the view's own folder. The geometry is the engine's own cube, ball and plane, instanced: nothing is imported.

  bring(only)            nothing to import: it says so (the still driver calls it)
  materials(only)        solid mirror line water haze lamp bed, and the collection MPC_TankShell (Lamp: 0..1, every lamp's level)
  shell(rec, screen, st) one enclosure into the open level
  level(screen, which)   the shell's own level /Game/Aquarium/TankShell/TankShell: both enclosures, grey stand-ins, that TV's camera
  still(out, w, h)       Movie Render Queue, one picture; writes done.txt
  live(need, screen)     the level saved as the service would open it
  leave()                back to the level that was open before
"""
import json
import os

import unreal
import aq_level
import aq_lib
from aq_lib import PROJECT, ROOT, WORK, Graph, eal, log, mel, save, setp, tools
from aq_quality import QUALITY

OWN = ROOT + "/TankShell"           # the shell's seven materials and its collection: shared by every tank view, built only here
LEVEL = OWN + "/TankShell"          # the shell's own test level
SEQ = "Seq_TankShell"
SM = unreal.MaterialShadingModel
PARAMS = ("Org", "Box", "Bed", "Wet", "Veil", "Ends", "Mist", "Mark", "Lamp0", "Lamp1", "Lamp2", "Lamp3", "Src0", "Src1", "Src2", "Src3", "Col0", "Col1", "Col2", "Col3")
MATERIALS = {"solid": "M_TankShellSolid", "mirror": "M_TankShellMirror", "line": "M_TankShellLine", "water": "M_TankShellWater", "haze": "M_TankShellHaze", "lamp": "L_TankShellLamp"}
# the bed with its top in heaps (25 Dec, run 6): drawn only where a record has `bed` rows AND this is built; else the flat bed in the solids, so that
# a view's level never fails for want of it
BED = "M_TankShellBed"
# Lumen at a tank's size (research_notes/Aquarium views/gaps-and-answers.md, section 3): cells of 4 cm, small things kept. For a still here;
# a view that goes live gives the same to the service's quality numbers.
LUMEN = {"r.LumenScene.GlobalSDF.ClipmapExtent": 500, "r.LumenScene.SurfaceCache.MeshCardsMinSize": 2, "r.AOGlobalDistanceField.MinMeshSDFRadius": 4,
         "r.Lumen.DiffuseIndirect.SurfaceBias": 1}

# The upscaler mixes each frame with the ones before. Water in a mirror moves without telling it so, and old water in new water is a grey sparkle: these two keep
# it from bringing old frames back (r.TSR.Resurrection) and make it give up a pixel that changed sooner (mode 0). Laid beside a clip without them (24 Dec, 22:25) they
# made no difference one can see; what cured the sparkle is in the shaders (Steady, and slope()'s B). Harmless, and nobody needs them.
WATER_MOVES = {"r.TSR.Resurrection": 0, "r.TSR.ShadingRejection.Mode": 0}
# The light from all round inside a tank (docs/AQUARIUM_PLATFORM.md, "Light and tone"; aquarium/handover/platform/look/light.md): weak, from above only.
# Without it a rock's shade side has only Lumen's bounce. Cichlid, 25 Dec: at 0.25 the shaded rock (5th percentile) 0.0006 -> 0.0009 linear, lit tops +0.13 stops,
# 11.15 -> 10.92 stops in all; at 0.6 the shade 0.0014 but the heap looks evenly lit. A record may give its own as "fill_light".
# The same as the look's platform patch (look-real-platform.patch) puts here, without its aq_level.below (not in aq_level yet, 25 Dec 06:00).
FILL_LIGHT = 0.25
# The tanks' exposure bias. aq_level.post's shared one (aq_quality.EXPOSURE, -0.75 since 25 Dec 08:06) is set for the sun and sky of open water; a tank
# has its own light, its lamps, and at -0.75 the bar tank's middle was 109,128,128 sRGB beside B1's 192,198,166 and the spots tank's 17,21,15 beside the
# film's 57,75,66 (r7, 25 Dec). At 0: 150,167,168 and 30,36,27; top to bottom both lie nearer the photograph and the film. The look's README asked for
# a tank's own number, as the reef has REEF_EXPOSURE (aquarium/handover/platform/look/README.md). A view takes it with post() in its dress().
EXPOSURE = 0.0

les = lambda: unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)      # noqa: E731


def record(name="tank-shell"):
    """A view's shells as tank_shell_export.py wrote them: assets/<view>/tank_shell.json. The shell's own are `tank-shell` and `tank-shell-<setting>`:
    assets/tank-shell/tank_shell.json and tank_shell_<setting>.json (never <view>.json: that is the import spec's name, and the still driver reads it as one)."""
    own = name.startswith("tank-shell-")
    p = os.path.join(WORK, "..", "assets", "tank-shell" if own else name, name.replace("-", "_") + ".json" if own else "tank_shell.json")
    with open(p) as f:
        return json.load(f)


# ---------------------------------------------------------------- materials

def text(v):
    return ", ".join("%.8g" % x for x in v) if isinstance(v, (tuple, list)) else "%.8g" % v


def code(rec, *names):
    """Shader files joined, with the record's numbers in."""
    out = []
    for n in names:
        with open(os.path.join(PROJECT, "Shaders", n + ".hlsl"), encoding="utf-8") as f:
            out.append(f.read())
    s = "\n".join(out).replace("@TS_WAVES@", "\n".join("\t\tW(%.6g, %.6g, %.6g, %.6g, %.6g)" % tuple(w) for w in rec["waves"]))
    for k in ("k", "n", "gain", "ring", "drops", "card", "glow", "room", "soft", "fill", "end", "dip"):
        v = rec[k]
        s = s.replace("@TS_%s@" % k.upper(), str(v) if isinstance(v, int) else text(v))
    if "@" in s:
        raise ValueError("unfilled token: " + s[s.index("@"):][:40])
    return s


class Shell(Graph):
    """A graph in the shell's own folder, with one enclosure's numbers as its parameters and the lamps' level from the shell's collection."""

    def __init__(self, name, **props):
        was, aq_lib.MAT = aq_lib.MAT, OWN                                    # Graph makes its material in aq_lib.MAT: ours, whatever the caller's is
        try:
            Graph.__init__(self, name, **props)
        finally:
            aq_lib.MAT = was

    def numbers(self):
        if "numbers" not in self.shared:
            self.shared["numbers"] = {n: self.vector(n, (0.0, 0.0, 0.0, 0.0)) for n in PARAMS}
        return self.shared["numbers"]

    def ins(self, **more):
        """A Custom node's inputs: its own, then Time, Level and the shell's numbers."""
        level = self.once("CollectionParameter", collection=eal.load_asset(OWN + "/MPC_TankShell"), parameter_name="Lamp")
        return {**more, "Time": self.once("Time"), "Level": level, **self.numbers()}

    def raw(self, name, body, width):
        if name not in self.shared:
            self.shared[name] = self.custom(name, body, {}, width)
        return self.shared[name]

    def own(self, count):
        """This instance's own numbers, read where they may be (per vertex) and carried to the pixel."""
        d = [self.once("PerInstanceCustomData", data_index=i, const_default_value=0.0) for i in range(count)]
        if count == 1:
            return self.vertex(d[0])
        c = self.custom("own", "return float4(A, B, C, D);", dict(zip("ABCD", d)), 4)
        return self.vertex(c)


def collection():
    """MPC_TankShell: `Lamp`, every lamp's level, 0..1 (the service sets it with the path mpc:TankShell.Lamp)."""
    m = aq_lib.ensure("MPC_TankShell", OWN, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    have = [str(p.get_editor_property("parameter_name")) for p in m.get_editor_property("scalar_parameters")]
    if "Lamp" not in have:
        p = unreal.CollectionScalarParameter()
        setp(p, parameter_name="Lamp", default_value=1.0)
        m.set_editor_property("scalar_parameters", list(m.get_editor_property("scalar_parameters")) + [p])
        save(m)
    return m


def solid(rec):
    g = Shell("M_TankShellSolid", shading_model=SM.MSM_DEFAULT_LIT, tangent_space_normal=False, used_with_instanced_static_meshes=True)
    c = g.custom("solid", code(rec, "tank_shell", "tank_shell_stone", "tank_shell_solid"), g.ins(WP=g.once("WorldPosition"), Data=g.own(4), N=g.once("VertexNormalWS")), 3, [("Base", 3), ("Nrm", 3)])
    g.to(c, "return", "EMISSIVE_COLOR")
    g.to(c, "Base", "BASE_COLOR")
    g.to(c, "Nrm", "NORMAL")
    g.to(g.node("Constant", r=0.85), "", "ROUGHNESS")
    g.to(g.node("Constant", r=0.04), "", "SPECULAR")                         # under water stone and paint hardly shine: 1.33 against 1.5
    # a stand-in is written at its true place and squashed here, the way a view's own things are; the shell's pieces are written as drawn
    kind = g.once("PerInstanceCustomData", data_index=3, const_default_value=0.0)
    lumps = g.custom("lumps", code(rec, "tank_shell_stone", "tank_shell_stone_move"), {"Kind": kind, "N": g.once("VertexNormalWS"),
                     "P": g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)}, 3)
    g.to(g.custom("stand-ins only", "return Kind > 2.5 ? Offset : float3(0, 0, 0);", {"Kind": kind, "Offset": squash(g, rec, lumps)}, 3), "", "WORLD_POSITION_OFFSET")
    return g.done()


def bed(rec):
    """The bed with its top in heaps (tank_shell_bed.hlsl, then the solid's grains): masked, each pixel moved to where its line of sight meets the heaps,
    its depth too. In the shadow pass the box's top is left out and nothing is moved, so that the heaps under it are lit."""
    g = Shell(BED, shading_model=SM.MSM_DEFAULT_LIT, blend_mode=unreal.BlendMode.BLEND_MASKED, tangent_space_normal=False, used_with_instanced_static_meshes=True)
    ins = g.ins(WP=g.once("WorldPosition"), Data=g.own(4), N=g.once("VertexNormalWS"), Look=g.once("CameraVectorWS"), Fwd=FWD(g))
    c = g.custom("bed", code(rec, "tank_shell", "tank_shell_stone", "tank_shell_bed", "tank_shell_solid"), ins, 3, [("Base", 3), ("Nrm", 3), ("Mask", 1), ("Depth", 1), ("Cast", 1)])
    g.to(c, "return", "EMISSIVE_COLOR")
    g.to(c, "Base", "BASE_COLOR")
    g.to(c, "Nrm", "NORMAL")
    g.to(g.node("Constant", r=0.85), "", "ROUGHNESS")
    g.to(g.node("Constant", r=0.04), "", "SPECULAR")
    mask, depth = g.node("ShadowReplace"), g.node("ShadowReplace")
    g.wire(c, "Mask", mask, "Default")
    g.wire(c, "Cast", mask, "Shadow")
    g.wire(c, "Depth", depth, "Default")
    g.wire(g.node("Constant", r=0.0), "", depth, "Shadow")
    g.to(mask, "", "OPACITY_MASK")
    g.to(depth, "", "PIXEL_DEPTH_OFFSET")
    return g.done()


def glass(name, shader, more, blend, outs=()):
    """The see-through materials: unlit, two-sided, one Custom node each."""
    def make(rec):
        g = Shell(name, shading_model=SM.MSM_UNLIT, blend_mode=blend, two_sided=True, used_with_instanced_static_meshes=True)
        c = g.custom(shader, code(rec, "tank_shell", "tank_shell_" + shader), g.ins(WP=g.once("WorldPosition"), **{k: f(g) for k, f in more.items()}), 3, list(outs))
        g.to(c, "return" if outs else "", "EMISSIVE_COLOR")
        if outs:
            g.to(c, "Alpha", "OPACITY")
        elif blend == unreal.BlendMode.BLEND_TRANSLUCENT:
            g.to(g.node("Constant", r=1.0), "", "OPACITY")
        return g.done()
    return make


CAM, FWD = (lambda g: g.once("CameraPositionWS")), (lambda g: g.raw("Fwd", "return ResolvedView.ViewForward;", 3))
DEPTH, OWN_DEPTH = (lambda g: g.once("SceneDepth")), (lambda g: g.once("PixelDepth"))
# a number 0..1 of each pixel's own, new each frame: the haze is summed in six steps, and this hides them
DITHER = lambda g: g.raw("Dither", "return frac(52.9829189 * frac(dot(Parameters.SvPosition.xy + float(ResolvedView.StateFrameIndexMod8) * float2(47.0, 17.0), "      # noqa: E731
                         "float2(0.06711056, 0.00583715))));", 1)
STEADY = lambda g: g.raw("Steady", "return frac(52.9829189 * frac(dot(Parameters.SvPosition.xy, float2(0.06711056, 0.00583715))));", 1)      # noqa: E731   the same, for what moves: it never changes
PX = lambda g: g.raw("Px", "return ResolvedView.ViewSizeAndInvSize.z;", 1)      # noqa: E731   a pixel, as a share of the picture's width

mirror = glass("M_TankShellMirror", "mirror", {"Cam": CAM, "Kind": lambda g: g.own(1), "Here": lambda g: g.once("SceneColor"), "Dither": DITHER, "Steady": STEADY, "Px": PX}, unreal.BlendMode.BLEND_TRANSLUCENT)
line = glass("M_TankShellLine", "line", {}, unreal.BlendMode.BLEND_TRANSLUCENT, [("Alpha", 1)])
water = glass("M_TankShellWater", "water", {"Cam": CAM, "Fwd": FWD, "Depth": DEPTH, "Own": OWN_DEPTH}, unreal.BlendMode.BLEND_MODULATE)
haze = glass("M_TankShellHaze", "haze", {"Cam": CAM, "Fwd": FWD, "Depth": DEPTH, "Own": OWN_DEPTH, "Dither": DITHER, "Px": PX}, unreal.BlendMode.BLEND_ADDITIVE)


def lamp(rec):
    g = Shell("L_TankShellLamp", material_domain=unreal.MaterialDomain.MD_LIGHT_FUNCTION)
    c = g.custom("lamp", code(rec, "tank_shell", "tank_shell_lamp"), g.ins(WP=g.once("WorldPosition"), Which=g.vector("Which", (0.0, 1.0, 0.0, 0.0))), 3)
    g.to(c, "", "EMISSIVE_COLOR")
    return g.done()


def materials(only=()):
    """only: any of solid mirror line water haze lamp bed. Nothing named: all seven. The numbers compiled in (the waves, the squash) are the same for every view."""
    rec = record("tank-shell")
    collection()
    make = {"solid": solid, "mirror": mirror, "line": line, "water": water, "haze": haze, "lamp": lamp, "bed": bed}
    for n in only:
        if n not in make:
            log("FAILED tank shell: no material", n)
    built = [n for n in make if not only or n in only]
    for n in built:
        make[n](rec)
    log("tank shell: materials built", ", ".join(built))


def squash(g, rec, moved=None):
    """For a view's own material graph `g` (an aq_lib.Graph): the node to wire to WORLD_POSITION_OFFSET, so that the thing is drawn as a
    real tank shows it under the waterline. `moved`: the material's own offset node, or (node, output); it is added in, and the squash is
    taken at the moved place, this frame and the last alike (the engine works the last frame out from the same graph)."""
    tanks = [e["squash"] for e in rec["screens"].values()]
    a, b = tanks[0], tanks[-1]
    wp = g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    if moved is None:
        moved = g.node("Constant3Vector", constant=unreal.LinearColor(0.0, 0.0, 0.0, 0.0))
    ins = {"P": wp, "Moved": moved, "TankA": g.vector("TankA", a), "TankB": g.vector("TankB", b)}
    return g.custom("tank squash", code(rec, "tank_shell_squash"), ins, 3)


# ---------------------------------------------------------------- one enclosure

def rot(r):
    return unreal.Rotator(pitch=r[0], yaw=r[1], roll=r[2])


def instanced(st, label, mesh, material, rows, floats, **props):
    """One actor with one instanced mesh; a row is place, turn, size (three numbers), then `floats` numbers of its own."""
    a = st.actor(unreal.Actor, label)
    root = st.sub.k2_gather_subobject_data_for_instance(a)[0]
    h, why = st.sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.InstancedStaticMeshComponent))
    c = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(st.sub.k2_find_subobject_data_from_handle(h))
    setp(c, **{"static_mesh": eal.load_asset(mesh), "mobility": unreal.ComponentMobility.STATIC, **props})
    c.set_material(0, material)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_num_custom_data_floats(floats)
    c.add_instances([unreal.Transform(unreal.Vector(*r[:3]), rot(r[3:6]), unreal.Vector(*r[6:9])) for r in rows], False, True)
    for i, r in enumerate(rows):
        for k in range(floats):
            c.set_custom_data_value(i, k, r[9 + k], False)
    return c


def bounds_scale(front, lo, hi):
    """For a component whose material has squash() in it: its `bounds_scale`. lo, hi: how near and how far its things reach, cm of Unreal's x at their true places;
    front: squash[0], the glass. The engine goes by the true place when it asks whether something hides a component, and the back wall is drawn in front of
    whatever truly stands in the last quarter of the tank: without this a pipe or a plant at the back is not drawn at all, though its shadow is."""
    return 1.0 + 0.30 * max(hi - front, 0.0) / max(0.5 * (hi - lo), 0.5)


def reach(rec, screen, loc):
    """A lamp's (max draw distance, its fade), cm, from the record's own cameras: drawn whole for every camera that looks into the lamp's tank, and never for
    one that looks into another (25 Dec, wip/terrarium/engine.md "Cost": the terrarium's other tank's lamps cost 4.9 ms a window on the P4000 and lit nothing
    it shows; their radius reaches across). A camera belongs to the tank whose middle (squash y) is nearest it; the cap is halfway between the farthest own
    camera and the nearest other one, fading over the outer quarter of that gap. (0, 0), no cap, with one tank or a gap under 40 cm. The eyes are fixed
    (eye_strength 0 in every tank view); one that moves needs its farthest place here."""
    mid = {s: e["squash"][2] for s, e in rec["screens"].items()}
    if len(mid) < 2:
        return 0.0, 0.0
    home = lambda c: min(mid, key=lambda s: abs(c["loc"][1] - mid[s]))           # noqa: E731
    far = lambda c: sum((a - b) ** 2 for a, b in zip(c["loc"], loc)) ** 0.5     # noqa: E731
    own = [far(c) for c in rec["cameras"].values() if home(c) == screen]
    other = [far(c) for c in rec["cameras"].values() if home(c) != screen]
    if not own or not other or min(other) - max(own) < 40.0:
        return 0.0, 0.0
    return (max(own) + min(other)) / 2, (min(other) - max(own)) / 4


def shell(rec, screen, st=None, standins=False):
    """One enclosure of the record into the open level, behind that TV's glass (a screen that stands in for a TV gets that TV's). The caller has its
    own level open; nothing is saved here. standins: the grey blocks too, for a picture of the shell alone. Gives back what it made:
    {"solids", "mirrors", "water", "haze", "line", "lights", "squash", "materials"}, and "bed" when the bed in heaps is drawn."""
    screen = rec.get("stands_in", {}).get(screen, screen)
    e = rec["screens"][screen]
    st = st or aq_level.Stage()
    folder, tag = ROOT + "/" + rec["folder"], screen.split("-")[0].capitalize()
    for n in MATERIALS.values():
        if not eal.does_asset_exist(OWN + "/" + n):
            raise RuntimeError("the shell's material %s is not built: aq_tank_shell.materials() first" % n)
    params = {**e["params"], "TankA": e["squash"], "TankB": e["squash"]}
    inst = {k: aq_lib.instance("MI_%s%s_%s" % (rec["folder"], k.capitalize(), tag), eal.load_asset(OWN + "/" + n), vectors=params, path=folder + "/Shell")
            for k, n in MATERIALS.items() if k != "lamp"}
    name = "tank %s " % tag.lower()
    made = {"materials": inst, "squash": e["squash"], "lights": []}
    lit = dict(cast_shadow=True, affect_dynamic_indirect_lighting=True, affect_distance_field_lighting=True)
    flat = dict(cast_shadow=False, affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False)
    cube, ball, plane, tube = ("/Engine/BasicShapes/" + m for m in ("Cube", "Sphere", "Plane", "Cylinder"))
    solids = e["solids"]
    if e.get("bed") and eal.does_asset_exist(OWN + "/" + BED):               # the bed in heaps in the flat one's place
        inst["bed"] = aq_lib.instance("MI_%sBed_%s" % (rec["folder"], tag), eal.load_asset(OWN + "/" + BED), vectors=params, path=folder + "/Shell")
        solids = [r for r in solids if not 1.5 < r[-1] < 2.5]
        made["bed"] = instanced(st, name + "bed", cube, inst["bed"], e["bed"], 4, **lit)
    made["solids"] = instanced(st, name + "solids", cube, inst["solid"], solids, 4, **lit)
    if standins:
        made["standins"] = [instanced(st, name + "stand-ins", m, inst["solid"], e[k], 4, **lit, bounds_scale=bounds_scale(
                             e["squash"][0], min(r[0] - 50 * min(r[6:9]) for r in e[k]), max(r[0] + 50 * min(r[6:9]) for r in e[k]))) for m, k in ((cube, "boxes"), (ball, "balls"), (tube, "tubes")) if e.get(k)]
    # the see-through pieces in the order they lie: the mirrors take the plain scene, the water takes its colours, the haze adds, the line is on the glass
    made["mirrors"] = instanced(st, name + "mirrors", plane, inst["mirror"], e["mirrors"], 1, translucency_sort_priority=0, **flat)
    for i, k in enumerate(("water", "haze", "line")):
        made[k] = instanced(st, name + k, plane, inst[k], [e["sheet" if k == "water" else k]], 0, translucency_sort_priority=i + 1, **flat)
    parent = eal.load_asset(OWN + "/" + MATERIALS["lamp"])
    for i, l in enumerate(e["lights"]):
        fn = aq_lib.instance("LI_%sLamp_%s_%d" % (rec["folder"], tag, i), parent, vectors={**e["params"], "Which": l["which"]}, path=folder + "/Shell")
        a = st.actor(unreal.RectLight, name + l["label"], l["loc"], l["rot"])
        c = a.get_component_by_class(unreal.RectLightComponent)
        setp(c, mobility=unreal.ComponentMobility.MOVABLE, intensity_units=unreal.LightUnits.CANDELAS, intensity=float(l["candela"]),
             source_width=float(l["width"]), source_height=float(l["height"]), barn_door_angle=88.0, barn_door_length=1.0,
             attenuation_radius=float(l["radius"]), cast_shadows=bool(l["shadows"]), light_function_material=fn, indirect_lighting_intensity=1.0,
             light_function_scale=unreal.Vector(1, 1, 1), light_function_fade_distance=1e7, volumetric_scattering_intensity=0.0)
        draw, fade = reach(rec, screen, l["loc"])
        setp(c, max_draw_distance=float(draw), max_distance_fade_range=float(fade))
        c.set_light_color(unreal.LinearColor(*l["colour"], 1), False)
        made["lights"].append(c)
    log("tank shell:", rec["name"], screen, "built:", len(solids), "cubes,", "a bed in heaps," if "bed" in made else "a flat bed,", len(e["mirrors"]), "mirrors, a line, two sheets,", len(e["lights"]), "lights")
    return made


def post(st, exposure=EXPOSURE):
    """The shared post volume (aq_level.post: bloom over 1, local contrast) at the tanks' own exposure. A view's dress() calls it once, after
    S.shells(st); aq_scene then adds none of its own (it adds one only to a level that has none)."""
    if any(isinstance(a, unreal.PostProcessVolume) for a in st.acts.get_all_level_actors()):
        log("tank shell: post: the level has a post volume already; none added")
        return
    aq_level.post(st, exposure)


def fill(rec, st):
    """The light from all round, once for the level (not once a TV): the reef's blue daylight map, nothing from below. Called again in the same
    level it sets the one it made before (a view's own call, and aq_scene's once the look's platform patch is in, make one light, not two)."""
    had = [a for a in st.acts.get_all_level_actors() if isinstance(a, unreal.SkyLight) and a.get_actor_label() == "tank fill"]
    sc = (had[0] if had else st.actor(unreal.SkyLight, "tank fill", (0, 0, 200))).get_component_by_class(unreal.SkyLightComponent)
    setp(sc, mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, cubemap=eal.load_asset(ROOT + "/Tex/T_Sky"),
         intensity=float(rec.get("fill_light", FILL_LIGHT)), volumetric_scattering_intensity=0.0, real_time_capture=False,
         lower_hemisphere_is_black=True, lower_hemisphere_color=unreal.LinearColor(0.0, 0.0, 0.0, 1.0))
    sc.recapture_sky()
    return sc


# ---------------------------------------------------------------- the shell's own level, and a picture of it

def bring(only=()):
    """Nothing to bring: the shell is the engine's own cube, ball and plane, and it has no textures."""
    for m in ("Cube", "Sphere", "Plane", "Cylinder"):
        if not eal.does_asset_exist("/Engine/BasicShapes/" + m):
            log("FAILED tank shell: the engine has no /Engine/BasicShapes/" + m)
    log("tank shell: nothing to import")


def is_open():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()


def enter():
    """Remember which level was open, for leave()."""
    if not is_open().startswith(LEVEL + "."):
        unreal._aq_tank_shell_before = is_open()


def level(screen="south-screen", which="tank-shell", exposure=EXPOSURE):
    """The shell alone: both enclosures of the record `which` (tank-shell, or tank-shell-terrarium) with their grey stand-ins, and that TV's camera.
    exposure: the post volume's bias, the tanks' own (EXPOSURE) unless given; None, the shared aq_quality.EXPOSURE (aq_level.post)."""
    rec = record(which)                                          # before anything is opened or cleared: a wrong name changes nothing
    cam = rec["cameras"][screen]
    enter()
    if eal.does_asset_exist(LEVEL):
        les().load_level(LEVEL)
    else:
        les().new_level(LEVEL)
    now = is_open()
    if not now.startswith(LEVEL + "."):                          # or all of this would land in, and be saved over, whatever is open
        raise RuntimeError("the tank shell's level did not open; %s is open" % now)
    st = aq_level.Stage()
    st.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if not isinstance(a, unreal.WorldSettings)])
    for sc in rec["screens"]:
        shell(rec, sc, st, standins=True)
    fill(rec, st)
    aq_level.post(st, exposure)                                 # a level of its own, cleared above: never one there already
    aq_level.camera(st, cam)
    if not les().save_current_level():
        log("FAILED to save the tank shell's level")
    log("tank shell: level built for", screen, "from", which, "exposure", "shared" if exposure is None else exposure, "with", len(st.acts.get_all_level_actors()), "actors")


def live(need=None, screen="south-screen"):
    """The shell has no animals; its level as the service would open it is the level itself."""
    level(screen)
    log("tank shell: live ready")


def leave():
    """The level that was open before, or the reef's (what the shared session is left on), loaded and never saved."""
    if is_open().startswith(LEVEL + "."):
        before = getattr(unreal, "_aq_tank_shell_before", "")
        les().load_level(aq_level.LEVEL if eal.does_asset_exist(aq_level.LEVEL) or before.startswith(aq_level.LEVEL + ".") else "/Engine/Maps/Entry")
    unreal._aq_tank_shell = None
    unreal.SystemLibrary.collect_garbage()
    log("tank shell: left; open now:", is_open())


def still(out_dir, width=1280, height=720, warmup=60, percent=67, quality="laptop", cvars=None, frames=1, cost=False, exr=False):
    """One picture (or a clip of `frames` at 60 a second: the water and the light move) of the shell's level through the camera in it (as aq_bigtank.still); returns at once, done.txt says when.
    cost: the engine's own CSV profile of those frames (scene_still --cost fetches it). exr: a scene-linear EXR with no tone curve in place of the PNG, for the HDR figure
    (docs/AQUARIUM_PLATFORM.md, "Light and tone"; as aquarium/tools/look_tone_hook.py makes it)."""
    if not is_open().startswith(LEVEL + "."):
        enter()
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
    setp(job, map=unreal.SoftObjectPath(LEVEL + ".TankShell"), sequence=unreal.SoftObjectPath("%s/%s.%s" % (OWN, SEQ, SEQ)), job_name="tank shell")
    cfg = job.get_configuration()
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
         output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
         output_frame_rate=unreal.FrameRate(60, 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=frames)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    if exr:
        setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_EXR), compression=unreal.EXRCompressionFormat.ZIP, multilayer=False)
        cfg.find_or_add_setting_by_class(unreal.MoviePipelineColorSetting).set_editor_property("disable_tone_curve", True)
    else:
        cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting), spatial_sample_count=1, temporal_sample_count=1,
         override_anti_aliasing=False, engine_warm_up_count=warmup, render_warm_up_count=warmup, use_camera_cut_for_warm_up=False)
    cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
    for k, v in {**QUALITY[quality], "r.ScreenPercentage": percent, **LUMEN, **WATER_MOVES, **(cvars or {})}.items():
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
    unreal._aq_tank_shell = (ex, finished)                       # alive past this script
    sub.render_queue_with_executor_instance(ex)
    log("RENDER_STARTED")
