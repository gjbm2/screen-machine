# home-reef, Run 2, stage "shapes": the anemone, the clownfish and the anemone's rock as shapes and skins

24 Dec. Five builders, one after the other, each alone. The keeper commits.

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

### Round 7 (24 Dec, 20:55; the fifth builder: the four animals that had no mesh, and the keeper's points of 19:35)

`round7-tang.jpg`, `-mandarin.jpg`, `-shrimp.jpg`, `-seahorse.jpg`: each beside four photographs of the same sides. `round7-cast.jpg`: the whole cast at the TV's own pixels, 5 cm and 55 cm behind the glass.
All four read as their animals at the first look. Worst: tang, (1) the body a lens where the real one is a tall disc, (2) boxy fins, (3) the knife too small. Mandarin, (1) too slim, (2) blobs where the
real one has bands of one width that turn together and close into rings, (3) a face without its lines. Seahorse, (1) smooth where the real one has thorns at every crossing of ring and ridge, (2) a big light eye,
(3) lines too strong. Shrimp, (1) legs too thick and straight, (2) the snout's spike too long, (3) a pale body.
Changed: the tang's outline and fins traced again point by point; the mandarin's drawing made as the contour lines of a smooth land (a new rule, not new numbers), its body deeper; thorns, crown and eye of the
seahorse; the shrimp's legs thin with a high knee, its tail fan's white corners.

### Round 8 (21:05; `round8-*.jpg`)
The mandarin's bands, rings and dotted gill are now the photographs' kind of drawing; the seahorse and the shrimp hold up from every side. Worst: (1) the tang's forehead is a straight slope and its snout a
long cone, where the real one rises steeply right in front of the eye; (2) the mandarin's head runs to a point, its eyes too low; (3) the spots on the mandarin's fins stand in rows.
Changed: the tang's forehead and eye, its side fin a tenth longer; a blunt head with the eyes on top, a darker rust and olive; fewer, uneven spots.

### Round 9 and 10 (22:16 and 22:57; `round9-tang.jpg`, `round10-mandarin.jpg`, `round8-rock.jpg`, `round9-right.jpg`)
The tang's profile and the mandarin's head are now the photographs'. The rock (keeper's points 1 and 2) reads as live rock: pale crust above, browner and greener low down, a little plum, sharp holes and grit between
them right up to the crowns. The right tank stands as a whole: fans, weed, five seahorses of three colours, the mandarin on the sand. Worst there: (1) the orange seahorse holds on to nothing: the scene file's
perch is a weed stem that nobody had made; (2) the fans' polyps make candy-cane stripes; (3) the stones are lit very white in this drawing. Changed: a tougher blade through every perch in the weed; polyps smaller and half as pale.

The hero sheet in grey (`../world/r7-sheet.jpg`) showed that the uneven crown (keeper's point 3) had buried the fish. The crown's plan was changed for that: world.md, last section. All the crowns, feet and stones follow it.

## How to run it

From the repo root (each waits its turn at the processor; once it has it: an animal's sheet 15 to 30 s, a whole tank 1 to 3 minutes, the hero sheet 40 s, the export 5 to 10 minutes):

    SCENE_FILM_SS=1 aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes round 12 hero tv rock tang mandarin shrimp seahorse cast left right
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes export        # every mesh, map and list below
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes contact       # <workspace>/review/home-reef-shapes/shapes.jpg from the newest sheet of each kind
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_fish                 # what each fish's outline and side fin measure, beside the scene file's numbers

| File | What |
|---|---|
| `home_reef_anemone.py`, `home_reef_rock.py` | the crowns and feet; the stones, cut to the feet |
| `home_reef_fish.py` (and `home_reef_clownfish.py`, the clownfish's recipe) | the three fish: outlines and paint only. Mesh, maps, movement and material are the platform's (`scene_fish.py`) |
| `home_reef_shrimp.py`, `home_reef_seahorse.py` | `.posed(metres, ...the record's fields)` is the exact rule for the engine's shader |
| `home_reef_garden.py` | fans, weed, coral heads, each grown from its own row of the scene file |
| `home_reef_shapes.py` | the sheets, the export, the keeper's picture |

**Export again whenever an anemone, stone, perch or plant changes in the scene file, or a number in `home_reef_crown.py`:** the stones are cut to the anemones' feet, a twig or blade goes through every perch, and
finger n of the mesh is finger n of the world only while both have the same `crown_seed`, `fingers`, `disc` and `tilt`. **A process that has begun keeps the recipe it began with:** do not edit a recipe while a sheet waits.

## What there is, in `<workspace>/assets/home-reef/` (exported 24 Dec, 23:54)

37 meshes, 10 maps; `home-reef.json` is the platform's list for the importer (`scene_glb.write_spec`), `home-reef-shapes.json` has every vertex channel, hinge and size in words.

| Mesh | Size as it stands, m (x, y, z) | Triangles | What it is |
|---|---|---|---|
| `SM_HomeReef_AnemoneA`, `B` | .20 x .18 x .14; .12 x .15 x .10 | 147,260; 72,060 | the whole animal at rest: 310 and 150 fingers of 241 points, column, disc, mouth |
| `SM_HomeReef_AnemoneFoot`, `_v1` | .12 x .10 x .09; .09 x .08 x .08 | 1,560 each | column, disc and mouth alone, for an engine that draws the fingers as strands (the scene file names these) |
| `SM_HomeReef_Clown`, `Tang`, `Mandarin` | one length long; .53, .74, .61 tall with fins | 41,416; 41,416; 49,164 (and two lighter levels in the tool) | scaled by an instance to its length |
| `SM_HomeReef_Shrimp` | one length long; feelers 2.6 across | 54,452 | the ground is .30 below its origin |
| `SM_HomeReef_Seahorse`, `_v1`, `_v2` | one length: .65 high as it holds on | 229,136 each | one soft skin; yellow, olive brown, orange red |
| `SM_HomeReef_FanA` .. `D` | .39 x .59 to .15 x .37 | 22,000 to 90,560 | sea fans, a twig through every perch on them |
| `SM_HomeReef_WeedA` .. `C` | .17 to .30 high | 21,000 each | ribbon weed; a tougher blade through each perch in it |
| `SM_HomeReef_Torch`, `Hammer`, `Polyps`, `Stagshorn` | .10 to .21 across | 42,664; 42,664; 80,464; 78,260 | the anemone tank's coral heads |
| `SM_HomeReef_RockA` .. `I`, `RubbleA` .. `F` | .23 to .69; .29 to .71 | 1.79 million; 0.88 million | the stones of the left and the right tank |

Stones, fans, weed and heads stand in their tank's own frame and are placed as they are. Maps: `T_HomeReef_Anemone_BC`; `_BC`, `_N`, `_ORM` for each of the three fish.

What the motion needs of the vertices:
- **Anemone.** UV1.x the finger (-1: never moves), UV1.y how far along it; colour r the distance from its middle line over 12 mm, g how far round, b its swelling over 1.25, a the part. `home_reef_anemone.Crown.points()`.
- **Fish.** `scene_fish.py`'s channels (handover/platform/fish-drawing.md): UV1 x along the spine, y the part; UV2 x out along a side fin, y its side. Hinges in `home-reef.json`, `numbers.fish`. Moved by `fins_move.hlsl`.
- **Shrimp.** UV1 x along its limb, 0 the hip .. 1 the tip, y the part (0 shell, 1 eye, 2 walking leg, 3 long feeler, 4 short feeler, 5 cleaning arm, 6 swimming leg, 7 tail fan, 8 mouth leg); UV2 x its side, y which of its
  kind. Feelers hinge at (.026, .066, -.35) lengths; the feet stay on the ground .30 under the origin while the body rocks. `home_reef_shrimp.Shrimp.posed()`.
- **Seahorse.** UV1 x its place along the middle line, lips 0 to tail tip 1.12, y the part (0 skin, 1 eye, 2 back fin, 3 side fin, 4 anal fin); UV2 across and out from that line; UV3 along it. Nothing hinges: the whole skin follows
  one bending line made from the record's curl, bow, head and snap. `home_reef_seahorse.Line` and `Horse.posed()`.
- **Fans, weed, heads.** UV1 x how far it goes with the water (0 its foot), y its own number for being out of step. The sway itself is the engine's to do; the world holds perches still, so keep it under a centimetre at a perch.
- **Stones.** Vertex colour: its colour as sRGB bytes; alpha: how open the point lies to the light. UV0, UV1 metres, for a tiled fine rock map.
- **Where a shrimp stands:** `stations` in the list gives the true point of the finished stone and the way it faces, for each of the scene file's.

## Still wrong

1. **No light in the flesh.** These drawings are matt with no shadow. The film's fingers glow at the edges and go nearly black between; fins let light through; eyes are wet. That is the skin's job in the engine, and the first thing to look at there.
2. **The stones are soft closer than about 10 cm** (their grid is 2.5 to 4.5 mm): they need the tiled fine rock map.
3. **The mandarin is a little brighter and cleaner than a real one,** its body a plain tube toward the tail.
4. **The tang's side fins are plain fans;** a real one's are thinner and ragged at the edge.
5. **A seahorse seen from straight in front is not a photograph's:** its trunk is a little narrow, its skin has none of the small ragged threads some have.
6. `ok: false` stands beside most stones and one foot in the list: 3 to 4 % of their faces lie across their smoothed normals, inside holes. Nothing to see in any drawing.
7. 2.7 million triangles of stone want Nanite.

## What the next stage does first

1. Import by `home-reef.json`; the fish by the platform's fish material; the anemone's fingers as strands from the SHAPE message on `AnemoneFoot`; shrimp and seahorse with a small vertex shader each from `posed()`.
2. Look at the crown with light through it beside the film's 55:22 frame before anything else.
3. A tiled fine rock map by UV0/UV1; the soft light times the vertex alpha.

## The fifth builder (25 Dec, 02:27)

No new round: the hero's and every other thing's rounds are used up, and the export (24 Dec, 23:54) stands. The keeper's contact picture was out of date (16:24) and is made again from the newest sheet of each kind:
`<workspace>/review/home-reef-shapes/shapes.jpg` (2560 x 11565), with `aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_shapes contact`. Looked at whole and in three parts.

What is still wrong, seen there and on `round10-hero.jpg` beside the film:
1. **The fingers are thicker, straighter and stand more upright and packed** than the film's, which are thinner, pinker and curl and lie across each other; ours are a darker red-brown.
2. **The smooth patch of stone where each crown sits** (keeper's point 2) still shows in the rock's close crops as a grey disc; under the crown it is hidden, from the front at the TV's size it is not seen.
3. **The clownfish carry a dark outline** in the drawing at the film's framing; the rock there is whiter than the film's.
The tang, mandarin, shrimp and seahorse each hold up beside their photographs at the first look (round 7 to 10's points stand as written above).
