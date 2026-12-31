# cichlid, Run 2, stage "motion" (24 Dec)

The one thing that matters in this view: a mbuna working its patch of rock. It hangs beside a stone on its side fins, drifting a little; swims slowly and
smoothly to another place; noses into the rock and grazes along it; turns about on the spot with one bend into a C; and now and then darts at a smaller
fish that stays too near, which darts away. This stage built that on the shared physics and filmed it grey through both TVs. Two builders: the first to
round 4 (cut off at 07:44), the second from 09:37 to the end.

## What was built

**`aquarium/tools/cichlid_sketch.py`**: put right for the owner's two corrections. `TANK` is the glass itself, `EYE` the person standing in front of each TV, both written
here once; `panes()` is the only way to the windows. Numbers in `aquarium/handover/cichlid.md`.

**`aquarium/tools/cichlid_motion.py`** (the model, one file, on `aquarium/service/world/swim.py`, imported and not changed).

- **The body.** `Body`: one `swim.Pieces` and one `swim.Swim` hold all sixteen fish of the two tanks. Each fish is a `swim.Spine` of 17
  stations (the outline is the photographs': deep, flat-sided, long back fin, blunt head) plus two pieces of its own for the side fins. 19
  pieces a fish. An 11 cm fish weighs 17.7 g; a side fin carries 2.4 g of water.
- **The side fins are an adapter of its own.** `Spine` only knows a fin as a fixed plate. After `spine.beat()` each step, `Body.fins()` writes the two fin
  pieces again as rowing paddles: a sweep angle, a droop, a stroke direction, and a feather (face-on for the power stroke, edge-on coming
  back). A fin laid back against the flank is shielded (its drag and carried water are scaled down). `swim.Swim` works out each piece's own
  speed from where the piece was, so the paddles push on the water with no force written.
- **The reflexes** (`Reflex.act`): three gaits and nothing else.
  - 0, easy: at its place the paddles hold place, heading and roll (a 4 x 6 table `G`, least squares from the fins' own geometry, says which stroke
    gives heave, surge, yaw or roll). To a place further off it swims at `EASY` times the way still to go, never faster than its own `cruise` (0.6 to
    1.1 lengths a second): a slow part-swung tail (2.4 beats a second) and paddles together, on a body bent toward the way, nose along its climb.
    A way far round is one or two quick strokes on a body bent into a C. It tips by pulling back on low-hung fins while the tail drives.
  - 1, the dart: the full tail at 18 beats a second on a bent body, paddles laid back, a quarter of a second or so. Only when a fish means to.
  - 2, the glide: tail still, paddles held out as brakes, tilted against roll.
  The reflexes only ever set the tail's beat, bend, arch and lean and the paddles' strokes. No position or speed is set anywhere.
- **The urges** (`Mind`): hunger, restlessness and temper on clocks of their own pick among hang, approach, tip, bite, dart. A fish has a ground of 25 cm round
  a home spot and picks bite spots on the stones' skins inside it with clear water in front. A bout of bites works along one face: its jaws hold a spot
  (a spring that tears off when stretched) while its body swings round its mouth, then it lets go and takes the next a fraction of a length on.
  A smaller fish that stays within 1.8 lengths, ahead of it, is darted at when its temper is up, and darts away.
- **The tank** (`Tank`, `World.walls`): the sketch's stones as ellipsoids, the sand, glass, walls and surface, all as spring pushes on the
  body's stations through `Swim.step(push=...)`; a soft push keeps two fish from passing through each other.
- `take()` steps the world at 240 a second and saves 30 frames a second to an `.npz`.

**`aquarium/tools/cichlid_draw.py`** (the pictures): a grey fish mesh bent each frame as the physics bent it (body, eye, back, anal, tail and belly
fins, the two side fins as separate leaves), the stones drawn again as meshes so fish pass behind them, the sketch's grey tank as the
background, through this view's own panes. It cuts the film's frames (`SHOWS`: four kinds of movement, with their film, second and crop), finds the
same kind of moment in a take, and stacks the film's eight frames above ours at the same spacing.

## How to run it

From the repo root, `PY=~/.venvs/sm-aquarium/bin/python`, `D=<workspace>/assets/cichlid/motion` (not in the repo); each through `aquarium/tools/builder_cpu.sh`, the few commands of one round in one
fixed script (`builder_cpu.sh bash YOURS.sh`), ten minutes at most: the queue has no order and a wait was 2 minutes to two hours.

```
$PY -m aquarium.tools.cichlid_motion check | reflex | tip | turn | chatter     # one fish in open water: its motors, its reflexes, a tip, a turn on the spot, no buzz
$PY -m aquarium.tools.cichlid_motion take $D/take.npz 60 0                     # 60 s, seed 0, both tanks (about 70 s of processor)
$PY -m aquarium.tools.cichlid_motion budget $D/take.npz                        # how they spend their time, beside the film's
SCENE_FILM_SS=1 $PY -m aquarium.tools.cichlid_draw round $D/take.npz NAME [--kinds swim,dart,turn,graze]        # a round of looking
SCENE_FILM_SS=1 $PY -m aquarium.tools.cichlid_draw close $D/take.npz OUT.mp4 --seconds 10 --every 2 --size 640x360   # a cheap film, closer
$PY -m aquarium.tools.cichlid_draw clip $D/take.npz OUT.mp4 --at S --fish F --seconds 20      # both TVs whole, 960 x 540 each, 30 a second
```

## The first builder's checks before any picture (open water, one fish)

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

**Round 4** (takes E and F, 07:31 and 07:43; `e_compare_*.jpg`, `f_compare_*.jpg`, `f_clip.mp4`; the builder was cut off here, and the next one wrote this from
the sheets, the logs and the code). Between E and F: no dart at a place abeam (it went round it and never arrived); the bite became a grip of the jaws.
After F: the pitch motor (fins pull back low, tail drives), the turn on the spot by a bent, beating tail. Worst three in F:
1. The pace. A fish starts some 50 tail bursts a minute and is still 38% of the time. In the film most fish drift or swim slowly and smoothly; one dart in
   four seconds among ten.
2. No easy swim at all: it has a hover and a dart and nothing between, so every shift of a length is a jerk with a whirl on the spot before it.
3. The bite is level, held for a second, then it backs off. It should stand out from the rock and work along it.

**Between rounds 4 and 5: the film looked at again, at its full rate** (`film_swim2.jpg`, `film_dart2.jpg`, `film_turn2.jpg`, `film_graze2.jpg`). Three of this
view's readings of it were wrong and drove the model the wrong way: the hop at 0:16.0 is another, smaller fish's dart (1.3 lengths in a fifth of a second, 35
degrees nose down); the "bite" at 0:17.7 is the barred fish turning about on the spot, bent into a C; the big blue and the yellow one swim, slowly.
Changed, the model and not its numbers: an easy swim (slow tail, part swung, paddles rowing, on a curve, nose along its way) is now the ordinary gait and is
one with the hover; a dart needs a reason (seeing a smaller fish off, being seen off, seldom a whim) and beats at 18 a second; a turn far round is one or
two quick strokes on a C, a small one a slow sway; a bout of grazing works along the face with the mouth on it and the body swinging round it, at any
steepness; the smaller fish that stays close in front of a bigger one is darted at.
The tank and the eye were put right at the same time (the owner's two corrections).

**Round 5** (takes G and H, 24 Dec, 10:10 to 11:20; `g_compare_*.jpg`, `h_compare_turn.jpg`, `h_compare_swim.jpg`, `h_compare_dart.jpg`, `h_compare_graze.jpg`, `g_close.mp4`). The slow swim and the C-turn now lie beside
the film's yellow and barred fish without a difference of kind; two paces and a turn of about 150 degrees in half a second. The fish stand out from the rock with the mouth on it. Worst three:
1. **They graze too seldom:** 13 bites came off of 61 tries (H). A fish stopped just short of the stone and gave up.
2. The dart starts slowly: .7 of a length in the .4 s the film's fish needs for 1.3.
3. At the rock they are stiff: mouth on, body straight and level, no swing.

A fault found in G by looking at a resting fish: it was being driven off its place at up to one length a second. Its fins' stroke direction flipped at every step (120 a second) when little was asked of them, and the
bend of its body answered its own recoil. No picture showed it as a tremble, only as wandering. Cured in the model (a stroke keeps its direction until something is really asked; the muscles take 0.05 s), and `chatter` now counts it: the
share of steps in which a control or the body's turning changes its mind, 86 to 92% before, 2% (controls) and 11% (body) after.
Changed after H: it closes on the stone, not on a point in front of it; the dart's tail comes up to its beat at once; the body swings 28 degrees about its mouth every second or so; quarrels a little oftener.

**Round 6, the last** (take I, 11:45; `i_compare_dart.jpg`, `i_compare_graze.jpg`, `i_compare_swim.jpg`, `i_compare_turn.jpg`, `i_close.mp4`). 57 bites of 74 tries; still 71% of the time (the film: about 70%); a dart of 1.7 lengths in half a second;
0.6 darts a fish a minute. The dart goes across the picture level and stops level, as the film's does. The grazer holds the stone with its mouth while its rear swings up, round and down, as the film's striped one does. Worst three:
1. **It never stands on its nose.** The film's grazers stand at 45 to 90 degrees to the face, some straight down. Ours reach about 35 degrees when 50 is asked, and 10 on average.
2. **The fish seen off does not get away.** It does dart (6 to 8 lengths a second, an eighth of a second after the other), but both go the same way and stop in the same place, so they end side by side and hang there together
   for two seconds (fish 8 and 15 at 0:23.7 of take I, 7 s into the clip; fish 0 and 6 at 0:53). It should leave across the line of the attack and further than the other comes (`Mind.flee`).
3. A fish that hangs is very straight and level (96% within 15 degrees), where the film's hang tilted by 20 to 45 now and then.

## What is still wrong

- The three of round 6. The first is the one to cure. Its cause is known: side fins low on the body and a part-swung tail balance the fish's own righting at about 35 degrees, and pulling harder does not help (`tip`, four
  settings, 31 to 36 degrees). It needs a kind of push that is missing: the tail beaten with its fin leant, or the fish swimming down onto the stone and catching it with its mouth at that angle.
- A side fin held at more than about 20 degrees to the water keeps a turning couple that a real stalled plate loses (`SEPARATES` in the big tank's manta file has the cure). Not put in here; it can matter in the brakes.
- One 60 s take is all the counts rest on. No ten minutes have been stepped, so nothing is known of long quiet stretches or of fish that wander out of their ground.
- The stones are ellipsoids of the grey layout. Fish do not use caves or gaps: nothing like that is modelled.
- The grey fish's side fins are drawn larger and more solid than real ones, which are clear and hardly show. Right for judging, wrong for the finished fish.

## The card

`<workspace>/review/cichlid-2-clip/`: `clip.mp4` is one fish's part of the right TV (0.5 m of its 1.65 m) through a still camera, 20 s of take I from its 17th second: it bites at a stone, turns, hangs over another, darts at a smaller fish and stops 9 cm behind the glass, hangs there, turns
about, goes back up to a stone 35 cm in, and grazes. A whole TV shows an 11 cm fish at 7% of its width, too small to judge, so the clip is the closer view. `compare.jpg`: the film's strips above ours, for swimming, turning, darting and grazing.
The same 20 s through both TVs whole and at life size, 960 x 540 each: `<workspace>/assets/cichlid/motion/i_both.mp4`.
Both films are drawn at single size (`SCENE_FILM_SS=1`; 3 minutes of processor each, twice the size would have gone over the ten a turn may take), so edges are a little jagged and the grey stones show their flats.
Last `chatter`, after every change: controls 0 to 3%, the body's turning 9 to 11%.

## What the next stage does first

**Read `keeper.md` beside this file first** (24 Dec, 13:51): the tank is far too quiet beside the film, and what to do about it.

1. **Stand on the shared parts and delete this file's copies** (the rule from 24 Dec, `docs/AQUARIUM_PLATFORM.md`): `fins.py` for the rowing and hovering, `life.py` for the urges, the pecking and the seeing off, `solids.py` for the stones, `base.py`
   and its `tanks()`. Read their notes in `aquarium/handover/platform/` and use a part when its note says **Ready**. `life.md` says today that its mbuna peck at a third of the wanted rate and that a nose-down body rows the wrong way: this
   file's figures are the ones to hold it to.
2. What to carry over is the numbers and the measures, not the code: the easy swim (0.6 to 1.1 lengths a second, 2.4 beats, half swing), the dart (18 beats, a quarter of a second, only at a neighbour), the C-turn, the grazing bout (4 to 9 bites, 0.8 to
   2.2 s each, on along the face), the hang (2 to 6 s), and `chatter`, `budget` and `round` as the checks. Lay the shared parts' fish beside the film with `cichlid_draw round` and beside take I.
3. Then the nose-down grazing, the smaller fish's leaving, and ten minutes stepped without drawing: the longest quiet stretch, darts a minute, fish in each TV.
