"""Air in the water, drawn from the rows that aquarium/service/world/bubbles.py sends: one mesh of quads, one see-through material, one instance a trail.
What the rows hold, and what every number is: aquarium/handover/platform/bubbles.md.

    A = aq_bubbles.Air(S, water=W)                            # W: the scene's aq_open_water.Water, or colours={"Top": ..., "Side": ..., "Deep": ..., "Loss": ...}
    A.dress(st)                                               # in dress(st, screen)
    S.steps(dress, {**W.materials, **A.materials})

The mesh is shared (/Game/Aquarium/Bubbles/SM_Bubbles_*, made by aquarium/tools/bubbles_engine.py); the material is the scene's own, because its water is.

At the foot: a level of its own, /Game/Aquarium/Bubbles/Bubbles: the film tool's birds going down through plain blue water, from a recording, with no live
link: the same moment as `bubbles_film.py sheet`, to be laid beside it."""
import unreal
import aq_open_water
import aq_scene
from aq_lib import ROOT, eal, ensure, log, save, setp
from aq_scene import number

MESH = ROOT + "/Bubbles/SM_Bubbles_%s"                        # Q256, Q128, Q64 (that many quads a point, less the haze's 24), and Haze
LINES = 24                                                    # BB_LINES in bubbles.hlsl
LOOK = (0.026, 1.10, 1.3, 1.7)                                # LOOK in tools/bubbles_film.py: haze, threads, a bubble's least size, brightness
SM, BLEND = unreal.MaterialShadingModel, unreal.BlendMode
OLD = 80.0                                                    # rows further down the points of the frame before lie
JOIN = "#define BB_ROOM(dir, depth) ow.room(dir, depth)\n#define BB_THROUGH(colour, dir, path) ow.through(colour, dir, path)\n"


class Air:
    """S: the scene's aq_scene.Scene, whose file has a "bubbles" block. water: its aq_open_water.Water; or colours: four named colours of four numbers, for a
    tank that has none. surface: the water's height, m (left out: the water's own). quads: of the mesh, for each point of a trail.
    Two meshes and two materials: the haze, and over it the bubbles. A moving bubble must not be blended with where it was, or the upscaler draws a row of dots, so
    a pass of its own works out how each one moved. The haze is smooth and has none: it is the dear part of that pass, and nothing is gained by it."""

    def __init__(self, S, water=None, colours=None, surface=None, quads=256, look=LOOK, name="Bubbles"):
        if (water is None) == (colours is None):
            raise ValueError("bubbles: give the scene's water, or four colours")
        self.S, self.water, self.colours, self._surface, self.quads, self.look, self.name = S, water, colours, surface, quads, look, name
        self.materials = {name.lower(): self.material, name.lower() + "haze": lambda: self.material(haze=True)}

    @property
    def spec(self):
        return {"rows": 16, "first_row": 0, "points": 128, **self.S.file.get("bubbles", {})}

    @property
    def surface(self):
        return float(self._surface if self._surface is not None else self.water.water["surface"])

    def points(self):
        """The asset that stands for the plug-in's points: any one of its class shows them."""
        t = ensure("T_%s_Points" % self.S.name, self.S.folder, unreal.SMPointsTexture, None)
        save(t)
        return t.get_path_name()

    def material(self, points=None, old=None, haze=False):
        """points, old: another texture to read, and a function of the graph for what is added to the row: a recording's (below)."""
        S, part = self.S, "#define BB_PART %d\n" % (2 if haze else 1)
        g = S.graph(self.name + ("Haze" if haze else ""), blend_mode=BLEND.BLEND_ALPHA_COMPOSITE, shading_model=SM.MSM_UNLIT, two_sided=True, used_with_nanite=False, use_translucency_vertex_fog=False,
                    translucency_pass=unreal.MaterialTranslucencyPass.MTP_BEFORE_DOF, always_evaluate_world_position_offset=True,
                    **({} if haze else {"output_translucent_velocity": True, "opacity_mask_clip_value": 0.06}))
        pl, view = g.place(), {k: g.raw(k, "return ResolvedView.View%s;" % k, 3) for k in ("Right", "Up")}
        uv0, uv1 = (g.once("TextureCoordinate", coordinate_index=i) for i in (0, 1))
        const = {"Grid": g.raw("Grid", "return float4(%s);" % number([float(self.spec["points"]), float(LINES if haze else self.quads), 100.0 * self.surface, 0.0]), 4), "Look": g.vector("Look", self.look)}
        calm = g.calm()
        old = old(g) if old else g.was(g.node("Constant", r=0.0), g.node("Constant", r=OLD))
        move = g.custom("bubble", part + S.code("bubbles", "bubbles_move"),
                        {"WP": calm, "Eye": pl["Cam"], "Px": g.raw("Px", "return ResolvedView.ClipToView[1][1] * ResolvedView.ViewSizeAndInvSize.w;", 1), "UV0": uv0,
                         "UV1": g.custom("slot and row", "return float2(UV.x, Row);", {"UV": uv1, "Row": g.own(0)}, 2), "Old": old,
                         "Points": g.texture("Points", points or self.points(), "LINEAR_COLOR"), **view, "Near": pl["Near"], **const}, 3, [("Tell", 4)])
        g.moved(move, 1e5 if S.tank else 0, "return")                      # 0: no limit. A quad may go to anywhere in the scene
        ins = {"WP": pl["WP"], "Eye": pl["Cam"], "Fwd": pl["Fwd"], "Near": pl["Near"], "UV0": uv0, "Tell": g.vertex(move, "Tell"), **view, **const}
        if self.water is not None:
            text = part + self.water.code("bubbles", more=JOIN + S.code("bubbles_light"))
            ins.update(self.water.light(g))
        else:
            text = part + S.code("bubbles", "bubbles_water", "bubbles_light")
            ins.update({k: g.vector(k, self.colours[k]) for k in ("Top", "Side", "Deep", "Loss")})
        light = g.custom("bubble light", text, ins, 3, [("Cover", 1)])
        g.outputs(light, EMISSIVE_COLOR="return", OPACITY="Cover")
        return g.done()

    def dress(self, st, wear=None, reach=40.0):
        """One instance a trail, each as large as the scene (reach, m, every way): the engine must not cull what the shader puts elsewhere."""
        first = int(self.spec["first_row"])
        rows = [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, float(reach), float(first + i)] for i in range(int(self.spec["rows"]))]
        wear, out = wear or self.S.called, []                    # wear: another material for a name
        for label, mesh, name in (("bubbles haze", "Haze", self.name + "Haze"), ("bubbles", "Q%d" % self.quads, self.name)):
            c = st.instanced(label, MESH % mesh, rows, 1, material=wear(name), mobility=unreal.ComponentMobility.MOVABLE, cast_shadow=False,
                             affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False)
            here = label == "bubbles"
            setp(c, world_position_offset_writes_velocity=here, translucency_sort_distance_offset=-1.0 if here else 0.0)      # the bubbles over their own haze
            out.append(c)
        return out


# ---------------------------------------------------------------- a level of its own: the film tool's shot `sea`, from a recording (tools/bubbles_engine.py)

class _Recorded(aq_scene.Scene):
    def camera(self, screen):
        return self.spec["numbers"]["camera"]


S = _Recorded("Bubbles")
W = aq_open_water.Water(S)                                   # S.file["water"]
_sea = lambda: {k: list(v) + [0.0] * (4 - len(v)) for k, v in S.file["plain"].items()}        # noqa: E731


class _Sea(Air):
    @property
    def spec(self):
        return S.spec["numbers"]


def _air(open_=False):
    """The film's plain water, or the platform's own (its open-ocean numbers, with the surface at 0)."""
    return _Sea(S, water=W, name="BubblesOpen") if open_ else _Sea(S, colours=_sea(), surface=0.0)


def _frames(rate):
    """The recording's moment. Hold: a moment that stands still; under 0 it runs with the engine's clock, round and round. In the pass that works out how things
    moved the engine's clock is the frame before's by itself."""
    def of(g, rows=None):
        n = S.spec["numbers"]
        hold, t, many = g.scalar("Hold", 120.0), g.once("Time"), n["frames"] * rate // n["rate"]
        body = "float f = Hold >= 0.0 ? Hold * %s : fmod(T * %s, %s); return %s;" % (
            number(rate / n["rate"]), number(float(rate)), number(float(many)), ("floor(f + 0.001) * %s" % number(float(rows))) if rows else "min(f, %s)" % number(many - 1.001))
        return g.custom("moment", body, {"Hold": hold, "T": t}, 1)
    return of


def _bubbles(open_=False, haze=False):
    n = S.spec["numbers"]
    _air(open_).material(S.path("T_Bubbles_Tape"), lambda g: _frames(n["rate"])(g, n["rows"]), haze)


def _bird():
    """The film tool's grey bird, every point of it from the recording; lit by the same few lines as there."""
    n = S.spec["numbers"]
    g = S.graph("Bird", shading_model=SM.MSM_UNLIT, two_sided=True, used_with_nanite=False, always_evaluate_world_position_offset=True)
    uv, tape = g.once("TextureCoordinate", coordinate_index=0), g.texture("Birds", S.path("T_Bubbles_Birds"), "LINEAR_COLOR")
    move = g.custom("bird", S.code("bubbles_bird_move", BIRDS=n["birds"], POINTS=n["bird_points"]),
                    {"WP": g.calm(), "UV": uv, "Who": g.own(0), "At": _frames(n["bird_rate"])(g), "Birds": tape}, 3, [("N", 3), ("Colour", 4), ("Rest", 3), ("RestN", 3)])
    g.moved(move, 0, "return")
    seen = g.vertex(move, "Colour")
    coat = g.custom("coat", S.code("bubbles_coat"), {"P": g.vertex(move, "Rest"), "N": g.vertex(move, "RestN"), "Coat": g.raw("Held", "return C.w;", 1, {"C": seen})}, 1)
    c = g.custom("bird light", S.code("bubbles_water", "bubbles_bird"), {**g.place(), "N": g.vertex(move, "N"), "Colour": seen, "Silver": coat, **{k: g.vector(k, v) for k, v in _sea().items()}}, 3)
    g.outputs(c, EMISSIVE_COLOR="")
    return g.done()


def _backdrop():
    g = S.graph("Sea", shading_model=SM.MSM_UNLIT, two_sided=True, used_with_nanite=False, used_with_instanced_static_meshes=False)
    g.outputs(g.custom("sea", S.code("bubbles_water", "bubbles_sea"), {**g.place(), **{k: g.vector(k, v) for k, v in _sea().items()}}, 3), EMISSIVE_COLOR="")
    return g.done()


def _dress(st, screen):
    if _how["water"]:
        W.dress(st)
    else:
        st.mesh("sea", "/Engine/BasicShapes/Sphere", "M_Bubbles_Sea", (0, 0, 0), (100, 100, 100))
    n, hold = S.spec["numbers"], {"Hold": float(_how["moment"])}
    if _how["birds"]:
        c = st.instanced("birds", "SM_Bubbles_Bird", [[0.0] * 6 + [40.0, float(i)] for i in range(n["birds"])], 1, material=S.instance("BirdNow", "Bird", scalars=hold).get_path_name(),
                         mobility=unreal.ComponentMobility.MOVABLE)
        setp(c, world_position_offset_writes_velocity=True)
    if _how["bubbles"]:
        a = _air(_how["water"])
        a.dress(st, lambda name: S.instance(name + "Now", name, scalars=hold).get_path_name())


_how = {"moment": 120, "birds": True, "bubbles": True, "water": False}
_bring, materials, _level, _still, live, leave = S.steps(_dress, {"bubbles": _bubbles, "haze": lambda: _bubbles(haze=True), "bird": _bird, "sea": _backdrop, **W.materials,
                                                           "open": lambda: _bubbles(True), "openhaze": lambda: _bubbles(True, True)})


def bring(only=()):
    """The recordings are numbers, not pictures: whole precision, no smaller copies, nothing between two texels."""
    _bring(only)
    for name, wide, high in S.spec["numbers"]["tapes"]:
        t = eal.load_asset(S.path(name))
        setp(t, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_HDR_F32, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, filter=unreal.TextureFilter.TF_NEAREST,
             lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D, max_texture_size=16384, never_stream=True, address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP)
        save(t)
        got = t.blueprint_get_size_x(), t.blueprint_get_size_y()
        log("bubbles:", name, "is", got, "and should be", (wide, high), "(32 x 32 while the engine still builds it)")


def level(screen="south-screen", moment=120, birds=True, bubbles=True, water=False):
    """moment: which of the recording's frames stands still (30 a second, from its second 2); -1: it runs. water: the platform's open water, not the film's plain one."""
    _how.update(moment=moment, birds=birds, bubbles=bubbles, water=water)
    _level(screen)


def still(out_dir, width=1280, height=720, percent=100, warmup=16, cvars=None, **more):
    _still(out_dir, width, height, percent=percent, warmup=warmup, cvars={**W.cvars, **(cvars or {})}, **more)
