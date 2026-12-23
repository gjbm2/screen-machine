# Resume the reef (written 23 Dec 2026, 23:00, before the owner's window was reloaded)

The lead session was "Acquarium core devtest deployment". Its builders were stopped with it. Each was asked to leave a `RESUME.md` in
`aquarium/handover/wip/<area>/`. The scripts named below are copies in `wip/lead/` (they came from
`/tmp/claude-1000/s/275215689325/scratchpad`, and have that path inside).

## Live now
- Slot `Live_b` (published 22:49): the new sea, the surface at y 2.0, the new hours of light, on the OLD reef. `publish --back` returns to `Live_a`.
- Measured on a clear RTX 4060, both windows (`direct.py`): about 45 fps each, GPU 19.4 ms, render thread 20 ms, world p99 13 ms, 6.3 of 8.2 GB used.
- On this reef no visitor finds a way through under the lower surface: no schools, shark or ray until the new reef is in.
- The Lab is on Gallery, picked on the Room page at 22:30. Leave it so. `direct.py <tag> <seconds>` looks at both windows without the Lab.
- GPU 0 must be clear of other jobs when measuring: with the log fire's tests on it the aquarium fell to 0.7 fps. The fireplace session says
  that its jobs there now stop when a Lab screen goes live.

## Next, in order
1. **The sandy reef.** Draft `scene_next` in the workspace, committed as 004b47380. At 22:58 its import was running in the shared Unreal session
   (`hold.sh` holds `/tmp/aquarium-unreal.lock`; steps in `wip/lead/hold/`). At 23:03 it had read 67 of 177 files, with no failure. Exact commands: `wip/look/RESUME.md`. Then materials, level, a still per window, two-view timing, memory.
   The project may be half way between two reefs: do NOT publish until the level is built and both stills have been looked at (the wrong pairing
   gives near-white corals). Then `python -m aquarium.tools.publish --no-restart` holding the lock, `scripts/ctl restart aquarium`, `direct.py`.
   Swimming and night are tested on it: nothing that should stop it. About 40% surface and 12 to 14% open sand per window.
2. **Light:** low sun, midnight and afternoon on the new beams; then the animals' shadows on the sand (the owner asked; on in the code, unproven).
3. **Schools:** rivers of 120 to 1,000 fish; the crash is fixed, the full tests on `scene_next` were running at 22:55. Not in the live files yet.
4. **Anemones** (approved offline; hooks in brain/sim/runner not committed; reef life edits brain.py first), **reef life** (fish living with
   particular corals, six behaviours approved, clip still to be looked at), **bending bodies** (needs a plug-in build).
5. **Breeze:** one setting, 0 to 1 plus Auto, through the control link's cvar op to sm.Sea.*; surge and snow follow it mildly. Owner asked for it.
6. **Fishing boat:** offline water clip first; the owner judges it beside real footage before anything goes in.
7. **Scene switch** (the jellyfish session's patch): commit and restart for it alone, after the new reef has been steady for half an hour.
   That session waits for a message. The big tank session uses the Unreal session under the lock, a few minutes at a time.
8. Then: what costs most in Unreal's render thread with two views; a Spectre card for the aquarium service.

## Promised to the owner
- Pictures of both windows are looked at before anything goes live; nothing is published that is noticeably slower.
- The list of possible small new animals comes to the owner before any is built.
- A builder's restart must not interrupt a Lab screen that is showing the aquarium without a word first.

- Breeze: `wip/breeze/runner.patch` (set_swell) is agreed in principle; apply it after the scene switch and the anemones have been in runner.py.
- Order in brain.py, changed: the anemones go FIRST. Reef life (`wip/life/`) is not ready: no clip of the newest version, no before/after numbers, behaviours 4 to 6 never run, no list of new animals yet.
- Trevally on the draft reef were once refused ("no clear way through"): the schools builder should look.

## The builders: eight, all stopped at 23:03 on 23 Dec (no workflows)
None can be woken after the reload. To restart one: start a new builder with its `RESUME.md` as the brief, plus `WORKING_ON_PC22.md`.

| Builder | How far | Notes and output |
|---|---|---|
| Sea surface, Breeze | sea live; Breeze: the service half committed (18d2759d3), three patches not applied, plug-in part never compiled | `wip/breeze/RESUME.md` |
| Reef look and layout | layout built as files; import running; materials, level and stills to do | `wip/look/RESUME.md`; `uncompiled.patch` and two shaders there are a copy of the uncommitted files in the tree |
| Schools, hunt, visitors | saved as a patch, NOT safe to put live: the shark finds no route through the right window alone, and alarms no fish of the 1,000; most tests not run on the last code; 5.2 ms a tick, p99 25 ms against a target of 10 | `wip/schools/RESUME.md` |
| Swimming and simulation speed | done and live; two tests to rerun on a quiet PC | `wip/swimming/RESUME.md` |
| Day, night, shadows | light live; the hours on the new beams to look at; the shadow test written, never run; soak never run on real Unreal | `wip/light/RESUME.md` |
| Anemones | approved offline; hooks for the world saved, not applied | `wip/anemones/RESUME.md` |
| Fishing boat | clip stopped at about 125 of 720 frames; the same line carries on from there (delete the last frame first); nobody has seen it move yet | `wip/boat/RESUME.md` |
| Reef life | six behaviours; newest version not filmed, 4 to 6 never run | `wip/life/RESUME.md` |

**Still running at 23:05, on purpose:** the reef's import (pids 494245, 521102, 521431, 521433), which ends by itself and starts nothing else. If the reload cut it off, run it again: it takes only what has changed.
Unreal's build session stays open on the P4000. The live aquarium service (screen `sm-aquarium`) is not part of this session and carries on.
