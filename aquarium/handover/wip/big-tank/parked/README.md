# Big tank: parked for a full restart of the PC, 24 Dec 2026, about 19:20

Session "AQUARIUM_NEW_SCENE ocean megafauna tank". Read this first, then `../../../big-tank.md`. The owner ordered the restart and wants to go on easily after it.

## Live now: the OLD tank again
- The new one was published at 19:14 (Live_a, 4f0036a40) and taken back at 19:20 by the reef's lead (a172c9fee) because of the two faults below: the scene file, exhibit and preset are the old ones. `../publish/` still holds the new three files; the project holds the new level and meshes.
- So: mend the two faults, run ALL of test_bigtank.py on `../publish/big-tank.json` (not only on aquarium/scene/), then write "copy now" to the lead again. After it, the README's six checks in `../publish/`.
- The lead confirms: the new level is still in slot Live_a, so after the mend it needs only a commit and a word to them, no new copy unless the level changes.
- **Third thing to settle: speed.** Their run with nobody watching (19:17, both screens): world p50 15 ms, p99 31 ms, `late` 1670 in 90 s, on a PC at 100 %; the old files were not run beside it. Measure old against new, in turns, on the fresh PC before it goes live.
- Rocks: when the newer-rocks job has run, copy `rocks_built.json` over `rocks.json` once session.log shows `rockwork SM_BigTankCrag2_a` followed by `live ready`; nothing does it by itself any more.

## First: two faults of the new scene (test_bigtank.py on ../publish/big-tank.json, seed 5)
I had run the tests on the old scene file only. Neither fault is mended.
1. **An animal reaches 0.13 m past the glass** (limit -0.02). Which one is not known. `python glass.py 5 <the new scene file>` here says who, when and doing what (seeds 6 and 7 too); it has never run to the end.
2. **Trevally stray**: a fish that is no pilot more than 4 m from any other 17 % of the time, 7.1 m at most (limit 10 %). With the school's helper: `school/PARKED.md`.
3. `test_school_is_in_the_cast_and_on_the_wire` counts one school and there are two: the test wants bringing up to date. No limit is to be moved.
When mended: commit, tell the lead; they put the new three files in.

## Unreal queue
Four jobs of mine are taken out and kept in `held.json` (grouper, turtle look, newer rocks, trevally look). The copy is done, so they may go in again: `unreal_jobs add big-tank --minutes N --who ... <steps>`, with the steps as they stand there. Then send each helper its new id.
- Look at each result before it stays. After the newer rocks: put the new rocks.json boxes into the scene file.
- Then one job for both sharks (after the mouth's sheet is judged).
- The build session died of a graphics hang at 17:07 and at 18:58; only the reef's lead starts it.

## Helpers (go on with SendMessage to the id if it still answers, else a new helper with the note named)
| who | id | where it stands |
|---|---|---|
| sharks' look | a2b1527ae6c737f09 | sand tiger's mouth, eye, gums; blacktip's paint line. `shark/PARKED.md`. The committed bigtank_shark_skin.py gives the blacktip a white snout: make no blacktip maps from it |
| school | acdfbe2c84b0b3953 | fault 2 above, then the tighter school. `school/PARKED.md` |
| turtle's swimming | a44a3061e686ae9d0 | dive after a breath, start from rest, hard turn. `turtle/PARKED.md` |
| mantas' swimming | a840efd35fea0b352 | five seeds clean, tests pass; clip and cost were running. `../../manta-swim/RESUME.md` |
| turtle's look | a19e06de4a7bfab17 | waits for its job's id; check the belly's colour first |
| trevally's look | a41ce085efa2fc765 | waits for its job's id |
| grouper | ad9c48f701c4ec22a | waits for its job's id; then judge the pale side fins |
| light, rocks | a17b4f58363abcc6e | waits for the newer rocks' job |

## Order after the two faults
Six checks on the Lab; mantas on (clip watched, cost measured old against new); grouper into the scene; turtle on; tighter school.
On the evening of 24 Dec the processor was slow: 14 to 16 ms a step with the afternoon's code and the evening's alike, 4.4 in the afternoon. Cause not known; `ab.py <tree> <scene>` compares, with a fixed piece of work beside it.
The scratch folder is copied to `~/.cache/sm-bigtank-scratch` (no films).
