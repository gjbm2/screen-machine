# Deep sea, run 5, stage "together"

25 Dec 2026. One builder, offline: no Unreal, no GPU. The view's Unreal side as files, checked without the engine, and the world filmed with its real shapes.
Nothing of this stage existed before this run (run 4 ended at the world and shapes stages).

## What was built

**The engine's script**, `aquarium/unreal/Python/aq_deep_sea.py`, on the shared scene module (`aq_scene.Scene("DeepSea", ...)`), only `/Game/Aquarium/DeepSea/` and its own
level `/Game/Aquarium/DeepSea/DeepSea`:
- `bring()`: the meshes and maps of `<workspace>/assets/deep-sea/deep-sea.json` (full-precision UVs: the strings' and the anglerfish's movement is in them).
- `materials(only)`: `MPC_DeepSea` (`Lamps`, 0..1, the service's `mpc:DeepSea.Lamps`; `Gain`), `T_DeepSeaPoints` (the plug-in's shared points texture: rows 0-79
  now, 80-159 the frame before), and the materials: the anglerfish (lit, masked, dithered for its clear fans), the comb jelly, the two strings (Nanomia and
  the rope), the lanternfish on the platform's fish (`aq_scene_fish.fish(S, "DeepSeaFish", water=...)`), the gear (rail, tray, rims; tangent-space maps), the
  specks, and `L_DeepSea_Lamp`, the lamps' light function (it reads `Lamps`, so the lamps go down with the service's clock).
- `level(screen, animals)`: the four lamps of the scene file as spot lights (candela = power x LIGHT, the light function on each, volumetric scattering =
  the water's haze), the water as exponential height fog with volumetric fog (density from the least of the water's three losses and its scatter, albedo
  from the scatter's colour, `scatter_tint`, and 3 m of lamp light; it starts at the glass: the room is air), the gear and the panes' rims, 6000 speck
  planes in a box outside both panes, and the shared post (`aq_level.post`; no Film* value of ours). `animals`: a pose set of the spec (`"hero"`) or `"moment"`.
- `still(out, w, h)`, `live()`, `leave()`: the shared ones.

Light and tone (docs/AQUARIUM_PLATFORM.md "Light and tone", platform/look/README.md as of this morning): light only from the lamps, which hang over the
outer top corner of each window and over the sphere (the mast); nothing from below but the weak fill; far water black; the shared post through
`aq_level.post`. The lamps' strength comes from the look's own numbers (`deep_sea_export.look_numbers`, read off `aquarium/handover/wip/hdr/grade.py`):
LIGHT = 12.68 candela per unit of the scene file's power, so that the film tool's water (linear .024, .034, .054) is what the engine's exposure shows.

**The shaders** (`aquarium/unreal/Shaders/`), each filled by `S.code` from the spec's numbers:
- `deep_sea_angler_move.hlsl`: `deep_sea_angler.posed()` in full: the body's wave by a 40-step line integral, the jaw's hinge, the five fans as sheets (five
  neighbour points each, no arrays: the engine reads constant arrays as zeros), the side fins on their arms, the rod rebuilt from its (u, s) and radius, the
  lure on its tip. `deep_sea_angler_skin.hlsl`: roughness, occlusion, the lure's glow, the clear fans' dither.
- `deep_sea_comb_move.hlsl`, `deep_sea_comb_light.hlsl`: the comb jelly's opening and its rows; its gut's dots as billboards round their own middles.
- `deep_sea_strand_move.hlsl`, `deep_sea_strand_light.hlsl`: both strings from the points texture.
- `deep_sea_water.hlsl` (the lamps' light at a point and what the water takes out beyond the engine's grey fog), `deep_sea_fish_water.hlsl` (the
  lanternfish's water, for the platform's fish skin), `deep_sea_speck_move.hlsl` (snow carried round its box by the current).
Everything that moves in a vertex shader says where it was the frame before (the record's pairs for the anglerfish and comb jellies, the old rows for the
strings, last frame's time for the specks).

**The meshes and maps**, exported by `aquarium/tools/deep_sea_export.py` to `<workspace>/assets/deep-sea/` (the spec `deep-sea.json`: 9 meshes, 15 maps,
the pose set `hero`): SM_DeepSea_Angler (72842 points), _Comb, _Nanomia, _Rope, _Lanternfish (+ _L1, _L2), _Rail, _Tray, _RimLeft, _RimRight. Each mesh is
checked by the platform's `write_spec` (finite, normals, winding, closed shells, inside out): all clean but the anglerfish's 126 faces of no size (a note).
Comb jellies and lanternfish have two variants in the world and one mesh: the second is drawn as the first (the export says so).

**The record**, `aquarium/handover/wip/deep-sea/deep-sea.yaml` (not in `aquarium/exhibits/`), with the exact list of files to publish.

## Checks, and how to run them

    G=aquarium/tools/builder_cpu.sh; P="python -W ignore -m"
    $G $P aquarium.tools.deep_sea_export                                   # every mesh, map and the spec
    $G $P aquarium.tools.deep_sea_move_check comb strings angler           # the shaders beside the Python, every vertex
    $G $P aquarium.tools.unreal_dry aq_deep_sea "bring()" "materials()" "level('south-screen')" "level('north-screen')" "level('south-screen', 'hero')" "still(TMP)" "live()" "leave()" --compile
    $G python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_deep_sea.py
    $G python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_scenes.py -k deep

- **The movement in the shaders** (`deep_sea_move_check.py`, through `shader_run`, every vertex): the anglerfish over 11 poses, worst **0.135 mm** exactly
  and **0.080 mm** as kept (float32 UVs, byte colours), typical 0.0003 mm, at 0.6 m long; the comb jelly over 4 openings, 0.0000 mm (its dots their size);
  Nanomia 0.000 mm; the rope (60234 vertices, 12 m) **0.007 mm** as kept. The lanternfish is the platform's fish (`scene_fish check`): body 0.021 mm, fins
  0.001, posed 0.002. An earlier version had the side fins 2 mm out (each point took its own reach for its neighbours'); the neighbours' reach is now in UV3.
  As half-precision UVs the rope would be 12 mm out: `bring()` sets full precision, and the check is made that way.
- **dxc** and the dry run: `unreal_dry ... --compile`: clean, 39 Custom nodes (36 different), 338 wires, 0 wrong, for bring, materials, both TVs' levels, the
  hero level, still, live and leave. It notes `fish_skin.hlsl` is read and not copied by scene_still: the platform's own, already in the project.
- **Tests**: `test_deep_sea.py` all pass (18 with this run's two new ones: the lamps' clock, the anglerfish's backs); `test_scenes.py -k deep`: 8 pass; the
  cost, after the mend's righting change, 3.5 to 3.6 ms a tick in the middle, under 5.2 for 95 in 100 (scene.ms 6.0).

## Rounds of looking (the world with its real shapes, both TVs, cheap films)

The film tool draws every animal with its real mesh, placed by the same sums as its shader (`deep_sea_film.py`; the mend stage's rounds m1 to m3 are
also on the real shapes). Kept in `<workspace>/assets/deep-sea/world/` (not in the repo): `t1.mp4` (world 1 from 166 s, 8 s, both TVs at 640 x 360, 15 a
second, `SCENE_FILM_SS=1`), `t1_others.jpg`; strips of it at 8 a second in the scratch folder.

    G=aquarium/tools/builder_cpu.sh; M="python -W ignore -m aquarium.tools.deep_sea_film"
    $G env SCENE_FILM_SS=1 $M clip 1 166 8 t1 640 15
    $G env SCENE_FILM_SS=1 $M strand 1 160 t1

**Round 1** (`t1`). The anglerfish 0.4 m out in the right window, cropped from 16 frames at 8 a second at three times: the fans and side fins stay on
the body where they are cut from it through the whole stroke, the rear bends as one S into its fan with no edge, the jaw and teeth hold together, the rod
stays in its groove with the pearl on the knob; nothing stretches or tears. Its size against the window (a fifth of its height at 0.4 m) is the film's
at 0:20. The rope's 12 m drift as one piece in front of the gear with their hanging threads whole; the comb jelly at 0.7 m rolls with its rows and its gut's
dots in place; the lanternfish dart, small and silver. The three worst differences:
1. The comb jelly near the left key lamp is a hard white outline with rainbow rows, the brightest thing in that window (the film tool's shell light; the
   engine's comb material is its own and the first still will say).
2. The left window's inner top corner is a little bluer than the rest of its water (the mast lamp: see mend.md).
3. The anglerfish's side fans are pale grey sails and the inside of its mouth is lit red: the film tool's material, the engine stage's to set.
None is a fault of shape or movement, so there is no second round.

## What is approximate, and what the engine stage must look at first

1. **The water's strength in the engine is worked out, not seen.** `FOG_PER_M` (the engine's fog_density for an extinction of 1 a metre: it reads
   density/1000 a cm, so 10) and LIGHT are sums; the first still (job 4 of "Next: in the engine") corrects them.
2. The engine's lights lose no colour on their way through the water; the fog takes the least of the three losses, and each material takes out the rest
   itself (`DSW.tint`) on the path lamp -> it -> eye. The beams in the fog are therefore greyer than the films'.
3. The anglerfish's material is a plain lit first version: its velvet skin, the skull's warm glow, the normal map (exported, not yet used) and the pearl's
   bloom are the engine stage's (the keeper's list).
4. Strings drawn in a posed still have no points in the texture unless the service runs: a posed still shows the anglerfish, comb jellies and lanternfish only.
5. The specks are a fixed scatter carried round a box; the box's wrap is invisible only if the box is larger than what the lamps reach.
