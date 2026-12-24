# Kelp, Run 2, stage "world": the animals living in the forest

24 Dec 2026. Begun by one builder about 07:10 (cut off by the usage limit at 07:44, before any note), picked up again at 09:35 and, after the
owner's viewpoint correction (which does not touch this view: kelp keeps the room's eye), at 09:38 by the builder who writes this.

## What exists

| File | What |
|---|---|
| `aquarium/scene/kelp.json` | every number a viewer sees the effect of, each with its source in a key ending `_from` |
| `aquarium/service/world/kelp.py` | `World`, `Cast`, `EVENTS`: each animal's own clocks (`_urges`), its look round (`_wants`), the wire record |
| `aquarium/service/world/kelp_body.py` | the bodies on `swim.py`: spine, tail, rowing side fins, the springs of what they must not enter, the water |
| `aquarium/service/tests/test_kelp.py` | eleven tests: nothing passes through anything in ten minutes, events, step time, record, surge, chatter, the swell |
| `aquarium/tools/kelp_encounters.py` | what each TV sees, counted |
| `aquarium/tools/kelp_swim_check.py` | one of each kind alone on the bench: pace, turn, rise, fright, chatter |
| `aquarium/tools/kelp_world_film.py` | the world drawn in grey: strips, the film's twelve frames above ours, films |

101 animals: 60 blacksmith, 16 surfperch, 8 senorita, 10 blue rockfish, 3 garibaldi, 2 gopher rockfish, a leopard shark, a harbour seal.

## How to run it

From the repo root; one job, one turn, ten minutes at most (docs/AQUARIUM_DAY.md). `SCENE_FILM_SS=1` in front for judging.

    aquarium/tools/builder_cpu.sh python -m pytest -q -s aquarium/service/tests/test_kelp.py                      # 5 min, nearly all of it the ten simulated minutes
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_encounters 20 1                                   # minutes of the world, seed; an hour goes in three seeds
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_swim_check rockfish shark                         # the bench
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film strip --no-kelp --at 174 --out S.jpg   # both TVs, 12 moments, the plants as poles
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film compare --at 182 --out C.jpg           # the film's twelve frames above ours
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film film --at T --skip 0 --seconds 5 --out A.mp4    # a long film in pieces: --skip 5, 10, 15; they join

A moment of the world belongs to its code and its numbers: after any change, the same second shows something else.

## The wire record

`kelp.py`'s own header says what each field means. In short: `p`, `q` where the body's frame is (the beat's swing is in it); `phase`, `amp` the tail's beat and its strength
(0 is a glide); `bend` the spine's steady bend, 1 = 1.3 rad to the right; `pect`, `pamp` the side fins' stroke and effort; `k` the left and right fin's push forward and both
fins' push up. No "extra". The SURGE block's phase stands still while the time runs (the keeper's note of 11:15; a test holds it to the animals' own water).

## What was found at 09:38

- Written and committed (905b9fa84), with no note and no pictures: `aquarium/scene/kelp.json`, `aquarium/service/world/kelp.py`, `aquarium/service/world/kelp_body.py`,
  `aquarium/service/tests/test_kelp.py`, `aquarium/tools/kelp_swim_check.py`, `kelp_encounters.py`, `kelp_world_film.py`. Never looked at.
- One bench run of 09:26 in the scratch folder. It showed: a fish on its tail made under half the pace asked (rockfish 1.0 asked, 0.44 made);
  the gopher rockfish could not rise off its rock; a step of 97 animals took 4.4 ms; several controls reversed from tick to tick.

## Changed first, from reading

1. **The brake.** On its tail a fish's head yaws at every beat, and the side fins' turning reflex answered that: they flared broadside twice a beat.
   Now a fish on its tail holds its side fins to its body and feels its turning evened out over the beat.
2. **Beats, then a glide** (`habit.gait`, rockfish): the film's fish crosses the picture with its tail all but still.
3. **A hovering fish fans its side fins** gently both ways (`kelp_body.IDLE`); it used to hang with them folded, like a toy.
4. The side fins' efforts follow the wish through two lags, so a stroke's size cannot jump.
5. Skin friction 0.016 (was 0.03), the bottom rockfish's weight in water 0.8 % (was 2.5 %, more than its fins could lift).

## Rounds of looking

Sheets are in `<workspace>/assets/kelp/world/` (animals and rock only, the plants as poles: `strip --no-kelp`, 12 moments half a second apart, both TVs).

**Round 0** (`round0-strip.jpg`, `round0-count-15min.txt`, `round0-bench.txt`): the world as found, with the brake off. Worst:
1. Specks, not fish. Nearly everything lived 5 to 7 m behind the glass; at life size a 16 cm fish there is a crumb. The film's fish is a seventh of the picture long.
2. Restless: perch and senorita never settled. Their places lay inside the zone in which a plant pushes them away, so they were driven round and round it.
3. Three garibaldi charged eight times a minute; a seal in the left TV a quarter of the time; no shark.
And off the picture: asked for a slope of 30 degrees a fish lay 5 degrees down (its "upright" number held it level like a boat); the film's fish lies along its slanting way.

**Round 1** (`round1-strip.jpg`): the righting made small (0.003), the pitch reflexes gentle. Slanting ways now right (30 asked, 27 made, the body at 29), and the
tail's flutter gone. But worse to look at: **hovering fish tumbled**, some nose down, some rolled over.
Changed (model): a hovering fish holds itself level (`kelp_body.LEVEL`: the small strokes of its back, belly and tail fins, which are not pieces here), and lets that go
on its tail or in a glide. What a fish chose to be near no longer pushes it from its own place (`kelp._near`). (Numbers): fish that live by plants live by the eleven
plants nearest the house; the shoal nearer and closer together; ten rockfish of 28 to 42 cm; fewer moves; the garibaldi rest 25 s between charges.

**Round 2** (`round2-strip.jpg`): fish of the film's size, passing before and behind the columns. Worst:
1. They still pitched by up to 35 degrees and rolled when hovering.
2. They hung only a fifth of the time and rowed all day: the eddies (6 cm/s together) carried them off and they swam back.
3. The gopher rockfish never sat on its boulder: to rise steeply it beat its tail and pushed into the rock.
Changed (model): a fish that keeps its place holds it against what it sees, so it rows back what tide and eddies take, ahead or astern, without turning away
(`stay`); a way steeper than it can point itself is rowed; one that sits has hold of the rock with its fins.

**Round 3** (`round3-strip.jpg`): the first that reads as living fish. In the left TV a rockfish comes out from behind the near column and glides off level:
the film's own moment. Hovering bodies lie within 10 to 20 degrees of level. The gopher sits (81 % of the time within half a length of its place).

**The first hour's count** (`round3-count-60min.txt`) showed what no picture could: the shark was in a TV for one second in an hour. A trace of it found three faults,
none of them a matter of how often it is asked:
1. Two of its far places, and two of the seal's, lay inside the rock (the ledge goes on behind the picture: it lies right of x = 0.2 - 0.55 m a metre). It spent the hour
   pushing at them. Places moved over the bed; the world lifts any that is nearer the rock than the animal likes; an animal sets off only where there is water all the way.
2. Told to rise, it stopped: "a steep way is rowed" took its tail away, and it has no rowing fins. It lay on the bed. Now an animal with only a tail rises by going on ahead.
3. A round heading from a push that is nearly straight up. Its heading holds then.
Its weight in water went from 2 % to 1.2 % (its fins are fixed plates here and could not carry it through a turn).

**Round 4** (`round4-beside.jpg`: the left TV under the film's twelve frames, the plants drawn). The plants swing as one body and the shoal hangs in the lane as it should. Worst:
1. The film's fish is not there: the rockfish of the moment is behind the near column, and the open lane holds only small ones.
2. The left TV has a quarter of the right's: a sizeable fish in the open on its way 426 s in 14 minutes against 1,657 s.
3. Everything in the lane is under a twentieth of the width; the film's fish is a seventh.
Changed: `height_tall`. A place's height was a share of its plant's height, and the left TV's plants are the 6.6 m ones, so most of their fish hung above or below the picture.
The left TV went to 456 s in 10 minutes, half as much again.

**Round 5** (`round5-beside.jpg`, `round5-strip.jpg`). The near rockfish is the film's fish: a dark body a sixth of the width, beside the column. Worst:
1. It swings right round and back within four seconds, where the film's holds one line.
2. The gopher rockfish tips over on its boulder.
3. Behind it the perch and the shoal are of one size and one grey. (The look's, not this stage's.)
How restless are they, counted over two and a half minutes for every fish: a rockfish's swing that is undone within three seconds, none in 25 fish-minutes (round 5 had caught a
rare one); senorita 2.2 a fish-minute and blacksmith 0.8, which is their darting at specks. Left as it is. The gopher props itself on its lower fins now (it tipped over 1 % of the time).

**The keeper's notes of 11:15 and 13:45, acted on here:** the surge's phase, the full mesh names, one sight number for every picture and count (`water.sight`, 32 m), `swell()` gone;
the near column (a second big plant just off the left TV's edge, blades a quarter bigger on the two); the swell down from 0.12 to 0.085 m, for the film's swing.

**Round 6** (`round6-strip.jpg`: both TVs, twelve moments over 20 s, the plants drawn). The animals: rockfish hang and glide along the column's edge in the left TV, one the
film's size crosses the right TV, turns and goes behind the plants; nothing snaps, slides or shivers. Worst:
1. The left TV was a solid wall of leaf over two thirds of its width (the new plant, and 1.3 times the blades on both). The film's kelp stops short of half and lets blue through at its edge.
2. The seal and the shark come too often (30 and 24 times an hour in the left TV; the list says "a seal now and then", the note 3 to 6 passes of the shark).
3. A sixth of a million grey leaves hide small fish of the same grey: only the look can part them.
Changed (numbers): the blades back to their old number, the two plants 0.2 and 0.45 m further left; the lanes by the house picked a third as often; the garibaldi rest 40 s between charges.
This was the last round of looking this stage may take.

After round 6 the two changes were looked at once (`round6b-strip.jpg`): the left TV has the film's shape now, a dark heart, light breaking through at the picture's edge, and open
water over a little under half of it. In the right TV the leopard shark goes by from left to right in five seconds, behind one plant and before the next.

## What each TV sees, counted

`kelp_encounters`, seed 1, by day. Before: the world as found, 15 minutes. After: the last numbers, 20 minutes. Nothing here is placed; only the numbers of `kelp.json` were turned.

| | before, left | before, right | after, left | after, right |
|---|---|---|---|---|
| an animal in the picture | 100 % | 100 % | 100 % | 100 % |
| one that is not of the shoal | 98 % | 100 % | 100 % | 100 % |
| one close to the glass | 7 % | 25 % | 82 % | 86 % |
| two of different kinds together | 65 % | 85 % | 99 % | 94 % |
| longest with nothing but the shoal | 5.5 s | 0 s | 0 s | 0 s |
| a rockfish in the picture | 87 % | 45 % | 100 % | 97 % |
| a garibaldi in the picture | 29 % | 100 % | 45 % | 100 % |
| a garibaldi's charge seen, an hour | 76 | 336 | 48 | 117 |
| the shark passes, an hour | 0 | 0 | 6 | 18 |
| the shark out of one TV and into the other | never | | 3.5 to 5 s out of sight | |
| the seal, an hour (share of the time) | 68 (24 %) | 0 | 21 (8 %) | 9 (2 %) |
| a sizeable fish in the open on its way (own finder) | 426 s in 14 min | 1,657 s | 496 s in 8 min | 553 s |

"Close" and "in the picture" do not know that a plant can hide an animal. The sight went from 12 to 32 m between the two counts (one number for every picture now), so the after
columns see further. Twenty minutes hold only a few passes of the big two: worked out from their places alone over twelve hours (straight ways, no bodies), the shark passes 6 times an
hour on the left and 10 on the right, the seal 5 and 4. The note's wish was 3 to 6 for the shark, and "a seal now and then".
Why the weights alone could not do that: from the left-hand places the only open way over the ledge ran past the house. The far crossings now lie 30 m back, above the ledge's top.

