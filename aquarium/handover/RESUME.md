# Resume the reef (lead's note, 24 Dec 2026, 02:15)

For whoever leads the reef next. Rules for sharing PC22: `WORKING_ON_PC22.md`. Each job's own note: `wip/<area>/RESUME.md`. Scripts named below: `wip/lead/`.

## Live now
- Slot `Live_a` (published 24 Dec, 01:53): the sandy reef, the new sea, wind, bending fish, anemones with clownfish, the darker night, and the big tank's level beside it. `Live_b` is the same reef without the tank; `python -m aquarium.tools.publish --back` returns to it.
- One service, several scenes (`config.EXHIBITS`): both screens show the scene last asked for.
- Wind is on the Room page beside Daylight: one slider each with an Auto button. At 0 % the water is flat.
- Large schools: rivers of 120 to 1,000 fusiliers and a far school that hangs and goes round (`schools.md`). To see one: `POST :8707/api/v1/event {"name": "big_school"}`.
- The aquarium is not kept loaded (owner, 24 Dec): it unloads 10 minutes after the last viewer, and a first start takes about 36 s.
- Both windows at 2560x1440 on the RTX 4060: 43 to 46 frames a second. Unreal's render thread is the limit (23 ms), not the card (18 ms).
- After a change to the world's compiled loops, run `python -m aquarium.service.world.compiled` before the restart (about 3 minutes). It must print `not reached: none`; a loop it misses is compiled in the running tank, which then stands still for seconds.
- A new material's first draw on a card can stop the picture for up to 17 s. The supervisor allows for it (`FIRST_GAP_S`). After a publish, `wip/lead/warm.py <seconds>` holds both windows open until that is over.

## In hand
| Job | State | Notes |
|---|---|---|
| Reef life | fish using corals and anemones: written, its own tests pass; being refitted onto the large schools. Then the lead looks at the clips and lands it | `wip/life/` |
| Fishing boat | the owner approved the water (24 Dec, 00:01). Now the hull: a new clip for the owner to judge, before anything goes into Unreal | `wip/boat/` |

## Next, in order
1. Land reef life.
2. Speed with two windows: the render thread, from 23 ms towards 16 (`SMView.cpp`, about 250 instanced components).
3. Light: a low sun and a late afternoon on the new reef; the animals' shadows on sand (on in the code, never proved: `wip/light/RESUME.md`); strong wind (100 %) looked at on the live screens.
4. Schools, step two: visits still wait for each other (`QUIET_S` in `programme.py`), so sharks and schools seldom meet; visitors' ways are still drawn in front of the windows (`streams.in_sight`), which sits badly with the owner's ruling that nothing is staged.
5. The jellyfish session's points message, when it is ready.
6. A Spectre card for the service, a long soak, `test_the_runner` on a quiet PC, a parrotfish that took 160 s to reach its bed.

## Known red tests
- `test_a_tick_fits_in_its_sixtieth`: 5 to 6 ms against a limit of 5 on this PC with other jobs running, with and without the large schools.

## Promised to the owner
- Both windows are looked at before anything goes live; nothing noticeably slower is published.
- The list of possible small new animals (`wip/life/new-animals.md`) comes to the owner before any is built.
- The boat's next clip comes to the owner before Unreal.
