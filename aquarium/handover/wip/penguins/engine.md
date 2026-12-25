# Penguins, Run 5, stage "engine": the first pictures from Unreal

25 Dec 2026, from 09:30. The view's only builder. Read first: `together.md` (the Unreal files, checked offline) and `aquarium/handover/penguins.md`, "Next: in the engine".
Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/penguins-5/`. At most 14 jobs, and one clip job.

## Where it stood at 09:30

No job of this view had ever run in Unreal; no `renders/unreal/penguins_*`. The spec (`<workspace>/assets/penguins/penguins.json`) was written 07:56, after the last change to the bird, its skin and the scene file.

Pre-flight: the together stage's dry run with every Custom node through dxc (`penguins-5/job7.txt`, started after the last edit of `aq_penguins.py`,
`penguins_room.hlsl` and `penguins_skin.hlsl` at 08:51:16) is clean: 93 Custom nodes, 0 wrong, 38 not checked (the shared water's `ow clock`, `ow Sun`, `ow Sky`).
No shared Unreal module (`aq_open_water`, `aq_bubbles`, `aq_scene`, `aq_level`) changed after it, so it was not run again.

## Jobs

| # | id | asked | what | result |
|---|---|---|---|---|
| 1 | 25-094655-penguins | 09:47 | bring | ok, 53 s, no wait: 25 meshes, 24 maps |
| 2 | 25-094907-penguins | 09:49 | materials (bird and its four skins, set, leaf, room, the shared water's and bubbles') | FAILED in 47 s: every material built, but DID NOT COMPILE M_Penguins_WaterVolume (the volume's very first creation, the false alarm WORKING_ON_PC22.md names) |
| 3 | 25-095050-penguins | 09:51 | materials(['water']) again; level and still, left TV, no animals | ok, waited 3 min, ran about 1: the volume compiled. `penguins_r1_empty_south` |
| 4 | 25-101356-penguins | 10:14 | materials(['room']); level and still, left TV | ok, no wait, under 1 min (the still 6 s). `penguins_r2_empty_south` |
| 5 | 25-102053-penguins | 10:21 | materials room, set; the left TV with the pose `strip` (one bird at six moments of a stroke) | ok, about 1 min. `penguins_r3_strip_south` |
| 6 | 25-102340-penguins | 10:24 | the right TV, no animals; the same as a scene-linear EXR | ok, about 1 min. `penguins_r3_empty_north`, `penguins_r3_exr_north` (`still(..., exr=True)`, new in `aq_penguins.py`) |
| 7 | 25-102551-penguins | 10:26 | the left TV with the pose `hero` | ok, about 1 min. `penguins_r3_hero_south` |
| 8 | 25-103801-penguins | 10:38 | the right TV with the moment of 245 s (5 birds), 90 frames with the engine's profile (`--cost`) | ok, about 1 min. `penguins_r3_cost_north/cost.csv` |
| 9 | 25-105834-penguins | 10:59 | every material (the room's round-4 edit; the water with the new sun); the left TV with the moment of 476 s | ok, waited 1 min; materials 47 s. `penguins_r4_moment_south` |
| 10 | 25-110052-penguins | 11:01 | the right TV with the same moment; the same as an EXR | ok, about 1 min. `penguins_r4_moment_north`, `penguins_r4_exr_north` |
| 11 | 25-115054-penguins | 11:50 | bring again (the pool's own daylight map, `T_Penguins_Ambient`: the reef's blue stood in until now) and every material | **never ran; dropped by me at 13:32.** The queue stood still from 11:35 (a home-reef bring stopped at 10 min; `logs/aquarium_jobs.log` has nothing after it but the session making way and taking the processor back at 12:36) with nine jobs of six scenes waiting |

Before job 11: `penguins_spec` makes the pool's daylight from all round with the shared `open_water.ambient` (25 maps now); a dry run of bring, materials,
the right TV's level, both stills and leave with every Custom node through dxc: clean, 93 nodes, 0 wrong, 38 not checked (the shared `ow clock`, `ow Sun`, `ow Sky`; `penguins-5/dry_r5.txt`).

## Rounds of looking

Every round: our still(s) above the film's frames and stills of live scenes, by `aquarium/tools/penguins_rounds.py` (sheets in scratch), the figures of
`look_contrast` on the whole picture and on the largest square inside the glass; and beside the owner's picture of London's window
(`OneDrive/Private/penguins-london-zoo-window.png`: never on a card or in the repo).

What the film's empty window measures under water alone (frame 07, the lowest 58 %): 3.45 stops, local 0.29, darkest 1 % 0.071, middle 30,211,152. Frame 08 (a bird close): 8.64 / 1.36 / 0.0022.
**So an empty pool's water is itself flat; the contrast inside the glass comes from the birds**, and the platform's check is met by the whole picture (the dark wall).

**Round 1** (`penguins_r1_empty_south`, flat glass, no animals; sheet `r1-sheet.jpg`, crops `r1-crop-*.jpg`, `r1-wall-bright.jpg`).
Figures: whole 12.81 stops, local 1.25, darkest 1 % 0.0001, passes; inside the glass 2.94 / 0.35 / 0.073 (the film's empty water: 3.45 / 0.29 / 0.071).
At once it reads as a round window onto a sunlit pool: the floor's net of light is as good as the film's, the water is turquoise, the stack and the boulder stand on the floor,
the far wall of the pool is a soft band. Flat glass is narrower than the dome but does not lose the left window's stack. Beside the owner's picture and the film, the three worst:
1. **The wall is black** (2 of 255; the picture's rock is warm brown, 40,22,16 at the top to 78,61,58 low down). The room's lamp (0.8 in the processor's picture) is crushed in the engine's toe at the shared exposure.
2. **The rim is a dark grey ring with a rust-coloured lip, like a ship's porthole** (35 to 40 of 255). In the picture the whole rim glows pale aqua (115,170,160), nearly as bright as the
   water, a little more toward the glass: the thick acrylic's edge carries the pool's light. Ours lit it only near the glass (the vertex glow) and by the dim lamp: the wrong model.
   The ochre band on its upper outer edge is in the picture too (103,58,23): it stays.
3. **The water is a third darker than the film** (middle 0,140,127 against 30,211,152; the picture 111,228,228): a sunlit white pool under the shared exposure of the open sea.
Also seen: a hard ruled edge across the bottom of the glass, where the floor's flat first 1.2 m ends and the trough begins (the shelf's lip hides the slope's start from the standing eye);
the surface along the top is a dim teal ceiling (at a level view it is all mirror, as the open-water note says: no window of sun can show through flat glass).
Same league as the live scenes? Not yet: the water and floor are, the wall and rim are not.
Changed for round 2: `penguins_room.hlsl` gives the rim the pool's light all over (`Room.w`, `RIM_GLOW` 2.0, 0.62 of it at the wall's face to all of it at the glass);
`ROOM` 0.8 to 2.0; the water block's own `exposure` -0.25 (half a stop over the shared -0.75; its `why` says so) and a trace of red in the haze (0.008).

**Round 2** (`penguins_r2_empty_south`; `r2-crop-tl.jpg`, beside `photo-crop-top.jpg`, the owner's picture). Measured by rings round the opening (`penguins-5/meas.py`; sRGB medians):
| | wall | rim | water, middle | floor |
|---|---|---|---|---|
| round 1 | 2,1,0 | 44,49,43 | 0,143,129 | 0,140,126 |
| round 2 | 15,5,3 | 156,193,185 | 0,170,156 | 0,167,152 |
| the owner's picture | 40,22,16 (top) to 78,61,58 (low) | 115,170,160 | 111,228,228 | 200,237,231 |
| the film, frame 07 | | | 30,211,152 | |
The water is brighter and holds its turquoise. The three worst:
1. **The rim overshot**: a whitewashed, pitted concrete ring, paler and whiter than the picture's muted aqua, and its ochre went olive (the pool's aqua light on ochre paint). In the picture the ochre is on the lip that faces the room, warm.
2. **The wall is still too dark and reads as dark wooden planks**: at this light only the colour map's vertical streaks show, not the rock's relief; the picture's is sculpted reddish rock with cracks and a ledge.
3. **The rocks in the pool are pale teal lumps**: their map is 0.30, 0.25, 0.18 linear, two to three times the platform's wet rock (0.06 to 0.12).
Changed for round 3: `RIM_GLOW` 1.3; the lip that faces the room takes a quarter of the pool's light (by its normal), the rim a 0.4 share of the room's lamp, and the rim's map
softened (a coarser mip blended in: the picture's rim is smooth painted render); `ROOM` 4.5; the rocks' tone 0.4 (`STONE`).

**Round 3** (`penguins_r3_strip_south`, `penguins_r3_empty_north`; sheet `r3-sheet.jpg` beside the film's frames 07 and 11 and the live ocean and big tank; `r3-crop-tl.jpg`, `r3-birds.jpg`).
| | wall | rim | water, middle | floor |
|---|---|---|---|---|
| round 3, left | 33,17,10 | 131,166,155 | 0,165,152 | 0,160,146 |
| the owner's picture | 40,22,16 to 78,61,58 | 115,170,160 | 111,228,228 | 200,237,231 |
Figures, whole / inside the glass: left with the strip 8.37 st, local 1.03, p1 0.0022 / 3.89, 0.60, 0.044 (passes, the birds give it); right, empty 8.37, 0.99, 0.0022 / 2.27, 0.28, 0.115 (the film's empty water 3.45, 0.29, 0.071).
Now it reads as the owner's picture does: a round window in warm brown rock, a pale aqua rim with an ochre lip at the top, a turquoise pool over a pale floor with its net of light.
The right TV is its own window (the grille and the inlet low down, a broad stack, the boulder): it does not repeat the left.
The strip (one bird at six moments a fifteenth of a second apart, 2 m behind the glass, its own pose, wings, legs and coat): **the one soft skin holds over the stroke in the engine**:
no tear, gap or spike at a shoulder or a hip, the wing goes from laid back along the flank to raised over the back, the feet trail. The three worst:
1. **The birds read flat and matte, grey, like plastic cutouts**, beside the film's frame 11 (near-black back with a sheen, bright white band, pink face). At 2 m the water takes much of the contrast (the film's birds at that distance are grey too), so the hero at 1 m decides it.
2. **The rim still reads a little like brushed steel**: a smooth grey gradient from the glass outward; the picture's is an even muted aqua render. Its red is too high (R/G 0.79 against 0.68).
3. **The wall's cracks are drawn as hard black lines**, and its vertical streaks still read a little like boards.
Also: the ruled lip of the floor's first 1.2 m across the bottom of both windows (the set's shape, from this eye a horizon; kept: the film's pool floors show such lines).

The hero (`penguins_r3_hero_south`, `r3-hero.jpg`): a bird 1.2 m behind the glass, rolled a little toward the glass. It reads as a Humboldt: the white band from the eye round the cheek,
the black breast band, the white belly with its dots, the dark back, a flipper laid back, the feet trailing, and its soft shadow on the floor. No seam at shoulder or hip.
Its coat of air (0.5 in this pose: a bird that has just dived) is the shared `bubbles_coat.hlsl`'s beads: at this size a salt-and-pepper speckle over the back, where the film's
frame 05 has a frosted silver sheen; in motion the upscaler blends it (the keeper judged the bubbles good moving). Left as it is.

**Before round 4** (offline): HDR on the right TV's EXR of round 3 (`look_tone_sweep sweep ... --bias 0 --hdr`): SDR 8.37 stops, local 0.99, p1 0.0022, middle 32,156,144 (the PNG's to the digit);
**headroom 0.85x SDR white, peak 0.92**, against the 2.5 to 3 a sunlit view keeps. The sun patches on the floor were not bright, and the floor darker than the film's.

**Round 4** (`penguins_r4_moment_south`: the world's own birds at 476 s, seed 2, by `penguins_engine moment`; sheet `r4-sheet.jpg` beside the film's frames 07 and 02 and the live ocean and reef; crops `r4-bird.jpg`, `r4-surface.jpg`).
Changed before it: the rim's share of the room lamp 0.4 to 0.25 (its red was high), the wall's map softened 0.3 toward a coarser mip (the inked cracks);
in the water block: sun 2.3 to 5.0, shafts 0.6 to 0.28 (their light scales with the sun's, so the beams stay), caustics 0.8 to 1.0.
| | wall | rim | water, middle | floor | surface band |
|---|---|---|---|---|---|
| round 4, left | 33,17,10 | 106,152,142 | 11,172,158 | 36,179,166 | 59,189,175 |
| the owner's picture | 40,22,16 to 78,61,58 | 115,170,160 | 111,228,228 | 200,237,231 | |
| the film | | | 30,211,152 | | |
Figures, whole / inside the glass: 8.26 st, local 0.93, p1 0.0025 (passes) / 3.48, 0.42, 0.075 (the film's empty water 3.45, 0.29, 0.071).
**Seen:** a bird from the world, diving nose down past the boulder, one flipper up over its back and the other swept back as a thin blade, its feet spread: a Humboldt, by its bands and face.
The ceiling is now a rippling mirror (at a level view the surface shows the pool, not the sky), the floor's net of light is brighter and whiter, the rocks are dark wet stone.
Same league as the live scenes? The pool, its light and the window now are, beside the ocean and the reef: real light on a real floor, depth in the haze, a dark wall round a bright hole.
The birds are near it in shape and marking; they are lighter and less contrasty than the film's (the water's haze over 2 m; the film's are nearer). The three worst:
1. **The rim still reads a little like a turned metal ring** (an even gradient of light round it); the picture's is flat render, aqua. Its colour is now the picture's.
2. **The wall is a flat painted rock**: at the TV's size its relief barely shows; the picture's rock is sculpted, with a ledge in shadow. The owner's word on the cichlid was "felt".
3. **The water inside the glass is still a little darker and bluer than the film** (11,172,158 against 30,211,152); the keeper asked for bluer than the film, so this is near what is wanted.

The right TV of round 4 (`penguins_r4_moment_north`; crops `r4n-birds.jpg`, `r4n-wall.jpg`): two birds within a metre and a half of the glass, one diving past the other.
Close, they hold up: the white band from the eye round the cheek, the black breast band, the flipper as a thin flat blade, the wet sheen down the flank, the feet's webs, the
zoo's coloured band on a flipper. **Their backs are mid-grey (about 70 of 255) where the film's frame 11 is near-black**: the coat's dark is lifted by the water's light from
below and by the shared coat of air. The wall crop is a flat painted panel: the worst left. This still is the chooser's (`<workspace>/review/penguins-v1/chooser.jpg`).
HDR on its EXR (`look_tone_sweep ... --hdr`): SDR 8.05 st, local 1.02, p1 0.0026, middle 41,149,139; **headroom 1.72x SDR white, peak 2.43x (492 nits)**: better than
round 3's 0.85, short of the 2.5 to 3 of a sunlit view.
Changed for round 5: the wall's relief drawn out (its normal map's slope doubled, on the wall only) and the room's lamp raking from higher up (`penguins_room.hlsl`),
`ROOM` 4.5 to 5.5; sun 5.0 to 7.5 and shafts 0.28 to 0.19 (their light scales with the sun) for the headroom.

**Round 5: made, never drawn, and put back.** For the wall (the worst left) and the headroom I changed, and dry-ran clean (`dry_r5.txt`):
`penguins_room.hlsl` line 11 `float3 m = normalize(n * nm.z + (Room.z > 0.5 ? 1.0 : 2.0) * (t * nm.x + b * nm.y));` (the wall's relief drawn out, not the rim's),
line 20-21 `over = saturate(dot(m, float3(-0.35, 0.18, 0.92)))`, `lamp = Room.x * (0.12 + 1.6 * over) * ...` (a lamp from higher up, grazing); `ROOM` 5.5;
the water's sun 7.5 and shafts 0.19. Job 11 never ran (above), and nothing that has not been looked at stays in the files: all of these are back at round 4's values,
so the files are what `/Game/Aquarium/Penguins/` holds and what was judged. **Kept:** the pool's own daylight map in `penguins_spec.py` (`open_water.ambient`, the shared
way; `<workspace>/assets/penguins/ambient.hdr` and the spec's `T_Penguins_Ambient` exist), not yet brought into Unreal: until a bring, the level says the reef's blue stands in.


## Run 6 (25 Dec, from 20:12, after the PC was rebooted)

Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/penguins-6/` (run 5's scratch went with the reboot; the renders and the workspace are kept).
The queue took jobs again from 20:17 (nothing had run from 11:35).

**A fault of this view's own, found before any job: every normal map was read raw.** The maps are imported as BC5 (`aq_import`: `TC_NORMALMAP`, green flipped for
glTF's maps). A Custom node's `N.Sample(...)` of a BC5 map gives x and y in 0..1 and z = 0; only the TextureSample node (or `UnpackNormalMap`, as the big tank's
shaders call it) unpacks it. `penguins_room.hlsl`, `penguins_set.hlsl` and `penguins_skin.hlsl` used the raw sample:
- the wall: a flat texel gave a normal lying in the wall, pointing right and down, so the lamp's `over` was 0 everywhere and the lamp a flat 0.18 of itself.
  Measured on the wall's own maps (`penguins-6/lampmean.py`): **0.180, spread 0.008: the relief added nothing**. Unpacked: 0.90, spread 0.17 (about ±20 %).
  That is why the wall read as a flat painted panel at any `ROOM`, and why `ROOM` had to go from the processor's 0.8 to 4.5 (4.98 times; 4.5 / 0.8 = 5.6).
- the rim: the same skew raked by the glass's light gave the even gradient round it, the "turned metal ring" of rounds 3 and 4. Its frame was also wrong
  (world right, not round the rim): now u round it, v in toward the glass, from `LP` about the opening's middle.
- the floor, rocks, grille: their normals lay in the surface (tangent space (0.7, 0.7, 0)), so the sun met the floor at a glancing angle: a dim floor, and the
  short HDR headroom of rounds 3 and 4.
- the bird: every normal tilted about 26 degrees the same way round its body.
Fixed in all three: `UnpackNormalMap(...)` and y turned back (`* float3(1, -1, 1)`): `penguins_window.tilt` and `penguins_bird_skin._tilt` write y down the rows,
Unreal's own way, and the import flips green for glTF's maps. `ROOM` 4.5 to 1.1 (0.9 keeps round 4's wall; a little more toward the owner's picture).
dxc and the dry run (`unreal_dry` with `--compile`): clean, 93 nodes, 0 wrong, 38 not checked (the shared water's, as before). Round 5's own plan (the wall's
slope doubled, a lamp from higher, `ROOM` 5.5) was a work-round for this fault and is not applied.

**The rim's map, the model changed:** `penguins_window.rim()` drew weathered concrete (mottling 0.55 to 1.4, drips, algae, tide line, pits and chips); the owner's
picture has smooth pale render with a clean ochre band. Mottling now 0.80 to 1.20, drips, algae and tide about half, pits 0.50 to 0.22, chips 0.8 to 0.5, the ochre
cleaner; the map's spread is half (14.8 to 7.1 codes). Written alone by `penguins_window export-rim` (new), then `penguins_spec` (25 meshes, 25 maps).

**One EXR still is enough for a window:** `look_tone_sweep check` on round 4's pair (`penguins_r4_exr_north` against `penguins_r4_moment_north`, the same moment):
the offline SDR is the engine's PNG to 0.6 of a code on average (range 8.05 / 8.03, middle 41,149,139 / 42,149,139). So each still from now is `exr=True`, and the
picture judged is `look_tone_sweep sweep ... --bias 0 --png DIR`.

**The motion check without the plug-in:** `penguins_engine tape` (new; the world as the plug-in would place it, 60 frames a second, each float's before the last
frame's now) and `aquarium/unreal/Python/aq_penguins_play.py` (new; the terrarium's and planted's player written again: `film(screen)`, `clip(out, w, h, frames)`).
Tape: `--at 470 --seconds 10 --seed 2` (the right window has 1 to 3 birds within 2.5 m from 472 to 480 s, by `busy`): 630 frames, 6 birds, 55 numbers each.
Dry run of `film('north-screen')`, `clip(TMP, 640, 360, frames=10)`, `leave()`: clean.

| # | id | asked | what | result |
|---|---|---|---|---|
| 12 | 25-202112-penguins | 20:21 | bring `T_Penguins_Ambient`, `T_Penguins_Rim`; every material; the right TV with the moment of 476 s as an EXR; then the left TV the same | (waiting) |

- **Tears and pops:** the pose `strip` (`aquarium/tools/penguins_engine.py strip`: the bird of the moment that beats hardest, at six moments a fifteenth of a second apart, its own record each,
  2 m behind the left glass) drawn by the engine: the one soft skin holds over a whole stroke, no gap, tear or spike at a shoulder or hip, the wing from laid back to raised.
  `penguins_move.hlsl` is the world's own maths to 0.0003 mm (`together.md`), so the shapes are the processor films'.
- **Previous positions:** every number the move shader reads comes through `PreviousFrameSwitch` (`together.md`). A posed still cannot show a ghost: posed instances do not move.
  It can only be seen with the plug-in moving the birds (live, or the lead's `private_engine` with a record in the switch). **Not seen.**
- **What could look choppy here, and what was found:** the world runs at 60 ticks a second and sends every bird every tick (`runner.HZ`); its step with its message took 1.98 ms in the middle
  (`together.md`; the platform's limit 6.0), so ticks do not come late for want of time. Each wing angle goes as a byte over +-2 radians (0.9 degrees a step), so the wing does not step visibly.
  At the downstroke's fastest the wing turns about 18 degrees a tick: a real bird filmed at 60 frames does the same, and the engine's motion blur then needs right previous
  positions (above). The engine's in-between (the plug-in's blend of two records) was not seen: no plug-in in a still.

## The cost

- **The world:** `test_scenes.py -k penguins`, 8 passed (its cost test against `scene.ms` 6.0 among them), 10:13. `test_penguins.py`, 15 passed (11:30, load high):
  a tick with its message 1.91 ms in the middle, 2.97 at the 95th percentile, 4.68 at worst, 21,988 bytes for 28 animals; no chatter (worst 7.2 %).
- **The card:** one window, the right TV, 1280 x 720 at 60 % of the lines, Lumen as the stills have it, the moment of 245 s (5 birds), 90 frames, **P4000, on a shared machine**
  (`penguins-5/cost_read.py`: only the frames that drew the scene): **12.2 ms in the middle**, 2.9 at the least, 43.7 at the 95th percentile (other jobs on the card).
  The largest passes: velocities 2.5, translucency 1.4, the upscaler 1.3, Lumen's probes 1.1, the plug-in's sea 1.0, shadows 0.6. Not read at the TVs' own size.


## Still wrong (beside the film, the owner's picture and the live scenes)

1. **The wall is a flat painted rock panel** at the TV's size: its 7 cm of relief barely shows under the soft lamp. The owner's word on the cichlid was "felt"; this is the nearest thing here.
2. **The rim reads a little like a turned metal ring** (an even gradient of light round it); the owner's picture has flat aqua render. Its colour is right.
3. **HDR headroom 1.72x SDR white (peak 2.43x, 492 nits)**, short of the 2.5 to 3 of a sunlit view: the floor's net of light is not bright enough in scene light.
4. **The birds' dark backs are mid-grey (about 70 of 255), not near-black as in the film's frame 11;** at 2 m the water's haze greys them further.
5. **Flat glass, not the dome:** 11 degrees up and down where the dome gives 30/26 (`together.md`). The shared water and bubbles have no lens for a scene.
6. **Never seen moving in the engine:** ghosts, the plug-in's in-between, motion blur and the right `lines` are not known.
7. The hero's coat of air is a salt-and-pepper speckle when posed (the shared `bubbles_coat.hlsl`); judged good moving by the keeper before.
8. The water inside the glass is a little darker and bluer than the film (11,172,158 against 30,211,152), as the keeper asked: left.

Same league as the live scenes? The pool, its light on the floor, the haze and the window's shape are; the birds close to the glass nearly are. The wall is not yet,
and the view has not been seen moving. **So no card in this stage.**

## Next

1. One job, bring and every material (job 11's two lines, with `T` as in penguins.md: `$T --name penguins_bring2 --steps bring` and `$T --name penguins_materials6 --steps materials`),
   then one job with the right TV's moment and its EXR (job 10's lines), to see the pool's own daylight. Judge against `penguins_r4_moment_north`.
2. Round 5 above, applied and drawn: the wall's relief and grazing lamp, then the sun toward 7.5 for the headroom (measure with `look_tone_sweep ... --hdr`).
3. The keeper puts `penguins.yaml` into `aquarium/exhibits/`, and the lead publishes only `Content/Aquarium/Penguins` (round 4 as it stands is a fair first version: the chooser's still
   is `<workspace>/review/penguins-v1/chooser.jpg`). Then the first look at the birds moving through the plug-in (`private_engine` or live): ghosts, the in-between, `lines`.
4. After that, the clip job for the card (`penguins-4-engine`), one TV, the birds living.
