# Resume the reef (lead's note, 24 Dec 2026, 08:30)

For whoever leads the reef next. Rules for sharing PC22: `WORKING_ON_PC22.md`. Each job's own note: `wip/<area>/RESUME.md`. Scripts named below: `wip/lead/`.

## The graphics driver freezes (24 Dec, 14:50): nothing goes live until this is gone
- Measured (`tools/driver_stall.py`, five small programs side by side for 75 s): a driver query and an encode on EITHER card all stopped at the same moments, over 30 s each time (at 0 and at 53 s); 50 Linux programs meanwhile never took 0.1 s; Windows programs at worst 6.7 s.
- What it does to the reef: at 14:38 the engine ended itself ("the video encoder has stopped answering"), at 14:40 it took over 100 s, at 14:44, already loaded, it sent 89 pictures in a minute with gaps of 21 s.
- Cause not known. Since 11:21 Windows was slow to start programs; 11:29 the driver of the RTX 4060 was reset; wsl.exe 17264 (VS Code's) spins on 8 processors since 11:24. A restart of the PC clears all three; the owner has been asked. Afterwards: run the test again BEFORE any engine is judged.
- The near school (29e9f8e95) is still unseen in the real picture for this reason.

## Live now
- Slot `Live_b` (24 Dec, 07:46): the sandy reef, the new sea, wind, bending fish, anemones with clownfish, the darker night, silver-blue fusiliers, **the six small animals**, the big tank of 05:56 and the day's plug-in. `Live_a` is the same without
  the small animals (`publish --back`: the service then notes their meshes as missing and the reef runs on). **Publish with `publish --only <files and folders of the project>`:** without it the whole build project goes, other sessions' unfinished work included.
- One service, several scenes (`aquarium/exhibits/<name>.yaml`): both screens show the scene last asked for. A change of scene keeps the engine: 4 to 7 s (`docs/AQUARIUM.md`, op `map`).
- Fish live in, feed on and hide among the corals, and come close to the glass now and then: `reef-life.md`. Large schools, near, middle and far: `schools.md`. To see one: `POST :8707/api/v1/event {"name": "big_school"}`.
- Light: every hour of the day looked at in both windows on 24 Dec; the animals' shadows on the sand are proved, down to 6 cm fish (`wip/light/RESUME.md`).
- Wind is on the Room page beside Daylight: one slider each with an Auto button. At 0 % the water is flat.
- The aquarium is not kept loaded (owner, 24 Dec): it unloads 10 minutes after the last viewer; a start takes about 21 s, the first after a publish 60 to 80. The owner's start of 09:17 (47 s, then stuttering, controls dead) had four causes, all removed: Unreal read 10,000 package heads (`-AssetGatherAll=false`); builders' jobs filled the processor (`builder_cpu.sh` pauses them while somebody watches); `/status` read the Windows disk in the loop that carries the video; and the video went through `wslrelay` (`config._own_address`). **Never touch `/mnt/c` in the service's loop**: it logs "the loop was held" when something does. While it loads the scene shows dim moving water, its name and how far it is, and fades up only after a good second of even pictures (`Loading`, `Fade` in `sources/aquarium.py`; owner, 24 Dec: never an empty motionless image).
- Both windows at 2560x1440 on the RTX 4060: **60 frames a second** with a thousand fish in view (render thread 12 ms, card 14.5), and in the big tank (13 and 9), since three engine settings in `deployments/finsbury/services/sm-aquarium.env` (24 Dec, 05:55).
  Anything else that draws on that card shows at once: a browser page took half of it and left the reef 23.
- After a change to the world's compiled loops, run `python -m aquarium.service.world.compiled` before the world starts. It must print `not reached: none`.
- A new material's first draw on a card can stop the picture for up to 17 s. The supervisor allows for it (`FIRST_GAP_S`).

## In hand
| Job | State | Notes |
|---|---|---|
| Fishing boat | the water is approved; the hull's clip waits for the owner's answer on the review page. If yes: `wip/boat/unreal/PLAN.md` | `wip/boat/` |
| The Unreal queue | running (`screen` session `aquarium-jobs`, log `logs/aquarium_jobs.log`). Start again: `screen -dmS aquarium-jobs bash -c 'exec taskset -c 14-19 nice -n 10 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs run --make-way-for north-screen,south-screen,devtest-l,devtest-r >> logs/aquarium_jobs.log 2>&1'` | `WORKING_ON_PC22.md` |

## Next, in order
1. The 21 s of a start are the editor starting (14 s of it; 317 plug-ins): a short plug-in list, then a cooked stand-alone program, are being tried in the private copy `unreal/FastStart` (`wip/fast-start/RESUME.md`).
2. The boat: the owner said yes (24 Dec, 09:24), with **more turbulence and churn from the propeller under water**. `wip/boat/unreal/PLAN.md`.
3. A long soak, `test_the_runner` on a quiet PC, a parrotfish that took 160 s to reach its bed.

## Known red tests
- `test_a_tick_fits_in_its_sixtieth` fails now and then while other jobs run on this PC (4.7 to 6.5 ms against 5); it passed on 24 Dec, 07:50, with everything in.

## Promised to the owner
- Both windows are looked at before anything goes live; nothing noticeably slower is published.
- The boat's next clip comes to the owner before Unreal.
