"""The deep sea in Unreal: a porthole of a deep-sea sphere onto black water lit only by its own lamps. On the shared scene module (aq_scene.py); nothing runs
unless it is called. Run by aquarium/tools/scene_still.py (aquarium/handover/deep-sea.md, "Next: in the engine").

    bring()                 the meshes and maps of <workspace>/assets/deep-sea/deep-sea.json (aquarium/tools/deep_sea_export.py)
    materials(only)         MPC_DeepSea (Lamps: the service's mpc:DeepSea.Lamps, 0..1; Gain), T_DeepSeaPoints (the plug-in fills it), and
                            angler comb nanomia rope fish gear specks lamp
    level(screen, animals)  /Game/Aquarium/DeepSea/DeepSea: the lamps, the water, the specks, the sphere's gear and the panes' edges. animals: poses or "moment"
    still(out, w, h)        one picture, or a clip
    film(screen), clip(out, w, h, frames)    the world's own recording (deep_sea_engine.py tape) played in the level, not saved
    live(need), leave()

The light (the view's note, section "What this view needs"): the four lamps of the scene file are the engine's spot lights, in candela, a light function on
each that is the collection's Lamps (so they go down with it). The water's haze and the lamps' beams in it are the engine's volumetric fog; it takes the least
of the water's three losses, grey, and what the water takes out beyond that, red first, each material takes itself (deep_sea_water.hlsl). The clear
animals (comb jellies, siphonophores) and the specks only add light: theirs is the lamps' sum in the shader, the same as the films' (deep_sea_sketch.lamplight),
times Gain, the same number as the lamps' candela per unit of the scene file's power. Light from above: the keys hang over each window; nothing
lights from below but the weak fill; far water is black. The shared post (aq_level.post); no Film* value of ours."""
import array
import json
import math
import os

import unreal
import aq_level
import aq_quality
import aq_scene
import aq_scene_fish
from aq_lib import WORK, eal, ensure, log, save, setp

SM, BLEND = unreal.MaterialShadingModel, unreal.BlendMode
ROW, OLD = 11, 80.0             # the instance's Variant: which string it is (its row of points); the frame before is 80 rows further down
LIGHT = 1.0                     # stands in until the spec says (deep_sea_export.look_numbers: the candela, and Gain, for one unit of the scene file's power)
FOG_PER_M = 10.0                # the engine's fog_density for an extinction of 1 a metre: it reads fog_density / 1000 a centimetre. The first still checks it
SPECKS = 6000                   # in the box of water outside both panes (BOX)
BOX = ((20.0, -480.0, -320.0), (640.0, 960.0, 640.0))       # its nearest corner and size, Unreal cm: 0.2 to 6.6 m out, 4.8 m to each side, 3.2 m up and down
SINK = 0.05                     # cm a second: marine snow sinks a metre or two a day and more; the current carries it far faster
S = aq_scene.Scene("DeepSea", scalars={"Lamps": 1.0, "Gain": LIGHT})


def numbers(what):
    return S.spec["numbers"]["shaders"][what]


def look():
    return S.spec["numbers"].get("look", {})


def light():
    """Candela per unit of the scene file's power. The spec's LIGHT was worked out at exposure 0; the shared post (aq_level.post) exposes at
    aq_quality.EXPOSURE (-0.75 since 25 Dec), a plain gain, so the lamps give that back: the scene's own light, not a Film value (engine stage, round 1)."""
    return float(look().get("LIGHT", LIGHT)) * 2.0 ** -float(aq_quality.EXPOSURE)


VOLUME = 4.5                    # the lamps' light scattered by the engine's fog, over what the water's numbers give: round 2 measured the middle of the left
                                # window 4.4 to 4.9 times under the film's water. Round 3 put it on the lamps' candela instead and the anglerfish at 1 m came out
                                # 4 to 6 times brighter than the film's fish, so the lamps are right and the fog's in-scatter is short. Why is not found (the
                                # fog's density per metre and its albedo read as the together stage worked them out; FOG_PER_M is left as it is, so that what
                                # the water takes out on the way is not changed)
PHASE_G = 0.9                   # the engine's volumetric fog has one Henyey-Greenstein lobe; sea water's is about this forward


def _hg(c, g):
    return (1.0 - g * g) / (4.0 * math.pi * (1.0 + g * g - 2.0 * g * c) ** 1.5)


def _phase(c):
    """The films' phase (deep_sea_sketch.phase): nearly all forwards, and 3 % of it the same every way."""
    return 0.97 * _hg(c, 0.92) + 0.03 / (4.0 * math.pi)


def scatter_scale(q, screen):
    """How much more (or less) light this lamp should send on toward the eye than the engine's one lobe does: the films' phase over the engine's, at the
    angle between the lamp's light where it aims and the way back to this TV's eye. The keys and the fill shine away from the eye, where one lobe of 0.9
    sends back too little (x1.6); the mast shines back toward the sphere, where it sends too much (x0.5): its glow in the inner corner (round 1)."""
    loc = S.camera(screen)["loc"]
    eye = (loc[1] / 100.0, loc[2] / 100.0, -loc[0] / 100.0)
    u = _unit([b - a for a, b in zip(q["at"], q["aim"])])
    back = _unit([e - a for e, a in zip(eye, q["aim"])])
    c = sum(x * y for x, y in zip(u, back))
    return _phase(c) / _hg(c, PHASE_G)


def ue(p, k=100.0):
    """Scene metres (x right, y up, z toward the viewer) -> Unreal's cm."""
    return (-k * p[2], k * p[0], k * p[1])


def lamps():
    return S.file["light"]["lamps"]


def _unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _f3(v):
    return "float3(%s)" % aq_scene.number([float(x) for x in v])


def water_code(*files, **more):
    """deep_sea_water.hlsl with this scene's lamps and water, and the files after it."""
    w = S.file["light"]
    lines = "\n".join("\t\ta += lamp(p, %s, %s, %s, %s);" % (_f3(q["at"]), _f3(_unit([b - a for a, b in zip(q["at"], q["aim"])])), aq_scene.number(float(q["half_deg"])),
                                                              aq_scene.number(float(q["power"]))) for q in lamps())
    least = min(w["absorb"])
    return S.code("deep_sea_water", *files, LAMPS=lines, ABSORB=_f3(w["absorb"]), ABSORB_LEAST=aq_scene.number(float(least)), SCATTER=aq_scene.number(float(w["scatter"])),
                  GLASS_M=glass_m(), SEA_X=aq_scene.number(-100.0 * float(S.file["glass"]["sea_face"])), **more)


def glass_m():
    """How deep the pane looks: its thickness over its index."""
    return float(S.file["glass"]["thick"]) / float(S.file["glass"]["index"])


def nearest_code():
    keys = [q for q in lamps() if q["name"].startswith("key")] or lamps()
    out = ["\tfloat3 best = %s; float bd = distance(p, best);" % _f3(keys[0]["at"])]
    for q in keys[1:]:
        out.append("\tif (distance(p, %s) < bd) { best = %s; bd = distance(p, best); }" % (_f3(q["at"]), _f3(q["at"])))
    return "\n".join(out)


def xs(g, first, n):
    """The record's own numbers first .. first + n - 1 as one vector, now and before."""
    names = "ABCD"[:n]
    return g.custom("x%d" % first, "return float%d(%s);" % (n, ", ".join(names)), {c: g.extra(first + i) for i, c in enumerate(names)}, n)


def added(name):
    """A thing that only adds its light, and says how it moved (or the upscaler smears it)."""
    return S.graph(name, blend_mode=BLEND.BLEND_ADDITIVE, shading_model=SM.MSM_UNLIT, two_sided=True, used_with_nanite=False,
                   translucency_pass=unreal.MaterialTranslucencyPass.MTP_AFTER_DOF, always_evaluate_world_position_offset=True, output_translucent_velocity=True)


# ---------------------------------------------------------------- materials

def points():
    """T_DeepSeaPoints: the plug-in's own kind of texture (its shape message), nought until it is fed."""
    if not hasattr(unreal, "SMPointsTexture"):
        raise RuntimeError("this session's plug-in has no SMPointsTexture: the project needs the day's plug-in build")
    save(ensure("T_DeepSeaPoints", S.folder, unreal.SMPointsTexture, None))
    return S.path("T_DeepSeaPoints")


def angler():
    g = S.graph("Angler", shading_model=SM.MSM_DEFAULT_LIT, two_sided=True, blend_mode=BLEND.BLEND_MASKED, dither_opacity_mask=True, used_with_nanite=False)
    vc, r = g.vertex_colour(), g.record()
    uv = {"UV%d" % i: g.once("TextureCoordinate", coordinate_index=i) for i in (1, 2, 3)}
    move = g.custom("angler move", S.code("deep_sea_angler_move", **numbers("angler")),
                    {"LP": g.node("LocalPosition"), "N0": g.node("PreSkinnedNormal"), **uv, "VC": vc, "Phase": r["Phase"], "Amp": r["Amp"], "Bend": r["Bend"], "K": r["K"],
                     "XA": xs(g, 0, 4), "XB": xs(g, 4, 4), "XC": xs(g, 8, 4), "XD": xs(g, 12, 4), "XE": xs(g, 16, 2),
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1)}, 3, [("Nrm", 3)])
    g.moved((move, "return"), next(q["wpo_cm"] for q in S.species() if q["name"] == "angler"))
    pearl = look().get("lure", (0.70, 0.86, 0.92, 3.0))
    skin = g.custom("angler skin", water_code("deep_sea_angler_skin"),
                    {"UV": g.node("TextureCoordinate"), "Map": g.texture("Map", "T_DeepSea_Angler_C"), "Spec": g.texture("Spec", "T_DeepSea_Angler_S", "LINEAR_COLOR"),
                     "Norm": g.texture("Norm", "T_DeepSea_Angler_N", "NORMAL"), "N": g.vertex(move, "Nrm"),
                     "VC": vc, "WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS"), "Lure": g.vector("Lure", pearl),
                     "Pixel": g.raw("Pixel", "return Parameters.SvPosition.xy;", 2), "Frame": g.raw("Frame", "return float(ResolvedView.StateFrameIndexMod8);", 1)},
                    3, [("Rough", 1), ("Ao", 1), ("Glow", 3), ("Mask", 1), ("Nrm", 3)])
    g.outputs(skin, BASE_COLOR="return", ROUGHNESS="Rough", AMBIENT_OCCLUSION="Ao", EMISSIVE_COLOR="Glow", OPACITY_MASK="Mask", NORMAL="Nrm")
    return g.done()


def comb():
    g = added("Comb")
    r = g.record()
    move = g.custom("comb move", S.code("deep_sea_comb_move", **numbers("comb")),
                    {"LP": g.node("LocalPosition"), "UV1": g.once("TextureCoordinate", coordinate_index=1), "UV2": g.once("TextureCoordinate", coordinate_index=2),
                     "VC": g.vertex_colour(), "Lobes": r["Pamp"], "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1), "WP": g.calm(),
                     "Eye": g.once("CameraPositionWS"), "Dots": g.custom("one", "return 1.0;", {}, 1)}, 3, [("Nrm", 3), ("Part", 1)])
    g.moved((move, "return"), next(q["wpo_cm"] for q in S.species() if q["name"] == "comb"))
    c = g.custom("comb light", water_code("deep_sea_comb_light"),
                 {"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS"), "N": g.vertex(move, "Nrm"), "Part": g.vertex(move, "Part"),
                  "UV1": g.once("TextureCoordinate", coordinate_index=1), "UV2": g.once("TextureCoordinate", coordinate_index=2), "Phase": r["Phase"], "Amp": r["Amp"],
                  "X": xs(g, 0, 4), "Lamps": g.mpc("Lamps"), "Gain": g.mpc("Gain")}, 3)
    g.outputs(c, EMISSIVE_COLOR="return")
    return g.done()


def string(kind):
    g = added(kind.capitalize())
    move = g.custom("%s move" % kind, S.code("deep_sea_strand_move", **numbers(kind)),
                    {"Points": g.texture("Points", "T_DeepSeaPoints", "LINEAR_COLOR"), "Row": g.own(ROW), "Old": g.was(g.node("Constant", r=0.0), g.node("Constant", r=OLD)),
                     **{"UV%d" % i: g.once("TextureCoordinate", coordinate_index=i) for i in range(4)}, "VC": g.vertex_colour(),
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1), "WP": g.calm(), "LP": g.node("LocalPosition"),
                     "Eye": g.once("CameraPositionWS"), "Ribbon": g.custom("ribbon", "return 1.0;", {}, 1)}, 3, [("Nrm", 3), ("Part", 1)])
    g.moved((move, "return"), next(q["wpo_cm"] for q in S.species() if q["name"] == kind))
    c = g.custom("%s light" % kind, water_code("deep_sea_strand_light", COLOUR_MOST=float(look().get("colour_most", 1.25))),
                 {"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS"), "N": g.vertex(move, "Nrm"), "Part": g.vertex(move, "Part"),
                  "VC": g.custom("rgb", "return V.rgb;", {"V": g.once("VertexColor")}, 3), "Lamps": g.mpc("Lamps"), "Gain": g.mpc("Gain")}, 3)
    g.outputs(c, EMISSIVE_COLOR="return")
    return g.done()


def fish():
    """The lanternfish: the platform's fish (aq_scene_fish), in this scene's water."""
    def water(g):
        return {"code": water_code("deep_sea_fish_water", NEAREST=nearest_code()),
                "inputs": {"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS"), "Lamps": g.mpc("Lamps"),
                           "Water": g.vector("Water", look().get("water", (0.004, 0.007, 0.016, 0.6)))}}
    aq_scene_fish.fish(S, "DeepSeaFish", water=water, cm=next(q["wpo_cm"] for q in S.species() if q["name"] == "lanternfish"))
    aq_scene_fish.instances(S)


def gear():
    """The sphere's gear and the panes' edges: lit, still; maps C, N (tangent), S (open, roughness, clear)."""
    for word, maps in (("Rail", "Rail"), ("Tray", "Tray"), ("Rim", "Rim")):
        g = S.graph(word, shading_model=SM.MSM_DEFAULT_LIT, tangent_space_normal=True, used_with_instanced_static_meshes=False, used_with_nanite=False)
        uv = g.node("TextureCoordinate")
        c = g.custom("%s paint" % word, water_code() + """
DSW w;
float3 s = Spec.Sample(SpecSampler, UV).rgb;
Rough = s.g;
Ao = s.r;
Nrm = Norm.Sample(NormSampler, UV).rgb * 2.0 - 1.0;
return Map.Sample(MapSampler, UV).rgb * w.tint(2.0 * w.beyond(WP, Cam));""",
                     {"UV": uv, "Map": g.texture("Map", "T_DeepSea_%s_C" % maps), "Spec": g.texture("Spec", "T_DeepSea_%s_S" % maps, "LINEAR_COLOR"),
                      "Norm": g.texture("Norm", "T_DeepSea_%s_N" % maps, "LINEAR_COLOR"), "WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS")},
                     3, [("Rough", 1), ("Ao", 1), ("Nrm", 3)])
        g.outputs(c, BASE_COLOR="return", ROUGHNESS="Rough", AMBIENT_OCCLUSION="Ao", NORMAL="Nrm")
        g.moved(None, 0)
        g.done()


def specks():
    """Marine snow: small cards carried by the one current, lit by the lamps' sum (they only add)."""
    g = added("Speck")
    sp = S.file.get("specks", {})
    move = g.custom("speck move", S.code("deep_sea_speck_move"),
                    {"LP": g.node("LocalPosition"), "Home": g.custom("home", "return WP - LP;", {"WP": g.calm(), "LP": g.node("LocalPosition")}, 3),
                     "Size": g.own(0, 0.3), "Time": g.was(g.once("Time"), g.custom("then", "return T - D;", {"T": g.once("Time"), "D": g.node("DeltaTime")}, 1)),
                     "Current": g.vector("Current", (*[c + (-SINK if i == 2 else 0.0) for i, c in enumerate(ue(S.file["water"]["drift"]))], 0.0)), "BoxAt": g.vector("BoxAt", (*BOX[0], 0.0)), "BoxSize": g.vector("BoxSize", (*BOX[1], 0.0)),
                     "Right": g.raw("Right", "return ResolvedView.ViewRight;", 3), "Up": g.raw("Up", "return ResolvedView.ViewUp;", 3)}, 3)
    g.moved((move, "return"), 3000)
    c = g.custom("speck light", water_code() + """
DSW w;
float3 p = w.scene(WP);
float r = saturate(1.0 - 4.0 * dot(UV - 0.5, UV - 0.5));
return w.arrive(p) / 3.14159265 * Gain * Lamps * 0.5 * r * r * w.tint(2.0 * w.beyond(WP, Cam));""",
                 {"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS"), "UV": g.node("TextureCoordinate"), "Lamps": g.mpc("Lamps"), "Gain": g.mpc("Gain")}, 3)
    g.outputs(c, EMISSIVE_COLOR="return")
    return g.done()


def lamp():
    """The lamps' light function: the collection's Lamps, which the service sets (mpc:DeepSea.Lamps), so the engine's lights go down with the shaders' sums."""
    g = S.graph("L_DeepSea_Lamp", material_domain=unreal.MaterialDomain.MD_LIGHT_FUNCTION)
    g.outputs(g.custom("level", "return float3(L, L, L);", {"L": g.mpc("Lamps")}, 3), EMISSIVE_COLOR="return")
    return g.done()


# ---------------------------------------------------------------- the level

def dress(st, screen):
    w, k = S.file["light"], light()
    fn = eal.load_asset(S.path("L_DeepSea_Lamp"))
    for q in lamps():                                                   # the scene file's lamps: place, aim, half-brightness cone, power
        at, d = ue(q["at"]), _unit(ue([b - a for a, b in zip(q["at"], q["aim"])], 1.0))
        r = (math.degrees(math.asin(max(-1.0, min(1.0, d[2])))), math.degrees(math.atan2(d[1], d[0])), 0.0)
        c = st.actor(unreal.SpotLight, "lamp " + q["name"], at, r).get_component_by_class(unreal.SpotLightComponent)
        setp(c, mobility=unreal.ComponentMobility.MOVABLE, intensity_units=unreal.LightUnits.CANDELAS, intensity=float(q["power"]) * k, use_inverse_squared_falloff=True,
             attenuation_radius=100.0 * float(w.get("far", 30.0)), inner_cone_angle=0.0, outer_cone_angle=min(2.2 * float(q["half_deg"]), 80.0), source_radius=8.0,
             cast_shadows=True, light_function_material=fn, light_function_scale=unreal.Vector(1, 1, 1), light_function_fade_distance=1e7,
             volumetric_scattering_intensity=float(w.get("haze", 0.75)) * scatter_scale(q, screen) * VOLUME, indirect_lighting_intensity=0.0)
        c.set_light_color(unreal.LinearColor(*q.get("colour", (1.0, 0.97, 0.92)), 1), False)
    grey = min(w["absorb"]) + w["scatter"]                              # what the fog takes: the least of the three, and what the water scatters
    tint = w.get("scatter_tint", (1.0, 1.0, 1.0))                     # water sends blue toward the eye more than red (deep_sea_sketch)
    # the share of what the fog takes that it scatters (the haze is on each lamp, above: once), and after some 3 m of lamp light
    albedo = [min(1.0, w["scatter"] * c / grey * math.exp(-3.0 * (a - min(w["absorb"])))) for a, c in zip(w["absorb"], tint)]
    f = st.actor(unreal.ExponentialHeightFog, "water").get_component_by_class(unreal.ExponentialHeightFogComponent)
    black = unreal.LinearColor(0, 0, 0, 1)
    start = 100.0 * (float(S.file["eye_back"]) + 0.15)                  # the room in front of the glass is air
    setp(f, fog_density=FOG_PER_M * grey, fog_height_falloff=0.0001, start_distance=start, fog_max_opacity=1.0, enable_volumetric_fog=True,
         volumetric_fog_scattering_distribution=PHASE_G, volumetric_fog_albedo=unreal.Color(**dict(zip("rgb", [int(round(255 * a ** (1 / 2.2))) for a in albedo])), a=255),     # by name: round 1's was orange
         volumetric_fog_extinction_scale=1.0, volumetric_fog_distance=100.0 * float(w.get("far", 30.0)), volumetric_fog_start_distance=start,
         volumetric_fog_near_fade_in_distance=0.0, fog_inscattering_luminance=black, directional_inscattering_luminance=black)
    for word in ("Rail", "Tray", "RimLeft", "RimRight"):               # placed in world metres by their export
        st.mesh(word.lower(), "SM_DeepSea_" + word, "M_DeepSea_" + ("Rim" if word.startswith("Rim") else word), (0, 0, 0), (1, 1, 1), (0, 0, 0), **aq_scene.LIT)
    rows, seed = [], 7
    for i in range(SPECKS):                                            # a fixed scatter: the current carries them round the box
        seed = (seed * 1103515245 + 12345) % 2147483648
        a, b, c3 = (seed % 1000) / 1000.0, (seed // 1000 % 1000) / 1000.0, (seed // 1000000 % 1000) / 1000.0
        rows.append([BOX[0][0] + a * BOX[1][0], BOX[0][1] + b * BOX[1][1], BOX[0][2] + c3 * BOX[1][2], 0.0, 0.0, 0.0, 1.0, 0.15 + 0.5 * ((seed >> 7) % 100) / 100.0])
    st.instanced("specks", "/Engine/BasicShapes/Plane", rows, 1, material="M_DeepSea_Speck", mobility=unreal.ComponentMobility.MOVABLE, cast_shadow=False,
                 affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False)
    aq_level.post(st)


bring, _materials, level, still, live, _leave = S.steps(dress, {})


def materials(only=()):
    """only: of angler, comb, nanomia, rope, fish, gear, specks, lamp."""
    points()
    S.scalars["Gain"] = light()
    S._materials({"lamp": lamp, "angler": angler, "comb": comb, "nanomia": lambda: string("nanomia"), "rope": lambda: string("rope"), "fish": fish,
                  "gear": gear, "specks": specks}, only)
    if not only:
        S.wear()
    log("deep sea: Gain and the lamps' candela per unit of power", light())


# ---------------------------------------------------------------- a clip of the world's own recording (deep_sea_engine.py tape)

class Play:
    """The plug-in's part, for a clip made without the service: one actor an animal, put where the tape has it before each engine frame, its numbers
    set as the plug-in sets them, the frame before's in the second of each pair (or the upscaler smears it). Not the strings: they need the points
    texture. The same way as the cichlid's player (aq_cichlid.Play, read, not imported)."""

    def __init__(self):
        at = os.path.abspath(os.path.join(WORK, "..", "assets", S.view))
        with open(os.path.join(at, "tape.json")) as f:
            self.head = json.load(f)
        self.data = array.array("f")
        with open(os.path.join(at, "tape.bin"), "rb") as f:
            self.data.frombytes(f.read())
        self.who, self.wide, self.frames = self.head["who"], self.head["wide"], self.head["frames"]
        self.at, self.start, self.handle, self.parts, self.had = 0, 0, None, {}, {}

    def place(self, st):
        for i, w in enumerate(self.who):
            c = st.instanced("tape %d" % i, w["mesh"], [[0, 0, 0, 0, 0, 0, 1] + [0.0] * w["n"]], w["n"], mobility=unreal.ComponentMobility.MOVABLE,
                             affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False)
            c.get_owner().root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        self.find(st.acts.get_all_level_actors())
        self.pose(0)

    def find(self, actors):
        self.had, self.parts = {}, {int(str(a.get_actor_label())[5:]): (a, a.get_component_by_class(unreal.InstancedStaticMeshComponent))
                                    for a in actors if str(a.get_actor_label()).startswith("tape ")}

    def pose(self, frame):
        d, wide = self.data, self.wide
        n, prev = wide * len(self.who), max(frame - 1, 0)
        for i, (a, c) in self.parts.items():
            w, k, b = self.who[i], frame * n + i * wide, prev * n + i * wide
            s = d[k + 6]
            a.set_actor_transform(unreal.Transform(unreal.Vector(d[k], d[k + 1], d[k + 2]), aq_level.rot((d[k + 3], d[k + 4], d[k + 5])), unreal.Vector(s, s, s)), False, False)
            now = [d[(b if (j < 10 and j % 2) or (j >= 12 and (j - 12) % 2) else k) + 7 + j] for j in range(w["n"])]
            had = self.had.get(i, [None] * len(now))
            for j in range(len(now)):
                if now[j] != had[j]:                                       # never "mark the render state dirty" (aq_cichlid, 24 Dec: frayed outlines)
                    c.set_custom_data_value(0, j, now[j], False)
            self.had[i] = now

    def tick(self, dt):
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:
            if self.at:
                self.end()
            return
        if not self.at:
            self.find(unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor))
            log("deep sea: playing", len(self.parts), "animals")
        self.at += 1
        self.pose(min(self.start + self.at, self.frames - 1))

    def begin(self, start=0):
        self.end()
        self.at, self.start, self.handle = 0, start, unreal.register_slate_pre_tick_callback(self.tick)

    def end(self):
        if self.handle:
            unreal.unregister_slate_pre_tick_callback(self.handle)
            self.handle = None
            log("deep sea: played", self.at, "of", self.frames, "frames")


def film(screen="south-screen"):
    """The level with the tape's animals in it. They are not saved: what is on disk stays the level without animals."""
    level(screen)
    unreal._aq_deep_sea = Play()
    unreal._aq_deep_sea.place(aq_scene.Stage(S))


def clip(out, w, h, frames=600, start=0, **more):
    """The tape from its frame `start`, after its own warm frames (MRQ's warm-up plays them)."""
    p = unreal._aq_deep_sea
    p.begin(start)
    still(out, w, h, warmup=p.head["warm"], frames=frames, **more)


def leave():
    if getattr(unreal, "_aq_deep_sea", None):
        unreal._aq_deep_sea.end()
        unreal._aq_deep_sea = None
    _leave()
