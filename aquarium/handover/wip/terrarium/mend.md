# Terrarium, stage "mend" (Run 5, 25 Dec 2026)

Begun 25 Dec, about 06:10. No earlier builder had begun this stage. The world stage (`world.md`) ended with two tests red and five things a viewer would see; the keeper wants them fixed before the engine.
What to fix, in its order: (1) a frog 9.3 mm into the ground on a hard landing; (2) one leg 95 % hidden under the shell on a steep climb; (3) swimmers row and cover 1 to 2 cm/s; (4) the tip over the log's edge, 1.2 s in one seed and 4.8 in the other, with 0.2 s snaps;
(5) a night run of the encounters tool for the boa at dusk; (6) `kept.world_at` cannot keep the world at 60 s of seed 3.

Scripts of this stage: `aquarium/tools/terrarium_probe.py` (the checks below, kept); scratch in `/tmp/claude-1000/s/881950641706/scratchpad/terrarium-5/`.

## Findings and changes

**Probe 1** (scratch `swim1.py`, `frog1.py`, `kept1.py`, `legs1.py`; one job, about 9 min of processor):

1. *The frog.* Twelve minutes of the two frogs alone, hopping every two seconds or so (short and long hops): 5.0 mm at most, landing at up to 1.6 m/s. So a hop alone does not make 9.3 mm. Cause found in the code: the legs' spring pushed the frog away from
   whatever was nearest, and turtles (moving capsules) are in that. A shell close over a frog pushed it down into the ground. Changed (the model): its legs stand only on the set (`Frogs.ground`, the solids without the turtles); a shell that comes against it shoves it
   as one body shoves another (`SHOVE`, with the shell's own speed); its belly meets the ground once the legs have folded to where the drawn belly is (`BELLY` .19 body lengths under its middle, from `terrarium_frog.py`'s own outline) and takes the rest of the fall dead,
   and bears whatever still presses it in. Its seats are chosen on the set, not round where the turtles happened to be at the start.
2. *Legs hidden* (four turtle-minutes of each seed in the climbs harness, legs every half second): seed 1 over half hidden 1.2 % of samples, worst 1.12; seed 2 1.7 %, worst 0.86. The worst, by what the leg was doing:
   a front foot reaching for, or holding, a hold under the turtle's own chest (going down the log nose first at 43 degrees; settling to bask with a hand 0.11 shell lengths from the middle line): 0.67 to 0.83 inside the shell;
   a rowing front leg whose foot is out level with the hip, its elbow up under the rim: 0.6 to 0.8; a rowing foot near the bed: up to 0.94 in the sand.
   Two causes. (a) The elbow's place is the drawing's (`terrarium_turtle.pose`): it bends toward a fixed pole that leans up; with the ankle near the body the elbow rises into the shell. (b) `_feel` offered holds "in under the shell", and a held front foot that the
   shell climbed over might not let go while steep (`finished = False`).
   Changed: (a) `elbow()` in `aquarium/tools/terrarium_turtle.py`: an elbow that would stand above its root while inside the shell's plan is bent lower, the pole turned down about the root-to-ankle line in five steps, until it is not; elsewhere the drawing is as it was
   (the climb the keeper called very good is untouched). (b) No hold inside the plastron's plan (`UNDER` .34 x .46 shell lengths); a held front foot that the shell has come over lets go and reaches again, as long as another foot holds.
3. *The swimmer alone* in the right pool's open water, 12 cm down, its asks held: go 1: 9.2 cm/s; go .64 (roaming): 3.7; go .4 (near its goal): 1.9. Distance a stroke falls from 9.2 to 4.8 cm as the effort falls: something resists in proportion to speed.
   It is `CALM`, a linear friction of .25 a second of the body's mass on every station's whole velocity, about 1 N per m/s; the shell's own drag at 10 cm/s is 0.04 N. It was meant for a floating shell that would otherwise rock for ever.
   So neither the stroke nor the urges: a drag that is not water's. Changed (the model): `CALM` acts on the shell's turning, and on the bobbing of a piece that cuts the surface (where a shell makes waves), not on travel through the water.
4. *kept.* Brought back from a pickle at 60 s of seed 3, the first state that differs is each mind's `right`: a view of the shell's axes (`R[:, 0]`), which pickle brings back as a copy that no longer follows them. `right` is now a copy taken at each thought.
   (A view's copy changes nothing that is read between thoughts, so this alone may not be the whole fault: checked again in probe 2.)

**Probe 2** (scratch `swim1.py`, `swim2.py`, `kept2.py`, `legs1.py`, `terrarium_climbs 4`; after the changes above):

3. *The swimmer, again.* Without `CALM` on travel: go 1 10.9 cm/s, .64 4.5, .4 2.3. So point 3's guess was wrong: `CALM` was 15 % of it, no more. `swim2.py` took one resistance away at a time (the recovery feet's plates, the head, the
   shell along, across, its shedding): none of them moves the speed by more than a centimetre a second. The water does not hold it back. What does is the stroke: effort set only the RATE of the sweep (`ph += STROKE * go * dt`), so
   at a cruise's effort (.64) the feet swept at two thirds of their speed, pushed on the water with under half the force, and a turtle that weighs nothing in water barely went: a treadmill. A real one at cruise makes a full, quick stroke and
   glides (the note: "in water it weighs nothing and glides"). Changed (the model): **stroke and glide.** The stroke is made at its own speed (`PACE`: only under .35 of effort does it slow, to nothing at none); less effort is a longer glide between
   strokes with the legs held back (`GLIDE`, the clock's share where they hold), so that the cycle's time is still what the effort asks. At go 1 nothing changes.
6. *kept.* After `right` it still differed after two ticks, in the fish: life.py's `hang` and `stay` are views of `flags` columns, and a pickle brings them back as copies (the reef's world has the same work-round). `World.__setstate__`
   makes them views again. Now `kept2.py 60`: **kept whole over 20 ticks at 60 s of seed 3.** The fault was in this world (and in life.py's views, reported).
2. *Legs*, the test: `most [0.74 0.80]` against its limit .92 (was .95): **green**. Of four turtle-minutes in each seed: over half hidden 0.96 % and 0.86 % of samples (1.18, 1.74 before), worst 0.86 and 0.85; what is left is feet in the ground,
   most at t = 0 (turtles that begin lying, with their legs in the standing pose and their feet not yet laid). Changed: a turtle that begins lying begins with the lying pose and its feet resolved once.
1. *The frog*, the test: **4.1 mm** (limit 8).
   New in the same test run: **fish 9.3 mm into the set** (limit 2) and 2.9 mm out of the water (limit 0), seed 3. The world stage measured 1.5 mm. Being found (probe 3).

**Probe 3** (`terrarium_probe.py swim`, `fish`, `tip`; after stroke and glide):

3. *The swimmer*: go 1 11.1 cm/s (unchanged), go .64 (a roaming cruise) **8.4 cm/s** (4.5 before), go .4 (near its goal) **7.8** (2.3). A cruise now covers its length in four seconds, strokes once a second and a half and glides between.
   Still under the note's 10 to 20 at a cruise: the urges ask .64 there, and the shell's drag rises with the square of speed, so the next centimetres cost much more stroke. Left as it is until it has been seen beside the film (round 1).
   The fish 9.3 mm into the set (probe 2): with the swimmers' new way of going, ten minutes of seed 3 found **no fish more than 2 mm into the set** (`terrarium_probe.py fish`). The test will say.
4. *The tip*: in four turtle-minutes of each seed in the climbs harness one haul-out each: seed 1 35 to 12 degrees in 6.7 s, fastest 43 degrees a second (no snap); seed 2 a snap of 111 degrees a second.
   Tick by tick (seed 2, 94.2 s): the turtle had stopped on the log's flank 43 degrees nose up, nearly at its spot, and began to lie there (the film's 3:06 has one hanging half out on the flank like this).
   As `lie` passed .8 **all four legs let go in the same tick** (HHHH to RRRR) while two of them still bore half its weight, and the shell fell 12 degrees in a tenth of a second onto its belly.
   That is the snap, and it is the model: a leg of a lying turtle let go as soon as it was told to lie, whatever it held up. Changed: a lying turtle's leg lets go only once it bears less than `LAID` (.12) of its weight, or the shell
   lies on three points; until then it goes on lowering the shell at its own rate (`LOWER`), as a turtle lets itself down.
   Turned normals (together stage's check, found here): on the legs about 1.5 % of vertices were far off. Mostly where the loose skin at a leg's root is part shell (`stay`): the normal turned wholly with the leg. Now it turns by (1 - stay).

**Probe 4** (`terrarium_probe.py tip 4 1`, `tip 4 2`, after `LAID`):
- seed 2: the snap is gone (fastest 49 degrees a second, was 111). The turtle now lies on the flank 36 degrees nose up, held by its front right leg (.64 of its weight) and a hind one: the film's 3:06, a big one hanging half out on the log's flank.
  It does not tip over the edge in this window: it chose to lie there ("nearly there, and no nearer to be got").
- seed 1: 35 to 12 degrees in 6.7 s, fastest 43 a second (unchanged: it was not lying). The fastest moments are a front hand let go to reach for the next hold while it bore .45 of the weight: 2 degrees of drop in a tenth of a second, a lurch; the film's climber lurches the same way at 0:36.
  So the tip now takes 4 to 7 s where the film's takes about 4, and no snap; the lurch is left.

**Probe 5** (job 9: the tests, and the boa at dusk):
- `pytest aquarium/service/tests/test_terrarium.py`: **12 passed** (175 s), after stroke and glide, `LAID` and the rest above. `pytest aquarium/service/tests/test_scenes.py -k terrarium`: **8 passed** (cost included; scene.ms 6.0 untouched).
  So the fish 9.3 mm into the set of probe 2 is gone with the swimmers' new way of going (the test's limit is 2 mm).
5. *The boa at dusk*: `terrarium_encounters 10 --seed=1 --night=0.6`. In ten minutes it stirred twice, both times lifting its head and looking about (head up 20 % of the time, 12 lifts an hour, the tongue 120 times an hour); it did not hang its head
   over the pool. That is chance, not a fault: at night .6 it stirs every 2 to 5 minutes (260 to 700 s divided by 1 + 2 x .6) and .48 of its stirrings are a hang (.15 by day, .7 by night), so two looks in a row come one time in four.
   The right tank's frogs hopped 210 times an hour and gave way to a turtle 30 times an hour.
   A longer run of another seed: round 2 below.

## Rounds of looking (sheets in `<workspace>/assets/terrarium/world/mend-r*.jpg`)

**Round 1** (job 12: `terrarium_film take m1.npz 70 --seed=2 --after=10 --ask=turtle_climb` at single size; `mend-r1-wide.jpg` both TVs every 10 s; `mend-r1-compare.jpg` the left TV under the film's twelve frames;
`mend-r1-north.jpg` the right TV at 1280; crops `mend-r1-crop-bask.jpg`, `mend-r1-crop-north.jpg`). After all the changes above.
- Asked, the climber was a turtle of the right tank: it made for the lamp, tried the rocks three times in ten seconds (pushed up, slid back: "backs off the rocks"), and at 45 s climbed half out onto the back of one already lying on the bank,
  standing steeply on its hind legs with a hand on the other's shell, then went back into the water at 56 s. The film's 3:30 to 3:40 has exactly this, a turtle steep on another's back; the film never shows a turtle fail three times on stones, but it shows them
  heave and slip at 0:30. At 65 s two lie one partly on the other at the waterline, as the film's stack at 3:40.
- The left TV: the two basking turtles beside the film's (0:28 to 0:48, 3:06 to 3:40): legs splayed back along the log, a front foot hanging over its side, one neck out with the head up; both still for the whole take, as in the film. The swimmer
  below them rows and glides. The boa lies coiled on its branch, still (day).
- The three worst differences a viewer would see:
  1. The climb was not on the left TV, so this round says nothing new about the tip over the log's edge (the probe's numbers stand: 4 to 7 s, no snap; one lurch of 2 degrees). Round 2 takes seed 1, whose climb is on the log.
  2. The right tank's climber pushed at the stones three times in ten seconds; each try is a heave and a slide of a few centimetres. In a minute of film no turtle fails like that, but nothing in it is wrong for the animal. Left as it is.
  3. Seen at 1280 the swimmers' legs and the basking turtles' legs bend at the knee and the ankle with no tear or stretch; the left basking turtle's front foot hangs down the log's side; in grey it cannot be told whether it touches.
  Nothing here asks for a change of model.

**Round 2** (jobs 14 to 16: `take m2.npz 60 --seed=1 --after=10 --ask=turtle_climb`, the asked climber again in the right tank; scratch `pick.py`: the first seed whose asked climber is in the left tank, by a copy of the world's own rng, is seed 4,
so `take m3.npz 70 --seed=4 --after=10 --ask=turtle_climb`; `mend-r2-compare.jpg` under the film's frames, `mend-r2-drop.jpg` every half second from 46 to 53 s, `mend-r2-stroke.jpg` two swimmers every 0.2 s from round 1's take).
- The swimmers (0.2 s apart): legs sweep back spread and come forward folded, bend at the knee and the ankle with no tear or stretch where they leave the shell, and glide with the legs held back; the skin is one piece.
- The log climb (seed 4, the left TV): out of the water steep at the log's butt (as the film's 0:28 to 0:40), then over a basking turtle's back and onto it (the film's stacking at 3:06 to 3:40). Good so far. But then it reared on the other's
  back, 49 degrees nose up for six seconds, rose to 69 degrees in a second and a half and **went over backwards**: from 8 cm above the water to on its back 30 cm down in half a second, a leg in the air; it righted itself in the water in two seconds.
  The film never shows that. Worst difference of this round, and it is the model (see round 3).
- 2. and 3.: the asked climb went to the right tank in two seeds of three (the left tank has one swimmer, the right three; nothing to change: it is chance). The frogs are too small to judge in these films (20 px), and the film tool
  (`terrarium_motion_film`) draws the whole picture's buffers even when cropped: a frog at a useful size took 19 GB and was stopped. The frog's shape and pose are proven by the move check (0.0000 mm against the world's pose) and its stage's own sheets.

**Round 3** (`terrarium_probe.py rear 4 2 FIRST LAST`: the same world as round 2's take, tick by tick; jobs 17 to 20).
- Why it went over backwards: at 47 to 49 s it rested 49 degrees nose up on the other's back with both front legs free (nothing to hold on a smooth shell under the lip) and only its hind feet holding. When it wanted to go on (go rising at 49.4 s),
  the only legs that pushed were the hind ones; with nothing held in front and its belly off everything, they pivoted it up to 72 degrees and over. A turtle does not heave with its hind legs when it is reared up and no hand holds:
  it lets its front down. Changed (the model): past `REARS` (42 degrees) with no front foot holding, the hind legs neither drive nor lift the hips (`BACKS`: all gone by 51 degrees); lowering is left free.
- With that, the same world: it lowers its front at 43 s instead of rearing. Then, turning hard on the other's domed back, it slid off sideways into the pool on its back, and **held the log upside down under water for 15 s**: a leg let go only when the
  turtle was on its back mostly out of the water (`upset` needed under < .7). Changed: on its back in the water too (up below -.3) its legs let go; the water's righting turns it over in 1.6 s, and it climbs out again at the log by 58 s.
- So the three worst now: (1) a turtle on another's back can still slide off sideways into the water and land on its back for a second and a half; real basking turtles do slide off each other, the film does not show it. (2) The tip over the log's
  edge: 4 to 7 s, no snap (probe 4); the lurch of 2 degrees when a hand lets go. (3) The swimmers cruise at 8 cm/s, under the note's 10 to 20.

**The tests after round 3** (jobs 21 to 26):
- `pytest aquarium/service/tests/test_terrarium.py`: **11 passed, 1 failed: the cost** (`test_its_cost_over_ten_minutes`, the median step 12.1 ms against 4.0). `pytest aquarium/service/tests/test_scenes.py -k terrarium`: **7 passed, 1 failed: `test_its_cost[terrarium]`** (scene.ms 6.0;
  it passed in job 9). Both limits are left as they are.
- Measured, not guessed (alternating runs in fresh processes, the tests' own thread time): today's turtle and frog modules against the committed ones (Run 4): **mean 7.99 and 7.92 ms a step against 7.82 and 7.45**; and with or without round 3's two
  changes: no difference (medians 3.98 / 4.14 against 4.81 / 4.02). So this stage's changes cost about 0.3 ms a step at most; **the mean of about 8 ms a step was there before it.**
- Why the tests flip: the steps alternate, heavy and light (`life.step`, the fish's looks and wishes, runs every other tick; by parity 9.8 and 6.4 ms, or 13.5 and 2.2, as the turtles happen to fall). A median of a two-humped measure lands on
  either hump: 3.3 to 4.4 ms over 40 s, 12 to 13 over ten minutes. Job 9's pass was the median falling on the light hump. Where the time goes (by parity, ms a step): turtles 3.5 / 3.2, fish swimming 1.5 / 1.8, `life.step` 3.2 / 0, frogs 0.3 / 0.4,
  the rest under 0.3. The world stage measured the turtles at 1.5 ms; whether the machine or the shared parts changed since cannot be told from here (the A/B above holds both sides on today's machine and shared parts).
- **This is the one red thing this stage leaves**: the view costs about 8 ms a step, not under 6. What would bring it under: the turtles' kernel (3.4 ms for six turtles; it resolves every foot out of what it is in up to seven times a step), and
  spreading `life.step` over both ticks (half the fish each tick) so that no step is heavy.
- `kept2.py 60` after dropping this world's `__setstate__` (life.py's own fix landed, c1783f973): **kept whole over 20 ticks at 60 s of seed 3.**

## What is still wrong (mend)

1. The cost, above: about 8 ms a step against 6.0; the two cost tests are red.
2. A turtle on another's back can slide off sideways into the water and land on its back for a second and a half before the water rights it (real basking turtles do; the film does not show it).
3. The swimmers cruise at 8 cm/s against the note's 10 to 20 (the urges ask .64 of effort; the shell's drag grows with the square of speed).
4. The tip over the log's edge takes 4 to 7 s with no snap; one lurch of 2 degrees when a hand lets go to reach on.
5. The frogs were not judged on film at a size where their legs show (the film tool's memory; see `together.md`).

## Next, first

The cost: spread `life.step` over both ticks, then time the turtles' kernel by part (feet resolved out of solids, `_feel`, the contacts) with the A/B above (`ab2.py` pattern: fresh processes, alternating). Then the round-3 film again (seed 4, `--ask=turtle_climb`, the left TV).
