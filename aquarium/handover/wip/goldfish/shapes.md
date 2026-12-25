# Goldfish: shapes and skins (stage 2 of Run 2)

One fish in five paints, and what stands in the two tanks. All of it is made by two files:

    CPU="aquarium/tools/builder_cpu.sh python -m"
    $CPU aquarium.tools.goldfish_fish sheet OUT.jpg [paint] | beside OUT.jpg | looks OUT.jpg | check | export
    $CPU aquarium.tools.goldfish_props close OUT.jpg [castle pot gravel stones leaves grass]     # each thing near to
    $CPU aquarium.tools.goldfish_props tv OUT.jpg [PIXELS] [bare]                                # both TVs at life size, with fish or without
    $CPU aquarium.tools.goldfish_props window OUT.jpg SCREEN X Y WIDE PIXELS                     # a piece of one TV's picture, e.g. at the TV's own 2,300 px a metre
    $CPU aquarium.tools.goldfish_props export                                                    # every mesh and map, and goldfish.json, for the engine's scene script

## The fish

A short-tailed ryukin, 11.5 cm from snout to tail root on the hero (17 with its tail). Built with the shared small-fish tool (`aquarium/tools/scene_fish.py`, called), whose
rowing side fins, scales and clear fins it uses. Its own: the outline measured on the film at 5:08; the bag of the belly, the hump and the fold behind the head, the gill cover, the muzzle
with its lips and the inside of the mouth; the eye that stands out; the two tail fans; five paints. The hinges the movement asks for:

| Part (`UV1.y`) | Moves by |
|---|---|
| 0 body | the stalk behind .88 of the length bends with the tail; the lips open and shut (the inside of the mouth is painted red in the vertex colour's R) |
| 1 eye | nothing |
| 2 top fin | cloth: three points along its edge; `UV1.x` is how far out a point is |
| 3 the small pair under the tail | goes half way with the tail |
| 4 the two tail fans | swing, trail, open, and the cloth: ten points a fan |
| 5 side fins | the shared rowing (`fins_move.hlsl`); `UV2` |
| 6 belly fins | lean with the water |

## Rounds of looking: the fish

All in `<workspace>/assets/goldfish/shapes/`: `h1` to `h6` (`_beside`: the film's frames above ours; `_sheet`: ten views).

1. **h1.** Eye buried, paint like masks with hard edges, a tan metal belly, grey mesh for fin edges. Changed: cooler crimson with a bloom, soft edges, a bulging eye.
2. **h2.** The face an egg with a tiny mouth and a red bib; the browsing views tilted the wrong way; belly patch too pale. Found on the film's frames: face on, it is seen 25 degrees from above, because the
   fish hangs nose down. Changed: the views, a muzzle with thick lips, gill cover, cheeks, a red mask only round the mouth.
3. **h3.** The outline from the side now lies on the film's. Fins still plates. Changed: the cloth (below), the fold behind the head, a throat that fades to orange.
4. **h4.** From the front the back was a round egg. Changed: a back like a tent, up to the fin's foot.
5. **h5.** The front of the head too narrow, a mole's. Changed: a broader blunt muzzle, a mouth a quarter larger, a groove round the lips, softer mottled cheeks, a darker eye.
6. **h6.** The last. From the side it is the film's fish; in the tank (`r1.jpg` of the card's stretch) at a glance too.

**Still to be seen:** face on, its head is smoother than the real one's, which is lumpy and wet; the belly's scales are a little too even; the fins' clear edges are drawn here as dots
(the engine smooths them). The other four paints were looked at twice (`h6_looks`, `looks2`); they have no film of their own, only photographs.

## The cloth of the fins

The keeper's first point on the last card. Each tail fan has five rays with two springy points on each, the top fin three points; the water holds them back as their feet are moved away
under them, stiffness brings them back in a twentieth to a quarter of a second, the outermost rays slowest, and a fish that goes fast pulls them straight. `_cloth` in
`aquarium/service/world/goldfish_body.py` steps them (compiled, inside the 1.5 ms a step); 23 numbers a fish go over the wire (`x[7..29]`); `goldfish_move.hlsl` draws a smooth sheet through them that
bends and never stretches. What it does: at rest an end lies about a tenth of a body length off its place, in a quick turn a third. The plates that push the water do not feel it.


## Written (25 Dec, 01:46): the meshes and the contact picture

`aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_props export` writes all of it (the fish too) into `<workspace>/assets/goldfish/`, with
`shapes.json` and `goldfish.json` (15 meshes, 14 maps). 16 minutes of processor and 1.66 GB at its peak: a little over the 1.5 GB a job should keep under, so
run it alone. `goldfish_fish check` passes: the drawn fans lie within 1.08 mm of the ones that push.

| Mesh | Triangles | Size, m | What the motion needs |
|---|---|---|---|
| SM_Goldfish_Ryukin (L1, L2) | 53,364 (13,348; 2,716) | 0.17 long with its tail at the hero's 11.5 cm (scaled per fish) | `UV1.y` the part (table above), `UV1.x` how far out along a fin; `UV2` the side fins' rowing; vertex colour R the inside of the mouth. Hinges: the stalk behind .88 of the length bends about the body's upright; the fans swing about the stalk's end |
| SM_Goldfish_CastleTank_Gravel | 773,480 | 1.65 x 0.25 x 0.60 | none |
| SM_Goldfish_CastleTank_Stones | 585,620 | 1.40 x 0.23 x 0.46 | none (3,482 faces of no size: harmless, reported by mesh_faults) |
| SM_Goldfish_CastleTank_Castle | 382,227 | 0.51 x 0.51 x 0.33 | none |
| SM_Goldfish_CastleTank_Grass | 30,240 | 0.97 x 0.73 x 0.29 | none yet (it stands still: a sway is the engine's) |
| SM_Goldfish_CastleTank_Leaves | 33,572 | 0.25 x 0.15 x 0.26 | none |
| SM_Goldfish_StonesTank_Gravel | 773,480 | 1.65 x 0.23 x 0.60 | none |
| SM_Goldfish_StonesTank_Stones | 773,448 | 1.34 x 0.30 x 0.36 | none (4,130 faces of no size) |
| SM_Goldfish_StonesTank_Pot | 232,006 | 0.24 x 0.20 x 0.24 | none |
| SM_Goldfish_StonesTank_Grass | 34,560 | 1.60 x 0.74 x 0.35 | none yet |
| SM_Goldfish_StonesTank_Leaves | 67,144 | 0.53 x 0.32 x 0.31 | none |

The contact picture for the keeper: `<workspace>/review/goldfish-shapes/shapes.jpg` (made by `aquarium/tools/goldfish_contact.py`; its rows: the film's six sides above
ours, the photographs of the set above ours, the five paints, both TVs at life size).

**Looked at, whole and in crops, beside the film (the last look of this stage; its six rounds were used).** From the side and at life size in the tanks it
reads as the film's ryukin, and the set (gravel, castle, stones, pot, grass, leaves) reads as a home tank. What a viewer would still see, worst first:
1. The fins are thin combs of rays, smaller and crisper than the film's: there the double tail and the top fin are broad soft cloth as tall as the body, lit through, their
   edges ragged and folded. Seen from behind ours are two narrow upright blades, the film's two broad fans hanging out to both sides.
2. Face on, the snout is a smooth glossy beak with a red upper lip; the film's face is blunt, round and lumpy, the mouth a small O in it.
3. Our gravel is pale buff and fine (the layout's choice, card 1); the film's is brown baked-soil grains. Not a fault, a choice, but beside the film it is the
   first thing that differs.
The next builder of the shapes: the fins first (larger fans that hang out and down from the stalk, rays softer, the clear edge wider), then the face.
