# Planted tank, Run 5, stage "engine" (25 Dec, begun 12:10; carried on as run 6 from 20:12)

**25 Dec 20:44: READY AS BETA.** Everything brought (jobs 25-124636, 25-202149, 25-203152 and -2), materials (25-203158), both TVs' levels, stills and `live` ready (25-203158-2); record and poses taken again at 20:33 from the 20:22 scene. Stills `renders/unreal/planted_r1_hand/0000.png` (south), `planted_r1_a_north/0000.png`; chooser `review/planted-v1/chooser.jpg`. Looked at for breakage only: none. Publish list in planted.yaml (Planted and TankShell). No look rounds, no clip.

**Run 6, 20:12.** The PC was rebooted at about 20:00 (everything in /tmp went, the work folder below with it: its sheets, `round.sh`, `prof2.py`). At 20:12
no runner and no UnrealEditor were up; starting them is the reef lead's. Job 1 still waits and is still right (its fish, twigs, leaf and maps unchanged since
09:27; only the green tank's meshes changed, and they are a later job). From now on this stage's pictures live in the workspace, not in /tmp:
`<workspace>/assets/planted/engine/` (film frames in `ref/`, each round in its own folder). The round script is now in the repo:
`python -m aquarium.tools.planted_engine_sheet round TAG SOUTH.png NORTH.png`.

**State, 25 Dec 14:30: stopped, blocked on the build session; no picture from Unreal yet.** Begun from nothing (no earlier engine note, no planted job had ever run
in the queue, no planted render). From 11:35 no job of any scene has run: the runner sends the session a command (`push_cmd.py 60` through `rc_client.py`) every
minute and the session never answers, while UnrealEditor (pid 7320, up since 04:34) stands idle and "Responding" to Windows (0.4 processor-seconds in 20 s at
14:15). The last line of `logs/aquarium_jobs.log` is home-reef's bring stopped at 11:35. Restarting the session is the reef lead's alone; by the brief this
stage stops there. Everything that could be done without the engine is done (below), and job 1 waits in the queue.
Work folder: `/tmp/claude-1000/s/881950641706/scratchpad/planted-5/engine/`. At most 14 jobs, plus one clip job.

## Where it stood at 12:10

- The together stage finished the offline side (together.md): `aq_planted.py`, the meshes and maps (exported 09:27), the import spec and shell record (08:49), the poses (08:49), dxc and dry runs clean (09:31, 09:41).
- The world changed after the poses (planted.py 09:58, planted_tetra.py 11:20), so the record and poses are written again before the first job.
- The queue: eight jobs of other scenes waiting, none running; home-reef's `bring` was stopped at 10 min (11:05). The machine at load 13.
- The meshes are about 100 MB of glb (wood 32 MB, stems 13.6, moss 9.4, carpet 9.2), so `bring` goes in parts.

## Before the first job (12:20 to 12:56)

- `aq_planted.dress()` now calls `aq_tank_shell.post(st)` after the shells: the tanks' own exposure (`aq_tank_shell.EXPOSURE`, 0), as tank-shell.md "For the views"
  says and as goldfish does. Without it aq_scene added the open-water post at -0.75 (the shell's round 7: a bar tank at -0.75 was 109,128,128 sRGB in the middle
  beside its photograph's 192,198,166). Not a Film* value; the shell's number.
- Pre-flight (gated, 12:26 to 12:40): `planted_engine record` (tank_shell.json, planted.json: 22 meshes, 28 maps), `moments --at 40,55 --seed 5` (poses a, b
  from today's world: 130 animals each), `unreal_dry ... level('south-screen','hand') --compile`: **clean, 23 Custom nodes, 13 different, all compile**;
  north with `level('north-screen','a')`, still, live, leave: clean but for the 23 known rows of variant meshes that do not exist (the stand-in says every asset exists).
- New: `aquarium/unreal/Python/aq_planted_play.py` (aq_planted's steps, and `film(screen)`, `clip(...)`: the world's own recording played in the engine, the
  goldfish's and cichlid's way written again for this world: the platform has no shared player for an aq_scene view), and `planted_engine tape` (one TV's
  animals, 60 frames a second, after 30 of warm-up). Tape at 12:55: 630 frames, 50 animals on the south TV (7 discus, 40 cardinals, the falling leaves), 20 numbers each.
  Dry run of `film('south-screen')`, `clip(...)`, `leave()`: clean.
- `aquarium/tools/planted_engine_sheet.py`: our stills beside the film's frames and the live scenes' (rows of pictures, labels, crops).

## Jobs

| # | id | asked | what | result |
|---|---|---|---|---|
| 1 | 25-124636-planted | 12:46 | bring the fish, the small set pieces and every map | waiting at 14:30 (behind eight others; the queue stopped at 11:35). Left in the queue on purpose: it only imports into /Game/Aquarium/Planted/ |

## The green tank's wood and stems, while the queue stood still (13:00 to 13:45)

The queue did not move from 11:05 (home-reef's stopped `bring` held the session), so the green tank's set, whose meshes were not yet brought, was put
right first: beside Green Aqua's 1:05 it was the largest difference left from the mend stage (sheet `engine/prev.jpg`: two V's of straight sticks, stems in even
columns of one kind, a big bare back).
- `aquarium/tools/planted_green_wood.py` (new): the green tank's wood written into the scene file as Green Aqua's frame has it, nine trunks laid along paths
  (up the left side, across to the middle, along under the surface, down across the middle; from the right mound up and over to the middle, up to the right,
  out to the right end, a spur forward; a log on the carpet), elbows not arcs, side branches and twigs off them, roots into the bed: 57 limbs where there were 6.
  The world reads the same limbs as its solids. `write` replaces only those lines of `aquarium/scene/planted.json` (the file's layout kept). `export` writes only
  the green tank's meshes. A first try with a random walk from each mound (`w1-north.jpg`) went up, stayed short and put a limb through the surface: replaced.
- `planted_green.py`: the stands of stems are four plants (`STEM_KINDS`: fine Rotala with red tops, long-leaved Hygrophila, round-leaved Ludwigia, small
  Bacopa), each stand its own height (0.45 to 1 of its ball) and number of stems; `stem()` takes the leaf's width and shape.
- Looked at on the processor (`engine/w2-north.jpg`, the north TV at 960 px): thick gnarled limbs arching across from both mounds, moss on their tops, stems
  of four kinds at different heights. Still: the moss thinner and less lime than the film's, the arches a little smooth, the bare back larger than the film's.
- Meshes: GreenWood 450k faces (was 157k), GreenMoss 206k (12.7k), GreenStems 163k (202k).
- The world on the new wood (gated, 13:42 to 14:00): test_planted 14 of 14 without the two cost tests (ten minutes: no discus or tetra middle in the set,
  a tetra's snout or tail 4.4 mm at most of the time's worst, deepest touch on the set 4.3 mm; reflexes do not chatter: fins 3.7 %, turning 15.5 %, a tetra's
  kick 0 %); test_scenes for planted 7 of 7 without the cost. The poses a and b taken again from it (130 animals each).

## Rounds of looking

None: no engine picture was made. The processor rounds on the green tank's wood are above.

## Light and tone (look_contrast --check, headroom)

Not measured: no engine still. How, when there is one: `engine/round.sh TAG SOUTH_RENDER NORTH_RENDER` (copies the stills, `look_contrast --check` on each, the sheet beside the film's 1:12, Green Aqua's 1:05 and the live reef and big tank). HDR headroom: aq_scene's still has no EXR; the shared `look_tone_hook.py` adds one to the view's own still from a queue step (`unreal_server py "g={}; exec(open(HOOK).read(), g); g['arm'](NAME, {}, exr=True, out=OUT)"` before the level step, `disarm` last), then `look_tone_sweep sweep EXR_DIR NAME --bias 0 --hdr`. The level takes the tanks' own exposure (0) through `aq_tank_shell.post`.

## Motion in the engine

Not done in the engine. Ready: `planted_engine tape` and `aq_planted_play.film()` / `clip()` (the world's own 60 frames a second, this frame's numbers and the last's on each animal, so the engine knows where every point was). What a viewer could see as choppy, from the files: the world steps at 60 a second, the same rate the engine draws, and every animal is sent with its previous numbers, so there is no in-between to be made; the discus' fins and the tetras' kicks are drawn from the record's phase in the shader (planted_move_check: shader beside world to 0.02 mm). Whether the engine shows it so is the clip's question.

## The cost

**The processor (test_scenes' cost test, scene.ms 6.0, not loosened): red, and not this view's code.** 12:47, load 7.4: `test_its_cost[planted]` a tick with its
message 14.44 ms in the middle; test_planted's `test_its_cost` and `test_a_step_fits` 14.47. Then each part of a step timed apart (`engine/prof2.py`, 40 steps
after 300, through the gate on cores 14-19): a step is **2.4 to 3.0 ms** (the tetras' swim 0.75, their contacts 0.55, the discus' spine 0.2 ...), and on about every
other step **one extra 9 to 10 ms lands in a random place**: once inside the tetras' `Swim.step`, once in their reflexes, once in their contacts, once outside
every part timed; no garbage collection ran in any of them. A cost that moves from function to function and comes in whole 9-10 ms pieces is the Linux VM's
processor being taken away by Windows (all 20 threads were 72-94 % busy from Windows on 24 Dec) and counted as the thread's own time: `thread_time` cannot tell
it from work under Hyper-V. So the test reads the machine, as the mend stage found with the unchanged cichlid beside it. The view's own figure: **about 2.6 ms a
step at the middle of steps not interrupted** (10:11's whole-test pass: 3.61 ms). The test must be run again on a quiet machine to turn green; nothing to change here.

**Run 6, 20:14, the machine quiet after the reboot (load 8): all three green.** `test_its_cost[planted]` (test_scenes) 2.75 ms in the middle, 95 in 100
under 5.21; test_planted `test_its_cost` 4.43 ms, `test_a_step_fits` 3.35 ms. Limit 6.0, not touched. This confirms the red runs were the machine.

## What is still wrong

- **No picture from Unreal**: light, tone, materials (wet wood, the discus' sheen under the real bar, the tetras' stripe, the green tank's moss and back), and
  whether the view stands beside the live scenes, are all unknown. No chooser still, no card.
- From the processor (mend.md and above): the discus seldom hang one before another (8 %); the green tank's moss thinner and less lime than Green Aqua's, its
  bare back larger; the cardinals' stripe lighter than the photographs'; the discus' clear fin edges fray to dots at single size on the processor.

## What the next stage should do first

When the reef's lead has the session answering again, in this order (each one job; read `aquarium/handover/planted.md` "Next: in the engine" for the lines):
1. job 1 if it has not run; then `bring(['Planted_Wood','Leaves','Sand','DiscusAnubias'])` (the roots are 922k triangles: alone with the litter); then
   `bring(['Green'])` (wood 450k, moss 206k, stems 163k, carpet 103k). Nanite builds were slow in the session at midday (goldfish's engine.md): if one is
   stopped at twice its minutes, bring the meshes one by one.
2. `materials`; then both TVs empty at 1280 x 720 (`level('south-screen','none')`, still; north the same) and `round.sh r1 ...`: look whole and in crops.
3. `level('south-screen','hand')` and `level('north-screen','a')`; then rounds; the last step of the last job `live`.
4. The clip: `planted_engine tape --at 40 --seconds 10 --seed 5 --screen south-screen` (written 12:55; again after any world change), then
   `scene_still --module aq_planted_play --view planted --name planted_clip --size 1920x1080 --steps level,still --call "level=film('south-screen')" --call "still=clip({out}, {w}, {h}, frames=600, cost=True)" --cost`.
