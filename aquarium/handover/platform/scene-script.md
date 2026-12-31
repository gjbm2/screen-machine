# Getting a scene into Unreal: the scene script, its still, its import rows, its offline checks

**Ready** 11:26, 24 Dec. Run in Unreal at 13:27: the small example (one tank with the shell, two looks of a fish, a stone) was brought, built and pictured, and it looks as it should
(`<workspace>/renders/unreal/platform_first/0000.png`). Later: `live`, a coarser far shape, a clip and its cost profile. Before that it went through every offline check without a fault, and so did the big tank's and the shell's materials.
13:29: a fault of mine in `scene_still` stopped three of the tank shell's jobs at 13:26 (it took the shell's own `tank-shell.json` for a scene's import rows). Mended; a script with a record of its own there is left alone.

| Module | What |
|---|---|
| `aquarium/unreal/Python/aq_scene.py` | `Scene`: import, materials, level, still, live, enter, leave. Runs inside Unreal |
| `aquarium/tools/scene_glb.py` | `write_spec(...)`: the rows that say what to import; `pose(...)`: an animal for a still. Runs here |
| `aquarium/tools/scene_still.py` | the driver, as a job of the queue: it copies and loads what the scene's script imports, by itself |
| `aquarium/tools/unreal_dry.py ... --compile` | the whole script without Unreal, and every shader node through Microsoft's compiler |
| `aquarium/tools/shader_run.py` | a shader's own text run on numpy arrays, to lay a movement shader beside its Python |
| `aq_platform.py`, `Shaders/platform_*.hlsl`, `scene/platform.json`, `tools/platform_example.py` | the small complete example: a tank, a fish, a stone |

## A whole scene script, in few lines

`aquarium/unreal/Python/aq_cichlid.py`:

    import aq_scene
    S = aq_scene.Scene("Cichlid", tank=True, scalars={"Night": 0.0})      # the folder /Game/Aquarium/Cichlid, the view `cichlid`

    def rock():
        g = S.graph("Rock")                                               # M_Cichlid_Rock, in the scene's folder
        c = g.custom("rock", S.code("cichlid_rock", GRAIN=0.4),           # Shaders/cichlid_rock.hlsl with @GRAIN@ filled in
                     {**g.place(), "UV": g.node("TextureCoordinate"), "Map": g.texture("Map", "T_Cichlid_Rock_C")}, 3, [("Rough", 1)])
        g.outputs(c, BASE_COLOR="return", ROUGHNESS="Rough")
        g.moved(None, 0)                                                  # it does not move; in a tank this is what draws it where the water shows it
        return g.done()

    def dress(st, screen):                                                # the set and the lights, for BOTH TVs: live, they are one level
        S.shells(st)                                                      # a tank's dress begins with this: aq_tank_shell.shell() for each TV
        st.instanced("rocks", "SM_Cichlid_Rock", S.file["set"]["rocks"], **aq_scene.LIT)

    bring, materials, level, still, live, leave = S.steps(dress, {"rock": rock, "fish": fish})

## Scene(name, view=None, tank=False, vectors={}, scalars={}, cvars={})

| | |
|---|---|
| `S.name`, `S.view` | "HomeReef", "home-reef" (made from the name) |
| `S.folder`, `S.map` | `/Game/Aquarium/HomeReef`; `/Game/Aquarium/HomeReef/HomeReef`, which is the `map:` line of `exhibits/home-reef.yaml` |
| `S.file` | `aquarium/scene/<view>.json` as it is now. The driver and the dry run hand it over each time: never copy a number out of it |
| `S.spec` | what `write_spec` wrote: `S.spec["numbers"]`, `["meshes"]`, `["textures"]`, `["poses"]` |
| `S.tank`, `S.squash_cm` | the shell's record (`tank=True`), and how far the tank draws a point towards the glass at most; None and 0 without one |
| `S.camera(screen)` | that TV's camera, from the scene file's eye |
| `S.path("SM_X")` | the full path of a thing of the scene's own; a text that begins with `/` comes back as it is. Every `mesh`, `material` and `texture` below takes either |

`vectors`, `scalars`: the scene's own collection `MPC_<Name>`, which the service sets live as `mpc:<Name>.<parameter>`. `cvars`: render settings that its stills need (a tank's Lumen settings are put in by themselves).

**S.steps(dress, materials)** gives the six functions the driver calls. `materials`: {short name: function}, built in that order; `materials(["rock"])` builds one.

| Step | Does |
|---|---|
| `bring(only=())` | imports what has changed of the spec; `only`: words that a name must hold ("clown"). Then: whole-precision coordinates, levels of detail, no streaming, and it fails if a mesh lost a coordinate set or its colours (the engine reports none for a mesh that is white all over: that is no loss) |
| `materials(only=())` | the collection, then the materials |
| `level(screen="south-screen", animals="none")` | the scene's level, emptied and dressed again, with that TV's camera. `animals`: poses of the spec joined by `+`, or `moment` (below) |
| `still(out, w, h, warmup=60, percent=60, cvars=None, frames=1, fps=60, cost=False)` | one picture, or a clip of `frames` (water and light move, posed animals stand) |
| `live(need=None)` | each species' mesh and looks wear their materials; fails if a material may move a point less than the row's `wpo_cm` + `S.squash_cm`; saves the level with nobody in it |
| `leave()` | the reef's level, always |

## The material graph: `g = S.graph("Rock", **material properties)`

`aq_lib.Graph` with what the scenes share. A name without `M_`/`L_` in front becomes `M_<Name>_Rock`. Nanite, instances and world-space normals are on unless you say otherwise.

| | Gives |
|---|---|
| `g.place()` | {WP, Cam, Fwd, Near}: float3, float3, float3, float (cm) |
| `g.record()` | the fish record: {Phase, Amp, Bend, Pect, Pamp (floats), K (float3)}, this frame and the last alike |
| `g.extra(i)` | the species' own number `i` (`x[i]`), -1..1, the same way |
| `g.own(i)`, `g.pair(i)`, `g.was(now, before)` | instance float `i`; floats `i` and `i + 1` as now and before; any two nodes so |
| `g.seed()` | the instance's own 0..1 |
| `g.axis(x, y, z)` | that direction of the instance in the world, as long as its scale |
| `g.raw(name, body, width, inputs={})` | a small Custom node, made once |
| `g.calm()` | where the vertex would be if nothing moved it (cm) |
| `g.mpc(name)` | the scene's own collection. The reef's cannot be reached from here |
| `g.texture(name, map, kind="COLOR")` | `COLOR`, `NORMAL`, `LINEAR_COLOR`, `MASKS` |
| `g.vertex_colour()` | float4; also `g.vertex(node, out)`, `g.vector`, `g.scalar`, `g.custom` as in `aq_lib` |
| `g.outputs(node, BASE_COLOR="return", NORMAL="Nrm", ...)` | wires a node's outputs to the material's |
| `g.moved(node, cm, out="")` | the material's movement (a world offset, cm) or None, and how far it may go. **In a tank it adds the squash, and the squash to the limit.** Every material of a thing under water calls it, moving or not |
| `S.instance("Rock_Dark", parent, textures=, vectors=, scalars=)` | `MI_<Name>_Rock_Dark` |

`S.code(*files, **numbers)`: `Shaders/<file>.hlsl` joined, `@NAME@` filled with a number or a tuple. A token left over is an error.

## The stage: `dress(st, screen)`

`st` is `aq_level.Stage` with three changes. Everything is in Unreal's frame, cm.
- `st.instanced(label, mesh, rows, floats=0, sizes=1, material=None, **props)`: a row is `[x y z, pitch yaw roll, size, floats ...]`; with `sizes=3` three sizes.
- `S.row(at, size, yaw, pitch, roll, tv=None)`: such a row from a place of the scene file (metres); with `tv`, a place in that TV's tank (from the middle of the glass's bottom edge).
- `st.mesh(label, mesh, material, loc, scale, r, **props)`.
- `**aq_scene.LIT` on either: it casts shadows and gives bounced light (a rock). Left out, it does neither (a sheet of water).
- `st.actor(cls, label, loc, r)` for a light or fog. If `dress` places no post volume, the shared plain one is put in.

## Import rows: `write_spec`, called by the scene's exporter

    from aquarium.tools import scene_glb as G
    G.write_spec("cichlid",
        meshes={"SM_Cichlid_Mbuna": dict(material="Fish", uv_sets=3, looks={1: "Fish_Blue"}), "SM_Cichlid_Rock": dict(material="Rock", nanite=True)},
        maps={"T_Cichlid_Mbuna_C": ("mbuna_c.png", "color"), "T_Cichlid_Mbuna_N": ("mbuna_n.png", "normal")},
        numbers={}, poses={"first": [G.pose("SM_Cichlid_Mbuna", at=(0.1, 0.0, -0.2), length=0.09, yaw=90, amp=0.5)]}, waiting=())

Files are in `G.folder(view)`; a mesh's is `<its name>.glb` unless `file=` says otherwise. Kinds of map: `color`, `linear`, `mask`, `normal`, `hdr`.
A mesh row: `material`, `nanite` (False), `uv_sets`, `looks` {1..7: material}: the same shape in another skin, made as `_v1`; `lods` [(file, share of the picture's height)].
Also `add=[...]`: rows made ready by another tool (`scene_fish.write`'s); `name=`, `at=`, `scene=`: another name, folder of files or scene file than the view's own.
A mesh's name begins with `SM_<Name>`, a map's with `T_<Name>`.
It writes nothing and lists every fault at once when: a mesh is missing, has a point that is no number, faces wound against its normals, a closed shell wound inside out
(its faces turned inward, whether its normals agree with them or not: `G.check(path)["inside_out"]` counts those faces; open shells and two-sided sheets say nothing; 25 Dec, run 5),
a name inside that is not its own; a map is missing; a species row's `mesh` is not `/Game/Aquarium/<Name>/SM_...`,
names a mesh that is not in `meshes`, or has no `wpo_cm`. A species whose mesh is not made yet goes in `waiting` by its name: it is printed each time, and `live()` fails until it is there.
`strict=False` prints the faults and writes nothing.

`G.pose(mesh, at, length, yaw, pitch, roll, phase, amp, bend, pect, pamp, k, x, seed)`: world metres and degrees, `protocol.py`'s angles (yaw 0 = away from the viewer, + = to the right; pitch + = nose up; roll + = right side down).
In a tank `at` is the true place; the material squashes it.

**From the scene's own world, in place of poses made by hand:** `python -m aquarium.tools.scene_glb moment cichlid --at 40` steps the world of `exhibits/cichlid.yaml` to second 40 and keeps that moment; then `level('south-screen', 'moment')`. (Tried on the twenty barbs of `test_scenes.py`: every place within 0.0005 cm of the world's, nose and back within 0.003 degrees.)

## Checks before a job

    CPU=aquarium/tools/builder_cpu.sh
    $CPU python -m aquarium.tools.unreal_dry aq_cichlid "bring()" "materials()" "level('south-screen', 'first')" "still(TMP)" "live()" "leave()" --compile

`--compile` was given two broken shaders and named both (a wrong name; a constant array, which dxc accepts and the engine reads as zeros). It ends with NOTHING PROVED when Windows
does not start its compiler, as it did for ten minutes on 24 Dec with the machine full: run it again then.
It needs no table: it follows the graph for the width of every input and gives each Custom node to dxc. A node whose width it cannot follow is listed as NOT CHECKED, never passed over in silence.

    from aquarium.tools.shader_run import compiled, far
    f = compiled(text, inputs={"LP": 3, "Phase": 1}, outputs={"Turn": 1})     # the filled-in text; widths
    got = f(LP=points, Phase=0.25)                                             # {"return": n x 3, "Turn": n x 1}; one number stands for all points; vectors come back as rows
    far(got["return"], from_python)                                            # {"typical": , "worst": }

## The job

    PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
    $PY add platform --minutes 5 --who "Aquarium scenes" \
        "scene_still --module aq_platform --name platform_first --steps bring,materials" \
        "scene_still --module aq_platform --name platform_first --steps level,still --size 1280x720 --call \"level=level('south-screen', 'first')\" --rest \"level()\""
    $PY wait <id>

What it took, 24 Dec at 13:23, on a full machine (so: what to expect, not a measure): bring 43 s (2 meshes, 3 maps), materials 128 s (2 of the scene's, and the shell's 6, which have been in the project since 13:40 and which no scene builds), level 32 s, the still 7 s,
`--rest` 48 s, `leave()` 2 s each time. It had waited 34 minutes for its turn.
A second job (13:29, waited 41 minutes): `--steps bring,live` 3 s and 26 s, `leave()` 22 s; then a clip of 60 frames with `--cost` and `--call "still=still({out}, {w}, {h}, frames=60, cost=True)"`: level 4 s, the clip 55 s.
`live` said *ready*: "may move 20 cm, needs 19.9 (4.0 its own, 15.9 the tank's)". The profile is `cost.csv` beside the pictures: read on a full machine it says nothing about the cost of a scene, only that the measuring works
(medians of its frames: card 9.9 ms, 329 draws, 1280 x 720 at 60 %, on the P4000).
In both the water and its mirrors move and the posed fish stand, as they should: a moving fish is the live scene's, or a sheet of `moment`s.

The first time, `bring` failed: the engine says a mesh whose colours are white all over has none. It is now only asked of a mesh that is painted.

No `--shaders`: the driver copies the scene's script, every `aq_*` module it imports that is not one of the reef's own, and every shader those name, prints them, and loads them in order. `live` takes its limits from the scene file.

## What write_spec says of kelp and home-reef, 13:53, 24 Dec

Their own exporters, run into a folder of mine (`<workspace>/assets/platform/check/<view>/`; home-reef's took 16 minutes on the full machine: its builder may copy the files from there), then `write_spec(..., strict=False)`.
- **kelp:** all 37 meshes and 5 maps are sound. **All eight species have no mesh yet** (Blacksmith, Surfperch, Senorita, BlueRockfish, Garibaldi, GopherRockfish, LeopardShark, HarbourSeal): name them in `waiting` until they are made.
  Small: 2 % of the faces of `SM_KelpHoldfast_Young_L1` and 1.6 % of `SM_KelpHoldfast_L1`'s are wound against their normals (dark flecks at worst); the boulders and urchins have some faces of no size at their two ends, which the importer drops.
- **home-reef:** all 14 meshes and 4 maps are sound (its rocks: 1 to 2 % of the faces wound against their normals). **Its six species rows do not name a full path** (`SM_HomeReef_Clown` must be `/Game/Aquarium/HomeReef/SM_HomeReef_Clown`): the plug-in would draw none of them.
  Four have no mesh yet (Tang, Shrimp, Seahorse, Mandarin). **The row `anemone` names `SM_HomeReef_AnemoneFoot`, and the exporter makes `...FootA` and `...FootB`**: two different animals, not two skins of one, so either two rows, or A as the plain mesh and B exported again as `SM_HomeReef_AnemoneFoot_v1` (the plug-in's look 1; a look may have a shape of its own).

## Not proved yet

- `level(..., "moment")` in Unreal: the kept moment itself was checked against its world, the level reads it by the same rows as a pose. A look that is not made (`_v3`) falling back to the plain mesh: the same.
- An example fish moved by the plug-in: no service has run this scene, and none should.
- Left in the project by the example's first run: `/Game/Aquarium/Platform/ShellHere`, seven small files that nothing uses. They may be deleted.

**Meshes found inside out when the shell check came in (25 Dec, run 5; every .glb in the workspace's assets).** Their next `write_spec` lists them until they are turned:
home-reef `SM_HomeReef_Seahorse` (and `_v1`, `_v2`): the body (221,056 faces) and one of each pair of eye pieces, normals turned in with them;
terrarium `SM_Terrarium_Frog` (and `_v1`): its two eyes (720 faces each); `SM_Terrarium_Litter_North` (20 shells, 8,800 faces) and `_South` (34 shells, 14,960 faces).
Not through `write_spec`, so only told here: the reef's rocks in `framework/` (20 files), `framework_next/` (20) and `framework_before_24dec/` (27) have 1 to 4 small closed shells
inside out each (12 to 120 faces), and 3 to 13 % of their faces against their normals already.
