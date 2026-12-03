"""What a selecting command may choose from (routes/bucket_select.py; owner, 30 Nov): an optional tag on the command,
an optional showing window on the picture; display's Next / Random / Previous over them, and the quiet nothing when
there is nothing to show; generate's tags and metadata reaching the sidecar and lasting through the AI pass."""
import json
import os
from datetime import datetime
from pathlib import Path

import pytest

import routes.bucket_api as bucket_api
import routes.publisher as publisher
import routes.scheduler_handlers as sh
from routes import bucket_select as bs
from routes.art_tags import sidecar

NOW = datetime(2026, 12, 3, 12, 0, 0)


@pytest.fixture
def bucket(monkeypatch, tmp_path):
    """make(bucket, {file: sidecar or None}, favourites) -> its folder; display's publishes land in `shown`."""
    bs._cache.clear()
    bs._warned.clear()
    monkeypatch.setattr(bucket_api, "bucket_path", lambda b: tmp_path / b)
    monkeypatch.setattr(bucket_api, "load_meta", lambda b: json.loads((tmp_path / b / "bucket.json").read_text())
                        if (tmp_path / b / "bucket.json").exists() else {"sequence": [], "favorites": []})
    shown = []

    def publish(source, publish_destination_id, **kw):
        shown.append(Path(source).name)
        return {"success": True}
    monkeypatch.setattr(publisher, "publish_to_destination", publish)
    monkeypatch.setattr(publisher, "get_published_info", lambda d: {"published": shown[-1]} if shown else {})

    def make(name, files, favourites=()):
        folder = tmp_path / name
        folder.mkdir(exist_ok=True)
        for f, side in files.items():
            (folder / f).write_bytes(b"picture")
            if side is not None:
                (folder / (f + ".json")).write_text(json.dumps(side))
        (folder / "bucket.json").write_text(json.dumps({"sequence": [{"file": f} for f in files],
                                                        "favorites": list(favourites)}))
        return folder
    make.shown = shown
    return make


# ---------------------------------------------------------------- the window

@pytest.mark.parametrize("start,end,inside", [
    (None, None, True),
    ("2026-12-03", "2026-12-03", True),                       # a date is that whole day
    ("2026-12-04", None, False),                              # not yet
    (None, "2026-12-02", False),                              # over
    (None, "2026-12-03T11:59:59", False),
    (None, "2026-12-03T12:00:00", True),                      # until is inclusive
    ("2026-12-03T12:00:00", None, True),
    ("2026-12-03T12:00:01", None, False),
    ("", "None", True),                                       # what a template leaves when the value wasn't there
    ("null", "", True),
    (None, "next tuesday", False),                            # there but unreadable: kept out, never shown for ever
    ("soon", None, False),
])
def test_in_window(start, end, inside):
    assert bs.in_window(start, end, NOW) is inside


def test_a_time_with_an_offset_is_this_machines_time():
    utc_noon = bs.parse_when("2026-12-03T12:00:00Z")
    assert utc_noon == datetime(2026, 12, 3, 12, tzinfo=__import__("datetime").timezone.utc).astimezone().replace(tzinfo=None)
    assert bs.parse_when("2026-12-03T12:00:00+00:00") == utc_noon
    assert bs.parse_when("2026-12-03", end=True).hour == 23 and bs.parse_when("2026-12-03").hour == 0


# ---------------------------------------------------------------- the pool

def test_without_a_tag_it_is_the_favourites_and_with_one_every_picture_carrying_it(bucket):
    bucket("cloud", {"a.jpg": {"tags": ["card"]}, "b.jpg": {"tags": ["landscape"]}, "c.jpg": {"tags": ["card", "x"]},
                     "d.jpg": None}, favourites=["b.jpg", "d.jpg"])
    assert bs.pool("cloud", now=NOW) == {"files": ["b.jpg", "d.jpg"], "candidates": 2}
    assert bs.pool("cloud", tag="card", now=NOW) == {"files": ["a.jpg", "c.jpg"], "candidates": 2}
    assert bs.pool("cloud", tag="Card ", now=NOW)["files"] == ["a.jpg", "c.jpg"]          # tags are normalised
    assert bs.pool("cloud", tag="nothing-has-this", now=NOW) == {"files": [], "candidates": 0}


def test_a_picture_outside_its_window_is_not_in_the_pool_tag_or_favourite(bucket):
    bucket("cloud", {"today.jpg": {"tags": ["card"], "show_from": "2026-12-03", "show_until": "2026-12-03"},
                     "over.jpg": {"tags": ["card"], "show_until": "2026-12-02"},
                     "later.jpg": {"tags": ["card"], "show_from": "2026-12-04T09:00:00"},
                     "always.jpg": {"tags": ["card"]},
                     "broken.jpg": {"tags": ["card"], "show_until": "whenever"}},
           favourites=["over.jpg", "always.jpg", "today.jpg"])
    # with a tag the choice is the folder's pictures in made (name) order, listed or not (1 Dec)
    assert bs.pool("cloud", tag="card", now=NOW) == {"files": ["always.jpg", "today.jpg"], "candidates": 5}
    assert bs.pool("cloud", now=NOW) == {"files": ["always.jpg", "today.jpg"], "candidates": 3}
    assert bs.pool("cloud", tag="card", now=datetime(2026, 12, 4, 9, 0))["files"] == ["always.jpg", "later.jpg"]


def test_a_changed_sidecar_is_read_again(bucket):
    folder = bucket("cloud", {"a.jpg": {"tags": ["card"], "show_until": "2026-12-02"}})
    assert bs.pool("cloud", tag="card", now=NOW)["files"] == []
    side = folder / "a.jpg.json"
    side.write_text(json.dumps({"tags": ["card"], "show_until": "2026-12-09"}))     # "just change the show until field"
    os.utime(side, ns=(side.stat().st_atime_ns, side.stat().st_mtime_ns + 1_000_000))
    assert bs.pool("cloud", tag="card", now=NOW)["files"] == ["a.jpg"]


# ---------------------------------------------------------------- display

def test_display_with_a_tag_walks_the_tagged_pictures_of_another_bucket(bucket):
    bucket("cloud", {"a.jpg": {"tags": ["work-card"]}, "b.jpg": {"tags": []}, "c.jpg": {"tags": ["work-card"]}})
    for _ in range(3):
        assert publisher.display_from_bucket("the-beast", "Next", bucket="cloud", tag="work-card") == {"success": True}
    assert bucket.shown == ["a.jpg", "c.jpg", "a.jpg"]
    bucket.shown.clear()
    for _ in range(12):
        publisher.display_from_bucket("the-beast", "Random", bucket="cloud", tag="work-card")
    assert set(bucket.shown) == {"a.jpg", "c.jpg"}


def test_nothing_to_show_changes_nothing_and_is_not_an_error(bucket):
    bucket("cloud", {"a.jpg": {"tags": ["work-card"], "show_until": "2020-01-01"}, "b.jpg": {"tags": []}},
           favourites=["a.jpg"])
    assert publisher.display_from_bucket("the-beast", "Random", bucket="cloud", tag="work-card") == {"success": True, "nothing": True}
    assert publisher.display_from_bucket("the-beast", "Next", bucket="cloud", tag="no-such-tag") == {"success": True, "nothing": True}
    assert publisher.display_from_bucket("the-beast", "Next", bucket="cloud") == {"success": True, "nothing": True}   # favourite, over
    assert bucket.shown == []


def test_no_favourites_at_all_is_still_the_error_it_was(bucket):
    bucket("cloud", {"a.jpg": None})
    r = publisher.display_from_bucket("the-beast", "Next", bucket="cloud")
    assert not r["success"] and "cloud" in r["error"]


def test_the_display_instruction_passes_its_tag_and_logs_a_quiet_nothing(monkeypatch):
    asked = []

    def service(**kw):
        asked.append(kw)
        return {"success": True, "nothing": True}
    monkeypatch.setattr(sh, "get_display_service", lambda: service)
    out = []
    sh.handle_display({"action": "display", "show": "Random", "bucket": "cloud", "tag": "work-card"}, {}, NOW, out, "the-beast")
    assert asked == [{"publish_destination_id": "the-beast", "mode": "Random", "silent": False, "bucket": "cloud",
                      "tag": "work-card"}]
    assert "Nothing to display" in out[-1] and "work-card" in out[-1]
    sh.handle_display({"action": "display", "show": "Next"}, {}, NOW, out, "the-beast")
    assert asked[-1] == {"publish_destination_id": "the-beast", "mode": "Next", "silent": False}     # as it always was


# ---------------------------------------------------------------- generate's tags and metadata

def test_a_schedules_tags_and_window_reach_the_sidecar_and_outlast_the_ai_pass(bucket, monkeypatch, tmp_path):
    import routes.bucketer
    monkeypatch.setattr(routes.bucketer, "bucket_path", lambda b: tmp_path / b)
    folder = bucket("cloud", {"new.jpg": {"prompt": "a cake", "seed": 7}, "bare.jpg": None})
    out = []
    sh._mark_generated([str(folder / "new.jpg"), "bare.jpg"], "cloud", ["Work Card", "card"],
                       {"show_from": "2026-12-03T00:00:00", "show_until": "2026-12-03T18:00:00"}, "cloud", NOW, out)
    d = json.loads((folder / "new.jpg.json").read_text())
    assert d["prompt"] == "a cake" and d["seed"] == 7                                   # every other key as it was
    assert d["tags"] == ["work-card", "card"] and d["show_until"] == "2026-12-03T18:00:00"
    assert not (folder / "bare.jpg.json").exists()                                      # no sidecar: left alone
    assert "Tagged 1 picture" in out[-1]
    sidecar.update(folder / "new.jpg", lambda x: sidecar.apply_ai(x, {"subject": ["cake"], "medium": "photo", "moods": []}, "m", 0, 1))
    assert bs.pool("cloud", tag="work-card", now=NOW)["files"] == ["new.jpg"]
    assert bs.pool("cloud", tag="cake", now=NOW)["files"] == ["new.jpg"]
    assert bs.pool("cloud", tag="work-card", now=datetime(2026, 12, 3, 18, 0, 1))["files"] == []

    sh._mark_generated(["new.jpg"], "cloud", "extra, words", None, "cloud", NOW, out)   # a bare name; tags as a string
    assert {"extra", "words"} <= set(json.loads((folder / "new.jpg.json").read_text())["tags"])


# ---------------------------------------------------------------- purge by tag

def test_purge_with_a_tag_removes_only_the_pictures_carrying_it(bucket, monkeypatch, tmp_path):
    import routes.bucketer as bk
    import routes.utils as ru
    monkeypatch.setattr(bk, "bucket_path", lambda b: tmp_path / b)
    monkeypatch.setattr(ru, "_load_json_once", lambda *a, **k: [{"id": "cloud", "has_bucket": True}])
    folder = bucket("cloud", {"a.jpg": {"tags": ["birthday-2026-12-03", "work-card"]}, "b.jpg": {"tags": ["work-card"]},
                              "c.jpg": None, "fav.jpg": {"tags": ["birthday-2026-12-03"]}}, favourites=["fav.jpg"])
    out = []
    sh.handle_purge({"action": "purge", "tag": "birthday-2026-12-03"}, {}, NOW, out, "cloud")
    assert sorted(p.name for p in folder.glob("*.jpg")) == ["b.jpg", "c.jpg", "fav.jpg"]      # favourites are kept
    assert not (folder / "a.jpg.json").exists() and "Purged 1 files" in out[-1]


def test_a_purge_whose_tag_comes_out_empty_removes_nothing(bucket, monkeypatch, tmp_path):
    import routes.bucketer as bk
    called = []
    monkeypatch.setattr(sh, "bucketer_purge_bucket", lambda **k: called.append(k) or {"removed": []})
    out = []
    for tag in ("", "   ", None):
        sh.handle_purge({"action": "purge", "tag": tag}, {}, NOW, out, "cloud")
    assert called == [] and "skipped" in out[-1]
    sh.handle_purge({"action": "purge", "days": 30}, {}, NOW, out, "cloud")                    # no tag: as it always was
    assert called == [{"publish_destination_id": "cloud", "include_favorites": False, "days": 30}]


# ---------------------------------------------------------------- a day, and a screen's Next (owner, 1 Dec)

DAY = {"tags": ["approved"], "when_generated": "2026-12-03T06:01:00"}
YDAY = {"tags": ["approved"], "when_generated": "2026-12-02T06:01:00"}


def test_a_day_scopes_to_the_pictures_made_that_day_listed_or_not(bucket):
    folder = bucket("cloud", {"d1.jpg": DAY, "y1.jpg": YDAY, "reject.jpg": {"tags": [], "when_generated": "2026-12-03T06:01:00"}})
    (folder / "bucket.json").write_text(json.dumps({"sequence": [], "favorites": []}))      # on no list at all
    assert bs.pool("cloud", day="today", now=NOW)["files"] == ["d1.jpg", "reject.jpg"]
    assert bs.pool("cloud", tag="approved", day="today", now=NOW)["files"] == ["d1.jpg"]
    assert bs.pool("cloud", tag="approved", day="yesterday", now=NOW)["files"] == ["y1.jpg"]
    assert bs.pool("cloud", tag="approved", day="2026-12-02", now=NOW)["files"] == ["y1.jpg"]


def test_latest_is_the_newest_day_that_has_any(bucket):
    bucket("cloud", {"y1.jpg": YDAY, "y2.jpg": YDAY})
    # before the day's set is made (06:00), the screen's day is still yesterday's
    assert bs.pool("cloud", tag="approved", day="latest", now=NOW)["files"] == ["y1.jpg", "y2.jpg"]


def test_next_walks_a_day_made_across_two_buckets_in_made_order_with_transitions_asked_for(bucket, monkeypatch):
    bucket("north", {"20261203-0301-a.jpg": DAY, "20261203-0303-c.jpg": DAY, "20261202-0301-y.jpg": YDAY})
    bucket("south", {"20261203-0302-b.jpg": DAY, "20261203-0304-d.jpg": DAY})
    asked = []
    real = publisher.publish_to_destination
    monkeypatch.setattr(publisher, "publish_to_destination",
                        lambda source, publish_destination_id, **kw: (asked.append(kw.get("transition")),
                                                                      real(source, publish_destination_id, **kw))[1])
    for _ in range(5):
        publisher.display_from_bucket("north", "Next", bucket=["north", "south"], tag="approved", day="latest",
                                      transition=True)
    assert bucket.shown == ["20261203-0301-a.jpg", "20261203-0302-b.jpg", "20261203-0303-c.jpg",
                            "20261203-0304-d.jpg", "20261203-0301-a.jpg"]
    assert asked == [True] * 5
    publisher.display_from_bucket("north", "Previous", bucket="north,south", tag="approved", day="latest")
    assert bucket.shown[-1] == "20261203-0304-d.jpg"


def test_the_apps_replay_walks_exactly_what_the_screens_next_shows(bucket):
    """The in-app replay (routes/transitions.replay_walk) runs the scheduler's own chooser in a sandbox: from the
    picture showing, round the day and back, the same pictures as pressing Next on the screen (owner, 1 Dec)."""
    from routes.transitions import replay_walk
    bucket("north", {"20261203-0301-a.jpg": DAY, "20261203-0303-c.jpg": DAY, "x.jpg": {"tags": []}})
    bucket("south", {"20261203-0302-b.jpg": DAY})
    display = {"action": "display", "show": "Next", "bucket": ["north", "south"], "tag": "approved", "day": "latest"}
    walk = replay_walk("north", display, current="20261203-0302-b.jpg")
    assert [n for _, n in walk] == ["20261203-0302-b.jpg", "20261203-0303-c.jpg", "20261203-0301-a.jpg",
                                    "20261203-0302-b.jpg"]
    assert [b for b, _ in walk] == ["south", "north", "north", "south"]
    bucket.shown.append("20261203-0302-b.jpg")              # the screen shows b; Next on it, three times
    for _ in range(3):
        publisher.display_from_bucket("north", "Next", bucket=display["bucket"], tag="approved", day="latest")
    assert bucket.shown[1:] == [n for _, n in walk[1:]]
    # a picture that isn't in the day: once round from the first
    assert [n for _, n in replay_walk("north", display, current="x.jpg")] == [
        "20261203-0301-a.jpg", "20261203-0302-b.jpg", "20261203-0303-c.jpg", "20261203-0301-a.jpg"]


def test_the_tag_instruction_tags_the_picture_and_empty_tags_nothing(bucket):
    folder = bucket("north", {"a.jpg": {"tags": []}})
    out = []
    sh.handle_tag({"action": "tag", "files": str(folder / "a.jpg"), "tags": ["approved"]}, {"vars": {}}, NOW, out, "north")
    assert "approved" in json.loads((folder / "a.jpg.json").read_text())["tags"]
    sh.handle_tag({"action": "tag", "files": "", "tags": ["approved"]}, {"vars": {}}, NOW, out, "north")
    assert out[-1].endswith("Tag: nothing to tag")


def test_an_age_purge_also_clears_old_pictures_that_are_on_no_list(bucket, monkeypatch, tmp_path):
    """the-beast kept 3 of every 4 candidates in its folder but never listed them, so 30-day purges never reached
    them (~6,000 by 1 Dec). Favourites and what the screen shows stay; new ones wait their 30 days."""
    import routes.bucketer as bk
    import routes.utils as ru
    monkeypatch.setattr(bk, "bucket_path", lambda b: tmp_path / b)
    monkeypatch.setattr(bk, "load_meta", lambda b: json.loads((tmp_path / b / "bucket.json").read_text()))
    monkeypatch.setattr(bk, "save_meta", lambda b, m: (tmp_path / b / "bucket.json").write_text(json.dumps(m)))
    monkeypatch.setattr(ru, "_load_json_once", lambda *a, **k: [{"id": "beast", "has_bucket": True}])
    folder = bucket("beast", {"listed-old.jpg": {}, "fav-old.jpg": {}, "new.jpg": {}}, favourites=["fav-old.jpg"])
    for n in ("orphan-old.jpg", "orphan-new.jpg", "showing-old.jpg"):
        (folder / n).write_bytes(b"picture")
    meta = json.loads((folder / "bucket.json").read_text())
    meta["published_meta"] = {"filename": "showing-old.jpg"}
    (folder / "bucket.json").write_text(json.dumps(meta))
    old = NOW.timestamp() - 40 * 86400
    for n in ("listed-old.jpg", "fav-old.jpg", "orphan-old.jpg", "showing-old.jpg"):
        os.utime(folder / n, (old, old))
    bk.purge_bucket("beast", days=30)
    assert sorted(p.name for p in folder.glob("*.jpg")) == ["fav-old.jpg", "new.jpg", "orphan-new.jpg", "showing-old.jpg"]


def test_reindex_keeps_a_list_of_entries_and_adds_only_what_is_missing(bucket, monkeypatch, tmp_path):
    """Re-index compared names with {"file": ...} entries: every file was appended and every entry dropped, so the
    bucket's list became its whole folder (the-beast, 1 Dec)."""
    import routes.bucketer as bk
    import routes.utils as ru
    monkeypatch.setattr(bk, "bucket_path", lambda b: tmp_path / b)
    monkeypatch.setattr(bk, "load_meta", lambda b: json.loads((tmp_path / b / "bucket.json").read_text()))
    saved = {}
    monkeypatch.setattr(bk, "save_meta", lambda b, m: saved.update(m))
    monkeypatch.setattr(ru, "_load_json_once", lambda *a, **k: [{"id": "beast", "has_bucket": True}])
    monkeypatch.setattr(bk, "extract_metadata", lambda *a, **k: False)
    monkeypatch.setattr("routes.publisher.generate_thumbnail", lambda *a, **k: None)
    folder = bucket("beast", {"b.jpg": {}, "a.jpg": {}})
    (folder / "new.jpg").write_bytes(b"picture")
    bk.reindex_bucket("beast")
    assert saved["sequence"] == [{"file": "b.jpg"}, {"file": "a.jpg"}, "new.jpg"]


def test_a_display_whose_tag_comes_out_empty_shows_nothing(bucket):
    bucket("cloud", {"fav.jpg": {"tags": []}}, favourites=["fav.jpg"])
    out = []
    sh.handle_display({"action": "display", "show": "Next", "tag": "", "bucket": "cloud"}, {"vars": {}}, NOW, out, "the-beast")
    assert bucket.shown == [] and out[-1].endswith("Display skipped: its tag is empty")


def test_generate_unless_tagged_draws_only_once(bucket, monkeypatch, tmp_path):
    import routes.bucketer as bk
    monkeypatch.setattr(bk, "bucket_path", lambda b: tmp_path / b)
    bucket("beast", {"card.jpg": {"tags": ["work-card", "post-1"]}})
    called = []
    monkeypatch.setattr(sh, "get_generation_service", lambda: (lambda **k: called.append(k) or []))
    out = []
    sh.handle_generate({"action": "generate", "input": {"prompt": "x"}, "unless_tagged": "post-1"}, {"vars": {}}, NOW, out, "beast")
    assert not called and out[-1].endswith("Not drawn: a picture tagged post-1 is already here")
    sh.handle_generate({"action": "generate", "input": {"prompt": "x"}, "unless_tagged": "post-2"}, {"vars": {}}, NOW, out, "beast")
    assert called


def test_import_puts_the_photo_in_as_it_is_with_its_line_lettered(bucket, monkeypatch, tmp_path):
    """A post's own photo is shown as itself (owner, 1 Dec: "not randomly add people into images"): the whole photo on
    a 4K 16:9 picture over a blurred, dimmed copy of itself, the headline lettered across its foot, tagged; nothing
    generated."""
    import io
    from PIL import Image
    import routes.bucketer as bk
    from routes.api_v1 import inputs
    monkeypatch.setattr(bk, "bucket_path", lambda b: tmp_path / b)
    bucket("beast", {})
    buf = io.BytesIO()
    Image.new("RGB", (1200, 800), "navy").save(buf, "JPEG")
    monkeypatch.setattr(inputs, "fetch", lambda url: buf.getvalue())
    saved = {}

    def publish(source, publish_destination_id, metadata=None, **kw):
        im = Image.open(source)
        saved.update(size=im.size, meta=metadata, foot=im.getpixel((im.width // 2, im.height - 5)),
                     middle=im.getpixel((im.width // 2, 200)), edge=im.getpixel((20, 200)))
        dst = tmp_path / publish_destination_id / "photo.jpg"
        im.save(dst)
        (tmp_path / publish_destination_id / "photo.jpg.json").write_text(json.dumps(metadata))
        return {"success": True, "meta": {"filename": "photo.jpg"}}
    monkeypatch.setattr(sh, "publish_to_destination", publish)
    monkeypatch.setattr(sh, "generate_image", lambda *a, **k: pytest.fail("nothing is generated"), raising=False)
    out = []
    sh.handle_import({"action": "import", "url": "https://example.com/p.jpg", "letter": "Hello from Dallas",
                      "tags": ["work-card", "post-1"], "metadata": {"show_until": "2026-12-03"}}, {"vars": {}}, NOW, out, "beast")
    assert saved["size"] == (3840, 2160)                      # the screen's shape (owner, 2 Dec: portrait photos were strips)
    assert saved["middle"][2] > 100 and saved["edge"][2] < saved["middle"][2] * 0.7   # the photo whole, a dimmed copy behind
    assert saved["meta"]["show_until"] == "2026-12-03" and saved["meta"]["prompt"] == "Hello from Dallas"
    assert sum(saved["foot"]) < sum((0, 0, 128))            # the dark band with the lettering
    assert "post-1" in json.loads((tmp_path / "beast" / "photo.jpg.json").read_text())["tags"]
    out.clear()
    sh.handle_import({"action": "import", "url": "https://example.com/p.jpg", "unless_tagged": "post-1"}, {"vars": {}}, NOW, out, "beast")
    assert out[-1].endswith("Not imported: a picture tagged post-1 is already here")


def test_a_checked_generate_redraws_until_the_lettering_passes_then_falls_back_to_plain_type(bucket, monkeypatch, tmp_path):
    """notion-bot 060 (owner, 2 Dec: a misspelt card): each picture is read against the brief; a fail is redrawn; only
    the one that passes is tagged; when none passes, a picture with no words gets the line lettered on in plain type."""
    from PIL import Image
    folder = bucket("beast", {})
    n = {"drawn": 0}

    def fake_generate(ins, context, now, output, dest):
        if not ins.get("_checking"):
            return real(ins, context, now, output, dest)
        n["drawn"] += 1
        p = folder / f"try{n['drawn']}.jpg"
        Image.new("RGB", (400, 300), "white").save(p)
        (folder / (p.name + ".json")).write_text("{}")
        context["vars"][ins["output_var"]] = str(p)
    real = sh.handle_generate
    monkeypatch.setattr(sh, "handle_generate", fake_generate)
    verdicts = iter([(False, "Tem bowling", "misspelt"), (True, "Team bowling tonight", "fine")])
    monkeypatch.setattr(sh, "_check_picture", lambda path, brief: next(verdicts))
    out, ctx = [], {"vars": {}}
    real({"action": "generate", "input": {"prompt": "x"}, "tags": ["post-1"], "metadata": {"kind": "notice"},
          "check": {"brief": "the words are exactly 'Team bowling tonight'", "tries": 3, "letter": "Team bowling tonight"}},
         ctx, NOW, out, "beast")
    assert n["drawn"] == 2
    first, second = (json.loads((folder / f"try{k}.jpg.json").read_text()) for k in (1, 2))
    assert "post-1" not in (first.get("tags") or []) and "post-1" in second["tags"]
    assert second["checked"] == "ok" and second["retried"] == 1 and second["kind"] == "notice"
    # none passes: plain picture + lettering
    n["drawn"] = 0
    for f in folder.glob("try*"):
        f.unlink()
    monkeypatch.setattr(sh, "_check_picture", lambda path, brief: (False, "?", "misspelt"))
    real({"action": "generate", "input": {"prompt": "x"}, "tags": ["post-2"],
          "check": {"brief": "b", "tries": 2, "letter": "Team bowling tonight"}}, {"vars": {}}, NOW, out, "beast")
    last = json.loads((folder / "try3.jpg.json").read_text())
    assert n["drawn"] == 3 and last["fallback"] == "overlay" and "post-2" in last["tags"]
    assert Image.open(folder / "try3.jpg").getpixel((200, 295)) != (255, 255, 255)   # the lettering band



@pytest.mark.parametrize("codec,letter", [("libx264", ""), ("mpeg4", ""), ("libx264", "Bowling night")])
def test_import_puts_a_posted_video_in_as_it_is(bucket, monkeypatch, tmp_path, codec, letter):
    """A video posted in #feed-the-beast (owner, 2 Dec: "show it without cropping ... just publish them"; "shouldn't
    there be some sort of caption"): made here, never sent out; not cropped or scaled; with a line, framed on black to
    16:9 at its own size and lettered across the frame's foot; without, H.264 copied and anything else made H.264.
    Tagged to play at real speed and rest twice its length."""
    import subprocess
    import routes.bucketer as bk
    from routes.api_v1 import inputs
    from routes.clip_ease import clip_tag
    monkeypatch.setattr(bk, "bucket_path", lambda b: tmp_path / b)
    bucket("beast", {})
    posted = tmp_path / "posted.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=360x640:rate=25:duration=6",
                    "-c:v", codec, "-pix_fmt", "yuv420p", str(posted)], check=True)
    monkeypatch.setattr(inputs, "fetch", lambda url, max_bytes=0: posted.read_bytes())
    saved = {}

    def publish(source, publish_destination_id, metadata=None, **kw):
        dst = tmp_path / publish_destination_id / "clip.mp4"
        dst.write_bytes(Path(source).read_bytes())
        (tmp_path / publish_destination_id / "clip.mp4.json").write_text(json.dumps(metadata))
        saved.update(meta=metadata, probe=sh._probe_video(dst), tag=clip_tag(dst))
        return {"success": True, "meta": {"filename": "clip.mp4"}}
    monkeypatch.setattr(sh, "publish_to_destination", publish)
    out = []
    sh.handle_import({"action": "import", "url": "https://blob.example/slack/abc.mp4", "letter": letter,
                      "tags": ["work-card", "post-1"], "metadata": {"show_until": "2026-12-03"}}, {"vars": {}}, NOW, out,
                     "beast")
    codec_name, pix, w, h, secs = saved["probe"]
    assert (codec_name, pix) == ("h264", "yuv420p") and 5.9 < secs < 6.2, saved["probe"]
    assert (w, h) == ((1138, 640) if letter else (360, 640))       # framed to 16:9 at its own height, or as it was
    assert saved["tag"]["eased"] and saved["tag"]["pace"] == "natural" and saved["tag"]["returns"] is False
    assert saved["tag"]["rest_s"] == [12.0, 12.0] == saved["meta"]["clip"]["rest_s"]      # twice its 6 s
    assert saved["meta"]["show_until"] == "2026-12-03" and saved["meta"]["type"] == "video"
    assert "post-1" in json.loads((tmp_path / "beast" / "clip.mp4.json").read_text())["tags"]
    assert "Imported the video from blob.example" in out[-1]


def test_next_steps_through_the_days_set_and_the_cards_being_shown(bucket):
    """the-beast's next / previous (owner, 3 Dec: "surely next/previous should step through approved cards, not just
    day's generated photos"): the day's set and every card in its window, in made order; a draft or a replaced
    version (window ended) and yesterday's set are not in it."""
    card = {"tags": ["work-card"], "show_from": "2026-12-01T00:00:00", "show_until": "2099-01-01T00:00:00"}
    ended = {"tags": ["work-card"], "show_from": "2026-12-01T00:00:00", "show_until": "2026-12-01T00:00:01"}
    bucket("beast", {"20261202-0601-y.jpg": YDAY, "20261202-2351-jin.mp4": card, "20261203-0001-draft.jpg": ended,
                     "20261203-0601-a.jpg": DAY, "20261203-0602-b.jpg": DAY, "20261203-0900-cake.jpg": card})
    for _ in range(5):
        publisher.display_from_bucket("beast", "Next", tag="approved", day="latest", also_tag="work-card")
    assert bucket.shown == ["20261202-2351-jin.mp4", "20261203-0601-a.jpg", "20261203-0602-b.jpg",
                            "20261203-0900-cake.jpg", "20261202-2351-jin.mp4"]
    publisher.display_from_bucket("beast", "Previous", tag="approved", day="latest", also_tag="work-card")
    assert bucket.shown[-1] == "20261203-0900-cake.jpg"


def test_next_steps_on_from_a_still_whose_clip_is_playing(bucket):
    """A day-set still's clip goes up after it; next then went back to the first card (owner, 3 Dec: "I keep seeing
    the november results"). It steps on from the clip's still."""
    card = {"tags": ["work-card"], "show_from": "2026-12-01T00:00:00", "show_until": "2099-01-01T00:00:00"}
    bucket("beast", {"20261201-nov.jpg": card, "20261203-0601-a.jpg": DAY, "20261203-0602-b.jpg": DAY,
                     "20261203-0610-a-clip.mp4": {"still": "20261203-0601-a.jpg"}})
    publisher.display_from_bucket("beast", "Next", tag="approved", day="latest", also_tag="work-card")
    publisher.display_from_bucket("beast", "Next", tag="approved", day="latest", also_tag="work-card")
    assert bucket.shown[-1] == "20261203-0601-a.jpg"
    bucket.shown.append("20261203-0610-a-clip.mp4")          # its clip came in
    publisher.display_from_bucket("beast", "Next", tag="approved", day="latest", also_tag="work-card")
    assert bucket.shown[-1] == "20261203-0602-b.jpg"


@pytest.fixture
def shares(monkeypatch, tmp_path):
    monkeypatch.setattr(bs, "_state_file", lambda name: tmp_path / "state" / name)


def test_fair_shares_the_cards_by_votes_and_a_newcomer_starts_level(bucket, shares):
    """Fair (owner, 3 Dec: some cards never showed under Random; votes give more airtime): each in turn, by weight
    (1 + sqrt(votes)); a card that joins later doesn't take every slot until it has caught up."""
    card = lambda i: {"tags": ["work-card", i], "show_from": "2026-12-01T00:00:00", "show_until": "2099-01-01"}
    folder = bucket("beast", {"20261201-nov.jpg": card("nov"), "20261202-bowl.jpg": card("bowl"),
                              "20261202-cactus.jpg": card("cactus")})
    for _ in range(6):
        publisher.display_from_bucket("beast", "Fair", tag="work-card")
    assert sorted(bucket.shown) == sorted(["20261201-nov.jpg", "20261202-bowl.jpg", "20261202-cactus.jpg"] * 2)
    assert bucket.shown[:3] == ["20261201-nov.jpg", "20261202-bowl.jpg", "20261202-cactus.jpg"]

    (folder / "20261203-jin.mp4").write_bytes(b"video")       # a new card, after the others have had 2 each
    (folder / "20261203-jin.mp4.json").write_text(json.dumps(card("jin")))
    bs.set_votes("jin", 9)                                     # 9 thumbs: weight 4
    del bucket.shown[:]
    for _ in range(14):
        publisher.display_from_bucket("beast", "Fair", tag="work-card")
    counts = {f: bucket.shown.count(f) for f in set(bucket.shown)}
    assert counts == {"20261203-jin.mp4": 8, "20261201-nov.jpg": 2, "20261202-bowl.jpg": 2,
                      "20261202-cactus.jpg": 2}
    assert bucket.shown[0] == "20261203-jin.mp4"
    # it's spread through, not all at once
    assert "20261203-jin.mp4" in bucket.shown[-4:] and "20261203-jin.mp4" in bucket.shown[:4]

    # choosing (the replay's sandbox walk) changes nothing
    pick = publisher.choose_from_bucket("beast", "Fair", tag="work-card")["filename"]
    assert publisher.choose_from_bucket("beast", "Fair", tag="work-card")["filename"] == pick


def test_next_with_cards_keeps_the_clocks_rhythm(bucket, shares):
    """the-beast (owner, 3 Dec: "if I hit 'next' repeatedly it should simulate what will happen ... why do I never see
    any of the cards"): the clock puts a card after every 3 of the day's set, the cards shared fairly; Next does the
    same, and a still's clip doesn't lose its place. Previous goes back from a card to the one before it."""
    card = lambda i: {"tags": ["work-card", i], "show_from": "2026-12-01T00:00:00", "show_until": "2099-01-01"}
    folder = bucket("beast", {"20261201-nov.jpg": card("nov"), "20261202-jin.mp4": card("jin"),
                              **{f"20261203-06{i}-s.jpg": DAY for i in range(7)}})
    (folder / "20261203-0610-clip.mp4").write_bytes(b"video")
    (folder / "20261203-0610-clip.mp4.json").write_text(json.dumps({"still": "20261203-061-s.jpg"}))
    kw = dict(tag="approved", day="latest", also_tag="work-card", also_every=3)
    bucket.shown.append("20261203-060-s.jpg")                 # the clock put the first of the set up
    for n in range(5):
        publisher.display_from_bucket("beast", "Next", **kw)
        if n == 1:
            bucket.shown.append("20261203-0610-clip.mp4")      # its clip came in
    publisher.display_from_bucket("beast", "Next", **kw)
    publisher.display_from_bucket("beast", "Next", **kw)
    publisher.display_from_bucket("beast", "Next", **kw)
    walked = [f for f in bucket.shown if f != "20261203-0610-clip.mp4"]
    assert walked == ["20261203-060-s.jpg", "20261201-nov.jpg", "20261203-061-s.jpg", "20261203-062-s.jpg",
                      "20261203-063-s.jpg", "20261202-jin.mp4", "20261203-064-s.jpg", "20261203-065-s.jpg",
                      "20261203-066-s.jpg"]
    publisher.display_from_bucket("beast", "Next", **kw)
    assert bucket.shown[-1] == "20261201-nov.jpg"
    publisher.display_from_bucket("beast", "Previous", **kw)
    assert bucket.shown[-1] == "20261203-066-s.jpg"

    # the app's replay walks the same, in a sandbox: one lap of the set with its cards, nothing kept
    from routes import transitions
    bs._write("walk.json", {})                                # the clock moved it: the walk starts afresh there
    before = (bs._read("shares.json"), bs._read("walk.json"))
    lap = [f for _, f in transitions.replay_walk("beast", kw, "20261203-064-s.jpg")]
    assert lap == ["20261202-jin.mp4", "20261203-065-s.jpg", "20261203-066-s.jpg", "20261203-060-s.jpg",
                   "20261201-nov.jpg", "20261203-061-s.jpg", "20261203-062-s.jpg", "20261203-063-s.jpg",
                   "20261202-jin.mp4", "20261203-064-s.jpg", "20261203-065-s.jpg"]
    assert (bs._read("shares.json"), bs._read("walk.json")) == before
