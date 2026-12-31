# Penguins, Run 5, stage "together": ready for Unreal, without Unreal

25 Dec 2026, the view's only builder, after `mend.md`. Done: one round of films (nothing to mend in them), the checks below.

## What exists

| File | What |
|---|---|
| `aquarium/unreal/Python/aq_penguins.py` | the scene's script on `aq_scene.Scene("Penguins")`: `bring, materials, level, still, live, leave`. Water, surface, sun, shafts and specks are the shared `aq_open_water.Water(S)` (the `water` block of `aquarium/scene/penguins.json`); the air is `aq_bubbles.Air(S, water=W)`; the post is `aq_level.post`, no Film* value of its own. Its own materials: `bird` (M_Penguins_Bird, four skins MI_Penguins_Bird_A/B/C/Young), `set` (MI Floor, Stone, Iron), `leaf`, `room` (MI Wall_Left, Wall_Right, Rim). Everything lands in `/Game/Aquarium/Penguins/` |
| `aquarium/unreal/Shaders/penguins_move.hlsl` | the bird's one soft skin moved on every vertex, as `penguins_bird.Bird.posed` moves it: body bent along its middle line (81 steps), wings by `on_wing`, feet as `posed`, a point near a joint shared by its `hold`. Its normal turned with it. The record and the 15 extra numbers come through `PreviousFrameSwitch` (`Look.record`, `Look.extra`), so the pass that works out last frame's place runs the same code on last frame's numbers: the previous position is reported |
| `aquarium/unreal/Shaders/penguins_skin.hlsl` | the bird's colour, normal, roughness: body map or limbs' map by the vertex's blue, the flipper band by its seed, the silver coat of air (bubbles_coat.hlsl's number) lightening and smoothing it |
| `aquarium/unreal/Shaders/penguins_set.hlsl` | floor, rocks, grille, pipe: tiled colour, normal, roughness, a tone |
| `aquarium/unreal/Shaders/penguins_room.hlsl` | the rock wall and the worn rim in the room's air before each window, unlit, lit as `penguins_look.Porthole` lights them (the pool's light through the glass, the room's dim lamp, the rim's glow) |
| `aquarium/tools/penguins_move_check.py` | the move shader run as C++ on every vertex (`shader_run`) beside the Python, over a stroke of the live world |
| `aquarium/tools/penguins_spec.py` | now also writes in `numbers`: `placed` (where each piece of the set stands, room metres), `move` (every constant the move shader takes), `bands`, `wpo_cm`; and `poses.hero` |
| `aquarium/handover/wip/penguins/penguins.yaml` | the first record for the scene switch (not in `aquarium/exhibits/`); `python -c` with `config.load_exhibit` reads it clean |

## Not in this version: the dome

The processor's films draw the pool through the window's dome (0.66 of a hemisphere, `penguins_set.Glass`). Unreal's first version draws it through **flat glass**:
the shared water's surface, specks and shafts and the shared bubbles have no place where a scene could bend their points to where the dome shows them, so bending
only the birds, floor and rocks would set them apart from the water they float in; and live, the plug-in brings the camera (the TV's own frustum), so a wider
picture remapped after it is not this scene's to make either.

What that costs, measured with the sketch (`penguins_sketch --width 640 --marker`, and the same with `--bulge 0`; pictures `<scratch>/dome.jpg`, `<scratch>/flat.jpg`):
| | dome (the films) | flat glass (Unreal v1) |
|---|---|---|
| looks, up / down / to each side | 30 / 26 / 31 degrees | 11 / 11 / 12 degrees |
| of what is through the glass: floor / open water / surface / set | 38 / 9 / 36 / 12 % (left) | 32 / 24 / 25 / 12 % |
| a 65 cm bird 1 m out, on the TV | 30 cm | 39 cm |
Seen: flat glass keeps the floor and the surface, but the set's composition goes: the left window loses its rock stack and near boulder, the right its grille and pipe;
the middle is far open water. A bird crosses it in about half the time. The engine stage's first still will show it.

What would make the dome possible (asked of the platform, not done here): a scene's lens in the shared water and bubbles (one function that takes a point in the
world and gives where the viewer sees it, used in their vertex shaders as this scene's bird would use it), or the plug-in's camera drawing a wider frame that a
post material of the scene's own remaps (a lookup map a TV, made offline from `Glass.seen`).

## The shader beside the world (`penguins_move_check`)

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_move_check          # seed 2, from second 60, 1.5 s, every 3rd step, 3 birds under water a frame

`penguins_move.hlsl` as its own text, run as C++ (`shader_run`) on all 16,017 points of the exported mesh, from the wire's bytes; 90 birds' frames, beating, gliding and afloat:
| | typical | worst |
|---|---|---|
| shader beside `Bird.posed` from the same bytes | 0.0000 mm | **0.0003 mm** (body 0.0003, wings 0.0001, feet 0.0002) |
| shader beside `Bird.posed` from the world's own pose, before packing | 0.2 mm | 35 mm: the record's own rounding and clipping (a byte a number), which the processor's films have too |
| the moved normal beside the posed mesh's own, points away from a joint | 0.4 deg | 14 deg at 999 in 1000 |
| the same in a joint's skin (a limb's point that goes partly with the body, 3,895 faces) | 6 deg | 11.5 % of faces over 30 deg |
| the joint's skin as `penguins_skin.hlsl` draws it (the face's own normal there, from the pixel's place) | 3 deg | 2.9 % over 30: folded faces in the armpit, where the skin crosses itself |
The moved normal in a joint's skin is a blend of the limb's and the body's turned normals, which can nearly cancel when a wing is raised far; that is why the skin
shader takes the face's own normal there (`cross(ddy(WP), ddx(WP))`, turned to agree, by saturate(6 hold (1 - hold))). Its position is exact.
The previous frame: every number of the movement reaches the material through `PreviousFrameSwitch` (`Look.record`, `Look.extra`), so the engine's pass for last
frame's place runs the same text on last frame's numbers; nothing in it reads a clock. The instance's own movement is the engine's.

## Offline checks

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.unreal_dry aq_penguins "bring()" "materials()" "level('south-screen', 'none')" "level('north-screen', 'none')" \
        "level('south-screen', 'hero')" "still(TMP)" "live()" "leave()" --compile --nodes aquarium.tools.penguins_move_check

**Clean**: 93 Custom nodes (31 different), 364 wires, every one through Microsoft's compiler as the engine would give it (vertex or pixel), the move node against the
check's own table (`NODES`). 38 are NOT CHECKED, all the shared water's `ow clock`, `ow Sun`, `ow Sky`: they read the shared collection `Water`, which the dry run does not make in
this run (the shared water's own; not looked into further). Noted: `bubbles.hlsl` is read and `scene_still` will not copy it (the shared bubbles'; the project's copy is used).
The first run found the skin node with an input and an output both called `Nrm` (dxc: redefinition); the input is now `Moved`.

`python -m pytest aquarium/service/tests/test_penguins.py -q -s`: 15 passed (the shared scene checks among them; a tick with its message 1.98 ms in the middle).

## The world filmed with its real shapes, both TVs (one round)

    G=aquarium/tools/builder_cpu.sh; S=<scratch>
    $G python -m aquarium.tools.penguins_film tape $S/t1.npz 10 --at=240 --seed=2 --fps=15
    SCENE_FILM_SS=1 $G python -m aquarium.tools.penguins_film sheet $S/t1.npz $S/f1-sheet.jpg --every=0.8 --count=12 --tv=both --width=480
    SCENE_FILM_SS=1 $G python -m aquarium.tools.penguins_film both $S/t1.npz $S/f1-both.mp4 --width=640 --fps=15 --for=10
The bird is the exported one (its one soft skin, its maps, moved from its record alone); the set is the sketch's grey solids, the dome bent as the films have it.
Sheets: `f1-sheet.jpg` (both TVs, 12 moments 0.8 s apart), `f1-crop.jpg` (two of them close); the rise strips of `mend.md` (`r1-rise.jpg`, `r2-rise-*.jpg`) for a bird close up.
Seen, the three worst things beside the film:
1. The set through the dome is grey ellipsoids (the sketch's); the rocks, floor and rim that Unreal is given are the exported meshes and maps, not yet seen lit.
2. The water is a flatter, paler turquoise than the film's saturated green-turquoise with its bright net of sun: the engine's water and light.
3. The left window was busy (seed 2 at 240 s: a crowded afternoon), the right nearly empty for the ten seconds; that is the pool, not a fault.
On the shapes: wings hinge at the shoulder, feet at the hip, the skin goes over both without a seam or a tear at any size seen (from a third of the TV down to a
few centimetres); floating birds' feet hang and their doubles show in the surface. Nothing was found to mend, so there was no second round.

## What is still wrong, and what the engine stage does first

1. **Flat glass** (above): the first still will show a narrower window with more open water and without the stacks, the near boulder and the grille. Judge it
   on the real TV before anything else; if it does not read as a hole in a wall onto a pool, the dome is the platform's to give (a lens in the shared water and
   bubbles, or a wider frame from the plug-in that this scene remaps).
2. **Nothing has been seen lit**: the bird's skin, the set's maps, the room's wall and rim are compiled and wired, never drawn. `penguins_room.hlsl` is a port of the
   processor's lighting of the wall and rim (`penguins_look.Porthole`), unlit: its brightness against the water's will need the engine's look.
3. **A joint's folds**: 2.9 % of the faces in a joint's skin still have a normal over 30 degrees off, where the skin crosses itself in an armpit.
4. The water block is the shared penguins block with this pool's surface and floor and a little bluer (`water.why`); the film's water is more saturated.
5. The 0.68 m surface, the 1.25 m bed and the specks' box are the pool's, in room metres; the specks' box was placed by reasoning, not seen.

Next: `aquarium/handover/penguins.md`, "Next: in the engine" (bring, materials, level, a still without animals for each TV, a still with the hero posed), each a
single job of the Unreal queue under five minutes. The record for the switch: `aquarium/handover/wip/penguins/penguins.yaml`; published, exactly: `Content/Aquarium/Penguins`.
