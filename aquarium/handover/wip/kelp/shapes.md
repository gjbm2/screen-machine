# Kelp, Run 2, stage "shapes": the plant and its rock as shapes and skins

24 Dec 2026. Begun about 07:05 by one builder (cut off at 07:44, and again at 09:28); carried on from 09:35 by the next.

## What exists

First (24 Dec, morning): the kelp and its rock, for the view's first test. Then (evening and night of 24 Dec): the eight animals and the far forest, below under "The animals" and "The far forest".

| File | What |
|---|---|
| `aquarium/tools/kelp_plant.py` | the shapes: the blade in four kinds, the float, the stipe, the growing end (a crook with twenty-one small blades), the holdfast, three boulders, the ledge, weed tufts, urchins. `build()` lays them on the motion model's own nodes; `export` writes the meshes |
| `aquarium/tools/kelp_plant_skin.py` | the maps: the blade's outline, colour, thickness to light and wrinkles; the rock's colour and relief |
| `aquarium/tools/kelp_fish.py` | seven fish: an outline traced on a photograph and its paint, a recipe each, for the platform's `scene_fish.py` |
| `aquarium/tools/kelp_seal.py` | the harbour seal, one soft skin |
| `aquarium/tools/kelp_far.py` | the far forest: whole cheap plants, and rafts of fronds along the surface |
| `aquarium/tools/kelp_look.py` | stills through the real TVs (`aquarium/service/panes.py`, the eye in `aquarium/scene/kelp.json`) with light passing through the blades |

This stage changed nothing in `kelp_motion.py`, `kelp_sketch.py` or `kelp.json` (the world stage, working at the same time, has edits of its own there).

## How to run it

All through the wrapper, from the repo root. `SCENE_FILM_SS=1` in front draws at single size, for judging; without it the picture is for keeping.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_plant export                        # meshes, maps and kelp-shapes.json into <workspace>/assets/kelp/
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look beside --out BESIDE.jpg         # the left TV beside the film's frame
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look still --screen north-screen --width 1280 --out RIGHT.jpg
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look study --scale 0.5 --out STUDY.jpg    # the blades flat, beside photographs
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look parts --scale 0.5 --out PARTS.jpg    # floats, growing end, holdfast
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look sides --scale 0.5 --out SIDES.jpg    # life size: at the glass, 3 m, the far end
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look still --screen south-screen --at 485 --out CAST.jpg      # with its animals, at the world's second 485 (4 min)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_fish look OUT.jpg perch shark        # a kind beside its photograph, and from four other sides
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_seal look OUT.jpg                    # the seal beside the film
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_fish sides OUT.jpg                   # life size: at the glass, 2 m, 6 m
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_fish outlines                        # the drawn outlines and side fins into kelp.json, so that what pushes is what is seen
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_fish write                           # the animals' meshes, maps and kelp-animals.json
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_far export                           # the far forest's meshes and kelp-far.json (where each stands)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_fish cards CARDS.jpg                 # the animals' part of the contact picture
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look contact --from FOLDER --out SHAPES.jpg

Cost: 20 to 110 s of processor each at single size. A change to the skin file makes the maps again (about a minute).

## The meshes and maps

In `<workspace>/assets/kelp/`, written by `export`; `kelp-shapes.json` there has the same list with every vertex channel in words. Metres; triangle counts as exported.
L0 is for plants nearer than 2.5 m, L1 to 6 m, L2 beyond.

| Mesh | Size, x y z | Triangles |
|---|---|---|
| `SM_KelpBlade_Strap_L0.glb` | 0.135 x 0.046 x 0.432 | 896 |
| `SM_KelpBlade_Strap_L1.glb` | 0.135 x 0.046 x 0.432 | 336 |
| `SM_KelpBlade_Strap_L2.glb` | 0.135 x 0.043 x 0.432 | 48 |
| `SM_KelpBlade_Young_L0.glb` | 0.130 x 0.045 x 0.720 | 896 |
| `SM_KelpBlade_Young_L1.glb` | 0.130 x 0.044 x 0.720 | 336 |
| `SM_KelpBlade_Young_L2.glb` | 0.130 x 0.025 x 0.720 | 48 |
| `SM_KelpBlade_Old_L0.glb` | 0.131 x 0.050 x 0.408 | 896 |
| `SM_KelpBlade_Old_L1.glb` | 0.131 x 0.050 x 0.408 | 336 |
| `SM_KelpBlade_Old_L2.glb` | 0.131 x 0.038 x 0.408 | 48 |
| `SM_KelpBlade_Broad_L0.glb` | 0.129 x 0.043 x 0.348 | 896 |
| `SM_KelpBlade_Broad_L1.glb` | 0.129 x 0.044 x 0.348 | 336 |
| `SM_KelpBlade_Broad_L2.glb` | 0.129 x 0.031 x 0.348 | 48 |
| `SM_KelpTip_A_L0.glb` | 0.501 x 0.149 x 0.291 | 7,344 |
| `SM_KelpTip_A_L1.glb` | 0.502 x 0.151 x 0.292 | 2,124 |
| `SM_KelpTip_B_L0.glb` | 0.506 x 0.144 x 0.323 | 7,344 |
| `SM_KelpTip_B_L1.glb` | 0.507 x 0.144 x 0.324 | 2,124 |
| `SM_KelpFloat.glb` | 0.028 x 0.028 x 0.055 | 432 |
| `SM_KelpStipe.glb` | 0.006 x 0.007 x 1.000 | 384 |
| `SM_KelpHoldfast_L0.glb` | 0.604 x 0.288 x 0.597 | 24,452 |
| `SM_KelpHoldfast_L1.glb` | 0.586 x 0.280 x 0.599 | 6,942 |
| `SM_KelpHoldfast_L2.glb` | 0.601 x 0.256 x 0.582 | 1,836 |
| `SM_KelpHoldfast_Young_L0.glb` | 0.319 x 0.184 x 0.318 | 23,032 |
| `SM_KelpHoldfast_Young_L1.glb` | 0.308 x 0.173 x 0.302 | 6,780 |
| `SM_KelpHoldfast_Young_L2.glb` | 0.314 x 0.163 x 0.294 | 1,836 |
| `SM_KelpBoulder_A_L0.glb` | 1.032 x 0.870 x 1.067 | 14,300 |
| `SM_KelpBoulder_A_L1.glb` | 1.029 x 0.869 x 1.068 | 2,592 |
| `SM_KelpBoulder_B_L0.glb` | 1.049 x 0.773 x 1.058 | 14,300 |
| `SM_KelpBoulder_B_L1.glb` | 1.021 x 0.753 x 1.030 | 2,592 |
| `SM_KelpBoulder_C_L0.glb` | 1.087 x 1.056 x 1.254 | 14,300 |
| `SM_KelpBoulder_C_L1.glb` | 1.069 x 1.049 x 1.197 | 2,592 |
| `SM_KelpTurf_A.glb` | 0.096 x 0.053 x 0.095 | 276 |
| `SM_KelpTurf_B.glb` | 0.115 x 0.052 x 0.108 | 276 |
| `SM_KelpTurf_C.glb` | 0.142 x 0.053 x 0.095 | 276 |
| `SM_KelpUrchin_A.glb` | 0.094 x 0.059 x 0.091 | 794 |
| `SM_KelpUrchin_B.glb` | 0.091 x 0.056 x 0.088 | 794 |
| `SM_KelpUrchin_C.glb` | 0.092 x 0.055 x 0.090 | 794 |
| `SM_KelpLedge.glb` | 37.800 x 4.476 x 15.000 | 57,834 |

Maps: `T_KelpBlade_C` (colour; alpha: where the blade is, teeth and tears cut out), `T_KelpBlade_T` (red: thickness to light, 0..1 = 0..4 sheets; green: relief height), `T_KelpBlade_N`:
five kinds side by side, 2560 x 2048. `T_KelpRock_C`, `T_KelpRock_N`: 2048 square, repeat every 1.6 m, laid on from three directions in the world.

**What the motion needs of each** (the parts are cut where `kelp_motion.py` hinges them):

| Part | How it is moved | Where that is written in the mesh |
|---|---|---|
| Blade | bends about its own width at every section, never edgewise: point = middle(s) + side(s) x a x width + face(s) x y x width, side = face x along. The middle is the smooth curve through the float's node and the four ribbon nodes | UV1 = (a, s); colour red 0.5 + 2y, green how far out to the margin, blue which of the four ribbon links |
| Float | rigid; turns about its foot (z = 0, on the rope) with the blade's first link | colour green: how far a point belongs to the blade's flat neck |
| Stipe | a metre of tube bent along the rope: v is the way along | UV y |
| Growing end | rigid on the rope's last link: z up the frond, x the way it curls (the rope's face there) | UV1 y: distance from its foot, for a little sway; alpha 1 where the blade maps apply, 0 where the colour is its own |
| Holdfast, boulders, ledge, urchin | do not move | |
| Weed tuft | does not move, or leans from its foot | its height, y |

## The animals

Each fish is one recipe in the platform's words (`scene_fish.py`: mesh in three levels, colour, normal and roughness maps, the material's numbers), its outline traced on one side-on photograph
laid on a grid of body lengths (`GRID` in `kelp_fish.py` says which; credits in the references' `rows.json`). It moves by `fins_move.hlsl` with the numbers of its own row in `kelp.json`.
The shark's side fins are wings, not oars: they are part of its body to the shader. The seal is a skin of its own: one field of rounds (`FORM`) with its flippers grown out of it, no seam, bent as a
whole by the same shader's spine; eyes, whiskers, nails and creases included.

Written by `kelp_fish.py write` into `<workspace>/assets/kelp/` (25 Dec, 02:21), each with its colour, normal and roughness maps; `kelp-animals.json` there holds them in `scene_glb.write_spec`'s words. Size at the length named, metres (across, up, along); triangles at L0, L1, L2.

| Animal | Mesh | Length | Size | Triangles | Maps | Material |
|---|---|---|---|---|---|---|
| blacksmith | `SM_Kelp_Blacksmith` (`_L1`, `_L2`) | 0.16 m | 0.047 x 0.062 x 0.16 | 31,112 / 7,704 / 1,640 | 1024 px | FishClear |
| striped surfperch | `SM_Kelp_Surfperch` (`_L1`, `_L2`) | 0.17 m | 0.051 x 0.085 x 0.165 | 31,112 / 7,704 / 1,640 | 1024 px | FishClear |
| senorita | `SM_Kelp_Senorita` (`_L1`, `_L2`) | 0.15 m | 0.039 x 0.041 x 0.15 | 27,232 / 6,896 / 1,496 | 1024 px | FishClear |
| blue rockfish | `SM_Kelp_BlueRockfish` (`_L1`, `_L2`) | 0.35 m | 0.128 x 0.149 x 0.349 | 31,112 / 7,704 / 1,640 | 2048 px | Fish |
| garibaldi | `SM_Kelp_Garibaldi` (`_L1`, `_L2`) | 0.28 m | 0.085 x 0.125 x 0.274 | 31,112 / 7,704 / 1,640 | 2048 px | FishClear |
| gopher rockfish | `SM_Kelp_GopherRockfish` (`_L1`, `_L2`) | 0.30 m | 0.116 x 0.14 x 0.3 | 36,436 / 8,976 / 1,928 | 2048 px | Fish |
| leopard shark | `SM_Kelp_LeopardShark` (`_L1`, `_L2`) | 1.30 m | 0.462 x 0.328 x 1.295 | 24,560 / 6,084 / 1,452 | 4096 px | Fish |
| harbour seal | `SM_Kelp_HarbourSeal` (`_L1`, `_L2`) | 1.60 m | 0.449 x 0.395 x 1.609 | 215,520 / 55,828 / 14,296 | 4096 px | Fish |

The seal's L0 is heavy (215,520 triangles: whiskers, nails and creases are in the mesh). Whether L1 is enough from 2 m on has not been looked at: the engine's builder should look at it before using L0 farther out.

**What the motion needs of each**: one body length long, nose -Z, back +Y, the origin where it turns about (`pivot`). UV0 the maps; UV1 (how far along the body, which part);
UV2 (how far along a side fin, which side; 0 is the body). `kelp-animals.json` holds `scene_glb.write_spec`'s own words for all eight (meshes, maps, material numbers).

**Rounds** (`fish-round<n>-<kind>.jpg`, `seal-round<n>.jpg` in `<workspace>/assets/kelp/shapes/`):

*Round 1.* Outlines right at once. Worst: blacksmith too pale and blue, its spots coarse; the perch's glints in blotches; senorita an orange toy with scales like tiles; the blue rockfish blue with round
clouds; garibaldi dull; the gopher's patches polygons; the shark tan with its side fins hanging straight down; the seal's head narrow like an otter's, its hind flippers thorns.
Changed: every paint again from the photograph; the relief of the scales softened (`RELIEF`); side fins 1.1 to 1.35 times larger, as the photographs and the pushing plate have them;
the shark traced again on a photograph with its saddles and spots placed one by one; the seal's skull broader, flippers as webbed fans.

*Round 2.* Blacksmith, rockfish, senorita, garibaldi and gopher stand beside their photographs as the same animal. Still worst: the perch striped violet with a pale back; the shark's side fins still down and
too light; the seal's flippers too dark and striped, claws in the wrong place.

*Round 3.* Shark and seal right: the seal beside the film's own seal is the same animal, from the side, the face and above. The perch still had pale dashes down its scales.

*Round 4* (perch only). One small round light on a scale over dark copper brown, as the photograph. Then made a little weaker and kept off the face.

*In the scene* (`cast-left.jpg`, `cast-right.jpg`): the animals in their skins at one moment of the world, in the clothed forest, lit by its light. The seal goes by in the open water of the left TV, a rockfish
hangs at the near column's edge, blacksmith show black against the light as in the film; in the right TV perch, garibaldi and the gopher rockfish are over the rock. It reads as one place. This showed the gopher hanging a
hand's breadth over its boulder: the world's boulders were balls, the drawn ones flatter. The world now has the drawn ones' size (`set.boulder_form`).

## The far forest

Written by `kelp_far.py export` into `<workspace>/assets/kelp/` (25 Dec, 01:5x), with `kelp-far.json` (where each of the 244 plants and 86 rafts stands, and its vertex data in words). Metres, x y z; L0 nearer than 16 m, L1 beyond.

| Mesh | Size, x y z | Triangles |
|---|---|---|
| `SM_KelpFar_Bed_A_L0.glb` | 1.06 x 6.412 x 1.243 | 2736 |
| `SM_KelpFar_Bed_A_L1.glb` | 1.219 x 6.429 x 1.661 | 1196 |
| `SM_KelpFar_Ledge_A_L0.glb` | 1.028 x 2.966 x 1.182 | 1440 |
| `SM_KelpFar_Ledge_A_L1.glb` | 1.082 x 3.019 x 1.453 | 776 |
| `SM_KelpFar_Bed_B_L0.glb` | 1.168 x 6.49 x 1.119 | 3272 |
| `SM_KelpFar_Bed_B_L1.glb` | 1.322 x 6.504 x 1.255 | 1450 |
| `SM_KelpFar_Ledge_B_L0.glb` | 1.198 x 3.024 x 1.224 | 1696 |
| `SM_KelpFar_Ledge_B_L1.glb` | 1.141 x 3.011 x 1.329 | 886 |
| `SM_KelpFar_Bed_C_L0.glb` | 1.427 x 6.489 x 1.551 | 3560 |
| `SM_KelpFar_Bed_C_L1.glb` | 1.424 x 6.501 x 1.618 | 1644 |
| `SM_KelpFar_Ledge_C_L0.glb` | 1.422 x 3.024 x 1.467 | 1856 |
| `SM_KelpFar_Ledge_C_L1.glb` | 1.385 x 3.087 x 1.579 | 978 |
| `SM_KelpFar_Bed_D_L0.glb` | 1.19 x 6.481 x 1.17 | 2776 |
| `SM_KelpFar_Bed_D_L1.glb` | 1.312 x 6.449 x 1.389 | 1322 |
| `SM_KelpFar_Ledge_D_L0.glb` | 1.055 x 2.986 x 1.034 | 1456 |
| `SM_KelpFar_Ledge_D_L1.glb` | 1.309 x 3.095 x 1.197 | 776 |
| `SM_KelpFar_Bed_E_L0.glb` | 1.161 x 6.461 x 1.844 | 3344 |
| `SM_KelpFar_Bed_E_L1.glb` | 1.172 x 6.469 x 2.025 | 1402 |
| `SM_KelpFar_Ledge_E_L0.glb` | 1.199 x 3.0 x 1.821 | 1696 |
| `SM_KelpFar_Ledge_E_L1.glb` | 1.216 x 3.001 x 1.794 | 892 |
| `SM_KelpRaft_A.glb` | 3.882 x 0.583 x 2.327 | 2540 |
| `SM_KelpRaft_B.glb` | 4.226 x 0.587 x 1.979 | 2700 |
| `SM_KelpRaft_C.glb` | 4.664 x 0.585 x 3.052 | 2644 |

What the motion needs: UV1 x is the share of the plant's height (its sway is `set.column.sway` of kelp.json at that height), UV1 y 1 on a blade, 0 on a stem; the rafts lie along the surface (y 0 is the surface) and drift with it. Nothing else moves.

The keeper's remark of 13:45 was a pale wall of plants speckled with light. 244 whole plants (five kinds, two heights, two levels of detail) stand from 7.5 to 30 m back, in companies with lanes between, only where a TV
can see them; 86 rafts of fronds lie along the surface and shade the floor. Their places are in `kelp-far.json`, their numbers in `kelp.json` `set.far`. They sway by the plants' own rule (UV1 x: the share of the height).

*Round 1* (`far-round1_*.jpg`). The right TV very good: dappled floor, blue shade between the plants, the pale wall. The left TV's near column far too dark; far leaves too yellow; the water dull.
*Round 2.* Rafts kept off the left of the picture, slimmer and darker far blades, brighter water. The near column still nearly black.
*Round 3.* Measured what stood in its sun: the plant 2 m behind it, not the rafts. That plant moved a metre further back (20 sheets of kelp in the sun's way became 6): dark heart, amber edges, light through the holes,
as the film's.

## Found at 09:35

- Built: `aquarium/tools/kelp_plant.py` (blade in five kinds, float, stipe, growing tip, holdfast, boulder, ledge; `build()` lays them on the motion
  model's own nodes; `export` writes the meshes), `aquarium/tools/kelp_plant_skin.py` (the blade's maps), `aquarium/tools/kelp_look.py` (stills through
  the real TVs with light through the blades). Nothing exported yet, no note written.
- `<workspace>/assets/kelp/shapes/`: `found-left.jpg`, `found-right.jpg`, `found-study.jpg` (as found), `round1-beside.jpg` (one round, drawn 09:26).

## Rounds of looking

**Round 1** (`round1-beside.jpg`, `found-study.jpg`). It reads as real kelp at once; the right TV is good. Worst beside the film:
1. The near column is veiled in green-grey water 1.7 m from the glass: no black heart, no orange-brown. The film's is near black in the middle and amber at the edge.
2. The blades have waists: bowling pins and dog bones. A real blade (photograph 8) is a lance: widest a third of the way, then one long taper.
   They are also too few and too narrow for the film's overlapping sheets.
3. The face's wrinkles are thin wandering contour lines, like wood grain. Real ones (photograph 7) are close, even, rounded welts all running the blade's length.
   In light from the front the blade is pale khaki; real is deep amber brown.

**Round 2** (`round2-beside.jpg`, `-right.jpg`, `-study.jpg`). Drawn from what the builder before had changed after round 1 (lance outlines, rounded welts,
browner skin, no haze on the first 1.4 m), with the growing tip rebuilt from photographs 1 and 3 as a crook that carries a graded row of floats and blades. Worst:
1. Even welts at this size read as pinstripes or corduroy.
2. The near column is still leaves: the film's are broad sheets lying over each other. (The waists that were left came from two big folds in the ruffle, not the outline.)
3. Every frond ends in a perfect sunburst; the rocks are bare smooth domes.
Changed (shapes): blades 2.9 to 3.6 times as long as wide; the ruffle is slow folds plus a close frill at the very edge; welts wander, break and join more;
tips stream together, on half the fronds only. New: rock maps (stone, pink crust, dark turf, pits, barnacles) laid on from three directions, three broken boulders,
tufts of red and olive weed, purple urchins. Drawing: tight wet highlights in place of a milky sheen, deeper water, blurred maps for far plants.

**Round 3** (`round3-*.jpg`, also `-parts.jpg`). The right TV and the near frond close now stand beside the photographs. Worst:
1. The near column, drawn twice over to hide its stems, is a solid dark tower; the film's is dark in the middle and glows amber between its sheets.
2. The holdfast is a hollow cage of sticks; the photograph's is a dense mound of forking cords, pale at their ends.
3. Floats are pointed lenses, the real ones eggs on thin stalks; weed tufts yellow; holes in the rock like cheese; the lit skin mustard, not brown.
Changed (shapes): the column drawn once; the holdfast grown anew (roots creep over a mound and fork, over a dark core); the float an egg with its blunt end outward;
fewer, shallower pits; browner skin, eighteen finer welts; kelp takes less of the light that goes on through the forest.

**Round 4** (`round4-*.jpg`, also `-sides.jpg`: life size at the glass, 3 m away, the far end). The left TV sits beside the film's frame as the same kind of
picture: dark heart, amber edges. Worst:
1. The plants 3 m away wear house-plant leaves: each of the model's ribbons was drawn as two short blades. Photograph 12 shows long drooping straps.
2. Torn old blades have square slots and an end cut with a ruler.
3. The holdfast is still a smooth dome with sparse sticks; the weed is black spikes; the floats taper at both ends.
Changed (shapes): one whole strap a ribbon out to 6 m, a little narrower, with sharp maps and the frill out to 4.6 m; the plants there drawn three times over, turned;
ragged torn ends with splits that open; twice the roots, thicker, on a rough cone; the float an ellipse on a stalk; weed shorter, finer, red, pink and olive, in companies.

**Round 5** (`round5-*.jpg`; drawn at 13:03 after a wait of nearly three hours in the queue). Straps at 3 m right in kind, floats eggs on stalks, torn blades look torn. Worst:
1. The plants at 3 m are too heavy: three copies and broad straps hide each other. 2. The holdfast is a cone of straight sticks with a hole in its crown.
3. The near column's sheets are still narrower than the film's; far water steel blue, the film's cyan.
Changed (shapes): two copies, straps a tenth narrower; the holdfast a lumpy drum with curling, forking roots whose pale ends stand free; the close tall plant's blades a fifth
wider than their own proportion. Water a little greener (drawing only).

**Round 6, the last** (`round6-*.jpg`, then the kept pictures at double size in `<workspace>/review/kelp-shapes/shapes.jpg`). Worst: the three differences at the head of the next section. The core of the holdfast had lifted off the rock on one side: closed.
Then the meshes were checked for facing outward: the tubes and floats were inside out (the drawing shows both sides, so it had not been seen). Put right and written again
(about one holdfast root in two hundred still crosses itself). `final-*.jpg` in `<workspace>/assets/kelp/shapes/` are the kept pictures; `final-compare.jpg` is eight frames of the plant swinging,
a third of a second apart, under the film's: the shapes stay whole, nothing pops or tears.

## What is still wrong, plainly

- **The near column has fewer and smaller sheets than the film's,** which overlap like roof tiles from the frame's edge to a third of the way in. Ours is right in light and colour, thinner in stuff.
  How long a blade is and how many hang on a frond is the motion model's (`kelp_motion.py`); the shapes only widen them.
- **Blades go through each other and through the stems.** In a still it hardly shows; the next look at it moving should watch for it.
- **The welts are a little too even** on a blade that faces you with light through it. In the film the crinkle comes in patches and the light sparkles on it.
- The holdfast lit from the front is paler and more sparse at its foot than photograph 16. In the scene it stands in shade 3 m away.
- The surface, shafts, moving light and specks are not drawn here at all.
- **The left TV is darker than the film,** and has fewer holes of bright water in its left half: the second near plant fills them. The engine's light decides it; if it stays too dark, give that plant (`set.tall`, the last) fewer fronds before anything else.
- **The blacksmith far off are black shapes.** So they are in the film; close to the glass the paint shows spots and slate.
- The fish were judged from still pictures lit by a lamp and by this drawing, not yet moving in their skins.
- The far plants are not in the world's solids: at 7.5 m and beyond an animal goes through their leaves, as a seal does through real kelp.

## What the next stage should do first

1. Bring the meshes in from `kelp-shapes.json`; the blade material is two-sided and masked, and lets light through: exp(-sheets x ABSORB), the sheets from the red of `T_KelpBlade_T`, ABSORB in the
   json's text. That one rule makes the gold and the brown; a plain foliage colour will not.
2. Mirror half the blades and tint each (0.82 to 1.2), as `kelp_plant.build` does: `kind`, `shape`, `mirror`, `tint`, `dense` there are the shares that these pictures used.
3. First still: one plant at 3 m and the frond at 1.2 m, sun up and behind (`kelp_look.SUN_DIR`), beside `shapes.jpg`.
4. The animals: `kelp-animals.json` (`spec`) goes into `scene_glb.write_spec` with the plants' rows; the material is the platform's `Fish` / `FishClear`.
5. The far forest: `kelp-far.json`, instances of ten meshes (two levels) and three rafts, with the blade's own rule for light.

Faults in the common tools: `builder_cpu.sh` gives no order to those waiting (one job of this stage waited 2 h 50 min among some forty). `scene_glb.check` compares normals with
faces only, so a mesh that is inside out passes; a check of the volume's sign finds it.

## Finished, 25 Dec (after the VS Code reload of 01:15)

The builder of the night had looked at every animal and the far forest, but had not yet written the animals' meshes, the far forest's meshes or the contact picture. Done now:
- `kelp_far.py export`: 20 far plant meshes and 3 rafts, and `kelp-far.json` (244 plants, 86 rafts). Table above.
- `kelp_fish.py write`: the eight animals' meshes in three levels with their maps, and `kelp-animals.json`. Table above. (It takes more than 5 minutes of processor: give it a whole turn.)
- `kelp_fish.py cards` (`<workspace>/assets/kelp/shapes/final-cards.jpg`) and `kelp_look.py contact` into `<workspace>/review/kelp-shapes/shapes.jpg` (2560 x 4360). It is built from
  `final-beside`, `final-parts`, `final-sides` and `final-study` (the plant's kept pictures of round 6), `cast-right.jpg` for the right TV with its animals, and the new cards.

**Looked at** (the cards, whole and in crops): the garibaldi, the gopher rockfish, the blue rockfish, the perch and the leopard shark stand beside their photographs as the same animal from the side,
and hold up from ahead and below. Worst, as a viewer would see them:
1. **The clear fins** (blacksmith, senorita, garibaldi, perch) draw as pale netting in this lamp light: the rays are white lines on a light film. In the photographs they are barely there. That is the clear
   material's look (`FishClear`) and the lamp of `scene_fish.picture`; judge it again in the engine before changing the maps.
2. **The seal is whiter** than the film's, which is blue-grey in blue water. The film's seal is lit by the water; ours by a white lamp. In the scene (`cast-left.jpg`) it reads right; check in the engine.
3. **The blacksmith is slate-blue** where the photograph's is a greener grey, with its spots only on the tail half. Small, at its size in the TV.

## What is still wrong, plainly (all of it, for the next stage)

The plant's list above ("What is still wrong, plainly") stands. And:
- The seal's L0 is 215,520 triangles.
- The far plants are not in the world's solids (an animal beyond 7.5 m passes through their leaves).
- No animal has been looked at moving in its skin; the world's film is grey bodies.
