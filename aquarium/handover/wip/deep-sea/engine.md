# Deep sea, run 5, stage "engine"

25 Dec 2026, from 09:00. The view's first real pictures from Unreal. Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/deep-sea-5/`.

## Where it stood at 09:00

Nothing of this stage begun: no note, no job of this view in the queue (`unreal_jobs list`), nothing of `/Game/Aquarium/DeepSea/` in the project as far as
the notes say. The together stage left the Unreal side as files, checked only by the dry run (`together.md`); the mend stage the meshes and the lamps' clock (`mend.md`).
The queue at 09:02: the reef's HDR job running (about 25 min).

## Jobs (at most 14, and one clip job)

| # | id | asked | what | result |
|---|---|---|---|---|
| 1 | 25-092400-deep-sea | 09:24 | bring | ok, 24 s: 9 meshes, 15 maps |
| 2 | 25-092716-deep-sea | 09:27 | materials (all eight) | ok, 52 s; nothing failed to compile |
| 3 | 25-092822-deep-sea | 09:28 | level for the left TV, no animals; still 1280 x 720 | ok, 2 s + 4 s. `deep_sea_e1_empty_s` |
| 4 | 25-094120-deep-sea | 09:41 | the EXR hook armed; bring (the rim's maps), level, still; disarmed | ok, 8 + 2 + 6 s. `deep_sea_e2_empty_s` (png without a curve, and the EXR) |
| 5 | 25-101814-deep-sea | 10:18 | EXR armed; materials(['angler']) (its own skin, v2), the hero pose in the left TV, still; the level without animals saved again | ok, 12 + 5 + 8 s. `deep_sea_e3_hero_s` |
| 6 | 25-114300-deep-sea | 11:43 | EXR armed; materials (all, the shaders' `beyond`), the hero pose, still; the level without animals saved again | the session hung at 11:35 and the PC was rebooted at about 20:00; the job stayed in the queue and ran at about 20:15 (run 6): ok, 38 + 2 + 9 s. `deep_sea_e4_hero_s` |
| 7 | 25-202001-deep-sea | 20:20 | EXR armed; materials(['angler', 'comb']) (round 4's corrections), the hero pose, still | |

## How to run

Before any Unreal job, one CPU job: the export (only if a shape or a map changed) and the dry run with every shader compiled:

    aquarium/tools/builder_cpu.sh ~/.venvs/sm-aquarium/bin/python -W ignore -m aquarium.tools.deep_sea_export
    aquarium/tools/builder_cpu.sh ~/.venvs/sm-aquarium/bin/python -u -m aquarium.tools.unreal_dry aq_deep_sea "materials()" "level('south-screen', 'hero')" "level('north-screen')" "still(TMP)" "film('south-screen')" "clip(TMP, 1280, 720, frames=4, cost=True)" "leave()" --compile

(`-u`: once, inside the gate, the dry run's last lines were lost without it.) An armed still (a scene-linear EXR beside the png, which then has no
curve; judge it through `look_tone_sweep`), as one queue job of three steps; NAME, STEPS, LEVELCALL and an optional materials call are the arguments:

    cd ~/dev/screen-machine; export PYTHONPATH=.
    HOOK=//wsl.localhost/Ubuntu/home/gjbm2/dev/screen-machine/aquarium/tools/look_tone_hook.py; OUT=//wsl.localhost/Ubuntu<scratch>/hook
    ARM="unreal_server py \"g={}; exec(open('$HOOK').read(), g); g['arm']('$NAME', {}, True, '$OUT')\""
    DIS="unreal_server py \"g={}; exec(open('$HOOK').read(), g); g['disarm']()\""
    ST="scene_still --module aq_deep_sea --name $NAME --steps $STEPS --size 1280x720 --call \"level=$LEVEL\" --rest \"level('south-screen')\""
    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs add deep-sea --minutes 5 --who "Aquarium scenes" "$ARM" "$ST" "$DIS"

Then judged: `python -m aquarium.tools.look_tone_sweep sweep <renders>/unreal NAME --bias 0 --hdr --png <scratch>/sdr` (the SDR picture, its
numbers and the headroom), and the EXR's boxes against the film's water (the EXR's planes come as G, B, R).
The tape for a clip (the world from second 160 of seed 1, 14 s, 60 warm frames; 29 s of processor):
`aquarium/tools/builder_cpu.sh ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.deep_sea_engine tape 1 160 14`, then the clip job of
deep-sea.md "Next" 3 (`film`, then `clip`, which plays the tape one record an engine frame).

## Rounds of looking

**Round 1** (`renders/unreal/deep_sea_e1_empty_s/0000.png`, the left TV, no animals). Beside the film's frames and the film tool's `t1` (together stage):
1. **The water is black**, (2, 1, 0) in the middle against the film's (21, 30, 47); the only glow is an orange one in the inner top corner. Model faults, found
   by reading the engine's sums against the film tool's (`deep_sea_sketch.lamplight`, `card`), which agree with each other (a card is irradiance / pi):
   - the export worked LIGHT out at exposure 0; the shared post exposes at -0.75 since 25 Dec (x0.59);
   - the fog's albedo had the haze in it, and each lamp's volumetric scattering had it again (x0.75);
   - the engine's fog has one forward lobe (g 0.9); the film tool's phase is 0.97 of a lobe of 0.92 and 0.03 the same every way. The keys and fill shine
     away from the eye, where the one lobe sends back 1.4 to 1.8 times less; the mast's 56 degrees about the same (0.88);
   - the albedo went in as `unreal.Color(r, g, b, a)` by position; the glow's colour (red five times blue) says the blue went where red was. Now by name.
2. **The rim is a neon line**: the port's lip, pale paint (0.30, 0.42, 0.45) a metre from the key lamp, is the brightest thing in the picture, with a
   speckled glow outside it. The brief wants a dark edge with a thin line of caught light, and the film tool drew it so. -> Dark polished metal (0.03,
   0.04, 0.04, roughness 0.16): the lamp is caught as a highlight only (`deep_sea_gear.paint`, LIP).
3. The gear is nearly invisible (all of it under code 10): it follows the light.
Measured: `look_contrast --check` 12.89 / 1.29 / 0.0000 (passes only because it is all black); the middle sRGB (2, 1, 0).
Same league as the live four? **No**: a black picture with a neon frame.

**Round 2** (`deep_sea_e2_empty_s`: fog and rim changed; from now on each still is armed with `look_tone_hook` for a scene-linear EXR, judged as the
engine's curve gives it, `look_tone_sweep sweep ... --bias 0 --hdr --png`). The water's colour is now the film's (blue over red 2.1, the film's 2.2;
green over blue 0.70 against 0.62); the rim is a dark edge with a faint line. Scene light (EXR, median of boxes; `exr_mid.py` in scratch) against the
film's water as the curve wants it, (0.0244, 0.0339, 0.0543):
middle (0.0052, 0.0077, 0.0110), inner top (0.0137, 0.0201, 0.0289), outer top (0.0060, 0.0088, 0.0126), left middle (0.0032, 0.0046, 0.0066),
right middle (0.0080, 0.0117, 0.0168), bottom (0.0035, 0.0052, 0.0074). So the middle is 4.4 to 4.9 times under, and the gear is as dim: the lamps,
not the fog (the fog's in-scatter and the lamps' light on solids go together). SDR 10.54 / 0.80 / 0.0000, middle sRGB (2, 4, 6); HDR headroom 0.16.
The three worst:
1. The water 4.5 times too dark. -> `ENGINE` 4.5 on the lamps' candela only (`aq_deep_sea.py`); the clear animals' `Gain` stays the films' (they sum the
   lamps in their own shaders, as the films do). Why the engine's lamps give 4.5 times less than the film tool's sums for the same LIGHT is not found
   (candela with inverse-square fall-off, manual exposure as a plain gain, the fog's units all read as the together stage assumed).
2. The water is 2.5 times brighter on the inner side than the outer (the film tool's was about 1.5 since the mend; the film is even).
3. The gear is all but black (follows 1).
Same league? **No**: still near black.

**Round 3** (`deep_sea_e3_hero_s`, the hero pose: the anglerfish 1.05 m out, head down, side on; two comb jellies; five lanternfish; the anglerfish's
skin v2: its normal map by a frame from the screen's steps, the mouth and gills darkened where the map says they are shut in, a darker wet rod,
darker fans, the pearl brighter where it faces the eye). The water's middle is now the film's: (0.0242, 0.0353, 0.0505) against (0.0244, 0.0339,
0.0543), sRGB (21, 32, 43) against (21, 30, 47). SDR 15.21 / 1.21 / 0.0000; HDR headroom 1.75 (peak 2.90: the pearl). The three worst:
1. **The anglerfish is pale grey, like wet plaster**, 0.25 (head) to 0.41 (flank) of scene light against the film's fish at 0.069, 0.052, 0.057
   (its (58, 45, 49) through the curve backwards). At round 2's lamps it would be 0.055 to 0.09: the film's. So round 2's reading was wrong: the
   lamps were right and the fog's in-scatter is short. -> `VOLUME` 4.5 on each lamp's volumetric scattering, the lamps' candela as the films'.
   **And it is grey, not brown**: every shader took the water's colour loss over the whole line from the eye, 2.5 m of it the room's air, so a fish
   1 m out lost red over 6.8 m. -> `DSW.beyond(WP, Cam)`: metres beyond the pane's sea face only (`deep_sea_water.hlsl`), in all seven places.
2. **A screen door over the whole body**: the fans' dither read the map's clearness alone, and the skin has patches of it; the dither was fixed on
   the screen, so the upscaler could not average it. -> clear only where the mesh says fan (vertex alpha) times the map's; the dither moves each frame.
3. The lanternfish are bright white cut-outs and the comb jellies flat blue rings (judge again at the right light).
Same league? **No**: the water is now the film's, but the hero is a pale plaster figure.

**Run 6 (25 Dec evening, after the reboot).** The scratch folder went with `/tmp`; `exr_mid.py` (boxes of an EXR, its planes G, B, R put back as
R, G, B) and `compare.py` (the film's 0:19 and 0:25.5 above, the engine's still large, the live jellies and reef below) were written again in
`<scratch>/deep-sea-5/`. Checked on e3: its middle came out as recorded.

**Round 4** (`deep_sea_e4_hero_s`: every material rebuilt with `VOLUME` and `DSW.beyond`). Sheet `<scratch>/deep-sea-5/cmp_e4.jpg`. Scene light:
middle (0.0238, 0.0349, 0.0499) against the film's (0.0244, 0.0339, 0.0543); inner top (0.063, 0.093, 0.133), outer top (0.027, 0.039, 0.055), left middle
(0.011, 0.016, 0.023), right middle (0.038, 0.056, 0.080), bottom (0.014, 0.021, 0.030). The anglerfish's flank (0.082, 0.075, 0.078) and (0.078, 0.063,
0.065) against the film's fish (0.069, 0.052, 0.057). SDR 13.75 / 1.28 / 0.0000, middle sRGB (21, 31, 42); HDR headroom 1.55 (peak 2.74, the pearl).
The anglerfish is now a dark body with teeth, the jaw, the eye and the rod in its groove; no longer plaster. The three worst:
1. **The comb jellies are flat rings of light**, like lenses: only the rim lights (0.025 inside, 0.30 at the rim) and the rows are the spectrum alone,
   a third of the light in each channel, fainter than the rim. In the photographs of comb jellies in lamplight (`references/photos_set.jpg` 1 and 5) the
   rows are the brightest thing, each a continuous pale line with the rainbow running along it, and the body glows faintly inside. -> rows: a pale
   white-blue scatter (0.55) under the rainbow; inside 0.05 (`deep_sea_comb_light.hlsl`). The shape is right (the lobed egg, seen side on).
2. **The anglerfish is grey, not brown, and a little bright**: red over green 1.10 against the film's 1.33; a fifth to two fifths too bright. Its tail
   reads as a pale sail lit white at the top, and the dorsal fan's dither is a dark screen (a still has one sample: `aq_scene.py` sets 1 spatial,
   1 temporal). -> the map's colour times (0.84, 0.70, 0.73), as measured; fans darker (0.45 -> 0.65) and never glossier than 0.55; the web's
   clearness 0.85 -> 0.45 (`deep_sea_angler_skin.hlsl`).
3. The lanternfish are silver cut-outs in a neat diagonal row (the hero pose's places) and the water is 2.5 times brighter on the inner side than the
   outer (unchanged). The specks are fewer and smaller than the film's. Left for later rounds.
Same league? **Not yet**: the water and the anglerfish's form now stand up beside the film; the comb jellies are a flat graphic and the fish's skin
reads as smooth rubber more than wet velvet.

## Light and tone (look_contrast --check; HDR headroom)

The shared post as it stands (aq_level.post: exposure -0.75, bloom threshold 1, local exposure 1.5); no Film* value of this view's own.
The check is 1st to 99th percentile >= 3.5 stops, local contrast >= 0.45, darkest 1 % < 0.06.

| still | 1-99 (stops) | local | darkest 1 % | middle sRGB (film 21, 30, 47) | HDR headroom |
|---|---|---|---|---|---|
| e1 empty (no hook, the curve's png) | 12.89 | 1.29 | 0.0000 | (2, 1, 0) | not measured |
| e2 empty (sweep, bias 0) | 10.54 | 0.80 | 0.0000 | (2, 4, 6) | 0.16 |
| e3 hero (sweep, bias 0) | 15.21 | 1.21 | 0.0000 | (21, 32, 43) | 1.75 (peak 2.90, the pearl) |
| e4 hero (sweep, bias 0) | 13.75 | 1.28 | 0.0000 | (21, 31, 42) | 1.55 (peak 2.74, the pearl) |

All three pass the check, but e1 and e2 only because they are nearly black. e3 passes as a picture: black water at the edges, the lamps' haze in
the middle, the pearl as the one highlight. The deep sea has no headroom figure to meet (the README asks it of scenes with sky or sun); the pearl's
1.75 is what the HDR route would show of it.

## Motion in the engine

What a viewer could see as choppy, piece by piece, before any clip from the engine:
- **The world's tick**: 1/60 s; a step costs 3.74 ms in the middle and 13.87 ms at worst (the cost test below), so the world never misses a tick on its own.
- **The record between the world and the engine**: the plug-in (`SMSchool.cpp`) blends two records, the phases by the short way round (`Turns`), the
  rest straight. The anglerfish's extras that wrap are sent wrap-safe (the rowing plane as cos/sin), the others are bounded at 1/127: so no number
  jumps the long way round between two records.
- **The tape** (`deep_sea_engine.py tape 1 160 14`, 900 frames at 60 a second, 34 animals; `choppy.py` in scratch: each kind's step a frame in
  place and in turn, and a "pop" where a step is over four times its neighbours'):
  anglerfish 0.046 cm a frame in the middle, worst 0.078, turn 0.54 deg (worst 1.16), no pops; comb jellies 0.018 cm (worst 0.035), turn 0.22 deg
  (worst 1.6), no pops in place; lanternfish 0.055 cm (worst 0.45: a dart), turn 0.85 deg (worst 15 deg in one frame: a lanternfish's startle
  turn, which the film's lanternfish make as fast). The "pops" counted in the extras (up to 16 % in the anglerfish's jaw number) are all one step of
  1/127 after frames of none: the quantisation, 0.8 % of the number's range, below what a fin shows.
- **A fin's own rate**: the anglerfish's side fans beat about 0.85 a second (number 0's 0.0141 turn a frame), the lanternfish's tail about 3.6 a
  second; at 60 frames a second both are 17 frames or more a beat, nothing near the rate at which a beat would strobe.
- So nothing in the world or the record would read as choppy here. The engine's own in-between (the record arriving late or twice) is the one
  thing left, and only a clip from the engine shows it: **not yet seen** (the clip job is not run, see Jobs).

## The cost

`pytest aquarium/service/tests/test_scenes.py -k "deep and cost"`: passed. "COST deep-sea: 41 animals, middle 3.74 ms, 95 in 100 under 5.22,
worst 13.87; 6452 bytes" (limit scene.ms 6.0, not loosened). GPU time per window on the P4000: not measured (the clip job with `--cost` is not run).

## Where this stage stopped (25 Dec, 13:06)

The build session stopped answering when the runner stopped home-reef's `bring` at 11:35 (twice its minutes); the runner has been waiting on the
session's `pass` since, and no job of any scene has run. By the rules this stage does not start, stop or restart the session. So the stage ends with
5 of its 14 jobs used and three rounds recorded; round 4 (job 6), the right TV, the motion clip, the GPU time, the chooser still and the card are not done.

## What is still wrong

Seen in the last still the engine made (e3, before round 3's corrections), worst first:
1. **The anglerfish is pale grey plaster**, not the film's dark brown velvet: 4 to 6 times too bright and grey. Both causes are corrected in files
   (`VOLUME` in place of a gain on the lamps; `DSW.beyond`), not yet seen in the engine.
2. **The lanternfish are bright white cut-outs**: overlit by the same lamps; to be judged again at the corrected light.
3. **The comb jellies are flat blue rings**, like lenses, not glassy bodies with rows of comb plates.
4. A blue glow outside the lip in the outer top corner (perhaps bloom from the key lamp's haze).
5. The water is 2.5 times brighter on the inner side of the window than the outer; the film's water is even.
6. The right TV has not been drawn in the engine at all; the clip, `live`, the GPU time and the motion in the engine are not seen.
Same league as the reef, the jellies, the open ocean and the big tank? **No, not yet**: the water's colour and level are now the film's, but the
animals, the reason to look, are not yet real materials.

## Next

1. If job 25-114300-deep-sea is still waiting, wait for it (it rebuilds every material and draws the hero). Otherwise queue it again with "How to
   run" (NAME deep_sea_e4_hero_s, STEPS materials,level,still, LEVELCALL `level('south-screen', 'hero')`). Judge round 4: the anglerfish's flank
   in the EXR near the film's 0.052 to 0.069 and brown (red over blue above 1); the lanternfish dark with lit photophores; the comb jellies.
2. Then items 2 and 3 of "Next: in the engine" in `aquarium/handover/deep-sea.md`: the right TV empty, the motion clip (its film and clip pass a
   dry run, 25 Dec 12:30).
3. Only when the view stands beside the live four: the chooser still and the card.
