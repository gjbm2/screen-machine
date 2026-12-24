# cichlid, Run 2, stage "motion" (24 Dec)

The one thing that matters in this view: a mbuna working its patch of rock. It hangs level beside a stone on its side fins, hops a body length
or two with a few tail beats, stops on its fins, tips nose down and bites the stone. This stage built that on the shared physics and filmed it
grey through both TVs.

## What was built

**`aquarium/tools/cichlid_motion.py`** (the model, one file, on `aquarium/service/world/swim.py`, imported and not changed).

- **The body.** `Body`: one `swim.Pieces` and one `swim.Swim` hold all sixteen fish of the two tanks. Each fish is a `swim.Spine` of 17
  stations (the outline is the photographs': deep, flat-sided, long back fin, blunt head) plus two pieces of its own for the side fins. 19
  pieces a fish. An 11 cm fish weighs 17.7 g; a side fin carries 2.4 g of water.
- **The side fins are my adapter.** `Spine` only knows a fin as a fixed plate. After `spine.beat()` each step, `Body.fins()` writes the two fin
  pieces again as rowing paddles: a sweep angle, a droop, a stroke direction, and a feather (face-on for the power stroke, edge-on coming
  back). A fin laid back against the flank is shielded (its drag and carried water are scaled down). `swim.Swim` works out each piece's own
  speed from where the piece was, so the paddles push on the water with no force written by me.
- **The reflexes** (`Reflex.act`): three gaits and nothing else.
  - 0, rowing: the paddles hold the place, the heading and the roll (a 4 x 6 table `G`, least squares from the fins' own geometry, says which
    stroke gives heave, surge, yaw or roll); a weak tail wag, bent or leaned, turns or tips the fish.
  - 1, the dart: tail beats at 13 a second on a bent body, paddles laid back (they come part way out as keels if the tail rolls it).
  - 2, the glide: tail still, paddles held out as brakes, tilted against roll.
  The reflexes only ever set the tail's beat, bend, arch and lean and the paddles' strokes. No position or speed is set anywhere.
- **The urges** (`Mind`): hunger and restlessness on clocks pick among hang, approach, tip, bite. A fish has a ground of 25 cm round a home
  spot and picks bite spots on the stones' skins inside it with clear water in front. It hangs where it happens to stop, not at an exact point.
- **The tank** (`Tank`, `World.walls`): the sketch's stones as ellipsoids, the sand, glass, walls and surface, all as spring pushes on the
  body's stations through `Swim.step(push=...)`; a soft push keeps two fish from passing through each other.
- `take()` steps the world at 240 a second and saves 30 frames a second to an `.npz`.

**`aquarium/tools/cichlid_draw.py`** (the pictures): a grey fish mesh bent each frame as the physics bent it (body, eye, back, anal and tail
fins, the two side fins as separate paler leaves), the stones drawn again as meshes so fish pass behind them, the sketch's grey tank as the
background, through the service's own panes at life size (`panes.panes(scale=1.0, eye_back=2.5, eye_drop=0.065)`, the same eye as the layout
sketch). It also cuts frames from the real film and stacks the film's sheet above ours.

## How to run it

From the repo root, `PY=~/.venvs/sm-aquarium/bin/python`, `D=<workspace>/assets/cichlid/motion` (not in the repo):

```
PYTHONPATH=. aquarium/tools/builder_cpu.sh $PY -m aquarium.tools.cichlid_motion check      # the motors alone, open water
PYTHONPATH=. aquarium/tools/builder_cpu.sh $PY -m aquarium.tools.cichlid_motion reflex     # one fish: hold, shift, dart, tip
PYTHONPATH=. aquarium/tools/builder_cpu.sh $PY -m aquarium.tools.cichlid_motion take $D/take.npz 75 0    # 75 s, seed 0, both tanks
PYTHONPATH=. $PY -m aquarium.tools.cichlid_motion report $D/take.npz                                    # the numbers of a take
PYTHONPATH=. aquarium/tools/builder_cpu.sh $PY -m aquarium.tools.cichlid_draw round $D/take.npz NAME    # a whole round of looking
PYTHONPATH=. aquarium/tools/builder_cpu.sh $PY -m aquarium.tools.cichlid_draw clip $D/take.npz OUT.mp4 --at SECONDS --seconds 20
PYTHONPATH=. $PY -m aquarium.tools.cichlid_draw moments $D/take.npz        # where the hop, the tips and the clip's 20 s are
```

`round` makes, beside the take: the film's sheets once (`film_hang.jpg`, `film_hop.jpg`, `film_bite.jpg`), ours laid out the same
(`NAME_hang.jpg` twelve frames a third of a second apart, `NAME_hop.jpg` eight frames at ten a second, `NAME_bite.jpg` eight frames a quarter
second apart), the stacked `NAME_compare_*.jpg`, and `NAME_both.jpg` (both TVs). A 75 s take of 16 fish costs about 90 s of processor
(4.5 ms a step); the wait for a slot was 2 to 25 minutes each time, so make each job carry a whole round.

## Checks before any picture (open water, one fish)

1. `check` (motors alone): three tail beats at 9 a second carry the fish 1.5 lengths in half a second, top 4.25 lengths a second: the film's
   hop. The fins alone are weak; rowing forward lifts the nose; a left-right difference rolls it.
2. `reflex`, five times. The first holding reflex blew up in a quarter second (it answered the body's recoil inside each fin stroke). Fixed by
   sensing speed evened over a stroke and limiting how fast a fin's stroke may shift. Then: brakes that turned edge-on (fixed: held fins stay
   face-on, tilted for roll), sailing past the place (fixed: stop beating a glide's length short), tipping. Last run: holds within 0.01
   length, roll within 4 degrees; a dart of 1.5 lengths 50 degrees to one side is there in half a second; a U-turn to a place straight
   behind takes about 2.5 s and fusses (still wrong, see below).

## The rounds of looking

The film: `<workspace>/assets/cichlid/references/film/HKDAhA_sqyY.mp4`, 0:14 to 0:18 (the big blue fish hangs two seconds, hops at 0:16.0 in a
third of a second; the yellow one tips nose down from 0:16.7 and bites). All sheets are in `<workspace>/assets/cichlid/motion/`.

**Round 1** (take A: 6 fish, 40 s; `a_sheet.jpg`, `a_still.jpg`, `a_crops.jpg` beside `film_sheet.jpg`). Worst three:
1. Unreadable: grey fish on grey stone, three fish a tank, tiny.
2. The hop is a slow slide (1.1 to 2.4 s for a length and a half), not a dart.
3. Fish lying on their sides (a third to a half of the time in a dart or glide).
Changed: the model, not numbers. The folded fins were still paddles for sideways water low on the body: a fin laid back is now shielded.
Roll gets first call on the fins. Turn-flicks. Sixteen fish. Paler fish, darker stone, an eye.

**Round 2** (take B: 16 fish, 45 s; `b_sheet.jpg`). Readable and cichlid-shaped. Worst three:
1. Never still: hanging 8 to 29% of the time against the film's 70%; a move took 2 s.
2. Long nose-down swims to a bite.
3. Rolling in turns (past 25 degrees 10 to 20% of the time).
Changed: it hangs where it stops (it had been creeping to an exact point); it tips by the tail fin's lean and not by arching (an arched body
carries the tail off the roll axis); the tall fins resist roll by the square of the roll rate; calmer urges.

**Round 3** (takes C and D; `c_sheet.jpg`, then the first stacked sheets: `d_compare_hang.jpg`, `d_compare_hop.jpg`, `d_compare_bite.jpg`,
`d_both.jpg`). Between C and D: tail beats at 13 a second for at most 0.42 s (the hop took a second in C), no dart steeper than 50 degrees,
the fins come out as keels when the tail rolls the fish. In D a move takes 0.5 s (1.6 lengths in 0.67 s), roll past 25 degrees is down to
0 to 5% of the time, and the two seconds of hanging beside the stone match the film's. The bite strip is close to the film's: it comes in,
hangs level over the stone, tips and puts its mouth on it. Worst three:
1. The hop is not level. The film's fish shifts a length along the rock, side-on and level. Ours turned into the picture and went down
   between two stones at 50 degrees, seen from behind.
2. After the hop it sat nose down in a crevice instead of hanging level in open water; at any moment several fish are pitched up or down
   where the film's are level. And too many moves: one every 1.5 s a fish, each with a turn of 75 degrees.
3. The bite ends standing on its nose (78 degrees); the film's biter tips 40 to 60.
Changed: a fish now goes where it is looking and along the rock (of the places it could take, those ahead of its nose and near its own
height come first, loosely); a dart goes no steeper than 25 degrees and the fins lift or sink it the rest; it tips no steeper than 55
degrees and stands off to one side of a spot on top of a stone; it hangs 1.5 to 3.5 s.

ROUND4

STILL

NEXT
