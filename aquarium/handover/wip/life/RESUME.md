# Reef life: animals that live with the corals. Where it stands

**Landed 24 Dec, 05:22**, with the outings: `aquarium/handover/reef-life.md`. This file is the record of the checks; paths to the patch below are history. `new-animals.md`: six of its list are being built.

**One patch, all six behaviours: `reef-life.patch`**, against e3a94f510 (24 Dec, 03:22): `patch -p1 < aquarium/handover/wip/life/reef-life.patch`.
New: `world/features.py`, `tests/test_features.py`, `tests/test_features_more.py`; a few lines each in brain.py, programme.py, sim.py. No compiled loops in it.

Working copy: `/tmp/claude-1000/s/275215689325/scratchpad/life2` (`baseN` = e3a94f510; `treeN` = that + this patch; `new` = the published scene). `save.sh` there writes the patch and tools here;
`tools/go.sh <tree> ...` runs Python in one.

**Where a resident's next place to swim to is chosen** (brain.py with the patch in): `Brain._bout`, ten candidates `to`, kept or not by the lines `ok &= ...`; `w.windows.sees(to, -0.2) | (rng.random(m) < 0.25)` there keeps three quarters
in a picture, and `a.z_most` is how near the glass. Homes: `terrain.homes(...)` in `Brain.__init__`. Species with corals get theirs in `features.py` first: `settle` (home) and `decide` (next move); `NEAREST_M` = 1.1 m there.

## Checked
- The windows are out of everything an animal decides (owner, 24 Dec: no animal knows where the TVs are): mouthfuls, the grouper's look-out, the corals that angelfish go round.
  Which coral a group *lives* at is still chosen, at the start, among those a window shows, as brain.py does for all residents. For the lead to judge.
- Feature tests 8 of 8, on the big schools tree and on e3a94f510. All compiled loops reached.
- Drops on e3a94f510, seed 2, 3 passes of the shark: one, 100 chromis, the shark 1.5 m off and in the picture; all in within 3 s, out again after 69 s. With the shark's new routes drops are rarer than before (big schools tree, seed 1: 0 in 5 passes).
- Clip watched: `clips/right_all.mp4` in the working copy.
- Tests on e3a94f510 with the patch (features, world, night, anemones; without the 7 `test_a_visit_ends`): 50 passed, 5 failed, PC at load 20 to 60.
  - `test_nothing_touches_rock_or_glass_and_nothing_pops`, stand-in and reef: at its FIRST line, not at rock or glass. Stand-in: `big_school` never got its turn in the 12 minutes that `watch` allows; reef: a big school was
    still in the tank at the end. The stand-in one passes without the patch (reef not run without it). The rock, glass, surface and pop checks after that line **did not run** on this tree; they passed
    with the patch on the tree with the first big schools (02:08). `watch` probably needs longer now that schools come nearly all the time; not tried.
  - the two speed checks: 5.46 and 6.04 ms against 5. They fail without the patch too (02:08 tree: 6.32 and 7.71).
  - `test_the_runner`: 151 messages where it wants 180 after a restart. Probably the load; not run without the patch.
- Step time, one after the other, new reef, seed 1, e3a94f510 (quickest quarter of whole cycles): 7.66 and 5.98 ms before, 5.41 and 6.75 after. The load moves it more than the patch does.
- **Starting the world takes longer**: 2.7 s of processor time before, 7.3 and 9.0 after (finding homes, nooks and mouthfuls).
- Before / after, seeds 1 and 2, 300 s, **1 to 3 only, on 709db46b1, before the windows came out of the choice of mouthfuls**: animals in sight that are busy with a coral 68 of 416 -> 241 of 500; 66 of 415 -> 231 of 491.

## Not done
- No left clip of the last version (`clips/left_123.mp4` is older). The dascyllus rush, the angelfish's pecking and the cleaner at its coral are tested but not seen in a clip. Before/after not measured again on the last version.

## Found on the way
- Trevally never came on either reef, and the shark seldom; the big schools patch mends both.

