# The new reef: how to go on (23 Dec, 23:01)

Everything the new reef needs is written. Its layout is built as files; **nothing of it is compiled, placed, seen or published yet.**

## State

| | |
|---|---|
| Layout, rock, sand, distance grid | done: `<workspace>/scene_next/{reef.json,reef_sdf.npz}`, `<workspace>/assets/framework_next/`. Sand 12.2 % and 13.9 %, surface 38 % and 41 %, routes 34 to 72 % |
| Import into the build project | **running since 22:54:30**, by itself, under `/tmp/aquarium-unreal.lock`. Not checked whether it finishes or fails |
| Materials (coral, rock, sand, soft corals, fish skin, anemone) | never compiled. In the working tree, uncommitted |
| Level, stills, timing, memory | not started |

Processes: 494245 (flock) and 521102 run the scratchpad's `hold.sh`, 521433 is `unreal_server import`. The hold ends after the import and starts nothing else (its later steps are in the
scratchpad's `hold/later/`). Unreal build session: Windows pid 19144, P4000. Logs: `<workspace>/unreal/session.log`, and the import's own output in the task file `b4y8nbfdm.output`.
If the import was cut off, run it again: it takes only what has changed. A line with FAILED in it means it is not complete.

Uncommitted on purpose (never compiled): `unreal/Python/{aq_materials,aq_level}.py`, `unreal/Shaders/{coral,rock,sand,fish_skin}.hlsl`, new `coral_scan.hlsl` and `coral_model.hlsl`,
`tools/unreal_run.py`. Those files also hold the anemone builder's hooks (`aq_anemone`, `anemone_shape`, `w.anemones.who()`) and the night builder's two `night` lines, to be committed with them. Until `level` has run with
them, **do not build `materials reef`, `soft` or everything for the old level**: its corals would come out near white. Name what you need: `materials water,sun`.

## Next, in one hold of the lock

```
export SM_DEPLOYMENT=finsbury OMP_NUM_THREADS=1 AQ_DRAFT=next PYTHONPATH=.
PY="taskset -c 14-19 nice -n 19 $HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools"      # every line under: flock /tmp/aquarium-unreal.lock
$PY.unreal_server status            # not running: $PY.unreal_server start --adapter 1
$PY.unreal_server import            # until no FAILED
$PY.unreal_server materials         # all of them; DID NOT COMPILE for M_Anemone does not matter, for SeaCaustic: the sea builder
$PY.unreal_server level
$PY.day_stills 0.7 --screen devtest-l --name reef2 --size 2560x1440 --percent 66 --t 60      # and devtest-r
bash aquarium/handover/wip/look/two.sh Aquarium reef2                                        # two windows: timing and memory
```

`AQ_DRAFT=next` on every line, or the old reef is built. If the new fish skin does not compile and there is no time, put `fish_skin_before.hlsl.txt` (here) back as `unreal/Shaders/fish_skin.hlsl` and take out
`"LP"`, `("Glow", 3)` and `("Glow", "EMISSIVE_COLOR")` from `fish()` in `aq_materials.py`.

Look at both stills, whole and in crops, against photographs of real reefs. Send them to the lead before the timing. Then: commit the files above, tell the other builders that the level is in.

## What the publish must contain

The whole project as `publish` copies it (Content with the new level, materials, meshes and textures; Plugins), and `reef.json` and `reef_sdf.npz` **of this reef**: `level` leaves them in the project's `scene/` and `publish`
takes them from there. The service needs a restart to read them. Afterwards make the draft the plain reef: copy `scene_next/` over `scene/`, `assets/framework_next/` over `assets/framework/`, and in
`scene/reef.json` turn `framework_next/` into `framework/`.

Checked on the draft: the night builder's 544 sleepers all reach their beds and nothing touches rock; the visitors' routes (above).

## After that, in order

`look.md`, "Open": the corals one by one, the fish skin, the render thread with two windows.
