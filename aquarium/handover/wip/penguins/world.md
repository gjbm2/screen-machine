# Penguins, Run 2, stage "world": the pool's birds living in it

24 Dec 2026, begun 14:00; finished 25 Dec, 02:40, by a third builder. **Done**: what a viewer would still see wrong is under "The world's film" at the end.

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

**Round 4** (the second builder, evening: the soft-skinned bird itself in the films from here on; a dive, a float, a turn, a plunge, 16 pictures each, and both windows every 2.5 s). The dive is the film's: bill, neck and back one
curve, the double folding away above it. Wrong:
1. **The plunge landed upside down.** Measured: in the air already it turned nose down faster and faster (0 to 7 radians a second in 0.4 s, with nothing to turn it), fell in on its back and hung there. The cause was in the body: what of
   a bird is out of the water still carried the water's added mass (`mn`, `mb`), so its wings and belly dragged on nothing. They now go with how wet each piece is, as solids.py asks of a body that writes its own sizes.
2. **22 hard turns a minute before each window, 92 % of the time beating, at 0.65 of the speed they wanted.** Of 216 turns in four minutes 200 were for a place it had just swum past: it circled back for it. Now a place it has passed is
   done with; the next one lies ahead of it more surely (`onward`); and only what lies more than 130 degrees round is worth a curl (`behind_deg`), anything less is a bend on the way.
3. Its speeds left no glide: it only stopped beating when it was as fast as it wished (`stop` 1.0 -> 0.94), and began again at once (`go` 0.64 -> 0.60).

**Round 5** (the plunge again, both windows every 2.5 s, three pools). The plunge is a real one now: nose down through the surface, feet last, under to 0.8 m, level again in a glide after a second. Left of it: in the air the lift and
the righting of its feathers' air still held its nose up (it met the water 20 degrees down on a path of 55). Both now go with how wet it is; it meets the water 42 down on a path of 49. Wrong in the windows:
1. The birds bunched before one window and the other stood empty for ten seconds and more. The places they swim to thin out faster from the wall now (`near_m` 5 -> 3 m; `over_x`, `over_out`: all in the scene's file): in the next film both
   windows had near birds, far hulls and trails all through.
2. Everybody followed somebody (300 to 600 times an hour; the note wants 6 to 10): `odds` 0.12 -> 0.05.
3. Under water they bent their way 69 % of the time and went straight for 9 %, where the film's birds go straight past. See round 6.

**Round 6, the last** (two birds under water for 4 s and two afloat for 5 s, 16 pictures each; both windows every 2.5 s in two pools). Measured before it: in a gentle bend a bird asked for 1.2 radians a second and did 0.15. Its body was
straight, so nothing steered it, and it dragged itself round towards every place. **The model was changed, not its numbers:** on a bend the whole bird is a little of the film's C (`Gains.bow`), and it eases off and glides through (`ease`).
It then turns as it asks (0.6 to 0.8), goes straight for a third of the time, and half of that is a glide. Beside the film's strips: the dive is one curve from bill to tail; the beat, the bank and the glide are right; afloat a bird paddles, shifts
a wing and looks down past its breast. Changed after it:
1. Floating birds sparkled with bubbles without end: the shared coat leaks by speed even from a bird whose back is in the air. A bird that floats now passes it no speed (`live`).
2. All 28 were in the water at once after eight minutes, and then for a long time few: each that went in stirred all the others (`stirs` 0.1 -> 0.03), and the flock held those that wanted out (`go_out` now comes before `join`).


## Picked up again, 25 Dec, 01:10 (a third builder, after the window was reloaded)

The six rounds of looking above are all this stage may take; from here only the stage's deliverables. The last builder's job (w9: frame times and the counts after
its last change, `go_out` before `join` and `stirs` 0.03) was cut off; it was run again.

### How to run it (from the repo root; S = a folder of your own)
    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_penguins.py          # 5 minutes
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_encounters 20 --seed=1,2 --md --json=$S/c.json           # 20 minutes of the world a seed, ~3.5 min each
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_film tape $S/t.npz 20.5 --at=240 --seed=7 --fps=30        # what is sent, 30 a second
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_film both $S/t.npz OUT.mp4 --fps=25 --for=20 --width=960  # both windows side by side
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_film sheet $S/t.npz OUT.jpg --every=2.5 --count=12 --tv=both --width=480
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_film near $S/t.npz OUT.jpg --bird=4 --from=2 --rate=8 --count=16  # one bird followed
A frame of both windows costs 1.2 s at 640 and 1.3 s at 960 (SCENE_FILM_SS=1 hardly helps here: the birds' skin, not the water, is the cost).

### The tests (25 Dec, 02:06): 15 passed
- Ten minutes: deepest into the glass 1.3 cm, the floor 0.7 cm, a rock 2.2 cm (0.1 % of looks over 1.5 cm, all in the rocks); two birds never more than 4 cm into each other.
- Every event asked once, and each followed by what it asks (the one that failed at 23:54, `goes_ashore` within 150 s of `go_out`, passes since `go_out` comes before `join`).
- A bird from its record is within 1.6 cm of the bird everywhere; going in jolts nobody; no control chatters (worst 7.2 %); at night nobody is in the water.
- **The step:** 28 birds, a tick with its message: middle 2.84 ms, 95 in 100 under 8.1 ms, worst 26 ms, measured while some twenty builders' jobs ran (at 23:54, with fewer: 2.43, 3.21, 5.8).
  The middle is inside 4 ms; the tail on a crowded machine is not, and is not known on a quiet one.

### What each TV would see: before (24 Dec 21:14, 10 minutes, seeds 1 to 3) and after (25 Dec 02:14, 20 minutes, seeds 1 and 2)
| | before, south | before, north | after, south | after, north |
|---|---|---|---|---|
| a bird in the picture | 90, 98, 100 % | 88, 95, 97 % | 92, 96 % | 90, 95 % |
| one close to the glass (within 1.5 m) | 16 to 19 % | 18 to 25 % | 11, 14 % | 17, 18 % |
| two together | 32 to 34 % | 34 to 42 % | 29, 31 % | 25 % |
| longest with no bird, s | 36, 3, 0 | 22, 8, 4 | 26, 11 | 34, 10 |
| passes within 1.3 m, an hour | 300 to 354 | 318 to 438 | 159, 180 | 264, 282 |
| turns round in sight, an hour | 1,212 to 1,374 | 1,230 to 1,512 | 63, 81 | 54, 72 |
| slides past with its wings still within 2.4 m, an hour | 150 to 258 | 234 to 252 | 840, 783 | 921, 957 |
| plunges in sight, an hour | 30 to 42 | 12 to 30 | 21, 27 | 18, 39 |
| looks in, an hour | 6 to 12 | 18 to 36 | 6, 15 | 0, 9 |
| of its time under water, beating | 0.92 | | 0.71 | |

The whole pool, an hour (after; the note's numbers in brackets): in the water 8 and 9 in the middle, 1 to 23 (about 7 by day, 12 to 20 in a flock swim); a flock swim 3 and 6 (2 or 3);
a chase 12 and 3 (2 or 3); a look in 6 and 24 (4 to 6); follows 24 and 60 (6 to 10): too many, so `follow.odds` 0.05 -> 0.02, measured below; plunges 51 and 63, wading in 48 and 39
(one or two leaps an hour in the research). **The plunges are left this often on purpose:** the owner asked for the dive in and its trail (answers, 11:01), and at 20 to 40 an hour in each window
it is seen every two or three minutes. Before, the birds turned round in sight twenty times as often and beat 92 % of the time under water; that was rounds 3 to 6.

After `follow.odds` 0.02 (25 Dec 02:37, 20 minutes, seeds 1 and 2): follows 6 and 33 an hour (were 24 and 60); a bird in the picture 90 to 96 %; close to the glass 11 to 18 %;
two together 21 to 29 %; longest with no bird 17, 18, 11, 10 s; passes within 1.3 m 147 to 276 an hour; in the water 7 and 10 in the middle; looks in 3 and 18 an hour over
the pool, **none in the north window in either seed**: the look in is rarer at the windows than the note's 4 to 6 an hour (the glass is one thing among five a bird may go to look at).

## The world's film (25 Dec, 02:30), and the last look
`<workspace>/review/penguins-world/world.mp4`: 20 s, both windows at 960 x 540 side by side (south left), 25 a second, the skinned bird, seed 7 from its 240th second, `follow.odds` 0.02.
`compare.jpg` beside it: a frame every 2.5 s above the film's twelve. Also looked at: 6 to 8 s at ten frames a second, the north window.
- Lives as the film's birds: a bird comes in from the left, banks, climbs to the surface nose up and levels out under a floating one (6.0 to 7.9 s); hulls afloat at the top,
  others far off over the floor, trails of air after a dive. Frame to frame nothing slides, snaps, shivers or stalls; both windows hold birds all 20 s.
- **Worst still, a viewer would see:** (1) no bird comes close in these 20 s: every one is 3 to 9 m out and small, where each of the film's frames is a pass within a metre
  (the counts: close 11 to 18 % of the time; the film was a phone at the glass on a busy day, not a rate to copy, but the near pass is what the window is for);
  (2) the climb to breathe is steep (about 40 degrees, quick); the film's rise (0:44.9) is a shallower glide; (3) the water and floor here are the processor's study, flat beside
  the film's bright net of light: that is the engine's.

## What the next stage should do first
1. More near passes: the places a bird swims to (`over_x`, `over_out`, `near_m` in the scene's file) weighted a little more to the first 1.5 m before each glass, and the glass
   as a thing to look at made likelier, until "one close to the glass" is nearer a quarter of the time and each window gets a look in several times an hour. Numbers only.
2. The step's tail: 8 ms in 95 of 100 on a crowded machine. Time it again on a quiet one before changing anything.
3. In Unreal: the bubbles' lines (keeper, 20:20), the bird's wet sheen, and the porthole's water bluer ("bright turquoise").
