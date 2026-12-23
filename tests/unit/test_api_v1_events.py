"""Timed events from other apps (routes/api_v1/events.py; owner, 30 Nov): a key with the `events` scope sends an event
to the scheduler's own queue; a schedule with a trigger on its name takes it and carries its window on. The scheduler
is the real one, in the simulated house (scheduler_sim.py); the API is the real one with a stand-in accounts DB."""
from datetime import datetime

import pytest

import routes.scheduler_utils as su
from routes.api_v1 import events
from routes.auth import core
from scheduler_sim import Sim
from test_api_v1 import app, caller, env, make_key  # noqa: F401  (env and app are fixtures)

START = datetime(2026, 12, 1, 9, 0, 0)
HOUSE = {"the-beast": ["work"], "cloud": ["drawing-room", "work"], "north-screen": ["drawing-room"]}


@pytest.fixture
def house(env, app, monkeypatch, tmp_path):
    sim = Sim(monkeypatch, tmp_path, START, HOUSE)
    dests = [{"id": d, "name": d, "groups": g, "has_bucket": True} for d, g in HOUSE.items()]
    monkeypatch.setattr(core.smconfig, "destinations", lambda *a: dests)
    monkeypatch.setattr(events, "datetime", su.datetime)          # the door reads the simulated clock too
    _, secret = make_key(app, scopes=["generate", "events"], destinations=["the-beast"])
    sim.api = caller(app, secret)
    yield sim
    sim.cleanup()


def queued(dest, key="feed.card"):
    return list((su.active_events.get(dest) or {}).get(key) or [])


CARD = {"event": "card", "scope": "work", "from": "2026-12-03", "until": "2026-12-03",
        "payload": {"text": "Priya's fifth anniversary at Nous"}}


# ---------------------------------------------------------------- who may send, and where

def test_a_key_without_the_scope_may_not_send(house, app):
    _, plain = make_key(app)
    r = caller(app, plain).put("/api/v1/events/a", json=CARD)
    assert r.status_code == 403 and r.get_json()["error"]["code"] == "scope_missing"
    assert caller(app).put("/api/v1/events/a", json=CARD).status_code == 401
    assert caller(app, plain).get("/api/v1/events").status_code == 403


def test_it_goes_to_a_ticked_screen_or_a_group_that_screen_is_in(house):
    listed = house.api.get("/api/v1/events").get_json()
    assert listed["scopes"] == {"screens": ["the-beast"], "groups": ["work"]} and listed["prefix"] == "feed."
    assert house.api.put("/api/v1/events/a", json={**CARD, "scope": "the-beast"}).status_code == 201
    assert house.api.put("/api/v1/events/b", json=CARD).status_code == 201
    for scope in ("north-screen", "drawing-room", "cloud", "global", "nowhere"):
        r = house.api.put("/api/v1/events/c", json={**CARD, "scope": scope})
        assert r.status_code == 403 and r.get_json()["error"]["code"] == "scope_not_allowed", scope
    assert [e.scope for e in queued("the-beast")] == ["the-beast", "work"] and len(queued("cloud")) == 1
    assert not queued("north-screen")


@pytest.mark.parametrize("change,says", [
    ({"event": "Commission_day"}, "event is a name"),               # never a schedule's own event
    ({"event": "../x"}, "event is a name"),
    ({"until": None}, "until is needed"),
    ({"until": "2026-11-30"}, "until is after from"),
    ({"from": "2026-11-01", "until": "2026-11-30"}, "already past"),
    ({"until": "next week"}, "until is a date"),
    ({"until": "2028-06-01"}, "at most"),
    ({"payload": ["a list"]}, "payload is a JSON object"),
    ({"payload": {"big": "x" * 20000}}, "payload is a JSON object"),
    ({"ttl": "5m"}, "unknown field"),
    ({"scope": None}, "scope is a screen or a group"),
])
def test_what_is_refused(house, change, says):
    r = house.api.put("/api/v1/events/a", json={**CARD, **change})
    assert r.status_code == 400 and says in r.get_json()["error"]["message"], r.get_json()
    assert not queued("cloud") and not queued("the-beast")


def test_a_bad_id_is_refused(house):
    assert house.api.put("/api/v1/events/has%20space", json=CARD).status_code == 400


# ---------------------------------------------------------------- it is the scheduler's own event

def test_it_is_thrown_prefixed_with_its_window_as_the_events_own(house):
    r = house.api.put("/api/v1/events/anniv-priya", json={**CARD, "event": "feed.card", "display_name": "Priya 5"})
    body = r.get_json()
    assert r.status_code == 201 and body["result"] == "created" and body["event"] == "feed.card"
    assert (body["from"], body["until"], body["state"]) == ("2026-12-03T00:00:00", "2026-12-03T23:59:59", "waiting")
    assert body["taken"] == {"the-beast": False, "cloud": False}
    e = queued("cloud")[0]
    assert (e.key, e.scope, e.display_name) == ("feed.card", "work", "Priya 5")
    assert (e.active_from, e.expires) == (datetime(2026, 12, 3), datetime(2026, 12, 3, 23, 59, 59))
    assert e.payload == {"text": "Priya's fifth anniversary at Nous"}


def test_without_a_from_it_is_open_at_once(house):
    body = house.api.put("/api/v1/events/now", json={"event": "card", "scope": "work", "until": "2026-12-01T17:00"}).get_json()
    assert body["state"] == "open" and body["from"] == "2026-12-01T09:00:00" and body["until"] == "2026-12-01T17:00:00"


def test_the_same_id_and_body_is_sent_once_however_often_it_is_put(house):
    for expected in ("created", "unchanged", "unchanged"):
        assert house.api.put("/api/v1/events/a", json=CARD).get_json()["result"] == expected
    assert len(queued("cloud")) == 1 and len(queued("the-beast")) == 1
    listed = house.api.get("/api/v1/events").get_json()["data"]
    assert [e["id"] for e in listed] == ["a"]


def test_a_changed_body_withdraws_the_untaken_copies_and_sends_it_again(house):
    house.api.put("/api/v1/events/a", json=CARD)
    first = queued("cloud")[0].unique_id
    r = house.api.put("/api/v1/events/a", json={**CARD, "payload": {"text": "Priya's FIFTH anniversary"}})
    assert r.get_json()["result"] == "replaced"
    assert [e.payload["text"] for e in queued("cloud")] == ["Priya's FIFTH anniversary"]
    assert queued("cloud")[0].unique_id != first and len(queued("the-beast")) == 1


def test_votes_are_kept_and_given_to_the_cards_without_drawing_again(house, monkeypatch):
    """Slack thumbs (owner, 3 Dec: "upvotes ... increase how much airtime the cards get"): votes on a PUT go to the
    screens' fair shares under the card's id tag; a change in votes alone is not a change in the item."""
    given = []
    monkeypatch.setattr(events.bucket_select, "set_votes", lambda tag, n: given.append((tag, n)))
    item = {**CARD, "payload": {**CARD["payload"], "id": "slack-1.2-0"}}
    assert house.api.put("/api/v1/events/a", json=item).get_json()["votes"] == 0
    first = queued("cloud")[0].unique_id
    body = house.api.put("/api/v1/events/a", json={**item, "votes": 4}).get_json()
    assert (body["result"], body["votes"]) == ("unchanged", 4)
    assert [e.unique_id for e in queued("cloud")] == [first]            # not sent again, not drawn again
    assert house.api.put("/api/v1/events/a", json=item).get_json()["votes"] == 4    # absent keeps them
    assert given == [("slack-1.2-0", 4), ("slack-1.2-0", 4)]
    for bad in (-1, 1.5, True, "3", 10001):
        assert house.api.put("/api/v1/events/a", json={**item, "votes": bad}).status_code == 400


def test_delete_withdraws_what_no_schedule_has_taken(house, app):
    house.api.put("/api/v1/events/a", json=CARD)
    _, other = make_key(app, scopes=["generate", "events"], destinations=["the-beast"])
    assert caller(app, other).delete("/api/v1/events/a").status_code == 404          # another key's: not found
    assert caller(app, other).get("/api/v1/events/a").status_code == 404
    r = house.api.delete("/api/v1/events/a")
    assert r.status_code == 200 and r.get_json()["state"] == "withdrawn"
    assert not queued("cloud") and not queued("the-beast")
    assert house.api.put("/api/v1/events/a", json=CARD).get_json()["result"] == "replaced"   # sent again after that
    assert len(queued("cloud")) == 1


# ---------------------------------------------------------------- a schedule takes it and carries the window on

CLOUD = {"triggers": [{"type": "event", "value": "feed.card", "trigger_actions": {"instructions_block": [
    {"action": "generate", "input": {"prompt": "{{ _event.payload.text }}"}, "publish": False,
     "tags": ["{{ _event.scope }}-card"],
     "metadata": {"show_from": "{{ _event.active_from }}", "show_until": "{{ _event.expires }}"}}]}}]}


def test_the_schedule_with_a_trigger_takes_it_when_its_window_opens_and_passes_the_window_on(house):
    house.install("cloud", CLOUD)
    house.install("the-beast", {"triggers": []})
    house.api.put("/api/v1/events/a", json=CARD)
    house.run(minutes=60)
    assert not house.actions, "nothing happens before the window"
    house.clock.t = (datetime(2026, 12, 3, 0, 0, 30) - START).total_seconds()
    house.run(minutes=2)
    (_, dest, action, ins), = house.actions
    assert (dest, action) == ("cloud", "generate")
    assert ins["input"]["prompt"] == "Priya's fifth anniversary at Nous" and ins["tags"] == ["work-card"]
    assert ins["metadata"] == {"show_from": "2026-12-03T00:00:00", "show_until": "2026-12-03T23:59:59"}
    seen = house.api.get("/api/v1/events/a").get_json()
    assert seen["state"] == "open" and seen["taken"] == {"the-beast": False, "cloud": True}

    assert house.api.put("/api/v1/events/a", json=CARD).get_json()["result"] == "unchanged"   # the nightly re-send
    house.run(minutes=5)
    assert len(house.actions) == 1, "a re-sent event sets nothing off twice"


def test_one_sent_inside_its_window_is_taken_at_once(house):
    house.install("cloud", CLOUD)
    house.api.put("/api/v1/events/late", json={"event": "card", "scope": "work", "until": "2026-12-01T18:00",
                                               "payload": {"text": "Cake in the kitchen"}})
    house.run(minutes=2)
    (_, dest, action, ins), = house.actions
    assert dest == "cloud" and ins["metadata"] == {"show_from": "2026-12-01T09:00:00", "show_until": "2026-12-01T18:00:00"}


def test_an_exact_trigger_takes_its_event_before_a_family_trigger(house):
    """the-beast: "feed.next" steps the day on; "feed.*" draws a card for everything else, and must not draw one for
    a next (owner, 1 Dec): a trigger naming the event exactly takes it first."""
    house.install("cloud", {"triggers": [
        {"type": "event", "value": "feed.*", "trigger_actions": {"instructions_block": [
            {"action": "generate", "publish": False, "input": {"prompt": "{{ _event.payload.text }}"}}]}},
        {"type": "event", "value": "feed.next", "trigger_actions": {"instructions_block": [
            {"action": "display", "show": "Next", "tag": "approved", "day": "latest"}]}}]})
    house.api.put("/api/v1/events/n1", json={"event": "next", "scope": "work", "until": "2026-12-01T18:00"})
    house.api.put("/api/v1/events/c1", json={"event": "card", "scope": "work", "until": "2026-12-01T18:00",
                                             "payload": {"text": "Cake in the kitchen"}})
    house.run(minutes=2)
    assert sorted(a for _, d, a, _ in house.actions if d == "cloud") == ["display", "generate"]


def test_a_minute_step_that_ends_early_does_not_end_the_next_block(house):
    """the-beast's minute step ends early most minutes (terminate, block). That used to throw an urgent __exit_block__
    lasting 60 s, which ended the next block: a Slack post's card was drawn but never shown (1 Dec)."""
    house.install("cloud", {"triggers": [
        {"type": "day_of_week", "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
         "scheduled_actions": [{"time": "00:00", "repeat_schedule": {"every": "1", "until": "23:59"},
                                "trigger_actions": {"instructions_block": [
                                    {"action": "terminate", "mode": "block", "test": "{{ true }}"},
                                    {"action": "publish", "source": "never.jpg"}]}}]},
        {"type": "event", "value": "feed.*", "trigger_actions": {"instructions_block": [
            {"action": "generate", "publish": False, "input": {"prompt": "{{ _event.payload.text }}"}},
            {"action": "display", "show": "Next", "tag": "{{ _event.payload.id }}"}]}}]})
    house.run(minutes=1)
    house.api.put("/api/v1/events/c1", json={"event": "card", "scope": "work", "until": "2026-12-01T18:00",
                                             "payload": {"id": "c1", "text": "Cake in the kitchen"}})
    house.run(minutes=3)
    acts = [a for _, d, a, _ in house.actions if d == "cloud"]
    assert "generate" in acts and "display" in acts and "publish" not in acts


def test_a_draft_is_delivered_at_once_even_when_its_from_is_ahead(house):
    """notion-bot 056: a post's picture is drawn as a draft straight away (shown later, once approved), though the
    item's own `from` is 10 minutes or days ahead."""
    house.install("cloud", CLOUD)
    house.api.put("/api/v1/events/d1", json={"event": "card", "scope": "work", "from": "2026-12-03", "until": "2026-12-03",
                                             "payload": {"text": "Cake", "draft": True}})
    house.run(minutes=2)
    assert [a for _, d, a, _ in house.actions if d == "cloud"] == ["generate"]


SLOW = {"triggers": [{"type": "event", "value": "feed.*", "trigger_actions": {"important": True, "instructions_block": [
    {"action": "wait", "duration": "30s"},                                     # the drawing in hand
    {"action": "generate", "publish": False, "input": {"prompt": "{{ _event.payload.text }}"}}]}}]}
DRAFT = {"event": "notice", "scope": "work", "from": "2026-12-01T09:10", "until": "2026-12-01T23:59",
         "payload": {"kind": "notice", "id": "d1", "text": "Bowling tonight", "draft": True}}


def test_a_draft_taken_just_before_a_restart_is_drawn_all_the_same(house):
    """notion-bot 059 (2 Dec, 08:11): the-beast took the bowling draft, started drawing it, and a Flask restart 5 s
    later lost the drawing; the item read taken with no card. Since 3 Dec the schedule itself runs an important block
    again that a restart cut short (routes/scheduler_inflight.py); the door still sends an item again that has no card."""
    house.install("cloud", SLOW)
    house.install("the-beast", {"triggers": []})
    house.api.put("/api/v1/events/d1", json=DRAFT)
    house.run(seconds=5)
    assert house.api.get("/api/v1/events/d1").get_json()["taken"]["cloud"] is True
    house.restart("cloud")
    house.run(minutes=4)
    assert [a for _, d, a, _ in house.actions if d == "cloud"] == ["generate"]
    assert events.redeliver_unmade() == [("d1", "cloud")]           # (no card is filed here; the-beast's copy still waits)
    house.run(minutes=2)
    assert house.api.get("/api/v1/events/d1").get_json()["taken"]["cloud"] is True


def test_an_old_or_untaken_item_is_not_sent_again(house, monkeypatch):
    monkeypatch.setattr(events, "time", su.time)                    # the door's send times on the simulated clock too
    house.install("the-beast", {"triggers": []})
    house.api.put("/api/v1/events/d1", json=DRAFT)                  # nobody takes it: it stays in the queues
    assert events.redeliver_unmade() == []
    house.install("cloud", SLOW)
    house.run(seconds=5)
    house.restart("cloud")
    house.clock.t += 31 * 60                                         # sent more than half an hour before the restart
    assert events.redeliver_unmade() == []


def test_an_urgent_card_trigger_draws_ahead_of_a_long_important_block(house):
    """A draft is drawn within a minute even while the morning commission runs (the-beast's 06:00 set takes ~12 min):
    the feed.* card trigger is urgent, so its block goes in behind the step in hand, not behind the whole set."""
    house.install("cloud", {"triggers": [
        {"type": "event", "value": "Commission_day", "trigger_actions": {"important": True, "instructions_block": [
            {"action": "for_each", "items": "range(10)", "as": "i", "instructions_block": [
                {"action": "wait", "duration": "60s"},
                {"action": "generate", "publish": False, "input": {"prompt": "set {{ i }}"}}]}]}},
        {"type": "event", "value": "feed.*", "trigger_actions": {"important": True, "urgent": True, "instructions_block": [
            {"action": "generate", "publish": False, "input": {"prompt": "{{ _event.payload.text }}"}}]}}]})
    house.throw("cloud", "Commission_day")
    house.run(minutes=2.5)
    house.api.put("/api/v1/events/d1", json=DRAFT)
    t = house.clock.t
    house.run(minutes=12)
    gens = [(at, ins["input"]["prompt"]) for at, d, a, ins in house.actions if d == "cloud" and a == "generate"]
    card = next(at for at, p in gens if p == "Bowling tonight")
    assert card - t <= 60 and len(gens) == 11, gens


def test_a_video_cards_poster_is_one_frame_made_once(tmp_path, monkeypatch):
    """notion-bot 070: a video card's preview still, for the Slack thread."""
    import subprocess
    import routes.bucketer as bk
    from PIL import Image
    monkeypatch.setattr(bk, "BASE_OUTPUT", str(tmp_path))
    video = tmp_path / "card.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=25:duration=4",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    still = events.poster(video)
    assert Image.open(still).size == (320, 180)
    made = still.stat().st_mtime_ns
    assert events.poster(video) == still and still.stat().st_mtime_ns == made      # kept, not made again
