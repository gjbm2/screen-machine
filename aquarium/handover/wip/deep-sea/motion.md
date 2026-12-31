# Deep sea, Run 2, stage "motion": the anglerfish moving, grey, through both TVs

**The next stage reads `keeper.md` beside this file first: the tail and the outline are not right yet.**

24 Dec 2026, from 05:20. One builder, offline: no Unreal, no GPU. Nothing is committed.

## What exists

| | |
|---|---|
| `aquarium/tools/deep_sea_motion.py` | the fish as pieces on `aquarium/service/world/swim.py` (imported), its reflexes and urges, the water, the grey drawing, the scout, the films and the judging sheets |
| `aquarium/tools/deep_sea_sketch.py` | the eye written once at its top and handed to `panes.py`; `dress(r, k)` (the rim's painting, as a function); `window()` also returns `z_set`. Its picture is unchanged |
| `<workspace>/assets/deep-sea/motion/` | every clip, its record (`NAME.npz`) and its sheets. Not in the repo |
| `<workspace>/review/deep-sea-2-clip/` | card 2: `clip.mp4`, `compare.jpg`, `card.json`; and `both.mp4`, the same 20 s through both TVs, for the keeper |

## The model (as it is since round 5; rounds 1 to 4 had a stiff body with no beat)

**What kind of thing it is.** A dark ball that hardly moves, pushed slowly along by a limp rear that never stops beating. Both MBARI films show it
at ten frames a second (the finding is under "Picked up at 09:37"). The film's "arrival" between 0:11 and 0:17 is the edit (two dissolves), not the fish.

**The body, in pieces on swim.py** (15 a fish; `Angler`): a ball 29 cm deep and 20 cm wide on a tapering stalk, 42 cm to the stalk's end and 59 with the
tail fan (9.8 kg). Eight stations; the tail fan in two plates, the outer with the trailing edge; back fan, belly fan, two side fins, the rod.
- **The wave** (`line`): an angle that grows from nothing just behind the ball's middle to its full size at the stalk's end and half as much again at the fan's soft
  tips, running out along the rear; a full wave lies along it, which gives the film's S. `effort` 0..1 sets how wide (31 to 40 degrees at the stalk; 12 at rest)
  and how quick (0.48 to 0.70 beats a second: slower than the 9 cm fish, as a fish five times as long is). A curve added to it steers.
- Rays that stand off the body (back and belly fan) come after their roots, so the fans curl; the pieces and the grey fish use the same sums.
- The side fins flutter always and row when a push is wanted; they stand on short wrists.

**What moves it:** the tail's thrust, the side fins, its lift (12 mN lighter than the water: it rises slowly when it rests; GUESS), a trim that brings it slowly
head down, and one slow current (1.1 cm/s, wide eddies of 0.5) that carries the specks too. Nothing sets a position or a speed.

**Reflexes** (`Reflex`): scull at an effort; turn about the vertical by whichever fins can do it as it now hangs; tilt with the side fins; keep its back from
rolling under; resting, row gently against rising or sinking. **Urges** (`Habits`, own clocks): scull 25 to 120 s, rest 6 to 16 s (a limp ripple still runs); turn every 10 s or so;
a new tilt every 25 s, mostly head down; keep within a third of a metre or so of its own depth; flick the lure every 8 s; open or close each fan
every 5 s. Reactions: glass close ahead (ease, back, turn away); a solid thing or another fish close to its skin (swing away, scull off).
No urge knows a TV or a viewer. The sphere's gear, the glass and other fish are springy walls.

**What the body does when asked** (`check`, still water, no urges):

| Asked | Result |
|---|---|
| Rest, 60 degrees head down | stays within 4 degrees, drifts up 0.5 cm/s, turns by itself about 1 degree a second |
| Half effort, head down | 7.7 cm/s: 0.13 of its length a second (the film's fish: about 0.12). The head sways 1 degree each way |
| Full effort | 10.7 cm/s (the urges ask for 0.4 to 0.9) |
| Nearly level, 0.7 | 9 cm/s, sinking 5 of them: it settles at 30 degrees head down |
| Head down, turn at 12 degrees a second | 4 to 6 degrees a second (the urges ask for 10 to 24; in the current and among others it made 13) |
| Chatter | the fins under 6 % of steps; the body's turning 8 % alone, 12 % in the world |

## How to run it

```
G=aquarium/tools/builder_cpu.sh; M="python -W ignore -m aquarium.tools.deep_sea_motion"
$G $M check                                   # what the body does when asked, then the chatter measure (1 minute)
$G $M scout 1,2,3,4,5,6,7,8 45                # which 20 s to film, from worlds stepped without drawing (10 s a world)
$G env SCENE_FILM_SS=1 $M judge SEED START NAME    # the record and its sheets (NAME_twelve, NAME_turn, NAME_far)
$G env SCENE_FILM_SS=1 $M beat NAME [SECOND]       # NAME_beat.jpg: the film's beat above ours, 8 frames a second. The sheet that matters
$G env SCENE_FILM_SS=1 $M closer NAME .6 640 15 10 # a cheap closer clip of the near fish: share of the window's width, pixels, frames a second, seconds
$G $M film SEED START 20 960                       # the 20 s clip, both TVs side by side, 1920 x 540 at 30
```
Put several into one script and give the gate that: a slot can take an hour and a half to come. A record (`NAME.npz`) made before a change of the shape is drawn with the new shape.

## The rounds of looking

Each round: the film's twelve frames above ours at the same spacing in time (ours framed as the film is, a part of the window round the near
fish, and then both TVs whole); the film's turn at five frames a second (0:22 to 0:26.8) beside the 5 s in which our near fish turns most; and
the far fish closer. The sheets are kept in `<workspace>/assets/deep-sea/motion/`: `rN_twelve.jpg`, `rN_turn.jpg`, `rN_far.jpg`.

**Before any picture** (the numbers of `check`). Asked to turn at 12 degrees a second a level fish made 4 and rolled over steadily; a fish
left alone tipped head down. Both films' fish hang head down, where a turn about the vertical is a roll about the fish's own length, which the
first reflex could not drive at all. Changed the model, not the gains: the turn is wanted about the world's vertical and shared between the
tail and the side fins by how the fish hangs; the side fins keep its back up; the sink reflex no longer fights the fish's own dive.

**Round 1** (`r1`, world 5 from 35 s; near fish 1.1 m, far 2.7 m). The three worst differences:
1. The fins were the wrong kind of shape: short stiff combs and a closed stub of a tail. The film's are long soft sails whose rays trail.
2. The side fins beat about once a second and flipped between broad and edge-on: a rhythm. The film has no beat.
3. The lure sat on a long straight stick ahead of the snout and the mouth did not read. In the film the dot rides just above the brow of a
   big gape. (And the near fish of that stretch hung in front of the float and turned only 17 degrees in 5 s; the far one turned well.)

Changed: fans half as long again with soft rays in two parts, whose outer part trails the fan's own motion; side fins at a quarter to half a
beat a second, half feathered, less restless; a turn is left to coast (it brakes only above 7 degrees a second); a short upright rod; the
skin drawn in along the mouth; the scout marks down a near fish low in the window, in front of the gear.

**Round 2** (`r2`, world 11 from 28 s; near fish 0.9 m, others at 1.7 and 4.3 m). The three worst differences:
1. Tone: ours was a pale plaster fish, brighter than the water wherever the key lamp reached. The film's body is dark, a little brighter
   than the water; the dreamer's is darker than it.
2. Fins: flat paper fans with deep zigzag edges, and the side fin still flipped to a thin line every 2 s.
3. The stretch: the near fish hung in the top corner of the left TV, half behind the rim, its lure hidden for 3 s.

Right by then: the whole body turns smoothly, 32 degrees in 5 s (the film: about 40); the back fan opens over a few seconds and stays, as the
film's does; the fish at 4.3 m is a pale smudge with one white dot, and it sculls off and shrinks.

Changed: a dark skin (a twentieth of the light back, fans a little more); finer rays and shallow scallops; the side fins feather 42 degrees,
not 62; a lure of 2.2 cm; the scout wants its near fish's middle within the inner 70% of the window.

**Round 3** (`r3`, world 8 from 15 s; near fish 0.9 m in the right TV; this one was also filmed whole: `r3.mp4`). The three worst differences:
1. Where it hung: against the mast's cable, which crossed its body as a dark bar for all 20 s, and the far fish (3.9 m) was straight behind
   it and never seen. Nothing in the model knew the gear was there: a fish could hang in a cable, or pass through it.
2. The fins were opaque card paddles. The film's are skins between rays: the water shows through them and they have no hard outline.
3. It showed its back: the lure went out of sight at 4 s and did not come back, and the mouth never showed. (The film's camera keeps the
   face; ours cannot, but the stretch can be one where a face is toward the room.)

Right by then: tone (a dark body, a little brighter than the water where the key reaches, the lure the brightest thing in the picture); the
turn (29 degrees in its fastest 5 s, the whole body round its own hang, no beat to be seen); the side fins no longer flip.

Changed (the model, not its numbers): the sphere's gear is solid and felt. Every piece that reaches a tube, the float or the tray is pushed
straight out of it by the same springy wall as the glass; and the fish feels a solid thing within 30 cm of its skin (`berth`), swings its
snout away from it and sculls off, and does not scull toward it. The fans are drawn as skins: 62% their own, the rest whatever is behind
them. The scout wants a far fish that is not behind the near one, marks up a face toward the room and marks down gear crossing the near fish.

Seen in `r3.mp4` itself, after the sheets: two fish in the left TV hung in one place, one through the other. Added before round 4: a fish
feels another fish as it feels the gear (same `berth`), and two that touch press each other apart.

**Round 4** (`r4`, world 22 from 38 s; near fish 1.35 m in the left TV, another at 1.7 m, a far one at 4.2 m; the right TV holds only water
and gear for these 20 s). The three worst differences:
1. The lure hung in open water, 5 cm off the brow: the rod was as dark as the skin and too thin to see from most sides. In the film the
   pale stalk shows and the dot sits on it.
2. The near fish turned slowly in this stretch: 17 degrees in its fastest 5 s, about 70 in the 20 s (the film: about 40 in 5 s). The fish at
   1.7 m turned faster. The kind is right (the whole bag comes round its own hang); the rate is at the low end of the urge.
3. The fans are a small stiff crest at the top of the bag, and the body is a smooth egg with a cleft: no jaw line, no teeth. The film's
   fans are longer with fine rays; its jaw and teeth are most of what the eye goes to.

Right by then, and for the first time like the film at a glance: a dark bag hanging head down with the lure the brightest thing in the
picture; its face toward the room for the whole clip, coming round from side-on to face-on; fans the water shows through; and the far fish
(4.2 m) a smudge barely darker than the water, whose lure comes into sight as a white dot at 8 s as it turns: the film's "the lure shows
first".

Changed: the rod is drawn pale (as the film's stalk is), nothing else. The same 20 s were filmed again as `r5`.


## Picked up at 09:17 (the run before was cut off at 07:44, in the middle of round 5)

What was found: the model, the tool and four rounds' sheets, all as written above; `r5` had never been filmed; there was no card. The second
builder looked at round 4's three sheets and at frames of `r3.mp4`, and at both films again (a strip of each), and carried on from round 4's list.

**Changed before round 5** (the model and the shape; no gain was tuned):
- **The eye is written once**, at the top of `deep_sea_sketch.py` (`EYE_BACK = 2.50`, `EYE_DROP = 0.065`), and the sketch's `panes()` now calls
  `aquarium/service/panes.py` with them. Before, it read the room's record and called `views.windows` itself. The windows are the same to four
  decimals (checked: left TV glass x -2.815 to -1.165, eye x -1.085; right TV glass x 1.165 to 2.815, eye x 0.905).
- **Chatter** (the plan, "A reflex must not chatter"): the tool has the measure now (`chatter`, also at the end of `check`). Read before it
  was run: each side fin's restlessness was fresh noise added every step, which a fin cannot follow and which reverses on half of all steps.
  It is now noise evened out twice (0.45 s each) before a fin follows it. The two hard edges in the reflexes (the slow turn it leaves alone,
  the sinking it leaves alone) are soft bands now: nothing switches on at full strength.
- **The mouth and teeth.** A wider gape, drawn further in, and twenty thin pale teeth standing on both lips, the middle ones longest (2.9
  and 3.5 cm). In both films the jaw is what the eye goes to and what says which way the fish faces.
- **Fans whose rays trail the water.** Each fan's soft rays lean over with the water that passes them (9 radians for each m/s across the
  fan, evened out over 0.6 s): in a turn the back and belly fans trail, in a slide the tail does. Drawn only; the plates' push is unchanged.
- **A steeper hang:** the weight sits a little further toward the snout, so it hangs about 70 degrees head down (it was 63; the film's fish
  hangs steeper still while it faces the camera).
- **Specks that show:** 3,600 fine grains and 36 flakes a window (1,500 and 16), the fine ones brighter. In `r3.mp4` they could hardly be seen;
  in both films they are the brightest things after the lure, and they are what shows the current.
- **The scout** also marks up a stretch in which the near fish comes round in some 5 s as the film's does.

## Picked up at 09:37 (third builder): the kind of motion was wrong

The run at 09:17 was stopped before round 5 was filmed. Before filming it I cut both films at 8 to 10 frames a second, larger than any strip before,
and they contradict this note and the view's note, which both say "nothing keeps time, there is no beat". **Both fish beat their tails the whole
time.** A slow limp wave starts behind the ball of the body and runs out along the stalk, the back fan and the tail fan, which snake in an S; the
ball itself hardly moves. One beat takes 1.1 s in the seadevil (9 cm: 0:16.8 to 0:26.8, nine beats without a stop) and about 0.7 s in the dreamer.
The stalk swings about 40 degrees each way in the seadevil and 20 in the dreamer, the fan's soft tips half as much again. The rear (stalk and
fan) is nearly half of the whole length. The side fins flutter at about the same pace. The beat drives it slowly: the specks pass the seadevil at
about a tenth of its length a second. Rounds 1 to 4 filmed a stiff egg with a stub: that is why it looked like plaster whatever was tuned.

**Changed before round 5** (the model, not its numbers): the rear carries a travelling wave instead of a stiff swing; the fish is a little lighter than the
water; tilt and depth are urges; the scout takes a fish that comes in or leaves. The grey shape: lumps, two brow ridges, small bony cones, brown
skin, fans of five-point rays that curl. New sheet: `NAME_beat.jpg`, the film's beat at eight frames a second above ours.

**Round 5** (`r5`, world 12 from 12 s; near fish 0.8 m in the right TV, others at 2.7 and 3.3 m). The three worst differences:
1. Close to the glass the tail stopped: the reaction to a wall was to stop sculling. So the near fish hung with its tail out like a paper fan, for the
   very seconds one looks at. Neither film's fish ever stops.
2. A hard shadow lay on its face like a mask, and the body was too wide (as wide as it is deep; the film's is a good third narrower).
3. The rod stuck straight out from the forehead. The film's lies back up the brow, the lure just above it.

Right by then: at a glance it is an anglerfish, with the jaw, the teeth and the lure where the film has them; it turned from side-on through face-on to the
other side in 20 s; it slid down past the glass; the far ones are smudges, one with its dot.

Changed: near a wall it eases (0.25) and back-paddles, and at rest a slow limp ripple still runs; the wave wider (24 to 36 degrees at the stalk);
soft light that goes round the body; the body a seventh narrower; the rod laid back up the brow.

**Round 6** (`r6a` world 12 from 25 s, `r6b` world 3 from 13 s, `r6c` world 11 from 25 s). The three worst differences:
1. The wave was far too faint wherever the fish was near glass or gear (it eased to a ripple of 7 degrees at the stalk). The film's rear snakes hard all the time.
2. The bend began too late, at the end of the ball: ours is a ball with a flag on it, the film's fish tapers into its tail and bends from behind the head.
3. The stretches: the hero low in the window, in front of the float and the tray, or with another fish right behind it.

Right by then: the light goes round the body, the lure sits on the brow, the outline and the side-on pose (`r6c`) stand up beside the film's 0:23 to 0:26.

Changed: the wave starts 4 cm further forward, is shorter (0.40 m) and stronger (31 to 40 degrees at the stalk, 12 at rest), the fan's edge pulls less, the body
drags more (its mouth is open), so that the speed stays the film's; the scout wants the tail at work, clear water and no fish behind.

**Two looks more than the brief's six, and why.** `r7` (worlds 18, 12, 4) had the wave right, and its best stretch (18, from 19 s: a fish coming from 1.7 to 0.9 m,
its face to the room) was picked and its film begun. The sheets stopped it: the fish came head on, only 23 to 38 degrees head down, so its body hid its tail and one saw an egg
sliding forward. That was a fault of the model as well as of the stretch: both films' fish hang far steeper. Changed: the tilt it chooses is 45 to 86 degrees head down (it was 5
to 75); the mouth a little wider; the scout marks up a stretch in which the tail is seen from the brow or the belly.

**The stretch that was filmed** (`r8d`, world 11 from 12 s). Right TV, 1.1 to 1.2 m behind the glass: a dark shape hangs head down in front of the glow, rests with a slow ripple, begins to
scull at about 5 s, turns side-on (65 degrees in its fastest 5 s; the film's turns about 40) and sinks past, larger; another sculls down beyond it at 2.2 m, a third sinks out of the left TV at 1.6 to 2 m.
`r8d_turn.jpg` beside the film's 0:22 to 0:26.8 and `r8d_beat.jpg` beside its 0:16.8 on are the two sheets that say most. The S of the tail, the back fan swept through each beat, the steady ball
and the side fins' flutter are all there.

## The films kept

| File (in `<workspace>/assets/deep-sea/motion/`) | |
|---|---|
| `r8d.mp4` | the 20 s through both real TVs at life size, 1920 x 540, 30 a second |
| `r8d_closer.mp4` | the same 20 s, the part of the right TV that holds the near fish's whole outline, standing still, **without the sphere's gear**: the mast's cable crosses the fish as a dark bar and the clip is about how it moves. This is the card's. (The first one made was framed round the fish's middle and cut its tail off for eleven seconds; `closer` now frames the outline, and treats the width it is given as the least) |

## Still wrong

1. **The tail swings less than the film's, and slower.** The film's rear snakes through more than its own width, once in 1.1 s; ours once in 1.3 to 1.6 s, and our fan stays a flat fan where the film's
   folds and twists. A fish five times as long should be slower; the folding is missing.
2. **The proportions.** Ours is a football-fish, a ball with a flag. The film's black seadevil tapers from its head into its tail, which is half of it. The mesh stage should decide by photographs of
   *Himantolophus*; the wave does not care.
3. **The mouth reads as a slit with teeth** from most sides; the film's gapes. The jaw needs its own shape, and to move a little.
4. **Hanging in front of a cable or a rail.** They are felt and solid, but nothing stops one being between the eye and the fish. The layout should thin the cable or take it away.
5. **It cannot climb.** Asked for 25 degrees nose up it gets to 20 down: the side fins are too weak for the weight of the tail end. It comes back up only by resting (0.5 cm/s), and it sinks at 5 to 7
   while it sculls. Over a minute that is nothing; over an hour the stock ends up below the windows. **The world stage must settle this first** (a little more lift, longer rests, or
   sculling slower than it rises).
6. **Level, asked to turn, it rolls over by 50 degrees** and turns at a quarter of what was asked. It is seldom level now, so it hardly shows.
7. Chatter: under 6 % for every fin; the body's own turning 8 % alone and 12 % in the world (the plan's line is 10 to 20). The side fins' feathering is the likely cause; not looked into.
8. Cost: 5.6 ms a step for one fish, 7 to 9 for four, nearly all of it this file's small numpy calls. The world stage should write `Angler.shape` and `Habits` as one compiled loop.

9. **Side-on it looks stiff.** Seen in the finished clip, from about 14 s: the fish is side-on, its tail beats toward and away from the eye, so little of the beat shows, and for six
   seconds it seems to slide forward and down with only the fans opening and shutting. The film's fish side-on still shows the tail curling and its fan twisting. The folding fan (item 1) and a slower
   sink (item 5) are the cure.
10. **Near and far are two fish.** The hero stays 1.1 to 1.2 m behind the glass throughout; the far stretch the brief asks for is shown by the others, at 1.6 to 2.2 m.

## What the next stage should do first

1. Item 5, then item 8, then the count of what each TV sees over an hour.
2. Do not trust strips slower than eight frames a second for this animal: that is how the beat was missed for a night.
3. The material's numbers for each fish are now: the wave's size, its beat (0..1), the curve that steers, three fan openings, two side fins (sweep, feather, plane, opening each), the rod. Fourteen, no
   bones: `line` and `bend` are ten lines of shader.
