# Goldfish, Run 5, stage "mend": the fins, the face, the calico, the hour again

Started 25 Dec, 06:00. What the last builder listed as still seen (shapes.md, world.md, the keeper), first one first:
1. The fins smaller, crisper and stiffer-looking than the film's: from behind the fans are narrow blades, the side and belly fins blunt legs.
2. Face on and three-quarter on, the snout a smooth white beak; the film's face is blunt, round and lumpy with a small O mouth.
3. The calico's patches hard, like a camouflage print.
4. The outline faceted close up.
5. The hour's count (goldfish_encounters, four seeds) again after the arch fix.

Scratch folder: `/tmp/claude-1000/s/881950641706/scratchpad/goldfish-5/` (rounds' sheets `mN_*.jpg`).

## What was wrong, found in the code

- **The fans from behind.** In `goldfish_move.hlsl` each fan was a tent: the lateral offset of a point was `r * (.06 + .88 low^1.2)`, a function of the ray only. So every
  ray of one fan lay in a plane that contains the backward axis, and the fan's outline has a deep fork: from behind each lobe projected to a thin strip, upper strip at the
  middle, lower one out to the side. The film's fans flare outward along their whole length (photographs 5 and 8 of `photos_hero.jpg`: a butterfly from above) and are
  seen broadside from behind. The pushing plates in `goldfish_body._tail` already open outward by `FLARE` 18 degrees; the drawing did not. Changed the model: the lateral
  offset is now `(r * (.06 + HANG_OUT low^1.2) + a * FLARE_OUT) * (.35 + .65 open)`, `a` the point's distance back along the tail line, so every ray opens outward as it goes
  back (26 degrees) and the lower ones hang out (`HANG_OUT` .45). The two numbers live once in `goldfish_body.py` and go to the shader as `Hang.z`, `Hang.w`. The same
  formula is in the shader, `goldfish_motion.Ryukin.fan` (what `goldfish_fish check` compares the drawn fans with) and `goldfish_body._cloth` (where the cloth's points sit).
  The normals get the butterfly's own slopes. The lower rays are no longer shortened (the old `(1 - .2 low)`).
- **The fans' size.** Their outline (`EDGE` in `goldfish_fish.py`) is longer: both lobes about 15 % longer, the fork shallower; the lower lobe now reaches the belly's
  level, as at 5:08 and 5:09. The plates that push the water are as they were: the movement was judged good beside the film, and the cloth is drawn.
- **The comb.** The shared `_fin_skin` (assets_fish_shape, not edited) makes each ray brighter by a third and, through scene_fish's `_clearer`, opaque where the fin is
  clear: lines of a comb. `soft_rays` in `goldfish_fish.py` takes that back on this fish's fins (the generator's top, side and belly fins are now built in `own_parts` for
  it, by the generator's own `parts`): rays keep a quarter of their opacity and none of their brightness, relief halved. The clear edge starts nearer the root on every fin.
- **The belly fins** were rounded paddles standing 24 degrees off the body: now pointed, trailing, 34 degrees.
- **The face.** The front of the head was narrow (half width .062 to .145 over the first sixth), so face on it was a ridge; now .070 to .168. The muzzle stands out half as far;
  the crown, forehead and cheeks are twice as lumpy; the eye is a tenth larger and stands out further.
- **The calico.** Patches now fade over a scale or two, with a second finer noise breaking their edges and a paler halo; the black flecks are softer.

## Rounds of looking

Each round: `goldfish_fish check`, `beside` (the film's six sides above ours: 5:08, 5:09, 5:48, 5:50.4, 5:01.6, 5:13.6), `sheet` (ten views), and in round 2 on `looks`
(the five paints). Sheets in the scratch folder: `m1_beside.jpg`, `m1_sheet.jpg`, `m2_*`, ... The last builder's `h6_beside.jpg` is the "before".

**Round 1** (`m1_*`; check: drawn fans within 1.08 mm of the reference). From behind the fans are now broad, seen face on, as the film's (5:01.6, 5:13.6), and from
above they open out like the old plate's; from the side the tail is as tall as the body, its lower lobe down at the belly. The rays read as faint lines. Worst three:
1. The fans' UPPER lobes flare out too: face on they stand up as two ears either side of the top fin, and from behind each fan is widest at its top. In the film the
   upper edges stay together behind the top fin and the fans widen as they go down. The kind of shape was wrong (every ray flared alike): now the flare grows with
   how low the ray is (`FLARE_OUT * low`, the lowest ray 30 degrees, the upper edge none), in the shader, `Ryukin.fan`, `_cloth` and the move check alike; the
   normals get the new slope.
2. Face on, a crest runs from the crown to the mouth: the back's tent (the shared cross-section's `ridge`) carries on into the head. The film's forehead is broad and
   round. Now `Egg.surf` fills the head out near its top line (`.045 (sqrt(side) - side)`, the head only), which rounds the crest and leaves the mirror line in place.
3. The belly fins hang straight down like two legs, solid orange; the film's are clear and splayed. Clearer (`clear` .55 at the root to .17 at the edge).

**Round 2** (`m2_*`). From behind the fans now hang out and down with their upper edges together behind the top fin (beside 5:01.6 and 5:13.6, the nearest yet);
straight face on the tail hides behind the body and only the lower lobes show at its sides, as in the film; from the side the tail is as tall as the body. The rays
are faint lines in a clear sheet (the clear edge is drawn in dots here; the engine smooths them). The crest on the head is rounder, but face on the head still stands
forward of the hump as a red muzzle with the mouth on its end, the film's a blunter face. Worst three:
1. The calico (`m2_looks`, row 3): the patches' rims are soft now, but each patch is still a smooth blob of one flat orange: camouflage. The photograph's (photos_hero
   1, ryukin_010) break up scale by scale, with pale scales inside and deep ones at the edge. Changed: each scale goes its own way at a patch's edge (`scales` .55),
   and inside a patch some scales are pale peach and some deeper.
2. A hard upright line on every paint where the scales begin (x .42 to .5: scale rims, silver, the gold's dark rims), plainest on the gold fish. Spread over .30 to .52.
3. The belly fins still hang nearly straight down face on; the film's splay out. 34 to 50 degrees off the body.
And the faceting, looked at in the card clip at 6 s (`clipf6.png`): both fish's outlines are polygons. `goldfish_film real` drew every fish under 330 px from the
mesh's second level (13,348 triangles), which is most of them at the card's 55 cm crop. Now under 120 px only. In Unreal the fish is Nanite at full detail.

**Round 3** (`m3_looks.jpg`, `m3_beside.jpg`, and `m3_real.jpg`: 12 stills of the painted fish in the real left tank at the card's crop, drawn by
`goldfish_film real` with the new level threshold). Face on the head is now a blunt round face with a small O mouth and white cheeks (5:48 and 5:50.4 beside it);
three-quarter it is still a little longer in the snout than the film's. The calico (looks row 3, and every still of `m3_real`) breaks up scale by scale, its patches
soft-edged, pale inside, with a few dark flecks: no longer a print. The line where the scales begin is gone on all five paints. The belly fins splay. In the tank the
outlines are round at the TV's size: the faceting was the film tool's level choice, now right. Worst three:
1. The top fin: its tallest ray is its first, and it slopes away backwards like a blade; the film's (5:08, 5:09) is tallest in the middle and runs back over the
   tail's root, a sail as broad as the back. Changed the model of its outline (round 4): the margin peaks at a third of the way back (.775 above the mid-line, was .715
   at the front) and the last rays reach back past the tail's root (1.10, was 1.05).
2. The fins' clear edges are drawn here as a stipple of dots (the offline drawing's alpha dither): at the TV's size they read as a fuzzy fringe. Not the fish's
   shape: in the engine the material is translucent and smooth. Left.
3. The red fish's white cheek has a hard upper edge face on, and the throat is whiter than the film's (pinkish orange). Left: a paint detail a viewer sees only
   face on and close; for the engine stage to look at again in the first still.

**Round 4** (`m4_beside.jpg`; check: fans within 1.08 mm, ok). The top fin is now a sail as broad as the back, tallest a third of the way along, its last rays over
the tail's root, beside 5:08 and 5:09 the same kind of fin; face on and from behind it stands up between the fans as the film's does. No difference left that a viewer
would see first on the shapes: the rounds stop here. What is still different, smallest last:
1. From the side the tail stands up and back like a flag; the film's upper lobe hangs out behind and its lower lobe droops below the belly more. Its lobes in the
   film are bent by the water as it rows; ours are bent only by the cloth's own numbers. To look at again in the engine's first moving film, beside 5:08.
2. The fins' clear edges are dots in this drawing (the offline alpha); in the engine, a smooth veil. To judge in the engine's first still.
3. The red fish's white cheek has a hard upper edge face on, and its throat is whiter than the film's pinkish orange.

## The export, the hour, the tests

**The export** (25 Dec, after round 4): `goldfish_props export` alone in its job, 11 min 36 s, 1.49 GB at its peak. The fish (28,168 points; 53,364 / 13,348 /
2,716 triangles in its three levels), its four paints, and both tanks' sets are in `<workspace>/assets/goldfish/` with `goldfish.json` and `shapes.json`; then
`goldfish_engine record` and `moments` add the shells and the poses (together.md). The two stone meshes have 3,482 and 4,130 triangles of no size (the shared
mesh maker's notes, unchanged since Run 4).

**The tests** (after round 4, the export and the Sail packing): `test_goldfish.py`, which runs the shared scene tests for this view too, 16 passed in 84 s.
The cost: a tick with its message 1.87 ms at the middle, 95 in 100 under 3.15, worst 6.63 (one tick on a shared machine; `scene.ms` 6.0 is the middle's
limit and is not loosened); a step of 9 fish 1.18 ms at the middle.

## How to run

    CPU="aquarium/tools/builder_cpu.sh python -m"
    $CPU aquarium.tools.goldfish_fish check                  # the drawn fans beside the pieces that push (must be ok: 1.08 mm today)
    $CPU aquarium.tools.goldfish_fish beside OUT.jpg         # the film's six sides above ours
    $CPU aquarium.tools.goldfish_fish looks OUT.jpg          # the five paints, three sides each
    $CPU aquarium.tools.goldfish_film real TAKE.npz OUT.jpg LEFT X Y WIDE T0 SECONDS PIXELS FPS --still=FILE      # the painted fish in the real tank
    $CPU aquarium.tools.goldfish_props export                # the meshes and maps where bring() reads them: alone in its job (11.6 min, 1.49 GB)
    $CPU aquarium.tools.goldfish_engine record               # then the shells and the poses (together.md)
    $CPU pytest -q -s -p no:cacheprovider aquarium/service/tests/test_goldfish.py
    $CPU aquarium.tools.goldfish_encounters piece OUT.json 15 --seed=N       # four seeds; then: python -m aquarium.tools.goldfish_encounters table a1.json ...

## What changed, file by file

- `aquarium/tools/goldfish_fish.py`: the fans' outline (`EDGE`) longer; `soft_rays` (the generator's comb taken back); the top, side and belly fins built here
  through `soft_rays`; the top fin's outline (round 4); the belly fins pointed and splayed; the head's width at the front, the crest rounded (`Egg.surf`),
  muzzle, cheeks, crown and eye; the paints' scale lines softened; the calico scale by scale; `OWN_IN` and `Mover.own` carry the sail in `Top.w` (together.md).
- `aquarium/unreal/Shaders/goldfish_move.hlsl`: the fans a butterfly (`Hang.z` the lower rays hang out, `Hang.w` they open outward as they go back, both
  growing with how low the ray is); the sail read from `Top.w`.
- `aquarium/service/world/goldfish_body.py`: `HANG_OUT`, `FLARE_OUT`, and `_cloth` with the same butterfly. The pushing plates are unchanged.
- `aquarium/tools/goldfish_motion.py`: `Ryukin.fan` with the same butterfly (what `check` compares the drawing with).
- `aquarium/tools/goldfish_film.py`: `real` draws a fish from the mesh's first level unless it is under 120 pixels (was 330): the faceting.

## What is still wrong

1. From the side the tail stands up and back like a flag; the film's lobes hang and droop more as it rows.
2. Offline the fins' clear edges are dots; the engine has to make them a smooth veil (first still).
3. The red fish's white cheek has a hard upper edge face on; its throat is whiter than the film's pinkish orange.
4. The physics plates were left as they were: the drawn fans are about 15 % longer than the plates that push. The movement was judged good beside the film
   before, and `goldfish_fish check` (how the drawn fan moves beside the plates' movement) still passes at 1.08 mm. If the engine's film shows the
   tail rowing too weakly for its size, the plates are the place to look.

## Next

The engine (goldfish.md, "Next: in the engine"). On the first still: the fins' veil, the cheek, the calico at the TV's size.

## The hour's count again, after the arch fix (25 Dec)

`goldfish_encounters piece` with seeds 1 to 4, 15 minutes each (84 to 89 s of processor a piece), then `table`: files `a1.json` .. `a4.json` in the scratch
folder. Every row the same as the count of 24 Dec 23:34 in world.md (the same seeds: the world is deterministic, and the fix changed only who is asked to go
through an arch), except that the right TV's arch row now reads what it is: 0 %, 900 s without (a whole piece), the stone tank having no arch.

| What | Left TV | longest without, s | Right TV | longest without, s |
|---|---|---|---|---|
| an animal in the picture | 100% | | 100% | |
| one close to the glass | 83% | | 82% | |
| one nose-down at the gravel | 95% | 18 | 91% | 20 |
| ... within 25 cm of the glass | 76% | 42 | 80% | 37 |
| a face at the front glass | 19% | 68 | 18% | 77 |
| one waddling somewhere | 67% | 12 | 57% | 17 |
| one in the upper half | 62% | 125 | 60% | 116 |
| one at the surface | 14% | 215 | 12% | 340 |
| one going through the arch | 16% | 195 | 0% | 900 |
| longest with nothing going anywhere, s | 6 | | 10 | |

All the fish: browsing 44 %, lower third 71 %, upper half 18 %; nose while browsing -31 degrees in the middle; a browse 17 to 19 s in the middle; per fish in ten
minutes noses the glass 5.9 times, through the arch .8, breathes at the surface 1.0, gives way 1.4.
