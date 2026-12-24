"""The cichlid tanks in Unreal: two heaps of boulders on pale sand and seventy-two mbuna, each TV the front glass of its own tank (aquarium/handover/wip/cichlid/engine.md).

    bring(only)  materials(only)  level(screen, animals)  still(out, w, h, ...)  live()  leave()       aq_scene.Scene's own
    film(screen)            the level with the recorded fish (cichlid_engine.py tape) as components of their own, for clip()
    clip(out, w, h, ...)    the recording played while Movie Render Queue renders: each fish moves as the plug-in moves it, so the engine knows where it was

What it reads in <workspace>/assets/cichlid/ is written by aquarium/tools/cichlid_engine.py. screen: a TV, or one of that tool's CLOSE windows of its glass.

The stones and the sand never move, so they are not squashed by their material: the instance itself is 1 / K as deep as it is wide. The engine then has them
where they are drawn, for shadows, bounced light and for asking what hides what, and Nanite runs no vertex movement for a million triangles."""
import array
import json
import os

import unreal
import aq_scene
import aq_scene_fish
import aq_tank_shell
from aq_lib import WORK, eal, log, save, setp

WHOLE = 0xFFFFFFFF          # Nanite's word for: the entire mesh stays


class Wet(aq_scene.Look):
    """The shared fish material with the cichlids' own wet skin (cichlid_wet.hlsl) between its answers and the material's pins."""

    def custom(self, name, code, inputs, ret=3, outs=()):
        c = aq_scene.Look.custom(self, name, code, inputs, ret, outs)
        if name == "fins skin":
            self.skin, self.seen = c, {n: inputs[n] for n in ("WP", "Cam", "VC", "UpTurn", "Warm")}
        return c

    def outputs(self, node, **pins):
        if node is not getattr(self, "skin", None):
            return aq_scene.Look.outputs(self, node, **pins)
        w = self.custom("wet", S.code("cichlid_wet"), {**self.seen, "Base": (node, "return"), **{n + "0": (node, n) for n in ("Nrm", "Rough", "Spec", "Sss", "Glow")},
                                                       "Wet": self.vector("Wet", WET)}, 3, [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Sss", 3), ("Glow", 3)])
        aq_scene.Look.outputs(self, w, BASE_COLOR="return", NORMAL="Nrm", ROUGHNESS="Rough", SPECULAR="Spec", EMISSIVE_COLOR="Glow", SUBSURFACE_COLOR="Sss")
        aq_scene.Look.outputs(self, node, METALLIC="Metal")


class Cichlid(aq_scene.Scene):
    def graph(self, name, **props):
        if name != "FishClear":
            return aq_scene.Scene.graph(self, name, **props)
        return Wet(self, self.called(name), **{**dict(used_with_instanced_static_meshes=True, used_with_nanite=True, tangent_space_normal=False), **props})


S = Cichlid("Cichlid", tank=True, cvars=aq_tank_shell.WATER_MOVES)
K = S.tank["k"]
FRONT = next(iter(S.tank["screens"].values()))["squash"][0]              # the glass, cm of Unreal's x: the same for both TVs
FLOOR = next(iter(S.tank["screens"].values()))["origin"][1]              # the tanks' floor in the world, metres up
STONE, SAND = (.47, .45, .42, .85), (.78, .77, .74, 1.0)                  # colour times this; how green the growth (cichlid_stone.hlsl)
# each fish's paint in this light, beside its photograph and the film (cichlid_shade.hlsl): how strong and how bright, its hue put right, what a junior pales towards
PAINT = {"Cobalt": ((1.30, .40), (.50, .54, 1.20), (.09, .15, .40, .13)), "Cobalt_v1": ((1.15, .52), (.72, .88, 1.10), (.12, .24, .38, .16)),
         "Cobalt_v2": ((1.25, .48), (.94, .90, 1.16), (.24, .25, .38, .16)), "Red": ((1.05, .68), (1.0, 1.02, .30), (.48, .19, .04, .17)),
         "Demasoni": ((1.20, .78), (.72, .76, 1.35), (.12, .14, .36, .12)), "Demasoni_v1": ((1.15, .72), (.74, .78, 1.30), (.12, .15, .36, .12)),
         "Lab": ((1.05, .55), (1.0, 1.0, .18), (.46, .35, .03, .28))}
WET = (2.2, .60, .32, .035)                                                # how much the scales stand out, the sheen, how rough, the light from inside (cichlid_wet.hlsl)
GRADE = dict(color_saturation=(1.0, 1.0, 1.0, 1.18), color_contrast=(1.0, 1.0, 1.0, 1.06))      # the engine's film curve greys a pure yellow and a pure blue
FLOATS = 26                                                               # an instance's numbers: SMSchool.h's 18, then the cichlids' own four, each now and before


# ---------------------------------------------------------------- materials

def set_():
    """Stone and sand, one material: an instance of each. The skin is worked out at the true place, and its normal is given as it is drawn."""
    g = S.graph("Set")
    wp = g.custom("true place", "return float3(%s + (WP.x - %s) * %s, WP.yz);" % tuple(map(aq_scene.number, (float(FRONT), float(FRONT), float(K)))), {"WP": g.once("WorldPosition")}, 3)
    vn = g.custom("true normal", "return normalize(float3(N.x / %s, N.yz));" % aq_scene.number(float(K)), {"N": g.node("VertexNormalWS")}, 3)
    c = g.custom("stone", S.code("cichlid_stone"),
                 {"WP": wp, "VN": g.vertex(vn), "VC": g.vertex_colour(), "Id": g.node("TextureCoordinate", coordinate_index=1), "Tile": g.vector("Tile", (.02, .9, 1.0, 0.0)), "Tone": g.vector("Tone", (1, 1, 1, 1)),
                  "Floor": g.vector("Floor", (100.0 * FLOOR, 1.8, float(FRONT), 0)),
                  "BaseTex": g.texture("BaseTex", "T_Cichlid_Stone_BC"), "ReliefTex": g.texture("ReliefTex", "T_Cichlid_Stone_R", "LINEAR_COLOR")}, 3,
                 [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1)])
    g.to(g.custom("as drawn", "return normalize(float3(N.x * %s, N.yz));" % aq_scene.number(float(K)), {"N": (c, "Nrm")}, 3), "", "NORMAL")
    g.outputs(c, BASE_COLOR="return", ROUGHNESS="Rough", SPECULAR="Spec", AMBIENT_OCCLUSION="Ao")
    m = g.done()
    n = S.spec["numbers"]
    S.instance("Stone", m, vectors={"Tile": n["stone"]["Tile"], "Tone": STONE}, textures={"BaseTex": "T_Cichlid_Stone_BC", "ReliefTex": "T_Cichlid_Stone_R"})
    S.instance("Sand", m, vectors={"Tile": n["sand"]["Tile"], "Tone": SAND}, textures={"BaseTex": "T_Cichlid_Sand_BC", "ReliefTex": "T_Cichlid_Sand_R"})


def fins(g):
    """Back, anal and belly fins, laid back or raised: the record's x[3]."""
    return {"code": "cichlid_fins", "inputs": {"Raised": g.extra(3), "Back": g.vector("Back", (.15, 0, 0, 0)), "Belly": g.vector("Belly", (-.1, 0, 0, 0))}}


def shade(g):
    """Pale junior to dark-barred senior: the record's x[2]."""
    return {"code": "cichlid_shade", "inputs": {"Shade": g.vertex(g.extra(2)), "Washed": g.vector("Washed", (.4, .4, .4, .3)), "Vivid": g.vector("Vivid", (1, 1, 0, 0)),
                                                "Tint": g.vector("Tint", (1, 1, 1, 0))}}


def fish():
    aq_scene_fish.fish(S, "FishClear", own_move=fins, own_skin=shade, cm=8.0)        # clear=True scatters the fins into dots, which fray in movement at this size (round 6)
    instances()


def instances():
    for kind, row in S.spec["numbers"]["fish"].items():
        strong, hue, pale = PAINT[kind]
        aq_scene_fish.instances(S, {kind: row}, Room=(1.2, .10, .35, 5.0), Vivid=(*strong, 0, 0), Tint=(*hue, 0), Washed=pale, Wet=WET)


# ---------------------------------------------------------------- the level

def grade(st):
    v = st.actor(unreal.PostProcessVolume, "cichlid grade")
    setp(v, unbound=True, priority=1.0)
    s = v.get_editor_property("settings")
    for k, x in GRADE.items():
        s.set_editor_property("override_" + k, True)
        s.set_editor_property(k, unreal.Vector4(*x))
    v.set_editor_property("settings", s)


def dress(st, screen):
    S.shells(st)
    grade(st)
    for tv, side in (("south-screen", "South"), ("north-screen", "North")):
        at = S.row((0.0, 0.0, 0.0), tv=tv)[:6] + [1.0 / K, 1.0, 1.0]
        for what, mat in (("Heap", "MI_Cichlid_Stone"), ("Sand", "MI_Cichlid_Sand")):
            st.instanced("%s %s" % (what.lower(), side.lower()), "SM_Cichlid_%s%s" % (what, side), [at], sizes=3, material=mat, **aq_scene.LIT)


_bring, materials, level, still, live, _leave = S.steps(dress, {"set": set_, "fish": fish, "instances": instances})


def bring(only=()):
    """And every mesh wholly in the graphics card's memory from the moment it is there. Nanite otherwise shows its coarsest parts until the finer ones have come from
    the disk: chopped stones in the first seconds, on a busy machine in a still of sixty warm-up frames too (24 Dec, cichlid_r8_north)."""
    _bring(only)
    edit = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for name in S.spec["meshes"]:
        sm = eal.load_asset(S.path(name))
        n = edit.get_nanite_settings(sm)
        if n.get_editor_property("enabled") and n.get_editor_property("target_minimum_residency_in_kb") != WHOLE:
            n.set_editor_property("target_minimum_residency_in_kb", WHOLE)
            edit.set_nanite_settings(sm, n, True)
            save(sm)
            log("cichlid: never streams:", name, sm.get_num_nanite_triangles(), "triangles")


# ---------------------------------------------------------------- the world's own recording

class Play:
    """The plug-in's part, in Python. One component a fish, put where the recording has it before each engine frame, as the plug-in does live."""

    def __init__(self):
        at = os.path.abspath(os.path.join(WORK, "..", "assets", S.view))
        with open(os.path.join(at, "tape.json")) as f:
            self.head = json.load(f)
        self.data = array.array("f")
        with open(os.path.join(at, "tape.bin"), "rb") as f:
            self.data.frombytes(f.read())
        self.who, self.wide, self.frames = self.head["who"], self.head["wide"], self.head["frames"]
        self.at, self.start, self.hold, self.handle, self.parts, self.had = 0, 0, "", None, {}, {}

    def place(self, st):
        for i, w in enumerate(self.who):
            c = st.instanced("tape %d" % i, w["mesh"], [[0, 0, 0, 0, 0, 0, 1] + [0] * FLOATS], FLOATS, mobility=unreal.ComponentMobility.MOVABLE)
            c.get_owner().root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        self.find(st.acts.get_all_level_actors())
        self.pose(0)

    def find(self, actors):
        self.had, self.parts = {}, {int(str(a.get_actor_label())[5:]): (a, a.get_component_by_class(unreal.InstancedStaticMeshComponent))
                                    for a in actors if str(a.get_actor_label()).startswith("tape ")}

    def pose(self, frame):
        d, n = self.data, self.wide * len(self.who)
        for i, (a, c) in self.parts.items():
            at = self.start if "place" in self.hold else frame
            k, w = at * n + i * self.wide, self.who[i]
            s = w["scale"]
            a.set_actor_transform(unreal.Transform(unreal.Vector(d[k], d[k + 1], d[k + 2]), unreal.Quat(d[k + 3], d[k + 4], d[k + 5], d[k + 6]).rotator(), unreal.Vector(s, s, s)), False, False)
            at = self.start if "record" in self.hold else frame
            k, b = at * n + i * self.wide, (at if "record" in self.hold else max(at - 1, 0)) * n + i * self.wide
            now = [d[q + 7 + j] for j in range(5) for q in (k, b)] + [w["seed"], float(w["variant"])] + [d[q + 12 + j] for j in range(self.wide - 12) for q in (k, b)]
            had = self.had.get(i, [None] * len(now))
            for j in range(len(now)):
                if now[j] != had[j]:                                       # never with "mark the render state dirty": the engine then builds the fish anew each frame, takes its last place to
                    c.set_custom_data_value(0, j, now[j], False)           # be this one, and the upscaler, told that it stands still, leaves its outline frayed (24 Dec, found by six clips)
            self.had[i] = now

    def tick(self, dt):
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:
            if self.at:
                self.end()
            return
        if not self.at:
            self.find(unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor))
            log("cichlid: playing", len(self.parts), "fish")
        self.at += 1
        self.pose(min(self.start + self.at, self.frames - 1))

    def begin(self, start=0, hold=""):
        self.end()
        self.at, self.start, self.hold, self.handle = 0, start, hold, unreal.register_slate_pre_tick_callback(self.tick)

    def end(self):
        if self.handle:
            unreal.unregister_slate_pre_tick_callback(self.handle)
            self.handle = None
            log("cichlid: played", self.at, "of", self.frames, "frames")


def film(screen="south-screen"):
    """The level with the recording's fish in it. They are not saved: what is on disk stays the live level."""
    level(screen, "none")
    unreal._aq_cichlid = Play()
    unreal._aq_cichlid.place(aq_scene.Stage(S))


def clip(out, w, h, frames=600, start=0, hold="", **more):
    """start: a frame of the recording to begin at, for a short look at one place. hold: "place", "record" or both: what stands still, to find what a fault comes from."""
    p = unreal._aq_cichlid
    p.begin(start, hold)
    still(out, w, h, warmup=p.head["warm"], frames=frames, **more)


def leave():
    if getattr(unreal, "_aq_cichlid", None):
        unreal._aq_cichlid.end()
        unreal._aq_cichlid = None
    _leave()
