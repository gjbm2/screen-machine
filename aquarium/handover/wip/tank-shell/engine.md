# Tank shell, Run 2, stage "engine"

24 Dec 2026, begun 12:33. The shell's first real pictures from Unreal. State at the start: the build stage finished (its note `build.md`), records exported 12:29 and 12:30, no job of this view had ever run.

## Jobs (at most twelve)

| # | id | asked | what | result |
|---|---|---|---|---|
| 1 to 3 | 24-124036-tank-shell, -2, -3 | 12:40 | materials and three stills | failed in 3 s each, before Unreal: `scene_glb.refresh` read the shell's own record `assets/tank-shell/tank-shell.json` as an import spec (KeyError 'meshes'). The records are now `tank_shell.json` and `tank_shell_terrarium.json` |
| 4 | 24-132059-tank-shell | 13:20 | all six materials, then the left TV's tank (bar) | ok, 4.9 min in all: materials 58 s, level 43 s, still 49 s. All six compiled at the first attempt. `tank_shell_1` |
| 5 | 24-132059-tank-shell-2 | 13:20 | the right TV's (two spots) | ok, 2.0 min. `tank_shell_2` |
| 6 | 24-132059-tank-shell-3 | 13:20 | the terrarium, left TV | ok, 4.9 min (waiting on the machine; the work was about 1). `tank_shell_3` |
| 7 | 24-140052-tank-shell | 14:00 | solid, mirror, lamp again; the left TV, dressed with stones | ok, 2.9 min: materials 90 s, level 38 s, still 22 s. `tank_shell_4` |
| 8 | 24-140052-tank-shell-2 | 14:00 | the right TV, dressed | ok, 1.6 min: level 30 s, still 54 s. `tank_shell_5` |
| 9 | 24-155602-tank-shell | 15:56 | round 3: solid, mirror; the bar and the terrarium, left TV | ok, 3.9 min: each still's level 47 to 55 s, its picture 8 to 53 s. `tank_shell_r3_bar_south`, `tank_shell_r3_air_south` |
| 10 | 24-164733-tank-shell | 16:47 | round 4: all six materials; the bar, left TV; the spots, right TV | ok, 19:38 to 19:39, 2 min: materials 58 s, a level 7 to 11 s, a still 6 s. `tank_shell_r4_bar_south`, `tank_shell_r4_spots_north` |
| 11 | 24-164734-tank-shell | 16:47 | round 4: the terrarium, left TV; a clip of 3 s of the bar's tank | ok, 1 min; 180 frames took 13 s. `tank_shell_r4_air_south`, `tank_shell_r4_bar_south_clip` |

| 12 | 24-215411-tank-shell | 21:54 | round 5: all six materials; the three settings through both TVs; clips of 90 frames at 1280 x 720 of the bar's and the spots' tanks, and the bar's again with the engine's own frame mixing | ok, waited 27 min, ran 5.2: 90 frames about 14 s. `tank_shell_r5_{bar,spots,air}_{south,north}`, `_bar_south_clip`, `_spots_north_clip`, `_bar_south_clip_plain` |

That is all twelve. (24-135814, 24-135815, 24-155602-tank-shell-2, 24-162716 and 24-162722 were taken back before they ran, to put more right first, and are not counted.)

## How to run it

```bash
cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.; P=~/.venvs/sm-aquarium/bin/python; PY="$P -m aquarium.tools.unreal_jobs"
# 1. the records (a second each); after any change to tank_shell.py, tank_shell_export.py or the scene file
for o in "" "--which terrarium" "--dress" "--dress --swap" "--which terrarium --dress"; do $P -m aquarium.tools.tank_shell_export $o; done
# 2. off the engine: what the mirrors will show, in a second or two (top half exact, bottom half the shader's own text); --picture takes the colours from an engine still
$P -m aquarium.tools.tank_shell_mirror_check --dress --ruffle 0.24 --size 1280x720 --picture <workspace>/renders/unreal/<a still>/0000.png --out /tmp/m.png
aquarium/tools/builder_cpu.sh $P -m aquarium.tools.tank_shell_check                       # every shader through dxc, the water and light number for number
aquarium/tools/builder_cpu.sh $P -m pytest -q aquarium/service/tests/test_tank_shell.py
L=/Game/Aquarium/TankShell/TankShell.TankShell
$P -m aquarium.tools.unreal_dry aq_tank_shell "materials()" "open=$L" "level('south-screen','tank-shell-dressed')" "still('/tmp/x',1280,720)" --compile
# 3. the engine, through the queue only
$PY add tank-shell --minutes 5 --who "Aquarium scenes" "tank_shell_still --tag r5 --materials solid,mirror bar-south spots-north"      # settings bar, spots, air; TVs south, north; =1280x720x90 makes a clip; --plain bar-south=... the same with the engine's own frame mixing
$PY wait <id>
# 4. beside the photograph and the film
$P -m aquarium.tools.tank_shell_rounds --tag r5 tank=tank_shell_r5_bar_south spots=tank_shell_r5_spots_north                          # -> <workspace>/renders/tank_shell/rounds/engine_*_r5.jpg
```

The common driver works against the real engine as it is: `scene_still --module aq_tank_shell --shaders 'tank_shell*.hlsl' --name tank_shell_1 --steps materials,level,still`. `tank_shell_still.py` only calls it several times in one turn of the queue.

## Rounds of looking


**Round 1** (`tank_shell_1`, `_2`, `_3`). Right at once: the glass is the picture to the pixel, the box reads as a lit tank, the surface is a rippling mirror, shafts and pools under the spots, things break at the terrarium's line. The worst:
1. Near anything within 40 cm, the end mirrors broke into slabs and stairs. The shader followed the thrown-back line in 18 coarse steps and took everything to be 12 cm thick or so. Now: 30 steps that fall differently in each pixel; a line that passes behind a thing meets it only if the thing,
   taken as round behind its outline, reaches that far; what it never meets shows the wall. Worked out offline with `aquarium/tools/tank_shell_mirror_check.py`: the shader's own text on a colour and depth picture, beside the exact mirror image (4 % of the ends' points off, all at outlines).
2. Burnt out: bed 0.83 of white, stones without form. The engine gave 1.75 times the processor's picture under the bar, 0.9 to 1.4 under spots: its bounced light comes on top, off a bed that was too white. Now `BRIGHT` 0.62 in the export, and a bed the colour of pale sand.
3. Under the bar: a hard black shadow in the right corner, and dark specks all over the back wall. The engine casts a light's shadow from its middle, however long it is, with noise that grows with its size. Now a bar is three lights of 44 cm, each with its own shadow.
Also changed: the bar over the back third (12 cm up, z -0.46), a pale back wall and a livelier surface, as in photograph B1 and the empty tank's film; the bed has tipped grains, soft hollows and an uneven top edge at the glass in place of a ruled dark strip.

**Round 2** (`tank_shell_4`, `_5`; sheets `engine_tank_r2.jpg`, `engine_spots_r2.jpg`), with river stones and a filter pipe in place of the grey solids. It reads as a tank of water with stones in it, and the light falls off from the top as in B1 (top to bottom,
of 255: B1 201 214 152 103 18; ours 221 224 175 137 159; B1's bed is black soil). The worst:
1. The end mirrors were stippled, and the pipe had a ghost beside it.
2. The surface was a smooth pale band beside B1's streaks.
3. Thin dark ruled strips along the picture's foot and along the ends: a frame, where there must be none.
Changed: a line that passes the back wall ends just behind it; colours are read at a pixel's middle; more ruffle; a deeper, uneven section of the bed.

**Round 3** (`tank_shell_r3_bar_south`, `_air_south`; `engine_tank_r3.jpg`, `engine_air_r3.jpg`). The stones and the fall of light are right; the stipple is gone. The terrarium's break at the waterline is right: bank, log and branch shift where they cross it. The worst:
1. The surface is still too plain in the middle, and its far edge is a ruled line. In B1 crests stand in front of one another and the edge along the back wall is wavy. The mirror was a flat sheet with leaning light: the wrong kind of model. Now the shader finds the water's
   real height along the line of sight (`rise`, `TS.DIP`), so crests hide what is behind them and the far edge is as wavy as the water; and a ripple steep enough to let light through shows the lamp or the dark room (`window`).
2. Ruled lines again: a black hair along each end at the surface (taken away), a black strip along the picture's top (the level was 4 mm under it, now half a millimetre), a brick-like kerb with vertical stripes along the foot (the shader took the lower half of the section for
   the bed's top; now it goes by the way the face looks, and darkens downwards).
3. The filter pipe was not drawn, though its shadow was. The engine asks whether a thing is hidden by its TRUE place, which for the last quarter of the tank is behind the drawn back wall. Now `bounds_scale()`. **Every view will meet this.**
Also: dark corners at the top, where a real bar goes on in the mirror of the end panes (two more lights without shadow); in the terrarium, lamps so narrow that they drew scallops on the walls, and a white bed.
Before round 4 the spots of round 2 were looked at again beside B12 and the discus film: two searchlights in fog, with hard black wedges between them, and no surface to be seen. Changed: a third of the haze, three softer lamps in place of two, and the haze is now
thrown back off the leaning water too, so the shafts break into dashes in the mirror (`tank_shell_haze.hlsl`).

**Round 4** (`tank_shell_r4_*`, 19:39; the first with a clip). The surface is right as a still: crests stand in front of one another, the far edge is wavy, the pipe breaks up in it as in B1; the pipe is drawn. The worst:
1. **In the clip the mirror under the surface smeared into grey speckle.** The first frame is clean (the engine had warmed up on still water), the rest are not. Three causes: the shader's own noise changed every frame, which only helps what stands still; the shortest ripples are finer than a
   pixel at the far edge; and the upscaler brings old frames back (`r.TSR.Resurrection`, on in the laptop's settings; round 5 showed that this one does NOT matter). The clip was 854 x 480, drawn at 572 x 320, so it shows this at its worst. Changed: for moving water the noise is each pixel's own and never changes; the ripples are taken as the mean over
   what one pixel covers (`slope(q, y, B)`); `WATER_MOVES` in `aq_tank_shell.py` switches off the old frames.
2. In the end mirrors: a white hook beside each end, stipple beside the pipe, a ghost of it. A line that only grazes a stone's outline was taken to meet it. Now it meets a thing at its outline only if it really touches; 56 steps in place of 36; what it never meets is the bed or the wall where it comes to them.
3. Under the spots: bright wavy strands all over the black back wall, like weed. That was shine (specular 0.2) from light that runs down the wall; under water paint and stone hardly shine: 0.04. The shafts had no rays in them: now each lamp's shaft is broken by the ripples it came through, softly.
Also changed: the bed against the glass was a kerb of bricks: now in heaps and dips; gravel of a natural colour under the bar; a bar as long as the tank (dark corners at the top); less light without direction (0.5 to 0.32), for darker undersides; black seams and driftwood in the spots' tank, whose dark mirror
had nothing to show; shorter glints along the glass.

**Round 5** (`tank_shell_r5_*`, 22:20; sheets `engine_*_r5.jpg`; the card). All six stills and the clips were looked at. The water stays water when it moves: crests, the wavy far edge, the driftwood and the pipe break up in the mirror as in B1. The gravel in its uneven section at the glass reads as in B11,
the bar's top corners are no longer dark, the shafts under the spots are soft, the terrarium's things break at the waterline. In the mirror's middle a pixel stands out from its neighbours by 1.04 of 255 on the mean in the clip, 0.94 in the still, 1.14 in round 4's clip;
beside the pipe 4.1 (round 4: 5.4). With the engine's own frame mixing it is the same (1.06, 4.2): **the shader's changes cured the smearing, `WATER_MOVES` did nothing**. Nobody needs it; the name stays because `aq_cichlid.py` imports it. The worst:
1. In the bar tank's end mirrors, low down: pale outlines of stones that are not there, and the pipe's foot half as bright as it should be. What a mirror shows of a place hidden behind a stone was taken from higher up the wall, where the wall is brighter.
2. Under the spots: faint bright strands on the black back wall, still a little like weed; a row of white dashes and dark hairs along the picture's top edge.
3. The terrarium: the lamps draw scallops on plain walls; the wall over them is black; the pool seen from above is a strip of 3 cm.

**After round 5, proved on the processor only (22:56), NOT YET DRAWN BY THE ENGINE.** Shaders all compile, the numbers agree, 13 tests pass, the dry run is clean.
- `tank_shell_mirror.hlsl`: a hidden place takes the colour of the same thing further to the side at the same height, or, on the bed, nearer to the glass. In the offline check the outlines are gone and the bed is whole at both ends; a few light dots remain. Ends 7.7 % of points off by more than 0.15 (at outlines and in
  what no picture can know), surface 0.4 %.
- `tank_shell_lamp.hlsl`: the ripples' net is smeared where light runs down within 1.5 cm of the back wall, against the strands.
- `tank_shell_solid.hlsl`, `tank_shell_stone_move.hlsl`: the terrarium's upright pole is smooth (its lumps made a skirt at the waterline).

So the engine's built materials are one edit BEHIND the files: `solid`, `mirror` and `lamp` want building again.

**The card** (23:26): `<workspace>/review/tank-shell-2-engine/`, the bar tank through the left TV as round 5 drew it (so with the pale outlines at both ends low down), and `compare.jpg`, all six stills beside their photographs. After the job below, draw the card's still again.

## The mirror's steps, a view's own (25 Dec, after the keeper's 23:18)

The keeper measured the surface mirror at 3 to 4 ms a window in the cichlid tank (P4000). Its cost is the line followed through the picture: 56 steps, each one a place in the picture and a depth read, besides the short searches at an outline.
The count is now the shell's `steps` (`TS.Shell`, default 56), carried in each enclosure's own numbers as `Mark.z` and read by `tank_shell_mirror.hlsl` at run time. Not a number compiled in: the mirror material is one for every tank view (`materials()` builds it
from the shell's own record), so only a material instance's numbers can differ from view to view. A record made before (the cichlid's of 24 Dec) has 0 there, which the shader takes for 56: nothing changes for a view until it says so in its
shell, e.g. `"steps": 16` in its scene file's `shell` block, and writes its record again. The built mirror material must be built again once (`--materials mirror`) before any view's count counts.

How many are needed was measured on the processor with the shader's own text (`tank_shell_mirror_check.py`, new: `--ends painted`, `--close` for a rock pile with stones up to 3 to 4 cm under the surface and a 6 mm stem 2.5 cm under it, `--sweep`, `--full`).
Share of the mirror's pixels that differ by more than 0.15 from the picture at 56 steps (the shader's own error against the exact image, which no count changes, is 3.6 to 10 %):

| tank | 40 | 32 | 24 | 16 | 12 | 8 |
|---|---|---|---|---|---|---|
| painted ends, the cichlid's ruffle 0.085, river stones | 0.13 % | 0.18 % | 0.27 % | 0.33 % | 0.37 % | |
| painted ends, ruffle 0.085, stones close under the surface and the stem | | 0.22 % | 0.31 % | 0.38 % | 0.41 % | 0.55 % |
| glass ends, ruffle 0.24, stones close (whole picture) | 0.25 % | 0.32 % | 0.42 % | | | |

Looked at (sheets in `/tmp/claude-1000/s/881950641706/scratchpad/tank-shell-3/`: `steps_painted2.png`, `steps_crop.png`, `glass_ends_full.png`): with painted ends, 56, 16, 12 and 8 steps show the same broken reflection of a stone, the same dashes of the stem, the same stripes in the corners.
With glass ends, 24 steps look like 56 at one end, but at the other the speckle that a close stone leaves in the end mirror (what the picture cannot know behind it) is denser. So:

- **Painted, black or no end walls (the surface is the only mirror): `steps: 16`.** About a third of the 56 steps' work in the loop. Not yet measured in the engine: the time saved has to be read on the P4000 by the view that sets it.
- **Glass ends: keep 56.**

## Still wrong, as a viewer would see it

- What is under "worst" in round 5, until the job below has been run and looked at.
- A thin black hair along the picture's top edge in the bar's and the spots' tanks (the dark room seen over the water's line), and in the bar's one dark fleck in the middle of the mirror, a wave steep enough to be a window. Not worked on.
- Beside B1 the surface is a narrower band with finer, more even wrinkles; B1's has long streaks. The eye is higher there, but the wrinkles could be longer. The bed's top is flat; the film's lies in heaps.
- Spots: the bed is grey-white and the whole tank nearly without colour; B12 and the film are warm.
- A little speckle beside the filter pipe when the water moves, and in the pipe's shadow.
- Bar: the stones are flatly lit, less modelled than in B1's kind of photograph.
- The stand-ins (round stones, branches like spears, a bare pole) look like stand-ins. The views bring the real things.
- The terrarium's empty walls and dark top: the view's plants and backdrop must cover them, or its lamps stand higher and wider.
- No bubbles, dirt or film on the panes. Not looked at: the clips at a TV's own size, and the live path (these are all film-quality stills and clips).

## What the next stage does first

The job below also builds the mirror with the count in it (`Mark.z`). Until it has run, every view's mirror does 56 steps whatever its shell says. Then the cichlid's builder (when the owner lifts its pause) puts `"steps": 16` in its tanks' `shell` and reads the cost on the P4000.
No Unreal job was used for the steps (the stage's twelve are spent); all of it was proved on the processor (25 Dec, 01:10 to 02:30): dxc, the numbers, 13 tests, the dry run with compile.

One job, then look at the four corners low down, the black wall, and the top edge:

```bash
$PY add tank-shell --minutes 5 --who "Aquarium scenes" "tank_shell_still --tag r6 --materials solid,mirror,lamp bar-south spots-north air-south bar-south=1280x720x90"
```

## Faults met in the common tools (none edited)

- `shader_run.py`: a comment that ends in the word "out", followed by a line that starts with `float`, is taken for an `out float` parameter, and the C++ does not compile. Worked round by wording.
- `unreal_dry.py`: a `level()` that checks that its own level is open needs `open=<level>` before it, or the dry run stops there.
- `scene_glb.refresh` took a view's shell record named `<view>.json` for an import spec (jobs 1 to 3). Mended by its owner; the shell's records are called `tank_shell.json`.
- Not a tool: see-through moving water cannot tell the engine's upscaler that it moves (`r.Velocity.TemporalResponsiveness.Supported` is off and read-only at run time). With the shader's fixed noise it is not needed for this.

---

# Run 5, stage "engine, second part" (25 Dec, from 06:00)

The shell in the engine, early, because goldfish, planted, home-reef and terrarium build their containers on `aq_tank_shell` from today. At most 10 jobs and one clip job. Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/tank-shell-5/`.

## Where it stood at 06:00

Nothing of this stage begun (no folder, no job in the queue). Round 5's six stills measured with `look_contrast --check` (whole picture; all pass):

| still | 1-99 stops | local | darkest 1% | middle sRGB |
|---|---|---|---|---|
| r5 bar, south | 6.25 | 1.00 | 0.0100 | 146,160,159 |
| r5 spots, north | 7.29 | 1.27 | 0.0046 | 31,42,39 |
| r5 air, south | 6.16 | 1.07 | 0.0047 | 99,98,83 |

The dark bed section and the stones carry the totals; the wall and the water above them are what is flat. Looked at by eye, beside B1, B12, the films and the live scenes' stills (`look_base_reef`, `look_base_bigtank_l`) and the cichlid's last still (`lr_cichlid_l_owner`, the shell as the owner saw it):
- **The "felt":** under spots, thin wavy bright strands hang down the whole black back wall like folds in cloth (the lamp's net drawn down the wall; the fix of 22:56 not yet built). The cichlid's painted walls show the same soft folds.
- A ragged black hair along the picture's top edge: the line shader's dark band (from 1.2 mm under the water up) lies on the picture's top 1 to 2 mm in a full tank.
- The dark fleck in the bar's mirror: a ripple steep enough to be a window shows a "room" of 0.05 of the lamps' light (0.15) in a mirror of a lit wall (about 0.8).
- The bed's top is a flat even plane; the spots tank is white light on pale sand, colourless beside B12's warm light and gold gravel.

## Changed before job 1 (all in one job with the build that was owed)

- `aq_tank_shell.py`: `FILL_LIGHT` 0.25 and `fill(rec, st)`, the look's proposal (`aquarium/handover/platform/look/README.md`), without `aq_level.below` (not in `aq_level` yet): lower half black. It reuses a "tank fill" already in the level, so a view's call and aq_scene's later one make one light. The shell's own `level()` calls it.
  **For the reef's lead:** the look's `look-real-platform.patch` hunks for `aq_tank_shell.py` are in already; apply the others without them.
- `tank_shell_line.hlsl`: nothing in a full tank (its line is where a real one is hidden above the glass); the terrarium's line as before.
- `tank_shell_mirror.hlsl`: a window shows a lit lid's underside, 0.12 of the lamps' light in the air (was 0.05).
- `tank_shell_solid.hlsl`: the bed's top lies in low heaps, by its light only (four waves 12 to 47 cm, slope about 0.16, hollows up to 13 % darker); `TS.bed()` is still the plane, so nothing a view stands on it moves.
- `aquarium/scene/tank-shell.json`: the spots tank's lamps warm (1, 0.86, 0.66) and its gravel gold (0.34, 0.25, 0.135).
- Also, after the first dry run: `pebbles` (a new setting, default 0.3, in `Mark.w`): gravel of 6 to 11 mm among the grains, each its own shade, with a dark ring where it presses in. The dry run caught a constant array in the Custom node (all zeros in the engine): written out instead.

Pre-flight (one gated job, 05:58 to 06:20 waiting, about a minute's work): five records written again, every shader through dxc, the numbers, 13 tests, the dry run with compile clean.

## Jobs (at most 10, and one clip job)

| # | id | asked | what | result |
|---|---|---|---|---|
| 1 | 25-062220-tank-shell | 06:22 | materials solid, mirror, lamp, line; the bar tank, left TV; the spots tank, right TV | ok, 0.9 min, no wait. `tank_shell_r6_bar_south`, `_spots_north` |
| 2 | 25-062221-tank-shell | 06:22 | the terrarium, left TV; 90 frames of the bar tank | ok, 0.6 min. `tank_shell_r6_air_south`, `_bar_south_clip` (90 frames in 13 s) |
| 3 | 25-082846-tank-shell | 08:28 | all six materials (the longer waves, patina, pebbles, heaps); the bar tank, left TV; the spots tank, right TV; at the shared exposure -0.75 | ok, no wait. `tank_shell_r7_bar_south`, `_spots_north` |
| 4 | 25-090107-tank-shell | 09:01 | the bar and spots tanks at exposure 0; the terrarium at -0.75 | ok. `tank_shell_r7_bar_south_e0`, `_spots_north_e0`, `_air_south` |
| 5 | 25-115219-tank-shell | 11:52 | materials solid and mirror (the search mended, the patina); the bar, spots and terrarium at the tanks' exposure 0 (`r8`) | NOT RUN by 17:05: nothing in the queue has run since about 11:35 (the session is up and Windows says it responds; the runner waits for it). Left in the queue: it builds the two materials the views need |

## Rounds of looking (this stage)

**Round 1 (r6, jobs 1 and 2, 06:24).** Looked at whole and in crops; the clip as strips of the surface band over five frames. Better than round 5:
the pale stone outlines low in both end mirrors are gone; the cloth-like strands on the black wall under spots are gone (soft shafts only, as in the films);
the spots tank is warm, gold gravel under a moving net of light, near B12's mood; the moving mirror breaks up over the pipe as in B1. The worst:
1. **A black row along the picture's top that comes and goes**: row 0 is 32 of 255 in frames 0 and 60 of the clip, 204 in the others. Not the line (now gone in a full tank): the water stood 0.5 mm under the
   top edge and the engine's jitter looked into the empty air above it in some frames. Moving, a flickering hair. Now `TS.TOP` -0.004: a full tank's water stands 4 mm over the picture's top edge, as a real one's does behind its rim.
2. **The bar tank's back wall is one flat pale card** (the "felt"): even matt paint, nothing a real wall shows after weeks in water. Now `patina` (0.5): soft mottling, algae dots where the light falls, mulm's greenish band along the bed.
3. **The pebbles lie in rows like a mosaic, and the heaps do not show**: the pebbles could only move 0.1 of a cell; heaps of slope 0.16 under light from nearly overhead change it by a few percent.
   Now pebbles of 4 to 10 mm anywhere in their cells, a lighter ring; heaps of slope about 0.3, hollows a little darker.
Also: the windows in the mirror are still grey blobs at 0.12 (now 0.20); sparse single dark pixels along curves in the mirror (faint at a TV's size; not worked on); the left end mirror still stipples beside the pipe and keeps a faint pale arc low down.

**Round 2's changes, offline** (06:30 to 06:45):
- A full tank's water DRAWN 4 mm over the picture's top edge: `TS.OVER` 0.0045 over the world's level, `Shell.drawn`, used by the export only (walls, mirrors, `Box.w`, the lamps under water, the squash's limit). First tried as `TS.TOP` -0.004, which moved every tank view's world by 4.5 mm; taken back so that no world changes. The sheets on the glass stop at the picture, walls and mirrors go up to the drawn water. `test_nothing_is_drawn_in_front_of_or_beside_the_glass` now bounds the mirrors by the drawn water, the sheets by the picture.
- `patina` (0.5, in a plain wall's own kind number, 0 to 0.45: old records have none): mottling, algae dots where the light falls, mulm along the bed.
- Pebbles anywhere in their cells, 4 to 10 mm; heaps of slope about 0.3.
- **The waves 4 to 30 cm long** (were 2.6 to 16), the same slopes: tried off the engine first (`tank-shell-5/waves_try.py`: the mirror shader's own text on r6's colours, four tables under B1's surface,
  sheet `tank-shell-5/waves/try1.jpg`). The current table gave small even blobs; 4 to 30 cm gives B1's broad crests and a deeply wavy far edge; 5 to 40 cm made the edge ragged. Every tank view's water changes with it (the world's `Ripple` and every shell material: all six need building again). `test_waves_are_real_water` bounds moved to the new table.
- `still(..., cost=True, exr=True)` in `aq_tank_shell.py` (the engine's CSV profile of a clip; a scene-linear EXR with no tone curve for the HDR figure), `tank_shell_still --cost`, `--exr`, a picture's own record (`bar-south@tank-shell-dressed-s16`), and `tank_shell_export --steps N` (a record whose mirrors follow N steps, named `-s<N>`), to time the mirror on the P4000.

The tank views' tests after these: goldfish 16 pass, terrarium 12 pass; planted fails `test_nothing_goes_through_anything` narrowly (tetras inside the set 0.0029 of the time against 0.002). The planted world was being edited by its builder at the same time (06:08 to 06:40), and in the first run 11 of its tests stopped on errors that were gone half an hour later. An A/B with the old level and waves put back in memory (`tank-shell-5/old_water.py`) waited 25 minutes for a slot and was stopped: with the level moved in the drawing only, the planted world is the same as before but for the shell's waves, and it reads no ripple (no `Ripple`, `slope` or `height` of the shell in `planted*.py`). Its test run again on the final tree: below.

**Pre-flight of round 2** (gated, waited 07:38 to 08:26: a TV was live, `/tmp/aquarium-live`): six records (the five and `--dress --steps 16`), every shader through dxc, the dry run with all six materials, four levels
(one at exposure 0) and a still with `cost=True` and one with `exr=True`: clean (17 Custom nodes, 172 wires). The views' `test_scenes::test_tanks` passes.
`tank_shell_check`'s numbers said NOT ok for the full tanks (net 3.2, light 0.32, squash 14 cm) and `test_export_rows_and_numbers` failed: both compared the drawing,
now at `s.drawn`, with the world at `s.level`. The check's world side is now the shell as drawn (`drawn(s)` in `tank_shell_check.py`: its level is `s.drawn`; the waves stay the
world's own), and the test's squash limit is `s.drawn`.

**The look's platform patch landed at 08:06** (`fb619804f`, not mine): `aq_level.post(st)` now gives every level without a bias of its own the shared exposure -0.75, bloom only over 1
and local contrast 1.5; `Scene.shells()` calls `aq_tank_shell.fill()`. So the shell's own level, and every tank view's built through `aq_scene`, are now at -0.75, which the look's
README expects may be too dark for a lamp-lit tank (its cichlid lines). `aq_tank_shell.level(screen, which, exposure=None)` takes a bias of its own now, and `tank_shell_still`
a picture's `~E` (`bar-south~0`), so that one job can lay the shared -0.75 beside 0.

**Round 2 (r7, jobs 3 and 4, 08:40 to 09:30).** Sheets `<workspace>/renders/tank_shell/rounds/engine_{tank,spots,air}_r7.jpg` and `engine_{tank,spots}_r7e0.jpg`. look_contrast --check, all pass:

| still | 1-99 stops | local | darkest 1% | middle sRGB |
|---|---|---|---|---|
| r7 bar, -0.75 | 7.15 | 1.03 | 0.0045 | 109,128,128 |
| r7 bar, 0 | 6.18 | 0.92 | 0.0106 | 150,167,168 |
| r7 spots, -0.75 | 7.76 | 1.28 | 0.0016 | 17,21,15 |
| r7 spots, 0 | 7.06 | 1.19 | 0.0040 | 30,36,27 |
| r7 air, -0.75 | 6.21 | 1.09 | 0.0027 | 67,68,56 |
| photograph B1 | 14.45 | 1.41 | 0.0000 | 192,198,166 |
| photograph B12 | 14.41 | 1.97 | 0.0000 | 24,54,18 |

Brightness top to bottom (surface, high wall, wall, low wall, bed; the rounds tool): bar at 0 206 213 168 134 beside B1's 201 214 152 103 and the film's 237 182 95 119; at -0.75 180 189 130 97.
Spots at 0 43 42 42 70 beside the film's 57 75 66 68; at -0.75 26 25 25 49. So the tanks take exposure 0 (`aq_tank_shell.EXPOSURE`, `post()`), not the shared -0.75.
The top row is no longer black (164 of 255 at -0.75): the water drawn over the edge holds.

Better than round 1: the surface band has B1's broad crests and its deep wavy lower edge; the spots tank is warm and dark, near B12's mood; no felt strands. The three worst:
1. **Hard dark blots in the bar's surface mirror** (5 or 6 in a still, 958 pixels under 70 of 255 in the band; round 1 had one, called "the dark fleck"). Not windows: they scale with exposure
   (50 -> 77 of 255) and stay a ninth of the mirror round them. The shader's own text off the engine (`tank-shell-5/blobs/why*.py`, through `tank_shell_mirror_check`) never made them,
   because that check fills the top 14 % of its picture with the wall ("the wall goes on up behind it"). In the engine the top 11 % of the plain scene is EMPTY: lines of sight
   through it pass over the full tank's back wall (2 cm over the water) into nothing. With that band magenta, the check's mirror shows magenta blots of the engine's very shapes
   (`blobs/why3.png`, 1,200 to 3,300 pixels a moment). Marking each path (`why5`, `why6`): no mirror sample lands in the band; the blots are pixels whose first search, for where the
   line of sight meets the rippled water, found none and returned what is behind the surface (`if (!met) return Here.rgb`), which is that empty band. The search ran to `Box.w + DIP`
   exactly, and `rise()` stops at DIP (12 mm): under a crest that high the line was never "over" the water. The longer waves stand up to 38 mm at ruffle 0.24 (were about 15),
   so such crests became common. Now the search runs 2 mm further (`tank_shell_mirror.hlsl`). Also, as a net: a sample off the picture, or further than the back wall, takes the back wall
   at its own x instead. The previous builder's reading (a window onto a black room) was not it; the window's 0.20 is kept, it does no harm.
2. **The patina's dots read as dirt** on the bar's wall, and on the terrarium's dry walls as speckled plaster; its mottling (±5 % at 9 cm) cannot be seen. Now: no spots or mulm out of the water,
   green spots of 6 mm, few and faint (12 % darker, mostly a green tint), a film of algae in broad soft patches (22 cm, ±8 %).
3. **The bed is still a flat plane**: heaps given by light alone cannot show from a standing eye that sees the bed nearly edge on; the film's heaps show by their outline against the
   back wall and by the grains' foreshortening, which needs the bed's shape, not its shading. Not done in this stage (see "What the next stage does first").
Also: a hard diagonal crease where the surface meets the right end mirror (it was there in round 1, less sharp); the spots tank's surface band shows only a few gold squiggles
(the wood's tips mirrored), where B12 has a bright band along the top.

**Round 3's changes, offline** (09:30 to 11:50; most of it was waiting for the processor, the TVs were live):
- `tank_shell_mirror.hlsl`: the surface's first search runs 2 mm past DIP; the net for samples off the picture or past the back wall (above). Proved off the engine: with the band over the back
  wall's top empty-deep and magenta, `blobs/why4.py` gives 0 magenta pixels at four moments (1,243 to 3,299 before).
- `tank_shell_solid.hlsl`: the patina as in 2. above.
- `aq_tank_shell.py`: `EXPOSURE` 0 and `post(st, exposure=EXPOSURE)` for the views; the shell's own `level()` takes it unless given another (`None`: the shared -0.75).
- `tank_shell_check.py`: its world side is the shell as drawn (`drawn(s)`), as said above. `shader_run` cannot compare a `float2` with a swizzle (`at < lim.xy`): written out in scalars.
- Pre-flight (one gated job, 11:25 to 11:51): the replica, records `-s16` and `-s1` (for the mirror's cost), every shader through dxc, the numbers, 13 tests, the dry run with compile: clean.

**Round 3 (off the engine only, 11:50).** The engine's round 3 (job 5) did not run. What could be judged without it: the surface band from the mirror shader's own text
(`tank_shell_mirror_check` on r7's colours, the band over the back wall's top empty, four moments; `tank-shell-5/blobs/why7.png`) beside r7's engine band and B1:
1. No blots at any of the four moments (they were 1,243 to 3,299 pixels). Two single dark pixels by the left pipe remain.
2. Beside B1 the band is softer and greyer: B1's crests are white and its glints sharp; ours has few bright crests (the lamp's own glare in the surface is small). Not changed.
3. The far edge of the band is as wavy as B1's. Kept.
The patina and the exposure could not be judged at all off the engine: they wait for job 5's stills.

## Still wrong, as a viewer would see it (Run 5, 17:05)

- **Unseen in the engine:** the mended mirror search, the patina's second form and the tanks' own exposure are in the files, proved off the engine (the first) or measured (the
  exposure, r7e0), but not yet seen in a still. Job 5 builds and draws them when the queue moves.
- The bed is a flat plane meeting the back wall in a ruled line; the film's gravel lies in heaps with a wavy top. Needs the bed's shape (below).
- The bar's surface band has few bright crests beside B1's white ones; the spots tank's surface band is nearly black, with a few gold squiggles (the wood mirrored), where B12 has
  a bright band.
- A hard diagonal crease where the surface meets the right end mirror (round 1 and 2).
- Single dark pixels along curves in the mirror (round 1; faint at a TV's size).
- The mirror's cost at 16 steps is still not read on the P4000 (the two timing jobs were never asked: the queue stood still).

## What the next stage does first (Run 5's)

1. If job `25-115219-tank-shell` has run (`$PY list`; stills `<workspace>/renders/unreal/tank_shell_r8_{bar_south,spots_north,air_south}`): look at them beside `engine_*_r7e0.jpg`
   (`tank_shell_rounds --tag r8 tank=tank_shell_r8_bar_south spots=tank_shell_r8_spots_north air=tank_shell_r8_air_south`): no blots in the bar's surface; the walls' patina as soft
   green patches, not dirt; the terrarium's dry walls plain. If it has not run, ask for it again (the same line) once the queue moves.
2. The mirror's cost, two jobs in opposite orders, alternating (the records `-s16` and `-s1` are written):
   `tank_shell_still --tag t1 --cost bar-south=2560x1440x40 bar-south@tank-shell-dressed-s16=2560x1440x40 bar-south@tank-shell-dressed-s1=2560x1440x40`, then `--tag t2` the other way
   round. `GPU/Translucency` in each folder's `cost.csv`: 56 minus 1 is the march's cost at 56 steps, 16 minus 1 at 16. Put the numbers in `tank-shell.md` ("Pay for mirrors").
3. The bed's shape: a height field in the export (a grid mesh of the bed's top in place of its box's top face, heaps of 1 to 2 cm, `TS.bed()` stays the plane things stand on or
   follows it), so that its outline against the back wall and the section at the glass undulate as the film's do.

## Faults met (Run 5; none edited)

- `shader_run.py` (common): HLSL's comparison of a `float2` with a swizzle (`any(at < lim.xy)`) does not compile as its C++ ("no match for operator<"). Written out in scalars.
- `tank_shell_mirror_check.py` (this view's own): it fills the top 14 % of its picture with the wall, so it could not show what the engine shows where the plain scene is empty over a
  full tank's walls; that hid the blots. `tank-shell-5/blobs/why4.py` copies its `run()` with that band empty-deep and magenta; the next builder may give the check that as an option.
- The Unreal queue: nothing ran from about 11:35 to at least 17:05 (nine jobs waiting, `running/` empty). The session's process is up and Windows says it responds; the runner says a
  stopped job (home-reef's of 11:05) leaves it waiting for the session to answer again. Not looked into further: the session is the lead's.

# Run 6, the same stage carried on (25 Dec, from 20:10, after the PC's reboot)

Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/tank-shell-6/` (run 5's scratch, `tank-shell-5/`, went with the reboot: `blobs/why4.py` is gone).
Job 5 (`25-115219-tank-shell`) was still right (its files unchanged since 11:52) and ran at 20:15, as soon as the lead started the runner again: materials 7 s, each still 5 s.

**Round 4 (r8, job 5).** Sheets `<workspace>/renders/tank_shell/rounds/engine_{tank,spots,air}_r8.jpg`. look_contrast --check:

| still | 1-99 stops | local | darkest 1% | middle sRGB |
|---|---|---|---|---|
| r8 bar, 0 | 6.18 | 0.91 | 0.0106 | 150,168,167 |
| r8 spots, 0 | 7.06 | 1.19 | 0.0040 | 30,36,27 |
| r8 air, 0 | 5.84 | 1.03 | 0.0062 | 98,98,84 |

- **The blots are gone**: r7's band had 958 pixels under 70 of 255 in hard blots; r8's has 68, all of them the pipes' own dark reflection. The search that runs 2 mm past DIP holds in the engine.
- The terrarium's dry walls are plain again (no plaster speckle); under its water the walls are even green.
- The patina does not show on the bar's pale wall at all (its ±8 % is lost in the haze of 0.6 m of water); the wall is an even pale card, as B1's misty back is. Not changed: the views cover most of it.
- Under spots the surface band is as dark as the wall under it (35 of 255 against 35), with the branches' tips mirrored. That is right for an empty tank with a black back: the mirror shows the top 15 cm of the back wall, and the haze already follows the line off the surface (tank_shell_haze.hlsl). B12's bright band is its planting mirrored. A view stands something light and tall near the back ("For the views", what a view must not do).
- The bed: flat in all three, its back edge a ruled line against the wall, its section at the glass a ruled carpet edge. The worst left.
- The crease where the surface meets the right end mirror is still there (the corner's double mirror). Not worked on.

**The bed in heaps (round 5's change).** Light alone could not show heaps from a standing eye that sees the bed nearly edge on. A mesh would mean an import in every view's bring step, so instead:
- `TS.HEAPS`, `TS.HEAP` (2.56 cm) and `TS.heap(s, x, z)` in `tank_shell.py`: four long waves (12 to 47 cm, slopes about 0.07 each), only ever OVER the plane `TS.bed` (0 to 2.56 cm), so a thing a view sets on the plane sits in the gravel by up to that much and no gap ever shows under it. A new setting `heaps` (1; 0 a flat bed).
- The export writes a `bed` row besides the flat one in `solids`: the same box with its top raised by HEAP + 1 mm (and shortened 3 mm at the front, so its top edge does not lean out in front of the glass), kind `GRAINS + 0.25 x heaps`.
- `tank_shell_bed.hlsl` and the seventh material `M_TankShellBed` (masked): each line of sight is followed from where it enters that box (24 steps and three secant steps) to where it first meets the heaps; the pixel is moved there (place, face, and its depth by Pixel Depth Offset, so mirrors, water colour and shadows find it there); a line that leaves by the back wall or an end first is clipped, and the wall behind shows. Then `tank_shell_solid.hlsl` draws the grains there; under `TS_BED` its light-only heaps are off (the hollows only 6 % darker) and its section's top at the glass follows the heaps. In the shadow pass (ShadowReplace) the box's top casts nothing and nothing moves, so the heaps under it are lit.
- `aq_tank_shell.shell()` draws `bed` with it only when the record has `bed` rows AND the material is built; otherwise the flat bed as before. So no view's level can fail for want of it, and an old record draws exactly what it drew.
- Pre-flight (gated, 20:20): seven records, every shader through dxc (the bed node 24.7 kB), the numbers, 14 tests (one new: the shader's heap table is `TS.HEAPS`, the raised box holds the highest heap and stays behind the glass), the dry run with compile: clean, 20 Custom nodes, 0 wrong.

| # | id | asked | what | result |
|---|---|---|---|---|
| 6 | 25-202202-tank-shell | 20:22 | the bed's material; bar, spots, terrarium (`r9`) | |
| 7 | 25-202303-tank-shell | 20:23 | the mirror's cost: 40 frames at 2560 x 1440 of the bar tank at 56, 16 and 1 steps, then 1, 16, 56 (`t1`, `t2`, `--cost`) | |
