# Kelp, Run 5, stage "engine": the first pictures from Unreal

25 Dec 2026, begun 11:10. One builder, after "together" (together.md). Working folder `/tmp/claude-1000/s/881950641706/scratchpad/kelp-5/`; sheets in
`<workspace>/assets/kelp/engine/`; the engine's pictures in `<workspace>/renders/unreal/kelp_*`.

State at the start: no Unreal job of this view had ever run. The export (meshes 08:33, kelp.json 08:44) is newer than every kelp file it reads, so it was not
made again. The dry run was made again before the first job (the platform's files change today).

## Jobs (at most 14, and one clip)

| # | id | what | result |
|---|---|---|---|
| - | 25-113239-kelp | 11:32: bring, everything (18 meshes, 29 maps) | waited 3.8 h behind the home reef's bring and was taken back (15:00) before it ran: at the session's speed that day (below) it would have run far past its ten minutes. Not counted |
| 1 | 25-152627-kelp | 15:26: bring the plants, the rock, their five maps and the daylight map only (`bring([...])`, the line below) | Run 6: ran 20:21 after the reboot, ok in 2.9 min (the import 169 s): 10 meshes (near blades 2.90 M, near stems 1.69 M, far 0.52 M triangles), 6 maps |
| 2 | 25-202514-kelp | materials without the fish (`materials(['water', 'backdrop', 'surface', 'sun', 'specks', 'blade', 'plain', 'rock'])`): the fish instances read the fish maps, not brought yet | ran 20:38, 0.8 min: all eight built, `DID NOT COMPILE` on M_Kelp_WaterVolume at its first creation (the known false alarm); `water` again in 6 |
| 3 | 25-203214-kelp | bring the fish A (blacksmith, surfperch, senorita, blue rockfish; their 12 maps) | ok, 0.7 min |
| 4 | 25-203214-kelp-2 | bring the fish B (garibaldi, gopher, leopard shark, harbour seal; their 12 maps) | ok, 0.9 min |
| 5 | 25-203222-kelp | materials: fish | ok, 0.7 min |
| 6 | 25-204142-kelp | materials: water again | ok, 0.1 min, compiled |
| 7 | 25-204147-kelp | level south-screen 'hero' + still 1280x720 (`renders/unreal/kelp_south_v1`), rest: south 'none' | ok, 0.5 min |
| 8 | 25-204147-kelp-2 | level north-screen 'hero' + still 1280x720 (`renders/unreal/kelp_north_v1`), rest: south 'none' | ok, 0.2 min |
| 9 | 25-204148-kelp | `live` | ok: ready, eight species each in its own material |

**Where it stands (25 Dec, 20:58): BETA-ready.** Everything brought, materials built, both TVs' levels, `live` ready, a still of each TV looked at for breakage only (none:
kelp, rock, floor, the posed rockfish and shark in place, no default materials). Chooser `<workspace>/review/kelp-v1/chooser.jpg`; the record and its publish list in kelp.yaml.
Not judged against the film (owner, 25 Dec: he judges BETA scenes on the screens).

**The build session that afternoon.** From 11:20 the home reef's bring, stopped by the queue after its ten minutes, went on inside Unreal: each mesh took 20 to 25 minutes
(Nanite: adjacency 20 to 40 s, clustering 40 to 60 s, reduce 200 s, NaniteBuild 225 to 385 s; `Built static mesh [1281 s]` for a 229k-triangle seahorse), each 1k map
about 1.5 minutes, against under a second a mesh at 09:48 (the penguins' rocks). Unreal ran at Idle priority with the WSL machine at a load of 9 to 13. The queue
waits for the session to answer, so no job ran from 11:20 to at least 18:40. Not mine to change (the lead's session); written here because it decides how the
engine stage of a heavy view must be cut up: **bring in small parts**, the plants and the rock first (no Nanite: the moving plants cannot have it), the fish
(Nanite, the slow part) after, and only those a still needs.

## The world's cost (test_scenes' cost test, the bar 6.0 ms, not loosened)

**It fails today.** `aquarium/tools/builder_cpu.sh python -m pytest -q -s aquarium/service/tests/test_scenes.py -k "kelp and cost"`, four runs 11:50 to 13:40:
a tick with its message 14.69, 14.93, 14.65, 14.68 ms in the middle (95 in 100 under 15.9 to 19.2). In the same job at 13:40: penguins 1.64, twenty 1.65,
deep-sea 13.50. So it is not the machine: kelp (and the deep sea) cost three times what the mend stage measured on the same code (4.58 ms, after 08:40;
no file the world reads has changed since). `test_kelp.py`: 7 passed, `test_a_step_fits_its_tick` failed for the same reason (10.5 min on the loaded machine).
Where a tick goes (thread time, 300 ticks, `kelp-5/parts.py`): the message 5.6 ms (`base.write_bodies` 4.1 for the eight species, 0.5 each; `fins.Bodies.state` 1.3),
the bodies' step 4.6 (`fins.Bodies.step`, one substep), `life.step` 2.3, the touches 0.7, the water and the stems 0.3, kelp's own steering 0.2.
All but the last are the platform's shared parts; kelp calls each once a tick. The cause of the threefold change was not found.
**What a viewer would see:** at 60 ticks a second a tick has 16.7 ms; at 14.7 of it on a shared core the world's messages come late whenever the core is
wanted by anything else, and every animal then jumps: that is "choppy". It is the first thing to put right before kelp goes live (below, "Next").
**Run 6, 20:12, the PC rebooted at 20:00 (load 4 to 5): the same test passes, middle 2.87 ms, 95 in 100 under 5.62, worst 10.12** (one run, same code).
So the afternoon's 14.7 ms was the machine, not the code: the starved shared core (Unreal importing at Idle priority beside a WSL load of 9 to 13)
made every Python thread three times slower. Nothing to change in the world. What a viewer would see as choppy is therefore the host's load, which the service
shares; with the machine at an ordinary load a tick fits five times over. `test_kelp.py` in the same quiet hour: 8 passed (3 min 11 s), the tick test with them.

## Ready for the jobs (offline, 25 Dec)

- The dry run, again before any job (11:12 to 11:31, the platform's files having moved since together.md): **clean**, 90 Custom nodes, 39 different, 0 wrong, 0 not checked, 378 wires.
- `aq_kelp.py`: `still()` now gives the water's own settings for a still (`W.cvars`: the plug-in's sea and the beams' sheet, as aq_open_water's and aq_penguins' still do;
  the together stage's script left them out, so its stills would have had a flat sea and blurred beams), and `exr=True` adds a scene-linear EXR without the tone curve for the
  HDR headroom (aq_penguins' way). Dry run of the two calls: clean.
- `<workspace>/assets/kelp/ambient.hdr` (`open_water.ambient("kelp")`, 14:32), the kelp water's own daylight from all round: kelp.json now brings it as `T_Kelp_Ambient`
  (without it the reef's blue daylight stands in, aq_open_water says).
- `kelp_engine.poses()["strip"]`: three sharks a third of a beat apart, three blue rockfish with their side fins at three moments, the seal at the top of its stroke,
  in the open water of the left TV: the motion check in the engine (a tear, a gap, a spike at a fin root). `kelp_engine spec` written again (15:24; 18 meshes, 30 maps, poses hero, strip; 21 min on the loaded machine).
- `aquarium/tools/kelp_engine_look.py`: a still beside the film's frame and a live scene's still, each with look_contrast's figures, and a crop row.

## Cost (25 Dec, after the BETA went live)

Live at 21:00 the two Lab screens ran at 26.5 to 27 frames a second (the 4060 at 96-99 %, the world never late). Measured as other scenes do: a 120-frame
clip with the engine's profile, P4000, one window at 2560 x 1440 drawn at 50 % (live's `--resolution 0.5`), laptop quality, `r.AllowOcclusionQueries 0`
as live, no animals; the median of the drawn frames after the first 12 (`GPUTime`, and the passes that moved). Same setup before and after.

| GPU ms a frame, one window | before (`kelp_c0_*`) | after (`kelp_c4_*`) | no plants at all |
|---|---|---|---|
| south TV, whole frame | 29.5 | 22.9 | 12.8 |
| north TV, whole frame | 28.0 | 19.9 | |
| south: shadow depths / base pass / velocities | 10.1 / 2.6 / 2.4 | 5.2 / 1.8 / 1.9 | 0.5 / 0.2 / 0.1 |
| north: shadow depths / base pass / velocities | 8.3 / 2.6 / 2.2 | 2.9 / 1.3 / 1.0 | |
| triangles drawn a frame (all passes, south) | 12.0 M | 6.0 M | 0.8 M |

**Where it went.** Each plant mesh was one piece for the whole forest (5.1 M triangles), so each TV drew all of it, also what only the other TV sees, and the
sun's shadow drew all of it again at every level. Two plants carried half of it: the left TV's near column at 1.7 and 1.95 m, 1.3 M triangles each,
of which the 21-degree-tall window sees about 1.6 m of a 6.6 m column. Of the 5.1 M, the left TV can ever show 1.6 M, the right 0.8 M, and 2.7 M no TV.

**What changed** (`kelp_engine.split`, `aq_kelp.dress`; kelp.json `numbers.drawn`): the plants are cut by which TV can show a triangle (within 0.40 m of its
frustum, the sway being 0.25 at most) and by distance (the detail rule's 2.5 and 6 m): 14 pieces at full detail, which the other TV's view and a shadow level
that does not cover them leave out. What no TV shows (0.68 M) is the same forest built coarsely (the far detail's blades, floats, tips and holdfasts;
`_coarse_build`), opaque (the plain material: no mask to test in the shadow's many layers): it is never in a picture, but it shades what is and Lumen
needs it. The materials, the shaders, the movement and the seen detail are as they were.

**The picture:** the same. Frames 60 and 119 of the same clip differ from before by 0.5 to 0.6 of 255 in the mean on each TV (frame 0, the first after the
warm-up, by 1.3 to 1.9 in every run, before against before as well). Nothing missing, black, pink or torn; both TVs looked at whole and in the
difference map (x4). The posed still (`kelp_cut_hero_south`, 1280 x 720) smears the near column sideways, as this stage's own still did before the cut
(`kelp_south_v1`): not from this, and the 2560 clips do not; the fish are in place.

**Tried and left:**
- The unseen part hidden in the game, casting its shadow only: 0.5 ms cheaper, but Lumen loses it and the left TV's column grew 5 % brighter (20.4 to 23.2 in its mean).
- The seen parts' shadows from the coarse copy too: 0.8 ms (south), 0.2 (north) cheaper, with single blades lit differently (p99 of the difference 5 to 10, not 2).
  Shadows cost by the pixel, not the triangle: the masked blades are drawn many layers deep in the sun's view.

**What is left, and the frame rate.** The plants still cost about 10 ms of the left TV's frame on the P4000: shadow depths (the seen blades' masked
layers), velocities and the base pass of 1.7 M full-detail triangles, and Lumen's gather. From the live run before (57.5 ms the pair on the P4000 against
27 frames a second on the 4060), the pair now comes to about 36 to 38 frames a second live: much better, not 60. Without plants the floor is 12.8 ms a window.
Further cuts would show: fewer blade sections near the glass, the seen blades' shadows from coarse or opaque stand-ins, no velocities for the plants
(TSR would smear them), coarser shadows. Not done (no look pass).

**The 20 s hitch** (live, at 45.6 and 65.6 s): nothing in the scene runs on 20 s (the world, the service's breeze, daylight and glow, the plug-in, the
engine's log). 65.6 s is the stream session's own end that night (`stream_service.log` 21:01:39: the director's dwell ran out at pts 65.5, a 3 s fade out).
Nothing is logged at 45.6 s. Not found; a source at 27 frames a second makes the page's player run dry and pause to refill (`MseLivePlayer.ts`, at most
once in 10 s, up to 1.5 s), which a faster scene should not.

## Rounds of looking

## Still wrong

## Next
