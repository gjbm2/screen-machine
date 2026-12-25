"""One scene in Unreal: its folder, its import, its materials, its level, a picture of it, and what the service needs to run it live. A scene's own
script (aq_<view>.py) is its materials and dress(st, screen); the rest is here. How to use it, with an example: aquarium/handover/platform/scene-script.md.

    S = aq_scene.Scene("Cichlid", tank=True)
    bring, materials, level, still, live, leave = S.steps(dress, {"rock": rock})

Everything it makes is in /Game/Aquarium/<Name>/. The shared helpers put things where their own globals say (aq_lib.MAT, aq_import.TEX): these are
pointed at the scene's folder only while a thing is being made, and put back whatever happens, so a run that dies leaves nothing for the next.
It never saves the reef's level, and it cannot reach the reef's materials or collection.

What it reads, all in <workspace>/assets/<view>/: view.json (the scene file as it is now and the TVs' cameras: written by scene_still.py at every run),
<view>.json (what to import: scene_glb.write_spec), tank_shell.json (a tank's: tank_shell_export.py), moment.json (scene_glb moment)."""
import contextlib
import json
import math
import os
import re

import unreal
import aq_import
import aq_level
import aq_lib
import aq_tank_shell
from aq_lib import PROJECT, ROOT, WORK, Graph, eal, ensure, log, save, setp, tools
from aq_quality import QUALITY

SM = unreal.MaterialShadingModel
LIT = dict(cast_shadow=True, affect_dynamic_indirect_lighting=True, affect_distance_field_lighting=True)       # for a thing that takes part in the light
NOT_OURS = ("Mat", "Tex", "Fish", "Coral", "Mesh", "Reef", "TankShell")      # folders with an owner of their own
RECORD = {"Phase": 0, "Amp": 2, "Bend": 4, "Pect": 6, "Pamp": 8}              # where the plug-in puts the record (SMSchool.h): now, and one further on before
SEED, K, EXTRA = 10, 12, 18
FROM_HERE = None                                                              # the dry run's: a function (view, file name) -> dict, in place of the workspace's files

les = lambda: unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)        # noqa: E731


@contextlib.contextmanager
def _inside(folder):
    """The shared helpers put things in `folder`, for as long as this lasts."""
    was = aq_lib.MAT, aq_level.MAT, aq_import.TEX
    aq_lib.MAT = aq_level.MAT = aq_import.TEX = folder
    try:
        yield
    finally:
        aq_lib.MAT, aq_level.MAT, aq_import.TEX = was


def is_open():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()


def number(v):
    """A number as a shader writes it. A whole float keeps its point: 1/2 is 0 there."""
    if isinstance(v, str):
        return v
    if isinstance(v, (tuple, list)):
        return ", ".join(number(x) for x in v)
    s = "%.8g" % v
    return s if isinstance(v, int) or "." in s or "e" in s else s + ".0"


class Look(Graph):
    """One material of the scene, with the inputs that scenes share."""

    def __init__(self, scene, name, **props):
        self.scene = scene
        with _inside(scene.folder):
            Graph.__init__(self, name, **props)

    # ---- a Custom node's own answer is "return" everywhere, although the engine calls it "" (and refuses "return") where the node has no other outputs
    def custom(self, name, code, inputs, ret=3, outs=()):
        c = Graph.custom(self, name, code, inputs, ret, outs)
        if not outs:
            self.__dict__.setdefault("plain", []).append(c)
        return c

    def _out(self, e, out):
        return "" if out == "return" and any(e is c for c in self.__dict__.get("plain", ())) else out

    def wire(self, a, out, b, inp):
        Graph.wire(self, a, self._out(a, out), b, inp)

    def to(self, e, out, prop):
        Graph.to(self, e, self._out(e, out), prop)

    # ---- where things are
    def place(self):
        return {"WP": self.once("WorldPosition"), "Cam": self.once("CameraPositionWS"),
                "Fwd": self.raw("Fwd", "return ResolvedView.ViewForward;", 3), "Near": self.raw("Near", "return ResolvedView.NearPlane;", 1)}

    def calm(self):
        """Where the vertex would be if nothing moved it."""
        return self.once("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)

    def axis(self, x, y, z):
        """That direction of this instance in the world, as long as its scale."""
        key = "axis %g %g %g" % (x, y, z)
        if key not in self.shared:
            t = self.node("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                          transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
            self.wire(self.node("Constant3Vector", constant=unreal.LinearColor(x, y, z, 0)), "", t, "")
            self.shared[key] = t
        return self.shared[key]

    # ---- an instance's own numbers
    def own(self, i, default=0.0):
        return self.once("PerInstanceCustomData", data_index=i, const_default_value=default)

    def was(self, now, before):
        """`now` this frame, `before` in the pass that works out where things were last frame: what moves must say so, or it smears."""
        s = self.node("PreviousFrameSwitch")
        self.wire(now, "", s, "Current Frame")
        self.wire(before, "", s, "Previous Frame")
        return s

    def pair(self, i, default=0.0):
        key = "pair %d %g" % (i, default)
        if key not in self.shared:
            self.shared[key] = self.was(self.own(i, default), self.own(i + 1, default))
        return self.shared[key]

    def record(self):
        """The fish record as the world sends it (docs/AQUARIUM_PLATFORM.md says what each number means)."""
        if "record" not in self.shared:
            k = self.custom("k", "return float3(A, B, C);", {n: self.pair(K + 2 * i) for i, n in enumerate("ABC")}, 3)
            self.shared["record"] = {**{n: self.pair(i) for n, i in RECORD.items()}, "K": k}
        return dict(self.shared["record"])

    def extra(self, i):
        return self.pair(EXTRA + 2 * i)

    def seed(self):
        return self.own(SEED)

    # ---- small things
    def raw(self, name, body, width, inputs=None):
        if name not in self.shared:
            self.shared[name] = self.custom(name, body, inputs or {}, width)
        return self.shared[name]

    def mpc(self, name):
        s = self.scene
        if name not in s.vectors and name not in s.scalars:
            raise KeyError("%s is not in this scene's collection: Scene(..., scalars={%r: 1.0})" % (name, name))
        return self.once("CollectionParameter", collection=eal.load_asset(s.path("MPC_" + s.name)), parameter_name=name)

    def texture(self, name, default, kind="COLOR"):
        full = self.scene.path(default)
        if not eal.does_asset_exist(full):
            log("FAILED", self.scene.name, ": no texture", full, "(bring first)")
        return Graph.texture(self, name, full, kind)

    # ---- out
    def outputs(self, node, **pins):
        """outputs(c, BASE_COLOR="return", ROUGHNESS="Rough"): the material's pin = the node's output."""
        for pin, out in pins.items():
            self.to(node, out, pin)

    def moved(self, node, cm, out=""):
        """The material's movement (a world offset, cm) or None, and the most it is. In a tank the squash is added to both."""
        if isinstance(node, tuple):
            node, out = node
        s = self.scene
        if s.tank:
            node, out = aq_tank_shell.squash(self, s.tank, None if node is None else (node, out)), ""
        if node is not None:
            self.to(node, out, "WORLD_POSITION_OFFSET")
            setp(self.m, max_world_position_offset_displacement=float(math.ceil(cm + s.squash_cm)))      # the renderer stops a point there, and culls by it


class Stage(aq_level.Stage):
    """aq_level.Stage, where a mesh or a material is a name in the scene's folder or a full path."""

    def __init__(self, scene):
        aq_level.Stage.__init__(self)
        self.scene = scene

    def _asset(self, name):
        full = self.scene.path(name)
        a = eal.load_asset(full) if eal.does_asset_exist(full) else None
        if a is None:
            raise RuntimeError("no %s in the project: bring() and materials() first" % full)
        return a

    def instanced(self, label, mesh, rows, floats=0, sizes=1, material=None, **props):
        """Rows are [x y z, pitch yaw roll, one size (or three), floats ...]."""
        at = 6 + sizes
        bad = [i for i, r in enumerate(rows) if len(r) != at + floats]
        if not rows or bad:
            raise ValueError("%s: %s" % (label, "no rows" if not rows else "row %d has %d numbers, not %d" % (bad[0], len(rows[bad[0]]), at + floats)))
        sm = self._asset(mesh) if isinstance(mesh, str) else mesh
        worn = self._asset(material) if isinstance(material, str) else material
        if sizes == 3:
            return aq_tank_shell.instanced(self, label, sm.get_path_name(), worn or sm.get_material(0), rows, floats, **props)
        c = aq_level.Stage.instanced(self, label, sm, rows, floats, **props)
        if worn:
            c.set_material(0, worn)
        return c

    def mesh(self, label, mesh, material, loc=(0, 0, 0), scale=(1, 1, 1), r=(0, 0, 0), **props):
        a = self.actor(unreal.StaticMeshActor, label, loc, r)
        a.set_actor_scale3d(unreal.Vector(*scale))
        c = a.static_mesh_component
        c.set_static_mesh(self._asset(mesh) if isinstance(mesh, str) else mesh)
        if material:
            c.set_material(0, self._asset(material) if isinstance(material, str) else material)
        setp(c, **{**dict(cast_shadow=False, affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False, mobility=unreal.ComponentMobility.MOVABLE), **props})
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        return c


class Scene:
    def __init__(self, name, view=None, tank=False, vectors=None, scalars=None, cvars=None):
        if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", name) or name in NOT_OURS:
            raise ValueError("a scene's name is a folder of its own, like HomeReef: %r" % name)
        self.name, self.view = name, view or re.sub(r"(?<!^)(?=[A-Z])", "-", name).lower()
        self.folder = ROOT + "/" + name
        self.map = self.folder + "/" + name
        self.vectors, self.scalars, self.cvars = dict(vectors or {}), dict(scalars or {}), dict(cvars or {})
        self.tank = self._read("tank_shell.json") if tank else None
        self.squash_cm = 0.0
        if self.tank:
            if self.tank["folder"] != name:
                raise ValueError("the tank's record says its folder is %s: tank_shell_export.write(%r, %r, ...)" % (self.tank["folder"], self.view, name))
            deep = max(e["params"]["Box"][2] for e in self.tank["screens"].values())       # Box: width, height, depth, water level, metres
            self.squash_cm = 100.0 * deep * (1.0 - 1.0 / self.tank["k"])
        self._spec = self._view = None

    # ---- what it reads
    def _read(self, file):
        if FROM_HERE is not None:
            return FROM_HERE(self.view, file)
        p = os.path.abspath(os.path.join(WORK, "..", "assets", self.view, file))
        if not os.path.exists(p):
            raise RuntimeError("no %s: see aquarium/handover/platform/scene-script.md for what writes it" % p)
        with open(p, encoding="utf-8") as f:
            return json.load(f)

    @property
    def file(self):
        """aquarium/scene/<view>.json, as it was when this job began."""
        self._view = self._view or self._read("view.json")
        return self._view["scene"]

    @property
    def spec(self):
        self._spec = self._spec or self._read(self.view + ".json")
        return self._spec

    def camera(self, screen):
        self._view = self._view or self._read("view.json")
        cams = self.tank["cameras"] if self.tank else self._view["cameras"]
        if screen not in cams:
            raise KeyError("no camera for %r; there are %s" % (screen, sorted(cams)))
        return cams[screen]

    def path(self, name):
        return name if name.startswith("/") else self.folder + "/" + name

    def called(self, name, first="M"):
        """Rock -> M_<Name>_Rock; a name that has its M_, MI_ or L_ keeps it."""
        return name if re.match(r"(M|MI|L)_", name) else "%s_%s_%s" % (first, self.name, name)

    def species(self):
        s = self.file.get("species", [])
        return list(s.values()) if isinstance(s, dict) else s

    # ---- import
    def bring(self, only=()):
        """Only what has changed is imported; what is there is checked every time."""
        sp, only = self.spec, [only] if isinstance(only, str) else list(only)
        want = lambda n: not only or any(w.lower() in n.lower() for w in only)          # noqa: E731
        meshes, maps = ({n: r for n, r in sp[k].items() if want(n)} for k in ("meshes", "textures"))
        for w in only:
            if not any(w.lower() in n.lower() for n in [*meshes, *maps]):
                log("FAILED", self.name, ": nothing to bring is called", w)
        for n, r in meshes.items():
            if r["folder"] != self.name:
                raise ValueError("%s would land in %s, not in this scene's folder" % (n, r["folder"]))
        before = _stamps()
        with _inside(self.folder):
            aq_import.run({"textures": maps, "meshes": meshes})
        after = _stamps()
        fresh = {n for n in [*meshes, *maps] if before.get(self.path(n)) != after.get(self.path(n))}
        for n, r in maps.items():
            self._map(n, r)
        for n, r in meshes.items():
            self._mesh(n, r, fresh)
        log(self.name, ": brought", ", ".join(sorted(fresh)) or "nothing new", "; in the spec", len(meshes), "meshes,", len(maps), "maps")

    def _map(self, name, r):
        """It never streams (a set that comes in blurred for six seconds: live, 24 Dec), and its edges do as the spec says."""
        t = eal.load_asset(self.path(name)) if eal.does_asset_exist(self.path(name)) else None
        if t is None:
            return log("FAILED", self.name, ": no map", name)
        edge = unreal.TextureAddress.TA_CLAMP if r.get("address") == "clamp" else unreal.TextureAddress.TA_WRAP
        want = {"never_stream": True, **({"address_x": edge, "address_y": edge} if isinstance(t, unreal.Texture2D) else {})}
        if any(t.get_editor_property(k) != v for k, v in want.items()):
            setp(t, **want)
            save(t)

    def _mesh(self, name, r, fresh):
        ed = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
        sm = eal.load_asset(self.path(name)) if eal.does_asset_exist(self.path(name)) else None
        if sm is None:
            return log("FAILED", self.name, ": no mesh", name)
        lods, changed = r.get("lods", []), False
        if lods and (ed.get_lod_count(sm) != len(lods) + 1 or fresh & {name, *(l["mesh"] for l in lods)}):
            for i, l in enumerate(lods, 1):
                far = self.path(l["mesh"])
                if not eal.does_asset_exist(far) or ed.set_lod_from_static_mesh(sm, i, eal.load_asset(far), 0, True) != i:
                    log("FAILED", self.name, ": level", i, "of", name)
            ed.set_lod_screen_sizes(sm, [1.0] + [float(l["screen"]) for l in lods])
            changed = True
        for i in range(len(lods) + 1):
            how = ed.get_lod_build_settings(sm, i)
            if not how.get_editor_property("use_full_precision_u_vs"):                   # 16-bit coordinates: a point's place along a body in steps
                setp(how, use_full_precision_u_vs=True)
                ed.set_lod_build_settings(sm, i, how)
                changed = True
        if changed:
            save(sm)
        have, colours = ed.get_num_uv_channels(sm, 0), unreal.EditorStaticMeshLibrary.has_vertex_colors(sm)
        log(self.name, ":", name, "has", sm.get_num_triangles(0), "triangles,", have, "coordinate sets, vertex colours", colours)
        painted = r.get("painted", False)                              # the engine says False of a mesh that is white all over: nothing is lost then
        if have < r["uv_sets"] or painted and not colours:
            log("FAILED", self.name, ":", name, "needs", r["uv_sets"], "coordinate sets and its colours", painted, "; the importer kept", have, "and", colours)

    # ---- materials
    def code(self, *files, **numbers):
        """Shader files joined, @NAME@ filled in."""
        out = []
        for n in files:
            with open(os.path.join(PROJECT, "Shaders", n + ".hlsl"), encoding="utf-8") as f:
                out.append(f.read())
        s = "\n".join(out)
        for k, v in numbers.items():
            s = s.replace("@%s@" % k, number(v))
        left = re.findall(r"@\w*@?", s)
        if left:
            raise ValueError("%s: not filled in: %s" % (", ".join(files), ", ".join(sorted(set(left)))))
        return s

    def graph(self, name, **props):
        """A material rebuilt in place. A surface takes instances, Nanite and world-space normals unless `props` says otherwise."""
        plain = {} if "material_domain" in props else dict(used_with_instanced_static_meshes=True, used_with_nanite=True, tangent_space_normal=False)
        return Look(self, self.called(name), **{**plain, **props})

    def instance(self, name, parent, scalars=None, vectors=None, textures=None):
        parent = eal.load_asset(self.path(self.called(parent))) if isinstance(parent, str) else parent
        return aq_lib.instance(self.called(name, "MI"), parent, scalars, vectors, {k: self.path(v) for k, v in (textures or {}).items()}, path=self.folder)

    def collection(self):
        """MPC_<Name>. A parameter that is there keeps its identity (the materials refer to it) and takes the new value."""
        if not (self.vectors or self.scalars):
            return None
        m = ensure("MPC_" + self.name, self.folder, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
        for prop, cls, want in (("vector_parameters", unreal.CollectionVectorParameter, {k: unreal.LinearColor(*v) for k, v in self.vectors.items()}),
                                ("scalar_parameters", unreal.CollectionScalarParameter, {k: float(v) for k, v in self.scalars.items()})):
            have = {str(p.get_editor_property("parameter_name")): p for p in m.get_editor_property(prop)}
            m.set_editor_property(prop, [setp(have.get(k) or cls(), parameter_name=k, default_value=v) for k, v in want.items()])
        save(m)
        return m

    def _materials(self, make, only):
        only = [only] if isinstance(only, str) else list(only)
        for n in only:
            if n not in make:
                log("FAILED", self.name, ": no material", n, "; there are", ", ".join(make))
        self.collection()
        built = [n for n in make if not only or n in only]
        for n in built:
            make[n]()
        log(self.name, ": materials built:", ", ".join(built) or "none")

    def wear(self):
        """Every mesh of the spec that is in the project wears its material in slot 0: the plug-in draws a species with its mesh's own."""
        for name, r in self.spec["meshes"].items():
            if not r.get("material") or not eal.does_asset_exist(self.path(name)):
                continue
            mat = self.path(self.called(r["material"]))
            if not eal.does_asset_exist(mat):
                mat = self.path(self.called(r["material"], "MI"))
            if not eal.does_asset_exist(mat):
                log("FAILED", self.name, ":", name, "should wear", r["material"], ", which is not built")
                continue
            sm, m = eal.load_asset(self.path(name)), eal.load_asset(mat)
            if sm.get_material(0) != m:
                sm.set_material(0, m)
                save(sm)

    # ---- the level
    def row(self, at, size=1.0, yaw=0.0, pitch=0.0, roll=0.0, tv=None):
        """A place of the scene file (metres: x to the viewer's right, y up, z towards them; degrees) as a stage's row. tv: `at` is in that TV's tank."""
        o = self.tank["screens"][self.tank.get("stands_in", {}).get(tv, tv)]["origin"] if tv else (0.0, 0.0, 0.0)
        return [-100.0 * (o[2] + at[2]), 100.0 * (o[0] + at[0]), 100.0 * (o[1] + at[1]), float(pitch), float(yaw), float(roll), float(size)]

    def enter(self):
        """This scene's level open, made if it is not there; or an error, because what follows would land in whatever is open."""
        if eal.does_asset_exist(self.map):
            les().load_level(self.map)
        else:
            les().new_level(self.map)
        if not is_open().startswith(self.map + "."):
            raise RuntimeError("the level %s did not open; %s is open" % (self.map, is_open()))

    def leave(self):
        """The reef's level, which is what the shared session is left on (its lead, 24 Dec); loaded, never saved."""
        if not is_open().startswith(aq_level.LEVEL + "."):
            les().load_level(aq_level.LEVEL if eal.does_asset_exist(aq_level.LEVEL) else "/Engine/Maps/Entry")
        unreal._aq_scene = None
        unreal.SystemLibrary.collect_garbage()                       # the card's memory is short and shared
        log(self.name, ": left; open now:", is_open())

    def shells(self, st):
        """The inside of each TV's tank: a tank's dress() begins with this."""
        made = {tv: aq_tank_shell.shell(self.tank, tv, st) for tv in self.tank["screens"]}
        aq_tank_shell.fill(self.tank, st)
        return made

    def _posed(self, animals):
        """[(mesh, rows)] of the poses named, joined by +; "moment": the scene's own world at one second."""
        rows = {}
        for name in [a for a in animals.split("+") if a and a != "none"]:
            if name == "moment":
                some = self._read("moment.json")["animals"]
            elif name in self.spec.get("poses", {}):
                some = self.spec["poses"][name]
            else:
                raise ValueError("no pose %r; there are %s, and moment" % (name, sorted(self.spec.get("poses", {}))))
            for a in some:
                mesh = self.path(a["mesh"])
                if re.search(r"_v\d$", mesh) and not eal.does_asset_exist(mesh):
                    mesh = mesh[:-3]                                 # a look that is not made is drawn as the first, as the plug-in does
                rows.setdefault(mesh, []).append(a["row"])
        return list(rows.items())

    def level(self, dress, screen="south-screen", animals="none"):
        cam, posed = self.camera(screen), self._posed(animals)       # before anything is opened or cleared: a wrong name changes nothing
        self.wear()
        self.enter()
        st = Stage(self)
        st.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if not isinstance(a, unreal.WorldSettings)])
        dress(st, screen)
        for mesh, rows in posed:
            st.instanced(mesh.rsplit("/", 1)[-1], mesh, rows, len(rows[0]) - 7, mobility=unreal.ComponentMobility.MOVABLE, affect_dynamic_indirect_lighting=False,
                         affect_distance_field_lighting=False)       # as the plug-in's: they take light and give none back
        if not any(isinstance(a, unreal.PostProcessVolume) for a in st.acts.get_all_level_actors()):
            aq_level.post(st)
        aq_level.camera(st, cam)                                     # a still's; live, the plug-in brings its own
        if not is_open().startswith(self.map + ".") or not les().save_current_level():
            log("FAILED to save", self.map)
        log(self.name, ": level built for", screen, "with", len(st.acts.get_all_level_actors()), "actors; animals:", animals)

    def live(self, dress, need=None, screen="south-screen"):
        """What the plug-in needs (SMSubsystem.cpp, MakeSpecies): it draws a species with its mesh's own slots, and warns when a material may move a point
        less far than it has to. need: {mesh: cm of the body's own movement}; left out, the scene file's rows."""
        ok = True
        self.wear()
        rows = {r.get("mesh", ""): r.get("wpo_cm") for r in self.species()} if need is None else dict(need)
        for mesh, cm in rows.items():
            if not mesh.startswith(self.folder + "/") or cm is None:
                log("FAILED", self.name, "live: a row's mesh is its full path and it has a wpo_cm:", mesh, cm)
                ok = False
                continue
            for full in [mesh] + ["%s_v%d" % (mesh, v) for v in range(1, 8) if eal.does_asset_exist("%s_v%d" % (mesh, v))]:
                sm = eal.load_asset(full) if eal.does_asset_exist(full) else None
                m = sm.get_material(0) if sm else None
                if not m or not m.get_path_name().startswith(ROOT + "/"):
                    log("FAILED", self.name, "live:", full, "is not in the project" if sm is None else "wears no material of ours")
                    ok = False
                    continue
                far, asked = float(m.get_base_material().get_editor_property("max_world_position_offset_displacement")), float(cm) + self.squash_cm
                short = far < asked
                ok = ok and not short
                log("FAILED" if short else "", self.name, "live:", full, "wears", m.get_name(), "; may move %.0f cm, needs %.1f (%.1f its own, %.1f the tank's)" % (far, asked, cm, self.squash_cm))
        if not rows:
            log(self.name, "live: the scene file has no species")
        self.level(dress, screen)
        log(self.name, "live:", "ready" if ok else "NOT ready")

    # ---- a picture
    def still(self, out_dir, width=1280, height=720, warmup=60, percent=60, cvars=None, frames=1, fps=60, cost=False, quality="laptop"):
        """Movie Render Queue plays the saved level through its camera and writes PNGs; it returns at once, done.txt says when. frames: a clip (the water and
        the light move, posed animals stand). cost: the engine's own CSV profile of those frames."""
        if not is_open().startswith(self.map + "."):
            self.enter()
        here = "%s.%s" % (self.map, self.map.rsplit("/", 1)[-1])      # the level's own name, which need not be the scene's (a trial level beside the live one)
        if not is_open().startswith(here):                           # a play that cannot find its level never starts, and Unreal then falls at the next level it opens
            raise RuntimeError("no picture: %s is open, not %s" % (is_open(), here))
        name = "Seq_" + self.name
        if eal.does_asset_exist(self.path(name)):
            eal.delete_asset(self.path(name))
        seq = tools.create_asset(name, self.folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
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
        setp(job, map=unreal.SoftObjectPath(here), sequence=unreal.SoftObjectPath("%s.%s" % (self.path(name), name)), job_name=self.view)
        cfg = job.get_configuration()
        setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting), output_directory=unreal.DirectoryPath(out_dir),
             output_resolution=unreal.IntPoint(width, height), file_name_format="{frame_number}", use_custom_frame_rate=True,
             output_frame_rate=unreal.FrameRate(fps, 1), use_custom_playback_range=True, custom_start_frame=0, custom_end_frame=frames)
        cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
        cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
        setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting), spatial_sample_count=1, temporal_sample_count=1,
             override_anti_aliasing=False, engine_warm_up_count=warmup, render_warm_up_count=warmup, use_camera_cut_for_warm_up=False)
        cv = cfg.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting)
        tank = aq_tank_shell.LUMEN if self.tank else {}
        for k, v in {**QUALITY[quality], "r.ScreenPercentage": percent, **tank, **self.cvars, **(cvars or {})}.items():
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
        unreal._aq_scene = (ex, finished)                            # alive past this script
        sub.render_queue_with_executor_instance(ex)
        log("RENDER_STARTED")

    # ---- the six steps a scene's script exposes
    def steps(self, dress, make):
        """bring, materials, level, still, live, leave = S.steps(dress, {"rock": rock})"""
        def materials(only=()):
            self._materials(make, only)

        def level(screen="south-screen", animals="none"):
            self.level(dress, screen, animals)

        def live(need=None, screen="south-screen"):
            self.live(dress, need, screen)
        return self.bring, materials, level, self.still, live, self.leave


def _stamps():
    if not os.path.exists(aq_import.STAMPS):
        return {}
    with open(aq_import.STAMPS) as f:
        return json.load(f)
