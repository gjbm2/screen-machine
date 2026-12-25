# Goldfish, Run 5, stage "together": ready for Unreal, offline

Started 25 Dec, during the mend stage's waits (the processor queue). Nothing here has run in Unreal.

## The files

| File | What |
|---|---|
| `aquarium/unreal/Python/aq_goldfish.py` | the scene script on `aq_scene.Scene("Goldfish", tank=True)`: `bring, materials, level, still, live, leave`. Materials: `fish` (the platform's one fish material, `FishClear`, with `goldfish_move.hlsl` as its own movement and an instance a paint), `set` (stones, castle, pot: colour in the points), `leaf` (grass and leaves, two-sided, light through), `gravel` (points' colour times the tiled grain map, the grains' relief on the bed's normal). `dress` puts the shell of each TV and each tank's set as one instance made 1 / K as deep (the cichlid's way: no vertex movement over three million triangles of Nanite) |
| `aquarium/unreal/Shaders/goldfish_move.hlsl` | the ryukin's own movement inside `fins_move.hlsl`: stalk, the two fans (a butterfly since the mend), their cloth, the limp top fin, the small pair, the belly fins, the mouth |
| `aquarium/tools/goldfish_engine.py` | `record`: `tank_shell.json` (both tanks through `tank_shell_export`, with this stage's light over the scene file's `shell`, and a close camera of each TV) and `goldfish.json` with the poses; `moments`: the world at some seconds as poses |
| `aquarium/tools/goldfish_move_check.py` | the shader's text from the wire beside the same movement in numpy from the world's own numbers, every point of the mesh over a stroke, in millimetres |
| `aquarium/handover/wip/goldfish/goldfish.yaml` | the first record for the scene switch, and the list of files to publish |

## How to run (all through the processor gate, one job at a time)

    CPU="aquarium/tools/builder_cpu.sh python -m"
    $CPU aquarium.tools.goldfish_props export                 # meshes and maps (16 min, 1.7 GB at its peak: alone in its job)
    $CPU aquarium.tools.goldfish_engine record                # tank_shell.json and goldfish.json (with the hero's pose)
    $CPU aquarium.tools.goldfish_engine moments --at 40,55    # the world's own fish at 40 and 55 s, as the poses a and b
    $CPU aquarium.tools.goldfish_move_check                   # the shader beside the Python, mm
    $CPU aquarium.tools.unreal_dry aq_goldfish "bring()" "materials()" "level('south-screen', 'hero')" "level('north-screen', 'a')" "still(TMP)" "live()" "leave()" --compile

The two scene_still steps need no `--shaders`: the driver copies `aq_goldfish.py`, the `aq_*` modules it imports, and the shaders they name (`goldfish_move.hlsl`,
`fins_move.hlsl`, the shell's). `fish_skin.hlsl` is the reef's own, which the session has loaded by itself (the dry run's note says so).

## What was checked, and how it came out (25 Dec)

- **The export** (`goldfish_props export`, alone): 11 min 36 s, 1.49 GB at its peak. 15 meshes, 14 maps (mend.md).
- **`goldfish_engine record`**: `tank_shell.json` for both TVs (each 4 cubes, 3 mirrors, 1 line, 2 sheets, 7 lights, 8 stand-ins) and the cameras of both TVs
  and of `south-close` and `north-close`; `goldfish.json` with the hero's pose. **`moments --at 40,55 --seed 1`**: poses `a` and `b`, 9 fish each.
- **The move check** (`goldfish_move_check`): the shader's text, fed from the wire records as Unreal gets them, beside the same movement in numpy from the
  world's own floats, every point of the mesh but the rowing side fins (fins_move's, the platform's own check) over the stroke of the fish whose tail swung
  most: worst **0.864 mm** on an 11.5 cm fish (the wire's 16-bit numbers), under the 1 mm the check asks.
- **The move check per part**: fish 3 (paint 4), 4 s from 30 s of seed 1, its swing -1.43 .. +1.43 rad, 60 frames, 26,800 points: stalk and mouth 0.090 mm,
  top fin 0.088, the small pair 0.057, the fans 0.864, the belly fins 0.012. Run again after the Sail packing below: the same.
- **`unreal_dry` with `--compile`**, on bring, materials, level for both TVs and the close window, still, live, leave: every call ran. One fault, the fish's
  `fins move` node: 33 inputs, and a vertex shader's input signature holds 32. Fixed in this scene's files: the belly fins' lean (`Sail`) now rides in
  `Top.w` (goldfish_move.hlsl, goldfish_fish.py's `OWN_IN`, aq_goldfish.py's `gold top` node). One node not checked: aq_scene_fish's `lit` reads the shared
  collection's `Lamp`, which the stand-in does not make. After the fix: **dry run clean** (21 Custom nodes, 192 wires, every one compiled by dxc).

## The world filmed with its real shapes (round 1 of at most 2)

In the scratch folder `/tmp/claude-1000/s/881950641706/scratchpad/goldfish-5/`, all through the gate with `SCENE_FILM_SS=1`:

    goldfish_film take w5.npz 40 --seed=2 --after=20                        # 7 s of processor
    goldfish_film film w5.npz w5.mp4 0 10 640 15                            # both TVs, plain colours, grey tanks: 3 min 24 s
    goldfish_film strip w5.npz w5_strip.jpg 0 1.5 12 640
    goldfish_film near w5.npz n5a.jpg 1 14.0 .1 24 320                      # the calico nosing at the glass, from beside
    goldfish_film near w5.npz n5b.jpg 0 20.0 .1 24 320                      # the red fish roaming up
    goldfish_film real w5.npz r5L.mp4 LEFT -.05 -.22 .60 9 8 640 15 --still=still_L.pkl     # the painted fish in the real castle tank: 10 min

What was looked at: the strip (12 moments of both TVs), four frames of `w5.mp4` at full size, both `near` sheets and a crop of four of their frames at four
times the size, and `r5L.mp4` as eight frames a second apart and four running frames.
- **Hinges and tearing.** The fans hinge at the stalk where the mesh is cut, and swing and open with it; the top fin bends as one sheet from its foot; the side and
  belly fins stay on the body. No gap, no stretched triangles and no fin through the body in any frame looked at. Four running frames: the fans' cloth moves
  smoothly from frame to frame.
- **Sizes.** A fish is about a tenth of the picture's width, as the layout has it; beside the castle's arch (17 cm) and the stones a fish reads as a goldfish.
- **How they live** (the take's own count and `where`): most fish browse nose down on the gravel at the front and in the open middle; one noses along the glass
  (the calico, 9 to 20 s), one hangs high in the right tank's back corner, the red fish roams up and across both tanks, and at 36 s one goes through the
  castle's arch. Nothing stands still for long, nothing darts.
- **What is still different from the film**, nothing about the movement's kind: the fins' clear edges are dots in this drawing (the engine's veil is
  smooth); the fish face away from the glass in more of the frames than in the film, which is how their habits fall in this take, not a fault to stage.
No second round: there was nothing a viewer would see to change.

## The tank and the light

- **The tank** is the shared shell, not built here: `goldfish_engine record` turns each tank's `shell` block of `aquarium/scene/goldfish.json` into
  `tank_shell.json` through `tank_shell_export.write`, and `aq_goldfish.dress` begins with `S.shells(st)`, which calls `aq_tank_shell.shell` for each TV.
  Two enclosures in one world, the castle tank's origin at x -1.99 m and the stone tank's at +1.99 m (3.98 m apart, each 1.65 m wide), squash K 1.36. The
  cameras: both TVs (and the devtest pair the shell adds) from the standing eye (`eye_back` 1.5, `eye_drop` .065, strength 0), and `south-close` and
  `north-close`, the same eye looking at a part of each glass. No file of the shell was edited.
- **Light and tone** (docs/AQUARIUM_PLATFORM.md, "Light and tone"; platform/look/README.md as it stood on 25 Dec): `LIGHT` in goldfish_engine.py lays a dark
  painted back (.055, .080, .095), a bed of wet albedo .40/.36/.29 and a darker veil over each shell; `LAMPS` puts a bar lamp over the middle-back of each
  tank, turned down, and a small lamp over the open gravel near the glass, so the light comes from above in pools and the back falls away. The set is default
  lit, so the lamps and the shell's shade fall on it. The post is the shared one (`aq_level.post`, called by aq_scene's `level`); aq_goldfish.py sets no
  Film* value. First try, to be judged on the first empty still (goldfish.md, "Next: in the engine", step 4).
