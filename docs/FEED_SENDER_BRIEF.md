# Sending timed items to Screen Machine: a brief for the sending app

For whoever builds the sender: notion-bot, or any other app or agent that produces a stream of dated items
(birthdays, announcements, milestones, promotions, timed messages) for Greg's screens. It is complete on its own;
you don't need the Screen Machine repo.

## What you are doing

You send each item to Screen Machine as an **event with a window** (from, until). That is all. Screen Machine holds
it until the window opens and hands it to its own schedules, which decide what to make of it and where to show it.

- You decide: what is worth sending, the wording, the dates, and which audience it is for.
- You don't decide: the look, the screen, how often it appears. Don't generate pictures for it or publish to a
  screen yourself.

## Before the first send

| Needed | State on 30 Nov 2026 |
|---|---|
| The events calls live on PC22 | Built and tested; not yet deployed there. Until it is, `/api/v1/events` answers 404. |
| A key with the `events` scope and at least one screen ticked | An admin makes one on Settings › Apps & API keys, or changes an existing key there ("Send events to schedules"): a changed key keeps its secret. Without the scope the calls answer 403 `scope_missing`. screen-feed's key exists and is waiting for that change. |
| A schedule on PC22 that takes your events | Not written yet. Until one is, your events are accepted, wait, and lapse with nothing shown. |
| The event name, scope and payload fields that schedule reads | Settled for screen-feed (see "Agreed with the receiving schedules"); any other sender settles its own. |

Check where you stand at any time: `GET /api/v1/me` shows your key's scopes, and `GET /api/v1/events` shows the
screens and groups you may send to.

## The calls

- Base URL: `https://screen.finsburybankforsavings.com/api/v1`
- Spec (open, no key): `GET /api/v1/openapi.json`. Read it first; it is the authority if this brief and it differ.
- Every other call: `Authorization: Bearer smk_…`. Keep the key in a file outside git and read it at runtime.
  Never put it in code, a URL, a log or a commit.

| Call | Does |
|---|---|
| `GET /events` | Everything your key has sent, each with its `state`; and `scopes`: the `screens` and `groups` you may send to |
| `PUT /events/{id}` | Send one item, under your own id |
| `GET /events/{id}` | One item |
| `DELETE /events/{id}` | Withdraw one |

```bash
curl -s -X PUT "$BASE/events/anniv-priya-2026" \
  -H "Authorization: Bearer $SM_KEY" -H "Content-Type: application/json" \
  -d '{"event": "card", "scope": "work",
       "from": "2026-12-03", "until": "2026-12-03",
       "payload": {"text": "Priya is five years at Nous today"}}'
```

Body (an unknown field is a 400):

| Field | |
|---|---|
| `event` | The kind of item, as a name: lower-case letters, digits, `. _ -`, up to 60. Screen Machine prefixes it `feed.` |
| `scope` | Who it is for: a group or a screen from `GET /events` `scopes`. Prefer a group. |
| `from` | When it starts to matter. A date (`2026-12-03`, from 00:00) or a date and time (`2026-12-03T14:30`). Optional: default now. |
| `until` | When it stops mattering. A date means the whole of that day. Required, in the future, at most 400 days ahead. |
| `payload` | A JSON object, up to 16 KB: the item itself, in the fields the receiving schedule reads. |
| `display_name` | Optional, up to 120 characters: how it is named in Screen Machine's own lists and logs. |

Times without an offset are Screen Machine's own local time (PC22 is in the UK). Send an offset (`…T14:30:00+00:00`) if yours differ.

The answer is the item with `state` (`waiting` before `from`, `open`, `over`, `withdrawn`), `taken` (per screen
reached: true once a schedule took it, or it lapsed untaken) and `result` (`created`, `replaced`, `unchanged`).
201 for a new one, 200 otherwise.

## Ids, re-sending and corrections

- **Give every item a stable id of your own**, the same each time you send the same item (for example
  `birthday-<person>-<year>`, `announce-<slug>`). Letters, digits and `. _ : -`, up to 100.
- **Re-send freely.** The same id with the same body is sent once, however often you PUT it (`unchanged`). So the
  simple pattern works: each run, PUT everything in your look-ahead window.
- **Send ahead.** Screen Machine holds an item until its `from`, so one run can cover the next days or weeks. Your
  machine doesn't have to be on when the window opens.
- **Put your id in the payload too** (`"id": "<the same string>"`). A schedule can then tag what it makes with it,
  and replace it when you correct the item.
- **A correction** is a PUT of the same id with the new body (`replaced`). If no schedule has taken the item yet,
  the old one is taken back. If one has, the corrected item arrives as a new one, and a schedule that keys on your
  id replaces what it made.
- **A withdrawal** is a DELETE. An item no schedule has taken is taken back. For one already taken, Screen Machine
  tells the schedule that took it, so it can remove what it made.
- Don't change a body needlessly (for example a timestamp in `payload`): any change counts as a correction.

## What to put in an item

- One item is one thing to say. Keep `text` to a plain sentence someone could read across a room.
- The text is used to make something for a shared screen: an office, with visitors. Nothing confidential, nothing
  personal beyond what the person would be happy to see on the wall, first names unless told otherwise.
- Don't send dates of birth or ages, only that it is someone's birthday, and only for people who are content for
  it to be shown.
- Family-facing always.

## Agreed with the receiving schedules

The code fixes none of this; it is whatever Screen Machine's schedules on PC22 are written to read. Settle it with
whoever writes those schedules, and write it down where both sides can see it.

- **screen-feed (notion-bot)** has done so: `projects/screen-feed/SCREEN_MACHINE_CONTRACT.md` in notion-bot. Six
  event names, scope `work`, and a payload of `id`, `kind`, `text`, `names`, `people` (with photo links) and
  `photos`. Its sample calls are replayed in Screen Machine's test suite.
- **Photo links** in a payload are fetched by Screen Machine when a schedule uses them: public https only, up to 3
  redirects, 20 MB, and it must be a picture. One that fails is left out and the picture is still made.
- **A finished card** (16 Dec): `payload.finished: true` with the card as the first of `photos`. The picture is put
  on the screen as it is (fitted to 16:9), with nothing lettered on it whatever `headline` or the schedule's
  `letter` says. First used by the switch map's customer quotes, through screen-feed (notion-bot comms 077).
- **Any other sender:** the simplest payload is `{"id": …, "text": …}`.

## Failures

| Answer | Means | Do |
|---|---|---|
| 401 | No key, or a wrong, revoked or expired one | Stop; ask Greg |
| 403 `scope_missing` | The key hasn't the `events` scope | Stop; ask Greg |
| 403 `scope_not_allowed` | That screen or group isn't on your key | Use one from `GET /events` |
| 400 `bad_request` | The body is wrong; `error.message` says how | Fix the item; don't retry as is |
| 404 on `/events` | The calls aren't deployed yet | Try again later |
| 429 | Over 120 requests a minute | Wait `Retry-After` seconds, then go on |
| 5xx or no answer | The server is down or restarting | Retry later; a repeat PUT is safe |

Errors are `{"error": {"code": "…", "message": "…"}}`. Log the code and message, never the key.

## Checking your work

`GET /events` after a run: every item you meant to send is there, with the window you meant. An item that stays
`taken: false` on every screen after its window opened means no schedule is taking that event name: tell Greg
rather than re-sending.
