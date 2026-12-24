# Kelp, Run 2, stage "shapes": the plant and its rock as shapes and skins

24 Dec 2026. Begun about 07:05 by one builder (cut off at 07:44, and again at 09:28); carried on from 09:35 by the next.

## What exists

The view's first test is one plant at 3 m and one frond at 1.2 m with the sun behind (docs/AQUARIUM_VIEWS.md, section 3), so this stage is the kelp and its rock. No animal was made.

| File | What |
|---|---|
| `aquarium/tools/kelp_plant.py` | the shapes: the blade in four kinds, the float, the stipe, the growing end (a crook with twenty-one small blades), the holdfast, three boulders, the ledge, weed tufts, urchins. `build()` lays them on the motion model's own nodes; `export` writes the meshes |
| `aquarium/tools/kelp_plant_skin.py` | the maps: the blade's outline, colour, thickness to light and wrinkles; the rock's colour and relief |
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
- **The far forest:** the film's is a wall of pale plants speckled with light; ours is separate plants in plain haze. That is the light's work in the engine, and more far plants.
- The holdfast lit from the front is paler and more sparse at its foot than photograph 16. In the scene it stands in shade 3 m away.
- The surface, shafts, moving light and specks are not drawn here at all.
- No animals. The world stage names meshes for them (`aquarium/scene/kelp.json`, `mesh`: blacksmith and the others); **none of those exist.**

## What the next stage should do first

1. Bring the meshes in from `kelp-shapes.json`; the blade material is two-sided and masked, and lets light through: exp(-sheets x ABSORB), the sheets from the red of `T_KelpBlade_T`, ABSORB in the
   json's text. That one rule makes the gold and the brown; a plain foliage colour will not.
2. Mirror half the blades and tint each (0.82 to 1.2), as `kelp_plant.build` does: `kind`, `shape`, `mirror`, `tint`, `dense` there are the shares that these pictures used.
3. First still: one plant at 3 m and the frond at 1.2 m, sun up and behind (`kelp_look.SUN_DIR`), beside `shapes.jpg`.
4. The animals' meshes: garibaldi, blacksmith, rockfish and the leopard shark are ordinary spine fish and can start from the reef's generator (`aquarium/tools/assets_fish*.py`).

Faults in the common tools: `builder_cpu.sh` gives no order to those waiting (one job of this stage waited 2 h 50 min among some forty). `scene_glb.check` compares normals with
faces only, so a mesh that is inside out passes; a check of the volume's sign finds it.
