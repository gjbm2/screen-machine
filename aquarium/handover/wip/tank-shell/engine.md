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
