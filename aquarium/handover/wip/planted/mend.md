# Planted tank, Run 5, stage "mend" (25 Dec, begun 06:00)

**State, 25 Dec 10:40: finished, five rounds of looking; what is still wrong is said at the end.** Begun from nothing in run 5 (no earlier mend note, no run-5 files). Work folder: `/tmp/claude-1000/s/881950641706/scratchpad/planted-5/`.

## The list, in the keeper's order (keeper.md 22:00, shapes.md and world.md "still wrong")

1. The discus are dim and flat: the lamp must catch the flank with a pale sheen that moves as they turn; the blue lines must glimmer.
2. The blue discus's lines are too even: vary width, break them, run them along the back and into the fins.
3. The tetra stripe must shine by itself at a distance.
4. Living green on the roots (Anubias, sword plants), also as solids in the scene file.
5. The hard back-wall rectangle: soften into dark.
6. test_planted checks a tetra's snout and tail too; the tetra that wedges its tail in a root's crook (`planted_tetra._contact` feels only the nearest solid).
7. The neons: a shoal that bunches and thins, not single dashes spread evenly.
8. Discus one before another far less than the film (6 %).
9. The right tank's set (stones, wood, carpet, moss, stems, fern) and the falling leaf.

## Rounds of looking

Sheets: `<workspace>/assets/planted/mend/rN-*.jpg` (`south`, `north`: each TV whole at 960 px, single size; `compare`: the film's 1:12 above ours; `close`: a window
of the left glass; `sides`, `tetra`: the animals beside their photographs).

**Round 1** (06:40; `r1-*.jpg`). Built before it: the discus paint (pearl and silver, the blue's maze varied, broken and run into the fins), the tetra stripe's own
piece (`planted_tetra_skin.hlsl`), nine Anubias clumps on the roots (`planted_green.anubias`, balls "plant" in the scene file), the right tank's set
(`planted_green.py`: bed, carpet, stones, wood, moss, bushes, stems, fern), the falling leaf (`planted_leaf.py`), the end walls of the processor's tank
mirroring the back. Then, before looking, the discus tank's shell from the film: the film's back is dark navy, its water clear, its bar cool white; run 4 had
a brown back, tea water (blue 1.5 a metre) and a warm lamp, so the whole tank was sepia and the back a brown rectangle. Now paint (.022, .030, .085), loss
(.32, .20, .30), veil (.012, .020, .045), lamp (.95, .97, 1.0) (`_light_src` in the scene file); planted.md's "tea" corrected.
Looked at, the film's 1:12 over our left TV, and the right TV. The back is navy and falls softly into the corners: no rectangle. Worst:
1. The Anubias are a few narrow dark spikes; the film's are dense clumps of broad, bright leaves. The kind was wrong: the blades lay level and were seen edge on.
2. The discus are dull, darker than the sand, where in the film they are among the brightest. Not the paint (the close sheet is right): the flank's silver
   mirrors `Room`, and its bed value (.30) is far darker than pale sand under a bar; so more silver made them duller.
3. The right tank: no carpet to be seen (it lay on the bed's mean height, under the bed's 6 mm of relief, level and so edge on, 4 mm leaves); stones like
   potatoes; the bed's section at the glass in vertical streaks; the soil pale where it should be dark aqua soil.
   And: the lamp's glints along the surface are a band of white dashes the film does not have.
Changed: the Anubias' faces turn out and up to the light (14 to 24 leaves a clump, a brighter green); each tank its own `Room` (discus tank: bed .85,
green tank .60), in `planted_shapes.ROOMS` and, for the engine, in each fish kind's vectors (`planted_export.py`); the carpet on the drawn bed, standing up,
5 to 7 mm; the green bed's soil dark (`planted_set.hlsl`: VC.a below 1) and its section mapped by height; stones cut deeper by thirteen faces and grooved
upright (seiryu); the surface glints a third. Also found and mended by the tests: `Shoal.choose` filtered its places but not their positions (an index
error at once), and the tetras' `_choose` read its mates' way before counting them (pyflakes).

**Round 2** (07:00; `r2-*.jpg`, with `close`: the left glass from x 0 to 0.8 m, 0.2 to 0.65 m up). Looked at beside the film's 0:05-0:08 and 1:12.
The Anubias are clumps of broad leaves catching the lamp, on the root tops where the film has them; close, the discus have paler bellies (they mirror the sand),
the blue's lines vary and break, and the cardinals read as bright dashes; the green tank has its carpet, a pale path up the valley between dark soil, faceted stones.
Worst:
1. The tetra stripe, with its own piece, is blotchy scale by scale and pale cyan; the photographs' is a continuous saturated blue with a fine sparkle. The piece
   mirrored the surface at only .55 of its light, so up-tilted scales stood out, and the mirror took its colour from a pale base.
2. The green tank's stem plants read as regular green ladders (five thin stems a stand, narrow leaves on exact quarter turns); its back a flat grey.
3. The discus are still darker than the film's, by about half a stop; and at single size their clear fins fray to dots (the drawing's, not the model's).
   The Anubias clumps are smaller than the film's big ones at the left.
Changed: the stripe mirrors the surface's whole light wherever it faces and goes to the films' cobalt-cyan (`STRIPE` (1.0, .4, .7); `planted_tetra_skin.hlsl`'s z);
a stand of stems is fourteen, each its own height and lean, pairs turned by the golden angle, nodes uneven and closer at the top, leaves broader and held up;
the lit back takes the shell's own colour. The discus' brightness is left to the engine's lamp (their `Room` is now the tank's: see round 1).
Tests: test_scenes for planted passes, cost included. test_planted: tetra middles 2.9 mm into the set (limit 2), snout or tail 7.9 mm (the new check, limit 6),
the deepest tetra touch on the set 15.5 mm (run 4's case was 18). The pieces it feels with are at .06 and 1.0 of its length, so the tail's tip is felt: not
the cause I first thought. Round 3 finds where.

**Round 3** (08:00-08:15; numbers first: `planted_encounters piece` six minutes of seed 1, now beside run 4's tetras (`--scene` with their old keeps);
and test_planted's ten minutes of seed 3, every tenth of a second, printing each tetra more than 1.5 mm in (middle) or 5 mm (end), and what it was in).
| | run 4 | now |
|---|---|---|
| neons: bunching (std of an 8 x 4 count over the tank, over the square root of its mean: 1 = spread at random, under 1 = spaced evenly) | 1.41 | 2.88 |
| neons: nearest neighbour, lengths | 3.24 | 1.91 |
| neons: one way (share of the shoal on the same heading) | 0.09 | 0.62 |
| cardinals by the discus: bunching | 1.64 | 2.11 |
| cardinals: nearest neighbour, lengths | 3.53 | 2.58 |
| discus: one before another | 8 % | 8 % |
| discus: nearest neighbour, lengths, 5 % / mean | 1.01 / 1.25 | same |
The shoal now gathers and thins (each follows its nearest mates in its own heading, and lets a gap open where nobody is), where run 4's were spaced nearly
evenly. The tetras' set touches: with the multi-solid feel (each end feels every solid within a third of a length, so the two arms of a crook push both ways)
and the fault in `_choose` put right, the ten minutes have no tetra middle more than 1.5 mm in and no snout or tail more than 5 mm; the deepest touch at any step 8.4 mm.
The discus piles: not touched by anything in this view. life_core.look keeps every pair `apart + SKIN x length` between their skins, measured as a ball
round the line through each body, so flat fish one before another are held as far apart as side by side: the nearest is never under a length (5 % 1.01).
The film has the nearest under a length and fish one behind another. `apart` (0.06 m, a guess from run 4) is calibrated against that: tried at 0.03 and
0.015 (round 4).

Looked at (`r3-north.jpg`, the green tank whole, single size; `r3-close.jpg`, the left glass close; beside the Green Aqua film at 1:02 and 1:06, `green_62.jpg`, `green_66.jpg`,
grabbed into the work folder, and the discus film's 0:05-0:08). The left tank close: the discus have their pale moving sheen low on the flank, the blue's lines
wander and break, the cardinals' stripe shows at last. Worst:
1. The green tank is sparse where the film is dense: the film's wood and stones are mostly under bright lime moss, the wood gnarled; ours are bare straight
   stakes in V's and big pale grey boulders that are the brightest things in the picture.
2. Its back is a flat grey-blue; the film's glows nearly white in the middle (the shell draws a lit panel there: 0.8 white times the lamp's level,
   tank_shell_solid.hlsl; my sketch painted it with the shell's wall paint, a fault of the sketch only).
3. The cardinals' stripe is pale white-cyan and speckled, where the photographs' is a saturated electric blue: fish_skin.hlsl colours its mirror only
   55 % of the way to the base colour, so white light stays white.
Changed (the model, not numbers): `planted_green.coat`, moss grown on the real wood and stone meshes, on the faces that look up, in patches, a layer up to 7 mm
thick (the wood's 80 % of its upper faces, the stones' tops 60 %), part of `SM_Planted_GreenMoss`; the stone's paint goes to the film's dark grey
(`planted_set.hlsl` Kind 4, at most 0.165 in place of 0.32); the sketch's lit back is the shell's lit panel; the tetras' own piece colours the light its stripe
mirrors (`aq.warm` on the stripe only, to cobalt-cyan at its luminance: a thin film mirrors in colour).
The discus' place beside another: `apart` at 0.03 and 0.015 (six minutes of seed 1 each) changed the nearest neighbour by nothing (1.22, 1.24 lengths) and
"one before another" only within chance (13 %, 6 %): the spacing that matters is where a fish chooses its place, `beside` (1.0 length), not `apart`.


**Round 4** (09:15; `r4-north.jpg`, `r4-north-close.jpg`: the right mound from x 0 to 0.64 m, 0.28 to 0.64 m up; `r4-close.jpg`). Looked at beside the same frames.
The back now glows nearly white in the middle and the stones are the film's dark grey; the neons' stripe reads blue, the cardinals' a lighter blue than the
photographs' but no longer white. Worst:
1. The moss is a sprinkle: single fronds 6 mm long at 34 000 a square metre cover a quarter of the wood and the stones' tops, so the wood still reads as bare
   stakes. The film's moss is a thick bright layer.
2. The Java fern on the big stone is a dark agave: seven blades 5.5 cm wide from one point.
3. The stems stand as even green columns, like bamboo; the film has bushes of many kinds and heights. And top right, the tallest stems lie along the surface
   with their image in it, a green cross.
Changed: moss fronds one to one and a half centimetres, 110 000 a square metre, wider: several layers; the fern three narrow fronds (3.3 cm) about each of the
scene's seven, paler. The stems and the surface cross are left (below, "What is still wrong").
The discus' place beside another (ten minutes of seed 2 each): `beside` 0.7 with `apart` 0.06 and 0.03 against the base: one before another 8 %, 8 %, 9 %;
nearest neighbour 1.27, 1.21, 1.25 lengths. No number of this view's moves it (below).

**Round 5, the last of this stage's looking** (09:27; `r5-north.jpg`, `r5-north-close.jpg`). The wood's upper sides and the stones' tops are under a layer of moss now,
the fern is a Java fern of many narrow fronds; with the near-white back and the dark stones the tank reads as the film's kind of tank. Worst, still:
1. The moss is mid-green where the film's is lime under its strong lamp (changed after this look: `planted_set.hlsl`'s moss to (0.042, 0.105, 0.014), seen in
   the together stage's stills of the right TV, below in together.md).
2. The stems behind are even columns of one kind, where the film has bushes of many kinds and heights, some red at the top.
3. The wood is the scene's straight limbs, where the film's is gnarled and branching.
These, the discus piles and the surface's green cross go on to the next stage ("What is still wrong").

**After the rounds: the tests.** With `-x`, round 2's failure had hidden test_they_live: the discus looked round 0.89 times a minute each (at least 1 asked). The own-frame
berth of round 3 had not raised "one before another" (8 %, run 4 6 to 8 %), so Shoal.choose is back as run 4 had it; then they look round again (test passes).
That world had a cardinal resting with its middle 2.8 mm in a thin upright root (a capsule 4.9 mm thick, solid 151 of the left tank) for a second. The cause:
a tetra's body was felt against the set only at 0.06, 0.44 and 1.0 of its length, so a root a centimetre thick could lie through the body between the last two
with neither spring touched (my first guess, that its choice of way read every way as blocked, changed nothing: the same world to the last digit, and is gone
again). Now every one of its six stations feels the set, each as thick as the body is there (`planted_tetra._contact`, `slims`). The snout and tail check
stays: at most 4.1 mm (limit 6), and the 18 mm tail in a knee is gone. With that, test_planted's
ten minutes pass test_nothing_goes_through_anything (11:40), and 14 of its 16 pass. The two that do not are the cost (`test_its_cost`, `test_a_step_fits`): a step's
middle 12.8 to 14.5 ms from 11:15 on. Not this view's code, as far as an alternating test can say (`ab.py` in the work folder, 11:45: 600 steps of planted, then
600 of the cichlid, whose files nobody changed, three times each): both have two modes, planted's fast steps at 2.9 ms as at 10:11 and the cichlid as slow,
14 to 15 ms in the middle; the load average 11 to 12. At 10:11, with the same world (only the three felt pieces then), test_scenes' cost passed at 3.61 ms
(95 in 100 under 4.91). Again at 12:02 (load 11.4 to 12.8): the same, planted 13.8 to 14.3 ms in the middle (fast steps 2.9),
the cichlid 14.7 to 15.4. The cost tests must be run again when the machine is quieter; scene.ms 6.0 is not touched:
`aquarium/tools/builder_cpu.sh python -m pytest -q -s aquarium/service/tests/test_scenes.py -k "planted and cost"` and test_planted.py `-k "cost or step_fits"`.

## What was built or changed (all of it this view's own files)

- `aquarium/tools/planted_discus.py`: the paint (pearl, silver, the blue's maze varied and broken, into the fins). `planted_tetra.py`: `STRIPE`, the stripe at metal 0.97, `shaders()`.
- `aquarium/unreal/Shaders/planted_tetra_skin.hlsl`: the stripe mirrors the surface's light wherever it faces, in colour (cobalt to cyan).
- `aquarium/tools/planted_green.py` (new): Anubias on the roots; the green tank's bed, carpet, stones, wood, moss (with `coat`: moss on the real wood and stones), bushes, stems,
  Java fern; the falling leaf's mesh. `aquarium/unreal/Shaders/planted_set.hlsl`: plants (Kind 3) and stone (Kind 4), aqua soil.
- `aquarium/service/world/planted_leaf.py` (new): the falling leaf, a plate in the water (Andersen's model); a species of the scene.
- `aquarium/service/world/planted_tetra.py`: every station of the body feels every solid it is in; mates and `follow` (the shoal).
- `aquarium/service/world/planted.py`: the leaves; Shoal.choose as run 4 had it (above). `aquarium/scene/planted.json`: the discus tank's shell from the film (navy back, clear water,
  cool bar), nine Anubias balls, the tetras' `follow`, `mates`, `alone`, the leaf species.
- `aquarium/tools/planted_shapes.py`: each tank's own lamp, `Room` and back (the lit panel); `planted_export.py`: the set meshes, the leaf, each fish's `Room`.
- `aquarium/tools/planted_encounters.py`: "bunching" for the tetras. `aquarium/service/tests/test_planted.py`: the snout and tail check; the leaf.

## How to run it

```bash
cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.; J=aquarium/tools/builder_cpu.sh
$J python -m aquarium.tools.planted_shapes tv OUT.jpg px=960 ss=1 screen=north-screen [window=x0,x1,y0,y1]     # a TV whole or a window of its glass
$J python -m aquarium.tools.planted_encounters piece OUT.json 6 --seed=1 [--scene=PATH]                         # the figures (bunching, one before another ...)
$J python -m pytest -q -s aquarium/service/tests/test_planted.py                                               # no -x: a first failure hides the rest
$J python -m pytest -q aquarium/service/tests/test_scenes.py -k planted
$J python -m aquarium.tools.planted_export                                                                     # after any shape change
```

## What is still wrong (what a viewer would see)

1. The discus pile one before another no more than before (8 % of the time; nearest neighbour 1.25 lengths, never under 1.0 in the median): five tries at this view's
   numbers (`apart` 0.06, 0.03, 0.015; `beside` 1.0, 0.7) and one at its model (the own-frame berth) moved nothing. What holds them a length apart is in how
   the habits share their time and in life_core's spacing, not in a number here; the next builder should count, per habit, how close a discus comes to its
   nearest while it does it, and find the one that keeps them at a length.
2. The green tank is still sparser and more regular than Green Aqua's: the wood is the scene's straight limbs (the film's is gnarled, branching, under moss), the stems
   stand as even columns of one kind (the film has bushes of many kinds and heights, red tops at the middle), the moss is green but not as thick.
3. Top right of the green tank, the tall stems that lie along the surface show with their image in it: a green cross that the film does not have.
4. The cardinals' stripe is blue but lighter than the photographs' electric blue; the white specks on it are the lamp's glints.
5. In the processor's pictures at single size the discus' clear fin edges fray to dots (its sampling of the clear map; the engine's still will say).

## What the next stage should do first

The engine (aquarium/handover/planted.md, "Next: in the engine"): the discus' sheen under the real bar, and the green tank's back, moss and stones under its lamp,
are the questions the processor cannot answer. Then (1) above with a count per habit, and the green tank's wood and stems (2).

