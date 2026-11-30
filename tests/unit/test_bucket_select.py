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
    assert bs.pool("cloud", tag="card", now=NOW) == {"files": ["today.jpg", "always.jpg"], "candidates": 5}
    assert bs.pool("cloud", now=NOW) == {"files": ["always.jpg", "today.jpg"], "candidates": 3}
    assert bs.pool("cloud", tag="card", now=datetime(2026, 12, 4, 9, 0))["files"] == ["later.jpg", "always.jpg"]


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
