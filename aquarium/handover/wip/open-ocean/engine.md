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
