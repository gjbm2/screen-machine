# Small fish: the proof, and how to go on with it

The part's page is `aquarium/handover/platform/fish-drawing.md`. Here are the fish that prove it; nothing here is needed by a running scene.

| File | What |
|---|---|
| `kinds.py` | `clownfish` (home-reef's recipe, with rowing fins), `lab`, `cardinal`, `goldfish` (a double tail and paired anal fins by `F.pair`). Copy the nearest into a scene's own file |
| `sheet.py OUT.jpg [kind]` | each beside its photograph at the same scale, from five sides, with a corner at the TVs' own pixel size; `sheet.py OUT.jpg silver cardinal`: rolled under the lamp |
| `film.py OUT.mp4` | all four swimming by `fins.py`, drawn from the record alone, their rows' outlines measured on the drawn fish |
| `bring.py [map size]` | the same fish as import files and rows (`<workspace>/assets/fish-proof`) |
| `aq_fish_proof.py` | the material in a tank, clear, in a sea with a scene's own movement and paint, and in `aq_open_water`: for `unreal_dry.py aq_fish_proof ... --compile --python <this folder>` |

Pictures and films: `<workspace>/assets/fish-proof/sheets`. Photographs: Mike Peel (lab, CC BY-SA 4.0), CHUCAO (cardinal, CC BY-SA 3.0), ditchingit (clownfish, CC BY-SA), and the goldfish scene's `fantail_005`; sources in those scenes' references.

## For the first job in Unreal

1. `bring.py`, then the scene script of whichever scene is first. Look at a clear fin while it moves: it is scattered dots that the engine's smoothing over time must turn into a veil, and that is not proved.
2. Lamps: `Room` and `Warm` in `aq_scene_fish.py` (how bright the surface, the walls, the bed and the lamp show in silver) were chosen by eye on the processor's pictures. Set them beside the shell's own lamp.
3. A fish that turns fast: the previous frame's place is given for the whole movement, so it should not smear.
