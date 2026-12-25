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

**Round 4** (`a4`; third builder, 24 Dec 19:30, after the restart). At a glance the same animal in all six pictures. The three worst differences:
1. The tail stalk ended like a cork with a fan stuck on it. In the film the stalk thins into the root of the rays with no edge. Now the body's last 4 cm thin to a blade, and the fan's root is thick, coloured and drawn as the body's own skin.
2. The bulge's warm colour stopped at an edge. It now fades out all round, as light in soft tissue does.
3. The eye was a washer (a pale ring and a hard dot), and the face was covered in worm-like flecks. Ring dimmed, fewer flecks on the face.

**Round 5** (`a5`). Bulge and eye right. The three worst differences:
1. A black band at the tail's root: the tail, back and right side fin had been wound inside out. `make()` now turns any fan whose faces look inwards; all faces agree with their normals (.9999 of them).
2. Through the glass the fish was nearly black. Two reasons: the picture darkened a light that the scene's lamps had already been darkened for, and the key lamps left the inner half of each window unlit. The lamps are in the scene file's `light` now.
3. The contact sheet's gear photograph was a football-fish (wrong number). It is a real sphere now.

**Round 6** (`a6`, `a6_pane`, `g3_gear`; the last this stage may take). Through the glass at .7 and 1.2 m it is the film's picture: lure and teeth first, then the warm skull, then a dark body going into the blue; at 2.5 m a dark shape with a light;
at 4.5 m a smudge with a dot. The gear had three rounds (g1 to g3): streaks, scratches, and the weave gone; the rim had the same three.

## After the keeper's sheet (24 Dec 22:00 and 23:18): mends, not new rounds

The stage's six rounds were used up. The keeper asked for three things, and they were mended between 23:40 and 00:46 by the third builder. The fourth builder, from 01:00 on 25 Dec, checked them and wrote them up here.
1. **A ruled edge where the tail fan joins the body** (a dark band, then a grey fan, as it turns side-on). There were three causes, each mended:
   - The body ended in a cut-off stalk. Now its last 3 cm thin to nothing (`TRUNK`), and the fan's root is thicker than the end of the body (`TAIL["stalk"]`), so the body ends inside the fan.
   - The body's last points kept their own normals. Now they take the fan's normals little by little (`deep_sea_angler.joined()`, used by the stills, the films and the export).
   - The colour, relief and shut-in shading changed at a line. Now the body's flecks, relief and `shade` die out before the fan in the fan's own ground colour (`ROOT`), and the fan's rays rise out of the skin gradually. How clear a point is goes from 0 to 1 along the rays (`clear_at()`, exported as vertex A).
   Sheets `a7_photos.jpg` and `a8_photos.jpg`; the crop is in the scratchpad (`deep-sea-3/a8_crop.jpg`). In the film's own light the root is soft. In plain bright light a faint step in the outline still shows.
2. **The lure was a flat white disc.** In the films (`deep_sea_film.py`) it is now shaded as the film's pearl at 0:17.2: a white cap on top, grey-violet below, and a rim that goes into the dark. A glow round it falls off in three rings, small and bright inside, wide and faint outside. The 23:40 version still clipped to a flat white egg; the fourth builder corrected it at 02:50, in three looks beside the film's lure (`world.md`). In Unreal this wants an emissive pearl and a soft bloom.
3. **The gear must stay dim and low.** Everything long in the water has a dark film on it (the yellow float at .20 of its colour, metal and white at .38). The float hangs 16 cm lower, and its cord is shorter. See `g4_gear.jpg` and the contact sheet's bottom row.
The meshes were exported again after these (00:46). The numbers in the table below are the final ones.

## The files (`<workspace>/assets/deep-sea/`)

| File | Points, triangles | Size and place, metres |
|---|---|---|
| `SM_DeepSea_Angler.glb` | 72,742, 137,598 (25 Dec, 00:43) | one metre long: its own size is `length` in the scene's roster (.44 to .60). Reaches x -.24 to .24, y -.21 to .31, z -.30 to .64 about the place its record gives |
| `SM_DeepSea_Rail.glb` | 15,457, 26,040 | world metres, in place, left window: x -4.40 to -2.12, y -.86 to -.29, z -.76 to -.10 |
| `SM_DeepSea_Tray.glb` | 21,846, 37,736 | the same, right window: x 2.48 to 3.75, y -.74 to -.08, z -1.04 to -.10 |
| `SM_DeepSea_RimLeft.glb`, `_RimRight.glb` | 1,350, 1,692 each | the thick pane's edge: x 1.165 to 2.815 either side, y -.464 to .464, z -.148 to 0 |

Maps `T_DeepSea_<name>_C`, `_N`, `_S`: colour; normal; open to the light, roughness, clearness. The fish 4096, rail and tray 2048, rim 512.

What the points of the anglerfish carry (`deep_sea_export.py`'s first lines have it exactly): colour R the part (0 body, 1 tail fan, 2 back fan, 3 belly fan, 4 and 5 side fins, 6 rod, 7 lure; times 32), G how much it goes with the lower jaw, B how far off a
fan's middle sheet, A how clear, 0 the body .. 1 a fan's web (at the tail's root it rises gradually along the rays); the second UV across and along a fan. The jaw turns about x through (0, -.092, -.092) shape metres, -6 degrees wide open to +30 shut. The body's bend is not a hinge: it is the wave of `deep_sea_angler.pose()` of the world,
along z. `angler_numbers.json` has the hinge, the rod, the outline and the fans' roots for the material.

The picture for the keeper: `<workspace>/review/deep-sea-shapes/shapes.jpg` (`$L contact a8 g4`, 25 Dec 00:46).

## Still wrong, beside the photographs

1. In plain bright light a faint line still shows where the tail stalk meets its fan. Not to be seen in the scene's own light.
2. The skin is smoother and more evenly lit than a living one: the Tenerife fish has a velvet sheen and a net of fine folds along the flank. A material can give the sheen (Unreal's own cloth or subsurface shading); the maps do not.
3. The chin is a large plain dome. It is the right form, but the real one has pores and pale scars on it.
4. The lure has no dark knob under its bulb, where the film's rod swells before the pearl (film 0:17.2). Add it to the rod in `deep_sea_angler.py`.
5. A few points of the rail, tray and rims have a normal of no length (thin triangles in the glb check). Unreal makes its own on import; if one shows as a black speck, that is why.

## For the next stage

- The first test needs no more shapes. The comb jelly, the small siphonophore, the rope and the lanternfish that the scene file names have **no meshes yet**: the world's film draws plain stand-ins (`deep_sea_film.py`). The lanternfish can come from the
  shared generator (`aquarium/tools/scene_fish.py`); a comb jelly is a clear shell whose eight rows of combs the material lights; both siphonophores are units repeated along the points of the shape message.
- The material must light the lure, let light through the fans, and keep the body near black: base colour red to green 2 to 1 on the skull, a sixth as bright behind the head.
