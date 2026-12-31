# The reef's look and layout: where it stands

PC22, 23 Dec 2026. How the picture is made: `aquarium/README.md`. "Seen" means seen in a picture that Unreal drew.

The owner: "realism and verisimilitude are the main requirements -- this should be visually scintilating and enaging". 3840x2160 at 60 fps on the RTX 4060.
The reference is photographs of real reefs; `research_notes/Aquarium build/art-direction.md` and `aquarium.tools.look_check` put numbers on some of it.

## How the reef is composed

`aquarium/scene/reef.yaml` is the whole scene as data, and it is composed **for the real windows**, not for one centred pane. `reef_shape.windows()` asks
`service/views.py` for them, so no number of theirs is copied; `beside()` says how far a point is outside what they see and `on_glass()` where it falls in the picture.

- The left window looks away to the left, the right one to the right, both from a point between them. The middle is never seen: its rock is only there to join the two and to
  cast shadows, its mesh is coarse, and nothing is planted on it. Beyond each side of a picture 18 % more is planted (`MARGIN`), because the room is measured again now and then.
- **Sand:** the eye is less than a metre above it, so flat sand is a thin line. `sand.floor` makes it climb gently away from the glass. Want about 10 % of each picture.
- **Surface:** it is at `surface_y`; whatever stands high hides it. Want it across a third of each picture, so one tall mass a window and the rest low.
- **Two masses, one valley:** the left window's bommie is in its left third, undercut on the valley side; the right window's wall is on its right. Side by side they frame one valley.
- **`lanes:`** are kept low for the big schools: in and out of sight behind the masses, and forward through the valley. `aquarium.tools.reef_ways <scene folder>` counts the clear routes.
- `clear:` on an accent keeps other corals off it, so that it shows and fish can live round it.
- `anemones:` are places only (foot, normal, crown radius) for the anemone builder's animals: no mesh, nothing planted within 1.2 crowns, one small ball in the distance grid for a tall one's column.
- `colours:` holds the corals' colours by kind. `layout --paint` changes colours and nothing else.
- If the room's windows move, sketch first (below), then move masses, accents, thickets, `features` and `anemones` together.

## A change to the layout, step by step

```
export SM_DEPLOYMENT=finsbury OMP_NUM_THREADS=1 AQ_DRAFT=next
PY="taskset -c 14-19 nice -n 19 $HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools"
$PY.reef_sketch --out <png>          # the masses through both windows, and the share of open sand: 2 to 3 min
$PY.reef_mesh                        # rock and sand as meshes, the distance grid: 16 min; --tiles=x,z for only the 3 m tiles that changed, 6 min
$PY.layout                           # corals, rubble, features, reef_sdf.npz: 5 min
$PY.reef_sketch --grown --out <png>  # the same view with the corals as blobs: 1 min
$PY.reef_ways <workspace>/scene_next  # can the visitors get through: 1 min
flock /tmp/aquarium-unreal.lock ...  # then import, materials, level, and a still through each window: day_stills 0.7 --screen devtest-l
```

**`AQ_DRAFT=<word>`** sends all of this to `<workspace>/scene_<word>` and `assets/framework_<word>`, and makes the Unreal commands read from there; without it they use `scene` and
`framework`, the published reef. `unreal_server level` leaves the `reef.json` and `reef_sdf.npz` it built from in the project's `scene/`, and `publish` takes them from there, so the animals always
swim round the rock that is drawn. Once a draft is live, copy it over the plain folders (and `framework_<word>/` to `framework/` in `reef.json`).

**The fish, the beds and the routes hang on `reef.json` (`features`) and `reef_sdf.npz`.** When rock moves, tell whoever owns schools, swimming and night.

(Times: PC22, 23 Dec, with five other jobs on the same six cores.) As built on 23 Dec, with corals on: open sand 12.2 % and 13.9 %, surface 38 % and 41 % (29 % and 30 %
within 14 m), 3,935 corals and 8,134 pieces in all (the reef before: 6,372 and 11,178), 2.7 M triangles of rock and sand.

## How corals are drawn

- Colour belongs to the colony, not to the scan: each instance carries tissue colour, tip colour and its dead share (7 numbers; `CORAL` in `unreal_run.py` has the rest by kind).
- The scans' own textures were colour, normal and roughness in hundreds of scraps, which bleed into each other in the smaller copies and make square blocks. `coral_maps.py` bakes one
  map a scan instead (relief in r g, detail in b, neutral in the gaps). All textures together: 786 MB -> 221 MB (computed from the files).
- `coral.hlsl`, `coral_scan.hlsl`, `coral_model.hlsl` draw polyps, pale tips and light through thin flesh. `rock.hlsl` and `sand.hlsl` use the 2 m tiles `live_rock_*` and `reef_sand_*`.
- An instance's place in the draw order of random numbers matters: `skip_colour()` in `layout.py` keeps old draws so that a colour change does not move corals.

## Open

- **Nobody has seen any of it drawn by Unreal yet** (23 Dec, 23:00): the new layout, the corals' colours, polyps, rock and sand tiles and the new fish skin have not been compiled
  once. `wip/look/RESUME.md` says how to go on.
- Every coral alone and close (`wip/look/coral_sheet.py`, never run). Known bad cuts: `plate_5`, `leather_1`, `massive_3`; `massive_1` was twice in view at large size in the old layout.
- `fish_skin.hlsl`: scales, a flank that mirrors the water's light by direction, a dark back. For the big schools; judge neighbours against each other and against pale water.
- One bubble-tip place, right window, is hidden behind the near anemone's knoll (feature at (6.32, -0.80, -3.05)); it may need rock.
- **Render thread with two windows** (21 to 30 ms before; wanted under 14). First leads: each window is a view family of its own (`SMView.cpp`, `MakeFamily`), so the renderer's set-up runs twice;
  about 250 instanced components. Measure with `wip/look/two.sh`.

## Tried and rejected

- **No Lumen reflections**: 9 ms, nearly all on the surface, which makes its own mirror.
- **The sun carried at a quarter** (`LF_GAIN` 4): a light function clamps at 1, so caustics would clip.
- **Volumetric scattering 5.0**: washes the water pale; 3.4 stands. After changing the sun or sky in `aq_level.py`, change the same number under `built:` in `scene/day.yaml`.
- **`static const` arrays in a struct in a Custom node are zeros**; **`Time` in a vertex offset** smears in rendered film (README).
- **Yaw 90 on glTF import**, not a turned mesh: the contract's frame.
- **`largest:`** to keep one shape small deals every later coral a new shape; `recast:` swaps a single colony instead.

## Scripts in `wip/look/`

`nanite_check.py` (inside the session: a coral or rock listed under "no nanite" costs the whole frame), `coral_sheet.py` (every coral alone and close), `who_is_at.py .8,.7` (which coral is at a
point of the picture; it knows only the old centred view), `helpers.sh`, `caustic_stats.py`.
