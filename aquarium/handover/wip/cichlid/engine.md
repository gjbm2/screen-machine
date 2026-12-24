# cichlid, stage "engine" (24 Dec 2026, begun 20:46)

The two rock tanks in Unreal, on the shared scene script, the shared fish material and the shared tank shell.

| File | What |
|---|---|
| `aquarium/unreal/Python/aq_cichlid.py` | bring, materials, level, still, live, leave; `film` and `clip` play the world's own recording |
| `aquarium/tools/cichlid_engine.py` | the shells' record, the import rows, moments of the world for stills, the recording, and which seconds are busy |
| `aquarium/unreal/Shaders/cichlid_stone.hlsl` | stone and sand |
| `aquarium/unreal/Shaders/cichlid_{fins,shade,wet}.hlsl` | fins laid back or raised; hue, and pale junior to dark-barred senior; the wet skin over the shared one |
| `draft-exhibit-cichlid.yaml`, `draft-preset.yaml` (this folder) | for the keeper to put in place |

## Run it

```bash
cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.; P=~/.venvs/sm-aquarium/bin/python
$P -m aquarium.tools.cichlid_engine record          # after any change to LIGHT there, or to the scene's shells (a second)
$P -m aquarium.tools.unreal_dry aq_cichlid "materials()" "level('south-screen','none')" "leave()" --compile
aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_engine moments --at 40,55,70 --seed 1       # the poses a, b, c
aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_engine tape --at 61 --seconds 12            # for film() and clip()
$P -m aquarium.tools.unreal_jobs add cichlid --minutes 5 --who "Aquarium scenes" \
  "scene_still --module aq_cichlid --name cichlid_x --steps materials,level,still --call \"level=level('south-screen','a')\"" \
  "scene_still --module aq_cichlid --name cichlid_x_clip --steps level,still --size 1920x1080 --call \"level=film('south-screen')\" --call \"still=clip({out}, {w}, {h}, frames=720)\"" \
  "scene_still --module aq_cichlid --name cichlid_live --steps live"
```

The last step is always `live`: it leaves the level on disk as the service opens it. Cameras: the two TVs, and nearer windows of their glass at a TV's own pixels (`south-close`, `north-close`, `south-foot`).

## Rounds (`<workspace>/renders/unreal/cichlid_r1_empty` to `cichlid_r7_*`)

1. Empty. The box and the heap read at once. Worst: water overlit and milky; sand burnt white without shadows; a ruled grey strip of sand at the glass.
2. With fish. Worst: the blue bleached to sky; the back wall darkest at the top; stones olive, the yellow mustard.
3. The world's fish at second 40. Worst: matt fish; the end mirrors torn (they are made from the picture on the screen, which has nothing of a stone's far side) and a grey line in each back corner; white dashes along the top edge.
4. A wet skin (`cichlid_wet.hlsl`), painted ends beside veiled mirrors (the painted ones were plainly better), a second, small lamp for the net of light. Worst: too much light, so that yellow and cyan clipped to flat shapes; stones like loaves.
5. Less light, darker paint, dark river stones. Beside the film for the first time the same tank. Worst: the dashes along the top still there; the yellow golden; hardly a shadow on the sand.
6. Top edge clean, lemon and orange right, scales and sheen on the flanks. The first clip. Worst: fins and outlines fray to dots in movement; rays in the water that run across the back wall in step at 0.4 m/s, like stripes; the yellow past its mark. And 31.5 ms a picture.
7. Solid fins, a darker yellow, four lamps a tank in place of six. Worst: black top corners from the shorter bar; the yellow olive in the close-up.
8. A longer bar, hung higher (.45 m): no black corners; the yellow a warm lemon with form on it; softer rays. `cichlid_r8_south` and `cichlid_r8_close` are the best stills so far. Worst: `cichlid_r8_north` with chopped
   stones. That was Nanite, not the mesh: its fine parts had not come from the disk yet. Every mesh of the scene now stays whole in memory (`bring()`), and a still after three warm-up frames has round stones (`cichlid_r9_first`).
9. The stones whole from the first frame, north beside south.
10. Sand with low swells, the pits that the fish dig, darker grains in them, and no even line at the glass (`cichlid_r10_south`, 1920x1080: first right sand). The second clip (`cichlid_clip2`: no pops, the change from frame to frame even all through).
11. The world builder's stones of 22:38, creases half as deep, stone 17 in its saddle: 
12. The same with the world's 64 fish: **`cichlid_r12_south` and `cichlid_r12_north`, 1920x1080, are the stills to judge the scene by.**

**Beside the film (`cichlid.md`):** the same tank at a glance: a dark blue room behind, worn stones with green on their tops, white sand, lemon, orange, blue and barred fish at all heights. Not as good as the film: its stones are greener and
paler, ours a browner river stone; its sand is brighter; its fish shimmer a little where ours are plain colour. In a half-second turn on the spot a fish's outline shows small steps at 1080 lines.

## What it spends

| A tank | |
|---|---|
| Lights | 4 rectangles: the bar in two pieces and the small lamp, with shadows; the bar's reflection off the front glass, without. The small lamp's own reflection is left out: 6 lights cost 5 ms more and looked the same |
| Translucent | 3 layers: the water sheet, the haze sheet, the surface seen from below. Fins are solid |
| Triangles | Nanite: a heap of about 550,000, its sand 59,950, 32 fish of 36,756 to 46,348 before Nanite thins them |
| Draws | one instanced component a mesh: 7 of fish, 4 of stone and sand for both tanks |

Graphics time as Unreal gives it, on the P4000 (GPU 1), 2560x1440 with 60 % drawn, 118 frames in the middle, **one reading each on a shared machine**: 26.4 ms at 21:53; **30.8 ms, south and north alike, at 22:44**. Of the 30.8: the lights 8.9,
translucent 4.8, the upscaler 2.9, not accounted for 2.9, bounced light 2.0, shadows 3.3, Nanite 2.3. The 4.4 ms more came with the tank shell's new surface mirror of 22:36 (translucent was 1.6, the lights 7.8); nothing of this scene's own had changed but the sand.
**Not measured: the RTX 4060, and two windows at once.** The 4060 is the faster card, but two windows at 60 frames a second are not promised by these numbers. What to take away first, if the lead finds it too slow: the bar's reflection off the
front glass (one light a tank, no shadow), then the bar as one piece.

## What the views after this one should know (planted, goldfish, home-reef)

1. **A thing that never moves needs no squash in its material.** Give its instance the size (1 / K, 1, 1) with its origin on the front glass (`dress()`, `sizes=3`), and unsquash the place and the normal inside the shader (`set_()`).
   The engine then has it where it is drawn: shadows, bounced light and "is it hidden?" are right by themselves, no `bounds_scale`, and Nanite moves no vertex. It wants a mesh in the tank's own frame, or one that stands upright and unturned.
2. The shell's own bed is put 2.4 cm under the view's sand (`UNDER` in the tool), or it shows through where the sand dips under the stones. Its row alone: the mirrors still take the bed to be where the sand is.
3. **Ends: take `painted` for now.** A mirrored end tears as soon as anything stands within 40 cm of it, and these tanks have stones there. The seam in the corners is then gone too.
4. **Hang the bar 45 cm up, not 14, and make it longer than the tank.** Under water no light runs flatter than 48.6 degrees, so a low bar leaves the top of the back wall in a dark band with an edge.
5. **`meniscus` does not thin the shell's line of glints along the waterline**, which is a row of white dashes on the picture's top edge: `record()` lifts that strip out of the picture. And with `ruffle` over about 0.1 the ripples next to the glass show the white sand, as dashes again.
6. **A small second lamp gives the net of light and most of the shadows** (5 cm square, half the bar's power). Its net also falls steeply down the back wall, as rays that run with the ripples; a lamp of 2 cm made them hard
   stripes, one of 5 cm soft ones. (It is not the haze: turning that off changed nothing.)
7. Fish: the shared skin is made for silver flanks. A coloured fish needs relief, sheen and a dark back of its own: `Wet` in `aq_cichlid.py` puts a piece between the shared skin's answers and the material's pins without touching the shared file.
   The engine's film curve greys pure yellow and pure blue; keep the brightest channel under about 0.7 and lift the saturation in the level's own grade (`GRADE`), or the body loses its form.
8. `clear=True` (fins one sees through) scatters a fin into dots: at 60 to 200 pixels a fish they fray in movement, and solid fins look better.
9. **Nanite streams**, and shows its coarsest parts until the finer ones have come: chopped stones in the first seconds after a start. `bring()` here sets the meshes' "minimum residency" to the whole mesh.
   About 1.3 million triangles for this scene, some tens of megabytes, and only while the level is open.
10. A player in Python that marks a component's render state dirty makes the engine build the fish anew each frame and forget where it was: `set_custom_data_value(..., False)`, as in `Play.pose`.

## Two questions of the coordinator's (24 Dec, 21:38)

- **Does a stone float?** All 96 stones of both tanks were measured on the drawn skin: each touches another stone or the sand (no gap over 3 mm). North stone 17 (at -.35, .29, -.57), the one asked about, does lie on stones 2 and 7, but both contacts are at the back, in the black, and its middle is 5 mm outside them:
  **from the room it reads as floating.** Its place belongs to the world's builder: see below.
- **Do fish pass through each other?** In the still asked about they only overlap in view: the orange one is 26 cm behind the glass, the yellow one 50 cm. In all three moments (72 fish each) the nearest two bodies are 18 mm apart, none inside another. Side fins not counted.

## For the world's builder

- Stones of 22:38: seen, both are right now. The numbers of the scene's `shell` are still not what is drawn: `LIGHT` in `cichlid_engine.py` is laid over them. Put its values into `scene/cichlid.json` when it is next open, and I drop `LIGHT`. Not needed for the publish.
- The world's step: see your own numbers in `world.md`. (Mine, with 72 fish: 6.28 ms in the middle, limit 6.)

## For the tank shell's builder

- The surface mirror of 22:36 (56 steps in place of 36) costs this scene about 3 ms a window more on the P4000, for a strip of the picture's top seventh. A view that has painted ends needs fewer steps.
- End mirrors: what they need is the part of the scene that the picture does not have. Until then a setting that dims and softens a mirrored end would let a view keep it.
- `tank_shell_line.hlsl`: the glint is added in full whatever the line's width (its colour is divided by an alpha it does not follow); at 1280 to 2560 across it is white dashes on the picture's edge.
- A net of light that falls down a back wall runs with the ripples' phase, all rays in step; a real shaft wanders and hardly travels.

## READY FOR A FIRST PUBLISH: the Unreal side, 24 Dec, 23:04

Look at **`cichlid_r12_south` and `cichlid_r12_north`** (1920x1080, the world's own fish, stones and light as they go out). The level is saved in its live form; no job of mine writes to it again unless the stones change.
The clip: `<workspace>/review/cichlid-3-engine/clip.mp4` (with `card.json`): 12.4 s of the world's own recording, south, 60 frames a second, 1920x1080 with as many pixels drawn as a TV at 2560x1440 gets. The change from frame to frame was measured on all 744 frames (even, no pops); four places were looked at in crops at full size: no smears or slides;
small steps on fins and outlines in the fastest turns. It shows the world as it was at 22:55.
**It waits for one line that is not mine:** "FROZEN FOR A FIRST PUBLISH" in `world.md`, with `test_scenes -k cichlid` green (the step's cost). The world's file was last changed at 23:12, after the clip.
Two things nobody has measured: the graphics time on the RTX 4060, and two windows at once.

The lines of `../platform/publish-list.md`:

1. Drafts here: `draft-exhibit-cichlid.yaml` for `aquarium/exhibits/cichlid.yaml`; `draft-preset.yaml` for `stream_service/plugins/sources/aquarium.presets.yaml`. Read from a scratch copy, both load without a fault. The keeper also:
   adds `"cichlid"` to the `exhibit` choices in `stream_service/plugins/sources/aquarium.py`; (the line in `SCENES` of `test_scenes.py` is in, the keeper's, 23:05);
   puts `<workspace>/review/cichlid-3-engine/sheet.png` (480x270) at `~/.cache/sm-fxtest/out/aquarium-cichlid/sheet.png`; commits `aq_cichlid.py`, `cichlid_engine.py`, the four `cichlid_*.hlsl`, the scene files and the world.
2. Tests, 24 Dec: `test_exhibits`, `test_service`, `test_cichlid` 58 passed (21:56); `aquarium_source` 29 passed, 1 skipped (22:25). `test_scenes -k cichlid`: the keeper's run of 23:05 has the step at 5.3 to 5.4 ms (limit 6); once more by the world's builder on the frozen files.
3. The level is saved in its live form by the last step of every job (`live`). To copy, with `publish --only`: **`Content/Aquarium/Cichlid`** (54 MB: level, meshes, maps, materials, `Shell/`) **and `Content/Aquarium/TankShell`** (0.7 MB, not live yet: its five materials,
   the lamp's light function and `MPC_TankShell` are used). `Seq_Cichlid` and `M_Cichlid_End` in the folder are leftovers and do no harm.
4. `live()` finds all seven fish meshes, each with its own material and enough room to move; every material has been drawn by stills. No start of the live service has been made: its log is the lead's to read.
5. No shared file is changed for this scene. The tank's own engine settings (`LUMEN`, `WATER_MOVES` in `aq_tank_shell.py`) are used by stills only; without them, as live, the picture looks the same (`cichlid_aslive`).
6. Stills: `cichlid_r12_south`, `cichlid_r12_north`. Graphics time: above, one window at a time; two at once not measured.
