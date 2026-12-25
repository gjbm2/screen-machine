# Terrarium, stage "world" (Run 2, 24 Dec 2026)

**From the keeper, 24 Dec, 15:33: read `keeper.md` beside this file before you go on.** In short: the tip over the log takes about 4 s, not 1.5; it ends lying with its shell on the log; the head looks about; the swimmer turns back in the shallows.

In work since 14:10. No earlier builder had begun this stage.

## What was built

| File | What it is |
|---|---|
| `aquarium/scene/terrarium.json` | The scene: eye, waterline, both sets, five kinds with their urges, the splash. Each number's source is in the `_src` or `why` beside it. The one place for all of it |
| `aquarium/service/world/terrarium.py` | `World`, `Cast`, `EVENTS`, on the platform's `base.py`. Its header says what every record field means |
| `aquarium/service/world/terrarium_set.py` | The two sets as solid things, from the scene file. World, sketch and films all read it |
| `aquarium/service/world/terrarium_turtle.py` | The turtles: the motion stage's body, one `Pieces` and one `Swim` for all six, and their urges |
| `aquarium/service/world/terrarium_small.py` | The boa (coil and a moving front 30 cm) and the frogs |
| `aquarium/service/tests/test_terrarium.py` | Ten minutes without going through anything, chatter, cost, the record, and the checks every scene has |
| `aquarium/tools/terrarium_encounters.py` | What each TV sees in an hour, in pieces |
| `aquarium/tools/terrarium_film.py` | Grey films of the whole world, drawn from what is sent to the engine |

`terrarium_sketch.py` and `terrarium_motion.py` now read the scene file and the turtle module: no number is written twice. Moving the set changed no solid by more than 0.05 mm.


## How to run it

```
G=aquarium/tools/builder_cpu.sh
$G python -m pytest -q aquarium/service/tests/test_terrarium.py
$G python -m aquarium.tools.terrarium_encounters 20 --seed=1 --keep=/tmp/run1      # three times: an hour; then:
python -m aquarium.tools.terrarium_encounters table /tmp/run1
$G env SCENE_FILM_SS=1 python -m aquarium.tools.terrarium_film take T.npz 60 --seed=2 --after=10 --ask=turtle_climb
$G env SCENE_FILM_SS=1 python -m aquarium.tools.terrarium_film stills T.npz S.jpg 0,5,10,15 --width=560
$G env SCENE_FILM_SS=1 python -m aquarium.tools.terrarium_film compare T.npz C.jpg t1,...,t12 --only=0       # under the film's twelve frames
```

## Rounds of looking (sheets in `<workspace>/assets/terrarium/world/`)

**Round 1** (`r1.jpg` beside the film, `r1-wide.jpg` both TVs over 80 s; and 14 minutes of traces). Worst:
1. Turtles get wedged and stay: on edge between the glass and the log (a 27 cm shell in a 24 cm slot), or nose down on the right TV's end wall for 45 s with a leg in the air. In the film nothing ever stays stuck.
2. The climb: 80 s of pushing at the log's flank and no tip over the edge. Leaving the log it turned uphill and climbed the broken limb.
3. The frogs hop to and fro away from a turtle that lies still, ten hops a minute.

Changed: the log, its butt, prongs and limb stand 7 cm further back; the ways in lie where there is open water; a turtle making for the water takes the low hold and goes down past what stops it, not over it; one that gets nowhere for some seconds, or lies on its edge, lets go of everything, kicks, and tries another way; a point of the shell in a corner is pushed by both things it is in (before, only by the deeper one: a corner let it in up to 6 cm); a frog gets used to a turtle for a while.

**Between rounds 1 and 2** (measured on traces of five minutes, not on pictures; second builder, 24 Dec evening). What was wrong and what was changed:

- *Shallow slot.* Turtles that "lay stuck for 200 s" beside the log were on their backs or on edge between glass and log. Now: on its back out of the water it thrusts with its neck, in bursts, to the side that is already up (`RIGHTS`, what side-necked turtles do); on edge
  and stuck its legs shove the rim off what it leans on (`KICK`); lying on edge for 5 s it goes and lies somewhere else. Both pushes fade as soon as the shell moves: without that they threw turtles about in the water at 1.5 m/s.
- *Over backwards.* At 60 degrees on the log a hand let go and the turtle fell off on its back, once in three turtle-minutes. Hands now bear .30 of its weight straight off wood (was .15: a guess either way), and one that is steep lifts a hand only while the other hand and a hind foot hold.
- *Thrown about at 1 to 11 m/s.* Two causes, both removed. (1) The contacts between two turtles were damped and held against the ROOM, not against the other shell, so a turtle lying on a moving one was pumped with energy: `_rides` now takes damping, friction
  anchors and holds relative to the shell underneath. (2) `swim.py` keeps momentum as its state and takes a piece's added mass as fixed; a body that leaves the water keeps the momentum of water that is no longer there and leaps. `_sheds` takes that out before each step.
  Three turtles thrown together at 1 m/s are now all under .13 m/s after 3 s.
- *One start place* overlapped the edge rock (right tank, first lying turtle): moved in the scene file.
- *Off the butt sideways.* On dry ground it now faces where it means to go before it goes.
- *Feet in the ground.* A free foot swept on its edge through sand and wood. Close to anything solid it now turns its broad side to it, and is moved out of everything it is in, up to seven times a step.
- *The boa* thrashed at 1 to 2 m/s: its front was a chain of explicit springs. It is now solved implicitly (a band matrix each substep), its muscles carry its own weight, and it turns by turning. Its coil hangs over the branch in a flat spiral (`drape`), as in the photographs.
- *Lids* and the head's looking about between heaves; the tip over the edge held back by the legs still behind it (`TIPS`, `BRACE`).

**Round 2** (25 Dec, third builder; `w2-wide.jpg`, `w2-log.jpg`, `w2-boa.jpg` in the scratchpad `terrarium-3/`, copied to `<workspace>/assets/terrarium/world/`). 200 s from seed 1 after asking `turtle_climb`; no wedged turtle, nothing thrown about,
both basking turtles on the left log still for all 200 s, as in the film. Measured in the same job: fish into the set at most 1.5 mm in ten minutes (was 4.6), the step 4.07 ms in the middle (fish 2.3 ms of it: fins.py at two substeps; turtles 1.5).
The worst, close to:
1. Lying on the log, both turtles hold their front legs straight out ahead, a leg's length past the nose, and their heads low along the wood: a diver. The film's (3:06 to 3:40) lie with the shell down, front feet out to the sides under the shoulders, the neck raised and the head up.
   Cause: a basking turtle's front legs went on feeling for holds ahead (`_feel` while `lie >= .3`), and holds are sought the way it faces.
2. The boa's coil is a thick flat disc on top of the branch. In the photographs (photos-boa-and-set.jpg 1 to 4, 9) it is a saddle: each loop goes over the branch and hangs well down both sides, loops side by side along it, the head in the middle on top.
   Cause: `drape` wound a round flat spiral, 28 cm across, of which only the outermost few cm reached past the branch's shoulders.
3. The two basking turtles lie nose to tail, the one's head against the other's hind leg. The film's lie side by side or on one another; this one is left as it is (it is where the warm places are).

Changed (the model, not its numbers): once a basking turtle's shell is down on what it lies on (`grounded >= 2`) its front legs feel for no new hold, let go of what they held, and are laid out to the sides, elbows bent, on the wood
(`terrarium_turtle._live`, beside the hind legs' laid pose); a basking head is carried .25 rad higher. The coil is wound as a racetrack (`drape(straight=)`): round at its two ends along the branch, straight runs across it, loops touching all round;
`straight` .10 m is in the scene file with its source. It is now 20 cm along the branch (was 28) and hangs 14 cm below the branch's top (was 10).

**Round 3** (`w3-wide.jpg`, `w3-log.jpg`, `w3-boa.jpg`; seed 1 again, 200 s). The boa now hangs over its branch with its loops down the front and both sides, the head in the middle: photographs 3 and 9. The basking turtles did not change, and a probe
showed why: I had misread round 2. They face up the log; the long straight limbs reaching back are their HIND legs, laid at 158 degrees and 14 below level, a full leg's length: two rods held out level behind. Their front legs were already out to the sides
(the round-2 front-leg change stays: it is what lays the front legs of a turtle that hauls out and then lies). Heads do turn and hold, and lids blink and doze, while they lie (from the record: 130 head turns in 200 s, slow).
The worst, after this round:
1. The hind legs of a basking turtle stick out level behind like two rods; the film's are splayed back and out and lie on the wood, the knee a little bent.
2. The boa's coil is a few loose loops with daylight between them; the photographs' is a packed mass. (Left: 1.55 m of body makes only about two and a half loops.)
3. The step costs 4.2 ms on the busy machine (fish 2.3 of it).

Changed: the hind legs' laid pose 138 degrees from ahead (back and out), 32 below level (onto the wood: a free foot is laid on what it meets), .86 of the leg. The fish step at 60 a second, after an A/B in one process, the two worlds stepped in turn so that both had the same load
(`ab.py` in the scratchpad): 60 a second 3.51 ms a step, chatter .096 (median), fish into the bed 2.7 mm; 120 a second 4.21 ms, .080, 3.7 mm.

**Round 4** (`w4-wide.jpg`, `w4-log.jpg`, `w4-flip.jpg`; seed 2, 200 s; and `terrarium_climbs 5 1,2 --skin`, ten turtle-minutes of climbs). The hind legs of the basking turtles now lie splayed back and out on the wood, as the film's. Numbers from the climbs:
the shell lies down on the wood 8 s after it stops (3 to 6 mm under it: the keeper's point 2 holds); the tip over the edge, 35 to 12 degrees nose-up, takes 1.2 s in the middle in one seed and 4.8 in the other, with some of 0.2 to 0.4 s at 200 degrees a second (film: about 4 s;
the keeper's point 1 is only half met); legs more than half hidden 1.1 to 1.5 % of the time, the worst 0.89 to 0.92 of a leg, while climbing or going in.
The worst:
1. At 137 s a basking turtle, told to go in, turned round on the spot on the log's narrow round top, crept sideways off its front edge, somersaulted and landed on its back on the bank (`w4-flip.jpg`), and lay there for the rest of the tape.
   Probe (`flip.py`, `flip2.py`): turning with all four feet holding, it slid 11 cm towards the log's low side and its right feet lost their holds. On its back, its neck thrust on a fixed clock and was damped by the roll it made; with that changed it rocked 30 to 51 degrees
   every 4 s, but each time its raised edge met the end wall (it lay 13 cm from the corner) and it fell back. In 300 s of each seed: 160 s and 26 s on a back.
2. Some tips over the edge snap in 0.2 to 0.4 s.
3. The two basking turtles on the left log lie tilted 18 to 20 degrees on the round top.

Changed (the model): leaving, on the log, it keeps to the top while it turns, as it already did going up (the shell's roll added to its turn and its side step); on its back, the neck thrusts while the raised side is rising and rests while it falls back, damped only by the shell's travel;
and when its raised edge is against glass or a wall, it rocks the other way for 8 s (`rock`, a new number of the kernel's state).
   Then measured (`backs.py`: 300 s each of seeds 1 and 2, seconds on a back): unchanged at first, because the turtle still chose the way in off the log's side. Its straight way there crosses the log's round flank (slope .65 to .93, 5 to 8 cm above the water);
   the way along the log falls at .16 and is steep only into the water. So a third change: leaving, it does not choose a way in that has a steep way down above the water while another is open (`Mind._drop`). After it: seed 2 none on a back (was 160 s),
   seed 1 one spell of 26 s in the right tank (another cause, not looked into).

## What each TV sees in an hour (25 Dec, after round 4's changes)

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_encounters 20 --seed=1 --keep=RUN      # three times (4.9 min of processor each)
    python -m aquarium.tools.terrarium_encounters table RUN

One hour of seed 1, by day (south = left TV, log and boa; north = right TV, beach, dollars and frogs):

| | left TV | right TV | what a viewer should get (the note, the film) |
|---|---|---|---|
| a turtle hauled out, in view | 84 % | 83 % | most of the time: the film has turtles on the log throughout |
| one lying still with its neck out | 77 % | 81 % | the film's picture: most of the time |
| two hauled out | 42 % | 38 % | often (film: up to six on the log) |
| one climbing | 4 % | 15 % | now and then: three climbs in 5:21 of film with up to six turtles |
| one half out | 4 % | 18 % | now and then ("may hang half out for 20 s or more") |
| one swimming | 21 % | 18 % | |
| climbs seen, an hour | 18 | 21 | |
| hauls out, an hour (six turtles) | 16 | | "about ten an hour for three": 20 |
| an animal in the picture | 100 % | 100 % | |
| one close to the glass | 84 % | 100 % | |
| longest with nothing going anywhere | 0 s | 0 s | |
| boa: head up | 7.5 % of the time, 6 times an hour | | by day it lies coiled; head up now and then |
| boa: hangs its head over the pool | never by day | | at dusk and night only (the note) |

No urge was tuned: every count is where the note and the film put it. Before this hour there was no table for this world (the earlier builders' first pieces ran on a world that wedged turtles), so "before" is the first 20-minute piece of this run:
hauled out in view 73 % / 81 %, neck out 67 % / 79 %, 21 haul-outs an hour; the hour's numbers above are its own average with two more pieces.
What does not look right in it: **125 "kicks free" an hour**, a turtle that gets nowhere for 7 s while it means to go somewhere, lets go and kicks loose.
Counted by urge over ten minutes of seed 1 (`kicks.py`): 13, of them 6 roaming in the water, 3 leaving on land, 2 half out going up, 1 going up in the water, 1 roaming half out. Spread out, not one stuck place. Left as it is; the next stage should look at
whether a kick shows (it is a few strong strokes with the legs let go): if it does, the 7 s without 4 cm of headway that sets it off is too short for a turtle that rests between heaves.

The film tool's `kept.world_at` could not keep this world at 60 s of seed 3 ("brought back, it goes on differently after 2 ticks"); at 12 s it can. Something in the world is not brought back whole by pickle (a view of another array, or state outside it). Not looked into: the film below is taped from 12 s.

**Round 5, the world film** (`<workspace>/review/terrarium-world/world.mp4`: both TVs side by side, 960 x 540 each, 15 a second, 20 s of seed 2 from 45 s after a start at 12 s; grey bodies, the shell's water lines but no water drawn.
Sheets: `world-sheet.jpg` eight frames 2.5 s apart, `world-consec.jpg` eight frames in a row, `world-seconds.jpg` one a second of the right pool; all in `<workspace>/assets/terrarium/world/`.)

    G=aquarium/tools/builder_cpu.sh; T=<scratch>/film.npz
    $G python -m aquarium.tools.terrarium_film take $T 75 --seed=2 --after=12 --fps=15
    for k in 0 1 2 3; do $G python -m aquarium.tools.terrarium_film clip $T part$k.mp4 --width=960 --from=$((45+5*k)) --for=5; done        # 3 min of processor each
    ffmpeg -f concat -safe 0 -i parts.txt -c:v libx264 -pix_fmt yuv420p -crf 20 world.mp4

Beside the film: the left TV is the film's picture for all 20 s (two turtles basking still on the log, hind legs splayed back, heads up and turning now and then; the boa coiled over its branch; a swimmer and the tetras in the pool).
Nothing snaps or shivers: frame to frame every leg and shell moves by small even steps. The worst, in order:
1. **The swimmers row and get nowhere.** In the right pool two turtles row steadily for the whole 20 s and cover 0.39 and 0.46 m of path (0.37 and 0.17 m straight): 1 to 2 cm/s where the note has 10 to 20. The left pool's swimmer: 0.53 m of path,
   0.06 m straight. It reads as swimming on a treadmill. Not changed (the stage's rounds were used up). The 125 "kicks free" an hour, six in ten of them roaming in the water, are probably the same thing.
2. **Two swimmers keep 33 cm apart, one tucked behind the other**, its head over the other's shell, for many seconds.
3. The boa's coil is still a few loose loops; in the photographs it is a packed mass.

## What is still wrong (25 Dec, end of this stage)

- Swimming: 1 to 2 cm/s of headway while the legs row hard (round 5). First thing for the next stage: measure one swimmer alone in open water with `go` 1 against the motion stage's own swimming numbers; if it is slow there, it is the stroke or the drag, not the urges.
- The tip over the edge: 35 to 12 degrees in 1.2 s in the middle of one seed and 4.8 in the other, some snaps of 0.2 s (film: about 4 s, the keeper's point 1).
- A turtle on its back: one spell of 26 s in the right tank in 300 s of seed 1 (cause not looked into). In the left tank the fall off the log's side is gone.
- Tests (`test_terrarium.py`): see the last run below.
- `kept.world_at` cannot keep this world at 60 s of seed 3 (it goes on differently once brought back from a pickle).
- Not done in this stage: a run at night (the boa's hanging, `night` > 0) through the encounters tool; tuning, since no count was off.

**The last test run** (`aquarium/tools/builder_cpu.sh python -m pytest -q -s aquarium/service/tests/test_terrarium.py`, 3:52): 10 pass, 2 fail.
- Pass: nothing of the turtles deeper than 10 mm in sand or wood, 3 mm in glass; fish 0.7 mm into the set (limit 2; it was 4.6 before this stage's last builder's fixes); no chatter (fish .03 to .12, turtles under .01); every event asked once; the record round trip; the scene's common checks;
  **the step 3.68 ms in the middle** on the busy machine (limit 4; was 5.35).
- Fail: **a frog 9.3 mm into the ground** on a hard landing (limit 8; 10.4 before the legs' spring was made to stiffen past 6 mm of bend). Next: a landing that bends the legs is right, the body going in is not; measure how deep the body itself goes, not the hips' height.
- Fail: **one sample of one leg 95 % hidden** (limit 92 %); over half hidden 0.19 % of the time (limit 2 %), over a quarter 4 % (limit 15 %). From `terrarium_climbs --skin`, the worst are front legs drawn 85 to 89 % under the shell while steep on a climb, when a front foot may not let go
  (`finished = False` while steep). The owner: no leg may vanish in any frame. Next: when a held front foot is drawn under the rim, let it go and reach again rather than hold.
