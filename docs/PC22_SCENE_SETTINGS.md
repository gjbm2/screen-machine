# PC22: finish the mode panel and scene settings

Written on the laptop, 23 Dec 2026, for a session on PC22. The owner moved this work to PC22 while it was half built.
When it is finished, delete this note and its line in CLAUDE.md.

**Where it stands.** The renderer, the Room page and the karaoke block are written and pass their tests. room_service's
part is not: only its store exists, and nothing calls it. Nothing has been deployed or restarted on the laptop, no fire
has been burnt with these changes, and nobody has reviewed the parts together.

**What it does if you deploy it as it is.** The Room page shows a strip of the scenes to choose from under the mode
tiles, and choosing one works. The settings don't appear there until room_service sends `scene_settings` in its status.
A screen's card writes Fire size to the screen, as before. Checked in a browser against a made-up room_service.

**`log_fire.py` is changed and has not been through the fire gate** (`stream_service/tools/fire/gate.py`). Run the gate
on the merged file before any fire goes live with it.

## 1. What the owner wants

In a mode such as Fireside, Aquarium or Karaoke, the Room page shows that mode's own settings, driven by configuration,
with no code per mode. The owner decided:

- Which fire or aquarium is on is a **scene**, and that choice leads the panel.
- Most settings **belong to one scene** and don't carry over to a sibling. A scene can have settings of its own ("how
  often do giant squids visit" on one aquarium, "changes by time of day" on another).
- Whether scenes change by themselves is a **setting of each mode**. That is `live.auto` in `modes.json`, which already
  exists. There is no extra hold rule.
- Karaoke has purpose-built parts (the queue and so on), so a mode can also show a **block** written for it.

## 2. The contract all the parts are written to

1. **Declaring settings.** A scene preset (`<plug-in>.presets.yaml` or `config/live`) may have `settings`: an ordered
   mapping of name to entry. `{}` is the plug-in's own param as it is. An entry can also adjust a param, or define a new
   setting. The keys and rules are in `stream_service/plugins/CONVENTIONS.md`, "Scene settings".
2. **Catalogue.** `presets.scenes.<name>.settings` is that mapping resolved to JSON Schema, with the preset's own values
   as defaults. Every scene with `tags.auto: false` and a `tags.modes` word has it. Without a `settings` key it is the
   plug-in's `x-ui.basic` params.
3. **Buttons.** `x-ui.widget: "button"` (Put a log on) is a press: `true` sent once. It is never stored or recorded.
4. **`x-ui.when`** `{"time": "set"}` shows a setting only while its sibling setting has that value.
5. **room_service keeps the values**, one set per scene for the whole site, in `scene_settings.json` in its state dir.
   It keeps only what differs from the scene's defaults, until changed or reset.
   - `PATCH /api/v1/scenes/{scene}/settings` with `{"set": {name: value}}` or `{"reset": true}` answers
     `{"scene", "values"}` and applies at once to every live screen showing that scene. A button in `set` is passed on and
     not kept. Unknown scene 404; unknown setting or bad value 400; catalogue not read yet 503.
   - `GET /api/v1/status` and its push gain `scene_settings: {scene: {name: value}}`. Send it even when empty: the page
     takes its absence to mean that this room_service keeps no settings.
   - Whenever a scene goes to the renderer, its kept values go with it, **under** any params the request carries.
   - A screen's desired value never holds them, so a mode's row still compares equal.
   - `PATCH /screens/{id}/live {params}`: a name in the scene's settings goes to the store, not to `desired.params`.
6. **`panel` on a mode** in `modes.json`: a list of room targets (`"ambience.fire"`) or `{"block": "<name>"}`. A target
   the site lacks is left out with a warning. `GET /api/v1/modes` and `/room/describe` carry it.
7. **Siblings** are the scenes with `tags.auto: false` that share a `tags.modes` word. Choosing one is a cue to each live
   screen in the room. A param that only tells siblings apart (`style`, `exhibit`) is `x-ui.hidden`.

## 3. room_service: what is left

**Written:** `room_service/scene_settings.py`. It holds the store (`SceneSettings`: `check`, `set`, `reset`, `values`,
`view`, `value`, `without_buttons`, `fold`), plus `canonical_scene`, `preset_name` and `names_changed`. It imports; it has
**no tests** and nothing uses it.

**Not started.** The line numbers are from before the merge with PC22's work, so go by the names.

| | What | Where |
|---|---|---|
| a | The PATCH route and `scene_settings` in the status | beside `patch_live` in `api.py` (246) and the manager's `status` in `screens.py` (2785) |
| b | Fold kept values into every scene sent, using `fold()` | `screens.py`: both session creates (1905, 2095), `_apply_live_change` (1654), `patch_live` with a scene (1104); `live_api.py`: `cue` (520) |
| c | `panel` in the mode model. An unknown mode key isn't in `MODE_KEYS`, so **add it to the model before putting it in any `modes.json`** | `roomstate/model.py` (79, 700), `roomstate/schema.py` (255), `roomstate/coordinator.py` (1685) |
| d | The `panel` values: finsbury's `fireside` `["ambience.fire"]`; finsbury's `karaoke` and the laptop's `singalong` `[{"block": "karaoke"}]` | `deployments/*/room/modes.json` |
| e | A scene's own thumbnail when the renderer has one (`thumb` on the preset in `/dev/library`), else its plug-in's | `live_api.py`: `build_library` (153), `thumb_index` (396) |

**Faults already in the code that this depends on:**

1. **A session made again loses the scene's params.** `if carried_scene: body["scene"] = carried_scene` (`screens.py` 1913
   and 2102) puts a bare name over the scene and its params. It should apply only when the names differ (`spec_name`).
2. **Two overlapping param changes: one is lost.** `patch_live` copies `desired`, waits for the renderer, and writes only
   if `desired` hasn't moved. It must still let a newer change of scene, or back to art, win.
3. **Going back to the mode lays the same fire again.** `record_scene` (`live_api.py` 348) can store
   `{"preset", "params"}` while a mode's row holds the bare name with params beside it, and `_apply_live_change` compares
   them raw. `canonical_scene()` is there to give one form.
4. **The fire's sound is tied to one scene name.** `room_service/scene_sound.py` on PC22 has
   `SOUNDS = {"log-fire": "fire"}`, so the other fireplaces get no sound. It replaced `fire_watch.py`, which had the
   same fault. The session summary's `scene_params` has `style`, but whether it is there for every fire was not checked.

**Tests this part was meant to have:** the store kept across a restart; a value clamped when its range shrinks; unknown
names ignored; a value equal to the default dropped; reset; two overlapping PATCHes; the renderer away (keep the value,
apply it when the scene next goes live); the catalogue not read yet; the sound with every fireplace.

## 4. The renderer: written

- `stream_service/scene_settings.py`: turns `settings` into the catalogue's form. A bad entry is left out and listed in
  the catalogue's `errors`; the preset stays.
- `presets.py`: a scene's extra settings are accepted, clamped and defaulted for that scene only. No press survives in a
  scene (`release_buttons`).
- `sessions.py`:
  - A params-only PATCH also updates `current_spec`, so a scene that recovers after a fault keeps its settings.
  - A screen held on a scene (director off) isn't moved by its room's leader, except by Next. A held leader's settings
    go to followers with its scene (`rooms.room_body`).
- `log_fire.py`:
  - `style` is hidden. One `true` for `add_log` is one press (`update()`), and a fire is never lit with a press.
  - **The fire's height governor** (`_gov_resize`): it learns a flame height and then holds it, so by the arithmetic a
    later Fire size change would be undone over about ten minutes. Now what it learnt scales with the size. The
    arithmetic has unit tests. **Neither the fault nor the fix has been seen in a real burn.** Change Fire size after
    ten minutes of burning and watch whether it holds.
- `log_fire.presets.yaml`: the laptop's five fires show Fire size, Sparks and Put a log on; the bonfire also shows Wind.
  Check that PC22's `log-fire-stove` and `log-fire-hanging` have a `settings` line after the merge. Without one they show
  Fire size and Sparks but not Put a log on.
- `library.py` and `tools/make_thumbs.py`: each fire can have its own picture. **None has been made**, so they all share
  one: `python -m stream_service.tools.make_thumbs --seconds=<s> log-fire log-fire-great-hall …` (uses the GPU).
- `aquarium.presets.yaml` has "Changes by time of day", with Daylight shown when it is off. The aquarium service always
  loads the reef, so a second aquarium scene has nothing to show yet.

## 5. The Room page: written

- `ModePanel.tsx` is the panel, under the mode tiles. `BLOCKS` in it maps a block's name to its component; that is the
  only place a new block needs code.
- `panelData.ts` works out which rooms, siblings and items show. `useSceneSettings.ts` and `settingsWriter.ts` hold the
  values and send them: one request at a time, at most one per 200 ms, and always the last value.
- `ParamForm.tsx` shows choices in words, hides rows by `when`, draws switches and buttons, and folds "Calibration/…"
  groups away on the screen's card. `useTargetValue.ts` came out of `ArtBrightnessRow.tsx`.
- Look no longer opens by itself for a mode that holds a scene.
- **Not done:** the page's `README.md` doesn't mention the panel.
- **Not seen:** the real page with a real room, more than one room or zone, a mode zone's panel, the karaoke block inside
  the panel with karaoke answering, and dark mode.

**The karaoke block** is `src/pages/Karaoke/KaraokeBlock.tsx`: what is playing, the next three songs, and "Open karaoke".
It draws nothing when karaoke doesn't answer. `useKaraoke.ts`, `NowPlaying.tsx` and `rows.tsx` were moved out of
`index.tsx`. The old and new Karaoke pages gave identical pictures and DOM at phone and desktop sizes. The tunnel build
(`KARAOKE_ONLY`) wasn't opened in a browser.

## 6. Checks run on the laptop, 23 Dec

| Check | Result |
|---|---|
| `stream_service/tests/test_scene_settings.py` | 54 pass |
| 52 other stream test files that touch presets, sessions, rooms or the fire | 736 pass, 4 fail, 8 skipped |
| Those 4 on the committed code without this work | the same 4 fail |
| Scene settings, GPU guard, presets and room tests on a trial merge with PC22's fire | 139 pass |
| `src/pages/Room/*.test.ts` and `src/pages/Karaoke/*.test.ts` | 48 pass |
| `npx tsc -p tsconfig.app.json --noEmit` | 20 errors, none in Room or Karaoke, the same count as before |
| `tools/ui_evals/mode_panel.py`, with and without `--old` | no page errors |
| room_service's tests, before any change to it | 658 pass, 1 fail (`test_golden[finsbury]`) |

The 4 are `test_api::test_catalog` and `test_cue::test_catalog_v11_blocks` (verovio isn't installed on the laptop),
`test_str_r1_reporting::test_p30_profile_carries_delay_1_and_others_are_unchanged`, and
`test_stream_switches::test_in_dir_and_the_shipped_file`.

## 7. Order

1. Pull, merge, and run the checks above on the merged tree.
2. Finish room_service (section 3), with its tests.
3. Add `panel` to `modes.json` once the model knows it.
4. Run the fire gate and the Fire size burn.
5. Tell the other sessions, restart room and stream, deploy the frontend, and make the fires' pictures.
6. Look at it on a phone in Fireside, Aquarium and Karaoke. Walk through: turn the hearth up, go to the Victorian, come
   back; two phones at once; both screens; reset; one log for one press; art and back; the mode tapped again.
