"""Stage 1 of the screen-feed integration test (30 Nov): the sender's own sample calls, replayed in order through the
real events door into the real scheduler, with a reference schedule that draws and one that shows.

The calls are screen_feed_events.json, a copy of notion-bot's projects/screen-feed/fixtures/events.json (the sender
keeps it; copy it again when it changes). Each call's `at` is the sender's clock and its `expect` begins with what
the door must answer. The reference schedule is this test's, not finsbury's: it shows the contract can be met with
the scheduler's own pieces (a `feed.*` trigger, generate's images / tags / metadata, purge and display by tag).

Stood in for: the clock, the generator (a file per generation), the filing of a picture in a bucket, and the fetch
of a photo link (PLACEHOLDER-FAILS fails, as the fixtures ask)."""
import io
import json
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

import routes.bucket_api as bucket_api
import routes.publisher as publisher
import routes.scheduler as sch
import routes.scheduler_handlers as sh
import routes.scheduler_utils as su
import routes.utils as ru
from routes import bucket_select as bs
from routes.api_v1 import events, inputs
from routes.auth import core
from scheduler_sim import Sim
from test_api_v1 import app, caller, env, make_key  # noqa: F401  (env and app are fixtures)

FIXTURES = json.loads((Path(__file__).parent / "screen_feed_events.json").read_text())
CALLS = FIXTURES["calls"]
START = datetime(2026, 12, 3, 7, 40, 0)
HOUSE = {"the-beast": ["work"], "cloud": ["work"]}

FACE = ("{{ _event.payload.people[0].photos[0] if _event.payload.people "
        "else (_event.payload.photos[0] if _event.payload.photos else '') }}")
CLOUD = {"triggers": [
    {"type": "event", "value": "feed.*", "trigger_actions": {"instructions_block": [
        {"action": "purge", "tag": "{{ _event.payload.id }}"},                      # a correction replaces
        {"action": "generate", "publish": False, "input": {"prompt": "{{ _event.payload.text }}"},
         "images": [FACE], "tags": ["work-card", "{{ _event.payload.id }}"],
         "metadata": {"show_from": "{{ _event.active_from }}", "show_until": "{{ _event.expires }}",
                      "kind": "{{ _event.payload.kind }}"}}]}},
    {"type": "event", "value": "feed_withdrawn", "trigger_actions": {"instructions_block": [
        {"action": "purge", "tag": "{{ _event.payload.id }}"}]}}]}


def jpeg():
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "blue").save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture
def house(env, app, monkeypatch, tmp_path):
    real_generate, real_purge = sh.handle_generate, sh.handle_purge
    sim = Sim(monkeypatch, tmp_path, START, HOUSE)
    dests = [{"id": d, "name": d, "groups": g, "has_bucket": True} for d, g in HOUSE.items()]
    monkeypatch.setattr(core.smconfig, "destinations", lambda *a: dests)
    sim_load = ru._load_json_once
    monkeypatch.setattr(ru, "_load_json_once", lambda cat, name, *a, **k: sim_load(
        "destination" if cat == "publish_destinations" else cat, name, *a, **k))
    for mod in (events, bs):
        monkeypatch.setattr(mod, "datetime", su.datetime)                       # the simulated clock
    bs._cache.clear()
    buckets = tmp_path / "buckets"
    monkeypatch.setattr(bucket_api, "bucket_path", lambda b: buckets / b)
    monkeypatch.setattr(bucket_api, "load_meta", lambda b: json.loads((buckets / b / "bucket.json").read_text())
                        if (buckets / b / "bucket.json").exists() else {"sequence": [], "favorites": []})

    # the real generate and purge instructions, over a stand-in generator, filing and photo fetch
    monkeypatch.setattr(sch, "handle_generate", real_generate)
    monkeypatch.setattr(sch, "handle_purge", real_purge)
    monkeypatch.setattr(sh, "_generation_refused", lambda *a, **k: False)
    sim.generations, sim.fetched = [], []

    def generate(input_obj=None, **kw):
        data = input_obj["data"]
        f = tmp_path / f"gen-{len(sim.generations):03d}.jpg"
        f.write_bytes(jpeg())
        sim.generations.append({"prompt": data["prompt"], "images": len(data.get("images") or []), "t": sim.clock.now()})
        return [{"published_path": str(f)}]
    monkeypatch.setattr(sh, "get_generation_service", lambda: generate)

    def file_it(source=None, publish_destination_id=None, metadata=None, **kw):
        folder = buckets / publish_destination_id
        name = Path(str(source)).name
        (folder / name).write_bytes(Path(str(source)).read_bytes())
        (folder / (name + ".json")).write_text(json.dumps(metadata or {}))
        meta = bucket_api.load_meta(publish_destination_id)
        meta["sequence"].append({"file": name})
        (folder / "bucket.json").write_text(json.dumps(meta))
        return {"success": True, "meta": {"filename": name}}
    monkeypatch.setattr(sh, "publish_to_destination", file_it)

    def fetch(url):
        sim.fetched.append(url)
        if "PLACEHOLDER-FAILS" in url:
            raise inputs.Refused("image_unreachable", "no such picture")
        return jpeg()
    monkeypatch.setattr(inputs, "fetch", fetch)

    _, secret = make_key(app, scopes=["generate", "events"], destinations=["the-beast"])
    sim.api = caller(app, secret)
    sim.install("cloud", CLOUD)
    sim.install("the-beast", {"triggers": []})
    sim.buckets = buckets
    yield sim
    sim.cleanup()


def goto(sim, when, settle=90):
    """Let the house reach `when` (never backwards), running what is due."""
    if isinstance(when, str):
        when = datetime.fromisoformat(when)
    sim.clock.t = max(sim.clock.t, (when - START).total_seconds())
    sim.run(seconds=settle)


def send(sim, call):
    goto(sim, call["at"])
    url = f"/api/v1/events/{call['id']}"
    r = sim.api.put(url, json=call["body"]) if call["method"] == "PUT" else sim.api.delete(url)
    sim.run(seconds=90)
    return r


def pictures(sim, bucket="cloud"):
    """{sender id: [sidecar, ...]} of the pictures in a bucket (the id is the tag a schedule gave them)."""
    out = {}
    for side in sorted((sim.buckets / bucket).glob("*.jpg.json")):
        d = json.loads(side.read_text())
        ids = [t for t in d.get("tags") or [] if t != "work-card"]
        out.setdefault(ids[0] if ids else "?", []).append(d)
    return out


def showable(sim, when):
    """The sender ids a screen may show from cloud's bucket at `when`."""
    names = bs.pool("cloud", tag="work-card", now=datetime.fromisoformat(when))["files"]
    tags = {n: json.loads((sim.buckets / "cloud" / (n + ".json")).read_text())["tags"] for n in names}
    return sorted(t for ts in tags.values() for t in ts if t != "work-card")


def play(sim, upto):
    """Send the calls up to and including index `upto` that haven't been sent; -> the last answer."""
    r = None
    for i in range(getattr(sim, "sent", 0), upto + 1):
        call = CALLS[i]
        r = send(sim, call)
        body = r.get_json()
        first = call["expect"].split(";")[0].split()[0]
        want = {"taken": "created"}.get(first, first)
        got = body.get("result") or body.get("state")
        assert r.status_code in (200, 201) and got == want, (i, call["case"], body)
    sim.sent = upto + 1
    return r


def test_the_fixtures_are_the_shape_the_door_takes():
    assert len(CALLS) == 14 and {c["method"] for c in CALLS} == {"PUT", "DELETE"}
    kinds = {c["body"]["event"] for c in CALLS if c["method"] == "PUT"}
    assert kinds == {"birthday", "anniversary", "welcome", "win", "milestone", "notice"}
    for c in CALLS:
        if c["method"] == "PUT":
            p = c["body"]["payload"]
            assert p["id"] == c["id"] and p["kind"] == c["body"]["event"] and c["body"]["scope"] == "work"
            assert len(json.dumps(p)) < 16 * 1024 and all(len(x["photos"]) >= 1 for x in p["people"])


def test_every_kind_is_taken_by_one_trigger_and_carries_its_face_tag_and_window(house):
    play(house, 2)
    made = pictures(house)
    assert sorted(made) == ["anniversary-2026-12-03", "birthday-2026-12-03", "welcome-2026-12-03"]
    assert [g["prompt"] for g in house.generations] == ["Happy birthday, Maria!", "Henry is three years at Nous today",
                                                        "Welcome to Nous, Nick!"]
    assert all(g["images"] == 1 for g in house.generations)
    assert [u.split("PLACEHOLDER-")[1].split("=")[0] for u in house.fetched] == ["maria-1", "henry-1", "nick-1"]
    b, w = made["birthday-2026-12-03"][0], made["welcome-2026-12-03"][0]
    assert (b["show_from"], b["show_until"], b["kind"]) == ("2026-12-03T00:00:00", "2026-12-03T23:59:59", "birthday")
    assert w["show_until"] == "2026-12-05T23:59:59"
    assert house.api.get("/api/v1/events/birthday-2026-12-03").get_json()["taken"] == {"the-beast": False, "cloud": True}


def test_the_same_call_again_makes_nothing_new(house):
    play(house, 3)
    assert len(house.generations) == 3 and len(pictures(house)["birthday-2026-12-03"]) == 1


def test_a_slack_item_waits_its_ten_minutes_then_uses_the_event_photo(house):
    play(house, 4)
    assert "slack-1796292900.000100-0" not in pictures(house) and len(house.generations) == 3
    goto(house, "2026-12-03T10:26:00")
    assert len(pictures(house)["slack-1796292900.000100-0"]) == 1
    assert "PLACEHOLDER-party-1" in house.fetched[-1] and house.generations[-1]["images"] == 1
    assert house.generations[-1]["t"] >= datetime(2026, 12, 3, 10, 25)


def test_a_correction_after_it_was_taken_replaces_the_picture(house):
    play(house, 4)
    goto(house, "2026-12-03T10:26:00")
    play(house, 5)
    mine = pictures(house)["slack-1796292900.000100-0"]
    assert [d["prompt"] for d in mine] == ["Record week for switches: well done, ops and product!"]
    assert len(pictures(house)) == 4, "the other pictures are untouched"


def test_a_delete_after_it_was_taken_reaches_the_schedule_which_removes_the_picture(house):
    play(house, 5)
    assert "anniversary-2026-12-03" in pictures(house)
    r = play(house, 6)
    assert r.get_json()["state"] == "withdrawn"
    assert "anniversary-2026-12-03" not in pictures(house) and len(pictures(house)) == 3
    assert not (su.active_events.get("the-beast") or {}).get(events.WITHDRAWN), "only the schedule that took it is told"


def test_a_correction_before_the_window_makes_one_picture_with_the_corrected_words(house):
    play(house, 8)
    assert "slack-1796374800.000200-0" not in pictures(house)
    goto(house, "2026-12-04T09:11:00")
    assert [d["prompt"] for d in pictures(house)["slack-1796374800.000200-0"]] == ["Office closes at 4pm on Friday"]
    assert sum("Office closes" in g["prompt"] for g in house.generations) == 1


def test_a_delete_inside_the_ten_minutes_means_nothing_is_ever_made(house):
    play(house, 10)
    goto(house, "2026-12-04T14:30:00")
    assert "slack-1796392800.000300-0" not in pictures(house)
    assert not any("100,000" in g["prompt"] for g in house.generations)
    assert not (su.active_events.get("cloud") or {}).get(events.WITHDRAWN), "nobody took it: nobody is told"


def test_two_people_a_failed_photo_and_no_photo_at_all(house):
    play(house, 13)
    made = pictures(house)
    two, failed, none = (made[i][0] for i in ("birthday-2026-12-07", "anniversary-2026-12-07", "birthday-2026-12-08"))
    assert two["prompt"] == "Happy birthday, Jacob B. and Sina!" and failed["prompt"] == "Happy Nous-iversary, Clare!"
    by_prompt = {g["prompt"]: g["images"] for g in house.generations}
    assert by_prompt[two["prompt"]] == 1 and by_prompt[failed["prompt"]] == 0 and by_prompt[none["prompt"]] == 0
    assert sum("jacob-b-1" in u for u in house.fetched) == 1 and not any("sina" in u for u in house.fetched)


def test_what_a_screen_may_show_day_by_day_and_that_display_picks_from_it(house):
    play(house, 13)
    goto(house, "2026-12-08T08:00:00")
    win, notice = "slack-1796292900.000100-0", "slack-1796374800.000200-0"
    assert showable(house, "2026-12-03T13:00:00") == sorted(["birthday-2026-12-03", "welcome-2026-12-03", win])
    assert showable(house, "2026-12-04T12:00:00") == sorted(["welcome-2026-12-03", win, notice])
    assert showable(house, "2026-12-06T12:00:00") == [win]
    assert showable(house, "2026-12-07T12:00:00") == ["anniversary-2026-12-07", "birthday-2026-12-07"]
    assert showable(house, "2026-12-08T12:00:00") == ["birthday-2026-12-08"]
    assert showable(house, "2026-12-09T12:00:00") == []

    assert publisher.display_from_bucket("the-beast", "Random", bucket="cloud", tag="work-card") == \
        {"success": True, "meta": {"filename": house.shown("the-beast")[-1][1]}}
    shown = json.loads((house.buckets / "cloud" / (house.shown("the-beast")[-1][1] + ".json")).read_text())
    assert "birthday-2026-12-08" in shown["tags"]
    goto(house, "2026-12-09T08:00:00")
    assert publisher.display_from_bucket("the-beast", "Random", bucket="cloud", tag="work-card") == {"success": True, "nothing": True}
