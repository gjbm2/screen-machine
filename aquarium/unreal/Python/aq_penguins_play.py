"""The penguins' world played in the engine from its own recording (aquarium/tools/penguins_engine.py tape): for the motion check and the clip.
aq_penguins' steps, and film() and clip(). The terrarium's and planted's way (aq_terrarium_play.Play, read for the pattern and written again here: a view never
imports another view's file; the platform has no shared player for an aq_scene view yet).

    scene_still --module aq_penguins_play --view penguins --shaders 'penguins_*.hlsl' --steps level,still --call "level=film('north-screen')" --call "still=clip({out}, {w}, {h}, frames=600)"

film(screen): the level without animals, then one moving component a bird, not saved (what is on disk stays the level as the service opens it).
clip(): the recording played before each engine frame while Movie Render Queue renders it, each frame's numbers and the last frame's, so the engine knows
where every point was (no ghosts). start: the frame to begin at; hold: "place", "record" or both stand still (to tell the body's own movement from its travel).
A tape row is scene_glb._drawn's: x y z cm, pitch yaw roll, size, then the floats as SMSchool.cpp gives them (each now and before).
"""
import aq_penguins
import aq_scene

S = aq_penguins.S
bring, materials, level, still, live, _leave = aq_penguins.bring, aq_penguins.materials, aq_penguins.level, aq_penguins.still, aq_penguins.live, aq_penguins.leave


class Play:
    def __init__(self):
        import array
        import json
        import os
        from aq_lib import WORK
        at = os.path.abspath(os.path.join(WORK, "..", "assets", S.view))
        with open(os.path.join(at, "tape.json")) as f:
            self.head = json.load(f)
        self.data = array.array("f")
        with open(os.path.join(at, "tape.bin"), "rb") as f:
            self.data.frombytes(f.read())
        self.who, self.wide, self.frames = self.head["who"], self.head["wide"], self.head["frames"]
        self.floats = self.wide - 7
        if len(self.data) != self.frames * len(self.who) * self.wide:
            raise ValueError("tape.bin has %d numbers, not %d" % (len(self.data), self.frames * len(self.who) * self.wide))
        self.at, self.start, self.hold, self.handle, self.parts, self.had = 0, 0, "", None, {}, {}

    def place(self, st):
        import re
        import unreal
        from aq_lib import eal
        for i, w in enumerate(self.who):
            mesh = S.path(w["mesh"])
            if re.search(r"_v\d$", mesh) and not eal.does_asset_exist(mesh):
                mesh = mesh[:-3]                                   # a look that is not made is drawn as the first, as the plug-in does
            c = st.instanced("tape %d" % i, mesh, [[0, 0, 0, 0, 0, 0, 1] + [0] * self.floats], self.floats, mobility=unreal.ComponentMobility.MOVABLE,
                             affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False)     # as the plug-in's: they take light and give none back
            c.get_owner().root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        self.find(st.acts.get_all_level_actors())
        self.pose(0)

    def find(self, actors):
        import unreal
        self.had, self.parts = {}, {int(str(a.get_actor_label())[5:]): (a, a.get_component_by_class(unreal.InstancedStaticMeshComponent))
                                    for a in actors if str(a.get_actor_label()).startswith("tape ")}

    def pose(self, frame):
        import unreal
        d, n, wide = self.data, self.wide * len(self.who), self.wide
        for i, (a, c) in self.parts.items():
            at = self.start if "place" in self.hold else frame
            k = at * n + i * wide
            s = d[k + 6]
            a.set_actor_transform(unreal.Transform(unreal.Vector(d[k], d[k + 1], d[k + 2]), unreal.Rotator(pitch=d[k + 3], yaw=d[k + 4], roll=d[k + 5]),
                                                   unreal.Vector(s, s, s)), False, False)
            at = self.start if "record" in self.hold else frame
            k = at * n + i * wide + 7
            now = list(d[k:k + self.floats])
            if "record" in self.hold:
                now[1:10:2], now[13::2] = now[0:10:2], now[12::2]         # standing still: before = now
            had = self.had.get(i, [None] * len(now))
            for j in range(len(now)):
                if now[j] != had[j]:                     # never "mark the render state dirty": the engine would then take each frame's last place to be this one
                    c.set_custom_data_value(0, j, now[j], False)
            self.had[i] = now

    def tick(self, dt):
        import unreal
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:
            if self.at:
                self.end()
            return
        if not self.at:
            self.find(unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor))
            aq_scene.log("penguins: playing", len(self.parts), "birds")
        self.at += 1
        self.pose(min(self.start + self.at, self.frames - 1))

    def begin(self, start=0, hold=""):
        import unreal
        self.end()
        self.at, self.start, self.hold, self.handle = 0, start, hold, unreal.register_slate_pre_tick_callback(self.tick)

    def end(self):
        import unreal
        if self.handle:
            unreal.unregister_slate_pre_tick_callback(self.handle)
            self.handle = None
            aq_scene.log("penguins: played", self.at, "of", self.frames, "frames")


def film(screen="north-screen"):
    """The level with the recording's birds in it, not saved."""
    import unreal
    level(screen, "none")
    unreal._aq_penguins = Play()
    unreal._aq_penguins.place(aq_scene.Stage(S))


def clip(out, w, h, frames=600, start=0, hold="", **more):
    """The recording played while Movie Render Queue renders it (warm-up from the tape's own first frames)."""
    import unreal
    p = unreal._aq_penguins
    p.begin(start, hold)
    still(out, w, h, warmup=p.head["warm"], frames=frames, **more)


def leave():
    import unreal
    if getattr(unreal, "_aq_penguins", None):
        unreal._aq_penguins.end()
        unreal._aq_penguins = None
    _leave()
