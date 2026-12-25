# home-reef, Run 5, stage "mend" (25 Dec, from 05:45)

One builder, alone. The keeper's list from the last run, in its order:
1. The right TV (seahorse tank) reads as nearly still over short stretches: the seahorses change perch only about every 32 s.
2. The anemone's fingers are thicker, straighter, more packed and darker than the film's thin pink curling fingers.
3. The smooth patch of stone where each crown sits still shows in the rock's close crops (keeper's point 2 of 24 Dec, 19:35).
(Light through the flesh is the engine stage's.)

## A film for the seahorse tank (there was none)

Run 1 found none. Fetched at 480p into `<workspace>/assets/home-reef/references/seahorse-film/` (not in the repo; standard YouTube licence, for looking at only):

| File | Film | What it is |
|---|---|---|
| `yEq_tNWxAPM.mp4` | "My Erectus Seahorse Tank", Georgina Perry, 147 s, https://www.youtube.com/watch?v=yEq_tNWxAPM | a home tank, whole, hand-held but steady for stretches (6-34 s, 84-106 s): three or four H. erectus on artificial corals and grass, a spotted goby on the sand |
| `BKU6D5Nkssc.mp4` | "My Hippocampus Erectus Seahorses", btreyes1, 189 s, https://www.youtube.com/watch?v=BKU6D5Nkssc | a home reef tank, closer: seahorses on rock, leather coral and weed |
| `C4DyraiP9ZQ.mp4` | "Seahorse tank - Natural history museum Karlsruhe", Oliver Knott, 61 s, https://www.youtube.com/watch?v=C4DyraiP9ZQ | a museum tank, cut: seahorses in tall seagrass, pipefish, Banggai cardinals |

Sheets of one frame every 2 s: `<scratch>/sh_*.jpg` (scratch is `/tmp/claude-1000/s/881950641706/scratchpad/home-reef-5/`).

**What the films show, against ours:**
- **A held seahorse is seldom in the same pose two frames running (2 s apart).** It leans its whole body out from its hold, from upright to lying along the perch; it turns round the perch;
  it bows. Ours hung upright under its buoyancy; only its head and neck moved (look, every 4 to 18 s; bow, 6 to 25 s).
- **Most moves are short:** let go, a few seconds' swim to a hold a hand's breadth away, take hold. Ours made long swims to any free perch, each every 1 to 4 minutes, among ten perches
  mostly 15 to 40 cm apart.
- **Corrected in round 1, from dense strips (one frame a second, 24 s windows, `<scratch>/dense_*.jpg`):** over 24 s the three or four seahorses mostly stay on their holds (at most one moves);
  what makes the tank alive is the held ones' poses changing all the time, and the goby on the sand. My first reading (one or another under way most of the time) came from 2-s sheets of
  the hand-held stretches and was wrong.
- **What else moves there:** grass and weed in the flow; a goby on the sand; in the museum tank pipefish and cardinals in open water. Ours has its mandarin pair on the rubble.

## What I changed (model, not numbers)

**The seahorse's hold carries a couple** (`home_reef_core.horses`): the tail wrapped round a perch is a muscle, not a string. A held seahorse now holds its body out at the lean it wants (`lean[h]`:
forward over its face, and aside), against its own upright buoyancy and the water: a push at the head and its opposite at the tail's tip, sized from the angle between its up and the wanted up,
damped by its turning (less what is about its own length, which the side fins see to). Stiffness: `lean_stiff` 5 times its own righting moment; damping `lean_damped` 0.8 of critical with the water it carries.
In a gust it now sways on its hold. Nothing sets its attitude: the couple is a force on the body like any other.
- **A new habit, `lean`** (`home_reef.Lean`, scene file `urges.lean`): every 3 to 10 s a held seahorse picks a new lean, -0.3 to 1.2 rad forward and up to 0.35 aside; the world eases to it over `lean_s` 1.2 s.
  It lets go of it when it swims (it swims upright and takes hold upright).
- **A new urge, `hop`** (`do: move`, `within_m` 0.3): a short swim to a free perch within 30 cm, every 80 to 260 s each; `move` (anywhere) now every 200 to 600 s; `lean` every 3 to 10 s.
  Both swims off at night, lean at a fifth. (Round 1 had hop every 25 to 80 s: a let-go every 12.5 s among five, far more than the film.)
- **Six more perches** (appended to the right tank's list so that the first ten keep their numbers): two on the big fan, one on the middle fan, the back fan, the small fan, a stem in the middle clump.
  The fans and weed must be exported again (a twig or blade through every perch).

**The fingers** (`home_reef_crown.py`, `home_reef.py`, `home_reef_anemone.py`, the scene file):
- Measured again beside ours at the same framing (an 8 cm fish 170 px long in both): the film's shafts are 4 to 4.5 mm and its swellings about 7 mm; ours were 5 and nearly 10.
  `THIN` 0.8 on every finger's radius; the fullest swelling 1.6 times the shaft (was 1.78).
- So that the movement the owner said yes to stays as it was, `joint_nm` 0.00084 to 0.00131 (1/0.8^2: how far a finger leans in a flow and how fast it stands up both go with
  joint_nm times its thickness squared), and `shelter` 0.05 to 0.04 (a thinner finger shelters less).
- **Each finger curls of itself, more toward its tip,** and one in three turns the other way over its outer half (an S): the lasting set of each joint (`kink`) was one even arc of 0.05 to 0.20 rad a joint;
  now 0.07 to 0.26, rising from 0.3 to 1.9 times along the finger, and the S. The pull toward the light is 0.55 of what it was (`UP`) and the edge's fingers lean out 10 degrees more (`SPREAD`):
  the film's long fingers lie out and over; ours stood up like a brush.
- Paint pinker and lighter, from the film's fingers sampled beside ours on the hero sheet (film middle 170, 100, 75, brightest tenth 238, 162, 145; ours 127, 75, 55 and 205, 133, 112).
  The grey drawing's stand-in for shadow at the roots is softer (it darkened the lower 60 % of each finger by up to 70 %).

**The stone under each crown** (`home_reef_rock.py`): hollows now come to within 0.9 disc radii of a foot (were kept off out to 1.24), the cut under the disc carries the rock's dents at full depth
(half before; still dents only, so nothing comes up through the disc), and the painted "crown's shade" is 0.30 out to 1.2 radii, patchy (was 0.62 out to 1.45, an even grey disc; the engine casts its own shadow).

## The rounds of looking

Scratch: `/tmp/claude-1000/s/881950641706/scratchpad/home-reef-5/`. `horses_check.py SECONDS` measures the seahorses (whole-world ms a step, tilt, how often a held
one's up turns more than 10 degrees between frames 2 s apart, share of time one is under way, speed, let-go rate, and chatter: how often the turning rate's change reverses sign
from one step to the next).

### Round 1 (06:05 to 06:35)

- Seahorses, 150 s (hop then 25 to 80 s): 4.78 ms a step for the whole world; tilt from upright median 16 deg, p90 43, most 53; a held one's pose changed more than 10 deg between
  2-s frames 73 % of the time (more than 20 deg 40 %); one under way 80 % of the time at 3.2 cm/s (p90 5.9); 12 let-goes in 150 s; reversals 0.078 of steps (most 0.097): no chatter.
- Sheets: `r1-right.jpg` (the right TV, a frame every 2 s, 24 frames) and its crop `r1-right-crop.jpg`, beside the dense strips of the films;
  `<workspace>/assets/home-reef/shapes/round11-hero.jpg` (the film's four moments over ours, the real shapes), its crop `r1-hero-crop.jpg`, and `round11-rock.jpg`.

The three worst differences:
1. **Seahorses change place far too often** (nearly every frame of the strip one is swimming; the film's mostly stay). Fixed: hop every 80 to 260 s, move 200 to 600 s.
2. **The anemone: most fingers plain rods**, where nearly every one of the film's has a fat swelling and a small nipple, the short front ones clubs. Thinner and pinker now, which reads
   much nearer the film; the swelling share was the model's (only the outer 60 % of the disc swelled at all, the short ones hardly): 38 % of fingers swelled more than half.
   Changed: every finger outside the mouth swells (the inner ones at 0.55), one in eight plain (was one in five), the short ones clubs at 0.7 (were 0.12).
3. **The smooth pale seat under each crown is still there** (`round11-rock.jpg`, middle and right). Cause, in the model: the cut under the disc shaves everything above a sloped plane
   out to 1.75 disc radii and leaves only dents, and the hollows are carved only near the old surface, so where the cut goes deeper no hole is left; the flat open top then takes
   the cream crest colour. Changed: the hollows are carved near the surface as it will be after the cut, and outside the disc the stone's small relief (lobes excepted, so nothing
   rises into fingers lying over the rim) stands up again, up to 12 mm.

Also seen, not changed: some long outer fingers are straight whips reaching far out; the colour is a little mauve beside the film's salmon (the sheet's light is plain grey-blue).


### Round 2 (06:48 to 06:58)

- Seahorses, 240 s (hop 80 to 260 s, move 200 to 600 s, lean 3 to 10 s): 3.97 ms a step for the whole world; tilt median 16.9 deg, p90 40.9, most 56.5; a held one's pose changed
  more than 10 deg between 2-s frames 68 % of the time (20 deg: 37 %); one or another under way 26 % of the time (each 2 to 14 %), 3.3 cm/s (p90 5.5); a let-go every 34 s among five;
  reversals 0.078 of steps (most 0.096): no chatter.
- Sheets: `r2-horses.jpg` (the right tank's middle, 70 cm across, a frame every 2 s, 24 frames) beside `dense_a.jpg` (the home tank film, a frame a second);
  `round12-hero.jpg` and its crop `r2-hero-crop.jpg`; `round12-rock.jpg`.

The three worst differences:
1. **The stone's pale seat is still there** (`round12-rock.jpg`, middle and right), unchanged by round 1's change. The cause is under the disc itself: there the cut kept a plane with dents
   only, and the rock's relief is mostly its large lobes, which keep `rise` above the dents' mark over a whole crown: flat. Changed (model): the stone's small relief (lobes excepted)
   both ways everywhere, sunk 10 mm under the disc so that nothing reaches its underside.
2. **Seahorses hang on open twigs against the water;** the film's sit against corals and rock, half hidden, one lying along a coral head. A layout difference (where the perches are),
   not a motion one: not changed in this stage. The motion itself now reads as the film's: they stay on their holds for minutes and their poses change all the time (lean out, lie along,
   bow), now and then one hops a hand's breadth.
3. **The anemone: some long outer fingers still stand as straight whips above the crown;** the film's long ones curl over and droop. Most fingers now carry the bulb and nipple
   (from 38 % to most), thinner and pinker: much nearer the film. Not changed further: the whips are the `arch` fingers (1.25 to 1.55 times as long, pulled up 0.3 as hard), which
   the world's motion also uses; the next stage should look at them in the engine first.

### Round 3 (07:05 to 07:29: two rock sheets, `round13-rock.jpg` and `round14-rock.jpg`)

- `round13-rock.jpg` (round 2's change): the seat still flat. Read again: under the disc the relief was clipped at +10 mm against a 10 mm sink, and the small relief there is often
  more than 12 mm, so it was clamped to the plane; and the hollows were kept out to 0.9 disc radii of the foot. Changed (model): under the disc the seat is sunk 24 mm with the
  small relief whole up to that (it can never reach the disc's underside), easing to round 2's rule over 1.0 to 1.3 radii; the hollows come in to 0.75 radii (the column still
  stands on solid stone; the column's own 40 mm reaches into the sunk seat).
- `round14-rock.jpg`: **the seat is gone** in both close crops: ridges, knobs and holes run through where the crowns sit, as on the rest of the stone.

The three worst differences now (none of them the keeper's three):
1. Seahorses on open twigs, where the film's sit against coral (round 2's point 2): layout.
2. Long outer anemone fingers standing as straight whips (round 2's point 3).
3. The stone is evenly porous and olive-cream all over; the film's is chalk-cream with fewer, larger hollows near the light and darker, greener lower down. Its colour and light
   are the engine's to judge (the drawing here has one grey lamp).

### Round 4 (08:27 to 10:25): the lean drove a seahorse through its fan (found by the view's own test, not by eye)

- `test_home_reef.py` (4 minutes) failed: seahorse 13 16.5 mm into a solid at 31 s. Traced (`horse_deep.py`): held on "the middle fan, high", 25 mm in front of the fan (a plate
  8 mm thick), leaning 0.98 rad, its head through the plate. The lean couple (5 times its righting) pushes harder than the contact answers, and once a piece is past the plate's middle
  the contact pushes it on through. A real seahorse's lean stops where its body meets the fan.
- Changed (model): **a lean goes until the head or trunk meets something, and there the tail stops pushing into it** (`World._lean_off`, each tick, from the contact pushes on the
  head and trunk pieces, never the tail at its hold): from beside, the lean keeps only its part along what it met; from below (sand), it eases off a tenth a tick.
  A first try that shrank the whole lean on any touch kept the test green but made them stiffer (median tilt 6.8 deg, pose changed in 47 % of 2-s pairs).
- After (240 s): 3.98 ms a step; deepest seahorse 2.0 mm (limit 10); a held one meets something 5.6 % of the time; tilt median 9.0 deg, p90 35.8, most 56; pose changed more than 10 deg
  between 2-s frames 51 % of the time (20 deg: 27 %); one under way 28 % of the time; a let-go every 48 s; reversals 0.08 (most 0.061): no chatter. `test_home_reef.py` 15 passed.
- Cost: round 2's 68 % of 2-s pairs was partly leans pressed into fans. The film's held seahorses change pose in most pairs; ours now in half. Not changed further in this stage.

## What is still wrong (for the next stage)

- The seahorse tank's layout: perches on open twigs read as birds on branches; the film's seahorses hold on among corals and rock. Moving perches is the layout's, not the motion's.
- The anemone's arch fingers stand straight above the crown.
- Light through the flesh, the colour of the stone and the fingers under real lamps: the engine's.
- The held seahorses change pose in half of 2-s pairs; the film's in most. More leaning out along the perch (away from what they hold) is the next lever, not a faster lean.

## Next stage first

The engine's first stills (aquarium/handover/home-reef.md, "Next: in the engine"): look first at the fingers' colour and the stone's under the lamps, and at the seahorse tank
from the standing eye; then the layout of its perches.
