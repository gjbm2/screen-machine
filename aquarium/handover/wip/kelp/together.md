# Kelp, Run 5, stage "together": the view ready for Unreal, offline

25 Dec 2026. One builder, after "mend" (mend.md). Working folder `/tmp/claude-1000/s/881950641706/scratchpad/kelp-5/`; films in `<workspace>/assets/kelp/together/`.

## What exists

| File | What |
|---|---|
| `aquarium/unreal/Python/aq_kelp.py` | the scene script on the platform: `aq_scene.Scene("Kelp")` (bring, materials, level, still, live, leave), `aq_open_water.Water` (water, backdrop, surface from below, sun, specks, the shared post through `aq_level.post`), `aq_scene_fish` (one material for every fish and the seal, M_Kelp_Fish and M_Kelp_FishClear). Its own: M_Kelp_Blade (two-sided foliage, masked by the blade maps, light through by the thickness map), M_Kelp_Plain (stems, floats, holdfasts, the far forest), M_Kelp_Rock (the ledge, the boulders, instanced at their places). No Film* value; light from above through the shared water |
| `aquarium/unreal/Shaders/kelp_plant_move.hlsl` | the plants' movement: the world's own rule for a plant's stems (`kelp.py` `Stems`): `interp(f, set.column.sway) x` the water's travel at the plant's top, `late_s` late, side to side only; a blade `trail_s` later a metre out. `ow.carried` (open_water.hlsl) gives the travel from the same swell trains the world steps. Called twice by `W.clock`: this frame's and the last one's, so the material reports its previous position |
| `aquarium/unreal/Shaders/kelp_blade.hlsl`, `kelp_plain.hlsl`, `kelp_rock.hlsl` | the plants' and the rock's surfaces (blade: map, tint, `exp(-sheets x ABSORB)` light through; rock: its maps laid on from three directions) |
| `aquarium/tools/kelp_engine.py` | `export`: the calm forest (the motion model's, the swell and eddies stilled, 40 s) as SM_Kelp_NearBlades, SM_Kelp_NearStems, SM_Kelp_Far, each vertex carrying its plant's numbers (UV1 to UV3) for the shader; then `spec`: every mesh, map, number and pose into `<workspace>/assets/kelp/kelp.json` through `scene_glb.write_spec`. `move()` is the shader's rule in numpy. `poses()`: `hero` |
| `aquarium/tools/kelp_move_check.py` | the shaders beside the Python: `plants` (every vertex of the three meshes, 24 moments over a swell period, the shader's own text as C++ beside the world's rule), `animals` (scene_fish.check on the six fish and the seal; `shark()` for the shark) |
| `aquarium/handover/wip/kelp/kelp.yaml` | the first record for the scene switch (not in aquarium/exhibits/), with the list of what to publish |

## How to run it (each through the queue, one job)

    aquarium/tools/builder_cpu.sh python -W ignore -m aquarium.tools.kelp_engine export        # 4 min: the three plant meshes and kelp.json
    aquarium/tools/builder_cpu.sh python -W ignore -m aquarium.tools.kelp_engine spec          # 1 min: only kelp.json, from the files there
    aquarium/tools/builder_cpu.sh python -W ignore -m aquarium.tools.kelp_move_check plants animals    # 2 min
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.unreal_dry aq_kelp "__import__('aq_materials').collection({'colour': [1, .97, .92], 'to_sun': [0, 0, 1]})" \
        "bring()" "materials()" "level('south-screen', 'none')" "level('north-screen', 'hero')" "still(TMP)" "live()" "leave()" --compile

## The checks, 25 Dec

**The plants' shader beside the world** (`kelp_move_check plants`, 47 s): every vertex, 24 moments over the 7.19 s swell, the shader's own text (open_water.hlsl's `ow`
in front of it, filled as Unreal gets it) run as C++:

| mesh | vertices | worst | typical | the furthest a point goes |
|---|---|---|---|---|
| SM_Kelp_NearBlades | 1,800,528 | 0.092 mm | 0.038 mm | 5.7 cm |
| SM_Kelp_NearStems | 928,162 (821,038 move; the holdfasts do not) | 0.078 mm | 0.038 mm | 5.2 cm |
| SM_Kelp_Far | 635,064 | 0.084 mm | 0.036 mm | 12.7 cm |

The same against the world's whole water (tide and eddies too): the world's stems take only the swell's travel (`flow.full`'s third answer), so the numbers are the same.

**The animals' shader** (`kelp_move_check animals`, 58 s; fins_move.hlsl beside swim.Spine, fins.py and posed()):

| kind | body from swim.Spine | fin plate from fins.py | from posed() |
|---|---|---|---|
| blacksmith, perch, senorita | 0.035 to 0.041 mm | 0.003 to 0.005 mm | 0.002 to 0.003 mm |
| blue rockfish, garibaldi, gopher | 0.061 to 0.078 mm | 0.005 to 0.010 mm | 0.004 to 0.005 mm |
| seal (kelp_seal.build) | 0.242 mm | (no rowing fins) | 0.015 mm |
| shark, as written (kelp_fish.build), at the states the world sends | | (no rowing fins) | 0.037 mm |

The shark through `scene_fish.check` itself fails (281 mm): that builds it with `scene_fish.build`, which marks its pectorals as a rower's, and tries rowing states the world
never sends it. kelp_fish.build marks them as body (the written meshes have UV2 all 0, checked on all three levels), and the world writes the shark with pect, pamp, k and x
at 0: `shark()` checks exactly that. The normals: the body within its own coarseness (4.7 to 5.6 degrees at the 99th in 100, as lying straight); the side fins 32 to 48.

Everything that moves in a vertex shader reports its previous position: the plants through `W.clock` (both clocks), the fish through aq_scene_fish (the platform's).

**The dry run** (`unreal_dry ... --compile`, both TVs, `hero`): clean. 90 Custom nodes, 39 different, all through Microsoft's compiler (vs or ps as they feed), 0 wrong,
0 not checked, 378 wires. It notes that scene_still would not copy `fish_skin.hlsl` (the platform's) unless named: the step lines below name it.

**The export** (`kelp_engine export`, 3.7 min): SM_Kelp_NearBlades 1.80 M points, 2.90 M triangles, 143 MB; NearStems 0.93 M, 1.69 M, 76 MB; Far 0.64 M, 0.52 M, 44 MB.
Winding agrees on 99.6 to 99.8 % of faces, none flat. kelp.json: 18 meshes, 29 maps, the pose `hero`. The boulders' meshes have 220 (L0) and 96 (L1) faces of no size (a note,
not a fault). **Heavy**: 5.1 M triangles of plants, most of them two-sided and masked, no Nanite (they move by a vertex shader). The engine stage must time a frame
of both TVs; if it is slow, the far forest's L1 and fewer blades on the plants beyond 6 m are the first cuts (kelp_plant.build's distance detail).

## The world in its real shapes and skins, moving (one round)

The mend stage's three rounds (mend.md) already laid the skins beside the film in stills, both TVs, and close up on the shark. This stage's round is a clip:
`round1-film.mp4` in `<workspace>/assets/kelp/together/` (both TVs side by side, the top right of each picture, from 27.5 s, 2 s at 6 frames a second, 320 wide each;
`round1-film-sheet.jpg` its frames, `round1-fish-zoom.jpg` the fish by the frond enlarged):

    SCENE_FILM_SS=1 aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_skins film --at 27.5 --seconds 2 --fps 6 --width 320 --crop 0.5,0.0,1.0,0.5 --cells 6e5 --out F.mp4

(8.4 min with a pause by the gate; the first try, 3 s at 8 frames 360 wide, ran past its own ten minutes and kept nothing: the tool writes the clip only at its end.)
- Left TV: small dark fish come and go across the open water right of the column, each keeping its shape; the column's edge sways as one body.
- Right TV: a dark fish hangs at the top of the frond at the glass, slips behind its blades and out in front of them; its tail sweeps and goes thin edge on. The frond
  sways as one body, its blades trailing.
- Nothing stretches or tears, fish or blades. The fins hinge where the shape is cut by the numbers (the move check above: the fin plates within 0.01 mm of fins.py, and
  the preview draws posed(), within 0.005 mm of the shader); at 25 to 30 pixels a fish, the eye cannot judge a hinge here.
- The worst a viewer could see: **the blades do not give way to a fish** that goes among them (they move by the water alone, in the world and in the shader). A fish in a
  blade cluster sits inside it. Rare and small at the frond; not mended here (it would be a new force on the plants).
No second round: there was nothing found that this stage can mend.

## What is still wrong

1. The big two come out pale in the preview's haze (mend.md): the first thing to judge in Unreal, with the `hero` still.
2. 5.1 M triangles of plants, masked and two-sided, no Nanite: time a frame of both TVs in the engine before anything else is added.
3. Blades do not give way to fish.
4. The far forest's plants use the plain material: their blades are not cut out by the blade map (only their own shapes). At 7.5 to 30 m in haze this should not
   show; look at it in the first still.
5. The turf and urchins of the rock (kelp_plant.growth) have no places written, so the export leaves them out.

## Faults found in the common tools (worked round in kelp's own files)

- `scene_fish.find`: `import importlib.util` inside its first branch makes `importlib` local to the function, so a kind named as `module:NAME` fails with
  UnboundLocalError. Worked round: kelp_move_check names its kinds by file (`aquarium/tools/kelp_move_check.py:NAME`).
- `scene_fish.build` marks every pectoral as a rowing fin (UV2) even for a kind with no row; `posed()` then keeps it with the body and the shader swings it (the shark: 281 mm
  apart). kelp_fish.build clears the marks for the shark (an earlier builder's), and `kelp_move_check.shark()` checks it as written; scene_fish.check still reports it.
- `shader_run` cannot run open_water.hlsl's `dot(...).xxx` (a scalar's swizzle). Worked round as open_water.py check does: `) * float3(1)`.

## Next

aquarium/handover/kelp.md, "Next: in the engine".
