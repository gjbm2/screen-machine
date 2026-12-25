# Terrarium, Run 5, stage "engine": the first real pictures from Unreal

Begun 25 Dec, 13:05. State at the start: the mend and together stages done (`mend.md`, `together.md`): the Unreal script, five shaders, their offline proof,
the export and a clean dry run. Nothing of this view had ever been imported (no `/Game/Aquarium/Terrarium/` row in `unreal/imported.json`), no job of
`terrarium` had ever run, and nobody had begun this stage (no `engine.md`). Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/terrarium-5/engine/`.

The queue at 13:10: nine jobs of other scenes waiting (kelp, deep-sea, penguins, tank-shell, home-reef, goldfish x3, planted), none running; the last job to
run was home-reef's `bring`, stopped at 10 min at 11:35. goldfish's note: since 11:50 every Nanite build in the session takes 260 to 370 s.

## Before the first job

- **Exposure.** `dress()` now calls `aq_tank_shell.post(st, EXPOSURE)` after the shells, `EXPOSURE` = `aq_tank_shell.EXPOSURE` (0): the tanks' own, as
  tank-shell.md "For the views" says; without it aq_scene added open water's -0.75. Not a Film* value.
- **HDR headroom.** `still_exr(out, w, h)`: aq_scene's still written as a scene-linear EXR with the tone curve off (Scene.still writes PNGs only).
- **bring in parts.** 275 MB to import (meshes about 100 MB: moss 24 + 18, plants 12 + 11, log 6.5; maps 175 MB). goldfish and planted split theirs; so do I.
- **Pre-flight, one gated job, 13:19 to 13:39** (`engine/pre1.sh`): `terrarium_engine record` (tank_shell.json, terrarium.json: 23 meshes, 46 maps), `moments --at 40,70 --seed 2`
  from today's world (the mend stage's turtles; 44 animals each), `scene_glb.refresh`, and `unreal_dry aq_terrarium "aq_tank_shell.materials()" "bring()" "materials()"
  "level('south-screen')" "level('north-screen', 'a')" "still(TMP)" "still_exr(TMP)" "live()" "leave()" --compile`: **clean, 56 Custom nodes (44 different), 527 wires,
  0 wrong, 0 not checked.**
- **The world's recording in the engine** (for the motion check and the clip): `terrarium_engine tape --at T --seconds S --seed N --screen TV [--ask turtle_climb]`
  writes `tape.bin`, `tape.json` (one TV's animals, 60 a second, the record as the material gets it, after 30 frames of warm-up) and points.exr from its first
  frame; `aquarium/unreal/Python/aq_terrarium_play.py`: `film(screen)` builds the level and one moving component an animal (the boa in MI_Terrarium_BoaStill),
  unsaved; `clip(out, w, h, frames=...)` plays the tape under Movie Render Queue with each frame's numbers and the last frame's. planted's way, written again here.
  Tape at 14:20: `tape --at 113 --seconds 12 --seed 4 --screen north-screen` (the right TV, 750 frames, 28 animals, 56 numbers each). Chosen by `engine/scan.py`: in
  450 s of seeds 1, 2 and 4, unasked, only one turtle went half out of the water on its way to bask, seed 4's turtle 5 on the right TV, 114 to 124 s. `tape` writes
  points.exr only for the left TV (the boa's), since the boa's still material imports it. `unreal_dry aq_terrarium_play "film('north-screen')" "clip(TMP, 640, 360,
  frames=60)" "leave()"`: clean.
- **The rounds tool:** `aquarium/tools/terrarium_rounds.py` (`sheet`: our stills beside the film's frames and the live scenes'; `measure`: look_contrast --check and
  five bands' median luminance from top to bottom).

## Jobs (at most 14, and one clip job)

**The session (14:10):** the runner has taken no job since 11:35, when it stopped home-reef's `bring` at 10 min; it then waits until the session answers its Python call,
and it has not. The editor (pid 7320, started 04:34) is there and "responding" to Windows, but nearly idle: 0.8 s of processor in 30 s (Get-Process, read only).
Nine jobs wait (kelp, deep-sea, tank-shell, home-reef, goldfish x3, planted, ours). Starting or restarting the session is the reef's lead's; I wait and work offline.
**16:27: still silent** (no new line in `logs/aquarium_jobs.log` since 12:36; the editor used 154 s of processor between 14:09 and 16:27, the same pid). By the brief
("if it is down or hung, stop, and say so"), the Unreal part of the stage stops here. Job 1 is taken back, so that it cannot run unattended on a degraded session
(1.1 million triangles of Nanite builds at 5 minutes per 50 thousand would be stopped at 10 minutes and leave the queue waiting again, as home-reef's did).
Our meshes, triangles (`engine/tris.py`): the left TV's set 1.11 million (plants 275k, moss 241k, log 185k, wall 142k, litter 94k, ground 91k, rocks 46k, limbs 36k),
the right's 0.97 million, the turtle 93k, a frog 68k, the boa 47k, the fish 39 to 44k. goldfish measured Nanite builds in this session at 260 to 370 s per 40 to 55
thousand triangles since 11:50 (1 s at 09:24): job 1 fits its five minutes on a healthy session only.

| # | id | asked | what | result |
|---|---|---|---|---|
| 1 | 25-133952-terrarium | 13:39 | bring the left TV's set: its 8 meshes (log, ground, litter, limbs, rocks, wall, plants, moss) and their maps | **never ran**: taken back at 16:27, the session silent for five hours (below) |

**Run 6 (25 Dec, 20:12, after the PC was physically rebooted at about 20:00).** /tmp went (the run 5 scratch: pre1.sh, scan.py, prof.py and the rest);
the workspace kept tank_shell.json, terrarium.json (13:32), moments.json (13:26), points.exr, tape.bin and tape.json (14:01) and every mesh and map. No file of this
view, nor aq_scene, aq_tank_shell or scene_still, changed after the 13:19 dry run, so it still holds. At 20:12 neither UnrealEditor (tasklist) nor the runner
(`unreal_jobs run`) was up; the last job was still home-reef's, stopped at 11:35, and 13 jobs of other scenes waited. Job 1 queued again at 20:13 (25-201314-terrarium),
to run on the fresh session whenever the lead starts it.

| # | id | asked | what | result |
|---|---|---|---|---|
| 1 | 25-201314-terrarium | 20:13 | bring1: the left TV's set (`bring(['_South','Terrarium_Log', bark, leaves, litter, moss, stone maps])`) | ok, 1.4 min (20:31): 8 meshes, 24 maps |
| 2 | 25-203209-terrarium | 20:32 | bring2: the rest (`--steps bring`) | ok, 2.5 min (20:47): all 23 meshes, 46 maps in |
| 3 | 25-203209-terrarium-2 | 20:32 | `materials(['set'])`, `level('south-screen')`, still `terrarium_b1_empty_south` | the set's materials built; the level then FAILED, by design: it checks every animal's material, built by job 4. No still; job 5 covers it |
| 4 | 25-203210-terrarium | 20:32 | `materials(['turtle','frog','boa','fish','instances'])` | ok, 1.2 min (20:49), nothing failed to compile |
| 5 | 25-203210-terrarium-2 | 20:32 | stills `terrarium_b1_south` (`level('south-screen','a')`) and `terrarium_b1_north` (`level('north-screen','a')`), rest `level('south-screen')` | ok, 0.9 min (20:51): `renders/unreal/terrarium_b1_south/0000.png`, `terrarium_b1_north/0000.png` |
| 6 | 25-203210-terrarium-3 | 20:32 | `live` | ok, 0.1 min (20:51): "live: ready", every species' material may move far enough |

Run 6's brief (owner, 25 Dec 20:40): into the app as BETA; the stills are looked at for breakage only, no rounds of judging.

**Where it stands (25 Dec, 20:52): READY for the app as BETA.** Everything brought, every material built, both TVs' levels and stills, `live` ready; the level on disk is the service's (`level('south-screen')`, no animals). Both stills looked at for breakage only: set, tanks, water and animals all there, no black, pink or torn meshes. Chooser: `<workspace>/review/terrarium-v1/chooser.jpg` (the south still). Record with the publish list: `terrarium.yaml`. Nothing judged against film.

## Rounds of looking

None: no picture came from Unreal. The rounds tool, the film's frames and the live scenes' stills are ready (`terrarium_rounds sheet`).

## Light and tone (look_contrast --check, headroom)

Not measured: no still. Each still goes through `terrarium_rounds measure NAME` (look_contrast --check and five bands) and its EXR through
`look_tone_sweep sweep EXR_DIR NAME --bias 0 --hdr` (headroom about 2.5 to 3 for a lamp-lit view). The exposure is the tanks' 0 (`aq_tank_shell.EXPOSURE`).

## Motion in the engine

**What the engine is sent, frame by frame, before any engine** (the tape: the right TV, seed 4, 112.5 to 125 s, 720 frames at 60 a second; `engine/chop.py`, `engine/jitter.py`).
"Choppy" can come from the world's tick, the record's resolution, or the engine's in-between; these are the first two.
- **The tick:** 60 a second for every kind (base.World's DT), the turtles in six sub-steps of it. Nothing is sent at a lower rate: the fish's looks and wishes are
  worked out 30 a second (`life.step` every other tick, 15 looks a second each), but their bodies and fins move every tick.
- **The turtles are smooth.** Each frame's turn lies a median 0.006 degrees (95 in 100 under 0.061) off the middle of the frames either side; place 0.013 mm (0.108).
  Their legs' numbers (x[3..38], signed bytes) stay the same for about 70 % of frames and then move one step: a step is 1/127 of 1.25 legs, under a millimetre on a
  27 cm turtle, about a pixel on the TV. Not choppy; a slow leg moves in pixel steps.
- **The fish have a small 30 Hz zigzag in their turn** (the change of turn reverses on 47 % of frames: fins.py's reflexes at one sub-step a tick): a median 0.1 (silver
  dollars) to 0.2 (tetras) degrees off the neighbours' middle, 0.8 and 1.2 at the 95th percentile; their place 0.05 and 0.04 mm. Under a millimetre at a silver dollar's
  nose: a shimmer at most, not a chop. The biggest frames (a tetra's 37 degrees a frame) are darts, which real tetras make.
- The frogs: a hop is 0.2 s of real movement between long sits; nothing to say until it is seen in the engine.

## The cost

**Where a step goes** (`engine/prof.py`, one gated process, seed 3, 2400 steps after 600, thread time, 13:45): **a step 8.29 ms mean** (even ticks 6.61, odd 9.96: `life.step`
runs every other tick), **and its message 3.49 ms**: the test (`test_scenes.test_its_cost`, the median of step + message over 900 ticks) sees about 11.8 against 6.0.
By part, ms a step: the fish 3.76 (fins' `b.step` 1.57, `life.step` 1.34, solids' `felt.press` 0.36), the turtles 3.68 (their kernel `_live` x6 1.29, swim.py's
`Swim.step` x6 0.98, `_think` 0.29, `_feet` 0.12, the rest of `tick` in Python about 0.9), the frogs 0.31, `_as_solids` 0.24, the boa 0.01.
The message (cProfile, `engine/prof2.py`): five `base.write_bodies` calls (turtle, boa, two fish, frog) are most of it, numpy's overhead on arrays of 1 to 30 rows
(`broadcast_to` 35 times, `nan_to_num` 6 times a message), and the boa's line for the SHAPE rows about 0.5 ms.
So most of the time is shared parts (fins, life, solids, swim, base's writer) times what this view holds: two tanks, six turtles of six sub-steps each, about 35 fish.

**But those means are mostly the machine, measured with a control (13:55 to 14:05, same gate, alternating jobs):**
- The world (`engine/dist.py`, seed 3, 2400 ticks after 600): step + message **p5 3.35 ms, p25 14.22, median 15.08**, mean 13.48; in two humps: 437 ticks of 2 to 6 ms,
  1,963 of 10 to 40 ms, none between 6 and 10. The clock and the thread time agree to 0.01 ms, and the extra lands in the step or in the message alike (the step's p25 2.49
  and median 13.07; the message's median 1.32 and p75 11.99).
- **The control** (`engine/control.py`): a fixed Python loop of about 3 ms timed exactly as the test times a step: **p5 2.65, p25 3.01, median 13.84**; 889 turns of 2 to
  5 ms, 1,510 of 10 to 20. The same extra 11 to 12 ms on most turns, in code that does nothing but add.
- So a whole Windows time slice (about 11 to 15 ms) is taken from the Linux VM's processor on most turns and counted as the thread's own time (`/proc/stat` shows no
  steal under WSL). planted's builder found the same at 12:47. **This view's own cost is the lower hump: about 3.4 ms a tick with its message** (2.0 to 2.5 the step,
  1.1 to 1.3 the message). The test, as it is, cannot be green on this machine while it is this busy, for any scene whose median turn is preempted; nothing was loosened.
- Not changed in the world: with every turtle never asleep at once (4 minutes of seed 3: 3.6 of 6 awake on average, never 0; `engine/asleep.py`) there was no
  saving to make that changes nothing, and the real cost does not need one.

**The GPU time per window**: see "Cost" below.

## Cost (the drawing, 25 Dec 21:00 to 21:35)

Live as BETA it ran 23 to 23.5 fps on the Lab's two windows where goldfish and planted ran 44 to 47; the world was never late, so the cost was the drawing.
**Every figure: GPU ms a frame, the P4000, one window 2560 x 1440 at 60 %, 120 frames with `cost=True`, moment `a`, the median of the frames that drew the scene
after 20** (`scene_still ... --cost --steps level,still --call "level=level('<tv>', 'a')" --call "still=still({out}, {w}, {h}, frames=120, cost=True)"`; reader
`python3 aquarium/handover/wip/terrarium/cost_read.py <renders>/unreal/<name>/cost.csv ...`). The same base clip three times read 62.4 to 62.7; goldfish's control before and after, 33.56 and 33.55.

| | south | north | goldfish (same shell) |
|---|---|---|---|
| before (`terrarium_c0_*`) | 62.4 | 63.1 | 33.6 south, 32.4 north |
| set's squash baked into its meshes (`c1`) | 44.5 | 47.0 | |
| turtle 93k -> 57k faces (`c2`, now) | **42.6** | **44.7** | |

Where it went (`cost_probe` in aq_terrarium.py: changes the open level in memory only, then the same clip):
- **ShadowDepths 24.4 -> 5.7.** The set's materials carried the water's squash as a world position offset. It never changes, but any offset makes the virtual
  shadow maps draw the whole set again into every shadowing lamp every frame (goldfish squashes its set by the instance's size, so it never paid). Marking the set
  RIGID for the shadow cache saved the same 17 ms but lightened one shadow under the log (+11 % on a 130 x 60 patch: the cached pages lose the squash), so
  instead the squash is baked into the 14 set meshes' points (`terrarium_export.squash`, the shader's own sum, normals unchanged; the north moss has nothing
  under water) and the set materials have no offset. Picture: the same by eye; 0.7 % of pixels move more than 8 levels at half size, all specular sparkle
  from Unreal's tangents under the water; mean level unchanged.
- **The animals' shadows**: turtles 3.9 (south) / 4.4 (north), the boa about 1.9 (its 200 cm movement bound puts it in every lamp's map), frogs about 0.6, fish
  0.2 to 0.8. The turtle was 93k faces, non-Nanite (5 UV sets), finer than the window's pixels: carapace 192 x 46 -> 128 x 30 (its dome is smooth, the plates
  are in the map), head 104 -> 64 along (128 round kept for the mouth), legs 40 -> 24 round, sock and neck a third fewer. 57k faces; crops of three turtles at
  full size look the same; test_terrarium's no_leg_disappears and nothing_goes_through_anything pass.
- **Lights 16.7 (goldfish 9.3), ShadowProjection 2.1: the shell's lamps, not changed here.** Without lamp shadows Lights is 3.7: about 13 ms is the soft
  shadows of the 8 shadowing rect lamps (4 a tank). Of that, **the other TV's lamps cost 4.9 ms a window and add nothing to its picture** (`far`: pixel for pixel
  the same): their radius (375 cm) reaches across. From each camera its own lamps are at most 244 cm away and the other tank's at least 400, so a lamp
  `max_draw_distance` of about 320 would drop them; not done, because live draws both windows as two view families of one scene and whether Lumen's shared
  surface cache then lights the other tank without its lamps cannot be tried from a still. The light functions cost 2.0. The soft shadows' ray count
  (`r.Shadow.Virtual.SMRT.RayCountLocal`, `SamplesPerRayLocal`) is aq_quality's, not a scene's to set. Goldfish pays the same kinds.
- The rest is the floor every tank view pays: TSR 3.0, Unaccounted 2.9, Lumen 2.8, Nanite 3.1, post 0.7, the sea's 0.8, the editor's Slate 0.4 (not live).

**The lamps' reach, done 21:40 to 21:50 (the lead's ask):** `aq_tank_shell.reach()` gives every shell lamp a max draw distance from the record: halfway
between the farthest camera of its own tank and the nearest camera of the other (a camera belongs to the tank whose middle it is nearest), fading over the outer
quarter of that gap; none with one tank or a gap under 40 cm. Caps 271 to 402 cm, fades 15 to 85 (goldfish's and planted's side strips have the smallest gap,
254 vs 313). Same setup, controls on the old code just before: terrarium south 42.3 -> **37.6** (cap off in memory in the same job 42.4), north 44.8 -> **40.2**
(44.7); goldfish south 33.6 -> 32.4, north 32.4 -> 31.1. Stills with the cap on and off match to run-to-run noise (0.002 to 0.005 % of pixels over 8 levels,
as two unchanged goldfish runs). The lead checks the shared Lumen cache live with both windows open before it stays.

**The soft shadows' rays, measured only (21:52 to 22:15, the lead sets the value; nothing changed in aq_quality or the env):** today's (laptop, sg.ShadowQuality 2,
the engine's `[ShadowQuality@2]`) is `r.Shadow.Virtual.SMRT.RayCountLocal` 4, `SamplesPerRayLocal` 4. Same setup with the cap on, `still(..., cvars=...)`, 4x4 first and
last as the control (they agree to 0.03 ms):

| RayCount x Samples | terrarium S | terrarium N | goldfish S | goldfish N |
|---|---|---|---|---|
| 4 x 4 (today) | 37.6 | 40.2 | 32.4 | 31.1 |
| 4 x 2 | 34.9 | 37.2 | 31.0 | 29.7 |
| 2 x 4 | 34.6 | 36.7 | 30.4 | 29.2 |
| 2 x 2 | 32.8 | 34.9 | 29.7 | 28.5 |
| 1 x 2 | 31.3 | 33.4 | 28.8 | 27.7 |

Crops of the softest edges, each setting under the other: `<renders>/unreal/smrt_crops/*.png`; stills `<renders>/unreal/<scene>_smrt_<tv>_<R>x<S>_<n>/0119.png`.
By eye 4x2, 2x4 and 2x2 look like 4x4; 1x2 makes shadows harder and darker (goldfish's gravel most). These are still clips that converge over 120
frames: how much noise a moving shadow shows at fewer rays is not in them.

**Live, expected, not measured** (no publish or restart here): goldfish 33.6 ms ran about 45 fps and the terrarium 62.4 ran 23, so 42.6 / 44.7 should be about
33 to 35 fps. Not 60: past this the cost is the shell's lamps (above) and the platform's floor (about 17 ms), which goldfish also pays and which also keeps it at 45.

Rebuilt (jobs 25-211755, -211756, -213141, -213418): the 14 set meshes and SM_Terrarium_Turtle, M_Terrarium_Set and _SetThin with their instances, the level,
`live` ready. Stills `terrarium_c2_south`, `terrarium_c2_north` (2560 x 1440, frame 119): nothing missing, black, pink or torn. The old glbs:
`/tmp/claude-1000/s/881950641706/scratchpad/terr-cost/glb-before/`.

## What is still wrong

- **Nothing of this view has been seen in Unreal.** Light, tone, the materials (wet, glossy, the moss and stone that may read as felt or plastic), the set's dark colours
  and GAIN 1, the lamps' power, the boa's points texture, the frogs at a size where their legs show: all unjudged. No still, no chooser picture, no card.
- `test_scenes`' cost test for this view is red on this machine (median 15 ms), though the view's own cost is about 3.4 ms a tick with its message; a fixed loop shows
  the machine adds the same.
- From the last stage, unchanged: a turtle on another's back can slide off sideways and lie on its back in the water for about 1.5 s; swimmers cruise at about 8 cm/s
  (the note's 10 to 20); a lurch of about 2 degrees when a hand lets go at the log's edge; a possible crease inside a tightly bent knee.

## What the next stage should do first

1. Look at `logs/aquarium_jobs.log` and `unreal_jobs list`: the session must answer again (a restart by the reef's lead) before anything else.
2. If the world changed since 13:30, `terrarium_engine record` and `moments --at 40,70 --seed 2` again, then the dry run (pre1.sh's lines).
3. The job lines in `aquarium/handover/terrarium.md`, "Run 5, stage engine": bring in two parts, then the empty left TV (materials set, level, still), then the
   animals' materials, then the hero still with its EXR. Judge each beside `film:6` and the live scenes (`terrarium_rounds sheet ... film:6 reef bigtank`).
4. The motion check and the clip from the tape that is ready (the right TV, seed 4 from 112.5 s): `aq_terrarium_play` `film('north-screen')`, `clip(...)`.
