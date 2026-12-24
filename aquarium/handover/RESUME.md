# Resume the reef (lead's note, 24 Dec 2026, 00:15)

For whoever leads the reef next. Rules for sharing PC22: `WORKING_ON_PC22.md`. Each job's own note: `wip/<area>/RESUME.md`. Scripts named below: `wip/lead/`.

## Live now
- Slot `Live_a` (published 23 Dec, 23:53): the sandy reef, the new sea, anemones with clownfish, the darker night. `Live_b` is the old reef with the new sea; `python -m aquarium.tools.publish --back` returns to it.
- Measured with nothing else on the RTX 4060, both windows at 2560x1440 (`direct.py`): 39 frames a second each; Unreal's render thread 24 ms (the limit), GPU 15 ms, world step p99 12 ms, 6.8 of 8.2 GB used.
- The new reef has not yet been looked at on the Lab's own screens: they were lent to the fire tests that evening.
- The draft is now the standard reef (`scene/`, `assets/framework/` in the workspace): `AQ_DRAFT` is not needed. The old reef is kept in `scene_before_24dec` and `assets/framework_before_24dec`; `scene_next` and `assets/framework_next` are leftovers of the draft.
- A new material's first draw on a card can stop the picture for up to 17 s. The supervisor allows for it (`FIRST_GAP_S`). After a publish, `wip/lead/warm.py <seconds>` holds both windows open until that is over.

## In hand
| Job | State at 00:15 | Notes |
|---|---|---|
| Breeze and bending bodies | the round in Unreal began at 00:07 (`round.py`, one lock hold; `--from <step>` goes on, `--undo` puts everything back). Its patches are in the working tree from its second step on: **don't restart the aquarium service or publish until it is finished**. Then: look at the stills at Breeze 0, 0.5 and 1 and the fish clips, publish, restart, `warm.py`, `direct.py`, commit, and `setting.patch` last | `wip/plugin-round/RESUME.md` |
| Large schools | rivers of up to 1,000 fish and a far school first, the fright from the shark second; tests running on the new reef | `wip/schools/` |
| Reef life | fish using corals and anemones: behaviours 1 to 3 first, then 4 to 6, then a list of possible small new animals for the owner | `wip/life/` |
| Fishing boat | the owner approved the water (24 Dec, 00:01). Now the hull: a new clip for the owner to judge, before anything goes into Unreal | `wip/boat/` |

## Next, in order
1. The Lab on the new reef, both screens looked at, once the fire tests have let the screens go.
2. After the round: the big tank's three short holds, then the jellyfish session's points message (built on the round's plug-in).
3. Scene switch (`wip/switch/`, the jellyfish session's patch): its own commit and its own restart.
4. Land the large schools, then reef life.
5. Light: a low sun and a late afternoon on the new reef; the animals' shadows on sand (on in the code, never proved: `wip/light/RESUME.md`).
6. Speed with two windows: the render thread, from 24 ms towards 16 (`SMView.cpp`, about 250 instanced components).
7. A Spectre card for the service, a long soak, `test_the_runner` on a quiet PC, a parrotfish that took 160 s to reach its bed.

## Promised to the owner
- Both windows are looked at before anything goes live; nothing noticeably slower is published.
- The list of possible small new animals comes to the owner before any is built.
- The boat's next clip comes to the owner before Unreal.
