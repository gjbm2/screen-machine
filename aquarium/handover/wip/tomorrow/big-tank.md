# Big tank: answers for tomorrow's brief (written 24 Dec 2026, 00:05)

From the session "AQUARIUM_NEW_SCENE ocean megafauna tank". The scene: a life-size ocean tank behind both drawing-room TVs, with two mantas, a sand tiger,
two blacktips and a green turtle. Worked about 3.5 hours (roughly 20:40 to 00:05; the start time is from memory). Numbers are rough unless a figure is given as measured.
State as this is written: everything exists as code and processor (CPU) pictures; in Unreal an import, a material build and, at 00:02, the level and **one still** have run (a belly-on manta at the glass; a single 25 s hold; it reads right at life size, light too bright and flat). Where a later answer says "no Unreal still yet" or "level and still not run", that was true until 00:02.

## 1. Where the hours went (lead's own time, about 3.5 h)

| What | Minutes | Note |
|---|---|---|
| Research | 35 | briefs and notes 15, manta kinematics paper 10, underside photographs 10 |
| Processor prototypes (shape, stroke, skins, tank, film tool) | 80 | about 25 of it lost to renders timing out on a loaded PC |
| World code (cast, keep-clear rules, tests, encounters eval) | 60 | |
| Unreal work | 0 by the lead | all by one helper: about 45 min writing and checking offline, 2 lock holds |
| Waiting for the Unreal lock | 0 by the lead | the helper waited 31 min for one hold, then about 25 min told to stay off |
| Waiting for another session | under 5 | carried on with other work |
| Waiting for the owner | 0 | |
| Redoing | 55 | hall framing thrown away (25), turn-taking programme replaced (30, retuning still owed) |
| Window reload (save state, restart helpers) | 15 | |

## 2. What the owner rejected or corrected, in their words

1. Framing. "don't lean too literally on my refrence image from befor4e. the point is just that we have a (fake) glass window into a large tank -- as if there were
   a room full of water immediately behind the wall, so the sharks or mantas or whatver should be 1:1 sized when they're close to the "screen". (The actual display
   output devices are around 1.5m wide, and bottom is around 1.2m from the ground -- but all of that data should be in the room geometry (and if it isn't ensure
   that it is)". I had built a dark hall with a giant window from their reference photograph. **Earlier catch:** one line before building: "is this picture the
   framing or the mood?"; and checking the room's record against the real TVs first (the record had them 2.0 m wide and 0.4 m too high).
2. Behaviour. "manta is not bad. if you want more feedback we need more behaviour. when I've seem them up close, they sometimes sweep quite close to vertical
   glass (and these ones should)". **Earlier catch:** the first clip should show the animal at the glass, not on distant laps.
3. Underside. "your manta model will need to have the underside of the animal rendered properly. it's a weird creature close up -- you'll need to research
   referecne images." **Earlier catch:** gather photographs of every side the glass will show before modelling; a belly still before any film.
4. Pace. "fan out to accelerate your work", and two hours later "why aren't you paraellel processing more of your build work?" **Earlier catch:** helpers from
   minute 20, not hour 1.5.
5. Unreal. "you don't need to "wait" for unreal stuff -- just tell other sessions what you need and then grab control if you need to".
6. Staging. "I'm concerned that you're telling a story about creatures "taking turns" which is probably the wrong approach. Each of them should act like it acts
   and the consequence should be a random walk of encounters, no?" Then: "at an eval level we will want to ensure we parameterise the system to ensure that
   encounters aren't too rare. But the logic shouldn't be imposed, it should emerge from a correctly parametised system with plausible behavioural paterns". Then:
   "this is a more general, global point about the aquarium biophysics: animals are anmials. we may fudge it a bit by configuing them to exhibit cetain behaviours
   a bit more frequently than they might in nature. But we don't want to stage things. The point is to configure and parametise a system and have the interactions
   emerge. -- for ALL scenes in this mode." **Earlier catch:** the rule is now at the top of `docs/AQUARIUM_NEW_SCENE.md`; see C.

## 3. Built here that another scene will need

| File | General? | To make it general |
|---|---|---|
| `aquarium/tools/bigtank_cpu.sh` | yes | rename; two slots today (renders, single-thread simulations); wants a machine-wide count shared by all scenes |
| `aquarium/tools/bigtank_film.py` | mostly: a CPU picture of any mesh with colour and relief maps through a real TV's window, with a `Skin` contract and a disk cache | split the drawing from the tank's background (`bigtank_tank.py`) and the manta's `belly` command; 1 to 2 h |
| `aquarium/tools/bigtank_tank.py` `panes()` | yes for any life-size scene: each TV's glass, width and eye from the room's record at scale 1.0 | move beside `views.py`; it divides by the reef's `views.SCALE` today |
| `aquarium/service/world/bigtank.py` | the pattern is: a `World` and `Cast` for a few large animals each steering itself (the reef's world is arrays of many small ones). Keep-clear in three layers (`_give_way`, each animal's own dodge, `_apart` on true outlines), `_wander`, `_urges`, `quat()` | lift the three layers and `quat` into a shared module; scene file fields are the big tank's; 2 to 3 h |
| `aquarium/tools/bigtank_encounters.py` | yes in idea: what each TV would have seen (something in the picture, close, two together, longest empty, visits by kind) | needs only animals with `pos`, `span`, `do`, `idle`; 1 h |
| `aquarium/tools/bigtank_move_check.py` | the method is: the `.hlsl` compiled here as C++ beside the Python it must match, and every shader through dxc with stand-ins for the engine | make the shader and the Python function arguments; the comparison itself is the manta's |
| `aquarium/tools/bigtank_export.py` | the `.glb` and texture writing is general; the sheet layout and per-vertex data are the manta's | split the writer out; 1 h |
| `aquarium/tools/bigtank_still.py` | should be the common driver (see B) | take the scene's module and folder as arguments |
| dry run of an `aq_*.py` module against a stand-in `unreal` | yes, and it caught wiring faults with no lock | it is only in the scratchpad (`unreal/dry.py`): **not in the repo yet** |
| photograph gatherer (open photographs from iNaturalist and Commons into contact sheets, sources listed) | yes | scratchpad only (`ref/get.py`): 20 min to put in `aquarium/tools` |

## 4. Shared files and state touched or worked round

- **`/tmp/aquarium-unreal.lock` and the one build session.** The collision. Eight scenes cannot share one session by queueing: see 5 and 12.
- **Cores 14-19.** Six cores for every builder of every scene. A job of mine run unpinned cost the live reef frames (see 9).
- **The scene switch (`config.EXHIBITS`, `runner.py`).** Designed, not built, not mine. Until it lands no second scene can be live. All eight meet here.
- **The wire record's bytes.** Worked round: each species' material gives `amp`, `pamp`, `bend`, `pect` its own meaning (written down in the animal's `record()`).
  The coming `k` (three more values) is not compiled; the manta's two wings and its glide need it, the turtle needs more than it gives. One plug-in, one owner.
- **`aq_lib.MAT`, `aq_level.MAT`, `aq_import.TEX`.** Module globals pointed at the big tank's folder while its job runs and put back in `leave()`. Safe only
  because every command reloads them under the lock. With eight scenes these must be arguments (see B).
- **The level left open in Unreal.** Every job loads its own map first and restores the one it found; the reef's lead asks for the reef level to be open at the end.
- **Publishing mirrors all of Content,** so every scene's assets are copied to the live slot.
- **The room's record** (`deployments/finsbury/lights/space.added.yaml`, through show_service's rig API). I corrected both TVs (1.65 x 0.93 m, centre 1.665 m up).
  That moved the reef's windows too. Anyone fixing the room changes every scene's picture: tell the others first.
- **`views.SCALE`** is the reef's 1.6. A life-size scene divides it out.
- **`docs/AQUARIUM_NEW_SCENE.md`**: the table of who builds what, and now the nothing-staged rule. Small edits, own lines, committed at once: no clash so far.
- **One git working tree** shared by a dozen sessions: "commit your own paths only" held, no clash.

## 5. What stopped me that my own work could not shift

- The Unreal lock. The reef had the owner's attention; my helper's first material build waited 31 minutes, and the level and still were held back again. After
  3.5 hours there is still no picture from the engine.
- The scene switch and the record's `k`: other sessions' work.
- A loaded PC (load average 20 to 30): a frame that costs 2 s of processor took 4 to 8 s, and first frames (numba compiling) 80 to 90 s, so jobs hit their time limits.
- The Sketchfab token (in an encrypted file only the owner can open; no terminal for the passphrase) and paper sites that refuse automated reading (nature.com, PMC).
- The VS Code window reload at 23:00, which stopped two helpers mid-work.

## 6. The research written beforehand

- **Held:** the brief in `docs/AQUARIUM_VIEWS.md` (one space behind both TVs, megafauna); `open-water.md` on shark swimming and aquarium habits (one direction
  for life, the lower rank gives way: the sharks were built from it).
- **Wrong or no use:** the note that the Sketchfab token is in `.env` (not on PC22); the list of scanned models (all CC BY-NC, which `assets_sketchfab.py`
  refuses); the hall-and-window framing.
- **Researched again:** manta kinematics (Fish et al. 2016: beat rate, tip travel, twist; its lag along the span, applied literally, made the wing ripple like a
  sheet and is now set by eye); the manta's underside from open photographs (10 min, and it changed the model most); the turtle's stroke (the papers refused
  reading; flipper curves came from the `drl-turtle` repository); shark outlines from side-on photographs.
- **Time:** 35 min by the lead, 10 to 15 min inside each animal's helper.

## 7. How far offline work carried

- **Settled on the processor:** shape, stroke and skins of four animals; life size through the real TVs' geometry; what each does at the glass and that nothing
  passes through it; the whole world and its tests; the manta's vertex shader (worst 0.34 mm from the Python on a 3 m animal); the exports. The owner judged
  motion and model from processor films and stills ("manta is not bad"), and both the framing and the underside were corrected from them.
- **Only Unreal will show:** exposure and the lamps (two guessed numbers), water, beams, fog, caustics, skin gloss, Nanite with a 115 cm movement limit, Lumen,
  frame rate with the whole cast, how it survives the encode. None of it seen yet.

## 8. Helpers

- **Round 1 (three forks, hour 1.5):** turtle, sharks, Unreal preparation. Each animal helper delivered shape, skin, stroke and behaviour in about 45 min.
  Forks inherit the lead's context, so a brief was a paragraph.
- **Round 2 (five forks, hour 3):** first Unreal still; film of the whole world; sharks for Unreal; turtle for Unreal; manta skin.
- **Collided:** never files. The processor (five helpers behind one render slot) and the Unreal lock.
- **Sat idle:** the Unreal helper, 31 min and then about 25 min, waiting for the lock. Two helpers were killed mid-work by the reload; the notes each wrote first saved it.
- **Next time:** one helper per animal, end to end (shape, skin, behaviour, shader, export, check); one helper who owns all of the scene's Unreal time; one for
  films and the encounters eval; the lead keeps the world, the integration and the owner. Start them at minute 20.

## 9. Measured costs

| What | Cost |
|---|---|
| Processor film frame, 960x540, 2x supersampled | 2 s of processor; 3.4 to 4.5 s wall on a loaded PC |
| First frame after a source change (numba compiles) | 78 to 91 s |
| Skin maps, 2048 px | manta 50 s, turtle 24 s (1536 px), shark 20 s; 1.4 s from the disk cache |
| One still, start to finish, loaded PC | 60 to 150 s |
| 16 s of film (384 frames), two halves in parallel | about 7 min |
| Export of the manta for Unreal | 60 s quiet; 206 s on the shared slot |
| Unreal import: 3 meshes (manta 276,932 Nanite triangles), 9 textures | lock held 162 s |
| Unreal: six materials built | lock held 118 s |
| World step, six large animals | 2.8 ms on a quiet core; 5 to 11 ms niced on a loaded one |
| World tests (about 5 simulated minutes, true outlines) | 100 to 135 s |
| Encounters eval, 6 simulated minutes with outlines | 2 to 4 min |

**Cost to the live picture:** at about 23:30 a trace of mine ran without `taskset` (on core 6) while three pinned checks ran; the reef's lead measured the live
reef at 15 to 25 frames a second with the processor at 100 %. Everything now goes through `bigtank_cpu.sh`.

## 10. `docs/AQUARIUM_NEW_SCENE.md`

- **Missing:** the nothing-staged rule (added tonight); any rule for the processor beyond "cores 14-19"; "check the room's record before you trust a window";
  that a new scene cannot go live until the switch exists (it says "not built", not what that means for your day); how long the Unreal lock is really held by
  the reef on a day the owner is watching it.
- **Misleading:** it sends you to research notes that say models and a token are ready. They are not.
- **Held:** "start with motion, without Unreal".
- **The paragraph I would add:** "Before you build: say in one line what the TV is (a window at life size? a porthole? a picture of a hall?) and get the owner's
  yes; check the room's record gives your TVs their real size and height. Write the scene file of habits and urges and the tool that measures what each TV sees
  before any behaviour. Put every processor job through the shared wrapper. Ask for your first Unreal hold in the first half hour, with the import ready: the
  queue is the longest wait of the day."

## 11. A new view tomorrow at 09:00

1. 09:00 to 09:20: read; one line to the owner on what the TV is; check the room's record; gather photographs of every side the glass will show.
2. 09:20: start helpers (one per animal end to end, one for Unreal, one for films and the eval). The Unreal helper asks for a hold at once.
3. 09:20 to 10:15: the lead builds the hero animal's motion from measured kinematics, on the processor, through the real TV's window.
4. **10:00: the first thing the owner sees:** one life-size still of the hero at the glass, and by 10:30 an 8 s clip of it doing something there.
5. 10:15 to 12:00: the scene file (habits, urges), the world, the encounters eval; the first Unreal still by 11:00 if a hold can be had; second species in.

## 12. What is left for the big tank

An honest estimate, wide because nothing has been seen in the engine: **12 to 20 working hours and 25 to 40 Unreal holds (2 to 3 hours of lock time).**
- First manta still, then exposure, water and light until it reads as the processor still: 5 to 10 holds, 2 to 3 h.
- Sharks and turtle imported, materials built, their strokes proved in the engine: 6 to 9 holds, 2 to 3 h. The turtle's pose needs more than the record carries.
- The set (rock, back wall, sand, lamps, surface): 2 to 4 h, 5 to 10 holds.
- The world after the nothing-staged change: keep-clear re-proved with animals going both ways round (the tests last passed on the turn-taking version;
  since then one 6-minute run only: nearest two came 0.12 m), then tuning with the encounters eval: 2 h, no lock.
- Close-up skin, the school of jacks, a soak on the Lab's screens: 3 to 5 h.
- **Not mine, and it cannot be live without them:** the scene switch; the record's `k`.

## A. Helpers that each own named files

It held: eight forks over the evening, no file collision. What made it hold: each brief lists the files the helper owns; everything else is read-only; "tell me
the change you need in a file you don't own"; nobody commits but the lead; each helper keeps its own note current.
For eight leads on six cores: the files will not be the problem. (1) Every job through one pinned, niced wrapper with a fixed number of slots for the whole
machine, not per scene. (2) Stills, not films; find the moment by stepping the world without drawing. (3) Cache what is slow to make (skin maps, compiled
kernels): keep the drawing code in one stable shared module so a scene's edits do not recompile it. (4) Single-thread numeric checks in their own slot. (5) Never
unpinned, not even "a quick trace".

## B. Which tools should be common

- `bigtank_cpu.sh`: common, as the machine-wide wrapper.
- `bigtank_still.py`: common driver. Its good parts are general: steps `bring`, `materials`, `level`, `still`, each its own lock hold; copies only the scene's own
  files into the project; never starts or stops the session; refuses a session not on adapter 1; always ends in `leave()`. The big tank's own: the module name it
  loads (`aq_bigtank`), the asset folder, the poses in `bigtank.json`. **`bring`, `materials`, `level` and `still` have each run once (the still step: one 25 s hold, sound at the first attempt).**
- `bigtank_move_check.py`: common as a harness (shader as C++ beside the Python; dxc with stand-ins). The manta comparison is its own.
- `bigtank_export.py`: the `.glb` and texture writer common; the rest the manta's.
- The dry run against a stand-in `unreal`: common, and it should be committed (scratchpad only today).
- **Parameters instead of globals:** `aq_lib.MAT`, `aq_level.MAT`, `aq_import.TEX` should not be module state. Give the shared helpers a scene object
  (`Scene("BigTank")` with its folders for meshes, textures, materials, its level and its sequence name) or a `root` argument on `Graph`, the importer and the
  level functions. Then `leave()` has nothing to put back, and two scenes' commands cannot inherit each other's folder. The level name, the sequence name and
  the material parameter collection should come from the same object.

## C. "Nothing is staged" came late

- **Redone:** the programme that let one animal at a time have the glass; the others' rounds moving back while it performed; everything going the same way
  round (a shortcut to make meetings rare); manoeuvres aimed at a TV; "the first visit comes soon"; the test that assumed turns.
- **Kept:** each animal's own behaviours, the keep-clear layers, the glass, sand and surface limits. They are local and physical.
- **Still owed:** re-proving that nothing touches now that meetings are head-on and several can be at the glass.
- **How to begin instead:** first the scene file (per kind: habits that drift, urges with their own clocks and weights, who gives way) and the tool that counts
  what each TV sees. No state in the world that is about the viewer or about whose turn it is. Where the viewer matters, make it a number an animal could have
  (the big tank's `window_pull`: how much a kind is drawn to where people stand). A named event may exist as a manual nudge; the scene must never need it.

## D. Models

- No scan was used. The Digital Life models found (manta, green turtle, bronze whaler, sand tiger, whale shark) are CC BY-NC; `assets_sketchfab.py` refuses
  non-commercial licences; the token is not on PC22.
- All four animals were built from open photographs and papers instead: about 45 to 60 min each with a helper, to "reads as its species in a processor still".
  Not yet judged in the engine. An animal whose motion needs its own per-vertex data (the manta's wing axes, the turtle's flipper joints) has to be rebuilt or
  re-rigged anyway, which weakens the case for scans of hero animals.
- **Settle once:** the token on PC22 (the owner runs the import); a ruling from the owner on CC BY-NC for a private installation; one vetted list of models per
  view with licence and what each needs; and "built from photographs" as the default for hero animals.
