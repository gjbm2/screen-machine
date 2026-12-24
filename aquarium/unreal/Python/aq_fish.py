"""The animals of a still or a clip: the world service's own simulation, recorded by unreal_run.record_fish and played back
here while Movie Render Queue renders. They are never saved in the level: live, the plug-in brings its own.

Each animal is a component of its own, so that the engine knows where it was last frame."""
import array
import json
import os

import unreal
from aq_level import Stage
from aq_lib import MPC, ROOT, WORK, eal, log, setp

FLOATS = 16                 # x y z cm, quaternion, phase, amp, bend, pect, pamp, k1, k2, k3, hidden


class Play:
    def __init__(self):
        with open(os.path.join(WORK, "swim.json")) as f:
            head = json.load(f)
        self.who, self.frames = head["who"], head["frames"]
        self.data = array.array("f")
        with open(os.path.join(WORK, "swim.bin"), "rb") as f:
            self.data.frombytes(f.read())
        self.stride = 8 + FLOATS * len(self.who)
        self.last, self.handle, self.parts, self.start = None, None, None, None
        self.mpc = eal.load_asset(MPC)              # now: in play the editor's library loads nothing

    def place(self):
        """One component an animal, in the open level."""
        st = Stage()
        for a in st.acts.get_all_level_actors():
            if str(a.get_actor_label()).startswith("fish "):
                st.acts.destroy_actor(a)
        for i, w in enumerate(self.who):
            path = "%s/Fish/%s" % (ROOT, w["mesh"].rsplit("/", 1)[1])
            if w["variant"] and eal.does_asset_exist("%s_v%d" % (path, w["variant"])):
                path += "_v%d" % w["variant"]
            mesh = eal.load_asset(path) if eal.does_asset_exist(path) else None
            if mesh is None:
                continue
            c = st.instanced("fish %d" % i, mesh, [[0, 0, 0, 0, 0, 0, 1] + [0] * 18], 18)
            setp(c, mobility=unreal.ComponentMobility.MOVABLE)
            c.get_owner().root_component.set_mobility(unreal.ComponentMobility.MOVABLE)      # or nothing moves in play, with a warning each time
        self.show(st.acts.get_all_level_actors(), 0)
        log("placed", sum(str(a.get_actor_label()).startswith("fish ") for a in st.acts.get_all_level_actors()), "animals")

    def show(self, actors, frame):
        found = {}
        for a in actors:
            n = str(a.get_actor_label())
            if n.startswith("fish "):
                found[int(n[5:])] = (a, a.get_component_by_class(unreal.InstancedStaticMeshComponent))
        self.parts, self.had = found, {}
        self.pose(frame, None)

    def pose(self, frame, world):
        d, at = self.data, frame * self.stride
        before = max(frame - 1, 0) * self.stride
        for i, (a, c) in self.parts.items():
            k, p = at + 8 + i * FLOATS, before + 8 + i * FLOATS
            s = 0.0001 if d[k + 15] else self.who[i]["scale"]
            a.set_actor_transform(unreal.Transform(unreal.Vector(d[k], d[k + 1], d[k + 2]),
                                                   unreal.Quat(d[k + 3], d[k + 4], d[k + 5], d[k + 6]).rotator(),
                                                   unreal.Vector(s, s, s)), False, False)
            swim = [v for j in range(5) for v in (d[k + 7 + j], d[p + 7 + j])] + [self.who[i]["seed"], float(self.who[i]["variant"])]
            swim += [v for j in range(12, 15) for v in (d[k + j], d[p + j])]
            had = self.had.setdefault(i, [None] * 18)
            new = [j for j in range(18) if swim[j] != had[j]]
            for j in new:
                c.set_custom_data_value(0, j, swim[j], j == new[-1])
            self.had[i] = swim
        if world:
            m = self.mpc
            s0 = unreal.LinearColor(-d[at + 1], d[at], d[at + 2] * 100, d[at + 3] / 100)        # world x z -> Unreal y -x
            s1 = unreal.LinearColor(d[at + 5], d[before + 5], -d[at + 7] * 100, d[at + 6] * 100)
            unreal.MaterialLibrary.set_vector_parameter_value(world, m, "Surge0", s0)
            unreal.MaterialLibrary.set_vector_parameter_value(world, m, "Surge1", s1)
            unreal.MaterialLibrary.set_vector_parameter_value(world, m, "Drift", unreal.LinearColor(s1.b * frame / 60, s1.a * frame / 60, 0, 0))

    def tick(self, dt):
        """Before each engine frame of the render: put everything where it is at the play world's own time."""
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:
            return
        if self.start is None:
            actors = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor)
            self.show(actors, 0)
            self.start = 0
            log("playing", len(self.parts), "animals")
        self.start += 1
        self.pose(min(self.start, self.frames - 1), world)

    def begin(self):
        self.start = None
        self.handle = unreal.register_slate_pre_tick_callback(self.tick)

    def end(self):
        if self.handle:
            unreal.unregister_slate_pre_tick_callback(self.handle)
            self.handle = None
            log("played", self.start, "frames")
