# home-reef, Run 2, stage "world"

24 Dec. Two builders, one after the other, each alone. Not committed (the keeper commits).

## What there is

| File | What |
|---|---|
| `aquarium/scene/home-reef.json` | every number: physics, both tanks (flow, solids, anemones, stations, perches), the six kinds, each with its source beside it. The eye is here and nowhere else |
| `aquarium/service/world/home_reef.py` | `World`, `Cast`, `EVENTS`, `RECORDS`; the animals' minds (what each wants, by its own urges); the set-up |
| `aquarium/service/world/home_reef_core.py` | the compiled loops: water, shelter, fingers, reflexes, fins, walls, bodies touching, seahorses' fins and holds, shrimps' legs. A change here compiles for about 40 s |
| `aquarium/service/world/home_reef_crown.py` | the shapes stage's: where every finger of an anemone stands. The world calls it with the row's `crown_seed`; the mesh has to be made with the same seed |
| `aquarium/service/tests/test_home_reef.py` | the tests (about 3 minutes) |
| `aquarium/tools/home_reef_encounters.py` | the count |
| `aquarium/tools/home_reef_film.py` | grey films, strips, the sheet beside the film |
| `aquarium/tools/home_reef_sketch.py` | the layout as a still, read from the scene file |

    aquarium/tools/builder_cpu.sh python -m aquarium.service.world.home_reef                                    # compile it and time it
    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_home_reef.py
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_encounters 60 1                            # an hour, seed 1: about 13 minutes
    SCENE_FILM_SS=1 aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film auto OUT.jpg 120 --above=<workspace>/assets/home-reef/references/film-sheet.jpg
    SCENE_FILM_SS=1 aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film strip OUT.jpg 42 .4 12 --view=close --cols=4 --size=480x270
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film film OUT.mp4 START 20 --size=960x540 --fps=24      # about 2 s a frame

What each field of each animal's wire record means is the table `RECORDS` in `home_reef.py` (a test holds it to the cast). The anemones' fingers are not in the record:
`World.fingers()` gives every finger's nine points, its radius and its anemone, for a shape message of their own.

**No position, speed or heading is ever set.** Fish are `swim.py` bodies: a spine, two rowing side fins, bounded pushes at the soft fins; seahorses are pushed by their back
fin's wave and hold on by a spring at the tail; shrimps walk with legs that grip; walls and other bodies are forces.

## Where the first builder stopped (found 09:17 by the second)

The first builder of this stage was cut off at 07:40 and left no note. What it left, all untracked:

| File | State as found |
|---|---|
| `aquarium/scene/home-reef.json` (07:31) | complete: physics, two tanks (flow, solids, anemones, stations, perches), six kinds with body, moves, urges, reacts, night, each with its source |
| `aquarium/service/world/home_reef.py` (07:40) | complete on paper, 2,097 lines: compiled loops, the minds, `World`, `Cast`, `EVENTS`, `RECORDS`. Not known to have run |
| `aquarium/service/tests/test_home_reef.py` (07:38) | written; not known to have run |
| `aquarium/tools/home_reef_encounters.py` (07:34) | written; not known to have run; no table anywhere |
| `aquarium/tools/home_reef_sketch.py` (07:32) | reads the scene file for the layout; still works the eye out for itself |
| `aquarium/tools/home_reef_film.py` | named in the scene file, does not exist |
| sheets, films | none |

So the second builder's job: make it run, run the tests, count, tune, draw, look.

## Where the second builder stopped (found 09:38 by the third)

Cut off at 09:36 in the middle of putting the owner's correction in. Only `aquarium/scene/home-reef.json` had been changed: both tanks are now `inside` 1.65 x 0.935 m with
their glass in the TV's plane, their set laid out again, the anemone's shoulder in the front third. The sketch tool, the world module, the tests and the count still read the old
keys (`outside`, `sill`, `set_back`, `water_below_rim`, `lamp`), and the eye was still the room's. Nothing had ever been run. No picture, no table, no round.

The third builder's order: the eye and the tank in the sketch tool and the world; the layout looked at; the world run for the first time; tests; count; tune; film; look.

## What changed in the layout (third builder), for the shapes stage

- Both tanks are the TV's own picture; the eye is 1.5 m back, square to each TV (`eye_back`, `eye_drop`, `eye_strength` in the scene file; `home_reef_sketch.eye()` gives them to `panes.panes`).
- **The anemones are tipped toward the glass** (`tilt` in the scene file: degrees off upright, and turned to the right) and have a bare hollow round the mouth (`mouth`), short fingers inside and long ones at the rim: the film's sits on a slope with its disc to the camera, and that is why its fish are seen. The mesh of the foot and the rock's socket have to follow `tilt`; the wire record's `q` carries it.
- The second anemone stands beside the first, touching, on a shoulder of its own (the last rock of the list).
- Five seahorses, the biggest 17 cm.

## The rounds of looking

### Before round 1 (the first builder's model as found, 09:55)
It ran at the first attempt. The tanks read; the seahorses hang on their fans; the tangs work over the rock. Worst: (1) the clownfish vanish in the crown, an upright brush packed to the middle; (2) fat parallel fingers; (3) three small still seahorses in a big empty right tank. Changed: the anemone tipped, its middle bare, a place in the hollow among the fish's places; five seahorses.

### Round 1 (`<workspace>/assets/home-reef/world/r1-close.jpg`, `r1-both.jpg`; before it: `before-*.jpg`)
The fish lie in the hollow in plain sight with fingers across them. Worst: (1) always level, where the film's stand nose up, nose down and on their sides within half a second; (2) a fish that is outside when the gust comes is swept off; (3) two fish where the film has three or four. Changed the model: the soft back and belly fins tip a fish and its side fins roll it (`_trims`: bounded pushes at those fins' places, sized by their areas and wave speeds), its buoyancy no longer rights it like a boat; it beats half as fast again when it hurries; a third, smaller clownfish. The fingers step once a tick (the fish twice): 4.2 to 2.6 ms.

### Round 2 (`r2-close.jpg`, `r2-both.jpg`; the first count, below)
The fish tip, turn in their own length, lie half buried, jostle: the film's kind of life. Worst: (1) the tangs hug the anemone and the rest of the tank stands empty; (2) the seahorse tank is nearly still; (3) the smaller clownfish are chased right out six times a minute, and the crown hardly bends in a gust by the numbers. Changed: tangs keep 24 cm off the crown and cruise the length of the tank; three of them, 12 to 15 cm; a clownfish gives way mostly to another side of the crown; seahorses change perch every 2.5 to 8 minutes; walls that stiffen with depth (a tang had sunk 16 mm into a rock).

### Round 3 (`r3-sheet.jpg`: the film's twelve frames above ours; `r3-both.jpg`; `r3-gust.jpg`)
Before this round the world took over the shapes stage's crown (`aquarium/service/world/home_reef_crown.py`): 310 fingers on the hero, 150 on the small one, laid out from the row's own
`crown_seed`, so finger n of the mesh and finger n of the world are the same finger. The sheet now has the film's crown: long fingers behind, an apron of stubs in front.
The fish hold their place in a gust, facing upstream; they lie across the front, stand on their noses in it, jostle. The tangs use the whole tank. Worst:
(1) the gust bends only the upstream edge; in the film the whole crown goes over (count: the tips move 0.7 cm); (2) the seahorse tank: 25 seconds in which no seahorse
leaves its perch; (3) the bigger fish is at the crown's edge or above it oftener than down in it. Changed: a finger piece shelters what is behind it only by how squarely it
stands across the flow (the model: a bent crown lets the water through, which is how a crown combs flat), the pump throws 0.42 m/s instead of 0.30; seahorses change
perch every 1.5 to 5 minutes; the hollow is 55 % of the places instead of 45.

### Round 4 (`r4-sheet.jpg`, `r4-gust.jpg`, `r4-dense.jpg`: sixteen frames 1/15 s apart, `r4-both.jpg`, `r4-left.jpg`)
The gust now does what the film's does: the whole crown goes over downstream in 0.6 s, the fish shelter behind it, it stands up again. The tangs cruise the open water, loosely together.
No fish moves with its fins and tail still (measured over five minutes: 0.0 % of the time). Worst: (1) a tang that touches rock snaps: 11 m/s2 in one step of a hundred, 213 at the worst,
because the wall damped the fish's middle and not the snout that hits; (2) the bigger clownfish hovers on the crown's top, where the film's lies low in the front of it; (3) the seahorse
tank is quiet. Changed: the walls and the bodies slow a fast approach over the last centimetre and are damped at the piece that touches (`_press`); the hollow the fish use
reaches toward the disc's front, and a finger is used along its middle, not near its tip.

### Round 5 (`r5-sheet.jpg`, `r5-gust.jpg`, `r5-dense.jpg`, `r5-both.jpg`, `r5-left.jpg`)
The best strip so far is `r5-gust.jpg`: a clownfish lies half buried in the front of the crown while the gust combs the long fingers over it and they stand up again: the film's third row.
The fish are in the fingers now, not on top of them. The first two tries at softer walls were wrong and the checks caught both: damped at every touching place at once a tang was
thrown to infinity in one step; with a flat limit on the force a tang went 15 cm through the glass (a fish going broadside carries several times its own weight of water). Worst:
(1) the tangs fold up in a turn and thrash at the rock (40 m/s2): the clownfish's reflexes on a body that hardly bends; (2) no seahorse leaves its perch in 28 s; (3) fish press on the
glass. Changed: each kind has its own hardest bend and its own share of tail in a turn (`bend_most`, `turn_effort`: a tang turns with its side fins); the wall gives a little at first and rises
steeply with depth; a fish brakes for glass coming up ahead; seahorses change perch every 1 to 4 minutes.

Between rounds 5 and 6 the walls changed in kind. Springs could not be had right: stiff enough to hold a tang going broadside they threw its snout (117 m/s2), soft enough for the snout they let
the fish through. Now (`_walls`, `_bump`, `_touching` in the core) every piece near a wall or another body may close on it no faster than steady braking allows from its gap, and the push that
sees to it is solved from the body's own mass with the water it carries. It cannot throw a fish and it lets none through (toy body: 0.6 mm at the worst, no bounce).
