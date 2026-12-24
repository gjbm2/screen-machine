# Reef life: animals that live with the corals. Where it stands

Nothing of this is live or in `aquarium/service/`; the lead lands it. Working copy: `/tmp/claude-1000/s/275215689325/scratchpad/life2` (`tree2` = HEAD 0f9c5f116 + 1 to 3; `tree456` = that + 4 to 6;
`base2` = HEAD alone; `new` = a copy of the published scene). `rebase.sh` there makes them afresh from HEAD; `save.sh` copies the state into this folder; `tools/go.sh <tree> ...` runs Python in one.

## Behaviours 1 to 3: lay them into a tree
`features.py` -> `service/world/`, `test_features.py` -> `service/tests/`, `patch -p1 < one_to_three.patch` (brain.py, sim.py, programme.py: a few lines each; test_world.py: the message now has the
anemones' rows too, without which the world tests fail on the new reef with or without this).

What and why: `reef-life-draft.md`. Nothing is timed for the viewer: a colony goes in for a hunter it can see and that comes nearer than it likes; no limit across colonies.

## Done / next
Running since 01:32 in the working copy: `laneA.sh` (feature tests to `tf.txt`, then world, night, anemone tests to `tw_tree.txt`), `laneB.sh` (20 seeds started: `starts.txt`; drops: `out_drops_*`; before/after: `me_old*`, `me_new*`; tests of 4 to 6: `tf456.txt`).
- [x] clips of both windows watched (`clips/left_123.mp4`, `clips/right_123.mp4`, before the humbugs moved out of an anemone): drop, coming out, grazing, the grouper's look, the snappers all looked right
- [x] fixed on the way: a colony that lived in an anemone; a cloud with no free place, which stopped the world (seed 2)
- [x] step cost on the new reef, side by side: 3.19 ms before, 3.08 after (quickest quarter), 10.6 and 10.3 at the 99th percentile. The two speed checks in test_world fail here on a busy machine, also on the reef without corals, where this does nothing
- [ ] last full run of the tests on the final version, before/after numbers, a last clip, 4 to 6
- [x] list of possible new animals: `new-animals.md`

## Found on the way
- **Trevally never come**, on the old reef or the new, without any of this: 0 of 25 calls (`tools/visits.py`). `streams.open_water` looks for room to circle at x -1.3 to 1.6, which the two windows do not show. For the schools builder.
- The shark's route comes through in 1 draw of 7 on the new reef (5 of 8 on the old); an event has 12 draws and tries again 5 to 30 s later, so it is only a little late.
