# Penguins, Run 2, stage "motion": one bird that swims by its own wings

24 Dec 2026. Three builders, one after the other: the first (05:20 to 07:26) was cut off by a usage limit after its third round, the second (09:15) and
the third (from 09:37) worked under the owner's two corrections. Not committed (the keeper does that).

## What is here

- `aquarium/tools/penguins_motion.py`: the whole model in one file, on `swim.py` (imported). Nothing sets where a bird is or how fast it goes.
  - `Birds`: the adapter. A bird is 22 pieces: 12 along the body, 4 strips a wing, a foot each.
  - `Reflex`: what it does with that body to get a turn, a speed, a climb, or to stay afloat.
  - `Mind`: a few urges with their own clocks (go under, come up, turn back, look under, shift a wing) and what it does about a wall or another bird.
  - `Pond`: all the birds on one `Pieces` and one `Swim`, with the pool's floor, near wall and surface as forces.
  - `Windows` draws them through both portholes (the dome's bend and the doubles in the surface included); `Camera`, `close` draw one bird from beside it.
- `aquarium/tools/penguins_sketch.py`: the pool and the porthole. **The eye is written once, at its top:** 1.5 m in front of each TV, `strength=0.0`, through
  `panes.py`. Its rocks were placed again for it: each window has its own stack, off its middle.

```
aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion chatter                      # 15 s of processor; fails over 10 %
aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion strip turn OUT.jpg 8 3.75    # dive | pass | turn | hull, as the film's strips
aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion judge OUT.jpg FILM-SHEET.jpg # the film's twelve moments, ours below
aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion run 120 LOG.npz 12 11        # 12 birds, seed 11; what each TV saw
aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion telling LOG.npz              # where one bird does the most
aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion close LOG.npz BIRD START OUT.mp4 20 1280 1.7
aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion clip LOG.npz START OUT.mp4 20 960
```
`SCENE_FILM_SS=1` in front for anything to judge by.

## What the body does, and what was learnt

- **The dive.** The neck bends first, the legs swing down with their webs spread (that lifts the rear), the lungs empty in half a second, the wings rise to
  the top and beat. About 22 degrees nose down after 0.8 s in the shallow dive of the test, 45 and more in the pool's deeper ones. What had kept it flat was the shoulder drawn too low on the flank: every stroke's push then
  passed under the bird's middle and raised its nose. The film shows the shoulder just above the middle of the flank.
- **The turn.** The whole body goes into one C; the outer wing starts straight on a downstroke; the inner wing is thrown out as a brake and **let go as soon as
  the turn outruns its way through the water** (held longer, that wing is swept backward and stops the turn: this halved the time). 155 degrees in one second, all the
  way round in 1.2; the film's bird takes 0.9 s. Only a bird that means to turn round curls; a correction is a lean of the head and one wing's harder beat.
- **Afloat.** Full lungs lie along the back and hold it upright. Each wing by itself hangs as a keel or is laid back along the water line. The feet paddle in turn.
- **The shape** is drawn from the film's side-on frames: bill, round crown, nape, shoulders, blade with a round tip, webbed feet, tail wedge, and the plain dark and
  pale pattern, without which nobody can see it roll.
- **The urges matter as much as the reflexes.** With walls seen only 1.3 m ahead the birds curled 57 % of their time under water and went 0.44 m/s. Looking 2.4 m
  ahead and bending away gently: 23 %, and 0.81 m/s (a real one: 0.8 to 2.1).

## Rounds of looking (sheets in `<workspace>/assets/penguins/motion/`)

| Round | The worst differences seen | Changed |
|---|---|---|
| 1 to 3 (first builder; sheets, no words. These are the third builder's) | The dive far too flat (10 to 15 degrees; the film 25 to 40). The turn twice too slow, the head folded back on a stiff body like an owl's. A seal, not a penguin: no neck, no head, square paddles | Shoulder raised, legs kick, neck bends further, curl spread over the trunk, rounder cross-flow drag; a new grey bird; the eye moved |
| 4 | The turn: 94 degrees in a second, and toward the camera. Legs like pipes with a gap at the ankle. The floor's light net metres wide, so size and speed could not be read | Inner wing let go, outer wing starts down, beat quickens in a turn; feet and net redrawn |
| 5 (a bird followed for 20 s in the pool's own run) | It turned hard every 2.5 s and never simply swam across. It rolled over: past 60 degrees 11 % of the time | The urges reworked, lungs hold it upright afloat: past 60 degrees 2 to 5 % afloat, 3 to 5 % under water |
| 6 | Out of a turn its legs hang straight down; the film's trail | The kick only while it leaves the surface |

After round 6 one more fault, found by the check and not by eye: the heading reflex was too eager on a straight course (chatter 10.2 %). It now corrects hard only
while turning round: **6.9 % at worst** (limit 10 %).

## Beside the film, and what is still wrong

The dive, the float, the glide up with the wings back and the turn are the film's, pose for pose, for about as long. What a viewer would still see:

1. **No air.** The film's dive drags a plume of bubbles under and the back is silver for seconds; surfacing breaks the water. Ours enters and leaves like glass.
   Nothing here does splashes or bubbles yet: it is the biggest thing missing.
2. **It beats too much and glides too little.** Our birds beat 80 % of their time under water. The film's glide for a second or more at a time.
3. **The turn is a little slow** (all the way round in 1.2 s, the film's 0.9 s) and the trunk a little stiffer.
4. The test's shallow dive goes 22 degrees nose down where the film's goes 25 to 40; its rear leaves the surface where the film's stays at it.
5. A bird that dives while turning rolls well over: past 60 degrees 3 to 5 % of its time under water.
6. Birds sometimes swim through each other: two middles are within 35 cm of each other about 1 % of the time. They give way only by turning; nothing pushes them apart.
7. The shape is a grey stand-in: a stiff flat web, no toes or claws, the wing's root plain.

Numbers marked GUESS in the file are that: how light the bird is (9 N afloat, 3.5 N with its lungs empty), what holds it upright, the body's friction and cross-flow drag.

## What each TV saw (120 s, 12 birds in the water, seed 11; the birds dive more often than real ones, on purpose for this stage)

Some bird in the glass all the time on both TVs; one within 1.5 m of the dome 7 % (left) and 4 % (right) of the time; one 1.5 to 4 m off about 90 %.

Seen in `both-tvs.mp4`: through the dome at life size most birds are small (a hand long) and keep to the upper half of the glass; the lower half is often empty floor. A bird that fills
a third of the glass comes past a few times a minute. If that is too little in the engine: a flatter dome (`--bulge`), deeper swimming (`Mind.deep`), or more birds. The grey drawing does not
hide a bird behind a rock (it is painted over the stack), and a faint arch of the rim's stain shows above the ring: both are the sketch's, not the model's.

## The card

`<workspace>/review/penguins-2-clip/`: `clip.mp4` (20 s, one bird of the pool's own run followed from 1.7 m beside it: `close LOG 5 11 ... 20 960 1.7`), `compare.jpg` (the film above
ours), and for the keeper only `both-tvs.mp4` (20 s through both portholes at life size: a near bird on the left TV, others further off on both; drawn at single size). At life size a bird 1 m out
is 30 cm on the TV, too small on a page to judge, so the card shows the closer view.

## First for the next stage

1. Bubbles and splashes: events in the water at the bird's place and speed (they stay where they were shed and rise), and one number a bird for its silver coat.
2. More gliding: let the beat stop sooner and start later (`Reflex.act`, the `1.03` and `.82`), then look at the pass beside the film again.
3. The scene's file (`aquarium/scene/penguins.json`): move the eye's three numbers there from the sketch tool, and `Mind`'s clocks (`UNDER`, `BOUT`, `BACK`, `LOOK`, `SHIFT`) at a real
   pool's rates (28 birds, a quarter of them in the water).
4. Keep bodies out of each other: a push between birds that touch, through `Swim.step(push=)`, as the floor's.
5. Cost: 12 birds take about 6 ms of processor a step of 1/120 s. Too much for the live world (16.7 ms for two steps): `Birds.shape`, `Reflex` and `Mind.clear` are plain
   numpy and Python and need compiling, or the far birds a longer step.
