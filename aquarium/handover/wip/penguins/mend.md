# Penguins, Run 5, stage "mend"

25 Dec 2026, from about 06:00, by the view's only builder. Done: two rounds of looking.

What the keeper and the last builder asked mended, first first:
1. Few birds close to the glass (11 to 18 % of the time; every one of the film's frames is a pass within a metre), and no bird looks in at a window (0 an hour against 4 to 6). Numbers only: `over_x`, `over_out`, `near_m`, the window's weight.
2. The climb to breathe is steeper and quicker than the film's gliding rise (0:44.9). The plunges stay (the owner's dive trails).
3. The step's time again on a quieter machine (2.84 ms middle, 8.1 ms at 95 in 100 under load).
4. Shape: the pink edge too hard and even, the bill without its hook and ridge. (The wet sheen is the engine's; the bubbles' lines and the bluer water are the engine stage's.)

## New files (all this view's)
| File | What |
|---|---|
| `aquarium/tools/penguins_tune.py` | trials of the scene's numbers side by side, on a copy of the file: the shared counter through this view's domes, the counts this mend is about |
| `aquarium/tools/penguins_rise.py` | every rise to breathe measured: depth it began at, seconds, run, the path's slope, the body's pitch, share beating |
| `aquarium/tools/penguins_rise_side.py` | a rise to breathe filmed from 3 m to its side, a still camera |
| `aquarium/tools/penguins_move_check.py` | (the together stage's) the bird's vertex shader beside Bird.posed |

## Round 1

**The numbers for near passes** (`penguins_tune 8 1`, five sets, 8 minutes of seed 1 each; 3 to 7 birds in the water, so noisy):
| set | close (1.5 m) S / N | passes within 1.3 m an hour S / N | looks in an hour S / N |
|---|---|---|---|
| as the file was | 3 / 7 % | 52 / 105 | 0 / 0 |
| near_m 1.6, window 2.5 | 8 / 10 % | 105 / 188 | 0 / 0 |
| near_m 1.6, over_out [0.6, 8], over_x [-4.5, 5], window 2.5 | 7 / 9 % | 90 / 150 | 0 / 7.5 |
| near_m 1.2, over_out [0.6, 8], over_x [-4.5, 5], window 4 | 10 / 13 % | 180 / 210 | 7.5 / 7.5 |
| over_x [-4.5, 5], window 4 | 7 / 5 % | 82 / 52 | 0 / 0 |

Seen: thinning the places faster from the wall (`near_m`) is what brings birds to the glass; narrowing them along it (`over_x`) alone does nothing. **Looks in hardly happen at any weight of the window.** The diagnostic (`<scratch>/lookdiag.py`, 8 minutes, seed 1): a bird that sets out for a window always gets there (nearest 0.52 to 0.85 m, the slide past within 4 to 15 s), but `LookIn` begins only about 8 times an hour in the whole pool (`urges.look_in.mean_s` 420 s a bird, and a bird is in the water about a quarter of the day, under water and not short of air less than that). So the window's weight decides which thing, and `look_in.mean_s` how often: both numbers of the scene file. Trial 2 tries `mean_s` 300 with the window at 4.

**The rise** (the model, not its numbers): coming up, a bird asked for a fixed path of 0.38 rad (22 degrees) at 0.6 of its pace from wherever it was; at that slow pace its own buoyancy carried it up at about 40 degrees. Now it glides up to a point just under the surface `rise_m` ahead (2.5 to 4.5 m, drawn each dive), so the path is shallow and levels out under the top, at its own pace (its reflex then beats and glides as it does elsewhere). `penguins_steer.rising`, `Will.run`, `Will.left`; `swim.rise_m` in the scene file.

**The bill and the pink** (`penguins_bird.py`, `penguins_bird_skin.py`): the bill's last 14 mm curve down over the lower half, which ends about 4 mm behind the tip (the gape runs off the bottom edge there), and a low ridge runs along the top (`HOOK`, `hook()`, `lower()`). The bare skin's edge was 0.7 mm wide and the same on every bird; now it wanders by a couple of millimetres, is about 2 mm wide, and for 4 to 6 mm beyond it pink shows in flecks between the black feathers, most under the eye; each bird's noise is its own (a, b, c, young).
Profiles of the bill before and after: `<scratch>/bill3.png` (looked at; the hook is about a millimetre proud of the lower half, the notch a millimetre deep).

**The rise, measured** (`penguins_rise`-style, 4 minutes of seeds 1 and 2 each, `<scratch>/job2.txt`; 10, 50 and 90 in 100):
| | rises | seconds | run | path's slope | its last quarter | steepest | body pitch | speed |
|---|---|---|---|---|---|---|---|---|
| before | 83 | 1.0 / 2.4 / 4.8 | 0.6 / 1.05 / 2.1 m | 20 / 23 / 29 deg | 16 / 24 / 31 | 27 / 33 / 66 | -5 / 9 / 16 | 0.34 / 0.63 / 0.97 m/s |
| now | 71 | 2.2 / 3.5 / 7.3 | 1.2 / 2.5 / 4.0 m | 6 / 11 / 19 deg | 6 / 11 / 22 | 16 / 32 / 70 | -8 / 5 / 13 | 0.47 / 0.98 / 1.35 m/s |
The path is half as steep, twice as long, and the bird keeps its speed. Its steepest moment is unchanged: the strip shows where.

Sheet: `<scratch>/r1-rise.jpg` (20 frames at 8 a second, the film's own camera: 1.5 m off, 0.7 m ahead, following). Beside the film's dive strip (`motion/film-strips/dive12.jpg`, whose last row is the level glide under the surface after the plunge). The three worst differences:
1. For about half a second as it turns into the rise the bird tips its nose up some 30 degrees with both wings out; the film's bird rises with its body nearly level. Partly the camera: the bird climbs past it and is foreshortened. Round 2 films it from 3 m to the side.
2. At the top it then glides level just under the surface with wings close, as the film's last row does: that part reads right.
3. The film's bird beats in the surface's foam; ours has no foam or splash under the surface (the engine's bubbles, not this stage's).

The head (`penguins_look study <scratch>/head.jpg --only head,dry`, the two photographs above ours). The three worst differences:
1. Inside the pink there were many large dark blotches: `freckle` was drawn on the coarse noise everywhere on the bare skin. The dry photograph has smooth pink with a few fine dark dots.
2. The photograph's pink spreads wide under the bill's base and round the gape; ours is a band from over the eye to the gape line.
3. The hook now shows at the tip, as in both photographs; the pink's edge wanders and runs out in flecks. These two of the keeper's points read right.

## Round 2

**Near passes and looks in.** Trial 2 (`penguins_tune 12`, seeds 1 and 2, `<scratch>/job3.txt`), each set with the window at 4 and `look_in.mean_s` 300:
| set | seed | close S / N | passes within 1.3 m an hour S / N | looks in an hour S / N | birds in the water |
|---|---|---|---|---|---|
| E: near_m 1.2, over_out [0.6, 8], over_x [-4.5, 5] | 1 | 12 / 17 % | 210 / 255 | 15 / 10 | 3 to 15 |
| E | 2 | 30 / 22 % | 550 / 415 | 25 / 15 | 2 to 22 |
| F: near_m 0.9, over_out [0.5, 8], over_x [-4.5, 5] | 1 | 8 / 11 % | 140 / 170 | 10 / 0 | 3 to 12 |
| F | 2 | 32 / 27 % | 470 / 455 | 10 / 20 | 2 to 10 |
F brings no more birds near than E (with the places packed against the wall, birds turn back more), so E's places. Looks in at `mean_s` 300 were two to four
times the 4 to 6 an hour: **the file now has E's places, the window at 4 and `look_in.mean_s` 600.** Counted as the file is (`penguins_tune 20 1 'file={}'` and seed 2, `<scratch>/job4.txt`):
| seed | close S / N | passes within 1.3 m an hour S / N | looks in an hour S / N | a bird in the window | turns back an hour S / N | birds in the water |
|---|---|---|---|---|---|---|
| before (Round 1, 8 min, seed 1) | 3 / 7 % | 52 / 105 | 0 / 0 | | | 3 to 7 |
| 1 | 14 / 19 % | 228 / 318 | 6 / 9 | 94 % | 69 / 51 | 3 to 15 |
| 2 | 30 / 31 % | 606 / 531 | 18 / 21 | 88 % | 327 / 225 | 2 to 27 |
How often a bird looks in follows how many are in the water: seed 1's pool is a normal afternoon and has 6 to 9 an hour a window; seed 2's crowded pool 18 to 21.
The film's frames are all passes within a metre because its camera followed the birds that came close; a bird is within 1.5 m of a window 14 to 31 % of the time now, against 3 to 7.

**The rise, from the side** (`<scratch>/rise_side.py`, a still camera 3 m to the side of the rise, level with its middle, 12 frames at 4 a second; `<scratch>/r2-rise-a.jpg`, `r2-rise-b.jpg`):
1. Strip b (a rise in the middle of a look in): the body level, wings laid back, climbing a few degrees over 3.6 m: the film's 0:44.9.
2. Strip a: a rise that begins in a turn spirals up, banked, about 20 to 25 degrees, over 0.8 m of ground. Steeper than the film; within the new rule's limit (24 degrees).
   It reads as a turn up to the others at the surface, not as the old charge up at 40.
3. Where the floating birds gather, the surface's mirror doubles them, so the top of the frame is busy (the grey film's mirror, not this stage's).

**The head**: freckles are now fine single dots, few, thickest toward the feathers (`edge`, `freckle` in `penguins_bird_skin.body`; on the fine noise, about one point in twenty).
`<scratch>/head2.jpg`: the blotches are gone and the pink is smooth. Still different: the pink does not spread under the bill's base and the gape as in the dry photograph.

## The step's time, and the tests

`python -m pytest aquarium/service/tests/test_penguins.py -q -s` (in the queue, load about 6 against 10 this morning): **15 passed**. The cost (the shared test's own,
`test_scenes.test_its_cost`): 28 birds, a tick with its message **1.98 ms in the middle, 2.87 ms at 95 in 100, worst 6.95**; 21,988 bytes (Run 4: 2.84 and 8.1 under load).
Ten minutes through nothing: deepest into the bed 4 mm, a rock 25 mm, the glass 7 mm; no chatter (worst 7.2 % of steps under 10 %); at night none in the water.

## Exported again

The bill and the skin changed, so: `penguins_bird export` (SM_Penguins_Humboldt and its two levels, 16,017 / 4,481 / 1,623 points; every map), then `penguins_spec`
(25 meshes, 24 maps, the pose `hero`) into `<workspace>/assets/penguins/`, where `aq_penguins.bring()` reads them.

## Commands

    G=aquarium/tools/builder_cpu.sh
    $G python -m aquarium.tools.penguins_tune 20 1 'file={}'                                      # the counts of this mend, as the file is; a set: 'E={"swim.near_m":1.2,"things.window":4}'
    $G python -m aquarium.tools.penguins_rise 4 --seed=1,2                                         # every rise to breathe, measured
    SCENE_FILM_SS=1 $G python -m aquarium.tools.penguins_look study OUT.jpg --only head,dry        # the head beside the photographs
    $G python -m aquarium.tools.penguins_bird export && $G python -m aquarium.tools.penguins_spec
    $G python -m pytest aquarium/service/tests/test_penguins.py -q -s
    SCENE_FILM_SS=1 $G python -m aquarium.tools.penguins_rise_side 7 240 40 OUT.jpg 1                # a rise from the side (Round 2's sheets)
The scratch scripts `lookdiag.py` and `rise_strip.py` (`/tmp/claude-1000/s/881950641706/scratchpad/penguins-5/`) were for one look each; not kept.

## What is still wrong (seen, not mended here)

1. A bird near a window 14 to 31 % of the time, but how many birds are in the water decides most of it, and with it the looks in (6 to 21 an hour a window).
2. A rise that begins in a turn spirals up at 20 to 25 degrees, banked; the straight ones glide up at a few degrees as the film's.
3. The pink of the face does not spread under the bill's base and round the gape as the dry photograph's does.
4. The wet sheen, the bubbles' lines and the bluer water are the engine's (the water block is already a little bluer than the shared penguins block: `water.why`).

Next: the together stage (`together.md`).
