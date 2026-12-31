# Cichlid tank: shapes and skins (stage "shapes", begun 24 Dec 13:50)

Pictures of every round: `<workspace>/assets/cichlid/shapes/round<n>-*.jpg`. The keeper's picture: `<workspace>/review/cichlid-shapes/shapes.jpg`.

## What there is

| file | what it is |
|---|---|
| `aquarium/tools/cichlid_fish.py` | the four fish and their looks, as recipes for the shared small-fish tool (`scene_fish.py`) |
| `aquarium/tools/cichlid_rock.py` | the rock pile (stones that have really been let settle on each other), the sand, their two tileable skins |
| `aquarium/tools/cichlid_shapes.py` | the pictures beside the photographs, the tank through the real pane at life size, the export |
| `aquarium/scene/cichlid_stones.json` | where each stone lies, for both TVs (written by `cichlid_rock settle`) |
| `aquarium/unreal/Shaders/cichlid_stone.hlsl` | the skin of stone and sand |
| `aquarium/unreal/Shaders/cichlid_fins.hlsl`, `cichlid_shade.hlsl` | for the shared fish shaders' own slots: back and belly fins raised or laid back; pale junior to dark-barred senior |

## How to run it

    CPU="aquarium/tools/builder_cpu.sh python -m"          # from the repo root, PYTHONPATH=.
    $CPU aquarium.tools.cichlid_rock settle                 # the heaps
    $CPU aquarium.tools.cichlid_shapes sides  OUT.jpg       # each fish beside its photograph
    $CPU aquarium.tools.cichlid_shapes faces  OUT.jpg       # heads, backs, bellies
    $CPU aquarium.tools.cichlid_shapes life   OUT.jpg       # each fish at the TV's own pixels, near and far
    $CPU aquarium.tools.cichlid_shapes stones OUT.jpg       # stones beside the film
    $CPU aquarium.tools.cichlid_shapes tv     OUT.jpg       # both TVs
    $CPU aquarium.tools.cichlid_shapes export               # meshes, maps, shapes.json;  `export heaps`: the stones and the sand alone
    $CPU aquarium.tools.cichlid_rock reseat north-screen 17 -.33 .50        # one stone laid again near there, the others as they are

## Rounds

Side views are drawn on the grid of the photograph (snout at 0, tail's edge at 1). A small script that lays the recipe's outline over the photograph found most
of the faults quickly: draw `Body(shape).top/bottom` and the fins' rays on `cichlid_shapes.straight(...)`.

**Round 1** (14:48, `round1-sides`, `round1-faces`, `round1-tv`)
- Hero, worst: the snout a sharp beak with sausage lips; the back fin too low and flat teal, where the photograph has bright bands between dark rays; the belly
  fins seen as bars, not blades. Also spangles on the gill cover like torn paper, and noise that ran in stripes round the belly.
  Changed: blunt snout and shorter gape, fin 3 % of a length taller, broad belly fins, bands made from the distance to the rays, spangles as round spots, noise taken round the body.
- Demasoni: the black was purple, the bars had round ends like stickers and ran as stickers up the back fin, the worm-like violet dust. Changed: a neutral
  black, ragged bars whose scales differ, bars on the fin that fade out along the rays.
- Lab: blocks of pale scales on the rear flank (a scale's `spot` is a bar as high as the scale: `dot()` makes it round), mustard colour. Red: a net of pale rims over the whole fish.
- Stones: beige and clean where the film's are olive to dark brown under yellow-green growth; three balanced like cairns; the sand's edge at the glass a grey strip.
  Changed: growth down the flanks in patches, darker and more varied stone; a stone that lies on fewer than two others (or is propped by the glass) is taken away and the rest let go again.

**Round 2** (16:09, `round2-*`)
- Fish, worst: fins and skins dull and greyish; the rowing fin an opaque rag; spangles on the demasoni's cheek like a rash. The outlines now lie on the photographs'.
  Changed: fins painted stronger (the skin shader takes a quarter off a fin and the dark water shows through), `Sheen.w` 1.15 to 1.30, the rowing fin clearer, spangles finer.
- At the TV's own pixels (`round2-life`) an 11 cm fish is 235 px long at the glass and 190 at the back, a demasoni 135 and 110: outline, bars, eye and fin colour
  carry it, scale relief does not. There they read as real fish. `round2-ranks`: fins laid back, half up and up; junior to senior. Both shader pieces do what the world asks.
- Then changed: the demasoni's eye (olive green to nearly black with a thin pale ring) and tail (one violet block to dark and pale rays), the red less amber, brighter bands in the cobalt's fin.
- Stones: the heap now reads as the film's. Worst: the growth's edges hard like camouflage, the bare stone pinkish, streaks on the sand's edge at the glass. All three changed.

**Round 3** (17:01, `round3-*`)
- Fish from the side: outline, fins, bars and hues now lie on the photographs'. Worst from the front: a hole at the tip of the snout (a blunt outline left the mesh's
  first ring open: it is now closed to a point 1.5 mm in front of the blunt face); the yellow greenish in shade (made warmer); heads smoother than a real one at many times life size.
- At the TV's own pixels (`round3-life`) barred, red and pale read as real fish near and far.
- Stones beside the film (`round3-stones`): the same kind of stone now. Worst: smooth like a bread crust with round pinholes, where the film has grain, white glints and pores drawn
  out one way; no fracture ledges on the big ones; no stone wholly grown over. Changed: grains, glints and slots in the tile; two sets of joints on three big stones in four; growth from almost none to nearly all over.

**Round 4** (18:46, `round4-stones`, `round4-faces`)
- Stones: colour, growth and joints now sit beside the film's. Worst: the drawn-out pores were long level dashes, the same way on every stone (the tile lies along the
  world's axes); black teeth where the sand passes under a stone. Changed: slots 3 mm long, this way and that; the sand under a stone no longer black.
- `round4-faces` shows the OLD fish, to the byte: `scene_film.kept` names what it keeps by the source file as it is on the disk at the moment of saving, and a job
  that was already running had saved the old fish under the edited file's name. Never edit a recipe while a job draws from it; if it has happened, change any byte.
- `scene_fish check` (by path): cobalt, demasoni and lab ok: drawn body within 0.035 mm of `swim.Spine`, drawn side fin within 0.004 mm of `fins.py`'s plate.

**Round 5** (19:04, `round5-sides`, `round5-faces`; the PC was restarted just after). The heads closed, from the front, from below and from behind nothing is open. Worst: (1) fins teal
and dull where the photographs' glow; (2) the tail's corners sharp as daggers; (3) the belly fins planks with a square end; also the yellow olive in its shade and a black band on its belly-side fin that the photograph hardly has.

**Round 6, the last** (24 Dec evening, `round6-sides`, `round6-life`, then `review/cichlid-shapes/shapes.jpg`). Changed: tail corners rounded, belly fins that taper away along their trailing edge, a lower and finer saw on the back fin,
paler glow between the rays, a warmer yellow where light has been through the flesh, more gain for cobalt, red and yellow.
Seen in the final pictures: outline, fins, bars and hue lie with the photographs' for all six looks; at the TV's own pixels (235 long at the glass, 190 at the back) cobalt, red and yellow read as the real species near and far.
The stones had gone dull brown beside the owner's words, "pale stacked rock": their tone was lifted by about a third and the rust thinned in `cichlid_stone.hlsl`. The shader
now belongs to the scene's Unreal builder (`engine.md`), who has kept the paler tone and gone on from it; `cichlid_shapes.py` gives it and `cichlid_shade.hlsl` the inputs he added, so our stills draw his version.

**After his first pictures in Unreal** (22:00 to 22:45, `round6-tv`: both TVs, the stones as they are now). (1) North stone 17 looked from the room as if it floated: taken up and dropped again nearer the glass, it lies 5 cm lower
on stones 2, 7 and 16, where one sees them bear it; let go with all the others, nothing moved more than 3.2 mm. (2) Cracks, ledges and lips read as wrinkled skin: half as deep (`CREASE`). Both heaps exported again under the same names.

## The meshes (in `<workspace>/assets/cichlid/`, import rows in `shapes.json` there)

| Mesh | Size, m | Triangles (three levels) | Looks | wpo_cm |
|---|---|---|---|---|
| `SM_Cichlid_Cobalt` | drawn 1 long; the fish .052 to .118 | 46,348 / 11,880 / 2,264 | 0 cobalt, 1 barred, 2 pale | 7 |
| `SM_Cichlid_Red` | the same shape; .054 to .116 | the same | 0 red (a pale one is the shade at 0) | 7 |
| `SM_Cichlid_Demasoni` | .060 to .072 | 36,756 / 9,056 / 1,952 | 0 grown, 1 junior | 4 |
| `SM_Cichlid_Lab` | .072 to .102 | 36,756 / 9,056 / 1,952 | 0 | 6 |
| `SM_Cichlid_HeapSouth`, `HeapNorth` | 1.56 x .63 x .64; 1.65 x .58 x .64 | 560,772; 546,672 | | |
| `SM_Cichlid_SandSouth`, `SandNorth` | 1.65 x .11 x .65 | 59,950 each | | |

- **A fish's vertex data** is the shared one (`platform/fish-drawing.md`, "The mesh"): UV1 place along the spine and part (body, eye, dorsal, anal, tail, side fin, belly fin); UV2 how far out a side fin and which side; the origin at `pivot` .38.
  Hinges: the side fin's `Root`, `Arm`, `Chord` and the kind's stroke are in `shapes.json`, `numbers.fish`, with `Back`, `Belly` (for `cichlid_fins.hlsl`) and `Washed` (for `cichlid_shade.hlsl`).
- **A heap's vertex data:** colour = algae, brown, open to the light, dust of sand; UV1 = the stone's own number and tone. One mesh a tank; nothing in it moves. Frame: the tank's own (origin at the middle of the glass's bottom edge).
- Maps: `T_Cichlid_<Kind>[_v1]_BC/_N/_ORM` (1024), `T_Cichlid_Stone_BC/_R`, `T_Cichlid_Sand_BC/_R`.

## What is still wrong

- **The yellow is a shade mustard** under the stand-in lamp, the photograph lemon. Settle it by lamp and gain (`Sheen.w`) at the first still in Unreal, not in the paint.
- At several times life size the fish read as painted: scales too even, faces smooth, no thin skin at the mouth. No fish is ever drawn that large on the TV.
- Mouths do not open; the mouth is on the stone when it grazes, and shut.
- The stones have fewer sharp fracture faces than the film's tall one, and no wet glint yet: that is the engine's lamp.
- In Unreal (`engine.md`) the fish and the stones have been seen; the heaps as they are now have not.

## Next

The engine's stage: bring the meshes and maps by `shapes.json`; `aq_scene_fish.fish(S, "FishClear", clear=True, own_move=cichlid_fins, own_skin=cichlid_shade)`; stone and sand by `cichlid_stone.hlsl`; the shell from the scene's `tanks`.
