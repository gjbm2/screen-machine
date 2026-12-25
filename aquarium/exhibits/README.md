# One file a scene

The aquarium service shows one scene at a time, and knows a scene by its record: `<name>.yaml` in this folder. The file's name is the scene's name
(`big-tank.yaml` is the scene `big-tank`, asked for as `/v1/view?exhibit=big-tank`). To add a scene, add a file; nobody edits a shared table.
`aquarium/service/config.py` reads the folder when the service starts (`config.EXHIBITS`), so a new file is seen at the service's next start.
A file that can't be read is left out and logged; the other scenes are not affected.

| Line | What | If left out |
|---|---|---|
| `map` | the level the engine opens, as Unreal names it: `/Game/Aquarium/Reef` | must be there |
| `label` | what a person calls it: "the coral reef" | the name |
| `world` | the world, as `module:Class`; it runs in a process of its own (`service/world/runner.py`) | the reef's |
| `cast` | the animals it knows, as `module:Class` | the reef's |
| `events` | the names of the things that can happen in it, as a list or as `module:NAME` for a tuple kept in code | none |
| `files` | what the world reads from the published slot's `scene/` folder; `tools/publish.py` copies them there | none |
| `day` | its hours and their light, a file in `aquarium/scene/` | the level's own light, always |
| `light` | in place of `day`: `module:Class` of a light of its own (`service/glow.py`: the jellyfish's lamp). Its `takes` is the setting that it follows | |
| `scale` | room metres to world metres, a number or `module:NAME` | 1.0, life size |
| `eye_back`, `eye_drop` | where the eye is: room metres back from the glass, and below the pane's middle | `service/views.py`'s own |
| `hdr` | may it be drawn in HDR for a screen that asks: `false` for a level with its tone curve off (nothing in it passes white), or with the engine's blue correction or expand gamut on (the HDR picture leaves them out) | `true` |
| `lines` | how many lines of the picture are drawn before the upscaler, at most the view's own | half the view's (`--resolution`) |
| `render` | its own values for settings in `unreal/Python/aq_quality.py` (its tables, or `PUT_BACK`), and only those: the next scene puts them back | none |
| `eye` | in place of the two above: `module:function` that returns them both | |

Not in the record: the water and the look (each scene compiles its own into its own materials), and the picker's list of scenes
(the renderer's `exhibit` choice in `stream_service/plugins/sources/aquarium.py` and a preset; see `docs/AQUARIUM_NEW_SCENE.md`).

Check a record without starting anything: `python -m aquarium.service.config` prints every scene it found and every file it left out.
