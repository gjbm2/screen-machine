# Scheduler Event System

The Scheduler Event System enables communication between schedulers through events. Events can be thrown by one scheduler and picked up by another, allowing for coordination and complex workflows.

## Key Components

### Backend (Python)

1. **Event Storage**
   - `EventEntry` dataclass for event representation
   - Destination-specific event queues
   - Event history tracking

2. **Event API Endpoints**
   - `POST /api/schedulers/events/throw` - Create new events
   - `GET /api/schedulers/events?destination=<dest_id>` - Get events (all, or for one destination)
   - `DELETE /api/schedulers/events/<event_key>` - Clear specific events (also `DELETE /api/schedulers/events` and `/api/schedulers/events/by-id`)

3. **Event Processing**
   - Event triggers in schedule definitions
   - Event fanout to destinations
   - Single consumer vs multi-consumer events

### Frontend (React)

1. **SchedulerEventsPanel**
   - Event creation form with all options
   - Live event queue display
   - Event history display
   - Payload inspection

## Event Properties

| Property       | Description                               | Required |
|----------------|-------------------------------------------|----------|
| event          | The event key                             | Yes      |
| display_name   | User-friendly name for UI/logs            | No       |
| scope          | A destination id, a group name, or "global" (API default "global"; in a schedule, the current destination) | No |
| ttl            | Time-to-live (e.g., "60s", "5m", "2h")    | No       |
| delay          | Time to delay activation                  | No       |
| future_time    | Specific activation time                  | No       |
| payload        | Custom data object to pass with event     | No       |
| single_consumer| If true, event removed after first trigger| No       |


## Event Flow

1. **Creation**: Events are created via API or UI
2. **Storage**: Events are stored in destination-specific queues
3. **Processing**: During scheduler loop execution, events are checked for matches
4. **Consumption**: Matched events trigger actions and are removed if single_consumer=true
5. **History**: Triggered events are added to history for auditing

## Usage in Schedules

Events can be used as triggers in schedules:

```json
{
  "triggers": [
    {
      "type": "event",
      "value": "user_login",
      "trigger_actions": {
        "instructions_block": [
          {"action": "set_var", "var": "user_logged_in", "input": {"value": true}},
          {"action": "log", "message": "User login event received"}
        ]
      }
    }
  ]
}
```

## Creating Events from Schedules

Events can be created from within schedules with the `throw_event` action:

```json
{
  "action": "throw_event",
  "event": "image_generated",
  "scope": "north-screen",
  "payload": {"image": "{{ vars.generated_image }}"}
}
```

## The event's own window in templates

An instruction set off by an event trigger sees the event as `_event`: `key`, `payload`, `unique_id`, `created_at`,
`display_name`, `scope`, and (30 Nov) its own window, `active_from` and `expires`, as ISO date-times. So what an
event sets off can carry the window on without the sender repeating it in the payload.

## Events from other apps

`PUT /api/v1/events/{id}` (docs/API.md "Events") lets an app with an API key send an event with a window. It is
thrown like any other, always named `feed.<name>`, to a screen or a group. Nothing reacts unless a schedule has a
trigger on that name.

- **A trigger's `value` may end in `*`:** it then takes every event whose name starts that way, one a pass, in name
  order. `feed.*` is everything another app sent; `_event.key` says which it was.
- **`feed_withdrawn`** is thrown by the door itself when a sender deletes an item a schedule here already took
  (payload `id`, `event`). It is for the schedule that took it to remove what it made.

## Timed pictures: a tag on the command, a window on the picture

Owner, 30 Nov. Two general pieces, neither of which knows what a picture is for:

- **`generate` takes `tags` and `metadata`.** `tags` are the schedule's own words on each picture made (kept
  through the AI tagging pass, like a person's; docs/ART_TAGS.md). `metadata` keys go into the picture's sidecar.
- **A picture can have a showing window:** `show_from` and `show_until` in its sidecar. A date is that whole day;
  a date and time is to the second, in this machine's time unless it carries an offset. Outside its window no
  selecting command picks it. A bound that is there but unreadable keeps the picture out (and is logged once).
  A copy to another bucket carries the window, as it carries the tags.
- **`display` takes a `tag`.** `Next`, `Previous` and `Random` then choose only among the bucket's pictures
  carrying it, favourites or not, in the bucket's order. Without a tag it is the favourites, as before. Either
  way a picture outside its window is left out.
- **`generate`'s `images` may be public web links** (`https://…`), fetched when the instruction runs, through
  the generation API's own door (public internet only, redirects checked hop by hop, 20 MB). One that fails, or an
  entry a template left empty, is left out and the picture is still made.
- **`purge` takes a `tag`:** only the bucket's pictures carrying it go (favourites stay unless asked). A tag that
  comes out empty removes nothing. With `generate`'s `tags` this is how a schedule replaces what it made earlier
  for the same thing.
- **Nothing to show is quiet.** When the tag or the windows leave nothing, the screen is left as it is and the
  schedule log says so; it is not an error. (A bucket with no favourites at all, asked without a tag, is still the
  error it was.)

Together: an event with a window arrives; a schedule that generates takes it and files a tagged picture carrying
the window; a schedule that displays picks from the tagged pictures.

```json
{"type": "event", "value": "feed.card", "trigger_actions": {"instructions_block": [
  {"action": "generate", "publish": false,
   "input": {"prompt": "{{ _event.payload.text }}"},
   "tags": ["{{ _event.scope }}-card"],
   "metadata": {"show_from": "{{ _event.active_from }}", "show_until": "{{ _event.expires }}"}}
]}}
```

```json
{"action": "display", "show": "Random", "bucket": "cloud", "tag": "work-card"}
```

A fuller reference, with a sender's id in the payload so a correction replaces and a withdrawal removes, is the
schedule in `tests/unit/test_screen_feed_contract.py`: it is run against the sender's own sample calls.

The same window works for any picture: a day's set filed with today as its window, or a favourite given a
`show_until`, drops out of every selection when the time comes.

Things to know:

- `Next` and `Previous` go on from the picture on the screen. If that picture isn't one of the tagged ones (the
  screen was showing something else), they start at the first.
- The first selection over a bucket reads every sidecar once; after that only the ones that changed.
- Withdrawing an event (docs/API.md) doesn't itself remove a picture already made from it: the schedule that
  made it is sent `feed_withdrawn` and removes it, if it was written to.
- A picture on a screen when it is purged stays there until that screen's next change.

Code: `routes/bucket_select.py`, `routes/publisher.display_from_bucket`, `routes/scheduler_handlers.py`
(`handle_display`, `_mark_generated`). Tests: `tests/unit/test_bucket_select.py`.

## Debugging Events

1. View active events and history in the Events Panel
2. Check scheduler logs for event processing information
3. Use the single_consumer=false option for initial testing to prevent events from being consumed

## Best Practices

1. Choose meaningful event keys that describe the event (e.g., "image_generated", "user_logged_in")
2. Use display_name for human-readable descriptions
3. Include payloads with relevant data to avoid duplicating information
4. Consider TTL settings to prevent stale events from building up
5. Use single_consumer=true for events that should only trigger once
6. Prefer destination-specific events over global events for performance 