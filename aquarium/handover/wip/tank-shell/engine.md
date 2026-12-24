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
| 10 | 24-164733-tank-shell | 16:47 | round 4: all six materials; the bar, left TV; the spots, right TV | @J10@ |
| 11 | 24-164734-tank-shell | 16:47 | round 4: the terrarium, left TV; a clip of 3 s of the bar's tank | @J11@ |

(24-135814, 24-135815, 24-155602-tank-shell-2, 24-162716 and 24-162722 were taken back before they ran, to put more right first, and are not counted.)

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
$PY add tank-shell --minutes 5 --who "Aquarium scenes" "tank_shell_still --tag r5 --materials solid,mirror bar-south spots-north"      # settings bar, spots, air; TVs south, north; =854x480x180 makes a clip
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
