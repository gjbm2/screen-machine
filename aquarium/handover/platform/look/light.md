# Light and tone: light from above, dark undersides (25 Dec, 02:05 to 03:15)

The owner, 25 Dec, 01:45: "if there is local contrast or hdr opportunity to improve realism across the board we should probably pursue that".
This part: the study's remedies 1-4, 7 and 8 (aquarium/handover/big-tank-rendering.md, section 2) as shared parts: light from above in pools, fill that is
top-heavy and weak, dark undersides, wet bounce, contact shadows. Target and baseline: `baseline.md` beside this note.
**Nothing here is in the working tree.** The changes are proposed as diffs (section 4), for each part's owner to take in.

## 1. How it was tried

- Every still came through the shared queue, from the build session on the P4000, **after the boat's import** (its new plug-in, `sun_light`, `water_volume`
  and `surface`, jobs `25-020058-reef`, `25-020856-reef`), and each before-and-after set lies in **one job**, so no pair crosses it (HDR constraint 5).
  Exposure: the post volume's manual bias 0 in every still (not the service's `AutoExposureBias`; HDR constraint 3).
- The light was changed **in memory only**, after the scene's own `level` step and before its `still`, by `light_try.py` (in the scratchpad,
  `look-real/light/`; a copy the editor reads at `C:\Users\Greg\sm-aquarium\scratch-look-light\light_try.py`). Nothing was saved: the reef's values were put back
  in the same job (`look_light_back()`), and the other scenes' levels were built again by their own `--rest`.
- Same frame each time: the reef at `--t 40` (its "before" is within 0.03 stops of the baseline's still made an hour earlier), the open ocean's pose `b`,
  the cichlid's pose `b`. Settings as baseline.md: 2560x1440, quality laptop, half the lines for reef and cichlid, all for the open ocean with its FXAA and sharpen.
- Measured with `aquarium/tools/look_contrast.py` on the whole window and on bands, plus percentiles of regions and medians of patches placed by hand on the
  same pixels in every still (`look-real/light/measure.py`; patches within about a third of a stop).

## 2. What each lever does, measured

### The reef (one window, the level's camera; job `25-020941-reef`)

| still | what changed | whole 1-99 | local | darkest 1% | median | water band (top half) 1-99 / local / darkest 1% | shaded coral (reef band p5) | water mid / high | sand |
|---|---|---|---|---|---|---|---|---|---|
| reef_0 | nothing (sky 0.65, lower half the map's own, bounce 1) | 6.50 | 0.87 | 0.0083 | 0.245 | 1.56 / 0.21 / 0.165 | 0.0108 | 0.324 / 0.337 | 0.443 |
| reef_1 | lower half sand at 3% | 6.59 | 0.88 | 0.0078 | 0.240 | 1.60 / 0.21 / 0.161 | 0.0103 | 0.319 / 0.332 | 0.443 |
| reef_2 | + sky 0.30 | 7.12 | 0.96 | 0.0052 | 0.202 | 1.85 / 0.25 / 0.129 | 0.0072 | 0.278 / 0.293 | 0.374 |
| **reef_3** | **+ sun bounce 0.5, contact shadows 0.03** | **7.46** | **1.02** | **0.0041** | **0.185** | **1.99 / 0.27 / 0.115** | **0.0056** | **0.260 / 0.274** | **0.364** |
| reef_4 | as 3 with sky 0.15 | 7.83 | 1.08 | 0.0032 | 0.170 | 2.14 / 0.29 / 0.102 | 0.0045 | 0.244 / 0.256 | 0.331 |

- **The lower half alone does nearly nothing** (0.09 stops): the reef's map `T_Sky` is already top-heavy (top 1.36 green, sides 0.32, low 0.08: `unreal_run.make_sky`).
- **The fill's level is the lever.** At 0.30 the shaded coral falls by half a stop, the water by a fifth of a stop, and the sand by a quarter.
  Halving the sun's bounce (wet sand gives back about half what the dry albedo says) takes the coral down another third of a stop and the water a little,
  because Lumen's bounce off the white sand also lights the water.
- By eye, beside reef_0: the coral is modelled, with dark crevices and the brain coral's grooves in shade. The sand shadows under the coral are deeper, and the water is a slightly
  deeper blue. Nothing is crushed: the darkest coral still shows its colour. reef_4 is a little darker everywhere and no more real than reef_3.
- **What it does not do:** the water band stays flat (2.0 stops, local 0.27, against 3.5 and 0.45) and the water stays at 0.26 linear, twice the 0.12 target.
  Most of the water's light is the sun's own scattering in the volume (`volumetric_scattering_intensity` 3.4) and the water material, not the fill. That is
  exposure and the water's own light: the tone part's and the water's, not this one.
- The whole window was already over the target, and is now at 7.5 stops: wider than any real tank photograph here (5.2). That number is the coral
  against the bright surface, which is a sunlit reef, not a tank. Whether it is harsh is by eye: it does not look harsh.
- reef_0 has a coarse, faceted coral at the top right of the coral crop that the others do not: mesh streaming in that render, not light.

### The open ocean (left window, devtest-l, pose `b`; job `25-020744-open-ocean`)

| still | what changed | whole 1-99 | local | darkest 1% | water band (top half) 1-99 / local | school p5 / median | water beside the school | school core | low school / low water |
|---|---|---|---|---|---|---|---|---|---|
| ocean_l_0 | nothing (ambient 0.65, lower half the map's own) | 5.00 | 0.47 | 0.0242 | 2.59 / 0.42 | 0.0279 / 0.121 | 0.256 | 0.113 | 0.043 / 0.109 |
| ocean_l_1 | lower half black | 5.00 | 0.47 | 0.0242 | 2.59 / 0.42 | 0.0279 / 0.121 | 0.256 | 0.112 | 0.042 / 0.109 |
| ocean_l_2 | + ambient 0.30 | 5.06 | 0.48 | 0.0231 | 2.62 / 0.42 | 0.0261 / 0.118 | 0.249 | 0.111 | 0.041 / 0.104 |
| ocean_l_3 | + contact shadows 0.03 | 5.06 | 0.48 | 0.0231 | 2.62 / 0.42 | 0.0261 / 0.118 | 0.249 | 0.111 | 0.041 / 0.104 |
| ocean_l_4 | as 3 with ambient 0.15 | 5.07 | 0.48 | 0.0230 | 2.62 / 0.42 | 0.0259 / 0.116 | 0.248 | 0.110 | 0.040 / 0.102 |

- **None of this part's levers reaches the open ocean's picture**: under 0.1 stops anywhere, and by eye the stills are the same.
- Why: the sardines are an **unlit** material (`aq_open_ocean.py`, `MSM_UNLIT`): their light is worked out in their own shader
  (`open_ocean_fish_water.hlsl`, `FISH_ROOM`: the veil, `ow.room`, the window from above, less `OF_DARK` of what the school keeps off itself, `OF_SHARE`).
  The sky light lights only the sharks and the whaler, and the water's light is the volume's and the sun's scattering. **The school's separation from the
  water is in the scene's own numbers** (`OF_DARK`, `OF_SHARE`, the window band): for the open ocean's session; nothing was tried there.
- (These patches are the left window's; the baseline's "school core 0.93 of the water" was placed differently: here the core is 0.44 of the water to its left,
  which is the bright shaft side. Both are hand-placed.)

### The cichlid tank (the tank shell with the cichlid's level; left window, devtest-l, pose `b`; jobs `25-020744-cichlid`, `25-030521-cichlid`)

The shell has **no light from all round at all**: four rect lamps over each tank, and Lumen's bounce. `fill` here is a sky light added for the trial (the reef's `T_Sky`, lower half black unless said).

| still | what changed | whole 1-99 | local | darkest 1% | median | water band 1-99 / local | shaded rock p5 / rocks median | back water | rock tops a / b | sand |
|---|---|---|---|---|---|---|---|---|---|---|
| cichlid_l_0 | nothing | 11.15 | 2.04 | 0.0003 | 0.010 | 4.26 / 0.41 | 0.0006 / 0.0121 | 0.0055 | 0.340 / 0.292 | 0.639 |
| cichlid_l_1 | fill 0.02 | 11.05 | 2.03 | 0.0003 | 0.010 | 4.30 / 0.41 | 0.0006 / 0.0123 | 0.0056 | 0.343 / 0.294 | 0.642 |
| cichlid_l_2 | fill 0.06 | 11.06 | 2.01 | 0.0003 | 0.011 | 4.37 / 0.41 | 0.0006 / 0.0128 | 0.0058 | 0.348 / 0.300 | 0.647 |
| cichlid_l_3 | fill 0.02, contact shadows 0.03 | 11.05 | 2.03 | 0.0003 | 0.010 | 4.26 / 0.41 | 0.0006 / 0.0122 | 0.0056 | 0.343 / 0.290 | 0.642 |
| cichlid_l_4 | as 3, lamps' barn doors 55 degrees (88 before) | 11.05 | 2.03 | 0.0003 | 0.010 | 4.26 / 0.41 | 0.0006 / 0.0122 | 0.0056 | 0.343 / 0.291 | 0.642 |
| **cichlid_l_5** | **fill 0.25** | **10.92** | **1.94** | **0.0003** | **0.013** | **4.74 / 0.43** | **0.0009 / 0.0152** | **0.0066** | **0.372 / 0.325** | **0.669** |
| cichlid_l_6 | fill 0.6 | 10.29 | 1.86 | 0.0006 | 0.016 | 5.14 / 0.44 | 0.0014 / 0.0225 | 0.0081 | 0.412 / 0.371 | 0.698 |
| cichlid_l_7 | fill 0.25, lower half sand at 3% | 10.92 | 1.93 | 0.0003 | 0.013 | 4.76 / 0.43 | 0.0009 / 0.0154 | 0.0067 | 0.372 / 0.325 | 0.669 |

- 0.0003 linear is sRGB code 1: **the darkest 1% sits on the floor of an 8-bit still** in every one of these, so "darkest 1%" cannot show a gain here; the 5th percentile of the rocks does.
- **Fill is a weak lever in this tank.** 0.02 to 0.06 changes nothing measurable. 0.25 lifts the shaded rock half a stop and takes 0.2 stops off the range, with the lit tops
  up 0.13 stops. At 0.6 the shade comes up 1.2 stops, but the tops come up 0.3 and by eye the heap is evenly lit, like a set under studio light. The navy void behind is the same in all of them.
- **The cichlid's fault is the water's own light, not the light on the rocks**: the back water rises only from 0.0055 to 0.0081 even at 0.6. Its veil is set at
  (0.005, 0.009, 0.018) in the shell record (`Veil`): that, with exposure, is where its harshness is (the water's and the tone parts, not this one).
- **Barn doors do nothing on these lamps**: they are strips 2.9 cm deep with 1 cm doors, so the doors cut almost no light. Pools of light in a tank shell need
  narrow lamps (spot lights, or a light function that makes pools), not barn doors. Not tried.
- Contact shadows (0.03 of the screen): nothing measurable here or in the open ocean; on the reef they went in together with the bounce. Left out of the proposals.

## 3. Not measured

- Kelp, penguins, deep sea, goldfish, planted, home reef, terrarium: no stills. The proposed defaults reach kelp and deep sea (they take `ambient` from the defaults;
  open ocean sets its own 0.65 and is left alone); **take them only after a still of each**.
- The big tank: no stills by this part (its lead's level). Its proposal follows the reef's measured result.
- The open ocean's right window, the cichlid's right window, the reef's second window.
- Anything live: no HEVC, no banding, no frame-rate cost of the added sky light in the tank shell (one movable sky light, no real-time capture; not measured).
- The HDR grade: nothing here touches a `Film*` setting, blue correction, gamut, the render target or exposure, so constraints 1, 3 and 4 are not reached.
  The changes are light in scene-linear colour, before the tonemapper, so they carry into the HDR output as they are (constraint 2).

## 4. The proposed changes, file by file

The whole set as one patch: `light.patch` beside this note (it applies to the working tree of 25 Dec, 03:10; `aq_tank_shell.py` had others' uncommitted edits then, and the patch is against them).

| file | owner | change | measured |
|---|---|---|---|
| `aquarium/unreal/Python/aq_level.py` | reef | `FILL` 0.30 (was 0.65), `FILL_BELOW` sand at about 3%, `SUN_BOUNCE` 0.5 on the sun; `below(sc, colour)`, shared | reef_3: shaded coral 0.0108 -> 0.0056, water 0.324 -> 0.260, water band 1.56 -> 1.99 stops, local 0.21 -> 0.27 |
| `aquarium/scene/day.yaml` | reef | `built: sky.intensity` 0.30, the same as `FILL` (the service sends the hour's factor times this; left at 0.65 it would undo the level live) | with the above |
| `aquarium/unreal/Python/aq_open_water.py` | scenes | defaults `ambient` 0.30, `below` black, `bounce` 0.5; the sun takes `bounce`, the sky light `below` | open ocean: no change (its fish are unlit; its own 0.65 stays). Kelp, deep sea: not measured |
| `aquarium/unreal/Python/aq_tank_shell.py` | scenes | `FILL_LIGHT` 0.25 and `fill(rec, st)`: one sky light a level, lower half black; the shell's own `level()` calls it; a record may give `fill_light` | cichlid_l_5 |
| `aquarium/unreal/Python/aq_scene.py` | scenes | `Scene.shells()` calls `aq_tank_shell.fill()` once | with the above |
| `aquarium/unreal/Python/aq_bigtank.py` | big tank | `BOUNCE` 0.5 (was 1.0); the sky light's lower half by `aq_level.below` | not measured (needs aq_level's `below` first) |

Order: aq_level and day.yaml together, at one restart (the reef's level and its `built` must agree). Then open water, the shell, and the big tank, each with its own scene's still before and after.

## 5. What the numbers say for the platform

- **Of this part's levers, only the fill's level and the bounce off the sand move a picture**, and only where things are lit by the engine's lights (the reef's coral and sand, a tank's rocks).
  The lower half of a top-heavy map, contact shadows and barn doors moved nothing measurable.
- **The flat water is not a fill problem** in any of the three: the reef's water band gains 0.4 stops and stays at 2 stops; the open ocean's is unchanged; the cichlid's water is dark
  for its own reasons. The water's light is the volume, the sun's scattering and the veil: for the exposure, tone and water parts.
- **The open ocean's school is lit in its own shader**, so the platform's fill cannot darken it. Its separation from the water is in `OF_DARK` and `OF_SHARE`.

Trial files (scratchpad, not kept): `look-real/light/light_try.py`, `add_jobs.py`, `measure.py`; stills `C:\Users\Greg\sm-aquarium\renders\unreal\look_light_*\0000.png`.
