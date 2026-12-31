# Goldfish, Run 5, stage "engine": the first real pictures from Unreal

Begun 25 Dec, 11:30. State at the start: the together and mend stages done (together.md, mend.md); nothing of this view has ever run in Unreal; no job of
`goldfish` in the queue. Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/goldfish-5/engine/`.

## Jobs (at most 14, and one clip job)

| # | id | asked | what | result |
|---|---|---|---|---|
| 0 | 25-114826-goldfish | 11:48 | bring, everything | taken back at 12:11 before it ran: home-reef's bring was stopped at 10 min at 11:35 and the session took nothing after it; ours is 165 MB of glb (three meshes of 26 MB), so it is split in three |
| 1 | 25-121113-goldfish | 12:11 | bring the fish, its four paints, all the maps, grass and leaves | |
| 2 | 25-121115-goldfish | 12:11 | bring the castle tank's gravel, stones, castle | |
| 3 | 25-121117-goldfish | 12:11 | bring the stone tank's gravel, stones, pot | |
| 4 | 25-154619-goldfish | 15:46 | `bring(['_v'])`: the four paints' maps, and the four looks copied from the first fish in the project | |
| 5 | 25-154622-goldfish | 15:46 | materials: fish (and its five paints), set, leaf, gravel | |
| 6 | 25-154624-goldfish | 15:46 | empty tanks, 1280 x 720: left TV, right TV (exposure 0, the tanks' own) | |
| 7 | 25-154626-goldfish | 15:46 | the hero close (`south-close`, posed), moment a through the right TV; each then puts the plain level back (`--rest`) | |
| 8 | 25-154628-goldfish | 15:46 | the left TV as a scene-linear EXR (HDR headroom); 120 frames at 2560 x 1440 with the engine's cost profile, moment a | taken back at 17:55, not run (below) |
| 9 | 25-154630-goldfish | 15:46 | `live`: the level as the service opens it, and the materials' reach checked | |
| 10 | 25-165852-goldfish | 16:58 | the motion check: 120 frames of the tape (from 260 s) played through the left TV's close window, then the plain level back | taken back at 17:55, not run (below) |

Jobs 4 to 9 were queued at 15:46 behind the three brings, so that the first round's pictures are made even if this builder is gone when the session frees:
at 15:44 home-reef's bring (stopped by the runner at 11:35) was still importing, on its FanC with 23 meshes and about 3.3 million triangles to go, at
about 15 minutes a mesh. Every call in them ran clean in the dry runs above.

## Before the first job

- **Exposure.** aq_goldfish.py took the shared post through aq_scene (-0.75, set for open water). The shell's builder measured lamp-lit tanks too dark there and gave
  tanks their own, `aq_tank_shell.EXPOSURE` 0, through `aq_tank_shell.post(st)` after the shells (`aquarium/handover/tank-shell.md`, "For the views"). `dress` now does
  that. `level_at(screen, animals, exposure)` builds the level at another bias, to lay two side by side in one turn; a job that uses it ends with a plain `level()`.
- **HDR headroom.** aq_scene's `still` cannot write a scene-linear EXR (aq_tank_shell's can, for its own level only), so `still_exr(out, w, h)` in aq_goldfish.py is
  aq_scene's still with the EXR output and the tone curve off (as `aq_tank_shell.still(exr=True)`). The figure: `look_tone_sweep sweep EXR_DIR NAME --bias 0 --hdr`.
- **Dry run with compile** (11:38 to 11:47, 8 min of it waiting for a slot): bring, materials, level of both TVs, `level_at(..., -0.75)`, the close window with the hero,
  moment a, `still`, `still_exr`, live, leave: **clean**, 21 Custom nodes, 192 wires, every one through dxc; the fish's `lit` node NOT CHECKED (the shared
  collection's `Lamp`, which the stand-in does not make; known since the together stage).
- **The rounds tool**: `aquarium/tools/goldfish_rounds.py` (`sheet`: our stills above the film's frames and the live scenes' baselines; `measure`: look_contrast --check
  and five bands from top to bottom, as the shell's rounds tool).
- **The world's own recording in the engine** (for the motion check and the clip; the cichlid's way, read and written again here, not imported):
  `goldfish_engine tape --at T --seconds S --screen TV` writes `tape.bin` and `tape.json` (one TV's fish, 60 a second, the record as the material gets it, after 30
  frames of warm-up); `aq_goldfish.film(screen)` builds the level and puts one component a fish in it, unsaved; `clip(out, w, h, frames=...)` plays the tape while
  Movie Render Queue renders it, each frame's numbers and the last frame's, so the engine knows where every point was; `leave()` ends the play.
- **The cost** (test_scenes, `-k goldfish`, through the gate, 12:35): 8 passed; a tick with its message **1.58 ms at the middle** (limit 6.0), 95 in 100 under
  12.67, worst 14.64 (one shared machine); 9 animals, 1702 bytes.
- **The session at 12:30.** Since 11:50 every Nanite build in the session takes 260 to 370 s for 40 to 55 thousand triangles; at 09:24 the same took 1 s (adjacency
  4.7 s against 0.01 s). The build session is starved, not the meshes heavy. home-reef's bring, stopped by the runner at 11:35, was still importing at 12:28;
  the runner takes nothing until it ends.
- **Why the session is slow (13:15, read only).** `Get-Process UnrealEditor`: priority **Idle**, affinity all 20 processors. At Idle it yields to every Windows
  process at normal priority, and WSL's own (where the builders' jobs run) is one: the queue's header says Idle makes way "for Windows' programs only, not for
  WSL", which is not so. With the builders' slots full, the session's single-threaded import parts run 300 to 470 times slower than at 09:24 (adjacency 4.7 s
  against 0.01). home-reef's seahorse took 30 minutes to import. For the lead; nothing of the session was touched.
- **Less to import.** The fish's four looks (`SM_Goldfish_Ryukin_v1` .. `_v4`) are byte for byte the first mesh: `bring()` in aq_goldfish.py now copies them in
  the project (`duplicate_asset`) instead of importing them, and brings their paints only when asked for a look (`bring(['_v'])`). The queued job 1 runs this
  `bring` (its own call is unchanged). `whole()`: the cichlid's Nanite residency, for every mesh that is there; called later, once the session builds at its
  usual pace (`set_nanite_settings` may rebuild).

## Motion: what could read as choppy (offline, from the tape the engine plays)

`goldfish_rounds choppy` on `tape --at 30 --seconds 10 --screen south-screen` (5 fish, 600 frames at 60 a second, after 30 of warm-up), and the same tape read for
yaw (scratch, 13:30):
- **The world's tick** is 1/60 s; a step with its message 1.58 ms at the middle (the cost test), so no tick comes late for want of time. Every fish is sent every tick.
- **Place and turn a frame:** moves 0.04 to 0.19 cm a frame in the middle (worst 0.54), 0 to 3 "pops" in 600 frames (a step over four times its neighbours'
  median and over 0.05 cm), none in the turns. Turns are smooth ramps: the fastest 8 to 11 degrees a frame for three or four frames (a quarter turn in about
  a third of a second; the film's take 0.5 to 0.9 s).
- **The fish's own numbers** (mouth, tail swing, trail, opening, sail, the cloth's twenty, the top fin's three): their step-to-step change reverses sign in
  0 to 7 % of frames, under the platform's 10 to 20 % mark for chatter. They change by more than two bytes a frame in a third of frames: that is real
  movement (the mouth at 2.5 a second, the cloth), not the bytes' steps.
- **A buzz to look for in the engine:** the slow fish's yaw wobbles at 1.1 to 1.7 Hz (rms 3 to 6.5 degrees: turning and rocking while browsing); the one fish
  that cruises (11 cm/s, tail 3.3 beats a second) swings its yaw at **4.9 Hz, rms 5.4 degrees** while it travels. Not seen yet beside the film.
- **The engine's in-between** (the plug-in's blend of two records) and the previous positions: only an engine clip shows them.
- **The clip's seconds** (`goldfish_engine scan --minutes 5 --seconds 12 --close south-close`, seed 1): three fish inside the left TV's close window and within
  30 cm of the glass for all twelve seconds from 260.5 s (on average 1.5 fish in it over five minutes). `tape --at 260.5 --seconds 12` is the tape now
  (750 frames, 5 fish); `choppy` on it reads as the first: moves 0.03 to 0.10 cm a frame in the middle, turns smooth ramps (worst 11 degrees a frame), the
  one fish that goes fast (tail 3.7 a second) is the one to watch for a buzz.

## Where it stands at 18:00, and why no picture

**No job of this view has run.** The session took no job from 11:35 (when the runner stopped home-reef's bring at ten minutes) to the end of this stage: that
bring went on importing inside the session, one mesh after another, at 10 to 40 minutes a mesh (RubbleA, 146k triangles, 34 minutes; at 09:24 a 39k mesh's
Nanite build took 1 s, at 11:50 a 41k one 264 s). At 17:47 it was on RubbleC with about 2.4 million triangles to go: about nine hours more at that pace, and
after it deep-sea's, the tank shell's and home-reef's next jobs come before ours. The process stays at Idle priority (read at 13:15 and 17:47) and so yields
to WSL's builders; nothing of the session was touched by me.

**Left in the queue, in order:** jobs 1 to 7 and 9 (the brings, the looks, materials, both empty TVs, the hero close and moment a, `live`). They make round 1's
pictures whenever the session gets to them. **Taken back at 17:55:** job 8 (the EXR and a 120-frame clip at 2560 x 1440) and job 10 (the 120-frame motion clip):
at this pace a clip is the job most likely to overrun and leave Unreal playing a render, after which the session must be started again by the lead. They are
the next stage's to queue once the pace is known (the exact lines are in `aquarium/handover/goldfish.md`, "Next: in the engine").

**What this stage did not do** (all needs the engine): any still, any round of looking, light and tone figures, the HDR headroom, the motion check in the engine,
the GPU time, the chooser still, the clip and the card. The view is not fit to be put in the app: nobody has seen it in Unreal.

**What it did:** aq_goldfish.py takes the tanks' own exposure (0) through `aq_tank_shell.post`; `level_at` for an exposure beside it; `still_exr` for the HDR
figure; `bring` that copies the fish's four looks in the project instead of importing them; `whole()` (Nanite meshes whole in memory); `film`, `clip` and the
`Play` of the world's own tape; `goldfish_engine tape` and `scan`; `goldfish_rounds` (sheets beside the film and the live scenes, the platform's figures, the
tape's choppiness); `goldfish_props export-set FINE` (the set's meshes coarser, a fallback not used: it would cut detail the owner already found low, for a
pace that is the session's priority's fault, not our meshes'). Every call dry-run clean with compile (21 Custom nodes, 192 wires); test_goldfish 16 passed;
test_scenes `-k goldfish` 8 passed, the cost 1.58 ms a tick at the middle (limit 6.0).

## The next stage does first

1. `$PY list` (`PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"`): whether jobs 1 to 7 and 9 ran, and how long each took. If they did not,
   do not queue more: wait, or ask the keeper whether the session's priority was changed.
2. Round 1 from their pictures: `goldfish_rounds sheet` and `measure` (goldfish.md, "Next: in the engine", 1). Beside the film AND the live scenes, every round.
3. Then the EXR and the cost clip (job 8's two lines), the motion clip (job 10's line), and on from there.

## How to run (this stage's tools)

    CPU="aquarium/tools/builder_cpu.sh python -m"
    $CPU aquarium.tools.unreal_dry aq_goldfish "bring(['Ryukin','Grass','Leaves','T_Goldfish_Gravel'])" "bring(['_v'])" "whole()" "materials()" "level('south-screen','none')" \
        "level_at('north-screen','none',-0.75)" "level('south-close','hero')" "still(TMP)" "still_exr(TMP)" "film('south-close')" "clip(TMP, 1280, 720, frames=60)" "live()" "leave()" --compile
    $CPU aquarium.tools.goldfish_engine scan --minutes 5 --seconds 12 --close south-close     # which seconds a clip through a close window shows most
    $CPU aquarium.tools.goldfish_engine tape --at 260.5 --seconds 12 --screen south-screen     # the tape film() and clip() play (never while a queued job reads it)
    $CPU aquarium.tools.goldfish_rounds choppy                                                   # the tape's steps, turns, pops, beats
    $CPU aquarium.tools.goldfish_rounds sheet OUT.jpg STILL ... --film 5:03.0,5:48.0,w1:00 --live reef,bigtank_l --cols 3
    $CPU aquarium.tools.goldfish_rounds measure STILL ...                                        # look_contrast --check and five bands, top to bottom
    $CPU aquarium.tools.goldfish_props export-set 2                                              # only if the set must be lighter to import (not used)

Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/goldfish-5/engine/` (base.jpg: the film's frames beside the live scenes and the cichlid as the owner saw it;
the logs of every gated job).

The live scenes' figures, for the rounds (`goldfish_rounds measure`, 1-99 stops / local / darkest 1% / middle sRGB): reef 6.47 / 0.86 / 0.0084 / 38,151,195;
big tank left 4.47 / 0.54 / 0.0318; jellies left 7.29 / 0.97 / 0.0018; open ocean left 5.00 / 0.47 / 0.0242; the cichlid as the owner saw it 14.62 / 2.02 /
0.0000 / 0,3,20 (these baselines are from before the look's patch).

## Run 6, 25 Dec 20:12: after the PC's reboot, stopped at once

- Windows booted at 20:07. At 20:12 no `UnrealEditor` process and no `unreal_jobs run` runner; `/tmp/aquarium-unreal.lock` gone. Both are the reef's lead's to
  start; I touched neither.
- `unreal_jobs list` at 20:12: the last job of any scene ran at 11:35 (home-reef's stopped bring, 25-110544); 13 jobs wait, ours 25-121113, -121115,
  -121117, 25-154619, -154622, -154624, -154626, -154630 among them, unchanged and still right (nothing they read was edited since; the tape
  `<workspace>/assets/goldfish/tape.*` of 16:55 and every glb survived the reboot). No job added, none dropped.
- By the brief's rule (no job of any scene for 90 minutes while jobs wait) this run stopped here, with no Unreal step and no new offline work.
- Lost in the reboot: the scratch folder `/tmp/claude-1000/s/881950641706/scratchpad/goldfish-5/` (base.jpg and the gated jobs' logs). Nothing queued reads it;
  `goldfish_rounds sheet` makes base.jpg again.
- The next stage starts exactly as "The next stage does first" above says, once the lead has the session and its runner going again.

**Where it stands (25 Dec, 20:45): fit for the app as BETA.** Jobs 1-7 and 9 ran clean 20:17-20:29 (brings, looks, materials, empty TVs, hero, moment a north, live ready); 25-203206 (20:44, clean) added moment a through the left TV for the chooser (`<workspace>/review/goldfish-v1/chooser.jpg`). Stills checked for breakage only, none found. Publish list and map: `goldfish.yaml`'s comment. Jobs 8 and 10 (EXR/cost, motion) not queued: no judging rounds for BETA (owner, 25 Dec 20:40).
