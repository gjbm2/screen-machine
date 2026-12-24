# home-reef, Run 2, stage "shapes": the anemone, the clownfish and the anemone's rock as shapes and skins

24 Dec. Four builders, one after the other, each alone (the third from 09:35, the fourth from 09:37, after the owner's corrections). Not committed (the keeper commits).

## Where the first builder stopped (found 09:15 by the second)

Cut off at about 07:50, no note. It left four files, all whole, and one round of pictures that nobody had looked at:

| File | What it is |
|---|---|
| `aquarium/tools/home_reef_anemone.py` | the anemone's mesh (`Crown`: every finger a closed tube along the motion's nine points; column, disc, mouth) and its one colour map |
| `aquarium/tools/home_reef_clownfish.py` | the clownfish from the reef's fish generator (called, not edited), cut into the parts the motion moves; round 1 used the reef's own recipe |
| `aquarium/tools/home_reef_rock.py` | a piece of live rock: the layout's ellipsoid made lumpy, with a painted map |
| `aquarium/tools/home_reef_shapes.py` | the rounds' pictures, the export for the engine, the keeper's contact picture |
| `<workspace>/assets/home-reef/shapes/round1-*.jpg` | round 1: hero sheet, anemone, fish, a piece of the TV. No rock sheet |

## The rounds of looking

Every sheet is in `<workspace>/assets/home-reef/shapes/` (not in the repo). The hero sheet is the film's twelve frames above ours, laid out the same
(the motion's world, seed 1, at the motion stage's four moments). The others are each thing beside the film frame or photograph of the same side.

### Round 1 (pictures by the first builder; looked at by the second)

`round1-hero.jpg`, `round1-anemone.jpg`, `round1-fish.jpg`, `round1-tv.jpg`.

The anemone, worst first:
1. **A shaving brush on a wine-glass stem.** Straight fat spikes fan out of a bare column that stands 5 cm clear of the rock. The film's is a soft
   mound sitting on its rock, no stem in sight, its lower fingers draped over the stone.
2. **The fingers are radishes.** The swelling takes a quarter of the finger and runs out into a sharp cone. The film's fingers are thin and even,
   with a short onion of a swelling four fifths of the way out and then a thin blunt nipple. A dark dot sat on every tip (the tip's last
   triangles were wound backwards).
3. **The rock is dough.** Smooth pillows with dimples and pink blotches. The film's rock is pale, craggy and full of sharp holes. (And the rocks
   stood 8 cm from where the scene file now has them, so the anemone was on the slope.)

The clownfish, worst first:
1. **The side fins are small narrow flaps.** Every photograph shows big round paddles with a black rim, a fifth of the fish long.
2. **The white is grey and the orange is brown.** The bands carry the scales' speckle; the photographs' white is clean and the orange is
   saturated, yellower on the face and belly. The middle band is a plain stripe: the real one pushes a rounded lobe forward along the flank.
3. **The belly fins are two long legs,** and the eye is a brown ring: the real eye reads as a black bead.

Changed for round 2 (the model, not its numbers):
- **A finger's form** from a close crop of the film (55:22, enlarged four times): thin shaft thinning to a waist, a pear of a swelling two thirds
  of the way out (abrupt below, widest low), running out above into a long thin nipple with a blunt end. One finger in five plain. The paint
  follows each finger's own swelling. Tips wound the right way.
- **The rock holds the anemone's foot:** a socket, the stone drawn up round the column to just under the disc's edge, so no stem stands clear.
  Rocks now come from the scene file's places (through the motion's frame), not from numbers here.
- **The rock is built of lumps** (fist-sized knobs with gaps between, sharp ridges, holes nearly everywhere), paler, with little crust.
- **The clownfish has its own recipe** on the reef generator: side fins as round paddles of the motion's own reach, the middle band's forward
  lobe, clean white laid over the scales' speckle instead of under it, deeper back and gold belly and face, a bigger dark eye, a shorter
  mouth, shorter broader belly fins.

**Who does the layout (third builder, 09:40).** The world stage's builder is at work beside this one and owns `aquarium/scene/home-reef.json`, `home_reef_sketch.py` and the
note's layout section, so putting the owner's correction (the screen is the tank's front glass) into those is that builder's. This stage takes every place from them
through the motion module and draws nothing in front of or round the glass.

**Found by the fourth builder (09:37), before round 2 was drawn: the crown's plan was wrong, not only its fingers.** Measured in the film's frames against its bigger
fish (taken as 8 cm): the crown is about 2.5 fish across and 1.5 tall; ours was nearly 4 across, a brush of 8 to 12 cm fingers standing on a 9 cm button. The film's
disc is wide, wavy, tipped forward down its rock; long fingers (6 to 8 cm) stand behind and at the sides and lean in; the front edge rolls over the stone under
an apron of short close stubs (2.5 to 4 cm); between the two is the hollow where the fish lies. That is also why a buried fish could not be seen (motion.md, 4a).
- New: `aquarium/service/world/home_reef_crown.py`, the crown's plan in one place (root, rest direction, length, thickness, pull upward, for each finger; and the disc
  as a surface). The mesh reads it. The motion's physics are untouched: `home_reef_shapes.Nem` is the motion's `Anemone` with these numbers put in.
- The mesh's disc and column follow that surface; the rock's socket is tipped the same way. Fingers short for their crown are drawn stubby, hardly swollen.

### Round 2 (fourth builder, 11:00)

`round2-hero.jpg`, `-anemone.jpg`, `-fish.jpg`, `-rock.jpg`, `-tv.jpg`. With the new plan the crown is the film's kind of thing: a mound with a hollow. The same motion model now puts bold fish
across the middle, half veiled (rows 1, 2 and 4), which rounds 1 to 6 of the motion stage never got. The gust still combs it flat.

Worst, the anemone: (1) every finger ends in a long needle, where the film's nipple is short, blunt and nearly as thick as the shaft, and its front stubs are plain; (2) one flat salmon from root to
tip, where the film goes from dark brown-red to orange to pink; (3) at the front the bare red cup of the column shows on the TV.
Worst, the fish: (1) the side fins are cut wedges, the real ones round paddles with a black rim all the way round; (2) a brown goggle round the eye; (3) the belly fins stand on stalks. Also a white
sliver in the mouth, a blurred edge between the last white band and the tail, a snout too pointed.
Worst, the rock: a crust of cobbles, smeared into pleats and a smooth dome under the anemone: a skin pushed in and out cannot be craggy. Wrong model.

Changed for round 3:
- Fingers: blunt, nipple 3.5 mm, the swelling lower and rounder, stubs plain, colour dark to orange to pink, a little thicker (shaft 5 mm). Joint springs set from the motion's own lean check:
  at half the first stiffness this crown leans 26, 41, 55, 77 degrees at 0, 3, 6, 30 cm/s, where the motion's approved crown leans 28, 43, 56, 75; it stands up again in 0.6 s (0.9 there, the film 0.8).
- The clownfish: round paddles (each ray ends on a circle that touches the root), a smaller eye without the goggle, broad belly fins, a blunter face, the last band's edge moved out onto the tail.
- **The rock is now a solid,** not a skin: distance to its surface from the bent ellipsoid, ribs, and round hollows of three sizes cut out; surface drawn off a grid (2.5 mm at the anemones, 4.5 mm
  behind). Its colour is kept a number a point, darkened by how closed in the point is. No stretched map any more.

### Round 3 (12:24)

`round3-*.jpg`. From here the pictures use the world stage's world (seed 1) and not the motion stage's: that world lays its crowns out with `home_reef_crown.py` from each anemone's own `crown_seed`, so
finger n of the mesh is finger n of the world. The hero sheet now stands comparison with the film: three fish in the hollow, nose down, across each other, half buried, the crown leaning in the gust.

Worst: (1) on the TV the anemone stands on a goblet: its column shows between the crown and the rock; (2) the rock is the moon: smooth, with round craters, where the film's is craggy, knobbed and
ribbed; (3) the fingers' tips are cut off flat on the short ones, the swellings too weak and too alike, the inner fingers violet. The fish: every fault of round 2 gone; a small hole at the lips.
Changed: a shoulder of the same stone up to the disc's edge; the rock's hollows bent out of round and crowded in places, knobs and two sizes of rib laid on, more ochre; rounded tips, swellings from
none to strong, warmer inner fingers; the snout closed.

### Round 4 (12:55)

`round4-*.jpg`. The fish: the snout is shut and every side holds up beside its photograph; its mouth is a long downturned line (a cartoon frown from the front). The fingers: rounded tips, swellings
that differ from one to the next; still one even orange where the film's go nearly black-brown between the shafts, and the bare disc shows pink between the front stubs.

Worst: (1) the rock is a sponge: smooth skin full of round pans with flat floors, greenish; (2) the column still shows on the TV: the stone under the front edge ends 1.3 cm short of it (the shoulder
was too narrow for a disc whose front edge stands 1.12 radii out), and the hollows ate into it; (3) roots too light, swellings a little small beside the film's left-hand fingers.

Changed for round 5: the hollows ragged at their own size, narrowing as they go in, fewer, none under a foot; a sharp crust of three finer sizes on the ribs; warmer cream; the shoulder 1.62 disc radii
wide; roots, disc and collar darker, the shaft reaching its orange three quarters of the way up; the fullest swelling 1.78 times the shaft (was 1.60); a shorter, flatter mouth.

### Round 5 (15:20)

`round5-*.jpg`. The rock now reads as live rock on the TV and in the 70 cm view; the goblet is gone, the crown sits on its stone; the shafts go dark between and the swellings show from life size; the
mouth is a fish's. Worst: (1) the shoulder round the anemone is a smooth dome where the rest is craggy; (2) a spot of stone comes up through the disc's front (where the rock's lumps dip, the cut let it
rise); (3) a pink sliver of the column's foot pokes out of the stone below the crown.
Changed for round 6: the lumps and hollows run right up to the crown; the cut under the disc never rises; the column narrows as it goes in and is 1.2 cm shorter; triangles with no size dropped at export.

### Round 6 (the last; 24 Dec, late afternoon)

`round6-*.jpg`, at the full quality of that drawing. The crown sits on craggy stone, the foot no longer shows, the fish holds up from every side. The first drawing of this round still had stone coming up
through the disc (7 mm at most: one term of the cut had the wrong sign); put right and drawn again under the same number: the stone is now 4 mm or more under the hero's disc everywhere.

## How to run it

From the repo root (each waits its turn at the processor; about two to eight minutes once it has it):

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes round 7 anemone fish rock tv hero      # a round of looking; `full` = the film's own frame size;
                                                                                                                 # SCENE_FILM_SS=1 in front: a third of the cost
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes export                                # every mesh, map and list below
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes contact 6                             # <workspace>/review/home-reef-shapes/shapes.jpg from a round's sheets

**Export again whenever `tanks[0].anemones` or its rocks change in the scene file, or a number in `home_reef_crown.py`:** the rocks are cut to the anemones' feet, and finger n of the mesh is finger n
of the world only while both have the same `crown_seed`, `fingers`, `disc` and `tilt`.

## What there is, in `<workspace>/assets/home-reef/`

Sizes as they stand (x, y, z in metres). The full list, with every vertex channel in words, is `home-reef-shapes.json`.

| Mesh | Size, m | Triangles | What it is |
|---|---|---|---|
| `SM_HomeReef_AnemoneA`, `B` | 0.19 x 0.17 x 0.13; 0.13 x 0.14 x 0.10 | 147,260; 72,060 | the whole animal at rest: 310 and 150 fingers of 241 points each, then column, disc and mouth |
| `SM_HomeReef_AnemoneFoot`, `_v1` | 0.12 x 0.10 x 0.09; 0.09 x 0.08 x 0.08 | 1,560 each | its column, disc and mouth alone, for an engine that draws the fingers as strands. Named as the scene file names it; the second look is `_v1` |
| `SM_HomeReef_Clown` | one length long (0.32 across the side fins, 0.53 tall with fins) | 41,416 | the clownfish, scaled by an instance to its length |
| `SM_HomeReef_RockA` .. `I` | 0.23 to 0.69 across | 54,000 to 304,000, 1.37 million in all | all nine rocks of the anemone tank, in the tank's own frame (they do not move). A holds the hero, B the second anemone |

Maps: `T_HomeReef_Anemone_BC` (both anemones and both feet), `T_HomeReef_Clown_BC`, `_N`, `_ORM` (2,312 texels a length: an 8 cm fish at the glass is 185 pixels long).
`home-reef-anemone-fingers.json`: for each finger its root, side vector, length, thickness, swelling, strip of the map and nine rest points.

What the motion needs of the vertices:
- **Anemone.** UV1.x the finger (-1: never moves), UV1.y how far along it (0 root .. 1 tip); colour r the distance from its middle line over 12 mm, g how far round, b its swelling over 1.25, a the part.
  A vertex is laid on the smooth line through the world's nine points: `home_reef_anemone.Crown.points()` is the exact rule.
- **Clownfish.** UV1.x the place along the spine, UV1.y the part (0 body, 1 eye, 2 back fin, 3 anal, 4 tail, 5 side fin, 6 belly fin); UV2 a side fin's ray and how far out; UV3 its side and face; colour as
  the reef's fish. The side fins' hinges (root, axis, where they point at rest) are in the list. `home_reef_clownfish.Fish.posed()` is the exact rule.
- **Rocks.** Vertex colour: its colour, written as sRGB bytes (the engine reads vertex colours as linear, so the material must undo it); alpha: how open the point lies to the light, to multiply the soft light by.
  UV0 and UV1 are metres, for a tiled fine rock map laid on by place.
- **Where a shrimp stands:** the finished stone leaves the scene file's ellipsoids by 2 to 3 cm in most places, 5 at the most, and by up to 7.5 cm at the hero's shoulder (built up to
  meet its disc). `stations` in the list gives the true point and the way the stone faces for each of the scene file's five.

## Still wrong

1. **The fingers have no light in them.** The film's glow at the edges and go nearly black between the shafts; ours are drawn matt, with no shadow. That drawing cannot show either: it is the skin's job in the engine
   (light through the flesh, real shadow), and the first thing to check there.
2. **The crown is more even than the film's.** Its fingers cross each other less, and the film's stand in tufts with gaps and long arches over the hollow. Seen from the front the short ones on the edge are a little too many alike.
3. **The rock close to is still soft between its holes.** The grid is 2.5 mm: under 10 cm from the glass it needs the fine tiled rock map in the material (grit, white coralline specks, a little plum crust).
   From life size it reads as live rock. The rock is all one colour family: the film's lower stone is browner.
4. **The fish's eye and lips are painted,** not modelled as wet: a highlight in the engine is needed. Its fins do not let light through yet.
5. A strip of stone about 2 cm wide right under each crown's front edge is smooth where the rest is craggy (the cut that keeps the stone under the disc).
6. `SM_HomeReef_AnemoneFoot.glb` says `ok: false` in the list: 2 % of its faces lie more than a right angle from their smoothed normals, in the folds of the collar, which stand in the stone. Nothing to see.
7. Not built here: tang, cleaner shrimp, seahorses, mandarin, and the right tank's set. The first test needs none of them.

## What the next stage does first

1. Import A's foot, the clownfish, rocks A to I and the maps; give the fingers their skin (light through flesh, warm from behind; dark roots) and look at the crown with real shadow beside the film's 55:22 frame.
2. Lay a tiled fine rock map on the stones by UV0 / UV1, multiply the soft light by the vertex alpha.
3. The scene file's mesh names must become full paths (`/Game/Aquarium/HomeReef/...`, keeper.md 11:15).
4. 1.37 million triangles of rock want Nanite, or a coarser `step` for the back ones (`home_reef_shapes.rocks` and `other_rocks`).
