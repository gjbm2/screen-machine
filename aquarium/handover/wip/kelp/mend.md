# Kelp, Run 5, stage "mend": plants that hide, the big two close now and then, the animals in their skins

25 Dec 2026, from 05:55. One builder. Working folder `/tmp/claude-1000/s/881950641706/scratchpad/kelp-5/`; sheets in `<workspace>/assets/kelp/mend/`.

## What the keeper asked (keeper.md and the run's brief), the first first

1. The encounter count must know that plants hide: a sight line through the blades.
2. Then tune the seal's and the shark's numbers in `kelp.json` so that the film's moment (a large animal gliding across close, a sixth of the width) happens now and then.
3. Judge the animals moving in their skins (`kelp_look still --at T` is the start), since the grey film cannot part small fish from leaves.

## What exists

| File | What |
|---|---|
| `aquarium/tools/kelp_seen.py` | new: `measure` (how much of each plant's column its drawn blades cover, by distance from its axis), `Sight` (a sight line's light through every column, the far forest's too, and the rock), `hidden` for the counter, `count` / `passes` (the counter's table with the plants hiding, and each pass of the shark and the seal that is unhidden and a sixth of the width or more) |
| `aquarium/tools/kelp_skins.py` | new: the animals in their skins among the clothed plants (kelp_look's drawing): `strip`, `film` (both TVs), `beside` (the film's twelve frames of 33:21 to 33:25 above twelve of ours) |
| `aquarium/service/world/kelp.py` | `hidden` (the counter's `SEEN`) now calls `kelp_seen.hidden`: rock, boulders and blades. It used to know only the boulders |
| `aquarium/scene/kelp.json` | `seen.blades`: the measured cover (below); the seal's and shark's numbers (below) |

## 1. Plants that hide

`kelp_seen measure` draws each plant alone through the TV that sees it (kelp_look's own rasteriser, the blades cut out by their maps, the calm forest of
kelp_plant.forest()), and for every point of the picture works out how near its sight line passes the plant's axis (the axis from the drawn points' middle
in 24 bands of height, so a leaning plant is measured along its lean). The share of the sight lines that meet a blade, by that distance in shares of the
column's radius, is the plant's cover. The far plants (kelp_far.plant, each of the five kinds, tall and short) are measured the same way, 10 m back on the
line through the left TV's middle. 2.5 min of processor.

Cover by distance from the axis (shares of the radius; the middle of each group):

| | 0.125 | 0.375 | 0.625 | 0.875 | 1.125 | 1.375 | 1.625 | 1.875 |
|---|---|---|---|---|---|---|---|---|
| near (the two big plants under 2.5 m back) | 1.00 | 1.00 | 0.97 | 0.93 | 0.83 | 0.50 | 0.24 | 0.11 |
| tall (10) | 0.81 | 0.78 | 0.71 | 0.65 | 0.52 | 0.40 | 0.26 | 0.16 |
| young (16; two are in neither TV) | 0.79 | 0.60 | 0.51 | 0.44 | 0.34 | 0.29 | 0.22 | 0.18 |
| the frond at the glass | 0.81 | 0.74 | 0.66 | 0.59 | 0.47 | 0.26 | 0.13 | 0.06 |
| far (radius 0.5 m) | 0.64 | 0.52 | 0.26 | 0.07 | 0 | 0 | 0 | 0 |

A sight line through several columns keeps (1 - cover) of each. An animal is seen when 40 % of the light from five points along it gets through (`least`,
judged: a moving fish is picked out through gaps), and never where the ledge or a boulder is in the way. The swell's travel moves each column's axis, as
the world moves it (`stems.moved`).

## 2. The big two, close now and then

The count with the plants hiding (`kelp_seen passes 15 --seed=1,2`, the places as found): in 30 minutes of the world the seal passed twice (6.5 m back, 0.27 of the
width, 2 and 4.5 s), the shark never. A trace of the real big two every half second (`kelp_seen trace 12 --seed=1`) and a plan from above
(`<workspace>/assets/kelp/mend/plan.png`: plants, boulders, both TVs' view, the places, the traced points) showed why:
- the shark's middle place by the house (x 0, z -4.4) lies in the gap that neither TV sees, its right one inside the big boulder at the right TV's edge, its left one on the left TV's edge;
  the shark that did cross went 9.5 to 12 m back, at 0.14 to 0.16 of the width;
- the seal's way by the house ran at z -5 to -6.6, straight behind plants 1 to 4: it was in the picture but behind the blades (light 0.0 to 0.06) for most of each crossing.

The open water is in front of those plants: in the left TV x -4 to -1.3 at z -3.5 to -4.5 (between the near pair's shadow and plant 22), in the right x 2 to 4 at
about z -4 (between plant 12 and the frond's shadow). Changed, `range.lanes` of kelp.json (weights as they were):
- shark, by the house: (-5, -4.3), (0, -4.4), (5, -4.5) became (-7, -3.8), (-0.3, -3.6) (in the gap), (6.8, -3.9); heights as before, the world lifts them off the rock;
- seal, by the house: (-7, -5.5), (1, -5), (7, -6.5) became (-7.5, -4.0), (0.6, -3.6), (8.8, -4.2) (it does not hop less than 8 m).

To set them cheaply, `kelp_seen lanes HOURS`: the big two's choice of places alone (the world's own places and open ways, Travel.next's rule, straight legs, no
breathing), with the same sight test, hours in a minute. It says more than the world does (it knows no fleeing, steering round plants or breathing), so the world's
count decides. Six hours each of seeds 1 and 2:

| | shark, left | shark, right | seal, left | seal, right |
|---|---|---|---|---|
| places as found: passes an hour, seconds each, nearest | 7.0 to 7.8, 3 to 3.5 s, 5.9 to 6.4 m | 6.5 to 7.5, 2.5 to 3 s, 6.2 to 6.8 m | 4.5 to 6, 1.5 s, 6.4 to 6.8 m | 3.5 to 5.3, 3.2 to 3.5 s, 7.1 to 7.2 m |
| new places | 6.5 to 7.3, 3.5 s, 5.7 to 6.8 m | 6.3 to 8.2, 3.5 to 4 s, 5.4 to 5.8 m | 4.3 to 6.3, 1.8 s, 5.2 to 5.3 m | 4.3 to 5.8, 3.8 to 4 s, 5.8 to 6.1 m |

The world with the new places (`kelp_seen passes 22 --seed=1`, 7 min of processor; a pass: unhidden, a sixth of the width or more, a second or more):

| | left TV | right TV |
|---|---|---|
| shark: passes an hour, seconds each, nearest, biggest (middles) | 2.7, 5 s, 4.4 m, 0.29 | 5.5, 4.8 s, 7.6 m, 0.21 |
| seal | 5.5, 2.5 s, 7.0 m, 0.25 | 8.2, 4.5 s, 5.7 m, 0.31 |

The passes: the seal 22.5 to 35.5 s (from where it is dealt, through both TVs) and 719.5 to 729 s (both TVs); the shark 183 s (right, 9.2 m), 554 to 561.5 s (right,
6 m) and straight on into the left, 565.5 to 570.5 s, 4.4 m back, 0.29 of the width, 5 s: the film's moment (its fish is a sixth; ours is a little bigger).
So the shark crosses close about three to five times an hour, the note's 3 to 6; the seal, past its first visit, about three times an hour ("a little more often"
than nature's none or one, as the note asked). Weights left as they were.

## 3. The animals in their skins: rounds of looking

The tool: `aquarium/tools/kelp_skins.py` (kelp_look's drawing of the clothed plants and the animals in their own skins, on the world's clock). Single size
(`SCENE_FILM_SS=1`), 480 wide, light grid 1e6 cells: about 25 s of processor a frame, and the world's run to the moment first (565 s of world: about 2.5 min).
Moments are taken from `kelp_seen trace` or `passes`: the world is the same, to the half second, in the counter, the trace and the film tools (checked: the trace
of 20 minutes has every pass of the count at the same seconds).

**Round 1** (`<workspace>/assets/kelp/mend/round1-beside.jpg`: the film's twelve frames of 33:21 to 33:25 above twelve of ours, the left TV, from 565.5 s, a third of a
second apart, where the shark crosses the left TV 5.4 to 4.4 m back, 0.25 to 0.29 of the width, unhidden.)
`SCENE_FILM_SS=1 kelp_skins beside --at 565.5 --width 480 --cells 1e6` (5.7 min). The three worst differences:
1. **The shark cannot be seen.** It is there (a crop of the last frames shows a faint long shape right of the column, at mid height), but it is drawn in very
   nearly the water's own colour. The film's fish is a dark shape on bright blue water, above the eye. Ours swims below the eye, on the dim lower water and the far
   forest, with its flank to us lit only by the dim light from the house's side and veiled by 7 m of water. That is the look (the water's brightness, the light on
   the animals, the shared post), which the engine draws with its own light and tone; the preview's lights are not this stage's to change. In the engine stage:
   judge the shark's crossing at this moment first (`hero` pose has it).
2. The water: dim grey-teal, the film's is bright blue with a pale far wall of plants; the picture as a whole is a stop darker. (The look's, as above.)
3. The near column: a mass of separate leaves, stippled where the sun comes through, half the width; the film's is long blades of one dark mass with gold edges, a
   third of the width. (The plants' drawing in the preview; the keeper's earlier notes say the same, and the shapes stage judged the blades good close up.)
No small fish is seen near the column in these four seconds. What a viewer would see is not the animals' motion yet: round 2 looks closer.

**Round 2** (`round2-shark.jpg`: the right half of the left TV, from 567 s, every half second, 8 frames; `round2-column.jpg`: the near column's middle, 4 frames.)
`SCENE_FILM_SS=1 kelp_skins strip --at 567 --n 8 --every 0.5 --crop 0.5,0.35,1.0,0.85 --width 400 --cells 1e6`, and `--crop 0.05,0.3,0.55,0.8 --n 4` (8 min).
Close up the shark reads as a leopard shark: pointed snout, two dorsal fins, the long upper lobe. It comes in at the right behind plant 22's stems, passes in front
of them and glides left and a little down and nearer, on an almost straight line with its body barely bending and its tail sweeping slowly: the kind of the film's
glide. It is about a sixth of the TV's width there. The three worst differences:
1. The shark is pale grey on grey-teal water: it is seen only close up, the film's fish is a dark shape on bright water (round 1's first; the look's).
2. The column's leaves each catch the light by themselves, stippled where the sun comes through (the preview's soft-map dither): a jumble where the film's is one dark mass.
3. No small fish is by the column at this moment: they cannot be judged here.
Nothing changed: the motion of the shark is right; 1 and 2 are the drawing's, not the animals'.

**Round 3** (`round3-left.jpg`: the left TV, 21.5 to 24 s; `round3-right.jpg`: the right TV, 27.5 to 30 s, every half second; `round3-low.jpg`: the left TV's lower middle, 22
to 23.5 s. The seal crosses the left TV 6.5 m back at 22.5 to 25 s and the right one 5.7 to 6.4 m back at 27.5 to 33 s.)
`SCENE_FILM_SS=1 kelp_skins strip --at 21.5 --n 6 --every 0.5 --width 480 --cells 1e6`, the same with `--screen north-screen --at 27.5`, and `--at 22 --n 4 --crop 0.3,0.45,0.8,0.95 --width 400` (7 min).
The small fish live as the film's do: blacksmiths and rockfish are dark shapes among the leaves right of the column, hanging, turning and drifting, a thirtieth of the
width, parted from the leaves by being dark on the bright water above the eye, as the film's fish are; in the right TV a dark fish hangs high by the frond at the glass.
Sizes are right beside the film (its fish is a sixth when close; ours, a sixth to a quarter at 5 to 7 m for the big two, a thirtieth for the small). The worst:
1. The seal is a pale speckled body (seen in a crop of 29.5 to 30 s, right TV): there, but barely parted from the water at full size. The same as the shark in rounds 1 and 2.
2. Something orange-red low by the frond's stems at 27.5 to 28 s (the garibaldi, partly behind the stems, or red blades): at this size it does not read as a fish.
3. The floor under the right TV is still bright and even where the plants should shade it (the keeper's 13:45 point 3; the look's).
Nothing changed in this round.

**Why the rounds stop at three.** What a viewer would still see is the preview's look, not the animals: the big two pale in a pale haze (their skins are the photographs'
colours: the shark bronze-grey with dark saddles, the seal pale and spotted; lit from behind and above with their flanks to us in the dim light from the house's side,
then veiled by 6 to 8 m of water, they come out near the water's own colour), the water a stop darker than the film's, the column stippled. Those are the engine's
light and tone (docs/AQUARIUM_PLATFORM.md, "Light and tone"; aq_level.post), and changing the preview's lights would be tuning a picture nobody will see. The
animals' motion and sizes hold up beside the film. The engine stage must judge, first, the shark's crossing in the left TV (the `hero` pose) and the seal's in the
right: dark shapes on brighter water, as the film's fish is; if they are pale there too, darken the big two's skins a little, not the water.

## Tests

After the places changed (25 Dec, in one queue job):
- `aquarium/tools/builder_cpu.sh python -m pytest -q -x -p no:cacheprovider aquarium/service/tests/test_kelp.py`: **8 passed** (244 s).
- `aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_scenes.py -k kelp`: **8 passed**; a tick with its message, the middle
  one 4.58 ms (the bar 6.0, not loosened), 95 in 100 under 9.9 ms on a busy machine. The stale kelp mark is gone from SCENES (the platform builder's f1b6c4a10).

## What is still wrong (mend)

1. The big two are pale in the preview's haze (above): judge in the engine first.
2. The count says the shark is seen crossing close (unhidden, a sixth of the width or more) about 3 to 5 times an hour and the seal about 3 times an hour after its first
   visit, from 22 minutes of one seed. Rare things from one seed: a longer count (2 hours, 6 jobs of 20 minutes) would pin the rate.
3. `least` (0.4 of an animal's light through the blades counts as seen) is judged, not measured on people.

## What the next stage does first

The "together" stage of this run: the Unreal files, checked offline (aquarium/handover/wip/kelp/together.md).
