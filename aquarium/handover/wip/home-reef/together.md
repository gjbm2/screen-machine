# home-reef, Run 5, stage "together" (25 Dec, from 06:35, alongside the mend's last rounds)

One builder, alone. Make the view ready for Unreal, offline, without Unreal. Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/home-reef-5/`.

## What I built

**The engine's script, `aquarium/unreal/Python/aq_home_reef.py`,** on the shared scene module (`aq_scene.Scene("HomeReef", tank=True)`): `bring`, `materials`, `level`,
`still`, `live`, `leave`. Only `/Game/Aquarium/HomeReef/` and its own level. Its header says what each part is. In short:
- **The tanks:** `S.shells(st)`, one enclosure for each TV from `<workspace>/assets/home-reef/tank_shell.json` (`home_reef_engine shell`: each tank's `shell` row of the
  scene file, the TVs taken left to right as the scene file's tanks go). Lamps: each tank's `shell.lamps` (two narrow pools from above each, added in the mend stage). No shell file edited.
- **The set** (stones, rubble, fans, weed, corals): never moves, so each piece is one instance squashed 1 / K toward the glass, as the goldfish's and the planted tanks'. Which TV each
  stands behind is in the spec's `numbers.set`. `M_HomeReef_Rock` (vertex colour, its alpha the shade of its own hollows, `Wet` 0.45), `M_HomeReef_Growth` (two-sided, light through).
- **The animals,** the plug-in's, each species' mesh wearing a material that moves it exactly as the world's Python does:
  - clownfish, tangs: the platform's `Fish`; mandarins: `FishClear` (aq_scene_fish).
  - seahorses: `M_HomeReef_Painted_Seahorse`, `Shaders/home_reef_seahorse_move.hlsl`. The one skin bent along its middle line from the record (curl, bow, snap in K; the head's turn
    in Bend; the back fin's wave and the side fins' flutter). The heading is closed-form (each of Line()'s bends integrates to a smootherstep of the plan's place, the coil to a polynomial),
    the place by Simpson's rule on 32 pieces from the trunk's middle; normals turned with the line. No constant arrays.
  - shrimps: `M_HomeReef_Painted_Shrimp`, `Shaders/home_reef_shrimp_move.hlsl`: the gait, the feet held while the body rocks, the feelers' sweep, the swimming legs' beat (to the
    record's `pect`, the rocking's rhythm: the record has no other clock).
  - anemones: the plug-in places the foot (column, disc, mouth; `M_HomeReef_AnemoneFoot`, still). The fingers are the level's own meshes, `SM_HomeReef_AnemoneA` and `B`
    (now fingers only), placed at their discs; `M_HomeReef_Anemone` lays every vertex on the world's nine points of its finger, which the plug-in keeps in `T_HomeReef_Points`
    (an `SMPointsTexture`; rows the points, columns the fingers, the frame before 80 rows down): `Shaders/home_reef_fingers_move.hlsl`, Catmull-Rom through the nine points
    and the side carried ring to ring without twisting, exactly `home_reef_anemone.Crown.points()`. The frame data rides in UV sets 2 to 5 (ring and turn, radius, the finger's
    two side vectors); the instance's own float is the mesh's first column. A still has no plug-in: `level(..., "moment")` dresses the fingers with `MI_HomeReef_Anemone_Still`,
    which reads `T_HomeReef_PointsStill` (an EXR of the moment's points, `home_reef_engine moment`).
- **Light and tone:** the shell's lamps, fill and haze, and the shared post (`aq_level.post`, through `aq_scene`); no Film* value, no look of our own.
- Everything that moves in a vertex shader says where it was last frame: the record's pairs (`g.record()`), and the fingers' `Old` switch (`g.was`) to the points' frame before.

**`aquarium/tools/home_reef_engine.py`:** `shell` (tank_shell.json), `moment SECONDS` (moment.json and the still's points: scene_glb.moment's work, done here because that one
finds a world only through `aquarium/exhibits/<view>.yaml`, which this view must not have yet), `numbers` (what the shaders' @NAME@s are filled with, from the Python's own constants:
the export puts them in the spec, the move check fills the text the same way).

**`aquarium/tools/home_reef_move_check.py`:** each movement shader's own text (shader_run) beside the Python on every vertex.

**The export** (`home_reef_shapes export`): the fingers' meshes are fingers only, with UV sets 2 to 5; the foot wears `AnemoneFoot`; the spec's numbers carry `set`, `anemones`,
`shaders`; the still's points map. The scene file: shrimp `wpo_cm` 3 to 7 (the feelers sweep 5.7 cm), seahorse 2 to 6 (letting go uncurls the tail 4.7 cm from the drawn shape).

**The films:** `home_reef_shapes film OUT START SECONDS [close]`: both TVs side by side, everything in its real shape and skin, the world stepped between frames.
The shapes' film (`tank_things`) now poses the shrimp and the seahorse from the records the plug-in gets (`record_pose`), as the shaders do: it had drawn the shrimp's legs still
(amp 0) and the seahorse's side fins at a fixed half.

**`aquarium/handover/wip/home-reef/home-reef.yaml`:** the record for the scene switch, with the files to publish.

## How to run it

    CPU=aquarium/tools/builder_cpu.sh
    $CPU python -m aquarium.tools.home_reef_engine shell
    $CPU python -m aquarium.tools.home_reef_shapes export                 # 8 to 15 minutes when the stones are made again
    $CPU python -m aquarium.tools.home_reef_engine moment 40
    $CPU python -m aquarium.tools.home_reef_move_check                     # about 2 minutes
    $CPU python -m aquarium.tools.unreal_dry aq_home_reef "bring()" "materials()" "level('south-screen', 'none')" "level('north-screen', 'none')" "level('south-screen', 'moment')" "still(TMP)" "live()" "leave()" --compile
    SCENE_FILM_SS=1 $CPU python -m aquarium.tools.home_reef_shapes film OUT.mp4 30 8

## The checks

- **The export** (08:21, 75 s with the stones cached, 0.66 GB): 37 meshes, 11 maps, `write_spec` clean. scene_glb's new check (06:34) found every face of the
  seahorse wound inside out (the skin's own winding is the other way round): the export now turns each closed piece of it outward by its signed volume
  (`_shells_outward`; a plain flip turned the eyes inside out). Checked: 0 inside out, 2 closed shells, winding and normals agree everywhere.
- **The moment** (`home_reef_engine moment 40`): 17 animals at 40 s; `T_HomeReef_PointsStill.exr` 460 fingers.
- **The movement shaders beside the Python** (`home_reef_move_check`, the text as the engine gets it, compiled, far from the origin, turned):
  fingers worst **0.0012 mm** (typical 0.00017) over 6 s of the world and a gust; seahorse worst **0.129 mm** at 17 cm (typical 0.010; its normals within 2.5 degrees of
  the posed mesh's in the worst pose: the shader turns them with the line, the mesh's own are made fresh); shrimp **0.0000 mm**.
- **`unreal_dry` with `--compile`** on bring, materials, level for both TVs (nobody, and the moment), still, live, leave: **clean**, 34 Custom nodes, 276 wires
  (`--set get_editor_subsystem.return_value.get_num_uv_channels.return_value=6`: the stand-in importer has to say the anemone kept its six coordinate sets).
  The first run found `line` taken as a name in the fingers' shader (a reserved word in HLSL: a geometry shader's input kind); it is `curve` now. The move check had passed it.
  Two nodes not checked by the dry run: the platform's `M_HomeReef_Fish` and `_FishClear` (the shared collection's `Lamp`, made by the shell in the same run).
- **The tests:** `test_scenes.py -k home-reef` 8 passed, cost middle 4.26 ms, 95 in 100 under 6.36 ms (the rule: the middle under 6.0). `test_home_reef.py` (4 minutes)
  first failed: a seahorse's lean drove it 16.5 mm through its fan (the mend's new lean; mend.md round 4 has the cause and the change). After: 15 passed; deepest: body 2.2 mm,
  tail 3.8, out of the box 2.6, two animals 0.6, seahorse 2.0, shrimp 0.0; chatter at most 0.149 of steps.


## The films on the real shapes (scratch: `t1-*`, `t2-*`)

### Round 1: each tank's piece of glass where its animals live (`film t1-close.mp4 40 8 close`, single size, 640 x 360 a TV, 15 a second, 4.7 minutes)

Sheets: `t1-sheet.jpg` (six frames 1.5 s apart, both tanks), `t1-hero.jpg` (the anemone and its clowns, four frames 2 s apart, enlarged), `t1-horse.jpg` (the seahorses on the big fan),
`t1-compare.jpg` (two of the film's frames over two of ours).
- **On the real shapes nothing tears or stretches.** The clowns' fins stay on their bodies through their turns; the fingers bend along their length and their bulbs stay round; the
  seahorse's tail, coronet and snout hold together (one in profile on the right reads as the photographs; the one on the big fan faces the glass, and from the front a seahorse is a
  ribbed rod, as it should be). Sizes: the clowns beside the fingers and the seahorses beside the fans as in the photographs.
- The three worst differences from the film:
  1. Some long outer fingers stand up as straight spikes; the film's long ones curl over (mend round 2's point 3, unchanged).
  2. The flesh is a dull rose and its bulbs hardly read at this size; the film's fingers glow salmon with paler bulbs (light through the flesh, and the lamp: the engine's).
  3. The stone is grey-olive and evenly pitted; the film's is chalk-cream (the engine's light first, then its colour).
  None of them is the real shapes' fault: nothing changed for them in this stage.

### Round 2: both TVs whole (`film t2-whole.mp4 90 6`, single size, 4 minutes; the moment for the stills made again first, the seahorses' lean having changed)

Sheet: `t2-sheet.jpg` (four frames 2 s apart, both TVs).
- Each animal is where its kind lives and doing what it does: the tangs grazing along the stone and crossing, the clowns in and over the hero anemone, the seahorses held on the
  fans and the weed (one turning on its hold, one swimming low), the mandarins picking over the sand in front of the stones, the shrimps on their ledges. Sizes through the glass
  from the standing eye read as the photographs' (a seahorse 30 to 45 px of a 640 px TV at 20 to 40 cm behind the glass). Nothing torn or stretched.
- The three worst differences a viewer would see in these pictures:
  1. **The bed** is the films' stand-in (`_sand`): a sheet starting at the glass 4 to 5 cm up, with water and the stones' undersides showing below it. In the engine the shell's bed
     is a solid section against the glass at the picture's foot (`substrate` 0.05 and 0.04 m, aquarium/handover/tank-shell.md), which hides them. The pictures only.
  2. **No walls, no lamps:** the set stands in plain blue; the shell's end walls, back, surface and lamps are the engine's. Until then the stones read as models on a sheet.
  3. **The seahorses are small and few against the fans' size;** they hold on in open twigs rather than against coral and rock (mend round 2's point 2, layout).
- Nothing changed after this round: the first two are the engine's; the third is the layout's.

## What is still wrong

- The anemone's long outer fingers stand as straight spikes; the film's curl over (the world's own `arch` fingers: change the model there, then re-export).
- Held seahorses change pose in half of the 2-s pairs; the film's in most (mend.md round 4).
- The seahorse tank's perches are open twigs; the film's seahorses hold on against coral and rock (layout).
- Not seen yet: any of it in Unreal. The light through the fingers, the stone's colour (`FromSrgb`, `Wet`), the lamps' pools: all first in the engine's stills (home-reef.md, "Next: in the engine").
- The shrimp's swimming legs beat to its rocking (`pect`): the record has no clock of their own. Right on the shader's side (checked exactly); whether it reads as the film's is the engine's look.

## Next stage first

The engine's jobs in aquarium/handover/home-reef.md, "Next: in the engine", in order. Check first that the session's plug-in has `SMPointsTexture`.
