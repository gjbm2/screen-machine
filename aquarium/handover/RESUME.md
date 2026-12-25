# Resume the reef (lead's note, 24 Dec 2026, 08:30)

For whoever leads the reef next. Rules for sharing PC22: `WORKING_ON_PC22.md`. Each job's own note: `wip/<area>/RESUME.md`. Scripts named below: `wip/lead/`.

## After the PC's restart (24 Dec, 19:35)
- Up again: services, build session (P4000, 44 s to come up), queue runner (commands: `WORKING_ON_PC22.md`; runner: `screen -dmS aquarium-jobs bash -c 'exec taskset -c 14-19 nice -n 10 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs run --adapter 1 --make-way-for north-screen,south-screen,devtest-l,devtest-r >> logs/aquarium_jobs.log 2>&1'`). `driver_stall.py`: healthy, nothing over 1.3 s.
- **Starts of the reef on both Lab screens, one run each** (`tools/lab_start.py OUTDIR aquarium-reef 75`): the first after the reboot, engine live at 93 s (37 s of it before the engine's log begins); the next from engine off, **fish and moving water on both at 22 s**; with the engine still loaded, 6 s. Loading picture at 5 to 6 s each time.
- Two windows then draw at 36 to 42 frames a second, the world at 3 to 5 ms a step and never late.
- **The build session died at 21:57** (a level opened while a failed render was still in play; mended in `scene_still.py`). Since then the runner starts a new session itself when the last one is dead or stuck, on the card given with `--adapter`; a second death within 15 minutes waits for the lead.
- **The kept world** (`world/saved.py`) is now known by the scene files that its own code names, no longer by every file of `aquarium/scene` (each edit of another scene threw the reef's away, and a start then built it: 9 to 19 s), and the service builds both day and night ahead, whatever scene was shown last.
- **Published since**: jellies (19:35), big tank (af86a56ff, 20:26: slot `Live_b`; from off to animals on both Lab screens 25 s, 55 to 59 frames a second). `publish --back` returns to `Live_a`, which has the jellies and the OLD tank's level: take the tank's three files back with it.
- **Open ocean published** (22:55, slot `Live_b` again; preset `aquarium-open-ocean`, 7d2163253). From a live reef to school and sharks on both Lab screens 9 s; the reef from off, out of the same slot, 27 s. No missing shaders. **Two windows on the RTX 4060: 29 to 33 frames a second, card 31 to 34 ms and full** (one run, shared card); the 45,000 sardines are the likely place to save (base pass and velocities, `wip/open-ocean/engine.md`), not yet tried. `publish --back` returns to `Live_a`: the same without the open ocean, whose menu entry would then not start.
- **Open ocean's second version is live** (25 Dec, 00:14, slot `Live_a`; d68ad6f20: light meshes for the far fish, every line drawn, FXAA). Both Lab screens, Auto off, one run: 44 to 46 frames a second, card 17 to 20 ms. In the slot too, not in the menu: the cichlid tank and `TankShell`; the tank then needs only its record and a restart.
- **`tools/lab_start.py` ran with Auto on until 25 Dec, 00:14:** the renderer then lays effects over the picture after 20 s (the owner saw a mesh of triangles) and they take part of the same card. Every Lab frame rate in this file that came from that script before then reads too low or uneven: do not compare with them. It sends `auto: false` now. The Aquarium modes always had Auto off.
- **Open ocean's two screens look at the one school from 90 degrees apart** (owner, 25 Dec; 6024a882c; live since 00:24:53): the record's `around: {at, turn}` (`views.py`, `_around`), only for that scene; every other scene's windows compared, identical. Live, both screens, Auto off: 42 to 53 frames a second. Nine simulated minutes: no shark through a pane, nearest about 0.8 m behind it.
- **The cichlid tank and the big tank's next version are live** (25 Dec, 00:56, slot `Live_a`), with the jellies' cure for the black hole (M_JellyMoon, not yet looked at on a screen). One run each on both Lab screens, Auto off: big tank 47 to 48 frames a second, card 19 ms; cichlid 35 to 45, 24.6 ms. A new scene needs a restart of the service before it can be chosen. A tank whose animals' numbers change needs its scene file in place at the same restart as its level.
- **HDR** (owner, 25 Dec: "we should just try it"; always on, art and live): the TVs' new software is being built beside the old (`media-server/remote-scripts/wayland/hdr/`), a first HDR clip and the plan for the live path in `wip/hdr/`. Art: X2HDR (a LoRA for FLUX.1-dev) for new stills, LumiPic for old ones; nothing tried yet. **01:23: the new TV software is installed on the mini-PC at `/opt/kiosk-hdr`, not started** (no sudo rule; over: `systemctl start kiosk-hdr.service`, back: `systemctl start kiosk.service`; `~/kiosk-hdr/kiosk-hdr.env` holds HDR off on both TVs until it is changed). **05:10: tried on the north TV: true 10 bit HDR at 4K60 with nothing dropped, and back clean** (`media-server/remote-scripts/wayland/hdr/trial/README.md`). The TVs are on the old kiosk until the owner has compared by eye (`tv_trial.py --show 10bit-colour`, start it when they are in the room and say so first). The live route (PLAN.md way 3) is being built, off by default.
- To do when nobody is at the Lab: old, new and mix (new fish, old record) in turns, Auto off.
- **No boat comes for now (25 Dec, 03:40): `boat.json` taken out of the slot again.** A whole visit on the Lab screens showed its wash cut off by a straight vertical edge in the left window as it pulls away (`wip/boat/stills/18_lab_cut_edge/`). Its code and assets stay live; the file goes back when that is mended. The cut edge is mended (8ff460691, not published); a hard outline where the wash meets the reef in the right window is being mended before it goes back.
- **The fishing boat is live** (owner's yes, 25 Dec 00:01; live 03:20, slot `Live_a`; 0c6e89783, 6f8645482): `wip/boat/`. `scene/boat.json` in the slot switches it on; `--only` publishes carry it along, a publish of the whole project does not: put it back by hand. To call one: `POST :8707/api/v1/event {"name":"boat"}`. One run on both Lab screens, Auto off: 44 to 47 frames a second with the boat gliding in (32 s from off). With the new plug-in the four other scenes ran 34 s each and looked right: open ocean 45 to 48, big tank 60, cichlid 46 to 48, jellies 60. Way back: `publish --back` (Live_b: everything but the boat). The projects `AquariumBoat` (14 GB) and `AquariumBoatPub` (2.5 GB) and `~/.local/state/screen-machine/parked-24-dec` are left over from it.
- **Big tank sharks** (8a1de2ccc) live since 01:54; **open ocean's shark-at-the-glass fix** (dd98c2fc2) is world code, live since the restart of 03:20.
- **After the app restart of 25 Dec, 01:03**: a copy of all uncommitted work of that moment is in `~/.local/state/screen-machine/uncommitted-25-dec`.

## The start (24 Dec, 18:20): what was wrong and what is still slow
The owner started it at 17:36 and it never came. Four faults, all mended and live:
- The scene waited for its window's edge, a 35 MB file read from C: (23 s), and the room gives a scene 15 s: cancelled and begun again, for ever. It is built beside the scene now, from a local copy (`_lib/portal.py`, `sources/aquarium.py`).
- `session_ready_s` in finsbury's `room.yaml` is 30, so that only the owner's 30 s rule ends a try.
- The reef faded up with still water and no fish for 20 s, because a picture from the engine counted as live. Pictures now wait for the world's first state (`WORLD_S`, 60 s at most).
- The world took 40 s to build. It is built once and read back (`world/saved.py`), tick for tick the same, ready 4 to 6 s after the click. While nobody watches, the service builds it ahead when code, scene, windows or night changed. A scene takes part by giving its World a `warm()`; so far only the reef does.
A start from nothing, one run, full PC, 18:16: loading screen at 14 s, engine's first picture at 63 s, the reef with its fish at 66 s. **The engine is now all of it**: 20 s before its log begins, then 31 s. Next: `wip/fast-start` (short plug-in list or the stand-alone program), with the next publish.
Both windows from nothing, one run, 18:20: loading screens at 13 and 18 s, engine 67 s, both reefs with fish and moving water at 71 and 72 s, first try. A script starts both with one `PUT /api/v1/room/targets` (`{"values": {"screens.devtest-l": {"live": {...}}, ...}}`): two `PUT /screens/{id}` in the same instant lose the first.

## The graphics driver can freeze (24 Dec): test it before judging any engine
- `python3 aquarium/handover/tools/driver_stall.py` (75 s). Healthy: nothing failed, driver queries under 2 s. **Healthy since about 17:16.** From 11:30 at the latest until some time after 16:40 it was not: about 42 s of every 58 every call into the driver stood still, on both cards.
- What set the rhythm: `C:\Users\Greg\monitor-wake-test\display-watch.ps1`, a logger of the desktop's monitors (since 10 Dec; not ours, do not stop it without the owner). It asks the 4060's driver which screens are there, then sleeps 15 s; the question took 42 s. The driver was frozen in 66 of the 68 s in which it was busy, in 1 of the 44 s in which it was not.
- Why the question took so long is not known. Both resets of the RTX 4060 (11:29, 16:40) came 5 to 7 minutes after the monitors were switched on (11:24, 16:33: that script's log). The P4000 failed once, at 17:07 (the build session died).
- While it froze: engines ended with "the video encoder has stopped answering", starts took minutes, frames were lost. Throw away every timing of 24 Dec between 11:20 and 17:16.
- The near school is seen in the real picture (17:21, both windows, 54 to 60 pictures a second): right.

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
| The Unreal queue | running (`screen` session `aquarium-jobs`, log `logs/aquarium_jobs.log`). Start again: `screen -dmS aquarium-jobs bash -c 'exec taskset -c 14-19 nice -n 10 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs run --adapter 1 --make-way-for north-screen,south-screen,devtest-l,devtest-r >> logs/aquarium_jobs.log 2>&1'` | `WORKING_ON_PC22.md` |

## Next, in order
1. The 21 s of a start are the editor starting (14 s of it; 317 plug-ins): a short plug-in list, then a cooked stand-alone program, are being tried in the private copy `unreal/FastStart` (`wip/fast-start/RESUME.md`).
2. The boat: the owner said yes (24 Dec, 09:24), with **more turbulence and churn from the propeller under water**. `wip/boat/unreal/PLAN.md`.
3. A long soak, `test_the_runner` on a quiet PC, a parrotfish that took 160 s to reach its bed.

## Known red tests
- `test_a_tick_fits_in_its_sixtieth` fails now and then while other jobs run on this PC (4.7 to 6.5 ms against 5); it passed on 24 Dec, 07:50, with everything in.

## Promised to the owner
- Both windows are looked at before anything goes live; nothing noticeably slower is published.
- The boat's next clip comes to the owner before Unreal.
