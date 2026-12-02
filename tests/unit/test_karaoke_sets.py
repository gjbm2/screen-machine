"""The karaoke song sets (config/karaoke/sets/), the songs' own tags (routes/karaoke/store.py) and the importer
(tools/karaoke/import_set.py) against a pretend app. No network, no GPU."""
import importlib.util
import json
from pathlib import Path

import smconfig
from routes.karaoke.store import Store, public_song, song_key, song_tags

_spec = importlib.util.spec_from_file_location("karaoke_import_set", smconfig.REPO_ROOT / "tools" / "karaoke" / "import_set.py")
imp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(imp)

SETS = smconfig.shared("karaoke", "sets")


# ---------------------------------------------------------------- the set files
def _set(name: str) -> dict:
    return json.loads((SETS / f"{name}.json").read_text())


def test_the_sets_are_large_whole_and_without_repeats():
    for name, least in (("popular", 120), ("kids", 110)):
        d = _set(name)
        assert d["name"] and d["tag"] and len(d["songs"]) >= least
        keys = [song_key(s["artist"], s["title"]) for s in d["songs"]]
        assert len(keys) == len(set(keys)), [k for k in keys if keys.count(k) > 1]
        for s in d["songs"]:
            assert s["artist"].strip() and s["title"].strip()
            assert s["seen_in"] and all(u in d["sources"] for u in s["seen_in"]), s
    assert _set("popular")["tag"] != _set("kids")["tag"]


def test_a_song_is_in_both_sets_only_on_purpose():
    pop = {song_key(s["artist"], s["title"]) for s in _set("popular")["songs"]}
    both = [s for s in _set("kids")["songs"] if song_key(s["artist"], s["title"]) in pop]
    assert len(both) <= 10                               # the few that are both: each seen in a children's list too
    wanted = imp.plan(imp.load_sets([]))
    assert len(wanted) == len(pop) + len(_set("kids")["songs"]) - len(both)
    two = [w for w in wanted if len(w["tags"]) == 2]
    assert len(two) == len(both) and all(set(w["tags"]) == {_set("popular")["tag"], _set("kids")["tag"]} for w in two)
    assert {wanted[0]["sets"][0], wanted[1]["sets"][0]} == {"popular", "kids"}     # the sets take turns


# ---------------------------------------------------------------- a song's own tags
def test_own_tags_show_first_and_stay_through_facts_retry_and_merge(tmp_path):
    st = Store(tmp_path / "state.json")
    s = st.add_song({"kind": "lrclib", "artist": "ABBA", "title": "Dancing Queen", "genre": "Pop", "year": 1976})
    st.tag_song(s["id"], add=["Karaoke favourites", "  kids  ", "KIDS", 7, ""])
    assert public_song(st.s["songs"][s["id"]])["tags"] == ["Karaoke favourites", "kids", "Pop", "1970s"]
    assert public_song(st.s["songs"][s["id"]])["own_tags"] == ["Karaoke favourites", "kids"]
    # new facts (the facts thread: only what is missing), a duet verdict, and a retry from nothing (Worker._clear)
    st.update_song(s["id"], facts_at=1.0, rank=5, duet={"found": True})
    st.update_song(s["id"], status="queued", detail="", error=None, source_url=None, video_id=None, lyrics=None,
                   audio_s=None, offset_ms=0, ready_at=None, refine=None, duet=None)
    assert song_tags(st.s["songs"][s["id"]]) == ["Karaoke favourites", "kids", "Pop", "1970s"]
    assert Store(tmp_path / "state.json").s["songs"][s["id"]]["own_tags"] == ["Karaoke favourites", "kids"]   # saved
    st.tag_song(s["id"], remove=["KIDS"], add="Party")
    assert st.s["songs"][s["id"]]["own_tags"] == ["Karaoke favourites", "Party"]
    # a request that turns out to be a song the library has: its tags go to the one kept
    other = st.add_song({"kind": "text", "q": "dancing queen abba"})
    st.tag_song(other["id"], add=["Kids"])
    st.merge_into(other["id"], s["id"])
    assert other["id"] not in st.s["songs"]
    assert st.s["songs"][s["id"]]["own_tags"] == ["Karaoke favourites", "Party", "Kids"]
    assert st.tag_song("nope", add=["x"]) is None
    assert song_tags({"own_tags": ["Pop"], "genre": "Pop"}) == ["Pop"]            # never twice


def test_the_api_tags_a_request_and_a_song(tmp_path, monkeypatch):
    from flask import Flask
    from routes.karaoke import api as A
    st = Store(tmp_path / "state.json")
    monkeypatch.setattr(A, "_store", st)
    monkeypatch.setattr(A.smconfig, "enabled", lambda cap: True)
    app = Flask(__name__)
    app.register_blueprint(A.karaoke_api, url_prefix="/api")
    c = app.test_client()
    r = c.post("/api/karaoke/requests", json={"artist": "ABBA", "title": "Dancing Queen", "duration": 232, "tags": ["Kids"]})
    sid = r.get_json()["song_id"]
    assert st.s["songs"][sid]["own_tags"] == ["Kids"] and st.s["queue"] == []     # Library only: never queued
    r = c.post("/api/karaoke/requests", json={"artist": "Abba", "title": "Dancing Queen", "tags": ["Karaoke favourites"]})
    assert r.get_json() == {"song_id": sid, "existing": True}                      # the song it has: tagged too
    assert st.s["songs"][sid]["own_tags"] == ["Kids", "Karaoke favourites"]
    r = c.post(f"/api/karaoke/songs/{sid}/tags", json={"remove": ["kids"], "add": ["Party"]})
    assert r.get_json()["song"]["tags"] == ["Karaoke favourites", "Party"]
    assert c.post("/api/karaoke/songs/k0000000000/tags", json={"add": []}).status_code == 404   # the importer's probe
    assert c.post(f"/api/karaoke/songs/{sid}/tags", json={}).status_code == 400


# ---------------------------------------------------------------- the worker's order
def test_a_song_queued_to_sing_is_prepared_before_library_only_songs(tmp_path):
    """The import's songs are Library only: a song a singer asks for meanwhile goes first, however late it came, and
    the careful pass waits for both."""
    st = Store(tmp_path / "state.json")
    a = st.add_song({"kind": "lrclib", "artist": "A", "title": "One"})            # the import's, waiting
    b = st.add_song({"kind": "lrclib", "artist": "B", "title": "Two"})
    assert st.next_job()["id"] == a["id"]                                          # oldest first among themselves
    sung = st.add_song({"kind": "lrclib", "artist": "C", "title": "Asked for"})
    st.queue_add(sung["id"])
    later = st.add_song({"kind": "lrclib", "artist": "D", "title": "Asked for next"})
    st.queue_add(later["id"])
    assert st.next_job()["id"] == sung["id"]
    st.update_song(sung["id"], status="ready")
    assert st.next_job()["id"] == later["id"]                                      # then the queue's next
    st.update_song(later["id"], status="ready", refine={"state": "waiting", "asked_at": 1.0})
    assert st.next_job()["id"] == a["id"] and st.next_refine()["id"] == later["id"]
    st.update_song(a["id"], status="ready")
    assert st.next_job()["id"] == b["id"]


# ---------------------------------------------------------------- the importer, against a pretend app
def test_pick_takes_the_songs_own_recording():
    rows = [{"artist": "Glee Cast", "title": "Don't Stop Believin'"},
            {"artist": "Journey", "title": "Don't Stop Believin' (2022 Remaster)"},
            {"artist": "Journey", "title": "Any Way You Want It"}]
    assert imp.pick(rows, "Journey", "Don't Stop Believin'") is rows[1]
    assert imp.pick([{"artist": "Lady Gaga", "title": "Shallow"}], "Lady Gaga & Bradley Cooper", "Shallow")
    assert imp.pick([{"artist": "Lou Bega", "title": "Mambo No. 5"}], "Lou Bega", "Mambo No. 5 (A Little Bit Of...)")
    assert imp.pick(rows, "Journey", "Faithfully") is None
    assert imp.pick([{"artist": "The Cast", "title": "Shallow"}], "Encanto Cast", "Shallow") is None   # "cast" alone
    # another take of it is not the song; the set's length picks the recording (the first row is a film's short cut)
    takes = [{"artist": "Beyoncé", "title": "Love On Top (Homecoming Live)", "duration": 227},
             {"artist": "Beyoncé", "title": "Love On Top", "duration": 268}]
    assert imp.pick(takes, "Beyoncé", "Love On Top") is takes[1]
    cuts = [{"artist": "Bee Gees", "title": "Stayin' Alive", "duration": 93},
            {"artist": "Bee Gees", "title": "Stayin' Alive (2007 Remaster)", "duration": 284}]
    assert imp.pick(cuts, "Bee Gees", "Stayin' Alive") is cuts[0]
    assert imp.pick(cuts, "Bee Gees", "Stayin' Alive", 285) == {**cuts[1], "duration": 285}   # the set's length is asked for
    assert imp.pick(cuts[:1], "Bee Gees", "Stayin' Alive", 285) == {**cuts[0], "duration": 285}
    assert imp.plan([{"id": "s", "tag": "T", "songs": [{"artist": "Bee Gees", "title": "Stayin' Alive", "duration": 285}]}])[0]["duration"] == 285


class PretendApp:
    """The app's karaoke API as the importer uses it: a library, a worker that prepares one song a tick (a song
    queued to sing first is not modelled here: store.next_job's own test), and the careful pass after."""

    def __init__(self, fail=(), decline=()):
        self.songs: dict[str, dict] = {}
        self.calls: list[tuple[str, str, dict | None]] = []
        self.fail, self.decline = set(fail), set(decline)
        self.failed_once: set[str] = set()
        self.n = 0
        self.most_waiting = 0
        self.most_refining = 0

    def call(self, method, path, body=None, timeout=40):
        self.calls.append((method, path, body))
        if path == "/requests":
            key = song_key(body["artist"], body["title"])
            for s in self.songs.values():
                if s["status"] != "failed" and song_key(s["artist"], s["title"]) == key:
                    s["tags"] += [t for t in body.get("tags") or [] if t not in s["tags"]]
                    return 200, {"song_id": s["id"], "existing": True}
            self.n += 1
            sid = f"k{self.n:010d}"
            self.songs[sid] = {"id": sid, "status": "queued", "artist": body["artist"], "title": body["title"],
                               "tags": list(body.get("tags") or []), "refine": None, "lyrics": None, "error": None}
            return 200, {"song_id": sid, "existing": False}
        sid, _, op = path.removeprefix("/songs/").partition("/")
        s = self.songs.get(sid)
        if s is None:
            return 404, {"error": "No such song."}
        if op == "tags":
            s["tags"] += [t for t in body.get("add") or [] if t not in s["tags"]]
        elif op == "retry":
            s.update(status="queued", error=None)
        elif op == "refine":
            s["refine"] = {"state": "waiting"}
            self.most_refining = max(self.most_refining, sum(1 for x in self.songs.values()
                                                             if (x.get("refine") or {}).get("state") == "waiting"))
        return 200, {"ok": True}

    def songs_now(self):
        return {k: json.loads(json.dumps(v)) for k, v in self.songs.items()}

    def knows_tags(self):
        return True

    def search(self, q, limit=12):
        raise AssertionError("the dry run's rows are used: no search")

    def tick(self):
        """The worker: the song it is on finished, else the first waiting song begun; with neither, one careful
        pass."""
        waiting = [s for s in self.songs.values() if s["status"] in ("queued", "separating")]
        self.most_waiting = max(self.most_waiting, len(waiting))
        on = next((s for s in waiting if s["status"] == "separating"), None)
        if on is None and waiting:
            waiting[0]["status"] = "separating"
            return
        if on:
            s = on
            if s["title"] in self.fail and (s["title"] == "Never" or s["id"] not in self.failed_once):
                self.failed_once.add(s["id"])
                s.update(status="failed", error="Nothing on YouTube matched.")
            else:
                s.update(status="ready", ready_at=5000.0, audio_s=200.0, lyrics={"kind": "synced", "lines": 40})
            return
        r = next((s for s in self.songs.values() if (s.get("refine") or {}).get("state") == "waiting"), None)
        if r:
            r["refine"] = ({"state": "no_better", "error": "didn't fit"} if r["title"] in self.decline
                           else {"state": "done", "seconds": 120.0, "agreement": {"share": 0.9}})


def _importer(app, wanted, tmp_path, **kw):
    api = type("ApiOver", (), {"call": app.call, "songs": lambda self: app.songs_now(), "search": app.search,
                               "knows_tags": app.knows_tags})()
    resolved = imp.Kept(tmp_path / "resolved.json")
    for w in wanted:
        resolved.songs[w["key"]] = {"row": {"artist": w["artist"], "title": w["title"], "duration": 200, "genre": "Pop"},
                                    "want": imp.asked_as(w)}
    lines: list[str] = []
    t = [0.0]

    def now():
        t[0] += 1.0
        return t[0]
    return imp.Importer(api, wanted, imp.Kept(tmp_path / "state.json"), resolved, log=lines.append, now=now,
                        pause=lambda s: None, **kw), lines


def _wanted(*titles):
    sets = [{"id": "popular", "tag": "Karaoke favourites", "songs": [{"artist": "A", "title": t} for t in titles]},
            {"id": "kids", "tag": "Kids", "songs": [{"artist": "A", "title": titles[0]}]}]
    return imp.plan(sets)


def _run(app, im, ticks=200):
    for _ in range(ticks):
        if im.step():
            return True
        app.tick()
    return False


def test_the_import_feeds_a_few_at_a_time_tags_retries_once_and_refines_each_when_ready(tmp_path):
    wanted = _wanted("One", "Two", "Three", "Flaky", "Never", "Six", "Declined")
    app = PretendApp(fail={"Flaky", "Never"}, decline={"Declined"})
    app.songs["khad0000001"] = {"id": "khad0000001", "status": "ready", "artist": "a", "title": "Three", "tags": ["Pop"],
                                "refine": None, "lyrics": {"kind": "synced", "lines": 30}, "error": None}
    im, lines = _importer(app, wanted, tmp_path)
    assert _run(app, im)
    assert app.most_waiting <= 2                                                   # never floods the worker
    by = {s["title"]: s for s in app.songs.values()}
    assert by["One"]["tags"] == ["Karaoke favourites", "Kids"] and by["Two"]["tags"] == ["Karaoke favourites"]
    assert by["Three"]["id"] == "khad0000001" and by["Three"]["tags"] == ["Pop", "Karaoke favourites"]   # had: tagged
    assert not any(p == "/requests" and (b or {}).get("queue") for _, p, b in app.calls)   # Library only
    assert sum(1 for _, p, _b in app.calls if p.endswith("/retry")) == 2           # each failed song once
    assert by["Flaky"]["status"] == "ready" and by["Never"]["status"] == "failed"
    # the careful pass: each song asked for as soon as it is ready (2 Dec: not only once every song was prepared),
    # never more than --refine-waiting (3) open at once, and every ready song with timed lyrics
    first_refine = next(i for i, c in enumerate(app.calls) if c[1].endswith("/refine"))
    assert any(c[1] == "/requests" for c in app.calls[first_refine:])
    assert app.most_refining <= 3
    r = im.report()
    assert (r["songs"], r["ready"], r["had"], len(r["failed"])) == (7, 6, 1, 1)
    assert r["failed"][0]["title"] == "Never" and "YouTube" in r["failed"][0]["error"]
    assert r["careful"]["kept"] == 5 and r["careful"]["declined"] == 1 and r["careful"]["not_done"] == 0
    assert r["prep_s"]["n"] == 5 and all(isinstance(x["prep_s"], float) for x in r["rows"] if x["final"] == "ready" and not x["had"])
    assert sum(1 for ln in lines if " ready " in ln) == 5 and sum(1 for ln in lines if " FAILED " in ln) == 1
    text = imp.report_text(r)
    assert "6 ready (5 prepared now, 1 the library had), 1 failed" in text and "A – Never: Nothing on YouTube" in text

    # started again: nothing is asked for twice
    before = len(app.calls)
    im2, _ = _importer(app, wanted, tmp_path)
    assert im2.step() is True and len(app.calls) == before
    # ...and with --retry-failed the failed song gets one more go, in place
    im3, _ = _importer(app, wanted, tmp_path, retry_failed=True)
    assert _run(app, im3)
    assert [p for _, p, _b in app.calls[before:]] == [f"/songs/{by['Never']['id']}/retry"]
    assert len([s for s in app.songs.values() if s["title"] == "Never"]) == 1


class LaneApp(PretendApp):
    """A worker whose careful pass has a GPU of its own (host.karaoke_careful_gpu): one careful pass a tick beside
    the first pass."""

    def tick(self):
        r = next((s for s in self.songs.values() if (s.get("refine") or {}).get("state") == "waiting"), None)
        super().tick()
        if r and (r.get("refine") or {}).get("state") == "waiting":
            r["refine"] = {"state": "done", "seconds": 120.0, "agreement": {"share": 0.9}}


def test_with_a_careful_lane_the_careful_passes_finish_during_the_import(tmp_path):
    titles = [f"Song {i}" for i in range(12)]
    wanted = _wanted(*titles)
    app = LaneApp()
    im, lines = _importer(app, wanted, tmp_path, refine_waiting=2)
    done_mid_import = 0
    for _ in range(400):
        if im.step():
            break
        if any(s["status"] in ("queued", "separating") for s in app.songs.values()):
            done_mid_import = sum(1 for s in app.songs.values() if (s.get("refine") or {}).get("state") == "done")
        app.tick()
    else:
        raise AssertionError("the import never finished")
    assert done_mid_import >= 8                                    # most were done while songs were still imported
    assert app.most_refining <= 2 and app.most_waiting <= 2
    r = im.report()
    assert r["careful"]["kept"] == 12 and r["careful"]["not_done"] == 0
    assert sum(1 for ln in lines if " careful " in ln) == 12


def test_stopped_part_way_it_carries_on_from_the_library(tmp_path):
    wanted = _wanted("One", "Two", "Three", "Four")
    app = PretendApp()
    im, _ = _importer(app, wanted, tmp_path, refine=False)
    im.step()
    app.tick()
    app.tick()
    im.step()                                            # one ready, two waiting; then it is stopped
    (tmp_path / "state.json").unlink()                   # even without its own file: the library says what is there
    im2, _ = _importer(app, wanted, tmp_path, refine=False)
    assert _run(app, im2)
    assert sorted(s["title"] for s in app.songs.values()) == ["Four", "One", "Three", "Two"]   # each once
    assert all(s["status"] == "ready" for s in app.songs.values())


def test_a_request_merged_into_the_song_it_turned_out_to_be_follows_it(tmp_path):
    """The worker finds a request is a song the library has under another artist line (store.merge_into: the tags go
    with it): the importer takes that song as its own, and asks for nothing again."""
    wanted = imp.plan([{"id": "popular", "tag": "Karaoke favourites",
                        "songs": [{"artist": "Lady Gaga & Bradley Cooper", "title": "Shallow"}]}])
    app = PretendApp()
    im, lines = _importer(app, wanted, tmp_path, refine=False)
    im.step()
    (sid, ours), = app.songs.items()
    del app.songs[sid]                                   # merged into the one the library had
    app.songs["kkeep000001"] = {**ours, "id": "kkeep000001", "artist": "Lady Gaga", "status": "ready",
                                "lyrics": {"kind": "synced", "lines": 30}}
    assert _run(app, im) and im.report()["ready"] == 1 and not im.report()["failed"]
    assert sum(1 for _, p, _b in app.calls if p == "/requests") == 1
    # ...and a song the library has under that other artist line is never asked for in the first place
    im2, _ = _importer(app, wanted, tmp_path / "x", refine=False)
    (tmp_path / "x").mkdir()
    assert im2.step() is True and sum(1 for _, p, _b in app.calls if p == "/requests") == 1


def test_a_song_removed_by_a_person_is_not_asked_for_again(tmp_path):
    wanted = _wanted("One", "Two")
    app = PretendApp()
    im, lines = _importer(app, wanted, tmp_path, refine=False)
    assert _run(app, im)
    gone = next(k for k, s in app.songs.items() if s["title"] == "Two")
    del app.songs[gone]
    im2, lines2 = _importer(app, wanted, tmp_path, refine=False)
    assert im2.step() is True and len(app.songs) == 1
    assert im2.report()["failed"][0]["title"] == "Two"


def test_a_re_tuned_upload_loses_to_the_release():
    from routes.karaoke.sources import score_video
    retuned = {"title": "Mark Ronson ft. Amy Winehouse - Valerie [Vinyl] (432 Hz)", "channel": "VinylStuffing", "duration": 218}
    release = {"title": "Mark Ronson, Amy Winehouse - Valerie (Version Revisited)", "channel": "Top Squad", "duration": 220}
    assert score_video(release, "Mark Ronson", "Valerie", 219) > score_video(retuned, "Mark Ronson", "Valerie", 219)
