# Terrarium, stage "shapes" (Run 2, 24 Dec 2026)

**From the keeper, 24 Dec, 15:33: read `keeper.md` beside this file before you go on.** In short: the tip over the log takes about 4 s, not 1.5; it ends lying with its shell on the log; the head looks about; the swimmer turns back in the shallows.

Two builders, one after the other (the PC was restarted at 19:25). Made: the river turtle (the hero) as one soft skin; the emerald tree boa; the whole set of both tanks: log, ground, leaf litter,
limbs and roots, rocks, the wet wall round three sides, plants and moss; the silver dollar and the tetra (on the shared fish tool); the dart frog as one soft skin. The water is the shell's: no still here draws any.
Pictures: `<workspace>/assets/terrarium/shapes/`.

## What is here

| file | what it does |
|---|---|
| `aquarium/tools/terrarium_turtle.py` | the turtle's shape: `build()` (every point in its own part's coordinates), `pose()` (the whole animal from what the motion model gives), `of_trace()` (a frame of a motion run) |
| `aquarium/tools/terrarium_turtle_skin.py` | `maps(n)`: colour, relief in metres, roughness, one 2 x 2 sheet |
| `aquarium/tools/terrarium_wood.py` | `log(n)`: the motion model's six capsules melted into one trunk; its own skin (scanned wood, Poly Haven, CC0) |
| `aquarium/tools/terrarium_ground.py` | `ground(screen, n)`: 0 the mud bank, 1 the sand beach; heights are the scene file's |
| `aquarium/tools/terrarium_litter.py` | `litter(screen)`: leaves and stones that lie on the ground |
| `aquarium/tools/terrarium_plants.py` | `plants(screen)`: philodendron, monstera, velvet leaf, fig, ferns, fittonia and creeper, as single sheets on one map; where each stands is the scene file's (`plants`, `hangs`, `low`, `creeper`) |
| `aquarium/tools/terrarium_rest.py` | `limbs`, `rocks`, `wall` (the peat wall round three sides), `moss`: built from the scene file's solids |
| `aquarium/tools/terrarium_boa.py` | the boa: `build()`, `pose(m, line, thick, at, axes)` from what the world sends, `maps(n)` |
| `aquarium/tools/terrarium_fish.py` | silver dollar and tetra, two looks each, as recipes for the shared `scene_fish.py` |
| `aquarium/tools/terrarium_frog.py` | the dart frog: `build()`, `pose(m, reach, crouch)`, `colours(m, look)` |
| `aquarium/tools/terrarium_draw.py` | the stills: a z-buffer with maps, one lamp with a soft shadow, sky light with occlusion, gloss |
| `aquarium/tools/terrarium_shapes.py` | the sheets of the rounds, through the real pane (`tv(crop, screen)`) |
| `aquarium/tools/terrarium_export.py` | the glbs and the maps |

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_shapes OUT turtle head boa wood ground glass     # OUT-turtle.jpg ...: 1 to 4 minutes each
    aquarium/tools/builder_cpu.sh env SCENE_FILM_SS=1 python -m aquarium.tools.terrarium_shapes OUT set leaves         # both tanks whole; parts of them close (single size: it needs the memory)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_fish OUT.jpg                      # and terrarium_frog OUT.jpg
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_export                            # glbs and maps; then: terrarium_fish export; terrarium_frog export
    python -m aquarium.tools.terrarium_shapes contact                                                  # the keeper's picture, cut from the last sheets

(`PYTHONPATH=.`, repo root.)

## The turtle: one mesh, posed by one function

45,000-odd points with no bones. Every point carries the place it has in its own part, and `terrarium_turtle.pose()` builds the animal from exactly what the world sends
(`of_record()` reads the record). **`pose()` is the shader to write in Run 3**, line for line; the still renderer and the engine must agree with it. What each part needs is in the glb:

| UV2.v (part) | UV1.u, UV1.v, UV2.u | how it moves |
|---|---|---|
| 0 shell (with rim, lower shell, tail, soft body between the shells) | 0 | rigid with the body |
| 1 front left, 2 front right, 3 hind left, 4 hind right | along 0..3, across, thick | a tube bent over three bones. along 0 hip, 1 elbow or knee, 2 wrist or ankle, 2..3 the foot. Both joints are ball joints; the elbow bends in the plane of hip and ankle. Across is squeezed by the web's spread from the wrist outward |
| 5 neck | along 0..1, right, up | a cubic curve from inside the shell to the head's back |
| 6 head (with nose, eyes, barbels) | right, up, forward | rigid at the neck's end, facing `look` |

UV3 and UV4.u are the **anchor**: where that point of skin would be if it belonged to the shell; UV4.v is `stay`, 1 at the skin's edge under the shell and 0 a third of the way down a limb.
The last line of the shader is `point = anchor * stay + posed * (1 - stay)`. That is what makes legs and neck one skin with the body: it stretches and folds between the two, with no seam and no rigid piece.

Each foot is a frame the world works out (`Turtles._ways`, `_feet`), not an angle: the ankle's place, the way its toes point, the way its sole faces. It is what keeps feet out of wood and ground.

Hinge places in shell lengths, x right, y up, z to the tail: hips (`M.HIP`) (-.27, -.075, -.31), (.27, -.075, -.31), (-.25, -.075, .33), (.25, -.075, .33), the leg starting .11 further in and .07 nearer the middle;
legs .36 and .40 long; the neck's root (0, -.048, -.31). Colour r is 1 on horn, g is 1 on the eyeballs (gloss). The world sends `lids` (0 open .. 1 shut): the shader brings the skin over the eyeball
(mix the eyeball's colour to the skin's, from above and below); the mesh has no lid of its own. The jaw does not open.

## The boa: one mesh along the line the world sends

SHAPE row 0 is 64 points from tail to snout with half thicknesses; the record is the head's place and turn. `terrarium_boa.pose()` is the shader. UV1 = (share of the length, angle round it: 0 the belly's
middle, pi the back) on the body, (right, up) in head lengths on the head; UV2 = (tail-ward, part: 0 body, 1 head, 2 eyes). The body's v on its map is metres of body / .45 and repeats.
Which way its back faces is worked out from the line's own bends (`backs`): away from the inside of every loop, a little toward up.

## The fish and the frog

Dollars and tetras are the shared tool's (`docs`: `aquarium/handover/platform/fish-drawing.md`): their rows for the engine are in `<workspace>/assets/terrarium/fish-rows.json`.

The frog is one skin over eleven bones: 0 body; then for each side thigh, shank, foot, upper arm, forearm with the hand. Every point follows two bones by its share; where the bones are comes from two numbers of the
record, `amp` (0 sits .. 1 legs straight in the air) and `bend` (crouch), through `skeleton()`, a few two-bone reaches. `pose()` is the shader. Colour is on the points, not on a map.
UV0 = (first bone, second bone), UV1 = (share of the second, eyeball), UV2 = (made x, y), UV3 = (made z, roughness): the place as it was made, body lengths.

## The meshes

| `SM_Terrarium_` | triangles | size, m (x, y, z) | maps `T_Terrarium_` | vertex data |
|---|---|---|---|---|
| `Turtle` | 92,656 | in shell lengths: .97 x .45 x 1.40 (neck out); shells are .30 to .36 m | `Turtle`, 4096 square | UV2 to UV4 and colour: the table above |
| `Boa` | 47,056 | 1.5 m along its line; as it hangs .32 x .18 x .20 | `Boa`, 2048 | UV1, UV2: above |
| `Frog` | 67,984 | in body lengths; bodies .036 to .045 m | none: colour on the points | UV0 to UV3: above |
| `SilverDollar_*`, `Tetra_*` | the shared tool's | in body lengths; .10 to .14 m, .05 to .06 m | the shared tool's, 2 looks each | the shared tool's (`fish-rows.json`) |
| `Log` | 185,011 | 1.39 x .93 x .49, prongs and shoulder with it | `Log` | none: still |
| `Ground_South`, `Ground_North` | 91,300 each | 1.65 x .85 x .95 | the same names, 3072 x 2458 | none |
| `Litter_South`, `Litter_North` | 94,080 and 40,800 | over the ground | `Litter` | none |
| `Limbs_South`, `Limbs_North` | 36,236 and 53,946 | the scene file's capsules | `Bark`, repeats | none |
| `Rocks_South`, `Rocks_North` | 46,080 and 80,640 | the scene file's rocks | `Stone`, repeats | none |
| `Wall_South`, `Wall_North` | 141,622 each | back wall and both ends, 1.65 x 1.44 x .95 | the same names, 4096 x 2048 | none |
| `Plants_South`, `Plants_North` | 275,496 and 253,522 | as planted | `Leaves` (5 x 5 leaves on one map), two sided | none |
| `Moss_South`, `Moss_North` | 240,818 and 169,297 | cushions and hangings | `Moss` | none |

All with one UV set for the maps `T_Terrarium_<Name>_C/_N/_R.png` (colour sRGB, normal with green up, roughness); the two litters share `T_Terrarium_Litter_*`. The leaves are single sheets: their material must be two sided.
The turtle is in shell lengths: scale by the animal's own length in metres (.30 to .36). Everything else is in metres in its tank's own frame (x right from the middle of the glass, y up from it, glass at z 0, tank at -z).

The log's shape is the scene file's first six solids of the south tank, melted together and roughened by up to 6 mm where animals climb and more below; the far end stops at the end wall (the capsule itself runs 5 cm through it).
The ground is the scene file's height with its shore warped and lumps on it: from the world's own height it differs by 4 mm in the middle, 13 mm at 95 % of the dry places, 38 mm at the worst (the steep edge, under the log's middle).
If the layout in `aquarium/scene/terrarium.json` moves, run the export again: log, ground and litter follow it.

## The rounds

### Round 1 (`r1-turtle.jpg`, `r1-wood.jpg`)

Turtle: the species can be read. The worst:
1. The neck is a thick sleeve with a torn end that swallows the back of the head and the ear drum.
2. The shell is a pointed tent; every photograph shows a broad round dome with steep sides.
3. The shell's pattern is camouflage blotches; it should be growth rings along each plate's border, on dark glossy horn.
Also: legs like chain mail; gaps between the two shells in front and behind; a yellow edge line too even; the light too flat.

Log: the flank reads as weathered wood. The worst:
1. The butt is sawn looking, with a moire of rings and a dark flower for a hollow.
2. The trunk is one smooth cylinder: no splits, no rotten side.
3. The prong is a plain pole.

### Round 2 (`r2-turtle.jpg`, `r2-wood.jpg`, `r2-ground.jpg`)

Changed after round 1: a fuller dome, a slimmer neck that goes in under the head, the head a tenth larger, growth lines along the plates' borders, claws and toes that stand clear, wrinkles in place of
most beads, a stronger lamp and less sky; the log's ends broken instead of sawn, its butt hollow, splits along the grain, crooked prongs.

Turtle: now reads as the animal in every view. The worst left:
1. The growth lines are as strong in the middle of a plate as at its border: wood grain, with a star where they meet.
2. The rim's plates stand up like a skirt; in the photographs they lean outward.
3. Seen from in front and behind, square dark gaps and the thighs' cut ends beside the lower shell. The jaws are as dark as the head (photographs: pale blue grey and bone).

Log: the hollow butt is right. The worst: the rot lay on top (my sign for "up" was wrong) and in spots like a leopard's; the far end was a comb of spikes.

Ground (its first round): it makes the picture deep, with bed, slope and shore. The worst:
1. One orange sand, smooth as a moulded cake, where a river bank is dark mud.
2. The leaves are printed on it.
3. The two steps along the shore are ruled straight and shine like plastic.

### Round 3 (`r3-turtle.jpg`, `r3-glass.jpg`, `r3-wood.jpg`, `r3-ground.jpg`)

Changed: the shell's plates darker, clouded and glossier, growth lines only towards their borders; the rim leaning out; the thighs closed; the gaps between the shells filled; jaws paler. The log's rot
underneath and its top weathered grey. The ground darker, its shore warped, with 210 + 80 leaves and 58 + 34 stones as shapes of their own (`terrarium_litter.py`).
`r3-glass.jpg` is through the real pane at life size, a pixel a TV pixel: a turtle close behind the glass and one at the back of the bank.

Turtle: beside turtle_inat_021 the shell is right. The worst left:
1. The head is dark and featureless in shade (the sheet's lamp stood behind it; the sheet is lit from the camera's side from round 4).
2. The eye is small and the snout has no tube; the yellow cheek patches are smaller than the photographs'.
3. The hollows behind the jaw are missing.

Log: near the film's grey log. The worst: brown bark patches with clean oval outlines, like plates glued on; the far end's rays running to its middle; the trunk's top still a little even.

Ground: the worst: the scans smear down the steep bank (they were dropped on it from above); an egg box of dimples in the sand (my sines); leaves like wicker, some cut square at the glass; stones too pale.

### Round 4 (`r4-turtle.jpg`, `r4-glass.jpg`, `r4-wood.jpg`, `r4-ground.jpg`)

Changed: the sheet lit from the camera's side; larger eye, hollow behind the jaw, broader yellow; bark in torn strips instead of ovals; scans laid along the slope; random unevenness for the sines.

Turtle: the whole animal holds beside its photographs at life size (`r4-glass.jpg`). The worst, all in the head:
1. Black plate lines run straight across the jaw, the yellow and the ear drum: a drawing.
2. The yellow marks are flat ovals with hard edges, and the crown is grey where the photographs' is black and shiny.
3. The double-barrelled nose is missing; its place shows rays.

Log: close to the film's. The worst: the broken ends are big cracked plates, like dried mud.
Ground: the worst: the shore hangs in folds like a curtain and the beach is full of dimples (the warp was too fine for the slope).

### Round 5 (`r5-head.jpg`, `r5-turtle.jpg`, `r5-glass.jpg`, `r5-wood.jpg`, `r5-ground.jpg`)

Changed: the nose as a shape of its own, black shiny crown, plate lines faint and off the jaw, softer yellow with an amber edge, bone edge to the lower jaw; broken ends of fine splinters; broad bays in the shore.

Turtle: from in front and three quarters it is the species at a glance. The worst left, corrected for round 6:
1. In profile the nose stands out like a plug.
2. The ear drum is a flat disc; the barbels had sunk into the chin.
3. The lower shell is too white, its brown patches hard edged; the photograph's is honey and burnt amber running into each other.

### Round 6, the turtle's last (`r6-turtle.jpg`, `r6-head.jpg`; 24 Dec evening)

Changed for the owner's word on the climb ("legs don't disappear ... soft skin") and the keeper's (wet, dark, a sheen): legs, neck and tail are one skin with the body (`anchor`, `stay`), feet are frames the world gives;
shell and skin nearly black and glossy; the lower shell honey with soft brown clouds; the ear drum a low dome in a groove; the nose drawn back into the snout; barbels short.

Looked at: no seam or gap at any limb, standing, reaching or rowing; beside turtle_inat_021 the shell and the wet skin are right. The worst left:
1. The nostrils were only rings on a blunt end: the nose brought .5 cm forward again.
2. The head's pale flecks were too many: halved.
3. The claws are a little even in length.

### The set: round 1 (`s1-set.jpg`), round 2 (`s2-set.jpg`)

Round 1, the first time it had plants, wall, rocks, limbs and moss. The worst: leaves all one green and one size; the wall a flat brown board; the banks bare.
Changed: three more tones and four sizes of leaf, creeper on all three walls, the wall bulged and darker, moss in cushions, low plants on the banks.
Round 2: beside the zoo's photograph it reads as a real planted terrarium. The worst: moss under water; the banks still bare orange earth between the plants; the boa's branch a clean pole.
Changed: no moss below the water's edge, dark earth and 460 / 170 fallen leaves on the banks, creeper on the branch.

### The boa: round 1 (`b1-boa.jpg`)

Skin, scales, heat pits, eye and head beside boa_030 and boa_013: the species at once. The worst:
1. The coil stood on the branch like a beehive. Real ones hang over it in nested loops, the head in the middle. The coil is the world's: `terrarium_small.drape` now winds it flat and hangs it over the branch.
2. The white bars were twice too wide and too many; the photographs' are one to three scales wide.
3. The green too blue and dark; a gap behind the jaw where the neck turned.
All three changed for round 2.

### The boa: round 2 (`b2-boa.jpg`)

The coil hangs as in boa_030, the bars are the photographs' width. The worst:
1. The head was darker than the neck, with a hard edge where they meet.
2. Dark patches stepped from scale to scale like a mosaic.
3. The crown's scales were too small and too deeply cut.
All three changed (head's green to the body's, its relief fading into the neck's, patches softer).

### The set: round 3 (`s3-set.jpg`, `s3-leaves.jpg`)

Leaves, ferns and creeper hold up close beside the zoo's. The worst:
1. The bank's cut face at the glass was one flat orange, and stopped above the picture's bottom edge.
2. Grey slivers at the picture's two side edges, where the end walls met the glass.
3. Single big leaves standing alone; the monstera's holes all alike.
Changed: the section has humus, clay, stones, a washed drainage layer and roots, and runs 7 cm lower; the walls meet the glass at the picture's edge; clumps fuller; holes uneven, half of them split to the edge.

### The fish: round 1 (`f1-fish.jpg`)

Outline, fins and marks match dollar_011 and tetra_009. The worst:
1. The flanks were one pale paper grey: no dark back, no glints.
2. The dollar's snout ran out to a sharp cone, without a mouth.
3. The eyes were goggles: a fat yellow ring.

### The frog: round 1 (`g1-frog.jpg`)

Pose, limbs and both patterns are the photographs'. The worst:
1. The eyes stood on the head like two balls.
2. Torn streaks under them (the skin there followed the arm).
3. The snout was a sharp wedge; one toe white, the hands orange like the snout; no mouth.

### The last rounds of the others (24 Dec, night)

**The boa, round 3 (`b3-boa.jpg`), its last.** Beside boa_016 and boa_030 the coil, the bars and the head hold up close to. What is left: the eye is a flat grey ball with a slit; no loose skin folds in the tight bends.

**The frog, round 2 (`g2-frog.jpg`), its last.** Eyes set in the head with a lid ring, blunt snout, finer blue lace: both looks are their photographs'. What is left: skin a little too smooth, no wet specks of light.

**The fish, rounds 2 to 5 (`f2` to `f5-fish.jpg`).** Blunter snouts with a mouth, dark back, metal that varies from scale to scale, thin eye rings; last, the bony plates of the head: silver cheek, dark seams, the gill's slit.
What is left: they look matt and pale. The stand-in light has nothing to mirror, so silver cannot show here; it is in the maps (`metal` .5 to .85, a different glint a scale). First thing to look at in Run 3: a dollar turning under the lamp must flash.

**The set, rounds 4 to 6 (`s4-set.jpg`, `s5-set.jpg`).** Worst at round 4: whole leaves printed inside the bank's cut face; it was blurred, and on the right its bands were stretched along the slope.
Changed: the cut face is crumbs, clods, grit and dark gaps between them, in level beds whatever the slope, over washed stones. It now reads as earth against glass. What is left: the right tank's sand is plain between its leaves;
the wall repeats a little at the far left; no wet shine at the water's edge (the shell's water brings that).

## Memory and time

One part a process. Peaks: turtle 3.15 GB for 87 s (its 4096 maps), ground at 3072 2.2 GB, wall 1.9 GB, both tanks in one still 2.0 GB; everything else under 1.2 GB. The first four are over the builders' 1.5 GB:
run them alone, or `terrarium_export 2048 turtle` (its maps at 2048) if memory is short.

## What the next stage (Unreal) should do first

1. The turtle's shader from `pose()`; compare one still with `r6-turtle.jpg` at the same feet.
2. The silver of the fish, and the wet shine on turtles and the shore.
3. The plants are 530,000 triangles for both tanks: fine for the card, but let Nanite have them (they are still).

## 25 Dec, the third builder

Found this stage finished: every mesh and map listed above is in `<workspace>/assets/terrarium/` (dated 24 Dec, 23:43 to 25 Dec, 00:47), the keeper's contact picture is `<workspace>/review/terrarium-shapes/shapes.jpg`, and I looked at it: each animal holds beside its photographs.
Nothing of the meshes was changed. Two things of the world change how they look (`world.md`, rounds 2 to 4): the boa's coil (`terrarium_small.drape`, now a racetrack that hangs over both sides of the branch: the contact picture still shows the old flat coil), and the basking
turtles' legs (hind legs splayed back on the wood, front legs out to the sides): the contact picture's set still shows the old pose.
