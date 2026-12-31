# The plug-in round: Breeze and the bending bodies, together (24 Dec, 00:55; plug-in round builder)

Takes the place of the patches in `../breeze/` and `../swimming/bending.patch`: don't apply those as well.

**Where it stands.** The lead started `round.py` at 00:06:58 with the files of 796a9d42f. By 00:52 `sea`, `swap`, `materials`, the fish clip and the three stills were through, and the three Breeze clips were left. The patches are in the working tree, not committed. The wind setting is in already (dd8117f65, the lead's wording), so `setting.patch` is history.

## Files
| File | What |
|---|---|
| `unreal.patch` | plug-in (C++ and `SMSea.usf`), `fish_move.hlsl`, `surface.hlsl`, `aq_fish.py`, the fish in `aq_materials.py` |
| `world.patch` | the record's `k`, the wander, the swell from the breeze to the world, Auto's rhythm, `day_stills --breeze`, tests, notes |
| `followup.patch` | surgeonfish `wpo_cm` 13 -> 18. **Not in yet** |
| `setting.patch` | superseded by dd8117f65 |
| `round.py` | the round in Unreal, one lock hold; read its head. `--check`, `--from <step>`, `--undo` |
| the other `.py` | the offline checks. They expect a tree with the patches in `tree/`, one without in `base/` and the new reef in `scene_new/`, beside them |

## Mind
- **`round.py --undo` no longer takes `world.patch` out**: the big tank committed over its one hunk in `bigtank.py` (9a95925f1), so the reverse does not fit, and undo skips a patch that does not fit without a word. Take that hunk out of the patch first. `unreal.patch` still comes out.
- **HEAD does not hold together until the lead commits the tree**: `bigtank.py` at HEAD writes `k`, `protocol.py` at HEAD has no such field.
- The build is in the project folder `AquariumRound`; `round.py` copies the DLL from there. AquariumDev is free. To build again: a copy of the tree with the patches in, then `python -m aquarium.tools.unreal_build --project AquariumRound --jobs 2`. The compiler takes 2.4 GB of Windows' memory.
- `SMSeaSample.ush` is left alone on purpose: every reef material includes it, and a change would compile them all again.

## Results
- **C++**: compiled first time, 1118 s at `--jobs 2`.
- **test_world on the new reef: 21 passed, 3 failed.** `test_a_tick_fits_in_its_sixtieth` [stand-in] 6.21 ms and [reef] 5.34 ms, limit 5; and the fright test, 0.62, needs over 0.75.
- **The tick is the crowded cores.** Taken in turns (`tick.py`), in the quiet moments the reef takes 3.9 ms with the patches and 4.4 without: the message is packed in half the time.
- **The fright test does not show a loss from the patches.** Only the wander (`ROVE`) can reach it. The test's seed picks a different shoal once the wander shifts the random numbers, so its pairs are not pairs: with minus without, seeds 6-17: -0.032, spread 0.097, 95% -0.093..+0.030; over 0.75 in 4 and 2 of 12. With the same shoal and the same fright in both (`fright2.py`): +0.021, spread 0.054, 95% -0.013..+0.055; over 0.75 in 4 and 1 of 12. The test passes without the patches because seed 6 is a lucky one. It stays red with them; the limit was not touched.
- test_service 5, test_protocol 3, test_breeze 6, test_anemones 9, test_the_cast with `followup.patch`: passed. test_night: 6, and the whole day after a count in the test was put right: passed.
- Swell x1.6 on the new reef, 300 s, seeds 1 and 3: nobody through rock or surface, at most 3.65 cm a tick (limit 6).
- Stream tests with `setting.patch`: 77 passed, 1 skipped, 1 failed (`test_with_nothing_listening_set_up_is_quick...`). It fails without the patch as well (9.8 and 10.0 s; limit 2).
- Surgeonfish: 13.6 cm seen in 150 s; 17.8 is the most the record can carry for the largest one. The figure only feeds a warning in the log: the engine clamps at the material's 100 cm.
- Auto's rhythm: from Kaneohe Bay's and Wake's 6-minute winds (NOAA); the reasons are in `breeze.py`.
- **GPU cost (`cost.json`): before and after cannot be compared.** The fish clip took 153 ms a frame before and 15.7 after, on the same scene: the card was slowed or busy in the first. Only a second run says what the change costs.

## Open
Nobody has reported looking at the stills and clips yet: does a fish bend well, and does Breeze look right at 0, 0.5 and 1?
