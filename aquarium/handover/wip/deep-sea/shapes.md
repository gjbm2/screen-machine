# Deep sea, Run 2, stage "shapes": the anglerfish and the sphere's gear as shapes and skins

**From the keeper, 24 Dec, 15:33: read `keeper.md` beside this file before you go on.** In short: the outline must be a head that tapers into a long tail, half the animal, as in the film, not a ball with a flag; the rear must snake; the water near black.

24 Dec 2026, from 15:30. One builder, offline: no Unreal, no GPU. Nothing is committed. Nothing of this stage existed before.

Scope: the view's first test (three lamps, haze, specks, one anglerfish): so the anglerfish, the sphere's gear, the thick pane's rim. No comb jelly, no siphonophore here.

## For the world's builder: the outline, so that the wave and the shape are one (15:50; numbers are `TRUNK` and the constants under it in `aquarium/tools/deep_sea_angler.py`)

The fish is now the film's own animal, a black seadevil (*Melanocetus*), not a football-fish: every photograph and film frame we judge by is of one, and the keeper asked for its outline.
Same axes and same whole length as the motion model (jaw tip z -.18, end of the stalk +.24, tail fan to about +.40), so a pose of the motion model fits it. Measured off frame 0:26.5:

| z | -.14 | -.10 | -.06 | -.02 | .02 | .06 | .10 | .15 | .20 | .235 |
|---|---|---|---|---|---|---|---|---|---|---|
| back, above the axis | .080 | .092 | .098 | .102 | .104 | .101 | .088 | .064 | .045 | .036 |
| belly, below it | .104 | .112 | .114 | .113 | .111 | .106 | .093 | .067 | .045 | .036 |
| half its width | .082 | .096 | .100 | .095 | .080 | .058 | .043 | .031 | .017 | .011 |

- Ahead of z -.05 (back) to -.10 (belly) there is only the open mouth and the thin scoop of the lower jaw, full of water. The skull's two bulges stand to y .120 between z -.05 and .08.
- **Behind z .06 it is all taper:** from there to the fan's tips is .34 m of .58. The wave can take all of it: in the film the bend begins just behind the side fins' arms (z about .04) and is already strong at z .10. The skull
  itself (z under .02) must stay stiff: it is bone, and a bend there shows as a bent face. So: start the wave at z .02, not -.02, and let it rise faster.
- Side fins' arms at (.074, -.020, .052), as before. Back fan's root z .084 to .216; belly fan small, z .158 to .212, four rays. Tail fan's rays .150, nine.
- The rod: root (0, .093, -.046), just behind the upper lip; .165 long; it lies back along the groove of the skull (66 degrees back from straight up). The old root was 10 cm ahead of the new face.
- The lower jaw turns about the x axis through (y -.092, z -.092). Drawn as filmed, wide open; +30 degrees shuts it nearly, -6 opens it to the full.
- (16:00, corrected) The side fins should rest further back: `PECT_OUT` (.50, .14, .85), not (.80, .10, .60). In the film they lie back along the body on their arms, their flat to the side. Tail fan's rays .158 from z .224.

## What there is, and how to run it

- `aquarium/tools/deep_sea_angler.py`: the fish as a solid (skull, jaws, throat, body), meshed, with teeth, eyes, gill combs, rod, lure and five fans set on it; `posed` puts it in any pose of the motion model.
- `aquarium/tools/deep_sea_angler_skin.py`: its maps, painted by where each point is on the fish.
- `aquarium/tools/deep_sea_gear.py`: the guard rail with its instrument housing, the sample tray, the two panes' thick edges, and their maps.
- `aquarium/tools/deep_sea_look.py`: the stills beside the photographs, and through the real panes. `aquarium/tools/deep_sea_export.py`: the files for Unreal.

    G=aquarium/tools/builder_cpu.sh; L="python -W ignore -m aquarium.tools.deep_sea_look"      # from the repo root
    $G $L round NAME 2048          # beside six photographs and film frames; add 1,2 to draw only some
    $G $L sides NAME 2048          # six sides in plain light
    $G $L pane NAME 2048           # through the real panes, .7 to 4.5 m behind the glass
    $G $L gear NAME 2048           # the rail, the tray and both whole windows
    $G python -W ignore -m aquarium.tools.deep_sea_export angler gear

## The rounds of looking

Sheets in `<workspace>/assets/deep-sea/shapes/` (`NAME_photos.jpg`: six photographs and film frames, each beside ours held the same way and lit the same way; `NAME_sides.jpg`: six sides in plain light).

**Round 1** (`a1`). The three worst differences:
1. The skin was cracked leather, yellow brown and evenly lit. The real one is soft and velvety. Measured in the film (light, less the haze): skull bulges red to green 2 to 1; cheeks half to nine tenths as bright; the body behind the head about a
   sixth, hardly different from the water.
2. The lower jaw hung off the head: a slot across the throat, two sausages for the spines at the hinge.
3. The fins were white combs. The real ones are round clear fans whose rays are pale stripes in a skin.
And I had held it wrongly for the film's front view (the camera looks down on the crown, tail toward the camera): so the grey dome behind the teeth is the floor of the lower jaw, not the palate.
Right already: the twin bulges with the rod in their groove, the ledge, the scoop, the eyes' place, the outline from the side.

**Round 2** (`a2`), beside the film's 0:17.2, 0:26.5 and 0:30 held as the film holds them. At a glance the same animal. The three worst differences:
1. The side of the head was a smooth barrel. In the film it is carved: a deep valley round the back of the skull's bulge, a cheek that ends in a ridge, the side fin's arm standing free in the hollow behind it, the gill's flap, and then a slim, nearly
   black body.
2. The mouth: the film's gapes wider (rim 10 cm below the ledge, ours 8), its lips are thin, not a rolled tube, and the dome in it is smooth and violet, not a rough stone.
3. The side fins were trumpets with their longest rays at the edges; the film's are round, straight rays from a wrist.
Also: a grey sheen on skin that should swallow light, spine tips like claws, blotchy fin skins.

**Round 3** (`a3`, `a3_pane`, `g1_gear`). Much nearer: the carved cheek, the round side fins on arms, thin lips. The three worst differences:
1. The skull's bulge was a painted patch on a barrel: from the side it ended in an edge of colour with no hollow under it. In the film the bulge stands out and curls down into a hollow 3 cm deep that you could put a thumb in. The cut I had made there
   missed the body, which I had made slimmer in the same round.
2. Skin: brown clay with a lizard's net. The Tenerife fish is plum black with fine pale dashes lying along the body; the film's is plum behind and pinkish brown in front.
3. The horn at the jaw's hinge was a claw, and the jaw had a waist in front of it. In both it is a broad corner with a pale tip, and chin to belly is one full curve.
Also: the tail stalk ended like a paddle in front of its fan; the eye was a washer; the side fins' outer rays as long as the middle ones, the back fan square; upper teeth like needles (they are stout).
Through the glass: fish and size right; the fish is darker than the film's because the sketch's lamps stand behind it. See "for the next stage".
The gear, second look (`g1`; the first was a coarse one): reads as real equipment in plain light, and the rim as a hand's thickness of acrylic. Too clean and too evenly speckled; the fine diagonal weave on the pipe and the lids is a fault of the drawing's shadow, not of the maps.
