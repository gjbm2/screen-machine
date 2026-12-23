# The reef's look: where it stands

Written on the laptop, 23 Dec 2026, 18:30, by the successor of the agent that built it. For how the picture is made, read `aquarium/README.md`
first; this note says what is finished, what is wrong and what to do next. "Seen" means seen in a picture Unreal rendered with shader model 6.
"Reasoned" means nobody has looked.

## What was asked

The owner, 23 Dec: "realism and verisimilitude are the main requirements -- this should be visually scintilating and enaging", "proprely built". By name:
light in volumes in the water, the surface seen from below, sun rays, iridescence, caustics that move as the surface changes, distance limiting
visibility. Measured targets are in `research_notes/Aquarium build/art-direction.md` and `underwater-look.md`; `aquarium.tools.look_check` tests a picture against them.

Mine: `aquarium/unreal/Python/` (`aq_materials` except its `fish()`, `aq_level`, `aq_import`, `aq_lib`, `aq_waves`, `aq_render`, `aq_fish` (animals in
stills), `aq_quality`, `rc_client`), `aquarium/unreal/Config`, all of `aquarium/unreal/Shaders/` except `fish_move.hlsl`, and
`aquarium/tools/{unreal_run,unreal_server,bench,look_check}.py`. `fish()` and `fish_move.hlsl` are in `single-fish.md`; `surface.hlsl` and
`sun_light.hlsl` are to be replaced by the FFT sea, `sea.md`.

## State in one paragraph

The whole chain works by command: import, materials, level, still, film, bench. The reef reads as a real reef from a normal distance: deep blue water,
distance fading correctly, layered coral, fish in the right scale. It is not yet near-photoreal close up. The faults that give it away, worst first:
the water surface's flat white flakes, a few badly cut corals in the right foreground, coral that looks like dry skeleton, and weak sun rays.
**All look code is in git** (commit 6f2c1dcb plus three lines added to the README since); nothing of it waited in a scratch folder.

## Faults

| Fault | State | Evidence |
|---|---|---|
| **Glints are flat white flakes** | **Not fixed** | Seen in f7, r3.4, m1. Every glint is one even white with a hard edge, up to 30 px long at 2560 px, jagged like a comb where thin. The surface between them is almost flat. Cause (reasoned): the edge of Snell's window switches in a pixel or two, and `disc` is far above white, so it clips to one tone. The soft rim (`smoothstep(0, .55, ct)`) did not cure it |
| **Sun rays faint** | **Better, not good** | Seen. In f7 hardly visible. `volumetric_scattering_intensity` 1.7 -> 3.4 and the ray threshold .75 -> .85 (gain 2.6 -> 3.0) give soft broad beams right of centre in r3.4 and m1. No crisp single beams. 5.0 was tried (r5.0) and rejected: it washes the water pale |
| **Sliced coral faces** | **Not fixed** | Seen, right foreground. The tall flat slab at (.815,.77) of the picture is `plate_5`, placed at scale 1.33; its colour texture breaks into square blocks there. A pale slab covered in black specks at (.90,.72) is `leather_1` (its polyps came out as dark spikes). A smooth lump cut flat behind them at (.755,.72) is `massive_3`. Names from `who_is_at.py`, the nearest candidate, checked by position and not by hiding them |
| **Corals brown** | **Not fixed; partly on purpose** | Seen. The art direction says living coral is dark brown, and look_check likes the share (.66). But as a picture it is short of colour: apart from the sea fans, a few green brains and pink tips, everything is one grey-brown |
| **Coral looks like dry skeleton** | **Not fixed** | Seen. The big table coral (`table_3`) is pale grey bone without polyps; `massive_1` is smooth and appears twice in view at large scale |
| **Dead twigs on the sand** | **Not fixed** | Seen. Rubble pieces stand upright in the front sand like dead shrubs. They should lie down and be fewer (3,140 pieces) |
| **Smeared fish** | **Not seen in the film; not judged live** | In m1 (offline film, 1280 x 720 at 100 %) slow fish hold sharp edges with no trails over six frames in a row. Fast fish were not in it. Live, with upscaling from about half size, nobody has looked. Smeared **soft coral** had a known cause and is fixed (seen in g1): see "Tried and rejected" |
| **60 cm vertex limit in `M_Fish`** | **Not fixed** | `fish()` in `aq_materials.py` sets `max_world_position_offset_displacement=60.0`; `species.json` asks 95 for `reef_shark` (all others ask 60 or less). The shark's tail tip needs about 66 cm (computed), so it is held short and the plug-in logs a warning. Set 95.0, run `unreal_server materials fish`. If the new movement model changes the reach, take the largest `wpo_cm` |
| **`live_rock` and `reef_sand` tiles unused** | **Not fixed** | `make_environment.py` makes them (2 m tiles, base, normal, orm, in `<workspace>/assets/environment/`). `unreal_run.prepare()` still loads `assets/sand/coast_sand_01_*` for `M_Sand`, and `M_Rock` has only procedural noise (`T_Rough`) |
| **Vertical line through the picture** | **Fixed** | A speck of marine snow whose corners wrapped round the box one by one. Seen in f6, gone in f7 and r3.4 at the same place |
| **Lit reef slightly too bright** | **Open, small** | look_check: .22 to .245 against .08 to .20 |
| **Marine snow barely visible** | **Open** | Seen. `SNOW_LIGHT` .9; judge it on a full-size screen first |
| **Iridescence** | **Built, not judged** | A thin-film colour on the flanks (`fish_skin.hlsl`). No close-up of a silver fish was rendered to look at it |
| Fish upright in the water, on end or head up | Movement, see `single-fish.md` | Seen in m1 |

## Pictures

In `<workspace>/renders/unreal/<name>/0000.png` **on the laptop only; they are not in git or in the asset pack**. f1 to f7 are the steps in order, `r3.4` is the latest
still (2560 x 1440 at 66 %), `r5.0` the rejected shafts, `m1` the film: 180 frames, 1280 x 720, 3 s from t = 60 s, also `renders/clips/try_motion.mp4`.
Before 13:58 on 23 Dec everything was drawn without shader model 6 and proves nothing. The 10 s 2560 x 1440 film that was planned (`reef_first.mp4`) was never made.

**look_check**, all with `--water .56,.62`:

| | wants | r3.4 | m1 frame 90 |
|---|---|---|---|
| lit reef, mean luminance | .08-.20 | **.234** | **.220** |
| brown to olive share | .6-1 | .660 | .656 |
| warm pixels | .10-.30 | .102 | .106 |
| reef spread / mean | .8-1.5 | .967 | .979 |
| brightest 1 % | .35-.80 | .625 | .580 |
| water, top / reef line | 2-3 | **3.37** | 2.99 |
| water green / blue | .25-.50 | **.505** | .454 |

A fish in the measuring strip shifts the two water lines, so they are only good to about 10 %.

**Caustics over time** (`--frames m1 --fps 60`, first time this was run): contrast .30 on the far sand (patch .56,.83,.06,.04), .38 on the front sand (.34,.89,.06,.05), .42 on coral
(.17,.80,.05,.05; sway is in that one), wanted .10-.28. Flicker peak 1.0, .67 and 2.7 Hz, wanted .6-1.2. Sliding .28 to .55, wanted under .6: the pattern changes shape and does not just drift.
Only 3 s, so the low frequencies are rough. They are sharper than the target on purpose (the owner asks for visible caustics); judge them in motion.

## Speed

`aquarium.tools.bench`: the level alone, live, no fish, no plug-in, no encoder; 2560 x 1440 at 60 %, "laptop" quality, on the laptop's RTX PRO 1000 (8 GB, 60 W).

| Run | Frame, median (95 %) | GPU, median (95 %) | |
|---|---|---|---|
| b2, now1 | 88, 127 ms | 86, 123 ms | meshes without Nanite data |
| **now2, 16:38** | **12.0 (15.4) ms** | **8.2 (12.9) ms** | after the repair |

now2's largest passes, ms: Nanite visibility 1.5, upscaling 1.2, Nanite base pass .9, shadows 1.4, lighting .4, fog .3. The builder's own record never got as far as reading now2 and still calls
the cost unsolved; the csv says it is solved. **Not measured:** 4K (the contract, `docs/AQUARIUM.md`, quotes 28.7 ms for an earlier version), the stronger shafts (no extra pass, so should be free: reasoned),
or anything on PC22. From 17:48 the laptop's card was power-capped between 10 and 72 W; no timing after that counts.

## Specific to the laptop: measure again on PC22

- All of "Speed", and the choice of `QUALITY["laptop"]` in `aq_quality.py`. "beauty" has never been timed live. The RTX 4060 also has 8 GB; the textures alone are about 1.2 GB.
- `--percent 60` or 66. At a true 4K the glints and coral edges will look different: judge faults at the size the TV shows.
- Paths come from `deployment.yaml` (`host.*`), none are in the code. The lock is `/tmp/aquarium-gpu.lock` for everything that uses the card.
- **The laptop's copy of the engine was altered.** Early level builds saved the reef (last at 15:19) over `Engine/Content/Maps/Entry.umap`. It was repaired at 16:16 by emptying it again
  (28,688 bytes, with `Entry_BuiltData.uasset` 25,344 bytes), and it works, but it is not Epic's file. If PC22 gets its engine as a copy of the laptop's folder, run Verify in the Epic launcher once. `aq_level.py` now refuses to do this.

## Workspace things git does not hold

| In `<workspace>` | How to get it |
|---|---|
| `assets/` (with `environment/`), `scene/reef.json`, `scene/reef_sdf.npz` | the asset pack, or the tools: `docs/PC22_AQUARIUM.md`, section 2 |
| `unreal/made/` (noise, polyps, sky, snow mesh, textures pulled out of the GLBs) | made by any `unreal_server` command that prepares the scene |
| `unreal/Aquarium/Content/Aquarium/` (`Reef.umap`, materials, meshes) | `import`, `materials`, `level`. On the laptop: 37 s, 4 min, 24 s |
| `unreal/Live_a`, `Live_b` | `publish`. The laptop's live copy dates from 16:44, **before** the stronger shafts |
| `renders/`, `unreal/bench/*.csv` | do not travel; not needed |

## Next steps, in order

From the repo root, `PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools"`, with `SM_DEPLOYMENT` set.

1. **Get the same picture.** After the set-up in `docs/PC22_AQUARIUM.md`:
   ```
   $PY.unreal_server start; $PY.unreal_server import; $PY.unreal_server materials; $PY.unreal_server level
   $PY.unreal_server render --name pc1 --size 2560x1440 --percent 66 --t 60
   $PY.look_check <workspace>/renders/unreal/pc1/0000.png --water .56,.62
   ```
   Right: no line with FAILED, about 11,180 pieces placed, and look_check near the r3.4 column above. Look at the picture yourself, whole and in crops.
2. **Check Nanite, then time it.** `$PY.unreal_server py "$(cat aquarium/handover/wip/look/nanite_check.py)"` must list no coral or rock under "no nanite".
   Then `$PY.bench --size 2560x1440 --percent 60` and `--size 3840x2160 --percent 50`. Right: tens of ms means a mesh lost its Nanite data, not a slow card.
3. **The shark's limit:** 60.0 -> 95.0 in `fish()`, then `materials fish`. The plug-in's `wpo_cm` warning goes.
4. **The surface and its glints:** put the FFT sea in (`sea.md`) rather than repair `surface.hlsl`. Whichever draws it: glints must have a bright heart that falls off over several pixels, must
   thin to nothing, and must not clip to one tone. Then the rays, from the same sea; both light the same caustics.
5. **Rays**, if still weak after that: the sun stands 92 degrees to the right of the view (`sun.azimuth_deg` in `reef.yaml`), where shafts scatter least towards the eye. Try 55 to 70, then `reef_mesh`, `layout`, `import`, `level`.
   Do this before raising the scattering further. `day.yaml`'s `sun.dir` under `built:` must then follow.
6. **The three bad corals.** Drop `plate_5`, `leather_1` and `massive_3` from the front, or limit their scale to 1, or rebuild them (`assets_scans.py`, `assets_picks.py`). 75 plate corals stand at a scale above 1.2.
   Look at every coral once, alone, close, in Unreal: nobody has. `$PY.assets_check` tests the contract, not the looks.
7. **Living coral.** More spread of colour between colonies (`tint` in `layout.py`, `Tissue` in `CORAL`), stronger polyps close up (`Polyp`), and light through thin edges. The reference is a photograph, not the target number.
8. **Rock and sand tiles.** In `unreal_run.prepare()`, point `T_SandColor`/`T_SandNormal` at `environment/reef_sand_*`, and give `M_Rock` `live_rock_*` as `BaseTex` and `NormalTex`. The shaders sample for a different tile size and mean colour:
   `sand.hlsl` divides by the old mean (.33, .27, .20) and scales by .85 per metre; the new sand's mean is (.565, .448, .327) and its tile 2 m, so .5 per metre. `rock.hlsl` does not sample `BaseTex` yet: use the two-plane projection in `aq.hlsl`.
9. **Rubble:** lay the pieces down and thin them out (`rubble_per_m2: 120` in `reef.yaml`).
10. **A film to judge motion:** `$PY.unreal_server render --name clip1 --frames 600 --size 2560x1440 --percent 66 --t 60 --mp4 reef_first.mp4`. m1's 180 small frames took 43 min on the laptop, nearly all of it waiting for the card and starved of power. Then `$PY.publish`.

After changing the sun's strength, colour or direction, or the sky, in `aq_level.py`, change the same number under `built:` in `aquarium/scene/day.yaml`: day and night are worked out from it. The volumetric scattering is not among them.

## Decisions, and what was tried and rejected

- **No Lumen reflections.** 9 ms, nearly all spent on the surface, which makes its own mirror.
- **Water as one fog extinction plus corrections.** The engine's fog has one extinction for all colours. SIGMA is (.300, .150, .130) per metre; the fog carries .130 and the shaders the rest. Brighter water colours were tried and looked like a swimming pool.
- **The sun carried at a quarter** (`LF_GAIN` 4): a light function clamps at 1, so caustics would clip.
- **`static const` arrays in a struct in a Custom node are zeros.** The waves are unrolled by a macro.
- **`Time` in a vertex offset** gives a wrong previous frame in Movie Render Queue, and everything that sways smears. Phase from the material collection instead, and movable instances.
- **Caustics:** slopes .16, .14, .08 and longest waves up to 4.5 m rejected for .10 and 2.6 m; blur .05 -> .012 m; floor .42 -> .30. Longer and softer gave blurred blobs. `caustic_stats.py` repeats the numbers: std/mean .72, .81, .85 and 2.55, 2.10, 1.70 Hz at 2.2, 3.0, 4.2 m.
- **Shafts at 5.0** rejected (above).
- **Yaw 90 on glTF import**, not a turned mesh: the contract's frame.
- **One session, pushed into.** No editor window, ever.

## Weak spots the other builders reported that are still open

From the results of the asset, reef, plug-in, service, scene, world and review agents. I checked in the code what a search could settle and left out what is fixed (last list). "Checked" = I looked; otherwise it is their word.

**Assets**
- `live_rock`, `reef_sand` unused (checked). The blue starfish (`star_1`) is built and never placed (checked).
- Modelled fish look more drawn than the scanned ones. The sweetlips is a grey adult. Some scans have open mouths.
- `leather_1` and `leather_2` have dark spiky polyps (seen, above).
- Not looked at after their last recolouring: `finger_2`, `brain_2`, `brain_5`, `massive_2`, `massive_4`, `plate_4`, `pocillopora_2`, `_4`, `_5`.
- Folded side fins on swimming fish, and the eagle ray's tail (reaches z +1.1), not seen in motion.
- About 904 MB of coral and 294 MB of fish textures on the card.

**Reef layout**
- `dead` (share of a colony that is dead, on 603 pieces in `reef.json`) is read by nothing (checked): `unreal_run.py` uses one share per kind.
- Far denser than the brief's 420 colonies in the window: 2,837. `packing.per_m2` (24) lowers it.
- `plate_4` is a thin upright slab, capped at 16 cm. Pieces are kept apart by spheres only, so some pass through each other.
- Views further out than x = 4.2 m either side untested. The ground is 3 m tiles: cracks at the joins and Lumen's treatment of them not looked for.

**Plug-in and encoding**
- Two 2560 x 1440 windows do not fit the laptop's card; two at 1920 x 1080 ran at 43 fps. Sizes above 4096 x 2304 untested.
- About 100 frames are lost in the first seconds after a window opens. The path where the encoder's queue overflows is untested.
- The card ran at 85-86 C.

**Service, scene and mode**
- Two screens with real video: never run. PC22: configuration only.
- First video may take up to 300 s (`--start-s`) after a cold start; the poster shows meanwhile.
- Decoding beside a busy card took 5 to 17 ms of the 16.7 available; the worst run lost 316 packets. Later measures: `README.md` here.
- The poster saved when a view closes, and other render sizes, untested.
- `src/pages/Room/SessionRecord.tsx:108` says "drawing-room", which fails `smconfig/tests/test_no_site_values.py` (text checked, test not run). Not the aquarium's, but it blocks that test.
- The root `README.md` does not mention the aquarium or its venvs (checked).

**World**
- Movement was tuned by eye from stills; trevally overlapped in about 2.7 % of cases; the tick's cost on PC22 is unknown. All being reworked: `single-fish.md`, `schools.md`.

**Night**
- No Unreal picture exists for any hour but noon. Night values are guesses; the sky's colour cannot be changed live. `night-and-soak.md`.

**Endurance**
- Nobody has run Unreal for hours. Snow, waves and the sea repeat on a clock that wraps (waves 600 s, snow 3,000 s); the wrap was reasoned, never watched.

**Reported and since fixed** (checked in the code, not in a run): the sign of roll in `unreal_run.py`; the shark's mesh name; meshes without Nanite data; a visit that never ends (`Pass.due` in `streams.py`); settings that change
while they are being sent, and a control link that comes back (`__main__.py`); the encoder freed while a frame is in flight (`AsShared` in `SMEncoder.cpp`); the engine's own network plug-in (off in `Aquarium.uproject`); surge as a phase; snow drift that jumped with time.

## Scripts in `wip/look/`

- `helpers.sh`: `look`, `px`, `crop`, `pp`, `try_shafts`. The short loop: change, still, numbers, close crop.
- `who_is_at.py .815,.77`: which coral is at a point of the picture.
- `nanite_check.py`: meshes without Nanite data, inside the session.
- `caustic_stats.py`: caustic contrast and flicker without the engine.

`who_is_at.py`, `caustic_stats.py`, `px` and `crop` were run today. `nanite_check.py` is the text that ran at 17:10 with a heading added. `look`, `pp` and `try_shafts` were made general from working ones and not run again. None is a patch: nothing here must be applied.
