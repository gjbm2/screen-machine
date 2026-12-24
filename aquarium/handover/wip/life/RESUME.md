# Reef life: animals that live with the corals. Where it stands

Nothing of this is live or in `aquarium/service/`; the lead lands it. Working copy: `/tmp/claude-1000/s/275215689325/scratchpad/life2` (`tree2` = HEAD 0f9c5f116 + 1 to 3; `tree456` = that + 4 to 6;
`base2` = HEAD alone; `new` = a copy of the published scene). `rebase.sh` there makes them afresh from HEAD; `save.sh` copies the state into this folder; `tools/go.sh <tree> ...` runs Python in one.

## Behaviours 1 to 3: lay them into a tree
`features.py` -> `service/world/`, `test_features.py` -> `service/tests/`, `patch -p1 < one_to_three.patch` (brain.py, sim.py, programme.py: a few lines each; test_world.py: the message now has the
anemones' rows too, without which the world tests fail on the new reef with or without this).

What and why: `reef-life-draft.md`. Nothing is timed for the viewer: a colony goes in for a hunter it can see and that comes nearer than it likes; no limit across colonies.

## Done / next
- [x] 4 feature tests pass
- [x] `tools/drops.py`, seeds 1 and 2, ten shark passes: nine drops, each with its shark in that window's picture at the moment (a colony now gets a coral 0.7 m or more inside the picture; distance is judged at the coral)
- [x] 38 of 40 world, night and anemone tests on the new reef (version before the last two edits); the two that fail are the speed checks, on a busy machine: compare `ab_base.txt` and `ab_tree.txt`
- [ ] the same tests on the last version (`tools/safe.py` before/after), [ ] clips of both windows (an earlier version watched: the drop, the grazing, the grouper's look and the snappers looked right; humbugs lowered since)
- [ ] measure.py before/after, [ ] 4 to 6: `test_features_more.py`, clip, patch, [ ] animals list

## Found on the way
- **Trevally never come**, on the old reef or the new, without any of this: 0 of 25 calls (`tools/visits.py`). `streams.open_water` looks for room to circle at x -1.3 to 1.6, which the two windows do not show. For the schools builder.
- The shark's route comes through in 1 draw of 7 on the new reef (5 of 8 on the old); an event has 12 draws and tries again 5 to 30 s later, so it is only a little late.
