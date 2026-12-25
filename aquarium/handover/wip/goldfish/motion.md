# Goldfish, Run 2, stage "motion": one ryukin that browses, turns and stops
> KEEPER, 24 Dec 20:10: read keeper.md (new remarks on goldfish-2-clip) before going on.

**Finished** 24 Dec, evening, after five rounds. The card: `<workspace>/review/goldfish-2-clip/`. The world does not import this model: it has the same stroke in
`aquarium/service/world/goldfish_body.py` on the shared rowing part (fins.py). How to run (from the repo root, `PYTHONPATH=.`, all through `aquarium/tools/builder_cpu.sh`):
`python -m aquarium.tools.goldfish_motion prims | count [seconds] | chatter | round DIR | piece OUT best 20 .62 960 30 FISH` (the head of the file lists them; `count` makes the track the others draw).

24 Dec 2026. The first builder left `aquarium/tools/goldfish_motion.py` and two rounds of pictures
(`<workspace>/assets/goldfish/motion/rounds/r1`, `r2`) and no note; the second wrote this note's first list; the third (from 09:38) goes on from there.

## What round 2 left wrong (read off its sheets)

1. The tail is two thin blades like a dart's flights. The film's is a tall fan, as high as the body, upper lobes up beside the top fin.
2. It never settles side-on: over 20 seconds the fish shows its back or face and rolls 20 to 30 degrees. The film's fish hangs upright.
3. The body is a tapered pebble; the film's is a ball with a hump and a separate wedge of a head.
4. The tank was drawn as a tank inside a wall (the owner's correction).

## Changed for round 3

- **The tank and the eye:** the pane is the front glass (z = 0), the eye is `EYE` at the top of `goldfish_sketch.py`: 1.5 m in front of each TV.
- **The outline** is measured from the film at 5:04, along the line from snout to tail root: a small wedge of a head, a ball behind and below it, the
  tail on the ball's upper back corner. The two fans hang like a tent: top edges together, lower edges spread.
- **Balance:** it is buoyant above its weight by .012 of a body length, so it hangs upright and rocks back after a flick. The nose-down hang is
  gas moved between the two chambers of its swim bladder, as a goldfish does; before, the fins thrashed to hold it.
- **Turning:** the tail turns it only for a real turn (over .5 rad off); small corrections are the side fins'. It feels its rates 0.1 s late.
- **Habits:** it keeps one heading through a browse, as the film's fish does for ten seconds, and now and then tips steeply to the grains.

## Rounds of looking

All sheets: `<workspace>/assets/goldfish/motion/rounds/`. `compare.jpg` is the film's twelve frames above ours at the same spacing.

**Round 3** (`r3`). A different animal from round 2: upright, round, settled on its patch. Measured over 240 s: browsing 59 and 64 % (film 65), nose down 25 and 31 degrees
(film 20 to 35), a browse 5 to 11 s with .8 of a body length of drift, 80 degrees of turn on the spot in 0.6 s from rest, roll within 7 degrees. Changes of direction, share of steps: controls 10.6 % at most;
the body's own turning rates 17.7 % at most, which is inside the 10 to 20 % band the plan calls doubtful. Worst differences:
1. The tail shut to a thin dart on the way back of a turning swing (`open_shut` .20). The film's stays a tall fan throughout.
2. A dent in the rear of the body where the stalk bent: a drawing fault (the rings were tilted, not turned).
3. A beak for a head, no mouth to see face-on; the top fin a needle from behind.

Changed for round 4: the fan never closes under .60 and the turning swing was chosen again from sixteen by trying them; the stalk turns about the body's upright; a blunter, fuller
head with a dark round mouth; the top fin leans over limply as the back moves through the water and ripples; the fans' edges ripple with the beat (these two are drawn only,
they push on nothing); a little less righting, so that it rocks more, as the film's fish does going away.

**Round 4** (`r4`). The browse now lies beside the film's (ours 241 to 243 s, theirs 5:03 to 5:05) with little to choose; the face with its working mouth reads at once. Worst:
1. Turning on the spot had slowed to 1.5 s for a quarter (film .5 to .9): the wrong kind of stroke. An open fan coming straight back brakes the turn it began.
2. The eyes had sunk into the wider head.
3. The side, belly and under-tail fins too small.

Changed for round 5: the tail stays bent to the turn's side while the body comes round, and only then comes back, which stops the turn (as in the film, where the fan swings wide
first and the body follows); chosen from 24 tries. Bigger fins, the eyes out.

**Round 5** (`r5`). Before it the outline was measured again, on a body-length grid laid over the film's side view at 5:08: small wedge head, the hump rising abruptly behind it at .3 of the
length, belly bag, eye lower. Seen beside the film: it is a ryukin at a glance; the turn (195.9 to 197.0 s) goes as at 5:01.6: tail wide to the side, body round, tail back, nose down; the
hold for seconds on one patch and the round working mouth match. Measured over 300 s: browsing 68 and 61 % (film 65), a browse 3 to 16 s (film 5 to 11), drift .7 of a length, nose down 27 degrees,
quarter turns on the spot .87 to 1.5 s, middle .97 (film .5 to .9), 31 turns of 80 degrees inside .9 s, waddles at 1.2 to 1.3 lengths a second. No control changes direction in more than 11 % of steps; the body's own turning rates in 16.6 %.
Still to be seen, best first:
1. A turn on the spot is a tenth of a second or two slower than the film's quickest.
2. When it leaves it often goes half a length and turns again; the film's goes straight off for one and a half.
3. The fins are stiff plates that ripple; the film's are cloth, their edges fold (the engine's shader has the ripple only).
The rounds stopped here: what is left is the skin's and the numbers' of the world.

## 25 Dec, 03:36: the card now has the real fish (the keeper's 20:10 remarks)

`<workspace>/review/goldfish-2-clip/clip.mp4` is now 15 s of the painted fish in the real left tank, a piece of the picture 55 cm across, drawn by
`goldfish_film real` from the world's own take (`w4.npz`, seed 4, 20 to 35 s; five 3 s pieces joined by `aquarium/tools/goldfish_card.py`, which reads its pieces and the film's frames from the scratch folder), with the cloth fins
(shapes.md). The grey clip it replaces is kept as `<workspace>/assets/goldfish/motion/rounds/card1_grey_clip.mp4` (and `card1_grey_compare.jpg`).
`compare.jpg`: the film from 5:00.6 above, ours at the same spacing below. The question is the same.
The keeper's three points: 1. the fans and the top fin are cloth now (`goldfish_body._cloth`): in the card they trail behind a turn, open as it goes and close
as it settles (looked at ten a second, 5 to 7.4 s of the clip). 2. In the world a fish going somewhere goes 85 cm in one go (world.md, round 1). 3. One fish is
in the upper half 60 % of the time on each TV (world.md, the hour).
Seen beside the film, still: the fins smaller than the film's; the calico's patches hard-edged; face three-quarter on, the snout a white wedge; the fish far back
near the top washed pale by the plain drawing's haze. The hero of this stretch is the calico, not the film's crimson fish (the crimson one is beside it).
