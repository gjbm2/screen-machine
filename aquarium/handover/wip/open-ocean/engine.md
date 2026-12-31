# The open ocean in Unreal, as one picture: stage note

Begun 24 Dec 2026, 15:36, by the "engine" builder of "Aquarium scenes grind planning". The living school's places, in the shared water, with the sharks.
Files: `unreal/Python/aq_open_ocean.py` (the scene's script; the fish's own trial is in it still, as `trial_...`), `Shaders/open_ocean_{shark_water,tape}.hlsl`,
`tools/open_ocean_engine.py` (moments and recordings of the world for Unreal), `tools/open_ocean_cost.py` (the trial's driver).
Scripts and pictures of mine: `/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/`.

## How it goes together

- **Sardine:** `SM_OpenOcean_Sardine18` wears `M_OpenOcean_Sardine`, whose flanks mirror this scene's water. (The trial's own is now `M_OpenOcean_TrialSardine`.)
- **Shark:** our own copy of the big tank's blacktip mesh, `SM_OpenOcean_Whaler`, in `M_OpenOcean_Whaler`: the big tank's stroke, skin and maps, read where they lie, in this water. Scale 2.3 (the mesh is 1 m long). Nothing of the big tank's is written.
- **A still:** `open_ocean_engine moments --at 25,55,...` lives the world and keeps those seconds as `moment.json` and poses `a`, `b` ...; `level('south-screen', 'b')`.
- **A clip:** `open_ocean_engine tape` writes 30 frames a second of every animal's place, turn and swimming into one picture of numbers; two materials (`sardine_tape`, `whaler_tape`) put each instance where it says, this frame and the last,
  and `clip()` turns the pages by the sequence (`Moment` in the scene's collection). For films only: live, the plug-in does it.

## As it goes

- 15:39. Two jobs in the queue: `24-153902-open-ocean` (bring, materials) and `-2` (two stills, `ocean_a`, `ocean_b`).
- 15:46. The script runs without Unreal and all 44 different shader nodes compile (`ocean-engine/dry.py --compile`).
- 17:44. `-153902-open-ocean` was stopped at 10 minutes: bringing took 287 s (the PC is heavily loaded), then the water's five materials, then the sardine was compiling. The engine went on by itself and saved
  `M_OpenOcean_Sardine` at 17:49 (its first form); the shark's was still compiling at 17:54. Build one material a job. `bring` is only needed again for a new recording.
  `SM_OpenOcean_Whaler` is on the disk only once `M_OpenOcean_Whaler` is put on it (`duplicate_asset` does not save).
- 17:55. The skin's numbers are now two parameters of the sardine (`LOOK`): `level('south-screen', 'b', look={"OF_CURVE": .4})` tries others without a compile. All nodes compile offline (44 different, 0 wrong).
  In the queue: `24-153902-open-ocean-2` (stills `ocean_a`, `ocean_b`, first form of the sardine), `24-175511-open-ocean` (the sardine again, with the parameters).
  Then: stills of c, d and of other looks; `materials(['sardine_tape'])`, `materials(['whaler_tape'])` in jobs of their own; the clip (`level('south-screen', 'tape')`, `clip(...)`).
- 18:03. Five skins on the real moments b, c, d, on the processor (`ocean-engine/tries.jpg`): the mirror's curve from .8 to .3 makes the light gather in patches and a flank light up whole, not as a thin line
  (scatter inside a place 40 cm wide .088 to .070, .138 to .118, .070 to .058; between places the same). Below .3 nothing more is won. `OF_CURVE` is .3 now, in `SKIN` and in the kept numbers.
- The world was changed at 17:01 (16,000, a little wider, the water further back). My moments and recording are from 16:22; the moments are made again as soon as a processor slot is free, the recording after that.
- 18:44. Four moments of the newer world (15,000 fish) are kept; a (25 s) and c (85 s) are full on the north TV, b (55 s) and d (115 s) on the south; the other TV is then nearly empty, in c wholly.
  `moment.json` is second 115 (so `level('south-screen', 'moment')` draws it). 19:05: the recording is from second 80, 8 s, the school before the **north** TV; it has not been brought into the engine yet: `bring(['T_OpenOcean_Tape'])`.
- 18:57, **first still from Unreal**: `<workspace>/renders/unreal/ocean_a/0000.png` (second 115, south, old skin). The sky's broken light, the shafts, three sharks, the school with a clear edge. Against his picture (`ocean-engine/beside1.jpg`):
  every fish has the same thin line of light (the old skin, .8); the school's lower body 73 bright, his 48; the surface 134, his 236.
- 18:58. **The graphics card hung and the build session ended**, 52 s after that still was done, in an editor frame between jobs' steps (`DXGI_ERROR_DEVICE_HUNG`, P4000, in `FRDGBuilder::SubmitBufferUploads`). The same hang, same place, ended it at 17:07,
  before any job of this scene had run. The cause is not known. The queue waits until the reef's lead starts a session; `-153902-open-ocean-2` counted as failed (its second still, b, was not drawn).
- 19:15. `OF_DARK`: the school keeps the light from the sides off a fish as well. A parameter like the others; tried in `ocean-engine/dark.jpg`.

## Parked 24 Dec, about 19:20, for a restart of the PC. Carry on from here

- My scripts are kept in `wip/open-ocean/engine-scripts/` (their paths name the old /tmp folder `ocean-engine/`: change `O`/`OUT` first). The pictures there are lost with /tmp; `renders/unreal/ocean_a/0000.png` is in the workspace.
- **Queued in Unreal, one:** `24-175511-open-ocean` = `materials(['sardine'])`: the new skin (curve .3, `LOOK` parameters, `OF_DARK`). Leave it. Three jobs added so far that count, one more was dropped before it ran; ten at most.
- **Not proven yet:** the last edit (`OF_DARK` in `open_ocean_fish_water.hlsl`, `open_ocean_fish.py`, `LOOK` in `aq_open_ocean.py`, .6 in the kept numbers) has not been compiled offline and its trial (`dark.py`: 0, .5, .8, 1) had not finished. Before it, everything compiled.
- **What the pictures showed:** Unreal's first still is good in its water, surface, shafts and sharks; the school is too light below and glitters evenly (old skin). On the processor the .3 curve gathers the light in patches.
- **Next, in order:** 1. `aquarium/tools/builder_cpu.sh python .../dry.py --compile`: 0 wrong wanted. 2. `dark.py`, look, set `OF_DARK`. 3. If `-175511` ran before 1 was clean, look at its log for FAILED.
  4. Add jobs: stills `level('south-screen', 'b')` and `level('north-screen', 'c')` at 2560x1440 beside his picture; then `materials(['sardine_tape'])`; then `bring(['T_OpenOcean_Tape'])` with `materials(['whaler_tape'])`;
  then the clip: `level('north-screen', 'tape')`, `clip({out}, {w}, {h}, frames=...)`. 5. The picture with the fish doubled (`open_ocean_engine double`) and its cost. 6. The card, only if a clip is clearly good.
- **For others:** the shark's row in `scene/open-ocean.json` should name `/Game/Aquarium/OpenOcean/SM_OpenOcean_Whaler`; there is no `exhibits/open-ocean.yaml`; in two moments of four one of the two TVs has almost no fish.

## 24 Dec, 19:30 on, after the restart

- 19:34. The `OF_DARK` edit compiles offline (44 different nodes, 0 wrong). `24-175511-open-ocean` (the sardine's material) may run as it is.
- 19:42. The lost still is queued again, alone in its job: `ocean_b` (second 55, south). It is drawn with the new skin if `-175511` has run before it. **If the session dies again** (asked by the reef's lead): take the new
  `open_ocean_fish_water.hlsl` out of the material first, and write here what was being drawn. Whether a job of this scene caused the hang at 18:58 is not known.
- The owner wants more fish. Being built: several fish in one mesh (`SM_OpenOcean_Shoal2/3/4`), each follower placed by the vertex shader on the arc its leader has just swum and a little beside it (`open_ocean_fish_follow.hlsl`):
  no more instances, no change to the plug-in or the message, the same in a still, in a clip and live.
- 19:46. Both queued jobs taken back by me, because the followers' edit in the tree was not compiled yet and the queue had become quick. To be added again once `check`, `export` and `dry.py --compile` are clean: `materials(['sardine'])`, then `ocean_b`.
  `OF_DARK` is .8 now, after looking (`dark.py`: 0, .5, .8, 1): the belly goes dark and the lit upper side stays.
- 19:50. All nodes compile offline (49 different, 0 wrong), the followers in them. In the queue, in this order: `bring` with `materials(['sardine'])`; the lost still `ocean_b` alone; `ocean_c3` (second 85, north, **three fish drawn for each**: 45,000) alone.
- **How the followers are placed, and why** (measured on the recording, `shoal2.py`, `shoal3.py`): beside the leader by the room's directions, .6 to 1.8 lengths, drifting slowly; and at most .35 of a length behind it on its arc.
  The first rule (.5 to 2 lengths behind, on the arc its bend tells of) is wrong: a sardine mends its course too quickly, and the follower slid sideways by 60 % of its way (the world's own fish 10 to 15 %).
  Two, three or four for each by eye (`more.jpg`): three makes the school solid with a dark belly and a lit upper field; the fourth adds nearly nothing.
- 19:52. **Three stills from Unreal now, the session still up:** `ocean_b` (second 55, one fish for each, the new skin) and `ocean_c3` (second 85, north, **45,000**), 6 and 9 s each. `ocean_c3` is the nearest yet to his picture: a solid wall,
  lit in broad patches above, dark below, the broken sky behind its edge. Two faults, close to: every tail was a flat patch of the open water's colour (a hole in the school); mended in the skin (rays, dusky, a quarter of the water).
  And the edges of near fish are frayed like a saw: only where followers are drawn (`ocean_b` is clean), so their drift is not told to the upscaler; the components of `many` are movable now. The clip will show whether that is it.
- The lag is .2 of a length at most now. With it at .35, a twentieth of the followers moved 3 times as jerkily as the world's fish.
- 19:58. **The recorded world plays in Unreal:** `ocean_clip1`, 240 frames of 1280x720, 45,000 fish drawn, 20 s to render. The school folds and streams as in the world. `ocean_c3b`: the tails are right now.
  Not good: bright flanks and the shark's lit back fray like a saw (dark fish beside them do not): flashes too bright for the upscaler at 60 %, and brighter than his (brightest twentieth 202, his 161; middle tones 87 and 93, dark belly 35 and 42).
  So `OF_SILVER` .62 (was .92). The shark's back shone yellow-green: its daylight takes the water's colour now (by eye).
- 20:06. The world's own free place beside each fish (`k` in the record, open-ocean-school.md) is where the **second** fish swims now; my rule is for the third, and for the second where no place is named. The recording carries the places
  (a sardine's turn as three numbers, the places in the fourth's room). The moments and the recording are being made again: the world of 19:59 has the drum.
- 20:18. **The keeper's four corrections (keeper.md, 20:10)**, written, not yet seen in Unreal:
  1. The saw. In `ocean_clip1` enlarged, front fish are clean, and a fish that another has just swum clear of is single-pixel speckle: by the look of it the upscaler has no history there and at 60 % too few samples. Not known for certain.
     (Tried and dropped: a beat of the 60 % grid, there is none; the followers' velocity; the light net.) So: the last pixel of a flank is mixed with the water behind in the skin itself (`fwidth(rim)`), which would help live too, and the clip is drawn at 100 % with `sg.AntiAliasingQuality` 2.
     The water's clock ran back twice in stills and clips until af08d846b (the reef's lead): **every water material of the scene must be made again before the next clip.** Nothing of the fish or the recording takes a frame off twice (looked through).
  2. The flash goes to silver (`OF_WHITE` .7, brightness kept, only where the mirror looks up).
  3. Within 4.5 m of water: eye with a pale ring, gill cover's edge, a row of spots, each fish's own.
  4. The crumbs are fish seen from their end: a glancing mirror gives back the water behind it, so there the silver is .95 and the school's shade is lifted except deep inside.
- The world is run from a copy (`scratchpad/ocean-engine/pinned/`), because its builder is in the middle of `open_ocean_school.py`.
- 21:06. Job 9 queued, 24-210640-open-ocean: the recording (seed 3, second 142, 12,000 fish: a drum with a shark's rush through it), all materials again (the water's clock), the live level, `ocean_clip2` (1920x1080, 100 %, 300 frames, south).
- 21:07. **Job 9 (24-210640) stopped after half a minute, my mistake:** its call named `W`, which is not known outside the module. Done by it: the recording is in the project. Not done: materials, live level, clip.
- 21:15. **One of the ten jobs is left, and it waits for the final count** (the coordinator, 21:10: under 12,000, for the step's time). From now on nothing of mine writes a count: it is read from the scene file, and the followers follow from 45,000 in all (`DRAWN`, `many_for`); a mesh of five is new (`Shoal5`).
  Next, in order: moments and recording again from the final world (`open_ocean_engine tape --at 142 --seconds 10 --seed 3` had a drum with a shark's rush through it at 12,000; another count is another history, so look for a rush first: `engine-scripts/scan.py`),
  `engine-scripts/calls.txt` through `engine-scripts/dry.py --compile`, then those very calls as the job.
- **Offline, seen:** the near fish (eye, gill line, spots, dark back, silver flank) read as sardines; the flash is silver, the depth teal (`near.png`).
- 21:55. **The world is final: 9,000 sardines** (scene file 5a5d92c0), five drawn for each. Four or five: with five a fish's nearest neighbour is of its own family 18 to 25 % of the time (with three 40 to 52), both nearest .3 to .5 %; no clumps in the near pictures; within a quarter of a length of another 21 to 35 % (four: 17 to 29).
  Recording: seed 1, seconds 127 to 138, north: a drum (.68) and a shark's rush through it at 131. **Job 10, the last of the ten: 24-215542-open-ocean**: all materials, live level, stills `ocean_d_north` and `ocean_d_south` (second 132, 60 % as live), `ocean_clip2` with the card's time.
- 22:00. **Job 10 (24-215542) took the build session down at 21:57:45, and that was my mistake, not the card.** I had given my trial pictures a level of their own, `OpenOceanTrial`; `aq_scene.still` makes a level's path from the scene's name and asked for `OpenOceanTrial.OpenOcean`, which is not there;
  the play failed to start, and loading the reef's level afterwards ended in the engine's "World Memory Leaks" stop. No graphics hang, nothing of the materials. The session came up again by itself at 21:58. Mended: the trial level is `OpenOcean/Trial/OpenOcean`, and the dry run now refuses another name.
  (For `aq_scene.py`'s owner: `still` could take the map's own last name, and `leave()` after a failed play is what kills the session.)
  **Done by it before that:** the mesh of five, the recording, all nine materials (51 s, no error in the log), the live level saved ("ready", 9 actors, no animal). Still to draw: both windows, the clip. The limit of ten jobs is lifted (coordinator, 21:56): small jobs again.
- 22:01. **How often a TV stands empty at strength .15** (the final world, seeds 1 to 5, 200 s each, `engine-scripts/empty.py`): under a tenth of the school in its picture N 4, 0, 0, 3, 0 %, S 0, 0, 0, 2, 0 %; under a third 3 to 29 % (N), 0 to 16 % (S); never both under a tenth. Milling 47, 22, 0, 0, 20 %.
- 22:06. **ocean_d_north, ocean_d_south, ocean_clip2** (second 132; the rush, 10 s, 1920x1080 at 100 %, anti-aliasing 2), looked at whole and in crops.
  Good: the wall of fish lit above and dark below, silver flashes, near sardines with eye, gill line and spots, the broken surface; in the clip the shark comes out through the flank, the fish fan away from it and close again.
  Not good, worst first: (1) the sharks, bronze under green light: olive, the belly darker than the sea. Mended in `open_ocean_shark_steel.hlsl`, behind the big tank's skin, which is not touched; not yet seen. (2) At 60 % the bright flanks are still stepped; in the clip at 100 % the front fish are clean, and speckle is left deep in the crowd.
  (3) A few fish stand steep out of the top: **the world's**, not the followers': of its top twentieth 6 % are pitched over 45 degrees, 1 % over 60, the steepest 76 (moment c); the followers only copy it, so each shows five times. After the publish.
- **The card's time, read on a shared machine:** `ocean_clip2`, one window of 1920x1080 at 100 % on the P4000, not the RTX 4060: 27.0 ms (upscaler 6.8, base pass 6.6, velocities 4.4, volumetric fog 1.1).
- **Live settings:** with two TVs each is 2560x1440 from 50 % (sm-aquarium.env). A record may set `lines` and `render` (config.py): proposed for this scene `lines: 864` (60 %) and `render: {sg.AntiAliasingQuality: 2}`. `ocean_clip3` is drawn so.
- 22:24. **The strays' families, mended, seen on the processor only** (`crown.png`, `engine-scripts/crown.py`): a fish with little of the school above it (`Shade`) lets its followers shrink away, and every follower turns and pitches by itself, a little early or late. `check` passes, all nodes compile (51 different, 0 wrong).
  Beside the ball: single fish and pairs. Drawn in all 38,600 to 40,800 of 45,000. `Shade` knows only what is above, so the ball's crown loses some too; it still looks solid. So the world need not send a loneliness number for the first publish.
  Now in the queue: `ocean_e_north` (steel sharks, the new followers), then `ocean_clip3` (2560x1440, 60 %, anti-aliasing 2, with the card's time).
- 22:28. The line above was too early: until 22:30 those jobs were not in the queue, my chain was repeating a compile that had passed. In the queue now; the clip twice, all of it at anti-aliasing 2 and one second of it (frames 150 to 179) at 1, to choose between them.
  asks.md, "Frayed edges": **nothing of the sardine or the shark is masked or dithered** (the fins are solid, no blend mode is set, no mask in the shaders), and the recording is read by the material from a texture, so no component is built anew. Neither of the cichlids' two cures applies here.
- 22:43. **`ocean_e_north`, `ocean_clip3`, `ocean_clip3_aa1` drawn** (second 132; the rush at 2560x1440, 60 %). I looked at the still whole, and at the clips only in crops of frame 162; the coordinator looked at the clip whole and at frames 150 to 166. Good: steel sharks with a pale belly, strays that are single fish, the ball still solid.
  Not good: specks deep in the crowd at 60 %, most where the silver is brightest; the steep fish at the top (the world's).
- **Anti-aliasing 2 stays in the record.** Beside 1, the same picture: clearly fewer specks between the fish of the crowd, the same strays and sharks. 1.2 ms more for the upscaler (5.2 and 4.0), .9 ms in all.
- **The card's time, read on a shared machine:** `ocean_clip3`, **one** window, 2560x1440 from 864 lines, on the **P4000**: 25.6 ms in the middle, 25.1 to 25.9 for eight pictures in ten (base pass 5.9, upscaler 5.2, velocities 4.9). At anti-aliasing 1: 24.7 (24 pictures only).
  **Two windows on the RTX 4060, as live, have not been measured.** If it is too slow there: `sg.AntiAliasingQuality` 1 first, then four fish for each (`SM_OpenOcean_Shoal4` in the row; what that saves is not measured).
- **The row in `scene/open-ocean.json`** (the file was handed to me at 22:37): `mesh` SM_OpenOcean_Shoal5, `wpo_cm` 64, nothing else; the file is 220eb9ca now. 64 holds with the followers that turn and pitch by themselves (`engine-scripts/reach.py`, the shaders' own text):
  the world's rows 40 cm at most, a full bend and beat on the largest fish 41 (40 fish tried of each). `level()` and `open_ocean_engine.py` find the sardines by either mesh's name now, and `many` decides what a trial draws.
- 22:44. **The last job before the publish, 24-224249-open-ocean, went through:** the seven live materials, then `live()`: "ready", the sardine's mesh of five wears `MI_OpenOcean_SardineShoal5` (64 cm of 64), the shark `M_OpenOcean_Whaler` (100 of 100), 9 actors, no animal. No error in the build session's log.
  "Missing cached shadermap" shows only at a start of the live engine: not checked. **Nothing of mine writes in Content/Aquarium/OpenOcean until the coordinator says that the copy is done.** The tests are waiting for a processor.
- 22:55. **Tests on the real files:** `test_open_ocean_school.py` 10 of 10; `test_scenes.py -k open-ocean` 7 of 8 at 22:52: `test_its_cost` read **6.07 ms** and its limit is 6.0. The same test three times more at 22:55: **5.00, 5.16, 4.98 ms**, all passing (95 in 100 under 7.6 to 8.1). Read on a shared machine; the limit was not touched. So it passes mostly, with little to spare; the row's two fields are not in what the world calculates.

## READY FOR A FIRST PUBLISH, 24 Dec, 22:55

The list is `publish.md`; copy now: `publish --only Content/Aquarium/OpenOcean`. Known and not mended: the world's step passes its 6 ms limit only mostly; two windows on the RTX 4060 not measured; "Missing cached shadermap" to be looked for at the first start; specks deep in the crowd at 60 %; steep fish at the top (the world's); nobody has seen it live.

# The second version (from 23:01, after the first went live)

Nothing here touches what is live: trials are saved in `OpenOcean/Trial` and under new names; `exhibits/open-ocean.yaml`, `scene/open-ocean.json` and the world are not edited in place.

- 23:10. **Ragged edges: our own film shows them as much as live does, and it is a film at 30, not 60.** The recording has 30 pictures a second (`open_ocean_engine.RATE`) and `clip()` plays one a picture, so `ocean_clip3` takes the same step between pictures as live. Measured by single stray pixels
  (`engine-scripts/crumbs.py`: each pixel against the middle of its 3 x 3, as a share of the contrast, in the tiles with the school): live left 5.8 and 6.0 %, live right 4.7; `ocean_clip3` 5.2, 5.8, 6.8. The live pictures went through the video coder, which takes some away. So the longer step is not what makes live worse than the film.
  Not better at 100 % drawn either (`ocean_clip2`, 1920x1080: 7.2 %). Fish meshes: 221 triangles near, 48 from 5 m, 14 from 9 m.
- 23:15. **First eight trials**, the same second of the recording (from frame 150), 2560x1440, P4000, **read on a shared machine**; `engine-scripts/{try.sh,results.py,truth.py}`. "Off the truth": the distance from the same pictures drawn at 200 %, as a share of the school's contrast.
  | trial | card, ms | base pass | velocities | upscaler | off the truth |
  |---|---|---|---|---|---|
  | as live (60 %, TSR, AA 2), first and last of the batch | 26.2, 26.2 | 6.3 | 4.9 | 5.2 | 35 % |
  | the older upscaler (TAAU) | 21.8 | 6.3 | 4.9 | .8 | 51 %, softer |
  | TSR with a longer memory (16) | 26.2 | 6.3 | 4.9 | 5.2 | 35 % |
  | **every fish at 14 triangles** (`r.ForceLOD 2`) | **16.8** | **1.2** | **.6** | 5.2 | 58 % (other outlines, so not a fair number) |
  | the truth: 200 % | 99.9 | 11.0 | 6.3 | 44.8 | 0 |
  Motion blur did not switch on in the film (the same time and distance as without), so it is **not tried yet**.
  **What it says:** no setting of the upscaler mends the edges; more points in each picture does (at 200 % they are clean). Almost all of the fish's cost is their shapes, not their points. So: fewer triangles, and what that saves spent on more points with a cheaper smoother.
- The far mesh is seen close to: angular and slimmer on the nearest fish, not to be told in the crowd.
- 23:19. **Second eight**, the same way (last run of the batch as live: 26.3 ms, 35 %). "Flicker": how far the change from one picture to the next is from the truth's own, in the school.
  | trial | card, ms | off the truth | flicker |
  |---|---|---|---|
  | as live (60 %, TSR) | 26.2 | 35 % | 9.5 |
  | every fish at 221 triangles / at 48 | **26.2** / 18.5 | 35 / 38 % | |
  | 100 %, TSR | 39.1 | 22 % | 6.0 |
  | 100 %, TAA | 28.5 | 39 % | 10.1 |
  | **100 %, FXAA** (`r.AntiAliasingMethod 1`) | **27.6** | **19 %** | **5.2** |
  | 140 %, FXAA / none | 37.6 / 36.9 | 18 / 20 % | 4.7 / 5.3 |
  **100 % with FXAA is the cure for the edges**, seen in crops: clean outlines, no crumbs. 140 % is hardly better, and the service caps a scene at 100 %.
  **As we film it, the far levels of the fish are never used:** forcing the finest costs exactly what the plain run costs. Being checked with the fish placed as live places them (`batch3.sh`): the film's material lets a fish move metres from its instance, which may be the reason.
- 23:30. **Why every fish is drawn at 221 triangles, live too as far as the source says** (`ov2_posed*`: fish placed as live places them: 23.9 ms, the finest forced 23.8, 48 triangles forced 17.6, again 23.9; not measured in the live session itself).
  The card picks a fish's level by its box, and the engine first widens that box by the furthest its material may move a point (PrimitiveSceneProxy.cpp, `PadInstanceLocalBounds`). For the mesh of five that is 64 cm: a sardine counts as over a metre, and the switches at 5 and 9 m move out to 36 and 65 m (worked out: 2.37 x 1.18 m over .0774 and .043).
  The mesh of one (14 cm) was only half right too: its switches lay near 10 and 18 m, not at 5 and 9. **This goes for every small animal on the platform whose material moves far.**
  The cure tried, `aq_open_ocean.lean()`: the room is the mesh's own bounds, the material sets no limit (0: neither clamped nor widened, MaterialTemplate.ush), the switching sizes are the wide box's. Trial assets: `Trial/SM_OpenOcean_Shoal5Lean`, `Trial/MI_OpenOcean_Shoal5Lean`.
- **Leaving followers out where the crowd hides them** (`seen.py`, moments b, c, d, both TVs): 58 to 79 % of the drawn fish show nothing at all, 74 to 85 % under five points. But nothing the shader knows tells which: by the light from above 70 to 89 % are hidden whatever it says; only how deep they stand behind the ball's near side does. Not done; with the levels at work a hidden fish costs little.
- 23:30. **The levels at work: old and new in turns** (`batch4.sh`, fish placed as live, one window of 2560x1440, P4000, read on a shared machine; new, old, new):
  | | old mesh | lean mesh |
  |---|---|---|
  | as live (60 %, TSR, AA 2) | 23.8 ms | **19.3, 19.4 ms** |
  | 100 %, FXAA | 25.4 ms | **20.7, 20.7 ms** |
  Base pass 4.8 to 2.7, velocities 4.3 to 1.9 (as live). Side by side in crops at 100 % the two schools cannot be told apart. **So the cure of the edges and that of the levels together cost 20.7 where today's picture costs 23.8.**
- 23:30. At 100 % a fault of mine shows that the old upscaler hid: rows of dark beads along bright flanks. My first guess, **wrong** (see 23:34): the skin's own soft last pixel. Tried without it (`OF_RIM` 0), and with a tail whose two lobes see much the same light (`OF_LOBE`; one was white and the other black). Both are numbers of the material now, and the defaults are what is live.
- 23:34. `batch5.sh`, one window, 100 %, FXAA, P4000, read on a shared machine: without the soft last pixel 20.8 ms, and with an evener tail 20.7 and 20.7, **the picture the same both times**: the beads are not the soft pixel, they are the dark back, thinner than a pixel where one sees a fish from the side; and `OF_LOBE` did nothing, because the direction it shortens is brought back to full length.
  **The far levels from 4 and 6.5 m** in place of 5 and 9: **18.8 ms**, no difference to be seen in the crops.
  Being tried: the back's edge spread over a pixel's width (`OF_OVER`), and a tail lit as a flat sheet that faces the eye.
- 23:43. **The mended skin** (`ov2_e`, `ov2_clip`): the tail is one fin again (it had a white and a black lobe), the dotted backs are mostly gone. 18.8 ms, as before the mending.
  **The film `ov2_clip`**: the same 10 s at 30 pictures a second as `ocean_clip3`, whole and in three pictures in a row (162 to 164) beside it: clean edges that stay clean from picture to picture. Nothing pops: the change from picture to picture rises and falls with the old film's (.997), the greatest step against its neighbours 1.02 (old 1.03).
  The film's fish are drawn metres from their instances, so its levels are chosen by where a fish is on average, not where it is: the levels' switching in movement has not been seen as live will do it.
- **In turns through the south window, moment b** (`batch7.sh`, one window, P4000, read on a shared machine): old 22.7, new 16.8, old 22.7, new 16.9 ms. North window, moment c: old 23.8, new 18.8.

## The second version, ready to hand over, 24 Dec, 23:43

What changes, all of it (drafts in `second/`; nothing live has been touched):
1. `aquarium/scene/open-ocean.json`: the sardine's `mesh` is `/Game/Aquarium/OpenOcean/Trial/SM_OpenOcean_LeanE`, its `wpo_cm` 0 (its material sets no limit, so the plug-in must not ask for one). Nothing else.
2. `aquarium/exhibits/open-ocean.yaml`: `lines: 1440`, `render: {r.AntiAliasingMethod: 1}` in place of 864 and `sg.AntiAliasingQuality: 2`.
3. Unreal: `publish --only Content/Aquarium/OpenOcean`. New there: `Trial/SM_OpenOcean_LeanE`, `Trial/MI_OpenOcean_LeanE`, `Trial/M_OpenOcean_Sardine2`. The level, the live mesh and its material are as they were, so going back is the two files alone.
   From here on I write nothing over these three.
**Copy first, then the two files:** with the files alone the engine finds no mesh.
Not known: two windows on the RTX 4060; the look and the time live. A screen that shows the scene alone is 3840x2160: there 1440 lines are two thirds, and this smoother only stretches them, so it will be softer than on two screens (not seen).
- 23:46. **Tests of the drafts in a copy of the tree** (exhibits, still driver, school, common scene tests): 26 pass, 1 fails: the world's cost, 6.35 ms and its limit is 6.0. The same test in turns with the live scene file and the new one: live 4.84, 5.46, 5.25 ms, new 4.87, 5.94, 5.55 ms. Read on a shared machine.
- The film of the second version is the card `review/open-ocean-3-engine`.
