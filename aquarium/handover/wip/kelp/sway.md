# Kelp: the sway, each frond its own (27-28 Dec)

The owner, 27 Dec, having watched it on the TVs: "the kelp all moves in perfect unrealistic sync. it should all wave more convincingly and organically."

## Why it was in sync (measured)

- Each vertex carried only its **plant's** numbers (UV2 foot and top, UV3 place). The shader moved it by the water's travel at the plant's top times one
  height curve. So **every frond and blade of a plant moved as one rigid piece**, and every plant used the same curve, delay and travel.
- The swell trains are 53 m and 34 m long, so across one TV the plants were within 0 to 1 s of each other in a 7.2 s swing (correlation 0.83 median
  with the near column). Every plant had the same travel (0.065 m sd).
- Measured on a moving picture (`syncmeasure.py`, below; the same measure on every clip): the old rule gives 0.82 between neighbouring parts of the
  picture and still 0.76 across it, with a **lag spread of 0.05 s**: lockstep.

## The films, and what they show (the same measure)

| 20 s, sideways movement of a grid of cells | neighbours | a third of the picture apart | across | lag spread |
|---|---|---|---|---|
| Exhibit film (kelp.md, 33:20; a surge machine, so more regular than the sea) | 0.77 | 0.64 | 0.60 | 0.31 s |
| Monterey Bay Aquarium kelp cam recording (pdXSDV9fX4g, 1:00:00) | 0.90 | 0.41 | (camera drift) | 1.6 s |
| Ours, before | 0.82 | 0.77 | 0.76 | 0.05 s |
| Ours, after (processor drawing of the left TV's meshes) | 0.80 | 0.67 | 0.62 to 0.68 | 0.22 s |
| Ours in Unreal, before (private_engine, south, 20 s) | 0.91 | 0.88 | 0.82 | 0.06 s (flutter 3 %) |
| Ours in Unreal, after (build session clip, south, 20 s at 15 fps) | 0.87 | 0.75 | 0.66 | 0.28 s (flutter 14 %) |

The clip, the film beside ours before and after: `<workspace>/review/kelp-sway/kelp_sway_film_before_after.mp4` (20 s, 1920 x 360).

Seen in the films: the surge is a travelling wave and stipes further off lag; each stipe has its own length, floats and stiffness, so its own timing;
blades flutter faster on top (12 to 30 % of the movement above 0.5 Hz); the canopy at the surface drags; stipes bend along their length.

## The model now (kelp.py `frond_move`; Shaders/kelp_plant_move.hlsl draws the same; numbers in kelp.json `set.column`)

- **The water:** the swell trains (the world's own, `ow.carried`) at the plant's top, plus three slow **surges** (`surge`: 3.6 to 7 m long, 12 to 22 s)
  that roll through the forest and are felt where each point stands, so plants a few metres apart are seconds apart in them.
- **Each frond's make**, from its seed and its length: floats (lift 0.55 to 1.45) and stiffness (0.55 to 1.45). It follows the water late by
  `late_s * sqrt(L / 6.6) * stiffness / lift` (0.3 to 3 s; a first-order lag, so a late one travels less far); its top later than its foot (it bends
  along its length); a stiff one straighter than the column's table; its **own sway** at its own period (11 s * sqrt(L / 6.6) / sqrt(lift)), an
  ellipse in a direction of its own that waxes and wanes, up to 0.14 m at the top. The **canopy** (the last metre under the surface) 0.7 s later and a
  quarter less far.
- **Blades** follow their stem later the further out (1 s a metre, as before) and **flutter**: a wave along the blade at 0.45 to 1 Hz each, 3 cm at
  0.6 m out, stronger as the water streams past it (slack at the turn).
- Every period is a whole number of cycles in the plug-in's 3000 s clock: nothing jumps when it starts again.
- **The data**, no new UV channel: UV1.y = 256 * the frond's length (decimetres) + its seed (0..255) + the blade's seed (0..1, 512ths), from
  `kelp_plant.build`'s new `frond` and `bseed` per point (a fixed hash, so the coarse shadow copy is the same forest). The far forest: a seed a stand.
- **The world's stems** (`Stems`, the animals' solids) move as the plant's middle frond (no seed): swell, surges, delays.

## Cost (P4000)

| | before | after |
|---|---|---|
| 25 Dec method (120-frame profiled clip, 2560 x 1440 at 50 %, no animals; median GPU of drawn frames) south | 22.86 ms (`kelp_c4_south`) | 23.39 ms (`kelp_sway_c_south2`) |
| the same, north | 19.93 ms (`kelp_c4_north`) | 20.47 ms (`kelp_sway_c_north`) |
| private_engine as live (HDR, resolution 0.5, animals), south | 37.9 fps, GPU 25.3 ms (`kp_before_s`) | not measured (below) |
| the same, north | 44.1 fps, GPU 21.9 ms (`kp_before_n`) | not measured (below) |

About +0.5 ms a frame (2 to 3 %): the vertex shader asks the swell a second time for a blade and adds a few sines.
The private_engine "after" runs (4 tries, 28 Dec 02:00-03:00) never drew a first picture: the editor binaries compile the two changed
materials' shaders at start, and its card guard (7.7 GB) ended it first each time (the first "before" try at 23:12 did the same while it compiled
everything). Live runs the slot's cooked program, whose shaders are compiled when the slot is made, so this is the test's path, not live's;
measure live fps after the publish.

## Checks

- `kelp_move_check plants`: the shader beside the Python on every vertex of the three meshes, 24 moments: ALL WITHIN, worst 0.14 mm, typical 0.027 mm.
  Whole periods are picked so that 32 and 64 bits agree (the second sway axis and a blade's rate in exact integer steps); a frond whose own period
  sits within 1e-3 of a rounding edge can still pick the next whole period (it stays whole either way): counted apart, 0.1 % of vertices.
- Reach: 31.8 cm at most (`aq_kelp.PLANT_CM` 36; `kelp_engine.SHADE_M` 0.27 -> 0.34 so the coarse copy never swings into a picture).
- World: `test_kelp.py` and `test_scenes.py -k kelp` 15 passed; `test_the_animals_water_is_the_plants_water` cannot run in a /tmp copy (the test
  sandbox will not isolate there), passes in the repo, and touches nothing changed. Pickle: build, settle, pickle, read back, 30 ticks: messages identical.

## Tools

`wip/kelp/sway_tools/syncmeasure.py` (system python3 with OpenCV: `python3 syncmeasure.py CLIP.mp4 --secs 20 --grid 16,9`; optical flow on a grid,
correlation by distance, lag spread, periods, flutter share) and `sway_tools/splat.py` (the TV's meshes as specks moved by the old or new rule; run
from a tree with the new kelp.py, through builder_cpu). Kept here, not in aquarium/tools/.
