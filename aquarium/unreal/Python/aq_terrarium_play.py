"""The terrarium's world played in the engine from its own recording (aquarium/tools/terrarium_engine.py tape): for the motion check and the clip.
aq_terrarium's steps, and film() and clip(). planted's way (aq_planted_play.Play, read for the pattern and written again here: a view never imports another
view's file; the platform has no shared player for an aq_scene view yet).

    scene_still --module aq_terrarium_play --view terrarium --steps level,still --call "level=film('north-screen')" --call "still=clip({out}, {w}, {h}, frames=600)"

film(screen): the level without animals, then one moving component an animal, not saved (what is on disk stays the level as the service opens it).
The boa wears MI_Terrarium_BoaStill: its body lies along the tape's first frame's points (points.exr, written by `tape`), its head follows the record.
clip(): the recording played before each engine frame while Movie Render Queue renders it, each frame's numbers and the last frame's, so the engine knows
where every point was (no ghosts). start: the frame to begin at; hold: "place", "record" or both stand still (to tell the body's own movement from its travel).
"""
import re

import aq_scene
import aq_terrarium

S = aq_terrarium.S
bring, materials, level, still, still_exr, live, _leave = (aq_terrarium.bring, aq_terrarium.materials, aq_terrarium.level, aq_terrarium.still,
                                                           aq_terrarium.still_exr, aq_terrarium.live, aq_terrarium.leave)

FLOATS = 18 + 2 * 41                       # an instance's numbers: SMSchool.h's 18, then the turtle's 41 own (the most of any kind here), each now and before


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
        self.at, self.start, self.hold, self.handle, self.parts, self.had = 0, 0, "", None, {}, {}

    def place(self, st):
        import unreal
        from aq_lib import eal
        boa = S.path("MI_Terrarium_BoaStill")
        for i, w in enumerate(self.who):
            mesh = w["mesh"]
            if re.search(r"_v\d$", mesh) and not eal.does_asset_exist(S.path(mesh)):
                mesh = mesh[:-3]                                   # a look that is not made is drawn as the first, as the plug-in does
            worn = boa if mesh == "SM_Terrarium_Boa" and eal.does_asset_exist(boa) else None
            c = st.instanced("tape %d" % i, mesh, [[0, 0, 0, 0, 0, 0, 1] + [0] * FLOATS], FLOATS, material=worn, mobility=unreal.ComponentMobility.MOVABLE,
                             affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False)
            c.get_owner().root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        self.find(st.acts.get_all_level_actors())
        self.pose(0)

    def find(self, actors):
        import unreal
        self.had, self.parts = {}, {int(str(a.get_actor_label())[5:]): (a, a.get_component_by_class(unreal.InstancedStaticMeshComponent))
                                    for a in actors if str(a.get_actor_label()).startswith("tape ")}

    def pose(self, frame):
        import unreal
        d, n = self.data, self.wide * len(self.who)
        for i, (a, c) in self.parts.items():
            at = self.start if "place" in self.hold else frame
            k, w = at * n + i * self.wide, self.who[i]
            s = w["scale"]
            a.set_actor_transform(unreal.Transform(unreal.Vector(d[k], d[k + 1], d[k + 2]), unreal.Quat(d[k + 3], d[k + 4], d[k + 5], d[k + 6]).rotator(),
                                                   unreal.Vector(s, s, s)), False, False)
            at = self.start if "record" in self.hold else frame
            k, b = at * n + i * self.wide, (at if "record" in self.hold else max(at - 1, 0)) * n + i * self.wide
            now = [d[q + 7 + j] for j in range(5) for q in (k, b)] + [w["seed"], float(w["variant"])] + [d[q + 12 + j] for j in range(self.wide - 12) for q in (k, b)]
            had = self.had.get(i, [None] * len(now))
            for j in range(min(len(now), FLOATS)):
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
            aq_scene.log("terrarium: playing", len(self.parts), "animals")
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
            aq_scene.log("terrarium: played", self.at, "of", self.frames, "frames")


def film(screen="south-screen"):
    """The level with the recording's animals in it, not saved."""
    import unreal
    level(screen, "none")
    unreal._aq_terrarium = Play()
    unreal._aq_terrarium.place(aq_scene.Stage(S))


def clip(out, w, h, frames=600, start=0, hold="", **more):
    """The recording played while Movie Render Queue renders it (warm-up from the tape's own first frames)."""
    import unreal
    p = unreal._aq_terrarium
    p.begin(start, hold)
    still(out, w, h, warmup=p.head["warm"], frames=frames, **more)


def leave():
    import unreal
    if getattr(unreal, "_aq_terrarium", None):
        unreal._aq_terrarium.end()
        unreal._aq_terrarium = None
    _leave()
