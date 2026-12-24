# Reef life: animals that live with the corals. Where it stands

Nothing of this is live or in `aquarium/service/`; the lead lands it. What and why: `reef-life-draft.md` (becomes `aquarium/handover/reef-life.md`).

**One patch, all six behaviours: `reef-life.patch`**, against the main tree with the big schools in it (24 Dec, 02:08): `patch -p1 < aquarium/handover/wip/life/reef-life.patch`.
New: `world/features.py`, `tests/test_features.py`, `tests/test_features_more.py`; a few lines each in brain.py, programme.py, sim.py. No compiled loops in it.

Working copy: `/tmp/claude-1000/s/275215689325/scratchpad/life2` (`baseS` = the main tree at 02:08; `treeSM` = that + this patch; `new` = the published scene). `save.sh` there writes the patch and tools here;
`tools/go.sh <tree> ...` runs Python in one.

## Done / next
Running since 02:12: `laneT.sh` (feature tests `t_feat.txt`, loops reached `t_loops.txt`, world + night + anemones `t_world.txt`), `laneU.sh` (world + night + anemones without the patch, `t_world_base.txt`).
- [x] the windows are out of everything an animal decides (owner, 24 Dec: no animal knows where the TVs are): mouthfuls, the grouper's look-out, the corals that angelfish go round.
  Which coral a group *lives* at is still chosen, at the start, among those a window shows, as brain.py does for all residents. For the lead to judge
- [x] behaviours 4 to 6 had lost two functions (a crash at the first snapper): put back
- [ ] tests on the patched tree; drops and before/after numbers again; step time before and after; clips
- [x] list of possible new animals: `new-animals.md`

Before the big schools came in, 1 to 3 on HEAD 709db46b1 (superseded, kept for comparison): 8 drops in 10 passes, the shark in the picture at each; world, night, anemone tests 37 passed, 3 failed: the two speed checks
(PC at load 16) and `test_a_fright_sends_the_shoal_into_the_coral_and_it_comes_back_slowly`, which failed on that HEAD without this too, to the same digit.

## Found on the way
- Trevally never came on either reef, and the shark seldom; the big schools patch mends both.

