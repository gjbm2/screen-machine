# Kelp, Run 2, stage "world": the animals living in the forest

24 Dec 2026. Begun by one builder about 07:10 (cut off by the usage limit at 07:44, before any note), picked up again at 09:35 and, after the
owner's viewpoint correction (which does not touch this view: kelp keeps the room's eye), at 09:38 by the builder who writes this.

## What exists

| File | What |
|---|---|
| `aquarium/scene/kelp.json` | every number a viewer sees the effect of, each with its source in a key ending `_from` |
| `aquarium/service/world/kelp.py` | `World`, `Cast`, `EVENTS`, on the platform (evening of 24 Dec; see "On the platform" below) |
| `aquarium/service/tests/test_kelp.py` | eight tests of what is this scene's own; what every scene must do is `test_scenes.py`'s |
| `aquarium/tools/kelp_world_film.py` | the world drawn in grey: moments, strips, the film's twelve frames above ours, films |
| `aquarium/tools/encounters.py kelp` | the platform's counter: what each TV sees. `SEEN` in `kelp.py` adds the boulders that hide |

101 animals: 60 blacksmith, 16 surfperch, 8 senorita, 10 blue rockfish, 3 garibaldi, 2 gopher rockfish, a leopard shark, a harbour seal.

## How to run it

From the repo root; one job, one turn, ten minutes at most (docs/AQUARIUM_DAY.md). `SCENE_FILM_SS=1` in front for judging.

    aquarium/tools/builder_cpu.sh python -m pytest -q -s aquarium/service/tests/test_kelp.py                      # 5 min, nearly all of it the ten simulated minutes
    aquarium/tools/builder_cpu.sh python -m pytest -q -s aquarium/service/tests/test_scenes.py -k kelp
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.encounters kelp 20 --seed=1 --md                       # an hour goes in three seeds
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film moments --minutes 5                    # who is in each TV, every half second, nothing drawn
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film strip --no-kelp --at 174 --out S.jpg   # both TVs, 12 moments, the plants as poles
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film compare --at 182 --out C.jpg           # the film's twelve frames above ours
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_world_film film --at T --skip 0 --seconds 5 --out A.mp4    # a long film in pieces: --skip 5, 10, 15; they join
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look still --screen south-screen --at T --out CAST.jpg     # the animals in their skins in the clothed forest

A moment of the world belongs to its code and its numbers: after any change, the same second shows something else.

## On the platform (evening of 24 Dec)

The scene's own bodies, look round, water and counter (`kelp_body.py`, `kelp_swim_check.py`, `kelp_encounters.py`) are deleted. In their place: `base.World` (clock, message, events,
settings), `fins.Bodies` (every body, one `swim.Pieces`), `life.Life` (urges and look round), `solids` (rock, stems, touch), `flow.Flow` (swell, tide, eddies). What stayed this
scene's own, and why: places beside plants that go with the swell; the drifting shoal; habits with a return (a dart and back, a glide of a few beats, a journey between far places,
the seal's breath, a rest that takes hold of the rock); and `_swimmers()`, because the shark and the seal have no fins that row and `life.py`'s look round may ask any heading.

Found and settled in the move:
1. **One step a tick, not two.** `fins.md` asks for 120 a second. Measured both ways over 25 s of the whole cast: no kind's controls turn back on themselves more at 60 (worst fish
   0.23 of the steps, a stroke's own share; at 120, 0.28), and no body shakes more (under 0.75 degrees for the smallest, 0.04 for the shark and the seal). It costs half.
2. **The rock's stiffness.** At 45 rad/s the shark's nose went 5 cm into the ledge; at 80 nothing presses in further than 2.2 cm, and the bodies do not bounce. The glass begins 3 cm behind the
   picture, so no snout reaches it.
3. **The gopher rockfish lies on its rock.** The common rest closes the fins of a fish that has not touched the rock yet, and the swell then carried it off, folded. `Lie` closes them
   only while the touch says it has hold, and swims back when it is washed off.
4. **The near column's sun.** The plant behind it (4 m back) stood between it and the sun, and it went black. That plant now stands 1 m further back: the sheets in the sun's way fell from 20 to 6.
5. The side fins that push are the ones that are drawn (`kelp_fish.py outlines` writes both from the drawn fish).

## The wire record

`kelp.py`'s own header says what each field means. In short: `p`, `q` where the body's frame is, `pivot` of its length behind the snout (the beat's swing is in it); `phase`, `amp` the
tail's beat and its strength (0 is a glide); `bend` the spine's steady bend, -1..1 of the kind's `bend_most`, + to the right; `pect`, `pamp` the side fins' stroke and effort; `k` the left and
right fin's push forward and half of both fins' push up; `x[0]` half of (left fin up less right fin up), `x[1]` the brake. The shark's and the seal's side fins do not row: theirs are 0.
The SURGE block carries the first swell train and the tide; its phase stands still while the time runs (a test holds it to the animals' own water).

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


## Finished, 25 Dec (after the VS Code reload of 01:15)

The builder of the evening had stopped in the middle of its last checks. Its working folder is `/tmp/claude-1000/s/881950641706/scratchpad/kelp-3/`.

**The ten-minute test.** At 23:59 one test failed: a garibaldi pressed 8 cm into a boulder. That was not in the running world. The world settles 240 ticks (4 s, `settle` in kelp.json) inside its build;
`base.World._forget()` then clears the counts but not the touch's `deepest`, so a fish that was dealt touching its boulder and pushed off while settling still shows as pressed in. A trace from 3.8 s to 4.3 s
found no press over 2 cm. The builder had already changed the test at 00:47 to count presses from the first second on; I ran it again: **8 passed** (282 s). After the first second the deepest press is 2.2 cm (a
rockfish), no middle line comes within 1.7 cm of the glass, nobody spent more than 0.05 % of the time on its side, and a step of the 101 animals takes 2.8 ms or less in a quarter of steps, 3.4 ms in the middle one, 6.1 ms at the 95th in 100 (the machine was busy; the 4 ms tick holds in the middle).

**The film** (`<workspace>/review/kelp-world/world.mp4`): both TVs side by side, 960 x 540 each, 15 frames a second, 20 s from the world's second 21, drawn in grey at full cost in two pieces
(`kelp_world_film film --at 21 --skip 0 --seconds 20 --fps 15 --budget 8`, then `--skip 13 --seconds 7`, joined). A second of it costs about 30 s of processor; the world's first 21 s cost 10 s to run.
Why 21 s and not 472 (the moment the evening's builder judged by): the code and numbers changed at 23:48, so 472 is now a quiet moment. `moments3.txt` (every half second for 14 minutes, on today's code) has the seal
crossing the left TV and coming into the right from 21 s, and the shark going from the right TV into the left from 776 s; 21 s needs almost no warm-up.

**Looking at it** (the rounds of this stage were used up at round 6; this is the look at the kept film, frames one second apart and crops of eight frames a fifth of a second apart):
- It lives. Left TV: a gopher rockfish holds on its boulder while a second rockfish turns beside it; small fish cross the lane behind the near column. Right TV: a garibaldi holds by its boulder at the near
  plant, perch hang among the far stems, rockfish come and go. The plants sway as one body. In the crops nothing snaps, slides or shivers: holds are held, turns are smooth. The two pieces join without a jump (the mean change from frame to frame is 1.9 to 2.0 grey levels on both sides of the seam at 13 s).
- Worst, beside the film: 1. **Nothing large is seen close.** The seal is in the left TV's picture by the count from the first second, but 7 m back and behind the near column (the count does not know that a plant hides); it shows only in the last second, a pale long shape 6.6 m back between the right TV's far plants.
  2. **The nearest fish are small.** The film's rockfish is a sixth of the width and glides across with its tail still; the largest here (the gopher) is about a fourteenth. That moment is in the world (round 5) but not in these 20 s.
  3. **Grey on grey.** Fish and a sixth of a million leaves are one grey; the small fish read only by moving. Only the look (colour, light through the blades) can part them.

**The count on the final code** (`encounters kelp 20 --seed=1 --md`, 25 Dec; kept as `<workspace>/assets/kelp/world/final-count-20min.txt`). South is the left TV, north the right.

| | left | right |
|---|---|---|
| an animal in the picture | 100 % | 100 % |
| one close to the glass | 75 % | 94 % |
| two kinds together | 44 % | 83 % |
| longest with only the shoal, or nothing | 0 s | 0 s |
| a rockfish in the picture | 90 % | 100 % |
| a garibaldi in the picture | 34 % | 99 % |
| the gopher rockfish in the picture | 21 % | 88 % |
| close visits of a rockfish, per 10 min | 24 | 19 |
| a garibaldi sees another off, seen, an hour | 9 | 33 |
| the shark: visits an hour, seconds each (middle) | 15, 20 s | 18, 6 s |
| the seal: visits an hour, seconds each (middle) | 6, 21 s | 6, 13 s |

Against the table above ("after", 24 Dec 18:27): the close share is a little lower on the left (82 to 75 %), higher on the right (86 to 94 %); the shark now comes into each TV 15 to 18 times an hour (6 and 18 before); the seal 6 an hour in each. The two counts are not quite alike: that one saw 32 m, this one (the platform's counter as it stands) 20.7 m.
The note's wish was the shark 3 to 6 passes an hour and "a seal now and then": the shark is now too often by the count, but the count does not know that plants hide, and most of its visits are 6 to 10 m back.
No numbers were turned after this count: the stage's rounds were used up.

## What is still wrong, plainly

- The encounter count's "in the picture" does not know that plants hide: the left TV's numbers for the seal and the shark are higher than what a viewer sees. A hidden-by-plants test (rays against the columns' bundles) is the next count to add.
- The seal and the shark pass mostly 6 to 10 m back. Their far crossings lie 30 m back over the ledge (round 6), and the near ones are rare: a viewer may wait a quarter of an hour for a close pass.
- The film's own moment (a big rockfish gliding across close, its tail still) happens, but not often enough to be in any 20 s you pick.
- The blacksmith darting at specks (0.8 a fish-minute) and the senorita (2.2) were left as they are; in grey they read as flicker. Judge again in colour.

## What the next stage should do first

1. Draw the world in its skins (the put-together stage): `kelp_look still --at T` already puts the animals in their meshes in the clothed forest. The grey film cannot judge the small fish.
2. Count with plants hiding before tuning the seal and the shark again.
3. Keep `settle` and the dealing as they are; if a test reads `felt.deepest`, clear it after the build (base.World does not).
