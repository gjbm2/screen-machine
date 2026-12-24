# Terrarium, stage "shapes" (Run 2, 24 Dec 2026)

**From the keeper, 24 Dec, 15:33: read `keeper.md` beside this file before you go on.** In short: the tip over the log takes about 4 s, not 1.5; it ends lying with its shell on the log; the head looks about; the swimmer turns back in the shallows.

One builder. Nothing of this stage existed at 14:07 (only the motion stage's files). The river turtle (the hero), the log with its butt and prongs, and the ground of both tanks
(the pool's bed, the bank, the section against the glass): what the view's first test needs. The boa, the fish and the frogs are not made here. The walls and the water are the shell's.
Pictures: `<workspace>/assets/terrarium/shapes/`.

## What is here

| file | what it does |
|---|---|
| `aquarium/tools/terrarium_turtle.py` | the turtle's shape: `build()` (every point in its own part's coordinates), `pose()` (the whole animal from what the motion model gives), `of_trace()` (a frame of a motion run) |
| `aquarium/tools/terrarium_turtle_skin.py` | `maps(n)`: colour, relief in metres, roughness, one 2 x 2 sheet |
| `aquarium/tools/terrarium_wood.py` | `log(n)`: the motion model's six capsules melted into one trunk; its own skin (scanned wood, Poly Haven, CC0) |
| `aquarium/tools/terrarium_ground.py` | `ground(screen, n)`: 0 the mud bank, 1 the sand beach; heights are the scene file's |
| `aquarium/tools/terrarium_draw.py` | the stills: a z-buffer with maps, one lamp with a soft shadow, sky light with occlusion, gloss |
| `aquarium/tools/terrarium_shapes.py` | the sheets of the rounds, through the real pane (`tv(crop, screen)`) |
| `aquarium/tools/terrarium_export.py` | the glbs and the maps |

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_shapes OUT turtle wood ground     # OUT-turtle.jpg, OUT-wood.jpg, OUT-ground.jpg: about 8 minutes
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_export                            # glbs and maps

(`PYTHONPATH=.`, repo root.)

## The turtle: one mesh, posed by one function

45,000-odd points with no bones. Every point carries the place it has in its own part, and `terrarium_turtle.pose()` builds the animal from exactly what the motion model gives (feet, webs, neck, look).
**`pose()` is the shader to write in Run 3**, line for line; the still renderer and the engine must agree with it. What each part needs is in the glb:

| UV2.v (part) | UV1.u, UV1.v, UV2.u | how it moves |
|---|---|---|
| 0 shell (with rim, lower shell, tail, soft body between the shells) | 0 | rigid with the body |
| 1 front left, 2 front right, 3 hind left, 4 hind right | along 0..3, across, thick | a tube bent over three bones. along 0 hip, 1 elbow or knee, 2 wrist or ankle, 2..3 the foot. Both joints are ball joints; the elbow bends in the plane of hip, foot and `pole`, the foot turns with `az`. Across is squeezed by the web's spread from the wrist outward |
| 5 neck | along 0..1, right, up | a cubic curve from inside the shell to the head's back |
| 6 head (with nose, eyes, barbels) | right, up, forward | rigid at the neck's end, facing `look` |

Hinge places in shell lengths, x right, y up, z to the tail: hips (`M.HIP`) (-.27, -.075, -.31), (.27, -.075, -.31), (-.25, -.075, .33), (.25, -.075, .33), the leg starting .11 further in and .07 nearer the middle;
legs .36 and .40 long; the neck's root (0, -.048, -.31). Colour r is 1 on horn, g is 1 on the eyeballs (gloss). The jaw does not open and the eyelids do not close: the motion model asks for neither.

`held` (0 a rowing or lifted foot, 1 a foot on a hold: its sole goes on what it stands on) comes from the motion run's `leg`. **The world does not send it yet** (see "What the next stage should do").

## The meshes

EXPORTS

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
