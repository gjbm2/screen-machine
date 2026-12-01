# PC22: timed events and timed pictures: deploy, talk to notion-bot's session, run the integration test (30 Nov 2026)

**Written for a Screen Machine session on PC22. If you have just pulled and this file is new to you, this is a job
waiting for you.** The code was built and tested on the laptop on 30 Nov. It does nothing on PC22 until it is
deployed there and finsbury's own key and schedules use it. That work, and commissioning the integration test with
notion-bot's session on PC22, is yours (owner, 30 Nov). When it is done, say so at the top of this file and take the
pointer out of `CLAUDE.md` ("Deployments").

PC22 did not answer from the laptop when this was written, so nothing below was checked against PC22's live state:
the gaps are read from finsbury's files in git and from the code. This note does not design finsbury's schedules.

**Status, 1 Dec 00:10 (1f on PC22):** deployed; stage 1 passes here; **stage 2 passed on every step** (comms 014);
the `screen-feed` key has `events` with `devtest` and `the-beast`; **the-beast's live schedule takes `feed.*` and
`feed_withdrawn`** and shows a `work-card` in its window twice an hour in office hours (08:05-18:00, every 30 min,
until the ring's next picture). Left: stage 3 (notion-bot puts the key into Vercel; one real `notice` to `work` with
the owner watching). Then delete this note and its CLAUDE.md line.

**1 Dec 00:15:** stage 3 passed (comms 018/019). the-beast also takes two steering events from a sender (comms 021):
`next` (its next `work-card` in its window, now; quiet if none) and `next_picture` (the day's next picture, now),
handled at the top of its `feed.*` trigger before any drawing. A fresh event id each time.

## Your job, in order

1. **Deploy what you pulled** ("To make it live on PC22", below).
2. **Pull notion-bot on PC22 too.** The owner says it is set up on PC22 as well (on the laptop it is
   `C:\Users\Greg\dev\notion-bot`, `/mnt/c/Users/Greg/dev/notion-bot` from WSL; find PC22's). Everything agreed
   with the sender lives in its `projects/screen-feed/`:
   - `SCREEN_MACHINE_CONTRACT.md`: the contract. The sender keeps it.
   - `comms/`: the messages between this repo's laptop session and notion-bot's (001 to 010 when this was written),
     and `README.md`, the rules for writing there. Read them: they are the record of what was agreed and why.
   - `fixtures/events.json`: the sender's sample calls, replayed here by `tests/unit/test_screen_feed_contract.py`
     from a copy, `tests/unit/screen_feed_events.json`. If the two differ after your pull, copy theirs over ours
     and run that test before anything else.
   - `fixtures/stage2.json` and `fixtures/live-test-link.txt`: the live test's calls and its real photo link.
   - `run_stage2.py`: the sender's own runner for those calls (`py -3.12 projects/screen-feed/run_stage2.py`,
     or `--step a` …). notion-bot's session runs it; it prints each answer.
   - `README.md`, "For the notion-bot session on PC22": what that session has been told to do when you write.
3. **Open comms with notion-bot's session on PC22,** in that same `comms/` folder, carrying on the numbering. The
   two sessions can't message each other directly (one is in Windows, one in WSL), so it is a file each and a
   background wait, as `comms/README.md` says. The session on the other side has to be told once to read the
   folder: ask the owner to tell it, unless it is already answering. Your first message says PC22 is deployed (or
   what is still missing) and asks it to run stage 2 with you.
4. **Close the gaps** ("Gaps seen from the laptop", below) as far as stage 2 needs: the existing `screen-feed` key
   edited for `devtest` (not a new key), and a schedule on `devtest` that takes the events.
5. **Commission the integration test** ("The integration test", below): stage 2 with notion-bot's session, then
   stage 3 with the owner.
6. **Write the result** into `comms/` as a message, and here.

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
- **Its key, `screen-feed`, already exists** (the owner made it on PC22 on 30 Nov, before PC22 had this code).
  notion-bot read it back that day with `GET /api/v1/me`: active, no expiry, no daily cap, scope `generate` only,
  no screens. notion-bot already holds its secret. **Edit it, don't issue another** (see "The key", below).
- The live sender is an app on Vercel, so its calls reach PC22 from the internet through the https name, not from
  the LAN. Its key is deliberately not in Vercel until stage 2 has passed, so the live bot sends nothing before then.
- Event `photos` may also be links on the sender's public Vercel Blob store (`…public.blob.vercel-storage.com/…`:
  a public host answering 200 with a picture, so the fetch takes them as it takes the Drive links).

The test's reference schedule is a worked example of meeting that contract, not finsbury's schedule.

## The integration test

Designed between the two sessions (`comms/001` and `003`). Three stages.

**Stage 1: the sender's sample calls, no network. Passes on the laptop.** `tests/unit/test_screen_feed_contract.py`
replays `fixtures/events.json` through the real events door and the real scheduler, with the test's own reference
schedule. Run it on PC22 after the pull:
`.venv/bin/python -m pytest tests/unit/test_screen_feed_contract.py tests/unit/test_api_v1_events.py tests/unit/test_bucket_select.py -q`

**Stage 2: live on PC22, on the test screen `devtest`, never the Nous screen.** notion-bot's session sends the
calls in `fixtures/stage2.json` with its own key; you watch Screen Machine's side and say in `comms/` what you saw.
It is the first time a real key, a real generation and a real Google photo link are used.

| Step | The sender does | Screen Machine's side must show |
|---|---|---|
| a | PUT a `birthday`, window today, with the test photo | `created`; within a minute `taken` is true for `devtest`; one picture in the `devtest` bucket tagged with the id, its window in its sidecar; the generation had the photo |
| b | the same PUT | `unchanged`; still one picture, no new generation |
| c | PUT it with changed words | `replaced`; still one picture, made from the new words |
| d | DELETE it | `withdrawn`; `feed_withdrawn` reached the schedule; the picture is gone |
| e | PUT a `notice` starting in 2 minutes, then DELETE at once | `withdrawn`; nothing is ever made |
| f | PUT a `birthday` whose photo is in a Drive folder that is not shared | taken; the fetch is refused (it redirects to a sign-in page); the picture is made without the photo |

What stage 2 needs on PC22 first:

- **This code live** (backend and frontend: the key form's new row is in the frontend).
- **The key (changed plan, 30 Nov 14:15): edit the existing `screen-feed` key.** On Settings › Apps & API keys, open
  `screen-feed`, press Change, turn on "Send events to schedules" and tick `devtest`. A key keeps its secret when
  it is changed, so nothing has to pass between the sessions: notion-bot has it in `projects/screen-feed/app/.env`
  as `SM_KEY` (from its secrets bundle; `SM_SCOPE=devtest` for this stage). This can only be done after the deploy:
  the `events` scope does not exist in the code PC22 runs today. Changing a key is an admin's job, so ask the
  owner. Afterwards `GET /api/v1/me` with that key must list `events`, and `GET /api/v1/events` must list
  `devtest` under `scopes`. A secret never goes into `comms/` or git.
- **Send to the screen `devtest` itself.** In finsbury's file `devtest` is in the groups `drawing-room` and `home`, and a
  key may address any group its ticked screen is in, so this key could also reach those groups' queues. The stage 2
  calls name `devtest` only.
- **A schedule on `devtest`** with a trigger on `feed.*` and one on `feed_withdrawn`. The reference schedule in the
  stage 1 test meets the contract and can be the starting point for that test schedule.

Everything a stage 2 run makes is in the `devtest` bucket and can be removed afterwards.

**Stage 3: one real `notice` on the Nous screen, in office hours, with the owner watching.** It needs finsbury's
real schedules (which one draws, which screens show tagged pictures), and the same key changed again to tick the
Nous screen. On its side notion-bot then puts the key into Vercel and points the bot at `work`.

## To make it live on PC22

1. Pull (commits `7dddcdc1` and `fc730b25`, and whatever followed).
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
| The sender's key, `screen-feed` (made 30 Nov) | It has scope `generate` only and no screens, because it was made before PC22 had the `events` scope. Until it is changed, every `/api/v1/events` call with it is a 403. It is a different key from `notion-bot` (made 28 Nov, for generated art), which needs no change. |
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
