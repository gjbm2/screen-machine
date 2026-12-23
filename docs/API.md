# The generation API (/api/v1)

Other apps and AI agents can make pictures and videos with the deployment's generation workflows. Everything is JSON
over HTTPS, versioned under `/api/v1`, with an API key on every call. The machine-readable description is
`GET /api/v1/openapi.json`, and it is open: an agent can be pointed at it.

- Base URL: the app's own address plus `/api/v1` (Settings › Apps & API keys shows it, e.g.
  `https://<the deployment's https name>/api/v1`).
- Turned on by the `api` capability (`deployments/<id>/deployment.yaml`; it needs `generation`).
- Code: `routes/api_v1/` (routes, runs, inputs, spec) and `routes/auth/keys.py`. Gates: `config/auth/gates.yaml`
  (`role: key`).

## Keys

Admins make keys on **Settings › Apps & API keys** (`/settings#api`; the menu's Developer fold links there too).

| | |
|---|---|
| Format | `smk_<12-char id>_<43-char secret>`. The id isn't secret (it names the key in lists, logs and jobs). |
| Sending it | `Authorization: Bearer smk_…` (or `X-API-Key: smk_…`). Never in a URL. |
| Kept | A SHA-256 of the secret only (`accounts.db` in the state folder). The whole key is shown once, when it is made or rolled. |
| Where it works | `/api/v1` only. A key on any other `/api` path gets 403 `wrong_api`. |
| Scopes | `generate` (make pictures), `publish` (also put them on the screens ticked on the key) and `events` (send timed events to those screens' schedules, or to a group one of them is in: see Events). |
| Private catalogue | Off by default; a key with it on may use the deployment's private workflows (as an approved person may). |
| Limits | Pictures in any 24 hours (default 100) and generations at once (default 3); 0 = no limit. 120 requests a minute, fixed. |
| Expiry | 30 days, 90 days, 1 year (default) or never. |
| Rolling | "New secret" gives the key a new secret. The old one stops now or works 24 hours more, so an app can be moved over. |
| Revoking | At once and for good. The key stays in a folded list, for the record. |
| Records | Last used (when, from which address), the use count, and the pictures in the last 24 h are shown per key. Each generation is a row against its key; its jobs show on the Jobs page as `api`. |

What a key makes lands in the **Generated** tab of whoever made the key. It goes on a screen only with `publish_to`,
the `publish` scope and that screen on the key. The keys work whether or not sign-in is on. A process on this machine
(127.0.0.1, not through the proxy) may call `/api/v1` without a key, as it passes every gate.

## Calls

| Call | What it does |
|---|---|
| `GET /api/v1` | Index (open) |
| `GET /api/v1/openapi.json` | The OpenAPI 3.1 description (open) |
| `GET /api/v1/me` | The calling key: scopes, screens, limits, use in the last 24 h |
| `GET /api/v1/workflows` | The workflows this key may use: id, what it makes (`image`/`video`), the images it needs, and its parameters (type, options, range, default) |
| `GET /api/v1/refiners` | The prompt refiners (`none` sends the prompt as it is) |
| `GET /api/v1/destinations` | The screens this key may publish to |
| `POST /api/v1/generations` | Start a generation: 202 with its id and `Location` |
| `GET /api/v1/generations` | This key's generations, newest first (`limit`, `before` = the previous page's `next_before`) |
| `GET /api/v1/generations/{id}` | Its state, progress and outputs; `?wait=` (up to 60 s) long-polls |
| `DELETE /api/v1/generations/{id}` | Cancel it |
| `GET /api/v1/generations/{id}/outputs/{n}` | The file (JPEG or MP4), with the key |

### Making something

```bash
curl -s https://…/api/v1/generations \
  -H "Authorization: Bearer $SM_KEY" -H "Content-Type: application/json" \
  -H "Idempotency-Key: $(uuidgen)" \
  -d '{"prompt": "a lighthouse at dusk", "workflow": "krea2-turbo", "params": {"seed": 7}, "wait": 60}'
```

Body fields (anything else is a 400):

- `prompt`: up to 4000 characters.
- `workflow`: an id from `/workflows`, or `auto` (the default: the router picks from the prompt and images).
- `refiner`: an id from `/refiners`, `none`, or `auto` (the default).
- `n`: 1 to 4.
- `params`: the workflow's own parameters (`shape`, `width`, `height`, `seed`, `video_seconds` …), checked against it.
- `images`: up to 4. Each is one of:
  - `{"data": "<base64 or a data: URI>"}`;
  - `{"url": "https://…"}`: public internet only. LAN and loopback addresses are refused. Up to 3 redirects are
    followed, each hop checked the same way. An answer that says it is a web page, not a picture, is refused. The
    limit is 20 MB;
  - `{"generation": "gen_…", "output": 0}`: one of this key's own pictures, to work from it.
- `publish_to`: a screen to put the result on, too.
- `wait`: hold the answer up to this many seconds (0 to 60) for the result.

A generation's `status` is `queued`, `running`, `succeeded`, `failed` or `cancelled`. While it is going, `progress`
gives each job's stage and percent. Once it has succeeded, `outputs` gives each picture's `url` (the file on this
server, open to anyone with the address), its `download_url` (the same file, with the key), the seed, the prompt the
model got, the workflow, the seconds it took and the cost. Videos take minutes, so poll with `?wait=30`.

### Events: timed items for the schedules

Owner, 30 Nov. A key with the `events` scope can put an event in the scheduler's own queue, with a window. It is an
ordinary scheduler event (docs/scheduler-events.md): whichever schedule has a trigger on its name takes it and does
what it does. This API never reads the payload, and no schedule reacts unless it was written to.

| Call | What it does |
|---|---|
| `GET /api/v1/events` | What this key has sent, with each one's state, and the `scopes` it may send to (`screens`, `groups`) |
| `PUT /api/v1/events/{id}` | Send one, under the sender's own id (letters, digits, `. _ : -`, up to 100) |
| `GET /api/v1/events/{id}` | One of this key's events |
| `DELETE /api/v1/events/{id}` | Withdraw it |

```bash
curl -s -X PUT https://…/api/v1/events/anniv-priya-2026 \
  -H "Authorization: Bearer $SM_KEY" -H "Content-Type: application/json" \
  -d '{"event": "card", "scope": "work", "from": "2026-12-03", "until": "2026-12-03",
       "payload": {"text": "Priya is five years at Nous today"}}'
```

Body fields (anything else is a 400):

- `event`: its name: lower-case letters, digits, `. _ -`, up to 60. It is thrown as `feed.<name>`, so a key can never
  throw a schedule's own events.
- `scope`: a screen ticked on the key, or a group one of those screens is in. Not `global`.
- `from`, `until`: its window. A date (`2026-12-03`: from 00:00, until the end of that day) or a date and time
  (`2026-12-03T14:30`), in the house's own time unless it carries an offset. `from` defaults to now. `until` is
  needed, must be ahead, and at most 400 days away.
- `payload`: a JSON object of up to 16 KB: whatever the schedule that takes it reads (`_event.payload` in its
  templates). Agreed between the sender and that schedule.
- `display_name`: up to 120 characters, for the Events panel and the logs.

What comes back: the event with its `state` (`waiting` before `from`, `open`, `over`, `withdrawn`), `taken` (per
screen the scope reached: true once a schedule there took it, or it lapsed untaken) and, on a PUT, `result`.

**Sending again.** The same id with the same body is sent once however often it is PUT (`result: unchanged`), so a
nightly sync can re-send everything. A changed body withdraws the copies no schedule has taken yet and sends it
again (`replaced`). DELETE withdraws the copies not yet taken.

**Once a schedule has taken it.** What that schedule made (a picture in a bucket, say) is its own to remove, so it
is told: a DELETE inside the window throws the door's own event `feed_withdrawn` at each screen whose schedule took
the item, with `{"id": <the sender's id>, "event": "feed.<name>"}`, until the window would have ended. A correction
is not announced that way: the item arrives again as itself, so a schedule that tags what it makes with the
sender's id (the sender puts it in the payload) replaces the earlier one. `feed_withdrawn` has no dot, so no sender
can throw it and a `feed.*` trigger doesn't take it.

**Drafts and cards.** `payload.draft: true` is delivered at once, however far ahead `from` is: the schedule draws the
card and doesn't show it. One item's GET lists its `cards` (screen, version, url, made_at, showing, and from a
checked generate `checked` / `retried` / `fallback`). **A restart doesn't lose a card:** at start-up the door sends
again, to each screen whose schedule took it, an item sent in the last half hour (a draft, or one inside its window,
with a `kind` and `text`) whose current version has no card there (2 Dec: a Flask restart 5 s into the bowling
draft's drawing lost it). the-beast's and devtest's `feed.*` card trigger is urgent, so a card is drawn behind the
step in hand, not behind the whole morning commission.

**Votes.** `votes` (a whole number, 0 to 10000) is the people who liked the item, e.g. its Slack post's thumbs
(owner, 3 Dec). It isn't part of the item: a PUT whose only change is `votes` is `unchanged` and draws nothing
again, and a PUT without it keeps the last. The door gives it to the screens under the card's id tag
(`payload.id`, else the item's id), and a display step with `show: Fair` shares the screen's airtime among the cards
by weight, 1 + the square root of the votes: 4 votes is three times the airtime of none, 9 is four times. Fair takes
them in turn (stride scheduling, `routes/bucket_select.py` "fair shares"; its record is `shares.json` and `votes.json`
in the state folder), and a card that joins starts level with the rest. the-beast's card slots (:05 and :35, 08:05
to 21:00) are Fair.

Code: `routes/api_v1/events.py` (the door's own record is `api_events` in `accounts.db`). Tests:
`tests/unit/test_api_v1_events.py`.

### Retries

Send an `Idempotency-Key` header (any string up to 200 characters) with a POST. The same key and body again returns
the first generation (header `Idempotent-Replayed: true`). The same key with a different body is a 409.

### Errors

Every error is `{"error": {"code": "…", "message": "…"}}`.

| Status | Codes |
|---|---|
| 400 | `bad_request`, `bad_params`, `bad_image`, `image_not_public`, `image_unreachable`, `image_too_large`, `images_required`, `unknown_workflow`, `unknown_refiner`, `unknown_destination` |
| 401 | `key_required`, `invalid_key`, `key_revoked`, `key_expired` (with `WWW-Authenticate`) |
| 403 | `scope_missing`, `destination_not_allowed`, `scope_not_allowed` (an event's `scope`), `wrong_api` |
| 404 | `not_found` (another key's generation is not found, too) |
| 409 | `idempotency_conflict` |
| 429 | `rate_limited`, `too_many_running`, `quota_exceeded`, each with `Retry-After` |
| 503 | `api_off`, `generation_off` |

Successful answers carry `Cache-Control: no-store` and `RateLimit-Limit`/`RateLimit-Remaining`.

## Tests and checks

- `tests/unit/test_api_v1.py`: keys (shown once, hashed, rolled with and without grace, revoked, expired), the gates
  (v1 only, scopes, screens, with sign-in off too), the rate limit, the limits, idempotency, cancel, a run lost to a
  restart, image intake (base64, a key's own output, LAN addresses refused). The generator is a stand-in.
- `scripts/check_api.py`: end to end on the running app. It makes a key, checks the refusals, makes one real picture
  (a fast workflow, a few pence; `--no-generate` skips it), fetches it back, finds its job, then rolls and revokes the
  key. It never publishes.
- `tools/ui_evals/api_keys.py`: the Settings fold in a real browser, on a phone and a desktop. It makes a key,
  sees it once and then in the list, and revokes it. The check answers the key calls itself, so no key is ever made.

## Not yet

- No webhooks: poll with `?wait=`. A signed callback is the natural next step if an app needs one.
- `outputs[].url` is under `/output/`, which serves any file to anyone who knows its name (docs/ACCOUNTS.md "Not
  yet"). `download_url` needs the key.
- The URL check resolves the host before fetching. A host that changes its address between the check and the fetch
  (DNS rebinding) isn't caught.
- Only admins make keys; people can't yet make their own.
- A key's "last used from" is the address the request reached Flask from. Waitress trusts no proxy and drops
  `X-Forwarded-For`, so a call through the https proxy or the LAN port proxy shows the proxy's address, not the caller's.
