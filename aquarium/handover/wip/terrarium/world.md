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
