# Terrarium, stage "together" (Run 5, 25 Dec 2026)

The view made ready for Unreal, offline: the Unreal script, the vertex shaders and their offline proof, the export, the record for the scene switch.
No Unreal was run and no card was made. Begun 25 Dec after `mend.md`; no earlier builder had begun it.

## What there is

| File | What |
|---|---|
| `aquarium/unreal/Python/aq_terrarium.py` | the scene's script on `aq_scene.Scene("Terrarium", tank=True)`: `bring`, `materials` (set, turtle, frog, boa, fish, instances), `level(screen, animals)`, `still`, `live`, `leave` |
| `aquarium/unreal/Shaders/terrarium_turtle.hlsl` | the turtle's pose from its record (41 extras, k, bend): `terrarium_turtle.pose()` and `elbow()` line for line; the normal turned with the skin |
| `aquarium/unreal/Shaders/terrarium_turtle_skin.hlsl` | its surface: the maps, horn and skin, the eyeball and its lid (x[40]), wet (x[39]) |
| `aquarium/unreal/Shaders/terrarium_frog.hlsl` | the frog's eleven bones from amp (reach) and bend (crouch): `terrarium_frog.pose()` line for line |
| `aquarium/unreal/Shaders/terrarium_boa.hlsl` | the boa's skin laid along SHAPE row 0 (the plug-in's points) and its head on the record: `terrarium_boa.pose()` and `backs()` |
| `aquarium/unreal/Shaders/terrarium_set.hlsl` | the still things: maps, wet and darker under the water and in a damp band above it |
| `aquarium/tools/terrarium_engine.py` | `record`: tank_shell.json (both enclosures, the scene file's lamps, back and ends "none": the view draws its own walls) and terrarium.json (the import); `moments`: the world's animals at two seconds, and points.exr (the boa's line, for a still) |
| `aquarium/tools/terrarium_move_check.py` | each move shader run as C++ beside the Python on every vertex (`aquarium/tools/shader_run.py`) |
| `aquarium/handover/wip/terrarium/terrarium.yaml` | the record for the scene switch, with the exact list of what is published |

The scene file's boa row now names `SM_Terrarium_Boa` (it named a head mesh that was never made), `wpo_cm` 200: the body is laid up to 1.6 m from the record's place.

## How to run it

    G=aquarium/tools/builder_cpu.sh
    $G python -m aquarium.tools.terrarium_export                    # the meshes and maps (and terrarium_fish export, terrarium_frog export): already made
    $G python -m aquarium.tools.terrarium_engine record             # tank_shell.json and terrarium.json
    $G python -m aquarium.tools.terrarium_engine moments --at 40,70 --seed 2      # the poses a, b, moments.json, points.exr
    $G python -c "from aquarium.tools import scene_glb as G; print(G.refresh('terrarium'))"      # view.json
    $G python -m aquarium.tools.terrarium_move_check 60 all         # turtle, frog, boa: millimetres and degrees
    $G python -m aquarium.tools.unreal_dry aq_terrarium "bring()" "materials()" "level('south-screen')" "level('north-screen', 'a')" "still(TMP)" "live()" "leave()" --compile

## The checks

(filled in below as they ran)

**The move shaders beside the Python** (`terrarium_move_check.py`; the shader text compiled as C++ in single precision, every vertex, the record rounded as sent):
- turtle: 62 poses (every turtle every 6 s of 60 s of the climbs harness, seed 2: roaming, leaving, lying, basking; and the rest and swimming poses) x 48,387 vertices: **worst 0.000 mm** (99 in 100 under 0.0001 mm).
- frog: 150 poses (a grid of reach and crouch, and the world's frogs every half second for 30 s) x 34,040 vertices: **worst 0.0000 mm**.
- boa: 12 moments (by day and at dusk, every 5 s) x 24,336 vertices, the line read from a points texture as the plug-in fills it: **worst 0.0018 mm**.
- Normals (the shader turns the rest normal with the skin; the check works the posed mesh's own normals out afresh): frog median 0.0, 95 in 100 under 10.9 degrees (after the first try turned them from the
  bones as made, not as at rest: median 32 degrees, fixed); boa median 2.8, 95 under 10.8, 99 under 29.5 (the body's normal is the ellipse's own); turtle: see below.
- Turtle normals, by part (scratch `norm2.py`, `norm3.py`; 12 poses of the 62): shell and head exact (0.0), neck median 0.5 and 99 in 100 under 11.9 degrees; over all vertices median 0.0, 95 under 7.3, 1.1 % over 60.
  Those over 60 are on the legs (about 5 % of a leg's vertices, at the knee, s near 1, and the ankle, s near 2; fewer at the root). **88 % of them sit next to a face that the pose itself turns over**: on the inside of a sharp bend the leg,
  a tube swept along its bent line, folds into itself, in `terrarium_turtle.pose()` and in the shader alike (they agree to 0.000 mm). The afresh normals there are of a crumpled patch, not a fault of the shader's; the shader's turned normal is the
  skin's and is the better one to light it with. Blending the loose skin at a root by (1 - stay) changed little (it was not the cause). Left: what a viewer could see is a crease on the inside of a tightly bent knee, mostly hidden inside the leg.
  To mend it later: thin the tube on the inside of a bend (radius no more than the bend's own), in the pose and the shader together.

**The export and the dry run** (jobs 8 to 13):
- `scene_glb`'s new check (closed shells wound inside out) found the frog's eyeballs and the litter's leaves wound inward. Both exports now turn every closed piece outward by the check's own rules (`terrarium_frog.outward`,
  `terrarium_export.outward`; open pieces are left as they are): the frog and its second look, then `terrarium_export litter nomaps` (the meshes again, the maps unchanged: the uvs are the same).
- Poses: `scene_glb._drawn` names a look `_vN`; the turtle and the tetra have no file of their own for some looks (they are drawn as the first, by the plug-in's and the level's rule), and `write_spec`'s pose check counted that as a fault.
  `terrarium_engine.spec` names the plain mesh in a pose when a look has no file.
- `terrarium_engine spec`: **terrarium.json, 23 meshes, 46 maps, poses a and b.**
- `unreal_dry aq_terrarium "aq_tank_shell.materials()" "bring()" "materials()" "level('south-screen')" "level('north-screen', 'a')" "still(TMP)" "live()" "leave()" --compile`: **clean, 56 Custom nodes (44 different), 527 wires, 0 wrong, 0 not checked; every shader through dxc.**
  Found on the way and fixed: the turtle's move shader named a parameter `out` (an HLSL word: the C++ check took it, dxc did not); the fish's `lit` reads the shell's collection, so the shell's own materials come first (as they will in the project).
  `scene_still` must be told `--shaders 'fish_skin.hlsl'` (the platform's fish skin, which it copies only when named): in the engine steps.

## What is approximate or not proven (for the engine stage)

- **Not one picture from Unreal yet.** Everything above is proven offline: the moves to the millimetre, the graphs' wires and every shader through dxc. Light, tone and the materials' look are not judged at all.
- The set's colours are dark (the far walls about .015, the leaves about .05 albedo) and `GAIN` in `aq_terrarium.py` is 1 for all but the leaves' and moss's light through them. The first empty still decides both, with the lamps' power (`tanks[].lamps` in the scene file).
- The boa's body is laid along the plug-in's points texture (row 0, and row 80 the frame before). The check reads it as the plug-in fills it, but the plug-in's SMPointsTexture has not been seen working with this view; the still uses
  T_TerrariumPointsStill from `points.exr` (seed 2 at 40 s).
- Looks: the turtle has 3 and the tetra 3, but only the first two of the tetra and the first of the turtle have files of their own; the others are drawn as the first (the plug-in's rule). The frog's second look is its own mesh (colours on its points).
- The turtle's legs fold into themselves on the inside of a sharp knee or ankle (above): a crease that may show on a tightly bent leg.
- The fish are the platform's (`aq_scene_fish`, `FishClear`: clear water, 3 cm), lit by the shell's lamps through its collection.

## The world on its real shapes (step 1; one round, shared with `mend.md`'s rounds 1 and 2)

`terrarium_film` draws every animal from what the engine is sent, on its real shape (the turtle's skin from the export, the frog's, the boa's line, the fish's rings and fins), through both TVs with the standing eye, at single size
(`SCENE_FILM_SS=1`). Takes: seed 2 (70 s), seed 1 (60 s), seed 4 (70 s), each asked `turtle_climb` at 10 s. Sheets in `<workspace>/assets/terrarium/world/mend-r1-*.jpg`, `mend-r2-*.jpg`.
- Hinges: the turtles' legs bend at the knee and the ankle and leave the shell as one skin; in the stroke strip (0.2 s apart) nothing tears or stretches; the feet fan in the power stroke and fold coming forward. The neck lies out along the bank
  or the log, or lifts the head. The boa lies coiled on its branch (one soft tube, no seams).
- Sizes: a turtle (27 cm) fills a sixth to a quarter of a TV's width, by how near the glass it is; the tetras are specks and the silver dollars coins, right beside a 27 cm shell.
- How they live: two bask on the log for the whole of every take, still, legs splayed back (the film's 0:28 and 3:06); one swims below; the right tank's turtles haul out on its bank and rocks, climb on one another and go in again;
  the frogs hop every few seconds on the right.
- Not judged here: the frogs at a size where their legs can be seen (`terrarium_motion_film` builds the whole picture's buffers even when cropped: a frog close-up took 19 GB and was stopped). Their pose is proven by the move check, and the
  next stage's first still with the hero posed should include a frog.
- Fixed from this round: the turtle that went over backwards off another's back, and the turtle on its back under water holding the log (`mend.md` round 3).

## Where it stands

Done: the Unreal script (`aq_terrarium.py`: bring, materials, level, still, live, leave), five shaders (turtle move and skin, frog, boa, set), the offline proof (turtle 0.000 mm, frog 0.0000 mm, boa 0.0018 mm; everything that moves reports
its previous position: the turtle and frog through the record's previous values, the boa through row 80 of the points), the dry run clean for both TVs through dxc, the export (23 meshes, 46 maps, poses a and b, tank_shell.json with both
enclosures), `terrarium.yaml` with the list of what is published, and `terrarium.md`'s "Next: in the engine".
Not done: anything in Unreal (by the brief); the frogs on film at a judging size. Still wrong in the world: its cost (about 8 ms a step against 6.0; `mend.md`).
The world changed after the dry run (round 3: the turtles' heave and the upset rule): neither touches a shape or a pose, so the shaders and the export stand.
