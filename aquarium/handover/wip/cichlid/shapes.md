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
    $CPU aquarium.tools.cichlid_shapes export               # meshes, maps, shapes.json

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
