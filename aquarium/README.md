# The aquarium: working on it

`docs/AQUARIUM.md` is the contract (frames, wire formats, ports); this file is how the picture is made, looked at and timed.
Notes and measured targets: `research_notes/Aquarium build/`.
Where the reef stands: `aquarium/handover/README.md`. Starting another scene: `docs/AQUARIUM_NEW_SCENE.md`. The commands below build **the reef**, in the one build session that everybody shares:
`aquarium/handover/WORKING_ON_PC22.md` has the lock and the order. Only the lead publishes.

## What is where

| Path | What |
|---|---|
| `aquarium/service/` | the world simulation, the link to Unreal, the view hub (`scripts/ctl aquarium`) |
| `aquarium/scene/` | what is in the world: `reef.yaml`, `species.json` |
| `aquarium/tools/` | assets, layout, build, bench (below) |
| `aquarium/unreal/` | the Unreal 5.9 project: `Python/` builds materials and level, `Shaders/` is their HLSL, `Config/`, `Plugins/SMAquarium/` |
| `aquarium/godot/` | the first renderer test, kept for reference; not used |

Binaries live in the Windows workspace (`host.aquarium_workspace` in the deployment): `assets/`, `scene/reef.json`, `renders/`, and
`unreal/Aquarium/`, the project's working copy. The tools copy the repo's scripts there at every push, so edit only the repo.
The screens are fed from a published copy, `unreal/Live_a` or `Live_b` (`live.txt` names it): a running engine holds its files open.

## The loop

One Unreal session with no window stays running and changes are pushed into it. From the repo root:

```
PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools"

$PY.unreal_server start                                 # 20 s; stops itself if shader model 6 is missing
$PY.unreal_server import                                # whatever assets have changed since last time
$PY.unreal_server materials water,sun                   # some of: water sun reef soft fish instances; none named = all
$PY.unreal_server level                                 # place the reef, light, grade and camera again, and save the map
$PY.unreal_server render --name look1 --t 60 --event eagle_ray     # a still, with the world service's own animals in it
$PY.unreal_server render --name clip1 --frames 600 --mp4 clip1.mp4     # 10 s: the frames, and a film in renders/clips
$PY.unreal_server push --name look2                     # import + materials + level + render
$PY.unreal_server py "log(aq_lib.ROOT)"                 # any Python, inside the session
$PY.unreal_server stop
$PY.publish                                            # put it on the screens: copy to the free live slot, restart the service
$PY.publish --back                                     # the version before

$PY.look_check renders/unreal/look1/0000.png --water .56,.62       # the picture against the art direction's numbers
$PY.bench --size 2560x1440 --percent 60                 # the map in a live run of the engine, pass by pass
```

Renders land in `<workspace>/renders/unreal/<name>/`. A push fails loudly: a material that does not compile, a mesh that is missing or a
map that could not be saved are printed and end the command. All GPU use goes through `/tmp/aquarium-gpu.lock`.

Changing where things stand is another loop, with a sketch that needs no Unreal and a draft folder (`AQ_DRAFT`) that leaves the live reef alone: `aquarium/handover/look.md`.

## How the picture is made

- **One light.** The material collection `MPC_Aquarium` holds `Sun` (direction, level) and `Sky` (colour, level); caustics, shafts, water
  colour, surface glitter and specks all read them. `Surge0`/`Surge1` move soft coral and specks; `Water` can carry the clock.
- **One sea.** The plug-in draws an FFT ocean once a frame, whatever the number of windows: how the surface moves, its slope, and the sunlight it focuses at three depths
  (`SMSea.cpp`). The ceiling, the caustics and the beams all read those maps, so they agree. How it works, and what another scene would change: `handover/sea.md`.
- **The water** is a volume material in the engine's volumetric fog, with one extinction for all colours; the rest of each colour's loss is put
  into what the fog scatters and what the surfaces reflect, which makes three-colour extinction exact. The path starts at the near plane, which is the
  glass. Beyond the fog's reach a sphere shows the colour of endless water.
- **The surface** is an unlit mesh, finest near the glass, moved by the sea. Outside Snell's window a facet mirrors the water and reef below, inside it shows sky and sun; waves too fine for a
  pixel soften the edge between the two. No reflection pass (Lumen reflections there cost 9 ms). Its height is the scene's `surface_y`.
- **Sun shafts** are the light function in the fog. The engine evaluates that copy on a plane tens of metres down, which is how `sun_light.hlsl`
  tells it from the caustics.
- **Fish**: one material. Twelve floats an instance (contract, section 3) drive the body wave, bend, fins and ray wings; the flank's guanine is a thin
  film whose colour turns with the angle.
- **Corals**: colour belongs to the colony, not to the scan. Each instance carries its tissue colour, its tips' colour and its dead share (`colours` in `reef.yaml`,
  dealt out by `layout.py`); each scan brings one map of relief and detail (`tools/coral_maps.py`), not the scraps of its own texture, which bled into square blocks from a distance.
  `coral.hlsl` adds polyps, pale tips and light through thin flesh. Rock and sand use the 2 m tiles of `make_environment.py` (`live_rock_*`, `reef_sand_*`).
- **Numbers** are in `LOOK` (`aq_materials.py`), `CORAL` (`unreal_run.py`) and `QUALITY` (`aq_quality.py`).

## Things that cost time

- **Without `PCD3D_SM6` in `DefaultEngine.ini`, Lumen, Nanite and virtual shadow maps are silently off.** Everything rendered before 13:58 on 23 Dec
  2026 was like that and proves nothing.
- **`static const` arrays inside a struct in a Custom node come out as zeros.** The waves are unrolled by a macro instead.
- **A light function is clamped to 0..1.** It is carried at a quarter and the sun is four times as strong.
- **The open level can be neither deleted nor replaced.** `aq_level.py` empties and refills it.
- **Another engine running from the same project** (the plug-in's `-game` run) can hold a `.uasset` for a moment; saves are tried again.
- **During a render the session is in play mode** and every asset change fails. One command at a time.
- **glTF comes in with y and z swapped**; the importer's offset yaw of 90 degrees gives the contract's frame.
- **A re-import can lose a mesh's Nanite data for good**, and one such coral then costs the whole frame (88 to 127 ms instead of 12). `aq_import.py`
  now deletes and imports such a mesh afresh; the level must then be placed again. Check: `aquarium/handover/wip/look/nanite_check.py`.
- **`Time` inside a world position offset gives the wrong previous frame** in a rendered film, and the mesh smears. Sway uses the surge's phase from the
  collection, now and before. Swaying instances must also be `MOVABLE`, or they write no motion at all.
- **Never save the map while the engine's own `Entry` map is the open one**: it overwrites the engine's file. `aq_level.py` refuses.
- **`unreal.Color(...)` takes b, g, r, a positionally.** Use keywords.
- **A texture parameter's sampler type must match its default texture**, or the material falls back to the checkerboard.
- **The laptop's GPU can stick at 20 W** after a flat battery: `nvidia-smi --query-gpu=enforced.power.limit --format=csv` should say 60 W before any
  timing is believed.

Unreal Engine 5.9.0 was installed through the Epic launcher under the owner's account; an installed engine is a folder that can be copied to
another machine, with Epic's prerequisites installer inside it.
