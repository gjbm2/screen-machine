# The planted view: shapes and skins (stage "shapes")

Made 24 Dec. The left TV's animals and set, for the view's first test: discus (the hero), cardinal tetras, roots, leaf litter, sand. A neon (the right tank's fish) came
nearly free with the cardinal. The right tank's plants and stones, and the small animals of either tank, are not begun.

## What there is

| file | what |
|---|---|
| `aquarium/tools/planted_discus.py` | the discus: one shape, four looks (`green`, `brown`, `blue`, `barred`), as recipes for the shared small-fish tool |
| `aquarium/unreal/Shaders/planted_discus_move.hlsl`, `planted_discus_skin.hlsl` | its own two pieces for the shared fish material (`own_move`, `own_skin` of `aq_scene_fish.fish`): back and belly fins laid back or spread, their soft rear edges rippling; bars that darken |
| `aquarium/tools/planted_tetra.py` | the cardinal in two looks and the neon in two (begun from `wip/platform/fish/kinds.py`'s trial cardinal) |
| `aquarium/tools/planted_set.py` | wood, leaves, twigs, sand, all read off `aquarium/scene/planted.json`: a fish steers clear of what is drawn |
| `aquarium/tools/planted_skins.py` | the set's tiles |
| `aquarium/unreal/Shaders/planted_set.hlsl` | the paint of all four (a Custom node's text) |
| `aquarium/tools/planted_shapes.py` | the pictures for judging, through the real pane |
| `aquarium/tools/planted_export.py` | the export |

Run from the repo root:

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools"
    $CPU.planted_shapes sides OUT.jpg       # also: faces, tetra, poses, life, tv [--window=x0,x1,y0,y1 --px= --bare --only=N]
    $CPU.planted_set tiles OUT.jpg
    $CPU.planted_export                     # meshes, maps, shapes.json into <workspace>/assets/planted/ (needs planted_shapes for nothing)

Building the four discus takes two to seven minutes by the machine's load, kept in `~/.cache` until `planted_discus.py` changes; the wood one to three.

## How they are made

- **Outline and marks** were read off side-on photographs laid straight on one grid of body lengths (snout 0, tail's edge 1): 029, 030, 031 and 007 for the four looks,
  023, 025, 008 for thickness and face, 038, 044, 033 for the tetra. Credits: `<workspace>/assets/planted/references/planted_photo_sources.txt`. No photograph's pixels are in any map.
- **The discus's lines are grown, not drawn** (`maze`): a reaction pattern settles from noise at the photographs' own spacing (0.036 of a length), led along the outline near the
  edge and level in the middle; low on the flank it is given more light, and breaks into dots by itself, as on 031.
- **The bars** are painted faint and darkened by the shader (record `x[2]`). `BARS` in the recipe is the one place they are written.
- **Clear fins** let light by at their rays too (`clearer`): the shared tool leaves every ray solid and a tail then reads as a yellow comb.
- **Wood**: the scene's limbs, those that carry on from one another joined, as soft curves; each tube pushed out to the skin of all of them melted together. The scene's capsules
  are only where they were: the drawn wood leaves them by at most a third of its radius.
- **Sand** has its own section against the glass (5 cm at the pane), so the bed meets the picture's bottom edge.

## What the motion needs, and has

Fish meshes: one body length long, nose -Z, back +Y, origin at the turning place (`body.pivot`: discus 0.44, tetra 0.30 from the snout). Vertex data on every fish:
- UV0 the map; **UV1** x the place along the spine 0..1, y the part (0 body, 1 eye, 2 back fin, 3 belly-rear (anal) fin, 4 tail, 5 side fin, 6 belly fin);
  **UV2** x how far out along the side fin 0..1, y its side (+1 right, -1 left, 0 not a side fin). Colour: r side fin, g thin membrane, b eye.
- **Hinges:** the side fins turn about their roots by the shared `fins_move.hlsl` (root, arm and chord are in the vectors `Root`, `Arm`, `Chord`, measured off the mesh). The back and
  belly fins are laid back or raised by `Raised` (x[3]) from the flesh's outline (`Back`, `Belly`, cubics), and ripple behind s 0.46 by `Press` (x[4]). Bars: `Bars` (x[2]).
- The scene row's `body.side` and `swing`, `wave`, `bend_most` go straight into the drawn fish (`from_row`), so it is drawn by the numbers that push it.
- In the photographs the tail hinges at 0.82 of the length; the physics has `tail_from` 0.87. Not changed here; it does not show.

Set meshes: metres, the tank's own frame (origin the middle of the picture's bottom edge, x right, y up, z towards the viewer; inside is z < 0), all placed: put them at the pane's
bottom middle. UV0 the tile; UV1 wood (its own tone, thickness / 6 cm), leaves (its own number, how long it has lain). Colours: wood (scoured and pale, dust and algae, open to the light,
1 less where limbs meet), leaves (how old, own shade, open, dust), sand (mulm, slow shade, open, 1). `planted_set.hlsl` says what it does with them. Nothing of the set moves.

ROUNDS_HERE
