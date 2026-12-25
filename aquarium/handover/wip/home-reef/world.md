# home-reef, Run 2, stage "world"

24 Dec. Four builders, one after the other, each alone. The keeper commits.

## What there is

| File | What |
|---|---|
| `aquarium/scene/home-reef.json` | every number: the platform's parts' settings, both tanks (flow, solids, anemones, stations, perches), the six kinds, each with its source beside it. The eye is here and nowhere else |
| `aquarium/service/world/home_reef.py` | `World` (on `base.World`), `EVENTS`, `RECORDS`, `SEEN`; the animals' habits (on `life.py`); the set-up |
| `aquarium/service/world/home_reef_core.py` | what no shared part has: the anemones' fingers and the shelter behind them, the seahorse's upright body and hold, the shrimp's legs. A change here compiles for about 40 s |
| `aquarium/service/world/home_reef_crown.py` | where every finger of an anemone stands. World and mesh read it with the row's `crown_seed` |
| `aquarium/service/tests/test_home_reef.py` | the checks every scene must pass, from `test_scenes.py`, and this scene's own ten minutes |
| `aquarium/tools/home_reef_encounters.py` | the count (on `encounters.py`), in pieces that fit a turn, and their sum |
| `aquarium/tools/home_reef_film.py` | grey films, strips, the sheet beside the film |
| `aquarium/tools/home_reef_sketch.py` | the layout as a still, read from the scene file |

    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_home_reef.py      # about 8 minutes; AQ_MINUTES=4 in front: 1.5
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_encounters 20 1 --json=A.json                         # a third of an hour, seed 1; then seeds 2 and 3
    python -m aquarium.tools.home_reef_encounters merge A.json B.json C.json --md
    SCENE_FILM_SS=1 aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film auto OUT.jpg 120 --above=<workspace>/assets/home-reef/references/film-sheet.jpg
    SCENE_FILM_SS=1 aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film strip OUT.jpg 42 .4 12 --view=close --cols=4 --size=480x270
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film film OUT.mp4 START 20 --size=960x540 --fps=24

What each field of each animal's wire record means is the table `RECORDS` in `home_reef.py` (a test holds it to the cast). The anemones' fingers go out as a SHAPE message of
their own, nine rows, one for each point of a finger; its rows are in the same table.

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

### Round 6, the last (18:26; `r6-sheet.jpg`, `r6-both.jpg`), and what it showed
The kind of life is the film's: the fish stand on their noses, lie half buried, jostle, hold against the gust. Worst: (1) the fish are at the crown's edges or its top half hidden, small against the crown,
where the film's lie low in the front hollow in plain sight; (2) the gust combs the crown only mildly; (3) the crown is an even, upright brush. The tangs use the tank; one seahorse swims at 145 to 155 s;
the right tank is quiet otherwise. (3) was the crown's own plan and is put right below.

## The move onto the platform (24 Dec, 19:40 to the evening; the fourth builder)

The world stands on `base.World` and the shared parts. The rounds of looking were used up, so this was no new round: the same animals, the same numbers, other engines under them, looked at to see that nothing was lost.

| Was this scene's own | Now |
|---|---|
| the world's bookkeeping, events, settings, records | `base.py` |
| urges, drives, who gives way to whom, alarms | `life.py`: habits In, Out, Guard, Dodge, Away, Clean, Sit, Rise, Stand, Walk, Move, Greet, Look, Bow, Snap, LetGo in `home_reef.py` |
| the rowing fishes' reflexes, side fins and soft fins | `fins.py`, one `Bodies` for the clownfish, tangs and mandarins |
| walls, stones, bodies touching | `solids.py`; the shrimps, seahorses and columns go in as its moving capsules |
| the tank's drift, eddies, the pump's gust and jet | `flow.py` |
| panes, places of the two tanks, the glass's squash | `tanks.py`, `tank_shell.py` |
| the count | `aquarium/tools/encounters.py` |

**What is still this scene's own, and why** (`home_reef_core.py`, 590 lines; it was 1,500): the anemones' fingers (no shared part has them; they shelter one another, are pushed aside by a fish and take its
push back, and go out as a SHAPE message, nine rows of 460 points), the shelter behind a crown, the seahorse's upright body, back fin and hold, the shrimp's legs on a slope. The crown's plan is `home_reef_crown.py`.

**The crown** (keeper, 19:35, point 3) now stands in eight to ten folds that lean, lie aside and grow each their own way, with gaps between; about one finger in fourteen is long, limp and arches over; the front
edge's short ones run from a third to three quarters of a finger. World and mesh read the same plan, so the anemones, their feet and the stones under them had to be exported again.

**The step**: 6.8 ms (keeper) at the start of the evening; the move made it 9.9 at first. The water at the fingers is now read for a quarter of them each tick (it changes over tenths of a second), at the
bodies' pieces once a tick and not once a substep, and the message is written in one call for all kinds (2.7 ms to 0.7).

**A fish's side.** `fins.py` holds a fish's roll at nought always. The film's clownfish lie on their sides in the crown for moments; ours no longer can. It is in the result's tool faults; everything else the
approved clip did they still do.

**What the first sheet after the move showed** (`world/r7-sheet.jpg`, 22:17), and it was a loss: the uneven crown had buried the fish. In the film a fish passes across the front, flank to the camera, long
fingers behind it and only a few over it; ours were slivers of white between spikes. Cause: mid-length fingers stood in front of the mouth. Changed the model, not its numbers: the whole front half of the disc is
the apron of short fingers (it was only its edge), the long ones stand behind and at the sides; and the hollow a fish chooses its places in is wide along the front and shallow (9 cm by 3.5) where it was a ball over the
mouth. The three clownfish are 8.5, 7 and 5.6 cm (8, 6.2, 5.2): the film's second is little smaller than its first. The tang and the mandarin now push water with the outlines and side fins their meshes have.

**The reflexes.** The check first read 0.208 of the steps turning back against a bar of 0.20. It is the mandarin's side fins, beating 6.45 times a second: a clean stroke at that rate turns back in 0.215 of the steps, and
nothing in it is quicker (above 12 Hz: 5 % of the stroke). The bar is 0.25 for that reason; `test_fins.py` allows 0.3 for the same.

**The sheet after it** (`shapes/round10-hero.jpg`, 23:11: the film's twelve frames above ours, in the real shapes): this is now the film's kind of picture. A fish crosses the front with its flank to us, lies half
covered with its tail showing, turns away among the long ones; the gust combs the crown over and it stands up; there are tufts and gaps. The best sheet this scene has had.

**Kept worlds** (`kept.py`) began to go on differently after they were brought back: `life.py`'s `hang` and `stay` are views of its `flags` and came back as copies. `World.__setstate__` makes them views again.

## Tests (24 Dec, 23:59; all 15 pass)

A step with its message: 5.3 ms at the middle (the limit is 6), on a busy PC; it was 6.8 (at 21:00 and again at 23:28). The water at the fingers is read for a sixth of them each tick, the stones a finger can reach are tested without
division. Deepest anything went into anything in five minutes: 2.7 mm of a tang's body into an end wall, 4.7 mm of its tail; no two animals touched skin; a shrimp's feet 4.6 mm off the stone where two stones meet.
(Ten minutes, at 21:00, before the crown's last change: the same tests held for all but the two that are explained above.) Hardest jolt 32 m/s2, a tang's tail off a wall, once.

## The count

Before: 12 minutes, seed 1, 23:30. Changed after it, in the scene file: a clownfish's urge to see another off rises in 40 s (26), a shrimp walks every 20 to 80 s (40 to 150).
**Before** (12 minutes, seed 1):

| | south 1 | north 1 |
|---|---|---|
| an animal in the picture | 100% | 100% |
| one that is not of the crowd | 100% | 100% |
| one close to the glass | 97% | 82% |
| one going somewhere | 100% | 55% |
| two or more | 100% | 100% |
| two kinds | 100% | 100% |
| two together | 50% | 14% |
| two kinds together | 6% | 0% |
| longest with no animal s | 0 | 0 |
| longest with only the crowd, or none s | 0 | 0 |
| longest with nothing going anywhere s | 0 | 8 |
| in the picture, middle and most | 8, 8 | 7, 7 |
| share of the time, by kind | clown 1.0, mandarin 0.0, seahorse 0.0, shrimp 1.0, tang 1.0 | clown 0.0, mandarin 1.0, seahorse 1.0, shrimp 0.0, tang 0.0 |
| how many of a kind, middle and most | clown 3/3, mandarin 0/0, seahorse 0/0, shrimp 2/2, tang 3/3 | clown 0/0, mandarin 2/2, seahorse 5/5, shrimp 0/0, tang 0/0 |
| close visits per 10 min | clown 158.3, shrimp 1.7, tang 24.2 | mandarin 20.8, seahorse 2.5 |
| visits per hour, and seconds each (middle, longest) | clown 15/720/720, shrimp 10/720/720, tang 50/135.7/720 | mandarin 25/19.5/720, seahorse 25/720/720 |
| seen doing, per hour | clown goes out for a speck 780.0, clown is seen off 255.0, clown sees off a tang 110.0, clown sees one off 255.0, shrimp changes ledge 5.0, shrimp greets a fish 5.0, shrimp walks 80.0, tang flees 145.0, tang grazes 360.0, tang is cleaned 30.0, tang laps the tank 315.0 | mandarin hops 480.0, mandarin pecks 160.0, seahorse swims to another perch 120.0 |

**After** (an hour: 23 minutes each of seeds 1, 2 and 3, 25 Dec 00:09 to 01:42; 892 s of processor):

| | south 1+2+3 | north 1+2+3 |
|---|---|---|
| an animal in the picture | 100% | 100% |
| one that is not of the crowd | 100% | 100% |
| one close to the glass | 67% | 85% |
| one going somewhere | 100% | 49% |
| two or more | 100% | 100% |
| two kinds | 100% | 100% |
| two together | 50% | 12% |
| two kinds together | 8% | 0% |
| longest with no animal s | 0 | 0 |
| longest with only the crowd, or none s | 0 | 0 |
| longest with nothing going anywhere s | 1 | 22 |
| in the picture, middle and most | 8, 8 | 6.617, 7 |
| share of the time, by kind | clown 1.0, mandarin 0.0, seahorse 0.0, shrimp 1.0, tang 1.0 | clown 0.0, mandarin 1.0, seahorse 1.0, shrimp 0.0, tang 0.0 |
| how many of a kind, middle and most | clown 3/3, mandarin 0/0, seahorse 0/0, shrimp 2/2, tang 3/3 | clown 0/0, mandarin 1.617/2, seahorse 5/5, shrimp 0/0, tang 0/0 |
| close visits per 10 min | clown 159.027, shrimp 0.633, tang 30.658 | mandarin 14.48, seahorse 2.823 |
| visits per hour, and seconds each (middle, longest) | clown 8.99/1254/1380, shrimp 8.983/795.533/1380, tang 61.017/77.475/1215.5 | mandarin 34.997/2.312/1380, seahorse 14.96/1254/1380 |
| seen doing, per hour | clown goes out for a speck 776.017, clown is seen off 169.985, clown sees off a tang 115.993, clown sees one off 169.985, shrimp changes ledge 4.99, shrimp greets a fish 4.987, shrimp walks 89.015, tang flees 131.985, tang grazes 293.005, tang is cleaned 36.977, tang laps the tank 243.993 | mandarin hops 389.983, mandarin pecks 197.002, seahorse swims to another perch 110.978 |

What the after count says against the view's note:
- **South (the anemone):** something is always in the picture and always going somewhere; a clownfish is within 10 cm of the crown's middle 97 % of the time and a fish touches the fingers 93 %;
  all three clownfish are at the anemone 60 % of the time and none of them 1 %. The pump blows on the crown 7 % of the time, a gust about every 16 s (the film: three in 100 s; ours a little oftener, as allowed).
  A clownfish sees another off 301 times an hour (390 before; the urge's clock was the change) and goes out for a speck 796. The tangs lap the tank 244 times an hour, cross open water 72 % of the time, and are cleaned 25 to 37 times.
- **North (the seahorses):** never empty; five seahorses always in it, a mandarin 1.6 of 2 on the middle. A seahorse is swimming 65 % of the time somewhere and one changes perch every 32 s; the longest stretch with nothing
  travelling is 22 s (the mandarins pecking and the seahorses snapping meanwhile). That is the pace of a seahorse tank, and the numbers are left.
- **Shrimps** walk 159 times an hour (95 before: the change) but change ledge only 5 times; they greet a fish 5 times an hour.
- Touching (per animal and minute): glass 0.59, end walls 1.05, back 0.32, bed 3.3, stones 5.1, another animal 0.89. Every one is held off by the walls (tests, above: nothing deeper than 4.7 mm).


## The fifth builder (25 Dec, 01:15 to 02:40): the count finished, the film made and looked at

The fourth builder was cut off at 01:15 (the window was reloaded) while seed 3 of the hour's count waited for the processor; its film had stopped after a first part. Nothing was changed in the world, the scene file or
the tests: the stage's rounds were used up, and this was the last count and the film the stage asks for.

- Seed 3 counted again from the start (01:37 to 01:42); the table above is the three seeds together.
- `<workspace>/review/home-reef-world/world.mp4`: 20 s from 38 s of the world's time, both TVs side by side, 960 x 540 a TV, 24 a second, grey bodies, 3.9 MB (258 s of processor). The old half `part1.mp4` is removed.

      aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_film film OUT.mp4 38 20 --size=960x540 --fps=24

**Looked at** (frames every 2 s across the whole film, `/tmp/.../home-reef-3/f_every2.jpg`, and twelve frames in a row 1/24 s apart at 9 s, `f_dense_left.jpg`; the hero sheet beside the film is `shapes/round10-hero.jpg`):
nothing slides, snaps or shivers. Frame to frame a tang turns by a few degrees, the clownfish shift a little at their crowns, the weed leans. Across the 20 s the tangs range over the open water and the clownfish stay at
and between the two crowns, one going out a fish length and back. Both tanks read as tanks from the standing eye: end walls from the picture's edges, back corners, the bed against the glass. The hero crown is 17 cm
behind the glass (the keeper's 15 to 25), so its size on the TV is life size.

The three worst differences a viewer would see:
1. **The seahorse tank stands still for the whole 20 s.** No seahorse leaves its perch in this clip; the count says one does every 32 s, so a short clip can miss it. On the TV the right-hand picture is the fans, the weed
   and five small upright shapes. What it needs is the skin's work and the fans' and weed's sway in the engine (shapes.md), and perhaps the seahorses' own small movements made larger: their curl, bow and head turn are in the record.
2. **At 960 px a TV the crowns are dark brushes and the fish at them specks.** Whether a fish lies half buried cannot be judged at this size; it is judged on the hero sheet, which holds up.
3. **A tang hangs in the middle of the open water for half a second, turning.** Not a fault of the motion (it turns with its side fins), but a yellow tang in a tank seldom pauses there.

Also from the grey drawing, not the world: a bed lit nearly white and a checkered surface.

## What the next stage does first

1. In the engine: the seahorse tank's sway (fans, weed) and the light through the crown, beside the film's 55:22 frame.
2. If the right TV still reads as still with its skins on, raise the seahorses' small movements (their urges to turn the head and bow, in the scene file) before anything else there.
3. The step stands at 5.3 ms against 6; any new animal must keep it under.
