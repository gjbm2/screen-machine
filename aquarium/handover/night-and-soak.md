# Day into night, and the long-run checker

23 Dec 2026, laptop. Two pieces of work: the reef's day and night (light, clock, sleeping animals), and `aquarium/tools/soak.py`.
Everything finished is in the repo and is what the service runs. **Nobody has seen any hour but noon in Unreal**, and the soak has never watched the
real Unreal. The review of the night work was stopped half way; its findings are listed in full below.

Each claim is marked: **measured** (a run gave the number), **read** (seen in the code only), **suspected** (nobody has checked).

## What was asked

The owner's agreed list (`docs/AQUARIUM_VIEWS.md`) makes the night reef the reef's own night, not a separate scene. So one value, the time of day,
must carry the whole reef: morning, noon, golden afternoon, dusk, moonlit night and back. Rules given to the builder:

- Night is dark, moonlit and clear on a living-room TV. Never murk, never black.
- Noon (the default) must not change the picture the look is tuned on.
- Changes are slow ramps; a jump of the slider takes a few seconds.
- "auto" follows the clock on the wall, with the evening stretched to a pleasant length.
- At dusk the plankton eaters go into the coral, parrotfish and wrasse under ledges, grazers hold still in shelter, snappers become active, the shark
  comes more often. At dawn the reverse. By swimming, each in its own time; nothing pops, nothing goes through rock.
- No new animals. The octopus and lionfish on the owner's list have no meshes and no code yet.

The soak: a checker that tells whether the tank runs for days.

## The files

| File | What |
|---|---|
| `aquarium/scene/day.yaml` | all the numbers: 13 keyframes, slider, clock, who sleeps where and when, visits at night |
| `aquarium/service/daylight.py` | hour to light. `Day.step()` returns what to send |
| `aquarium/service/world/night.py` | who turns in when, their beds, the way there and back |
| `aquarium/service/tests/test_daylight.py`, `test_night.py` | their tests |
| `aquarium/tools/soak.py`, `aquarium/service/tests/test_soak.py` | the checker and its tests |

Small night parts also sit in `service/__main__.py` (`_new_day`, `_follow_day`), `world/runner.py` (`set_night`, `--night`), `world/programme.py` (visits),
`world/window.py` (`shows`), `world/brain.py` (modes `TRAVEL` and `SLEEP`, `night.leads`), `world/animals.py` (`asleep`, `_stay_out`), `world/sim.py`, and in
`stream_service/plugins/sources/aquarium.py` (the `daylight` and `time` parameters). `brain.py`, `animals.py` and `water.py` were rewritten for the fish movement this
evening: keep those night parts when they change again.

## How it works

- **Slider** (`daylight`, 0 to 1): 1.0 bright morning (09:00), 0.7 noon (default), 0.45 golden (16:30), 0.2 dusk (18:36), 0.1 night (20:36), 0 midnight. These are the
  reef's own hours: its sun rises at 6 and sets at 18.
- **`time`** (`set` or `auto`, default `set`): on auto the clock and the deployment's location set the hour. In London the reef's sunset is then 19:21 in midwinter and 21:00 in
  midsummer; full night comes about 2.5 h later.
- It moves `sun.intensity`, `sun.color`, `sun.dir`, `sky.intensity`, `exposure.bias`, `mpc.Caustics`, `mpc.Rays`. **Every keyframe is a ratio of the level's own value**, so noon sends nothing at
  all, and returning to noon sends exactly the level's values (tested).
- The service asks a new engine for its own values with the control op `get`. **The plug-in does not have `get`.** Until it does, the `built:` block at the end of the light part of `day.yaml` is used. I
  checked that block against `aq_level.py` tonight and it agrees (sun 28.9027, sky 0.65, exposure 0).
- A jump goes through the hours between, at most 4 reef hours per 2 s round, at most 7 messages a round. Longest jump about 6 s.
- On auto: 555 messages in six simulated hours; the sun moved 185 times (measured with a simulated clock).
- The darkness goes to the world's process as `{"night": 0..1}`. Each animal has its own darkness for turning in. A restarted world starts at the right darkness.

**Light by hour**, as multiples of noon with the exposure counted in (computed):

| Hour | 9 | 12 | 15 | 16.5 | 17.8 | 18.6 | 19.6 | 20.6 to 0 | 5.4 | 6.2 |
|---|---|---|---|---|---|---|---|---|---|---|
| sun or moon | 1.32 | 1 | 0.95 | 0.80 | 0.30 | 0.06 | 0.16 | 0.30 | 0.06 | 0.26 |
| sky | 1.32 | 1 | 0.88 | 0.69 | 0.42 | 0.30 | 0.20 | 0.19 | 0.27 | 0.47 |

The night numbers were chosen by darkening an old noon still in Python, not by rendering. They are a first guess.

## What was measured

Real reef (the build of 23 Dec 16:10), 717 animals, 544 of which sleep.

- **A real-speed dusk** (55 minutes, 16:48 to 21:00, code of 17:56, before the new fish movement): asleep 34 at 17:36, 117 at 17:54, 291 at 18:18, 449 at 18:42, 524 at 19:06, 544 at
  19:48. Never more than 27 awake on the way to bed at a 150 s sample. No pops. Largest step 3.2 cm, largest turn 0.115 rad in one tick.
- **At night**: 23 to 30 awake and in sight (snappers, sweetlips), 81 to 94 sleepers in sight.
- **Slider to night**: 473 to 491 of 544 asleep after 30 s, 529 to 534 after 60 s. Back at noon: 9 to 14 still on their way after 30 s.
- **Tick cost on a quieter machine**: 2.1 ms median, 5.0 ms 99th percentile (`w.step()` alone, code of 17:56). This replaces the 7 to 10 ms in older notes, which was load. With the new movement: 2.8 ms and
  5.8 ms with the message packed. The brief asked for at most about 3 ms.
- **The shark** comes 2 to 4 times as often at night (tested on the programme alone, not watched).
- The whole chain ran against the stand-in engine on spare ports: noon, night, world process killed and back, noon, auto.

## Tests now

```
SM_DEPLOYMENT=<id> ~/.venvs/sm-aquarium/bin/python -m pytest -q aquarium/service/tests/test_soak.py                           # 81 passed
... test_daylight.py test_service.py test_link.py test_hub.py test_views.py test_protocol.py test_supervisor.py               # 135 passed
... test_night.py                                                                                                            # 5 passed, 1 FAILED
```

**The failure is real:** `test_a_whole_day_at_speed`, nearest rock -5.0 mm, must be above 0. It passed at 17:53 and fails since the new fish movement went into `animals.py` and `brain.py`. The animal is a
**parrotfish awake in the afternoon** (slot 655, at 32.2 s, 5 ticks, mode MOVE, night 0), so it is the movement's fault, not the night's. I left the test strict and did not touch those files.
Without a built reef the test falls back to a stand-in reef and may pass: that proves nothing.

## Findings of the unfinished review

The reviewer was stopped before reporting. These come from its scripts and output, which I finished or re-ran.

**Confirmed**

1. **Sleepers touch rock** (measured, not fixed).
   - Old movement, real-speed dusk: clownfish for 1208 ticks (20 s in all), dascyllus 318, anthias 16, chromis 1. The deepest was a clownfish, 4.8 mm. Slider run: one dascyllus, 13 ticks, 1.0 mm.
   - New movement, fast day, seed 12: two chromis and an anthias, 41 ticks in all, 3.5 mm. Seed 11: no sleeper.
   - Millimetres on a hidden animal will hardly show, but it breaks a rule that is tested.
   - Suspected cause (read): in `animals.py` a sleeper is looked at only every sixth tick while the swell goes on carrying it, and `_stay_out` puts back the last pose even if that one touched too. Beds are chosen with
     only 1 cm + 6% of a body length free at nose and tail (`night.py`, `_make_beds`).
   - Fix to try: look at sleepers nearer than `TOUCH` every tick, or demand more room at the ends of a bed. Check with `touch_check.py`, seeds 11 to 14.
2. **Some parrotfish and wrasse sleep in sight** (measured, not fixed). The brief wanted them gone. On the real reef 1 to 3 of each show, and sometimes surgeonfish and angelfish. The test only looks at the stand-in reef.
   - Cause: all their chosen beds are hidden, but some give up on the way (more than `TRIES` = 9 legs) and lie down where they are. In a slider night with the new movement 17 of 544 did, among them every parrotfish,
     wrasse and surgeonfish in sight (1, 2 and 2).
   - Fix to try: more tries for `in: ledge` animals, or let one that gave up set out again after its sleep. Check with `beds_check.py`.
   - The 40 chromis and 30 anthias in sight are intended (`coral` lets some show). Whether that looks like a sleeping reef or like litter, nobody has seen.
3. **In a slider jump to night the caustic pattern slides over the sand at 1.3 to 1.7 m/s for 2 s** (computed with `jump_check.py`), because the light swings some 70 degrees from sunset to moon in one round, while it is
   still at half to 0.8 of noon. The keyframes hide that swing in the dark of dusk, but a jump ramps straight from the round before to the round after and misses the dark. Not seen in Unreal.
   - Fix to try, in `daylight.py`: when a round turns the light by more than some 15 degrees, first dim sun and caustics, then turn, then brighten. On auto it cannot happen.

**Read in the code, not seen**

4. **The sun's glitter on the surface never changes colour.** `surface.hlsl` paints the disc a fixed warm white times the sun's level; the sun's colour is not in the material collection. So the moon glitters warm and the
   sunset white. Fix: the plug-in writes the sun's colour to the collection too, or a `mpc` colour. The FFT sea (`sea.md`) replaces this shader: do it there.
5. **The water keeps noon's hue at night and at dusk.** Its colour is multiplied by the sky light's colour, and there is no control path for that. Fix: a `sky.color` path like `sun.color` in `SMParams.cpp`, then a `sky_color` key in `day.yaml`.
6. **One reef, one time of day, but every screen sends its own.** `daylight` from any viewer sets it for all; the last to speak wins. With one screen this is fine. With north and south on one world, a second screen starting at the default
   would turn night into noon. Decide how the two rooms share it.
7. **Coral glow does not dim with the light.** The emission is a constant 0.02 of the tissue colour. At night that is about 4% of the moonlit tissue instead of 2%, so probably invisible.

**Suspected**

8. **The night poster.** A picture with mean luma under 24 is refused as poster (`POSTER_MIN_LUMA`, `aquarium_feed.py`). A dark night may open on an old day picture and fade into night.
9. **Banding.** 8-bit video of a dark blue gradient on a TV.
10. **The GPU cost of the moving sun**: shadows are probably redrawn while it turns.
11. **The soak's black limit** (mean 8 of 255) has never met a real night picture.

**Checked and fine:** no pops in any run; the same seed gives the same night; noon sends nothing; the return from night is exact; a jump keeps to its message limit.

## The soak checker

```
~/.venvs/sm-aquarium/bin/python -m aquarium.tools.soak --minutes 60 --name first      # an hour is the least that can pass
```

It joins the running service as a viewer (which starts Unreal), and writes `minutes.jsonl`, `verdict.txt` and a picture a minute to `<workspace>/renders/soak/<name>/`. Exit code 0 pass, 1 fail, 3 too short to judge.
`--no-view` only reads the status, `--read <folder>` judges again, `--screens` chooses screens. It checks frames received, gaps, lateness, crashes, memory growth (Unreal, GPU, world, service), GPU heat and power limit, world tick, still animals, and
whether the picture goes black, frozen, faster or darker.

- All six findings of its review are fixed: a frozen world, "never measured" counting as a pass, leaks that start late, video slipping behind, whose frames were lost, and events drowned by the clock's settings.
- **Its longest run is 7 minutes, against the stand-in.** No live run has ever ended in PASS: all failed on late frames and world tick, on a loaded laptop. Every trend rule was tested on made-up minutes only.
- The limits at the top of the file are estimates. World tick 14 ms at the 99th percentile, lateness 150 ms and memory growth (100 MB/h engine, 50 GPU) are the ones to look at after the first real run.
- Start it with a fresh engine: motion that speeds up shows best from the first minute.
- Fix the hour (not auto) if it is to judge brightness and motion; under a moving clock it compares only with the same hour a day earlier.
- It imports `STEP` from `daylight.py` and reads `day.hour` and `day.follows` from the status: keep them.
- A single step up of more than 300 MB in the last hour can fail a run although it is no leak.

## Next steps, in order

1. **Get the tests green.** The parrotfish belongs to the movement work (`single-fish.md`, `schools.md`). See who touches:
   `SM_DEPLOYMENT=<id> ~/.venvs/sm-aquarium/bin/python aquarium/handover/wip/night-and-soak/touch_check.py 11`. Right: "animals that touched 0", for seeds 11 to 14.
2. **Put `get` in the plug-in.** From the repo root: `git apply --check aquarium/handover/wip/night-and-soak/engine_get.patch`, then without `--check`. It adds 40 lines to `SMParams.*` and `SMSubsystem.cpp`; other plug-in work was going on, so
   the line numbers may have moved. **Never compiled.** Build the plug-in as `aquarium/README.md` says. Right: the service's log no longer says "the engine does not say its own sun.intensity", and noon looks as before.
   Until then, any change of the sun, sky or exposure in `aq_level.py` must be copied to `built:` in `day.yaml`, or the return to noon after a night is off.
3. **Look at five stills**: the Daylight slider on the Room page at 1.0, 0.45, 0.2, 0.1 and 0.0, about 10 s apart. Right: noon unchanged; golden warm; dusk blue and dim with shapes still clear; night readable from the sofa with the
   lamps on and off, with faint moon shafts, no black holes over large areas, no bands. Tune only `day.yaml`, then restart the aquarium service.
4. **Watch one jump from noon to night** for finding 3, then fix 1 and 2.
5. **Watch dusk on auto** for an evening. It has only ever run on simulated clocks.
6. **An hour's soak** with little else running, then a night's. Correct the limits from what it shows.
7. **Decide whether the Aquarium mode runs on auto.** Today it opens at noon. For auto, add `time: auto` to the preset's params in `stream_service/plugins/sources/aquarium.presets.yaml`. This is the owner's choice.

Text still to go into `docs/AQUARIUM.md`:

- Section 3, after `set`: `get`, `path`; reply `value`, as `set` takes it. The service asks every new engine once for the light its level was built with, and sends the day in proportion to it.
- Section 4, the viewer line: `daylight` is 0 moonlit night, 0.2 dusk, 0.45 golden, 0.7 noon (the level as built), 1 bright morning; or "auto", the clock on the wall (`aquarium/scene/day.yaml`).
- Section 6: **Long runs**: `python -m aquarium.tools.soak --minutes N --name X` joins the running service as a viewer and writes a line of numbers a minute and a verdict to `<workspace>/renders/soak/X/` (exit code 0 pass, 1 fail, 3 too short to
  judge: give it an hour or more); its limits are at the top of the file.

## Decided, tried, dropped

- **Beds with a checked way, instead of hiding animals.** Hiding needs an "out of sight" test at the right moment and risks a pop; swimming never does.
- **Night at 0.14 or 0.09 of the light** was tried on a still: too dark (median 26 and 19 of 255). 0.2 to 0.24 was tried next, and the numbers settled at 0.19 for the sky and 0.30 for the moon. The old slider end was -2.2 stops, about 0.22.
- **The sun never goes under 42 degrees.** Under water the whole sky comes in through a window 48 degrees either way from straight up.
- **Noon to midnight goes by the evening**, not by the morning, although both are 12 hours.
- **The sun moves in small steps on auto**, because of the shadows (finding 10).
- **Sweetlips roam at night too.** The builder's addition; only snappers were asked for.
- **The ceiling for visitors' routes was raised by 0.2 m** (`streams.py`), because trevally and eagle rays found no way through the reef rebuilt at 16:10: 0 of 80 tries, then 18 and 24 of 40. Check again whenever the reef is rebuilt: the log says
  "no clear way through the tank for trevally".
- `PARAMS`, `set_param` and `params` in `reef.yaml` are gone. Nothing used them.

## Only true of the laptop

- Tick costs (WSL, one core, shared with builders), all GPU remarks, and one screen's window (`--eye-strength 0.5`). Beds are chosen for the windows given: **with PC22's screens other beds are in sight**, so run `beds_check.py` again there.
- The reef's shape (`reef.json`, `reef_sdf.npz`) is in the workspace (`C:\Users\Greg\sm-aquarium\scene` and `unreal\Live_a\scene`), not in git. `aquarium/tools/layout.py` rebuilds it (`docs/PC22_AQUARIUM.md`). A changed reef changes every number here.
- Nothing of this work exists only in the workspace. The soak folder there is empty.

## `wip/night-and-soak/`

Run from anywhere with `SM_DEPLOYMENT=<id> OMP_NUM_THREADS=1 ~/.venvs/sm-aquarium/bin/python <file>`. They need a built reef, no engine and no GPU.

| File | What | Time here |
|---|---|---|
| `engine_get.patch` | the plug-in's `get`, not compiled | |
| `touch_check.py [seed]` | who touches rock in a fast day, and what it was doing | 1.5 min |
| `beds_check.py [seed]` | which sleepers show, and why | 1 min |
| `day_check.py <seed> day\|slider\|dusk` | a day, slider jumps or a real-speed dusk in numbers | 3 to 10 min |
| `jump_check.py` | what a jump sends, how fast the caustics slide, the light by hour | 2 s |
