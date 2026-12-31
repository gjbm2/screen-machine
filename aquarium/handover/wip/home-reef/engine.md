# home-reef, Run 5, stage "engine" (25 Dec, from 10:58)

One builder, alone. The view's first real pictures from Unreal. Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/home-reef-5/engine/`.
State at the start: no engine note; no job of this view had ever run; the queue empty. The together stage had left the engine's files checked offline (together.md).

## Before the first job

- **The tanks' exposure.** `dress()` did not call `aq_tank_shell.post(st)`, so `aq_scene` would have given the level the open water's shared -0.75. The shell's note
  ("For the views", and its engine round 2: at -0.75 a lamp-lit tank was 109,128,128 sRGB where the photograph was 192,198,166) gives tanks their own, 0. Now
  `dress()` calls it after `S.shells(st)`. Not a Film* value; the shared post's bloom and local contrast stay.
- `tank_shell.json` (07:05) was older than the shell's code (07:25: the water drawn over the picture's top, patina, pebbles): written again.
- **An EXR still.** `aq_scene.still` has no EXR switch, which the light-and-tone check and the HDR headroom need. `aq_home_reef.still(..., exr=True)` adds the EXR output and
  turns the tone curve off as aq_scene sets the job up (the penguins' way). The figures and the PNG to look at then both come from `look_tone_sweep sweep EXR_DIR NAME --bias 0 --hdr --png DIR`
  (the engine's curve as the lead's grade copies it).
- `aquarium/tools/home_reef_rounds.py`: a round's sheet, our stills over the film's frames and the live scenes' stills.
- Pre-flight (one gated job, 10:58 to 11:33, mostly waiting: an aquarium was on a TV): the shell record; `unreal_dry --compile` on bring, materials, both empty levels, the moment,
  `still(TMP)`, `still(TMP, exr=True)`, live, leave: every call ran; `home_reef_move_check`: fingers 0.0012 mm, seahorse 0.1288 mm, shrimp 0.0000 mm (as the together stage).

## Jobs (at most 14, and one clip job)

| # | id | asked | what | result |
|---|---|---|---|---|
| 1 | 25-110544-home-reef | 11:05 | bring, all of it | waited 20 min (an aquarium on a TV: the session on two processors); ran 11:25 to 11:35 and was **stopped at twice its minutes**. The 11 maps came in (stamped in `imported.json`), no mesh. The importer stamps each asset as it lands, so the next tries go on from there |
| 2 | 25-115321-home-reef | 11:53 | bring: anemones, fish, shrimp, seahorses, fans, weed | |

**The import is the slow part, and stopping a job does not stop it.** Job 1's `bring()` went on inside Unreal after the runner stopped the job, and the runner waits for Unreal to
answer before it starts any other job (`unreal_jobs.py`, "Unreal is still at it"), so every scene's jobs waited behind it. The session log: the tang (41,416 triangles) took 356 s to build,
315 s of it Nanite, then 1.5 minutes to save. The session had all its processors (affinity fffff) at idle priority, and Windows read the chip at 100 % busy. The view's 37 meshes are 4.35
million triangles (stones 63k to 465k each, the seahorse's three looks 229k each), so at that pace the whole import is hours.
At 12:37 Unreal took 0.01 of a processor over 20 s (Get-Process CPU, read only), while `wsl` (where every builder's processor jobs run) had used about five times its
processor time since the morning: at idle priority it gets only what is left of a full chip. A 9 MB glTF took three minutes to read. Pace of job 1's import, which goes on by itself:
clownfish 11:46 to 11:57, tang to 12:08, mandarin to 12:19, shrimp to 12:32, the seahorse from 12:32. So I ran no processor job of my own while it went on.
At 17:07 the same reading over 20 s: `wsl` 10.4 processors, `wslhost` 8.9, Unreal 0.05, with the Linux load only about 5. So it is WSL's Windows side (its bridge and
its file server for `/mnt/c`) that holds the chip, not the builders' work inside Linux. Not looked into further: not this view's. Next time: bring in small named parts (`--call
"bring=bring(['Clown'])"`), each well inside its minutes, so that a stopped job never leaves a long import behind it.

**Where it stands (19:56), for whoever picks this up.** Since 15:47: FanC, FanD, the weeds and all six rubbles (24 to 31 minutes each) are in; RockA began at 19:40. Still to come then: RockA-I and the anemones' four.

**At 15:47:** Job 1's import went on in Unreal by itself: in by 15:46 the 11 maps, the clownfish, tang, mandarin, shrimp, the
three seahorse looks (21 to 25 minutes each), the four corals (7 to 10 minutes each), FanA and FanB. Still to come: FanC, FanD, WeedA-C, AnemoneA, AnemoneB, AnemoneFoot(_v1), RockA-I, RubbleA-F.
Job 2 (`25-115321-home-reef`) waits in the queue behind it; when it runs, it will find its part already in and only check it. Then, in order: a bring of the rest
(`--call "bring=bring(['Rock', 'Rubble', 'Hammer', 'Torch', 'Polyps', 'Stagshorn'])"`: a check if all is in), materials, and the stills of "Next: in the engine" in home-reef.md, with
`still=still({out}, {w}, {h}, exr=True)` for the figures. Nothing about the scene's own files needs changing first.


## Run 6 (25 Dec, from 20:12, after the PC's reboot at about 20:00)

**What was saved before the reboot** (`<project>/Content/Aquarium/HomeReef/`, read on disk): the 11 maps, the clownfish, tang, mandarin, shrimp, the three seahorse looks,
the four corals, FanA-D, WeedA-C and RubbleA-F (RubbleF saved 19:39). RockA had begun at 19:40 and was lost; RockA-I and the anemone's four meshes were not in.

**The anemones** (`25-115321-home-reef`, queued in run 5, still right): ran 20:19 in 0.8 minutes, the four meshes in 43 s (the PC quiet after the reboot); the 18 meshes
already in were checked. Every animal and the seahorse tank's whole set is now in.

**The stones, cut before bringing them** (`aquarium/tools/home_reef_stones.py`). The export draws the anemones' shoulders (RockA, B) off a 2.5 mm grid and the near right-hand
stones (H, I) off 3 mm; the other five are 4.5 mm. Judged at 1:1 on the 4K TV (each stone through the standing eye drawn at 3840 x 2160, one pixel the TV's; sheets in the scratch
folder `home-reef-6/`):
- Quadric edge collapse of the full meshes (fast_simplification, fetched into a scratch folder, not the venv; since removed): at 60k triangles a square metre, faceted shards and
  the pits gone; at 120k the pits and crust soft; at 200k close to the full stone, but 5 to 6 % of the faces folded against their normals (scene_glb.mesh_faults refuses over 5 %) and
  RockB got a 48-face inside-out bubble. Dropped.
- Drawn again off the stone's own solid at 4 mm (same centre, radii, seed, sockets: the export's code path, colour from the solid, winding clean): the shoulder loses its finest
  speckle side by side at 1:1, keeps crisp pits and crust, no shards, and reads like the 4.5 mm stones round it; H and I near identical. **Taken.**
  RockA 464,553 -> 151,092; B 368,801 -> 120,064; H 80,393 -> 39,948; I 132,448 -> 66,314; C-G as exported. All nine 1.82 M -> 1.21 M triangles; mesh_faults clean.
- `remake` writes them where the export does and puts the new stamps and triangle counts in the spec. **Run it after any `home_reef_shapes export`.**
- Then brought in short jobs, one or two stones each (table below).
- **Run 7 (25 Dec, 20:30, BETA brief: "a few tens of thousands at most"):** every stone cut again, each its own step (`EACH` in home_reef_stones.py, 4 to 12 mm;
  `remake each`): A 27k, B 30k, C 25k, D 32k, E 29k, F 27k, G 31k, H 40k, I 35k; mesh_faults clean. At 1:1 on the TV softer pits and smeared speckle, no holes or shards
  (`home-reef-7/stones.png`). The rubbles (45k to 241k) were already in and stay. RockA brought by `25-202313` in 11 s.
- Run 7's jobs, all ok: B-I in two-stone jobs `25-203355/57/58/59` (13 to 21 s each); materials `25-203413` (116 s); level `25-203414` (27 s); moment stills
  `25-203416`; live `25-203417` ("ready"); probe `25-210644`; shrimp material + stills again `25-210816`.
- **The shrimps' legs were drawn as rods 20+ cm long** (both shrimps, the same world direction whatever their heading; at rest too, so not the record).
  `pow(a, 1.5)`/`pow(a, 1.3)` of the along-limb UV: in the engine a hip's 0 comes back a hair under 0 and HLSL's pow of it is NaN. `a = max(UV1.x, 0.0)` in
  home_reef_shrimp_move.hlsl; move check still 0.0000 mm; gone in the stills.

**Where it stands (25 Dec 21:15): BETA-ready.** Everything brought, materials built, the level the service opens built, live "ready", a still per TV looked at
for breakage only (none left). Chooser `<workspace>/review/home-reef-v1/chooser.jpg`. Publish line in home-reef.yaml.

## Rounds of looking

## Still wrong

## Next stage first
