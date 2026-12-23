# Single fish: how each fish swims

Stopped 23 Dec 2026, 18:36. Model and sources: `research_notes/Aquarium animal motion/model.md`.

**State:** the new kick-based motion is whole in the repo and runs. It has **never been seen in Unreal or live**. The build last published on the laptop has the old stopgap.
Files: `service/world/{animals,kicks,body,water,brain}.py`, `scene/species.json`.

## Checked
- `test_world.py`: 20 passed (178 s). `test_night.py`: one test passed in its last run, which was then stopped. **Run the whole file again**; an earlier run failed at line 47.
- World tick: mean 2.13 ms, p99 3.69 ms, one core.
- Tail-first travel, % of time over 0.25 / over 0.10 body lengths a second. "Before" is the stopgap.

| | before | now |
|---|---|---|
| anthias | 1.14 / 6.36 | 0.01 / 0.14 |
| chromis | 1.05 / 6.15 | 0.01 / 1.40 |
| dascyllus | 1.23 / 4.94 | 0 / 0.09 |
| surgeonfish | 0.23 / 4.61 | **0.59** / 1.04 (worse at 0.25) |
| bannerfish | 1.42 / 6.05 | 0 / 0.01 |
| angelfish | 0 / 1.31 | **0.11** / 0.22 (worse at 0.25) |
| snapper | 0.73 / 2.88 | 0 / 0 |
| parrotfish | 0.88 / 2.93 | 0.23 / **3.05** |
| wrasse | 0.65 / 2.07 | 0.19 / 0.58 |
| sweetlips | 0.47 / 0.91 | 0 / 0 |
| grouper | 0 / 2.58 | 0 / 0 |
| cleaner wrasse | 0.79 / 2.89 | 0 / 0 |
| clownfish | 2.32 / 12.12 | 0 / 0 |

- Tail swing from the beat alone, median: 0.036 to 0.20 body lengths (most were 0.01 to 0.02). With the body's bend it passes 0.05 in 97 to 100% of seconds. That the bend is *visible* is reasoned, not seen.

## Open
1. Snapper's course is 89 degrees off its nose while holding, and it holds 100% of the time.
2. Rare 3 to 5 mm touches of rock. `_stay_out` now looks at `least < 0.22 * L + TOUCH`; not measured since.
3. At night about one ledge fish (parrotfish or wrasse) sleeps in sight, in 5 of 6 seeds.
4. A grouper hop moves 6 cm in a tick (about 8 body lengths a second).
5. `fish()` in `unreal/Python/aq_materials.py` caps vertex movement at 60 cm; `species.json` asks 95 for the shark.
6. Check the ray branch of `fish_move.hlsl`: it read `Pect/Pamp` where the world sends `phase/amp`, so rays glide with still wings.

## Next
Run `test_night.py`; import, materials, level; render a clip and **watch it**; publish.
Measuring scripts: `wip/single-fish/` (`gait_check.py`, `tail_swing.py`, `spine.py`, `touch_and_turn.py`).
For the schools: `animals.py` already offers `social_turn, social_pace, social_pitch, state, alarm, roam` and `escape(k, yaw, pitch, top)`.

The owner's complaints this answers: fish swimming backwards, and bodies that do not bend.
