# The fishing boat in Unreal: plan and code (24 Dec 2026)

**25 Dec: all of this is in the working tree and the build project; the code there is the one that counts (`plugin/`, `world/` here are copies of it). State: `../RESUME.md`.** New tools: `edges.py` (straight edges, a number), `schooltime.py`
(the world's step with a school at the boat), `engine_record.py ... stop= side= lie=`, `engine.py ... win=devtest-l+devtest-r`. What follows is the plan of the 24th.
**Go given 24 Dec, 09:24, with more churn from the propeller (`../churn.md`).** Nothing is in the working tree. The patches fit the tree of 24 Dec 14:00 and are remade with
`python mkpatch.py A B` (A: a clean copy, B: the same with the boat in it). If the files move on, `python apply.py --to DIR` says at once which patch no longer fits; it changes nothing then.
What is proven and what is not: "Checked so far".

| File | What |
|---|---|
| `plugin/Shaders/SMWake.usf`, `SMWakeSample.ush` | the wave map, the ride, the wash; what materials read. `SMSeaSample.ush` is left alone (every reef material includes it) |
| `plugin/Source/SMWake.cpp`, `.h` | the passes beside SMSea, and the boat between frames |
| `1-plugin.patch` | three more maps in `SMSeaTexture`; SMSea calls SMWake between its waves and its caustics; the school tells it where the boat is |
| `shaders/`, `2-materials.patch` | the hull, the wash's sheet, the fine sea round the boat; hooks in `surface.hlsl`, `surface_move.hlsl`, `sun_light.hlsl`, `water_volume.hlsl`; level, import |
| `world/boat.py`, `3-world.patch` | when it comes and what it does; the fish |
| `python/boat_export.py` | the hull as `boat.glb` (9.5 MB, 75,000 triangles, 4096x2048 paint; our own work). Not in git: it takes a second to make |
| `mkrun.py`, `session.sh`, `engine.sh` + `engine.py`, `engine_record.py`, `same.py`, `steptime.py`, `quiet.py` | the round in a project of its own (below) |
| `check_wake.py` | the shader's arithmetic in numpy against the approved model. **Run, passes** |
| `shadercheck.py`, `apply.py` | all shaders through dxc in a patched copy (passes); making that copy (run) |

## How it works
1. **Wave map** (256 x 256 over 25.6 m, fixed to the world). Height and potential are one complex number: one transform there, the waves move exactly, one back.
   The hull presses on it by its own shape and by how it rides (heave, pitch, roll, driven by our sea under it); the wash wells up in it and smooths the ripples.
2. **Surface.** `surface_move` adds the height, `surface` the slopes, and both flatten the short waves where the water is slick. The sea's mesh has 20 cm cells out
   there, too coarse for a waterline, so a second sheet with 4 cm cells lies about the boat. The boat's torn double and the wash's are found in `surface` by following the mirrored ray to the hull's formula.
3. **Light. `SMSeaCaustic.usf` is not touched, on purpose:** its map repeats every 8 m, so a boat drawn into it would throw ghost shadows and ghost wakes on the front
   reef. Instead the hull casts the engine's own shadow (on the reef and in the beams), the wake's gathering of light is a factor in `sun_light`, and `water_volume` darkens the water under the hull.
4. **Wash** (new, 24 Dec; `../churn.md`). Up to 131,072 parcels of bubbles in a jet of true speed (3.2 m/s at 9 turns a second) with its own eddies and the blades' tip vortices; dropped into four slices across the trail
   (2048 x 192, 1.4 cm), the sun's way down through them worked out, then laid over each other into one picture that hangs in the plane of the trail, 0.25 m nearer than the shaft. The same arithmetic as `../wash.py`.
   What hangs under each spot of the surface goes into the wave map's second slice: `sun_light` dims beams and the bright net on the sand under it.
5. **Hull.** A pool of one, like the anemones: it adds no animal to the cast, so nobody's dice change. The material makes it ride and turns the propeller.
6. **World.** `Boat` is one of `settled.py`'s list; without `boat.json` it is nobody. Every 90 to 240 minutes by day, never in a strong breeze, and only where the keel has room, 6.0 to 6.6 m behind the glass (at 8 m the water leaves a quarter of its contrast and the hull melts into the ceiling; nearer than 6 the waterline leaves the top of the picture). It glides in from out of sight (30 to 90 s), lies there 2.5 to 7 minutes,
   starts, is gone 15 to 25 s later. Fish take fright by distance alone: a shape overhead counts little, the engine more. This near, fish do gather under it (70 to 130 within 1.5 m in the rehearsal) and 30 to 40 bolt when the engine starts. It is solid to them: `_solid` presses off whatever comes within 35 cm of the wood, nose and tail counted, and puts beside it what would touch it.
   **It has to write to `base` (and to a big school's own `p`)**: `pos` is made from them again each tick, so a push on `pos` alone was forgotten, and a fish came to 2 cm from the keel (24 Dec). A big school also parts for it as it does for a shark (`shoal.py _threats`).
7. **A picture that stands still for some seconds goes on where it was** (SMWake.cpp, `Move`): any gap over half a second used to throw the wake and the wash away, and the driver does stand still here. Only time running back, 30 s missing or a boat over 3 m from where it was starts afresh.

## Checked so far
**Done and passed, 24 Dec**
- The patches fit the tree of 24 Dec 14:00 (`apply.py --to`; three lists of visitors had moved since the morning), all shaders compile (`shadercheck.py`), the C++ builds to AquariumDev (192 s the first time).
- **The plug-in's own passes run in the engine** on Windows' software renderer, a boat lying there with its engine on for 5 s (`boat_check.py`): every value finite, waves -9 to +5 cm, the wash's picture filled, billows and torn edges seen in it. The first run stopped on a render graph rule (a buffer handed over before anything had written it): mended.
- The world service in a copy: without `boat.json` 40 s of messages are the same to the last bit as the unpatched service's; with it a whole visit runs, 0.59 m of room under the keel, up to 121 fish within 1.5 m, 14 take fright at the start, a tick 3.8 ms (99%: 6.2).
- Its tests: see `RESUME.md`.
- 256 points at 30 steps a second against the approved 384 at 60: same wake (correlation 0.98 to 0.99), slopes about 10% gentler, the ride the same to 2 mm.

**Drawn on the P4000 in AquariumBoat, 24 Dec 20:00**: a whole visit as a clip, the reef without a boat old beside new, the cost: `../RESUME.md`. 

## What it should cost (estimates; measured on the P4000 on 24 Dec, 20:20: see `../RESUME.md`)
| | GPU, RTX 4060 | Memory |
|---|---|---|
| Wave map, a step | 0.15 to 0.3 ms (three quarters of the sea's own transform work, plus six light passes) | 7 MB |
| Wash, after the engine has started | 0.4 to 0.8 ms (twice the parcels, four slices, two passes for the light) | 24 MB, of it 18 only within a frame |
| Surface: map reads, the two doubles | 0.1 to 0.3 ms a window, most while the boat is there | 0 |
| Hull, its shadow, the fine sheet, the wash's sheet | 0.2 to 0.5 ms a window | 30 MB (12 with 2048 paint) |
| **No boat there** | under 0.1 ms: a few reads in `sun_light`, `water_volume` and `surface` | the same |

Two windows and a boat: about 1.2 to 2.7 ms on a card that needs 14 to 18 ms for two windows. The 4060 has under 1 GB free: 60 MB fits.

**How to measure**, on the P4000 first, never while a TV is live: `sm.Wake.Boat "6.1 5 84 9"` puts a boat there without the service.
1. The passes: `sea_check --bench` with `--cvar "sm.Wake.Boat=6.1:5:84:9"` (colons: a space ends the argument there), reading the stats SMWake, SMWakeWaves and SMWakeWash as it does SMSea's.
2. The whole frame: the same still in both windows with `sm.Wake 0` and `1`, in turns, five times each (the last round's before and after could not be compared: the card was busy in one of them).
3. Live: `aquarium/handover/tools/pace.py` over one visit, against the ten minutes before it.
Too dear? In this order: 2048 paint, `SM_BoatSea` at 6 cm, half as many parcels, every second frame for the wash.

## What can be compiled without the shared session
- **Shaders of the plug-in and all material HLSL**: `apply.py --to DIR`, then `shadercheck.py DIR`. Off the card, a minute. First.
- **The plug-in's C++**: from that copy, `python -m aquarium.tools.unreal_build --project AquariumDev --jobs 2` (192 s on 24 Dec). It writes only to AquariumDev.
- **The plug-in's shaders for real**: `boat_check.py DIR 5` (`sea_check --project AquariumDev --warp` with a boat that lies there and starts), Windows' software renderer: no card, no lock. It writes the wave map and the wash as pictures to `sm-aquarium/renders/sea/boat`.
- **The world part**: `rehearse.py`: without `boat.json` every message of 40 s must be the same as before; with it, a whole visit.
- **Not without it**: importing the hull, building the materials, placing the level again. `sun_light` and `water_volume` are read by everything lit, and the reef has to be looked at again after them.

## The round in a project of its own (24 Dec, the lead's order)
`unreal/AquariumBoat` in the workspace: a real copy of Aquarium/Content (no links), with its own `work/` (scene.json, import stamps, textures made, session log). `G` holds `tree2` (the patched copy) and `run`.
1. `python mkrun.py G`: `run` = `tree2` with every tool pointed at AquariumBoat, and the encoder's patience at 90 s for today's driver. Never make patches from `run`.
2. `unreal_build --project AquariumBoat` in `run`; the hull `boat.glb` lies in `AquariumBoat/work/`.
3. `./session.sh RUN import "materials water,sun,boat,instances" level`: an editor session of its own on the P4000, 4 to 6 minutes, ended when done. **`instances` is needed**, or the hull wears the grey grid.
4. `engine_record.py SCENE visit.pkl` (one visit as the service sends it), then `./engine.sh RUN visit.pkl NAME win=devtest-l from=3 secs=29`: the engine as it runs live, its video in `AquariumBoat/out/NAME.h265`. `shots=..` takes stills, but each stops the picture for 2 to 4 s; `bench=1` turns sm.Wake off and on, five times each.
5. The reef without a boat, old beside new: `sea=SEC hold=TICK` holds sea and world still; `swap.sh old|new` changes the assets; **the old plug-in has to be built too** (`mkrun.py G base2 runold`), or only the materials are compared. The exact lines: `../RESUME.md`.
Both scripts wait for the shared session's lock between two of its jobs, for a quiet house, and refuse if the card is over 5.2 GB. The copy, the session and an engine each fitted beside the resident session (6.9 of 8.2 GB at most).

## Order of the round
shadercheck, C++, warp run, then in the session: textures and meshes (`boat`, `SM_BoatSea`), materials `water,sun,boat,instances`, the level; a still at rest beside the offline one; under way; the bench;
then the world part (`boat.json` beside `reef.json` switches it on: without the file nothing comes) and `/api/v1/event` `boat`.

## Look at first
- **The wash's brightness.** `SMWashLight` was set on the offline picture, where a little more light makes the cloud flat white. Compare with `boat_wash3.mp4`: lit tops just under white, hollows clearly darker.
- **The hull's brightness from below.** Offline its underside is lit by (0.07, 0.11, 0.14) at the bottom and (0.16, 0.24, 0.32) near the waterline, worked out from the water's light. The engine's ambient may be more: compare, then `Bright` in `M_Boat`.
- The green channel of the hull's normal map, and which way its triangles face (99.9% agree with the normals in the file).
- The step where the fine sheet ends, and the waterline itself.
- The shadow in the beams: the engine blurs its fog over frames, and may soften it.
- The propeller: spread over a sixtieth of a second by a new angle each frame, which the antialiasing has to add up.
- An engine that restarts in the middle of a visit starts the wake from still water.
