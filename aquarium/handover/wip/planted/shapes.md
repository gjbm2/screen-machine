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
    $CPU.planted_shapes set OUT.jpg; $CPU.planted_shapes page OUT.jpg SIDES FACES SET TETRA TV
    $CPU.planted_set tiles OUT.jpg
    $CPU.planted_export                     # meshes, maps, shapes.json into <workspace>/assets/planted/ 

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

## Rounds of looking

Sheets: `<workspace>/assets/planted/shapes/rN-*.jpg` (ours under the photograph of the same side). Rounds 1 to 5 are the first builder's, who was cut off before writing them down: what is said
of them here is read off the sheets and the code by the next one.

| Round | What a viewer saw wrong | What changed after it |
|---|---|---|
| 1 | Discus: broad zebra stripes, no black band in the fins; wood in stacked sleeves, limbs cut off at the joints; leaves bright orange, all over the floor; tetra too deep, its fins solid | lines from a finer reaction pattern, dots low down; limbs melted into one body; leaves soaked and in drifts |
| 2 | Black at the foot of the fins only in front; the light lines run on over the whole flank of the green; the tail a comb | the black band as in 029 and 031, broad behind; bars taken from the photographs |
| 3 | Lines drawn too cleanly, all one width; the flank flat | broken edges, scales showing through the marks |
| 4 | In the tank: wood right, but hanging roots straight as poles; the bed's section against the glass dark and square | the section lit; clear fins that let light by at the rays |
| 5 | Fins now too clear: a sparkling comb, with a black crescent as heavy on all four looks; thin branches curve like horns, hanging roots like poles; sand meets the glass in a straight kerb | round 6 |
| 6 (the last) | Looked at: `r6-*.jpg`. The fins are skin again, streaked and hemmed as in 029 and 031; the black band is as broad as each photograph has it (`broad`); the blue's lines are finer and the barred's break up. The thin limbs bend from knee to knee and fork; the sand's edge rises and falls, darkens downwards and has its line of mulm | nothing: see below |

**The scene file changed with it.** `tanks[0].set.limbs` went from 26 to 64: the same limbs with knees (more places along them), the five hanging roots redrawn, and 38 side twigs of 5 to 19 cm. A fish steers
clear of all of them, because the world reads the same list. The grey films show them too.

## What is still wrong

1. **The flank is a little too even.** A real one has a slow sheen that travels as it turns (the shader's `Sheen`, only judged under our stand-in lamp) and cloudier colour.
2. **Our lips are thinner** than 025's, and the eye's red ring cleaner than any photograph's. It shows only within 10 cm of the glass.
3. **The wood is paler and warmer than the film's,** which is nearly black below and bleached above. Judge in the engine: `planted_set.hlsl`, the line "soaked and dark beneath, scoured above".
4. The cardinal's blue is flat where the real one glitters scale by scale. At its size on the TV (70 pixels) it reads right.
5. Not made: anything of the right tank but its fish (stones, wood, carpet, moss, stems, fern, path), and a falling leaf.

## The pictures

`<workspace>/review/planted-shapes/shapes.jpg` is the keeper's page: the discus beside its photographs from ten sides, the set beside the film, the tetras, the whole left TV. `r6-life.jpg`: every fish at the TV's own pixels, near the glass and far.

## What the next stage does first

1. In the engine: `SM_Planted_Wood`, `_Leaves`, `_Twigs`, `_Sand` at the pane's bottom middle, `planted_set.hlsl` as the material of all four, three discus and thirty cardinals by `aq_scene_fish`. `shapes.json` has the import rows.
2. Look at the wood's tone and the discus's sheen under the real lamp before anything else.
3. The right tank's set, from the layout's stones and plants (Green Aqua's film, photographs 078, 089, 094 to 097).

## What was written (`<workspace>/assets/planted/`, 24 Dec, 21:04)

| Mesh | Triangles (its levels) | Size | Maps |
|---|---|---|---|
| `SM_Planted_Discus` (`_L1`, `_L2`) | 46,172; 11,832; 2,252 | one body length; 0.141 to 0.178 m in the scene | `T_Planted_Discus_BC, _N, _ORM`; looks `_v1` brown, `_v2` blue, `_v3` barred (the mesh itself is green) |
| `SM_Planted_Cardinal` | 38,836; 9,576; 2,084 | one length; 0.027 to 0.034 m | `T_Planted_Cardinal_*`, `_v1` duller |
| `SM_Planted_Neon` | the same | the same | `T_Planted_Neon_*`, `_v1` pale |
| `SM_Planted_Wood` | 922,041 (Nanite) | 1.61 x 0.97 x 0.52 m, placed | `T_Planted_Wood_*`: a tile of 0.14 x 0.42 m |
| `SM_Planted_Leaves` | 135,445 | 1.65 x 0.22 x 0.60 m, placed; two-sided | `T_Planted_Leaf_*`: four leaves on one sheet |
| `SM_Planted_Twigs` | 8,100 | placed | the wood's |
| `SM_Planted_Sand` | 103,944 | 1.65 x 0.23 x 0.60 m, placed | `T_Planted_Sand_*`: a tile of 0.15 m |

`shapes.json` there has the import rows and each look's material numbers. All were checked as written: normals of length one, no triangle without size, wound the right way round (leaves 99.5 %: they are two-sided).
If the scene's `limbs` or `floor` change, run the export again: wood, leaves, twigs and sand are made from them.



## The keeper's points of 24 Dec 22:00 (on `shapes.jpg`): open, carried to the next stage

This stage's six rounds were used before the keeper looked, so none of these was acted on here (checked 25 Dec: no change to any shape file after 21:04 answers them). First first:
1. In the tank the discus look dim and flat, where in the film they are the brightest things there: the lamp must catch the flank with a pale sheen that moves as they turn, and the blue lines must glimmer. (`Sheen` in the recipe, `planted_discus_skin.hlsl`; judge under the engine's lamp.)
2. The blue one's lines are too even, like a printed maze: vary their width, break them, and let them run along the body on the back and on into the fins (`maze` and `BLUE` in `planted_discus.py`).
3. Tetras: the blue stripe must shine by itself at a distance, it is what one sees of them; and they should read as many, together. (The scene has 40 by the discus, the film about thirty in view; their nearest neighbour is 3.6 lengths, the film's 2 to 5. So this is how they are drawn and lit, not their number.)
4. Some living green, as in the film: a few sword plants or Anubias on the roots, so that it is not brown on brown. A new set piece; it must also go into `aquarium/scene/planted.json` as solids, or the fish will swim through it.
5. The back wall shows a hard rectangle: soften it into dark.
