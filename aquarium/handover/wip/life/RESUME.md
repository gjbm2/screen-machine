# Reef life: animals that live with the corals. Where it stopped, 23 Dec

Nothing of this is live or in `aquarium/service/`. No repo file outside this folder was changed.

## What is here
- `features.py`: behaviours 1 to 3. Goes to `aquarium/service/world/features.py`.
  1. Dascyllus and chromis own branching heads, drop in together, come out one by one.
  2. Parrotfish graze from boulder to boulder, mouth on the coral, a wrasse sometimes trailing (GUESS for our species).
  3. Snappers, sweetlips and the grouper lodge under overhangs; the grouper comes out to look.
- `features_456.py`: the same plus 4 to 6 (angelfish and bannerfish circling and pecking a colony; a short dascyllus rush at grazers; the cleaner on one big coral), `keep_off` and `passer_by`. **Never run.**
- `brain_and_sim.patch`: my calls in brain.py and sim.py, against HEAD at the time of this commit. `tools/hooks.py <world dir>` makes the same change to a clean copy and stops if a line it needs has moved.
- `test_features.py`: 3 tests, for `aquarium/service/tests/`.
- `reef-life-draft.md`: draft of the note asked for at `aquarium/handover/reef-life.md`, with sources and guesses.
- `tools/`: `go2.sh` (runs in the scratch tree; needs absolute script paths; its paths point at the old scratchpad), `smoke.py` who lives where, `scan.py` who is hiding and when, `near.py` how near a hunter comes to each colony, `measure.py` before/after, `clip.py` preview through one window.

## What has been run
- The 3 tests passed on an earlier version. **Not rerun** since: places judged by what the windows see, tighter clouds round their own head, and colonies reacting to a passing hunter.
- Newest version, one headless run on the draft reef (scene_next, seed 1, shark sent at 30 s): right-hand chromis (40) dropped at about 34 s, dascyllus (8) at 58 s and chromis (100) at 60 s as the shark went by in view. Emptying out took about 90 s for each, one by one. No errors.
  - The first drop came while the shark was out of the window's view, so its cause could not be seen. The lead wants a visible cause: make `_passes_by` also ask that the hunter is shown.
  - Three colonies dropping on one pass may be too much. `WARY` (2.2) and `NERVOUS` (0.6) are guesses.
- Without coral sizes in the scene file the world was byte-identical to before (that test, earlier version).
- On scene_next `World.event("trevally")` returned False once: "no clear way through the tank for trevally". Cause not looked into.

## Never watched
- The newest version, in any clip. The tighter clouds, the drop and the coming out have only been seen as numbers.
- The right window at all. The one clip watched (left, seed 1, 36 s, older version) showed: snappers and grouper resting under the overhang, a parrotfish feeding head down for about 5 s, a wrasse passing; humbugs and chromis too loose round their heads (hence the tightening); snappers rather still.
- That clip was left out of git: /tmp/claude-1000/s/275215689325/scratchpad/life/left_calm.mp4 (may be gone).

## Before/after numbers
**There are none.** `measure.py` has never run to the end; it was stopped to spare the PC, and the lead asked for it to wait until the sea was published.

## New animals
The list has not been worked out. The lead's examples to consider: hawkfish, shrimp and goby pair, porcelain crab or anemone shrimp, butterflyfish pairs.

## Next steps
1. Make a scratch copy of `aquarium/{service,scene,tools}` from HEAD, run `tools/hooks.py` on its world folder, add `features.py` and the test.
2. Make a drop need a shown hunter, rerun `scan.py`, then the 3 tests.
3. Clip with 1 to 3 in it, both windows, watch frame by frame, send the lead the path.
4. World and night tests on the changed tree, on the present reef and scene_next (6 cm a tick, no fish in rock, step time).
5. Before/after with `measure.py` (`old` and `new`, seeds 1 and 2, about 300 s each).
6. Land 1 to 3 in one commit with the note and its link in `aquarium/handover/README.md`. Tell the anemone builder (a644189bbbfeabb02), who is waiting to lay theirs on top of brain.py, and the lead.
7. Then 4 to 6: run, test, add the `keep_off` call in `brain._inside`, land separately. Then the new-animals list.

What the lead asked for, 23 Dec: 1 to 3 first; a colony drops a few times an hour, 20 s to 2 min to come out; the rush at grazers mild and rare; no sizes in the scene file means animals behave as now; read sizes from the published scene's own file, never the workspace index; one process at a time until the sea was published.
