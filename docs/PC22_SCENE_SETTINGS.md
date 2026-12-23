# PC22: finish the mode panel and scene settings

Handover, 23 Dec 2026, 23:00, from the session "Scene settings work" on PC22. When section 3 is empty, delete this note
and its line in CLAUDE.md. (The laptop's own long note is in git: `git show 3ff31a4df:docs/PC22_SCENE_SETTINGS.md`.)

**All of it is built, tested, committed and live** except section 3. Nothing of this session's was running or uncommitted
at 23:00. No services need restarting for it.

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

## 3. What is left

1. **The fire gate.** `log_fire.py` hasn't been through `stream_service/tools/fire/gate.py`. The session "Fireplace mode
   configuration on devtest" owns that file and the gate, and runs it once nothing has been live for two minutes. Ask it
   for the result; don't edit `log_fire.py`.
2. **Fire size in a real burn.** Change Fire size after ten minutes of burning and watch whether it holds (the height
   governor, `_gov_resize`). Needs the graphics card: agree the time with the owner.
3. **Two fires at once in the Lab** (Fireside now drives both Lab screens): not seen running together yet.
4. **Two layout faults on a phone**, seen by the walk, not fixed: at 360 px the menu button slides off the right edge while
   the header shows "Reconnecting" (`src/components/nav/PageHeader.tsx`); "Fire sound plays on" wraps to four lines in a
   narrow button (`OneOfControl` in `src/pages/Room/SchemaControls.tsx`).
5. `src/pages/Room/SessionRecord.tsx` has one reworded line that ships with the next frontend deploy.

## 4. Done on 23 Dec, and where

| What | Where |
|---|---|
| Settings kept per scene, sent with every scene; `panel` on a mode; the karaoke block | `room_service/scene_settings.py`, `modes*.json`, `src/pages/Room/ModePanel.tsx` |
| Each room its own modes; the room picker; every Lab mode drives the Lab's screens, none by name | `deployments/finsbury/rooms.json`, `room/modes.lab.json`, `src/components/room/RoomSelect.tsx` |
| Live picture and FPS button on each live screen's card | `room_service/live_still.py`, `useLiveStill.ts`, `LiveDetails.tsx` |
| Every fire has its own picture | `~/.cache/sm-fxtest/out/log-fire*/sheet.png` |
| A mode switch no longer waits 40 s for the director's first pick; a hard cut never keeps the old mode's scene | `room_service/live_api.py`, `screens.py` |
| Tests can't reach the house | `smconfig/isolate.py`, `smconfig/devices.py`, `tools/ui_evals/look_only.py` |

**To check it again, with no real device in reach:**

- `.venv/bin/python tools/ui_evals/scene_settings_walk.py --only=phone <out dir>` (52 steps; also `--only=desktop`)
- `.venv/bin/python -m pytest -q -p no:cacheprovider smconfig/tests/test_isolation.py`
- room_service's suite needs `pytest-asyncio`; run it a few files at a time, because its timing tests fail on a busy PC.

## 5. Found on the way, not part of this job

- A feed picture that a restart interrupts may be drawn, and paid for, twice: `redeliver_unmade` runs 5 s after start-up
  while `scheduler_inflight` is already drawing it again. Read from the code, not seen.
- `show_service/tests/test_e2e.py` stages 4 and 5 have not passed on this PC while it is busy. Run them when it is quiet: a
  real slowdown since 1 Dec isn't ruled out. The tests that need a GPU haven't been run behind the block.
- **Waiting for the owner's answer:** may old tests' leftovers be deleted? They are the fake piano recording
  `20261203-012424-593b` (`.json` and `.mid`), and `testbucket*` and `_uitest/` in `output/`. Don't delete them without it.

**Subagents and workflows (23 Dec, 23:00):** none running, none to restart. The one workflow (`wf_d9bb3c78-682`, the test block) finished all 8 of its agents, and its work is in `3ff31a4df`.
