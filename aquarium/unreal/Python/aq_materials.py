"""The aquarium's materials, from the HLSL in aquarium/unreal/Shaders and the numbers below."""
import os

import unreal
import aq_anemone
import aq_moray
import aq_sea
import aq_treeworm
import aq_watchman
import aq_waves
from aq_lib import MAT, MPC, PROJECT, ROOT, TEX, Graph, eal, ensure, instance, log, mel, save, setp

SM = unreal.MaterialShadingModel
WHITE, FLAT = TEX + "/T_White", TEX + "/T_Flat"

# The water. Colours are linear and in the picture's own light: 1.0 is a white card in the sun at the reef's crest.
LOOK = {
    # SURFACE_M, the height of the calm surface, is the scene's surface_y (build)
    "SIGMA": (0.300, 0.150, 0.130), "SIGMA_FOG": 0.130,       # loss per metre, red green blue; the fog carries the smallest
    # the water's own light, 0.6 of 24 Dec's: the depth from the water, not the exposure, so the sand's sun patches keep HDR's headroom (look/hdr-reef.md, 25 Dec)
    "VEIL_TOP": (0.0156, 0.120, 0.252), "VEIL_MID": (0.0078, 0.0312, 0.111), "VEIL_LOW": (0.0042, 0.0168, 0.066),
    "SHAFT_ALBEDO": (0.08, 0.60, 0.95),
    "LF_GAIN": 4.0,
    "SKY": 1.02, "REEF_LIGHT": 0.9,                                   # SKY 1.7 until 25 Dec: 0.6 of it, with the veil (look/hdr-reef.md)
    # the surface: how much lighter its mirror is than the water behind, how much steeper its waves look than they are, and the least spread of tilts within a glint;
    # the caustics' share of the sun on the reef; how bright a line has to be to make a beam, and the beam's strength
    "MIRROR": 1.25, "STEEP": 1.9, "GLINT_SOFT": 0.07, "CAUSTIC": 1.0, "RAY_FROM": 1.0, "RAY_GAIN": 1.6,
    "SNOW_BOX": (400.0, 400.0, 500.0), "SNOW_AT": (205.0, 0.0, 60.0), "SNOW_LIGHT": 0.9,
}
SURGE_DEFAULT = {"Surge0": (0.35, 0.94, 20.0, 0.001366), "Surge1": (0.0, 0.0, 0.0, 4.0)}


def text(v):
    return ", ".join("%.6g" % x for x in v) if isinstance(v, (tuple, list)) else "%.6g" % v


def code(names, look):
    out = []
    for n in ("aq",) + names:
        with open(os.path.join(PROJECT, "Shaders", n + ".hlsl"), encoding="utf-8") as f:
            out.append(f.read())
    s = "\n".join(out).replace("@WAVES@", aq_waves.hlsl()).replace("@RIPPLES@", aq_waves.ripples())
    for k, v in look.items():
        s = s.replace("@%s@" % k, text(v))
    if "@" in s:
        raise ValueError("unfilled token: " + s[s.index("@"):][:40])
    return s


def collection(sun):
    """MPC_Aquarium. The plug-in writes Surge0 (direction x y, amplitude cm, wavenumber rad/cm), Surge1 (phase, previous
    phase, current x y cm/s), Drift (how far the current has carried the specks, cm x y, and last frame), Water (clock s, 1 = use it; by default the clock is the engine's own), and with the lights
    themselves Sun (direction towards it under water, level 1 = clear), SunColor (the light's own, linear) and Sky (colour, level)."""
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in sun["colour"]]        # as the level sets it
    m = ensure("MPC_Aquarium", ROOT, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    for prop, cls, want in (
            ("vector_parameters", unreal.CollectionVectorParameter, {**SURGE_DEFAULT, "Water": (0, 0, 0, 0), "Drift": (0, 0, 0, 0), "Sun": (*sun["to_sun"], 1.0), "SunColor": (*linear, 1.0), "Sky": (1.0, 1.0, 1.0, 1.0)}),
            ("scalar_parameters", unreal.CollectionScalarParameter, {"Caustics": 1.0, "Rays": 1.0, "Snow": 1.0})):
        have = list(m.get_editor_property(prop))
        have = [p for p in have if str(p.get_editor_property("parameter_name")) in want]
        names = {str(p.get_editor_property("parameter_name")) for p in have}
        for k, v in want.items():
            if k not in names:
                have.append(setp(cls(), parameter_name=k, default_value=unreal.LinearColor(*v) if isinstance(v, tuple) else v))
        m.set_editor_property(prop, have)
    save(m)


class Aq(Graph):
    """A graph with the inputs our shaders share."""

    def shader(self, name, files, look, inputs, ret=3, outs=()):
        """A Custom node of ours: the shared code, then the files. All of them see the one sun and sky."""
        return self.custom(name, code(files, look), {"Sun": self.mpc("Sun"), "Sky": self.mpc("Sky"), **inputs}, ret, outs)

    def sea(self, name, files, look, maps, inputs, ret=3, outs=()):
        """The same, and it reads these maps of the sea."""
        return aq_sea.include(self.shader(name, files, look, {**aq_sea.inputs(self, *maps), **inputs}, ret, outs), any(m.startswith("Wa") for m in maps))

    def place(self):
        return {"WP": self.once("WorldPosition"), "Cam": self.once("CameraPositionWS"),
                "Fwd": self.raw("Fwd", "return ResolvedView.ViewForward;", 3), "Near": self.raw("Near", "return ResolvedView.NearPlane;", 1)}

    def raw(self, name, body, width):
        if name not in self.shared:
            self.shared[name] = self.custom(name, body, {}, width)
        return self.shared[name]

    def clock(self):
        if "clock" not in self.shared:
            self.shared["clock"] = self.custom("water clock", "return W.y > 0.5 ? W.x : T;",
                                               {"W": self.mpc("Water"), "T": self.once("Time")}, 1)
        return self.shared["clock"]

    def was(self, now, before):
        """`now` this frame, `before` in the pass that works out where things were last frame."""
        s = self.node("PreviousFrameSwitch")
        self.wire(now, "", s, "Current Frame")
        self.wire(before, "", s, "Previous Frame")
        return s

    def swell(self):
        if "swell" not in self.shared:
            i = {"S1": self.mpc("Surge1")}
            self.shared["swell"] = self.was(self.custom("swell now", "return S1.x;", i, 1), self.custom("swell before", "return S1.y;", i, 1))
        return self.shared["swell"]

    def current(self):
        return self.raw_from("current", "return S1.zw;", {"S1": self.mpc("Surge1")}, 2)

    def raw_from(self, name, body, inputs, width):
        if name not in self.shared:
            self.shared[name] = self.custom(name, body, inputs, width)
        return self.shared[name]

    def own(self, i, default=0.0):
        return self.once("PerInstanceCustomData", data_index=i, const_default_value=default)


def reef(name, shader, look, model=SM.MSM_DEFAULT_LIT, sway=False, two_sided=False, tex=None, detail="T_Polyps"):
    """One reef material. tex: its colour and normal textures; none given = a scanned coral, which has one map for both (coral_maps.py)."""
    g = Aq(name, shading_model=model, two_sided=two_sided, tangent_space_normal=False, used_with_instanced_static_meshes=True,
           used_with_nanite=True)
    wp = g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    rand = g.vertex(g.node("PerInstanceRandom"))
    own = g.vertex(g.custom("instance tissue", "return float4(R, G, B, D);", {"R": g.own(0, 1.0), "G": g.own(1, 1.0), "B": g.own(2, 1.0), "D": g.own(6)}, 4))
    accent = g.vertex(g.custom("instance accent", "return float4(R, G, B, 0);", {"R": g.own(3, 0.4), "G": g.own(4, 0.35), "B": g.own(5, 0.25)}, 4))
    ins = {**g.place(), "WP": wp, "Time": g.clock(), "Rand": rand, "Own": own, "Accent": accent, "VC": g.vertex_colour(), "UV": g.node("TextureCoordinate"),
           **({"BaseTex": g.texture("BaseTex", tex[0]), "NormalTex": g.texture("NormalTex", tex[1], "NORMAL")} if tex
              else {"MapTex": g.texture("MapTex", TEX + "/T_Plain", "LINEAR_COLOR")}),
           "DetailTex": g.texture("DetailTex", TEX + "/" + detail, "LINEAR_COLOR"),
           "NoiseTex": g.texture("NoiseTex", TEX + "/T_Noise", "LINEAR_COLOR"), "Fringe": g.scalar("Fringe", 0.55)}
    for n, v in (("Tissue", (1, 1, 1, 1)), ("Polyp", (12, 0.5, 0.35, 0)), ("Look", (1, 0.3, 0.1, 0.02))):
        ins[n] = g.vector(n, v)
    c = g.sea(shader, ("reef_common",) + ((("coral_model" if tex else "coral_scan"),) if shader == "coral" else ()) + (shader, "reef_end"), look, ("Caustic",), ins, 3,
                 [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Sss", 3), ("Glow", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"),
                      ("Ao", "AMBIENT_OCCLUSION"), ("Glow", "EMISSIVE_COLOR")):
        g.to(c, out, prop)
    if model != SM.MSM_DEFAULT_LIT:
        g.to(c, "Sss", "SUBSURFACE_COLOR")
        if model == SM.MSM_SUBSURFACE:
            g.to(g.scalar("Opacity", 0.55), "", "OPACITY")
    if sway:
        up = g.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                    transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.wire(g.custom("own height", "return float3(0, 0, max(LP.z, 0));", {"LP": g.node("LocalPosition")}, 3), "", up, "")
        height = g.custom("height", "return length(Up);", {"Up": up}, 1)
        s = g.shader("sway", ("sway",), look,
                     {"WP": wp, "Height": height,
                      "R": (g.once("VertexColor"), "R"), "S0": g.mpc("Surge0"), "PhaseNow": g.swell(), "Current": g.current(),
                      "Bend": g.vector("Bend", (0.14, 0.6, 0.3, 0)), "Rand": g.node("PerInstanceRandom")}, 3)
        g.to(s, "", "WORLD_POSITION_OFFSET")
        setp(g.m, max_world_position_offset_displacement=30.0)
    return g.done()


def fish(look):
    g = Aq("M_Fish", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, tangent_space_normal=False,
           used_with_instanced_static_meshes=True, used_with_nanite=True)
    pair = {n: g.was(g.own(2 * i), g.own(2 * i + 1)) for i, n in enumerate(("Phase", "Amp", "Bend", "Pect", "Pamp"))}
    pair["K"] = g.custom("spine", "return float3(A, B, C);", {x: g.was(g.own(12 + 2 * i), g.own(13 + 2 * i)) for i, x in enumerate("ABC")}, 3)
    vc = g.once("VertexColor")
    move = g.shader("swim", ("fish_move",), look,
                    {"LP": g.node("LocalPosition"), "VC": (vc, "RGB"), **pair, "Wave": g.vector("Wave", (0.025, -0.065, 0.14, 1.075)),
                     "Fin": g.vector("Fin", (0.8, 0.35, 0, 0)), "Crest": g.vector("Crest", (0, 0, 0, 0))}, 3, [("Turn", 1)])
    tr = g.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.wire(move, "return", tr, "")
    g.to(tr, "", "WORLD_POSITION_OFFSET")
    back = g.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                  transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.wire(g.node("Constant3Vector", constant=unreal.LinearColor(0, 0, 1, 0)), "", back, "")
    turned = g.node("AppendVector")
    g.wire(back, "", turned, "A")
    g.wire(move, "Turn", turned, "B")
    c = g.shader("skin", ("fish_skin",), look,
                 {**g.place(), "UV": g.node("TextureCoordinate"), "VC": (vc, "RGB"), "BaseTex": g.texture("BaseTex", WHITE),
                  "NormalTex": g.texture("NormalTex", FLAT, "NORMAL"), "OrmTex": g.texture("OrmTex", WHITE, "LINEAR_COLOR"),
                  "UpTurn": g.vertex(turned), "LP": g.vertex(g.node("LocalPosition")), "Seed": g.vertex(g.own(10)), "Sheen": g.vector("Sheen", (1.0, 0.22, 0.6, 1.0))}, 3,
                 [("Nrm", 3), ("Rough", 1), ("Metal", 1), ("Spec", 1), ("Sss", 3), ("Glow", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Metal", "METALLIC"), ("Spec", "SPECULAR"), ("Glow", "EMISSIVE_COLOR"),
                      ("Sss", "SUBSURFACE_COLOR")):
        g.to(c, out, prop)
    setp(g.m, max_world_position_offset_displacement=100.0)      # cm; no species may ask more (species.json wpo_cm: the shark's 95)
    return g.done()


def sun_light(look):
    g = Aq("L_Sun", material_domain=unreal.MaterialDomain.MD_LIGHT_FUNCTION)
    c = g.sea("sun", ("sun_light",), look, ("Caustic", "Wake"), {"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS"),
                 "Caustics": g.mpc("Caustics"), "Rays": g.mpc("Rays")}, 3)
    g.to(c, "", "EMISSIVE_COLOR")
    return g.done()


def surface(look, name, fine):
    """The sea seen from below. fine: the close-meshed sheet that lies about a boat, for its waterline; a point when there is no boat."""
    look = {**look, "FINE": fine}
    g = Aq(name, shading_model=SM.MSM_UNLIT, two_sided=True, has_pixel_animation=True)             # its glints move otherwise than it does
    own = g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    wave = {"Own": own, "Hub": g.node("Constant3Vector", constant=unreal.LinearColor(*aq_sea.HUB)), "S0": g.mpc("Surge0"), "Phase": g.swell()}
    moves, calms = [], []
    for m, w in (("Move", "Wake"), ("MoveBefore", "WakeBefore")):
        maps = {"SeaMove": aq_sea.inputs(g, m)["Sea" + m], "SeaWake": aq_sea.inputs(g, w)["Sea" + w]}
        calm = aq_sea.include(g.custom("about the boat " + w, "FSMBoat b = SMWakeBoat(SeaWake); float2 q = Own.xy * 0.01 * b.Here;\n"
                                       "return float3((b.At + q.x * b.Ahead + q.y * float2(-b.Ahead.y, b.Ahead.x)) * 100, Own.z);",
                                       {"Own": own, "SeaWake": maps["SeaWake"]}, 3), True) if fine else own
        calms.append(calm)
        moves.append(aq_sea.include(g.shader("waves " + m, ("surface_move",), look, {**maps, "Calm": calm, **wave}, 3), True))
    g.to(g.was(*moves), "", "WORLD_POSITION_OFFSET")
    g.to(g.sea("surface", ("surface",), look, ("Move", "Slope", "Wake", "Wash"),
               {**g.place(), "Calm": g.vertex(calms[0]) if fine else own, "S0": g.mpc("Surge0"), "Phase": g.swell(), "SunColor": g.mpc("SunColor")}, 3), "", "EMISSIVE_COLOR")
    return g.done()


def wash(look):
    """The bubbles that a boat's propeller leaves, as one upright sheet along its trail."""
    g = Aq("M_Wash", shading_model=SM.MSM_UNLIT, two_sided=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, has_pixel_animation=True,
           compute_fog_per_pixel=True)
    own = g.node("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    m = g.sea("stand", ("wash_move",), look, ("Wake",), {"Own": own}, 3, [("At", 2)])
    g.to(g.custom("offset", "return To - Own;", {"To": (m, "return"), "Own": own}, 3), "", "WORLD_POSITION_OFFSET")
    c = g.sea("bubbles", ("wash",), look, ("Wash", "Wake"), {**g.place(), "At": g.vertex(m, "At"), "SunColor": g.mpc("SunColor"),
              "Depth": g.once("SceneDepth"), "Own": g.once("PixelDepth")}, 3, [("Cover", 1)])
    g.to(c, "return", "EMISSIVE_COLOR")
    g.to(c, "Cover", "OPACITY")
    return g.done()


def boat(look):
    g = Aq("M_Boat", tangent_space_normal=False, two_sided=True, used_with_instanced_static_meshes=True)
    vc = (g.once("VertexColor"), "RGB")
    now = aq_sea.inputs(g, "Wake")["SeaWake"]
    moves = [aq_sea.include(g.shader("ride " + m, ("boat_move",), look, {"LP": g.node("LocalPosition"), "VC": vc, "Clock": g.clock(),
                                     "SeaWake": aq_sea.inputs(g, m)["Sea" + m], "NowWake": now}, 3), True) for m in ("Wake", "WakeBefore")]
    tr = g.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.wire(g.was(*moves), "", tr, "")
    g.to(tr, "", "WORLD_POSITION_OFFSET")
    c = g.sea("skin", ("boat",), look, ("Move", "Wake"),
              {**g.place(), "UV": g.node("TextureCoordinate"), "VC": vc, "BaseTex": g.texture("BaseTex", WHITE),
               "NormalTex": g.texture("NormalTex", FLAT, "NORMAL"), "OrmTex": g.texture("OrmTex", WHITE, "LINEAR_COLOR"),
               "S0": g.mpc("Surge0"), "Phase": g.swell(), "Bright": g.vector("Bright", (0.4, 0.0, 0, 0))}, 3,
              [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1), ("Glow", 3)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION"),
                      ("Glow", "EMISSIVE_COLOR")):
        g.to(c, out, prop)
    setp(g.m, max_world_position_offset_displacement=100.0)
    return g.done()


def water(look):
    g = Aq("M_WaterVolume", material_domain=unreal.MaterialDomain.MD_VOLUME, blend_mode=unreal.BlendMode.BLEND_ADDITIVE)
    c = g.sea("water", ("water_volume",), look, ("Wake",), {**g.place(), "SunColor": g.mpc("SunColor")}, 3, [("Albedo", 3)])
    g.to(c, "return", "EMISSIVE_COLOR")
    g.to(c, "Albedo", "BASE_COLOR")
    g.to(g.node("Constant", r=look["SIGMA_FOG"]), "", "SUBSURFACE_COLOR")
    out = {"volume": g.done()}
    g = Aq("M_Backdrop", shading_model=SM.MSM_UNLIT, two_sided=True)
    g.to(g.shader("backdrop", ("backdrop",), look, {"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS")}, 3), "", "EMISSIVE_COLOR")
    out["backdrop"] = g.done()
    out["surface"], out["near"] = surface(look, "M_Surface", 0), surface(look, "M_SurfaceNear", 1)
    out["wash"] = wash(look)
    g = Aq("M_Snow", shading_model=SM.MSM_UNLIT, two_sided=True, blend_mode=unreal.BlendMode.BLEND_ADDITIVE)
    uv = g.node("TextureCoordinate")
    pl = g.place()
    m = g.shader("drift", ("snow_move",), look,
                 {"UV": uv, "VC": g.vertex_colour(), "Time": g.clock(), "S0": g.mpc("Surge0"), "PhaseNow": g.swell(),
                  "Drift": g.mpc("Drift"), "Cam": pl["Cam"], "Right": g.raw("Right", "return ResolvedView.ViewRight;", 3),
                  "Up": g.raw("Up", "return ResolvedView.ViewUp;", 3), "Near": pl["Near"],
                  "Px": g.raw("Px", "return ResolvedView.ClipToView[1][1] * ResolvedView.ViewSizeAndInvSize.w;", 1)}, 3, [("Light", 1)])
    off = g.custom("offset", "return To - WP;", {"To": (m, "return"), "WP": g.node("WorldPosition",
                   world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)}, 3)
    g.to(off, "", "WORLD_POSITION_OFFSET")
    lit = g.sea("speck", ("snow_light",), look, ("Caustic",), {**pl, "UV": uv, "Light": g.vertex(m, "Light"), "Snow": g.mpc("Snow")}, 3)
    g.to(lit, "", "EMISSIVE_COLOR")
    out["snow"] = g.done()
    return out


def build(sc, only=None):
    """Every master material (or those named in `only`), then an instance for each coral and fish the scene names."""
    look = {**LOOK, "SURFACE_M": sc["surface_y"], **sc.get("look", {})}
    look = {k: tuple(v) if isinstance(v, list) else v for k, v in look.items()}
    collection(sc["sun"])
    aq_sea.assets()
    want = lambda k: not only or k in only
    ground = lambda k: (TEX + "/T_%sColor" % k, TEX + "/T_%sNormal" % k)
    if want("water"):
        water(look)
    elif want("wash"):                  # one of the water's, by itself
        wash(look)
    if want("sun"):
        sun_light(look)
    if want("reef"):
        reef("M_Rock", "rock", look, tex=ground("Rock"), detail="T_Rough")
        reef("M_Sand", "sand", look, tex=ground("Sand"))
        reef("M_Coral", "coral", look, model=SM.MSM_SUBSURFACE)
    if want("reef") or want("soft"):
        reef("M_CoralSoft", "coral", look, model=SM.MSM_SUBSURFACE, sway=True, tex=(WHITE, FLAT))
        reef("M_CoralThin", "coral", look, model=SM.MSM_TWO_SIDED_FOLIAGE, sway=True, two_sided=True, tex=(WHITE, FLAT))
    if want("fish"):
        fish(look)
    if want("boat"):
        boat(look)
    if want("anemone"):
        aq_anemone.anemone(Aq, look)
    if want("moray"):
        aq_moray.moray(Aq, look)
    if want("treeworm"):
        aq_treeworm.worm(Aq, look)
    if want("watchman"):
        aq_watchman.watchman(Aq, look)
    if want("instances") or not only:
        instances(sc)
    log("materials built", sorted(only) if only else "all")


def instances(sc):
    for name, m in sc["meshes"].items():
        sm = eal.load_asset("%s/%s/%s" % (ROOT, m["folder"], name))
        if sm is None:
            log("FAILED no mesh", name)
            continue
        mat = m["material"]
        parent = eal.load_asset(MAT + "/" + mat["parent"])
        if parent is None:
            log("no material", mat["parent"], "yet, for", name)
            continue
        mi = parent
        if mat.get("textures") or mat.get("vectors") or mat.get("scalars"):
            if eal.does_asset_exist(MAT + "/Inst/MI_" + name):       # a texture it no longer uses would stay in memory
                mel.clear_all_material_instance_parameters(eal.load_asset(MAT + "/Inst/MI_" + name))
            mi = instance("MI_" + name, parent, mat.get("scalars"), mat.get("vectors"),
                          {k: TEX + "/" + v for k, v in mat.get("textures", {}).items()})
        slots = [i for i in range(len(sm.static_materials)) if sm.get_material(i) != mi]
        for i in slots:
            sm.set_material(i, mi)
        if slots:
            save(sm)
