# Penguins, Run 2, stage "world": the pool's birds living in it

24 Dec 2026, begun 14:00 by one builder. **In work: nothing below is finished until it says so.**

## What there is

| File | What it holds |
|---|---|
| `aquarium/scene/penguins.json` | Every number: the eye, the window, the pool, how many birds, how they move (`body`), what they do and how often (`urges`), what goes on at night. A `why` beside each says where it is from |
| `aquarium/service/world/penguins.py` | `World`, `Cast`, `EVENTS`: the 28 birds, their habits, going in and out, what is sent |
| `aquarium/service/world/penguins_body.py` | The motion stage's bird, compiled (equal to it to 14 decimals at the old gains). `Gains`: what may be tuned. Above `to_record`: **what every number of the record means** |
| `aquarium/service/world/penguins_steer.py` | How a bird finds its way: it weighs a fan of headings by what is there and who will be; afloat, under, coming up, leaping, wading, ashore |
| `aquarium/service/world/penguins_set.py` | The pool as a floor, as solids and as what a dome shows (`Glass.on_tv`) |
| `aquarium/tools/penguins_film.py` | Films and sheets of the world, drawn from what is sent |
| `aquarium/tools/penguins_encounters.py` | What each TV would have seen, counted |
| `aquarium/service/tests/test_penguins.py` | The tests |

`penguins_motion.py` keeps the grey bird, the film's camera and the checks of one bird; its pool and mind are gone, the world has them. `penguins_sketch.py` reads the scene's file.

## Found on the way

- Afloat a bird could hardly steer: with its feet alone 0.2 radians a second at full effort, and it went round in circles. It now rows round with the outer wing as well
  (`oar`), and leans on its feet for as long as it does not come round (`k_afloat`).
- A bird's `look` afloat is a rudder: a glance must be short, or it paddles in a circle.

## The rounds of looking

**Round 1** (sheet of both windows every 2.5 s for 40 s, and the turn beside the film's strip). The turn is mended: see the keeper's first point below. The pool was wrong:
1. All the birds in one clump before the left window, the right one empty: each asked twice a second whether to follow somebody, and nearly always did. Now a bird
   follows only one that has just gone under, and nobody follows a follower.
2. In the clump they did nothing but turn: 94 % of the time beating, half the speed they wanted.
3. Nobody ever got ashore: see above.
The keeper's first point (the head folds too far, too soon): neck 0.95 -> 0.60 radians and its bend begun further back, trunk 0.75 -> 1.25, tail 0.50 -> 0.65. Beside the
film's strip the bird is now one C, the shoulders with the head; round by 150 degrees in 0.82 s (the film 0.9, before 1.07).

**Round 2** (one bird followed for 2 s under water and for 6 s afloat, 16 pictures each). Under water it is a real penguin: a long beat, the belly laid into the turn.
Wrong:
1. Afloat a bird rowed all the time, both wings, going nowhere: it corrected a heading it did not care about. Now a bird that lies still lets itself be turned a little.
2. Afloat its head was held level; the film's looks down past its breast (0:42.7). Its glances now go down as often as aside.
3. All of them went under and came up again every twenty seconds.

**Round 3** (both windows every 2.5 s for 30 s; a dive from the surface; a float with a preen; a plunge from the ledge). The dive is the film's 0:43.4 to 0:44.2 now: bill, neck,
then the body as one, the double folding away above it, and it rolls over into a turn. Wrong:
1. **The plunge was a somersault:** nose 83 degrees down in the air, over on to its back, in upside down at half its speed, and then it hung there with its nose to the floor.
   The feet turned it five times too fast, and once in the water it had no wish at all until its next thought.
2. 93 % of the time under water was spent beating (the film: whole seconds of glide), and they turned hard far too often: 1,158 and 1,446 times an hour before each window.
3. Two rebuilds of the water's bodies did not leave the others exactly as they were (a millimetre in two seconds): how wet each piece was got lost.
