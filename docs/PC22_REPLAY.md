# PC22: the day's replay (30 Nov)

**Status, 30 Nov 22:51 (1f on PC22): installed.** The live triggers matched `replay_day.before.json` (south only in
`_replay_turn`), so `replay_day.json` went on north and south unchanged; both suites pass on the live files (23 and 4).
Left: the owner presses Replay today in the room. Then delete this note and its CLAUDE.md line.

A job for a session on PC22. The replay's code and tests are in git, but the trigger that runs it lives in the screens'
live schedules (`routes/scheduler/north-screen.json`, `south-screen.json`), which are not in git. So it was built on
the laptop from a copy of those schedules, and PC22 has to install it. Delete this note and its line in CLAUDE.md when
it is done.

## What the owner asked for (30 Nov)

"Replay today" from the webapp, not only from a screen. Each screen goes from wherever it is through the day's other
pictures until it is back where it started, then stops. Each transition runs to its end, then a short dwell (3 s), then
the next one: no turn-taking and no fixed delays. Because the screens start from different pictures, they never show
the same one at once. It still runs in the screens' schedulers.

## What is in git

- `0055d39e`: the Room page's Today's art card ends with **Replay today** when the room's screens listen for
  `Replay_day`. It throws `Replay_day` to the room's group with no day, so the screens use today
  (`routes/scheduler_room.py`; the name is `REPLAY_DAY`, shared with Alexa's `review_day`).
- `d38a9c32`, `d1614ce8`: the scheduler side.
  - A `publish` leaves `_change_s` in the context: how long the change plays on the TV. That is the transition clip's
    real length (ffprobe) plus the page's 1.8 s fade off it, or 8 s for a cross-fade (`routes/transitions.change_seconds`).
  - A `for_each` is no longer templated whole before its first round, which used to log "'j' is undefined".
- `deployments/finsbury/schedules/replay_day.json`: the new `Replay_day` trigger, the same on both screens.
- `deployments/finsbury/schedules/replay_day.before.json`: north's live trigger as it was read on 30 Nov at 15:03 (via
  `GET /api/schedulers/north-screen/schedule`), which the new one replaces. South's differed only in `_replay_turn`
  (1 rather than 0).
- Tests: `tests/unit/test_scheduler_e2e_house.py` (the house simulator) and `tests/unit/test_day_ring.py -k replay`.
  Both read the live schedules, from `SM_SCHEDULES_DIR` if it is set.

## What the new trigger assumes about PC22's schedules

It was made from the 30 Nov live trigger, so it assumes what that trigger assumed:

- It imports from the scope `drawing-room`: `day_set`, `day_sets`, `day_themes`, `ring_step_min`, `ring_day_starts`
  and `ring_screens`. It no longer imports `replay_turn_s`; the cloud can keep exporting it, and nothing reads it.
- It uses the screen's own `ring_shown`, saving it and putting it back as before, and `_ring_slot`, which is the start
  when the picture showing is not in the set. Both come from the ring trigger (07:00, repeating).
- Day-set items are picture paths. A screen's own copy of a picture keeps its file name, so the start is found by file
  name.
- It keeps the names it used before: `_replay_until`, `_replay_from`, `_replay_ring_shown`, `_replay_day` and
  `_replay_screens`. New are `_replay_at` (where the picture showing is in the set, or -1) and `_replay_start`.
  `_replay_until` is now a 60 s lease renewed at each step, so a replay cut short by a restart frees the button within a
  minute.
- It still has the overlay (8 s, the day's theme and "Playing n pictures on both screens / on this screen: about n
  minutes"), but nothing waits for it.

If PC22's live `Replay_day` or ring has changed since 30 Nov 15:03, or uses other names, scopes or variables, diff the
live trigger against `replay_day.before.json`. Carry those local differences into `replay_day.json` before installing
it, and commit the adapted file, so the file in git stays what runs.

## Try it on a copy first

```bash
mkdir -p /tmp/replay_try && .venv/bin/python - <<'EOF'
import json
new = json.load(open("deployments/finsbury/schedules/replay_day.json"))
for d in ("north-screen", "south-screen"):
    live = json.load(open(f"routes/scheduler/{d}.json"))
    top = live["schedule_stack"][-1]
    top["triggers"] = [new if t.get("value") == "Replay_day" else t for t in top["triggers"]]
    json.dump(live, open(f"/tmp/replay_try/{d}.json", "w"), indent=1)
EOF
cp routes/scheduler/cloud.json routes/scheduler/the-beast.json /tmp/replay_try/ 2>/dev/null
SM_SCHEDULES_DIR=/tmp/replay_try .venv/bin/python -m pytest -q tests/unit/test_scheduler_e2e_house.py
SM_SCHEDULES_DIR=/tmp/replay_try .venv/bin/python -m pytest -q tests/unit/test_day_ring.py -k replay
```

- On the laptop's copy of PC22's 30 Nov schedules, these gave 22 passed and 1 skipped (the-beast, which had no copy),
  and 4 passed.
- The house suite builds its own house: 8 pictures, a ring every 30 min from 07:00, and 2 screens. So it tests the
  trigger's logic, whatever the local settings are.
- A failure means the local schedule differs from what the trigger assumes (see above). Adapt `replay_day.json` and
  run the suite again.
- Check it against the schema too. On the laptop it passed once `drawing-room` was swapped for a scope the laptop knows.

  ```bash
  .venv/bin/python -c "import json,jsonschema; from routes.scheduler import get_current_schema; t=json.load(open('deployments/finsbury/schedules/replay_day.json')); jsonschema.validate({'triggers':[t],'initial_actions':{'instructions_block':[]}}, get_current_schema()); print('valid')"
  ```

- These failures were there before this change and have nothing to do with it:
  - `test_day_ring.py::test_a_transition_made_ahead_is_kept_once_with_both_pictures`;
  - 20 in `test_scheduler_api.py`, `test_scheduler_event_api.py`, `test_scheduler_events.py` and
    `test_scheduler_timing.py`.

## Install

1. `git pull`, then restart Flask (`start.sh`, or the Flask card in Spectre). The scheduler code is Python.
2. Put the trigger on each screen's live schedule, in place of its `Replay_day` (top of stack):
   - from the Scheduler page; or
   - with `PUT /api/schedulers/<screen>/schedule/<top index>` and the whole schedule, from this machine (processes on
     PC22 pass the gates). The index is `stack_size - 1` from `GET /api/schedulers/<screen>/schedule/stack`.
3. Run the two suites again without `SM_SCHEDULES_DIR`, on the live files.

## Check it in the room

- On the Room page, press **Replay today** (Today's art).
- Both screens change at once, each from its own picture. Each change is a transition, with a short dwell between.
  Each stops on the picture it started on, and the two never show the same picture.
- The scheduler log says `** Replaying <day>: n pictures from no. k **`.
- A screen's own **Replay day** (its card, or its display page) does the same walk on that screen alone.
