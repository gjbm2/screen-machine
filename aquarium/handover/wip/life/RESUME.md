# Reef life: animals that live with the corals. Where it stands

Nothing of this is live or in `aquarium/service/`; the lead lands it. Working copy: `/tmp/claude-1000/s/275215689325/scratchpad/life2` (`tree` = HEAD of 23 Dec 23:12 + the anemones' hooks + this;
`base` = the same without this; `next` = a copy of scene_next). `save.sh` there copies the state into this folder.

## Lay it into a tree (after `wip/anemones/hook.py`)
`features.py` -> `service/world/`, `test_features.py` -> `service/tests/`, then `patch -p1 < brain_and_sim.patch` (brain.py, sim.py, programme.py: a few lines each).

## Behaviours 1 to 3
1. Dascyllus and chromis own branching heads, drop in together, come out one by one. **A drop needs a hunter that is shown in that colony's window**, by both ways in: the pass (`_passes_by`)
   and the older bolt at close quarters (`watch` cuts the colony's reaction distance to 0.3 while the hunter is out of view). One colony a pass; the others draw in, and bolt only if it comes within
   0.55 of their reaction distance. The unseen "startle" no longer picks a cloud that has a coral of its own. Tested.
2. Parrotfish graze from boulder to boulder, a wrasse sometimes trailing.
3. Snappers, sweetlips and the grouper lodge under overhangs. Snappers now shift a little all the time (`_shoal`).

## Done / next
- [x] 4 feature tests pass (377 s on a busy machine). Rerun after the last edits.
- [ ] clips of both windows, [ ] world and night tests on the new reef, [ ] measure.py, [ ] 4 to 6 (`features_456.py` is the OLD file plus 4 to 6: carry its additions over), [ ] animals list

## Found on the way
- **Trevally never come**, on the old reef or the new, without any of this: 0 of 25 calls (`tools/visits.py`). `streams.open_water` looks for room to circle at x -1.3 to 1.6, which the two windows do not show. For the schools builder.
- The shark's route comes through in 1 draw of 7 on the new reef (5 of 8 on the old); an event has 12 draws and tries again 5 to 30 s later, so it is only a little late.
