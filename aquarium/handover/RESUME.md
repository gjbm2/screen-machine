# Resume the reef (lead's note, 24 Dec 2026, 05:45)

For whoever leads the reef next. Rules for sharing PC22: `WORKING_ON_PC22.md`. Each job's own note: `wip/<area>/RESUME.md`. Scripts named below: `wip/lead/`.

## Live now
- Slot `Live_a` (24 Dec, 05:56): the sandy reef, the new sea, wind, bending fish, anemones with clownfish, the darker night, silver-blue fusiliers, the big tank with its new light and skins, and the day's plug-in. `Live_b` is the same with
  the big tank before that (`publish --back`). **Publish with `publish --only <files and folders of the project>`:** without it the whole build project goes, other sessions' unfinished work included.
- One service, several scenes (`aquarium/exhibits/<name>.yaml`): both screens show the scene last asked for. A change of scene keeps the engine: 4 to 7 s (`docs/AQUARIUM.md`, op `map`).
- Fish live in, feed on and hide among the corals, and come close to the glass now and then: `reef-life.md`. Large schools, near, middle and far: `schools.md`. To see one: `POST :8707/api/v1/event {"name": "big_school"}`.
- Wind is on the Room page beside Daylight: one slider each with an Auto button. At 0 % the water is flat.
- The aquarium is not kept loaded (owner, 24 Dec): it unloads 10 minutes after the last viewer; a first start takes about 35 s.
- Both windows at 2560x1440 on the RTX 4060: **60 frames a second** with a thousand fish in view (render thread 12 ms, card 14.5), and in the big tank (13 and 9), since three engine settings in `deployments/finsbury/services/sm-aquarium.env` (24 Dec, 05:55).
  Anything else that draws on that card shows at once: a browser page took half of it and left the reef 23.
- After a change to the world's compiled loops, run `python -m aquarium.service.world.compiled` before the world starts. It must print `not reached: none`.
- A new material's first draw on a card can stop the picture for up to 17 s. The supervisor allows for it (`FIRST_GAP_S`).

## In hand
| Job | State | Notes |
|---|---|---|
| Six small animals | fire gobies, watchman goby with shrimp, hawkfish done and good to look at; butterflyfish, moray and tree worms in work. Then: joined, tests, import and materials in Unreal, publish by named files. The owner wants them just done | scratch copies; `wip/life/new-animals.md` |
| Fishing boat | the water is approved; the hull's clip waits for the owner's answer on the review page. If yes: `wip/boat/unreal/PLAN.md` | `wip/boat/` |
| The Unreal queue | running (`screen` session `aquarium-jobs`, log `logs/aquarium_jobs.log`). Start again: `screen -dmS aquarium-jobs bash -c 'exec taskset -c 14-19 nice -n 10 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs run --hold-for north-screen,south-screen >> logs/aquarium_jobs.log 2>&1'` | `WORKING_ON_PC22.md` |

## Next, in order
1. Land the small animals.
2. Light: a low sun and a late afternoon on the new reef; the animals' shadows on sand (on in the code, never proved: `wip/light/RESUME.md`); strong wind (100 %) looked at on the live screens.
3. A Spectre card for the service, a long soak, `test_the_runner` on a quiet PC, a parrotfish that took 160 s to reach its bed.

## Known red tests
- `test_a_tick_fits_in_its_sixtieth`: 5 to 6 ms against a limit of 5 on this PC with other jobs running, with and without the large schools.

## Promised to the owner
- Both windows are looked at before anything goes live; nothing noticeably slower is published.
- The boat's next clip comes to the owner before Unreal.
