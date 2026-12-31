"""The sea (or a big pool in daylight) for any scene but the reef, all of it from the `water` block of the scene's file: its colour and what it takes with
distance, the haze, the surface from below, the sun, shafts, the moving light on whatever is in it, and drifting specks. How to use it, and what every number
is: aquarium/handover/platform/open-water.md.

    S = aq_scene.Scene("Kelp")
    W = aq_open_water.Water(S)                                # reads S.file["water"]
    W.wet(g, BASE_COLOR=(c, "return"))                        # a thing's material takes the water: this instead of g.outputs
    W.dress(st)                                               # in dress(st, screen)
    S.steps(dress, {**W.materials, "blade": blade})

The waves are the plug-in's (SMSea: one sea, drawn once a frame for the surface, the caustics and the shafts together), read through its own maps. Everything
made here goes into the scene's own folder; the reef's collection is read (the plug-in writes sun, sky, swell and clock into it, whatever scene runs) and never
changed. The formulas are in Shaders/open_water*.hlsl; aquarium/tools/open_water.py draws them on the processor.

At the foot: a level of its own, /Game/Aquarium/OpenWater, with nothing in it but water, to judge any `water` block by (scene/open-water.json)."""
import math
import os

import unreal
import aq_level
import aq_quality
import aq_scene
import aq_sea
from aq_lib import MPC, PROJECT, ROOT, eal, log, setp
from aq_scene import number

SM = unreal.MaterialShadingModel
THIN = 0.05                 # With Lumen the fog also scatters the light from all round, whatever the skylight's own setting says, and that alone made the water a milky 0.3
                            # (measured, 24 Dec). So the water scatters this little and the sun's beams are that much stronger: the same shafts, hardly any veil
LOOP_S = 3000.0             # the plug-in's water clock starts again after this
# What a `water` block may leave out. Every name is explained in open-water.md
DEFAULTS = {
    "swell": [], "tide": [0.0, 0.0], "neutral": 0.0,
    "haze": {"level": [0.01, 0.08, 0.12], "up": [1.5, 1.5, 1.2], "side": 0.3, "glow": [0.0, 0.0, 0.0], "glow_tight": 6.0},
    "down": [0.25, 0.06, 0.06],
    "sun": {"up": 60.0, "to": 0.0, "colour": [1.0, 0.97, 0.93], "strength": 2.3},
    "above": {"horizon": [0.23, 0.32, 0.37], "zenith": [2.0, 2.75, 3.2], "sun": 1.7, "window": 1.0},      # window: times what is seen through the surface only
    "surface_look": {"steep": 1.9, "soft": 0.07, "mirror": 1.25},
    "caustics": {"much": 1.0, "fade_m": 25.0},
    "shafts": {"colour": [0.08, 0.60, 0.95], "from": 1.0, "gain": 1.6, "fine_m": 0.09, "strength": 3.4, "forward": 0.55},
    "specks": {"box": [4.0, 4.0, 5.0], "at": [2.05, 0.0, 0.6], "size_mm": [0.22, 0.67], "few": 3.0, "sink_mm_s": 10.0, "stray_mm_s": 10.0, "colour": [0.76, 0.85, 0.9]},
    "ambient": 0.30, "far": 45.0, "exposure": aq_quality.EXPOSURE, "bloom": 0.25, "sea": {},
    # the sky light's lower half instead of the map's own: black in open sea, the bed's colour at a few percent over sand (aq_level.FILL_BELOW);
    # and the sun's light back off the bed (Lumen) (aquarium/handover/platform/look/light.md)
    "below": [0.0, 0.0, 0.0], "bounce": 0.5,
}
FINE = "r.VolumetricFog.LightFunction.DirectionalLightSupersampleScale"      # the sheet on which the engine draws the shafts' pattern: at 4 a dot of it is a third of a metre wide
SEA = {"wind": "sm.Sea.Wind", "direction": "sm.Sea.Direction", "fetch": "sm.Sea.Fetch", "chop": "sm.Sea.Chop", "gust": "sm.Sea.Gust", "swell": "sm.Sea.Swell", "wander": "sm.Sea.Wander"}


def linear(colour):
    """A light's colour as the engine keeps it (the level gives it as a screen colour)."""
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in colour]


def whole(water):
    """The block with everything in it that it left out."""
    out = {**DEFAULTS, **water}
    for k, v in DEFAULTS.items():
        if isinstance(v, dict) and k in water and water[k] is None:              # "specks": null
            continue
        if isinstance(v, dict):
            strange = set(water.get(k) or {}) - set(v) - set(SEA)
            if strange:
                raise ValueError("water.%s: no such number: %s" % (k, ", ".join(sorted(strange))))
            out[k] = {**v, **(water.get(k) or {})}
    for k in ("surface", "bed", "loss"):
        if k not in out:
            raise ValueError("the scene's water has no `%s`" % k)
    return out


def to_sun(sun):
    """Towards the sun, under water, in Unreal's axes."""
    e, a = math.radians(sun["up"]), math.radians(sun["to"])
    return math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)


def trains(water):
    """The swell as the shader's TRAIN lines (metres). The same as aquarium/service/world/flow.py's trains(), which this Python cannot import."""
    out = []
    for travel, period, length, heading, phase in water["swell"]:
        turns = round(LOOP_S / period)
        if abs(LOOP_S / turns - period) > 1e-3 * period:
            raise ValueError("a swell of %g s jumps when the plug-in's clock starts again: give %.6g" % (period, LOOP_S / turns))
        q, h = 2 * math.pi / length, math.radians(heading)
        out.append("TRAIN(%s)" % ", ".join("%.8f" % v for v in (q * math.sin(h), q * math.cos(h), 2 * math.pi * turns / LOOP_S, phase + math.pi / 2, travel)))
    return "\n".join(out)


def numbers(water):
    """What stands at the @OW_NAMES@ of the shaders."""
    w = whole(water)
    hz, sh, sp, look = w["haze"], w["shafts"], w["specks"] or DEFAULTS["specks"], w["surface_look"]
    deep = w["surface"] - w["bed"]
    mm = lambda v: [0.1 * x for x in v]                                                       # noqa: E731  to cm
    return {
        "SURFACE": float(w["surface"]), "BED": float(w["bed"]), "LOSS": w["loss"], "FOG": float(min(w["loss"])), "NEUTRAL": float(w["neutral"]),
        "HAZE": hz["level"], "UP": hz["up"], "SIDE": float(hz["side"]), "GLOW": hz["glow"], "GLOW_TIGHT": float(hz["glow_tight"]),
        "DOWN": w["down"], "DOWN_GREY": float(min(w["down"])), "FAR": float(w["far"]),
        "HORIZON": w["above"]["horizon"], "ZENITH": w["above"]["zenith"], "SUN": float(w["above"]["sun"]), "WINDOW": float(w["above"]["window"]),
        "STEEP": float(look["steep"]), "SOFT": float(look["soft"]), "MIRROR": float(look["mirror"]),
        "AMBIENT": float(w["ambient"]), "SUNLIGHT": [w["sun"]["strength"] * c for c in linear(w["sun"]["colour"])],
        "FLOOR": w.get("floor") or [0.0, 0.0, 0.0],
        "CAUSTIC": float(w["caustics"]["much"]), "CAUSTIC_FADE": float(w["caustics"]["fade_m"]), "IS_DEEP": int(deep > 3.0), "DEEP_MEAN": 1.06,
        "SHAFT": [THIN * c for c in sh["colour"]], "RAY_FROM": float(sh["from"]), "RAY_GAIN": float(sh["gain"]), "RAY_FINE": float(sh["fine_m"]), "CARRIED": 4.0,
        "SPECK_BOX": [100.0 * v for v in sp["box"]], "SPECK_AT": [100.0 * v for v in sp["at"]], "SPECK_SIZE": mm(sp["size_mm"]), "SPECK_FEW": float(sp["few"]),
        "SPECK_SINK": 0.1 * sp["sink_mm_s"], "SPECK_STRAY": 0.1 * sp["stray_mm_s"], "SPECK_COLOUR": sp["colour"],
        "SPECK_TIDE": [-100.0 * w["tide"][1], 100.0 * w["tide"][0], 0.0], "TRAINS": trains(w),
    }


class Water:
    """One scene's water. `S`: its aq_scene.Scene. water: the block, if not the scene file's own. above: a shader file of the scene's own, the body of
    `float3 above(float3 dir, float2 at)`: what is seen over the surface (a zoo's rocks and sky). Two more places in the surface's own shader, each a shader file of the scene's:
    ripple: adds to the slope `sl` at `p` (m): the rings round a bird; mirror: changes `mirror`, the picture along `r` from `p`: a floating hull's double.
    surface_inputs: a function g -> {name: node} of what those two read besides.
    storm: {"from": 1.6, "to": 6.0}: this water can have a storm (ow.storm, 0..1), from when the swell is `from` times the scene's own first train until it is
    `to` times it (the breeze makes it so, service/breeze.py; a scene's day file has its wind), or as the scene's collection's `Storm` says, whichever is more
    (a still's): the scene's Scene(..., scalars={"Storm": 0.0}). Without one, ow.storm is 0 and nothing of it is compiled.
    gold: {"from": 0.8, "to": 0.35}: a low sun's colour shows in the window, the glints and the shafts near it (ow.gold), as the sun's colour (SunColor) has less
    blue to its red than `from` (none: the level's own sun is 0.85) to all of it at `to`. Without it ow.gold is nothing and none of it is compiled."""

    def __init__(self, S, water=None, above="open_water_above", ripple=None, mirror=None, surface_inputs=None, storm=None, gold=None):
        self.S, self._given, self._above, self._ripple, self._mirror, self._more = S, water, above, ripple, mirror, surface_inputs
        self.storm, self.gold = storm, gold
        self.materials = {"water": self._volume, "backdrop": self._backdrop, "surface": self._surface, "sun": self._sun, "specks": self._specks}

    @property
    def water(self):
        return whole(self._given or self.S.file["water"])

    @property
    def daylight_map(self):
        return "T_%s_Ambient" % self.S.name

    @property
    def cvars(self):
        """The plug-in's sea for a still; live, the breeze says it (service/breeze.py)."""
        return {FINE: 12.0, **{SEA[k]: float(v) for k, v in self.water["sea"].items()}}

    # ---- the shaders' text
    def _read(self, name):
        with open(os.path.join(PROJECT, "Shaders", name + ".hlsl"), encoding="utf-8") as f:
            return f.read()

    def code(self, *files, sea=False, more="", **own):
        """`ow` (Shaders/open_water.hlsl) with this scene's numbers, then these shader files (or `more`, a text). sea: with ow.caustic."""
        s = "\n".join([self._read("open_water")] + [self._read(f) for f in files] + ([more] if more else []))
        s = s.replace("@OW_ABOVE@", self._read(self._above)).replace("@OW_SEA@", self._read("open_water_caustic") if sea else "")
        s = s.replace("@OW_STORM_SET@", "ow.storm = Storm;" if self.storm else "ow.storm = 0.0;").replace("@OW_STORMY@", "1" if self.storm else "0")
        s = s.replace("@OW_GOLD_SET@", "ow.gold = Gold;" if self.gold else "ow.gold = float4(1, 1, 1, 0);").replace("@OW_GOLDEN@", "1" if self.gold else "0")
        for at, name in (("@OW_RIPPLE@", self._ripple), ("@OW_MIRRORED@", self._mirror)):
            s = s.replace(at, self._read(name) if name else "")
        for k, v in numbers(self.water).items():
            s = s.replace("@OW_%s@" % k, number(v))
        for k, v in own.items():
            s = s.replace("@%s@" % k, number(v))
        if "@" in s:
            raise ValueError("not filled in: " + s[s.index("@"):][:40])
        return s

    # ---- what the plug-in says, or this scene's own numbers while it says nothing (a still)
    def _told(self, g, name):
        return g.once("CollectionParameter", collection=eal.load_asset(MPC), parameter_name=name)

    def _live(self, g, name, own):
        key = "ow " + name
        if key not in g.shared:
            g.shared[key] = g.custom(key, "return W.y > 0.5 ? Told : float4(%s);" % number([float(v) for v in own]), {"W": self._told(g, "Water"), "Told": self._told(g, name)}, 4)
        return g.shared[key]

    def light(self, g):
        """Sun, Sky, Clock: what `ow` itself reads."""
        w = self.water
        if "ow clock" not in g.shared:
            g.shared["ow clock"] = g.custom("ow clock", "return W.y > 0.5 ? W.x : T;", {"W": self._told(g, "Water"), "T": g.once("Time")}, 1)
        out = {"Sun": self._live(g, "Sun", (*to_sun(w["sun"]), 1.0)), "Sky": self._live(g, "Sky", (1.0, 1.0, 1.0, 1.0)), "Clock": g.shared["ow clock"]}
        if self.storm:
            if "ow storm" not in g.shared:
                a0 = 100.0 * w["swell"][0][0] if w["swell"] else 0.0          # cm, as the plug-in writes it into Surge0.z
                body = ("float a = %s; float s = max(Own, W.y > 0.5 && a > 0 ? saturate((S0.z / max(a, 1e-3) - %s) / %s) : 0.0); return s * s * (3 - 2 * s);"
                        % (number(a0), number(float(self.storm["from"])), number(float(self.storm["to"] - self.storm["from"]))))
                g.shared["ow storm"] = g.custom("ow storm", body, {"W": self._told(g, "Water"), "S0": self._told(g, "Surge0"), "Own": g.mpc("Storm")}, 1)
            out["Storm"] = g.shared["ow storm"]
        if self.gold:
            if "ow gold" not in g.shared:
                body = ("float3 c = max(C.rgb, 1e-4); float k = saturate((%s - c.b / c.r) / %s); c = pow(c, 1.6); float l = dot(c, float3(0.2126, 0.7152, 0.0722)); "
                        "return float4(min(c / max(l, 1e-4), 2.5), k * k * (3 - 2 * k));"
                        % (number(float(self.gold["from"])), number(float(self.gold["from"] - self.gold["to"]))))
                g.shared["ow gold"] = g.custom("ow gold", body, {"C": self._live(g, "SunColor", (*linear(w["sun"]["colour"]), 1.0))}, 4)
            out["Gold"] = g.shared["ow gold"]
        return out

    def clock(self, g):
        """The water's clock for what moves a vertex: this frame's, and the last one's in the pass that works out where things were."""
        if "ow clock pair" not in g.shared:
            now = self.light(g)["Clock"]
            t = self.water["swell"]
            # the time that has passed is in the first train's phase, now and before (Surge1); without one, a sixtieth. With no plug-in (a still, a clip) T is the
            # engine's own clock, and in that pass the engine gives the frame before's by itself (HLSLMaterialTranslator::GameTime): nothing to take off
            body = "float d = Was.x - Was.y; return T - (W.y > 0.5 ? %s : 0);" % (
                "(d - 6.2831853 * floor(d / 6.2831853)) / %.8f" % (2 * math.pi / t[0][1]) if t else "0.016667")
            before = g.custom("ow clock before", body, {"T": now, "W": self._told(g, "Water"), "Was": self._told(g, "Surge1")}, 1)
            g.shared["ow clock pair"] = g.was(now, before)
        return g.shared["ow clock pair"]

    def custom(self, g, name, files, inputs, ret=3, outs=(), sea=(), more="", **own):
        """A Custom node of the scene's own with `ow` in front of its text. files: shader files (a name or several); more: a text instead or after them.
        sea: maps of the plug-in's sea it reads, of Move MoveBefore Slope Caustic; with Caustic and Slope it may call ow.caustic(...)."""
        files = (files,) if isinstance(files, str) else tuple(files)
        c = g.custom(name, self.code(*files, sea="Caustic" in sea, more=more, **own), {**self.light(g), **(aq_sea.inputs(g, *sea) if sea else {}), **inputs}, ret, outs)
        return aq_sea.include(c) if sea else c

    def wet(self, g, **pins):
        """Wires a thing's colours to its material as this water shows them: wet(g, BASE_COLOR=(c, "return"), SUBSURFACE_COLOR=(c, "Sss")). The haze over it is the
        engine's fog, and the moving light the sun's own: neither needs anything here. EMISSIVE_COLOR is taken as light of its own (no daylight to lose)."""
        for pin, src in pins.items():
            lit = 0.0 if pin == "EMISSIVE_COLOR" else 1.0
            c = self.custom(g, "wet " + pin.lower(), "open_water_wet", {**g.place(), "C": src, "Lit": g.once("Constant", r=lit)}, 3)
            g.to(c, "", pin)

    def fish(self, g):
        """For aq_scene_fish.fish(S, name, water=W.fish): the shared code and its inputs; the fish's shader finds the water under the name `aq`."""
        return {"code": self.code(more="OpenWater aq = ow;"), "inputs": self.light(g)}

    # ---- its materials
    def _volume(self):
        g = self.S.graph("WaterVolume", material_domain=unreal.MaterialDomain.MD_VOLUME, blend_mode=unreal.BlendMode.BLEND_ADDITIVE)
        c = self.custom(g, "water", "open_water_volume", g.place(), 3, [("Albedo", 3)], sea=("Caustic", "Slope") if self.storm else ())      # a storm's clouds of air go under the sea's white water
        g.outputs(c, EMISSIVE_COLOR="return", BASE_COLOR="Albedo")
        g.to(g.node("Constant", r=float(min(self.water["loss"]))), "", "SUBSURFACE_COLOR")
        g.done()

    def _unlit(self, name, **props):
        return self.S.graph(name, shading_model=SM.MSM_UNLIT, two_sided=True, used_with_nanite=False, used_with_instanced_static_meshes=False, **props)

    def _backdrop(self):
        g = self._unlit("WaterBackdrop")
        g.to(self.custom(g, "backdrop", "open_water_backdrop", g.place(), 3), "", "EMISSIVE_COLOR")
        g.done()

    def _surface(self):
        g = self._unlit("WaterSurface", has_pixel_animation=True)                 # its glints move otherwise than it does
        s1 = self._told(g, "Surge1")
        phase = g.was(g.custom("swell now", "return S1.x;", {"S1": s1}, 1), g.custom("swell before", "return S1.y;", {"S1": s1}, 1))
        wave = {"Calm": g.calm(), "S0": self._told(g, "Surge0"), "Phase": phase}
        hub = g.node("Constant3Vector", constant=unreal.LinearColor(*aq_sea.HUB))
        move = self._read("open_water_surface_move")
        now, before = (aq_sea.include(g.custom("waves " + m, move, {"SeaMove": aq_sea.inputs(g, m)["Sea" + m], "Hub": hub, **wave}, 3)) for m in ("Move", "MoveBefore"))
        g.moved(g.was(now, before), 300)
        c = self.custom(g, "surface", "open_water_surface", {**g.place(), **wave, "SunColor": self._live(g, "SunColor", (*linear(self.water["sun"]["colour"]), 1.0)),
                                                                     **(self._more(g) if self._more else {})}, 3, sea=("Move", "Slope"))
        g.to(c, "", "EMISSIVE_COLOR")
        g.done()

    def _sun(self):
        g = self.S.graph("L_%s_Sun" % self.S.name, material_domain=unreal.MaterialDomain.MD_LIGHT_FUNCTION)
        c = self.custom(g, "sun", "open_water_sun", {"WP": g.once("WorldPosition"), "Cam": g.once("CameraPositionWS"), "Clear": self._told(g, "Caustics"), "Rays": self._told(g, "Rays")},
                        3, sea=("Caustic", "Slope"))
        g.to(c, "", "EMISSIVE_COLOR")
        g.done()

    def _specks(self):
        g = self._unlit("WaterSpecks", blend_mode=unreal.BlendMode.BLEND_ADDITIVE)
        uv, pl = g.node("TextureCoordinate"), g.place()
        m = self.custom(g, "drift", "open_water_specks_move",
                        {"UV": uv, "VC": g.vertex_colour(), "T": self.light(g)["Clock"], "Cam": pl["Cam"], "Near": pl["Near"], "Right": g.raw("Right", "return ResolvedView.ViewRight;", 3),
                         "Up": g.raw("Up", "return ResolvedView.ViewUp;", 3), "Px": g.raw("Px", "return ResolvedView.ClipToView[1][1] * ResolvedView.ViewSizeAndInvSize.w;", 1)}, 3, [("Light", 1)])
        g.to(g.custom("offset", "return To - WP;", {"To": (m, "return"), "WP": g.calm()}, 3), "", "WORLD_POSITION_OFFSET")
        g.to(self.custom(g, "speck", "open_water_specks", {**pl, "UV": uv, "Light": g.vertex(m, "Light"), "Snow": self._told(g, "Snow")}, 3, sea=("Caustic", "Slope")), "", "EMISSIVE_COLOR")
        g.done()

    # ---- its place in the level
    def dress(self, st):
        """Water, surface, sun, daylight, specks and exposure into the open level. A scene's dress() begins with this."""
        S, w = self.S, self.water
        top, low = 100.0 * w["surface"], 100.0 * max(w["bed"], w["surface"] - w["far"])
        far = 100.0 * w["far"]
        high = top + 150.0
        st.mesh("water volume", "/Engine/BasicShapes/Cube", S.called("WaterVolume"), (0.5 * far, 0, 0.5 * (low + high)), (1.4 * far / 100, 2.0 * far / 100, (high - low) / 100))
        st.mesh("endless water", "/Engine/BasicShapes/Sphere", S.called("WaterBackdrop"), (0, 0, 0), (2.45 * far / 100,) * 3)
        st.mesh("surface", ROOT + "/Mesh/SM_Sea", S.called("WaterSurface"), (*aq_sea.HUB[:2], top), bounds_scale=1.05)
        if w["specks"]:
            st.mesh("specks", ROOT + "/Mesh/SM_Snow", S.called("WaterSpecks"), [100.0 * v for v in w["specks"]["at"]], bounds_scale=max(3.0, 0.75 * max(w["specks"]["box"])))
        f = st.actor(unreal.ExponentialHeightFog, "fog").get_component_by_class(unreal.ExponentialHeightFogComponent)
        black = unreal.LinearColor(0, 0, 0, 1)
        setp(f, fog_density=0.00001, fog_height_falloff=0.001, start_distance=0.0, enable_volumetric_fog=True, volumetric_fog_scattering_distribution=w["shafts"]["forward"],
             volumetric_fog_distance=far, volumetric_fog_start_distance=0.0, volumetric_fog_near_fade_in_distance=0.0, fog_inscattering_luminance=black, directional_inscattering_luminance=black)
        d = [-v for v in to_sun(w["sun"])]
        turn = (math.degrees(math.asin(d[2])), math.degrees(math.atan2(d[1], d[0])), 0)
        lc = st.actor(unreal.DirectionalLight, "sun", (0, 0, 1000), turn).get_component_by_class(unreal.DirectionalLightComponent)
        setp(lc, intensity=aq_level.SUN_LUX * w["sun"]["strength"] * 4.0, mobility=unreal.ComponentMobility.MOVABLE, light_source_angle=1.2,          # its light function is carried at a quarter
             light_function_material=eal.load_asset(S.path(S.called("L_%s_Sun" % S.name))), light_function_scale=unreal.Vector(1, 1, 1), light_function_fade_distance=1e7,
             atmosphere_sun_light=False, volumetric_scattering_intensity=w["shafts"]["strength"] / THIN, cast_volumetric_shadow=True,
             indirect_lighting_intensity=float(w["bounce"]))
        lc.set_light_color(unreal.LinearColor(*w["sun"]["colour"], 1), False)
        sky = S.path(self.daylight_map)
        if not eal.does_asset_exist(sky):
            log("NOTE", S.name, ": no", sky, "(aquarium/tools/open_water.py makes it): the reef's blue daylight stands in")
            sky = ROOT + "/Tex/T_Sky"
        sc = st.actor(unreal.SkyLight, "ambient", (0, 0, 200)).get_component_by_class(unreal.SkyLightComponent)
        setp(sc, mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, cubemap=eal.load_asset(sky), intensity=w["ambient"],
             volumetric_scattering_intensity=0.0, real_time_capture=False)
        aq_level.below(sc, w["below"])
        sc.recapture_sky()
        aq_level.post(st)
        pp = next(a for a in st.acts.get_all_level_actors() if isinstance(a, unreal.PostProcessVolume))
        s = pp.get_editor_property("settings")
        for k, v in dict(auto_exposure_bias=float(w["exposure"]), bloom_intensity=float(w["bloom"])).items():
            s.set_editor_property("override_" + k, True)
            s.set_editor_property(k, v)
        pp.set_editor_property("settings", s)


def fish_water(S):
    """aq_scene_fish.fish(S, "M_KelpFish", water=aq_open_water.fish_water(S))"""
    return Water(S).fish


# ---------------------------------------------------------------- a level with nothing in it but water

class _Shown(Water):
    """A block of scene/open-water.json: the one that its `show` names, or `name`."""
    name = None

    @property
    def water(self):
        return whole(self.S.file["waters"][self.name or self.S.file["show"]])

    @property
    def daylight_map(self):
        return "T_OpenWater_" + (self.name or self.S.file["show"]).replace("-", "_").title()

    def plain(self):
        """What stands in it: a matt colour, the floor's or a grey."""
        for name, colour in (("Floor", self.water.get("floor") or [0.2, 0.2, 0.2]), ("Grey", [0.16, 0.18, 0.18])):
            g = self.S.graph(name, used_with_nanite=False)
            self.wet(g, BASE_COLOR=(g.node("Constant3Vector", constant=unreal.LinearColor(*colour)), ""))
            g.to(g.node("Constant", r=0.9), "", "ROUGHNESS")
            g.done()


_S = aq_scene.Scene("OpenWater")
_W = _Shown(_S)
_things = [False]


def _dress(st, screen):
    _W.dress(st)
    w = _W.water
    if w.get("floor"):
        st.mesh("floor", "/Engine/BasicShapes/Plane", _S.called("Floor"), (1000, 0, 100 * w["bed"]), (24, 24, 1), **aq_scene.LIT)
    c = _S.camera(screen)
    half = [c["near"] * v / 2 / c["focal"] for v in c["sensor"]]
    for i, (x, right, up, turn) in enumerate([(120, -0.45, -0.35, 80), (200, 0.35, -0.55, 100), (320, 0.0, 0.05, 85), (520, 0.55, -0.1, 95)] if _things[0] else []):      # places in the picture, -1..1
        k = (x - c["loc"][0]) / c["near"]
        at = [c["loc"][n + 1] + k * half[n] * (c["shift"][n] + v) for n, v in enumerate((right, up))]
        st.mesh("body %d" % i, "/Engine/BasicShapes/Sphere", _S.called("Grey"), (x, *at), (0.6, 0.13, 0.16), (0, turn, 0), **aq_scene.LIT)


bring, _materials, _level, _still, live, leave = _S.steps(_dress, {**_W.materials, "plain": _W.plain})


def materials(only=(), show=None):
    _W.name = show
    _materials(only)


def level(screen="south-screen", animals="none", show=None, things=False, drop=None):
    """things: four plain bodies to see the light on. drop: the eye this far under the TV's middle, m, in place of the scene file's."""
    _W.name, _things[0] = show, things
    if drop is not None:
        c, k = _S.camera(screen), drop / _S.file["eye"]["drop"]
        c["loc"][2] *= k
        c["shift"][1] *= k
    _level(screen, animals)


def still(out_dir, width=1280, height=720, cvars=None, show=None, **more):
    _W.name = show
    _still(out_dir, width, height, cvars={**_W.cvars, **(cvars or {})}, **more)
