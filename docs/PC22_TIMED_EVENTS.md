# PC22: timed events and timed pictures need setting up in finsbury (30 Nov 2026)

Written for a session on PC22. The code was built and tested on the laptop on 30 Nov. **It does nothing on PC22
until finsbury's own key, groups and schedules use it, and that work is yours.** This note says what landed, what
changes without any edit, and the gaps seen from the laptop. It does not design finsbury's schedules.

PC22 did not answer from the laptop when this was written (`192.168.1.205:8080`), so nothing below was checked
against PC22's live state: the gaps are read from finsbury's files in git and from the code.

## What it is for (the owner's words, 30 Nov)

- "notion-bot … has an info stream for company events (birthdays, announcements, milestones, etc.) those would do
  well as elements woven into the the-beast publish stream."
- "I don't think this needs to be specific to the-beast. We might want to push … events / promotions / timed
  messages etc. to other schedules too."
- "whatever new inbounds [are] events, then any scheduler can pick them up (based on how it qualifies them), then it
  does whatever it does and tags anything generated, then the displaying screen scheduler picks up some tagged
  files from the cloud's bucket or similar."
- "it may be that cloud should pick up deck rendering and deliver it out so it's available to the relevant publish
  locations."
- "show from and until also a neat generalisation of current scheduling machinery as means we don't need so much
  coupling between north- and south- screen and the day's art. allows us to add favourites into the mix trivially
  (just change 'show until' field; and have cloud generator set 'today' as the date scope for new daily
  generations)."

## What landed (shared code, arrives with a pull)

| Piece | What it does | Where it is described |
|---|---|---|
| `PUT /api/v1/events/{id}` and a key scope `events` | An app with a key sends a scheduler event with a window, always named `feed.<name>`, to a screen ticked on its key or a group that screen is in | docs/API.md "Events" |
| `_event.active_from`, `_event.expires` | An event's own window, readable in the templates of what it sets off | docs/scheduler-events.md |
| `generate`: `tags`, and `metadata` reaching the sidecar | A schedule's own tags on what it makes; any sidecar keys, among them a showing window | docs/scheduler-events.md "Timed pictures" |
| A picture's showing window: `show_from`, `show_until` in its sidecar | Outside it, no `display` picks the picture | same |
| `display`: `tag` | `Next`, `Previous`, `Random` over the pictures of a bucket carrying a tag; nothing to show is a quiet no-op | same |
| Settings › Apps & API keys: "Send events to schedules" | Ticks the `events` scope and the screens on a key | the page |

| An event trigger's `value` ending in `*` | One trigger takes a family of names (`feed.*`) | same |
| `generate`: `images` as public web links | A photo link from an event's payload reaches the generation; a failed one is left out | same |
| `purge`: `tag` | Removes only the bucket's pictures carrying a tag; an empty tag removes nothing | same |
| The door's own `feed_withdrawn` event | Tells the schedule that took an item when its sender deletes it | docs/API.md "Events" |
| Image links: up to 3 redirects, each hop checked | Was: any redirect refused | docs/API.md |

Tests: `tests/unit/test_api_v1_events.py`, `tests/unit/test_bucket_select.py`, and
`tests/unit/test_screen_feed_contract.py`, which replays the sender's own sample calls through a reference
schedule.

## The first sender: screen-feed (notion-bot)

Agreed between this session and the notion-bot session on 30 Nov, in notion-bot's
`projects/screen-feed/SCREEN_MACHINE_CONTRACT.md` (the sender keeps it) and the messages in `comms/` beside it:

- It sends six event names (`birthday`, `anniversary`, `welcome`, `win`, `milestone`, `notice`) to the group `work`.
- Each payload has `id` (the sender's own id), `kind`, `text`, `names`, `people` (each with photo links, the
  first a headshot) and `photos` (pictures of the event).
- A correction arrives as the same id again; a deletion of a taken item arrives as `feed_withdrawn`.
- Its key is to be called `screen-feed`: scope `events`, the Nous screen ticked. It does not exist yet.

The test's reference schedule is a worked example of meeting that contract, not finsbury's schedule.

**The integration test, stages 2 and 3, are on PC22:** a live dry run to a test screen (`devtest`) with a real
photo link, then one real `notice` on the Nous screen with the owner watching. Stage 1 (the sample calls, no
network) passes on the laptop.

## To make it live on PC22

1. Pull.
2. Restart Flask (the routes, the scheduler and the gates are in it). Tell the other sessions first.
3. `git status src/`, then `scripts/deploy-frontend` (the key form's new row).
4. `python -m smconfig check` after any edit under `deployments/finsbury/`.

## What changes on PC22 with no edit

- **`display` with nothing in its window is quiet.** No picture on PC22 has `show_from` or `show_until` yet, so
  nothing is left out today. A bucket with no favourites at all is still the error it was.
- **`generate`'s `metadata` now reaches the sidecar when the generation publishes the picture itself** (the
  default). Before, it only did with `publish: false`. A live schedule that passes `metadata` on a publishing
  `generate` will now see those keys in the picture's sidecar.
- **`_event` has two more keys** (`active_from`, `expires`).
- **`/api/auth/keys` lists a third scope**, `events`. Existing keys are unchanged and do not have it.
- **The schedule editor's schema** knows `display.tag`, `generate.tags` and `generate.metadata`.

## Gaps seen from the laptop

| What | The gap |
|---|---|
| The `notion-bot` key (made 28 Nov) | notion-bot's own README records it as scope `generate`. Without `events` and at least one screen ticked, every `/api/v1/events` call is a 403. Only an admin can change a key, on Settings › Apps & API keys. |
| `cloud` in `deployments/finsbury/publish-destinations.json` | It has no `groups`. `the-beast` is in `work`. An event sent to the group `work` therefore reaches the-beast's queue and not cloud's. |
| Live schedules (`routes/scheduler/<id>.json`, on PC22 only, not in git) | None can have a trigger on a `feed.` event or a `display` with a `tag`: both are new. Until one does, an event that arrives waits in the queue and lapses, and no tagged picture is ever shown. |
| The day's set | Still handed from cloud to the screens as it was (`day_set`, the ring's own arithmetic). Nothing was changed there. |
| What a sender puts in `payload`, and the event name | Settled for screen-feed (above). Any other sender starts from docs/FEED_SENDER_BRIEF.md. |
| Withdrawing | A picture already made is removed only if the schedule that made it has a trigger on `feed_withdrawn` (and tagged the picture with the sender's id). Otherwise it stays until its `show_until` passes. |
| Setting a window on an existing picture | There is no button or route for it yet: it is the two keys in the picture's sidecar JSON. |

## Not on this machine's side

- Which schedule draws, with which refiner and safety check, which tag it files under, which screens show tagged
  pictures and how often: all of that is finsbury's schedules, and yours to decide with the owner.
- Tell the session that owns a schedule before editing it (docs/AV_PROGRAMME.md §11).
