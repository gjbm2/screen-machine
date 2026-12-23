"""karaoke.worker's two lanes and karaoke.pace's promise (docs/KARAOKE.md "Preparing a song"): a song's download and
lookups run while another is on the GPU, one GPU job at a time, the GPU takes the song whose turn is soonest, and a
song is paced only while it (and every song waiting behind it) will still be ready before its turn."""
import json
import threading
import time

import pytest

from routes.karaoke import pace
from routes.karaoke import worker as W
from routes.karaoke.store import Store


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def ready(st, title, secs, status="ready"):
    s = st.add_song({"kind": "text", "q": title})
    st.update_song(s["id"], status=status, audio_s=secs, duration=secs)
    return s["id"]


@pytest.fixture()
def quiet(monkeypatch):
    lines = []
    monkeypatch.setattr(W, "info", lambda m, *a, **k: lines.append(m))
    return lines


# ------------------------------------------------------------------ pace: the promise
def test_must_hurry_lays_the_songs_end_to_end():
    # one song, 200 s of paced work left: ready at 203 s, safely before a turn 400 s away; not before one 250 s away
    assert pace.must_hurry([(400.0, 200.0, 0.0)]) is None
    due, need = pace.must_hurry([(250.0, 200.0, 0.0)])
    assert (due, need) == (250.0, pytest.approx(203.0))
    # a Library-only song (no turn) on the GPU never hurries for itself ...
    assert pace.must_hurry([(None, 5000.0, 0.0)]) is None
    # ... but does for a queued song behind it that would then miss its turn
    assert pace.must_hurry([(None, 150.0, 0.0), (350.0, 150.0, pace.FETCH_S)]) == (350.0, pytest.approx(303.0))
    assert pace.must_hurry([(None, 150.0, 0.0), (600.0, 150.0, pace.FETCH_S)]) is None
    # a song not yet downloaded can't reach the GPU before its download is done
    assert pace.must_hurry([(None, 5.0, 0.0), (100.0, 40.0, 60.0)]) == (100.0, pytest.approx(103.0))


def test_progress_counts_what_is_left_at_the_share_it_runs_at(tmp_path):
    clock = Clock()
    est = pace.Estimates(tmp_path / "est.json")
    sep = est.v["separate"]
    pr = pace.Progress(est, 200.0, clock=clock)
    whole = sum(est.seconds(s, 200.0, paced=True) for s in pace.GPU_STAGES)
    assert pr.left() == pytest.approx(whole)
    pr.begin("separate")
    clock.t += sep["fixed"]                               # the model loaded
    for _ in range(30):                                   # 30 s paced
        pr.tick(pace.PREP_SHARE)
        clock.t += 1
    pr.tick(pace.PREP_SHARE)
    work = sep["rate"] * 200.0
    later = sum(est.seconds(s, 200.0, paced=True) for s in ("hear", "words"))
    assert pr.left() == pytest.approx((work - 30 / sep["slow"]) * sep["slow"] + later)
    assert pr.left(paced=False) == pytest.approx(work - 30 / sep["slow"] + sum(est.seconds(s, 200.0, False)
                                                                               for s in ("hear", "words")))


def test_estimates_learn_from_flat_and_paced_runs_and_keep_it(tmp_path):
    est = pace.Estimates(tmp_path / "est.json")
    r0, s0 = est.v["hear"]["rate"], est.v["hear"]["slow"]
    est.learn("hear", 200.0, est.v["hear"]["fixed"] + 10.0, 1.0)          # flat out: 10 s of work for 200 s of song
    assert est.v["hear"]["rate"] == pytest.approx(0.5 * r0 + 0.5 * 0.05, abs=1e-4)
    r1 = est.v["hear"]["rate"]
    est.learn("hear", 200.0, est.v["hear"]["fixed"] + 2 * r1 * 200.0, pace.PREP_SHARE)   # paced: twice as long
    assert est.v["hear"]["slow"] == pytest.approx(0.5 * s0 + 0.5 * 2.0, abs=1e-3)
    before = dict(est.v["hear"])
    est.learn("hear", 200.0, 99.0, 0.7)                   # sped up midway: teaches nothing
    assert est.v["hear"] == before
    again = pace.Estimates(tmp_path / "est.json")         # kept for the next start
    assert again.v["hear"]["rate"] == est.v["hear"]["rate"] and again.v["hear"]["slow"] == est.v["hear"]["slow"]


# ------------------------------------------------------------------ the worker's share
def test_share_keeps_the_owners_policy_and_its_promise(tmp_path, monkeypatch, quiet):
    st = Store(tmp_path / "state.json")
    playing = ready(st, "on", 400.0)
    song = ready(st, "next", 240.0, status="queued")
    st.queue_add(playing)
    st.queue_add(song)
    w = W.Worker(st)
    monkeypatch.setattr(pace, "screens_live", lambda: False)
    st.s["player"].update(state="stopped")
    assert w.prep_share(song) == 1.0                                       # nothing live: flat out
    monkeypatch.setattr(pace, "screens_live", lambda: True)
    st.s["player"].update(state="playing", pos_s=0.0, at=time.time())
    assert w.prep_share(song) == pace.PREP_SHARE                           # 400 s away; paced it needs less
    _due, left, after = w.chain(song)[0]
    need = after + left + pace.FINISH_S
    assert pace.SAFETY * need + pace.SLACK_S < 400
    st.s["player"]["pos_s"] = 400.0 - need                                 # its turn now comes as it'd be ready
    assert w.prep_share(song) == 1.0
    assert any("prepared flat out" in m for m in quiet)
    st.s["player"]["pos_s"] = 0.0                                          # and it stays flat out until ready
    assert w.prep_share(song) == 1.0
    w._leave(song)                                                         # (a new run starts afresh)
    assert w.prep_share(song) == pace.PREP_SHARE


def test_a_library_song_on_the_gpu_hurries_to_clear_the_way(tmp_path, monkeypatch, quiet):
    st = Store(tmp_path / "state.json")
    playing = ready(st, "on", 200.0)
    lib = ready(st, "library only", 240.0, status="separating")
    st.queue_add(playing)
    w = W.Worker(st)
    monkeypatch.setattr(pace, "screens_live", lambda: True)
    st.s["player"].update(state="playing", pos_s=0.0, at=time.time())
    p = W.Prep(lib, tmp_path / lib)
    p.meta = {"duration": 240.0}
    p.progress = pace.Progress(w.est, 240.0)
    w.on_gpu, w.current = p, lib
    assert w.prep_share(lib) == pace.PREP_SHARE                            # no turn, nobody waits: real time wins
    asked = st.add_song({"kind": "text", "q": "a singer's song"})          # queued to sing, after the 200 s one
    st.queue_add(asked["id"])
    assert st.needed_in(asked["id"]) is not None
    assert w.prep_share(lib) == 1.0                                        # paced, it'd hold that song up


# ------------------------------------------------------------------ the order
def test_the_gpu_takes_the_song_whose_turn_is_soonest(tmp_path):
    st = Store(tmp_path / "state.json")
    lib = st.add_song({"kind": "text", "q": "library only"})["id"]        # oldest, but nobody waits for it
    q1 = st.add_song({"kind": "text", "q": "first"})["id"]
    q2 = st.add_song({"kind": "text", "q": "second"})["id"]
    st.queue_add(q1)
    st.queue_add(q2)
    w = W.Worker(st)
    for sid in (lib, q2, q1):                                              # fetched in any order
        w.staged[sid] = W.Prep(sid, tmp_path / sid)
    assert w.need_order([lib, q2, q1]) == [q1, q2, lib]
    e2 = next(e for e in st.s["queue"] if e["song_id"] == q2)
    st.play(qid=e2["qid"])                                                 # Play now on one being prepared: it's first
    assert w.need_order([lib, q2, q1]) == [q2, q1, lib]
    assert [w.next_gpu().sid for _ in range(3)] == [q2, q1, lib]
    assert w.next_gpu() is None


def test_library_songs_are_fetched_only_a_little_ahead_a_queued_one_always(tmp_path):
    st = Store(tmp_path / "state.json")
    libs = [st.add_song({"kind": "text", "q": f"lib {i}"})["id"] for i in range(4)]
    w = W.Worker(st)
    got = []
    for _ in range(W.AHEAD):
        job = w.next_fetch()
        got.append(job["id"])
        st.update_song(job["id"], status="separating")
        w.staged[job["id"]] = W.Prep(job["id"], tmp_path / job["id"])
    assert got == libs[:W.AHEAD]
    assert w.next_fetch() is None                                          # enough wait for the GPU
    asked = st.add_song({"kind": "text", "q": "a singer's"})["id"]
    st.queue_add(asked)
    assert w.next_fetch()["id"] == asked                                   # a song to sing is never held back
    assert w.next_fetch() is None                                          # it's in a lane: not taken twice
    assert w.prep_wanted()                                                 # the careful pass gives way meanwhile


# ------------------------------------------------------------------ the lanes, run
def test_the_lanes_overlap_songs_and_stages_and_keep_the_vocal_until_its_readers_are_done(tmp_path, monkeypatch, quiet):
    st = Store(tmp_path / "state.json")
    a = st.add_song({"kind": "text", "q": "A"})["id"]
    b = st.add_song({"kind": "text", "q": "B"})["id"]
    st.queue_add(a)
    st.queue_add(b)
    monkeypatch.setattr(W, "song_dir", lambda sid: tmp_path / sid)
    monkeypatch.setattr(W, "analyse_later", lambda *a: None)
    monkeypatch.setattr(W, "audio_seconds", lambda f: 200.0)
    monkeypatch.setattr(W, "mean_db", lambda f: -20.0)
    monkeypatch.setattr(pace, "screens_live", lambda: False)
    ev, lock = [], threading.Lock()

    def mark(what, sid):
        with lock:
            ev.append((time.monotonic(), what, sid))

    def sid_of(path):
        return next(x for x in (a, b) if x in str(path))

    w = W.Worker(st)
    monkeypatch.setattr(w.duets, "want", lambda sid: None)
    monkeypatch.setattr(w, "resolve", lambda req: {"url": "u-" + req["q"], "video_id": "v-" + req["q"],
                                                   "artist": "X", "title": req["q"], "duration": 200.0})

    def download(url, d):
        mark("download+", d.name)
        time.sleep(0.25)
        (d / "source.m4a").write_bytes(b"x")
        mark("download-", d.name)
        return d / "source.m4a"
    monkeypatch.setattr(W.src, "download_audio", download)

    def lookup(artist, title, duration):
        mark("lookup", a if title == "A" else b)
        return None
    monkeypatch.setattr(W.src, "lrclib_lyrics", lookup)
    monkeypatch.setattr(W.src, "lrclib_candidates", lambda *x: [])

    def run(cmd, **k):                                                     # ffmpeg to WAV
        (tmp_path / cmd[-1]).write_bytes(b"w")
    monkeypatch.setattr(W.subprocess, "run", run)

    def separate(audio, d):
        mark("gpu+", d.name)
        time.sleep(0.3)
        for x in ("instrumental", "vocals"):
            (d / f"{x}.wav").write_bytes(b"w")
        mark("gpu-", d.name)
    monkeypatch.setattr(w, "separate", separate)

    def encode(wav, out):
        mark("encode+", out.parent.name)
        assert wav.is_file()
        time.sleep(0.1)
        out.write_bytes(b"m")
        mark("encode-", out.parent.name)
    monkeypatch.setattr(w, "encode", encode)
    words = [{"w": f"word{i}", "t0": i * 1.5, "t1": i * 1.5 + 1.0} for i in range(100)]

    def hear(vocal, tl=None):
        mark("gpu+", vocal.parent.name)
        assert vocal.is_file()
        time.sleep(0.3)
        tl.extra["hear_tool"] = 0.29
        mark("hear-", vocal.parent.name)
        mark("gpu-", vocal.parent.name)
        return words
    monkeypatch.setattr(W, "hear", hear)

    def align(lines, vocal, shift, heard=None):
        mark("gpu+", vocal.parent.name)
        assert vocal.is_file()                                             # still there for the word timing
        time.sleep(0.1)
        mark("gpu-", vocal.parent.name)
    monkeypatch.setattr(W, "add_word_times", align)
    careful = []

    def careful_one(job, gpu=None):                                        # (the careful pass itself: its own tests)
        careful.append(job["id"])
        st.update_song(job["id"], refine={**job["refine"], "state": "done"})
    monkeypatch.setattr(w, "careful_one", careful_one)
    monkeypatch.setattr(W, "careful_lanes", lambda: ([], None))            # (no GPU of its own: not this machine's)

    w.start_lanes()
    t_end = time.time() + 20
    while time.time() < t_end and not all(st.s["songs"][x]["status"] == "ready" for x in (a, b)):
        time.sleep(0.05)
    assert [st.s["songs"][x]["status"] for x in (a, b)] == ["ready", "ready"], [st.s["songs"][x] for x in (a, b)]

    at = lambda what, sid: next(t for t, w_, s in ev if w_ == what and s == sid)   # noqa: E731
    # one GPU job at a time
    depth = 0
    for _t, what, _s in sorted(ev):
        depth += {"gpu+": 1, "gpu-": -1}.get(what, 0)
        assert depth <= 1
    gpu_a = [t for t, what, s in ev if what.startswith("gpu") and s == a]
    gpu_b = [t for t, what, s in ev if what.startswith("gpu") and s == b]
    assert max(gpu_a) <= min(gpu_b)                                        # A, whose turn is first, goes first
    assert at("download+", b) < max(gpu_a)                                 # B downloads while A is on the GPU
    assert at("lookup", a) < at("download-", a)                            # lyrics looked up beside the download
    assert at("encode+", a) < at("hear-", a)                               # the encodes beside the hearing
    for x in (a, b):
        d = tmp_path / x
        assert not any(d.glob("*.wav")) and (d / "vocals.m4a").is_file()   # the WAVs go once all readers are done
        assert json.loads((d / "lyrics.json").read_text())["source"] == "heard"
        r = st.s["songs"][x]["refine"]                                     # and its careful pass is asked for
        assert r["auto"] and r["asked_at"] == st.s["songs"][x]["ready_at"]
    t_end = time.time() + 5
    while time.time() < t_end and len(careful) < 2:
        time.sleep(0.05)
    assert sorted(careful) == sorted((a, b))                               # by itself, once the songs are prepared
    timing = [m for m in quiet if "prep timing" in m]
    assert len(timing) == 2 and all("separate" in m and "hear" in m and "(tool 0.3" in m and "words" in m
                                    and "encode" in m for m in timing), timing


# ------------------------------------------------------------------ a Library-only song gives way (owner, 2 Dec)
def test_only_a_library_song_gives_way_and_only_to_a_queued_one_waiting(tmp_path):
    st = Store(tmp_path / "state.json")
    lib = st.add_song({"kind": "text", "q": "import"})["id"]
    lib2 = st.add_song({"kind": "text", "q": "import 2"})["id"]
    q1 = st.add_song({"kind": "text", "q": "first"})["id"]
    q2 = st.add_song({"kind": "text", "q": "second"})["id"]
    st.queue_add(q1)
    w = W.Worker(st)
    on = W.Prep(lib, tmp_path / lib)
    w.staged[lib2] = W.Prep(lib2, tmp_path / lib2)
    assert w.queued_waiting(on) is None                                    # a Library-only song waiting: no
    st.queue_add(q2)
    assert w.queued_waiting(on) is None                                    # queued, but not fetched yet: no
    w.staged[q2] = W.Prep(q2, tmp_path / q2)
    assert w.queued_waiting(on) == q2                                      # fetched and waiting: yes
    assert w.queued_waiting(W.Prep(q1, tmp_path / q1)) is None             # a queued song never gives way
    st.queue_add(lib)                                                      # queued to sing meanwhile: it no longer does
    assert w.queued_waiting(on) is None


def test_a_library_song_on_the_gpu_gives_way_to_a_queued_one(tmp_path, monkeypatch, quiet):
    st = Store(tmp_path / "state.json")
    lib = st.add_song({"kind": "text", "q": "L"})["id"]                    # the overnight import's
    monkeypatch.setattr(W, "song_dir", lambda sid: tmp_path / sid)
    monkeypatch.setattr(W, "analyse_later", lambda *a: None)
    monkeypatch.setattr(W, "audio_seconds", lambda f: 200.0)
    monkeypatch.setattr(W, "mean_db", lambda f: -20.0)
    monkeypatch.setattr(pace, "screens_live", lambda: False)
    ev, lock = [], threading.Lock()

    def mark(what, sid):
        with lock:
            ev.append((time.monotonic(), what, sid))

    w = W.Worker(st)
    monkeypatch.setattr(w.duets, "want", lambda sid: None)
    monkeypatch.setattr(w, "resolve", lambda req: {"url": "u-" + req["q"], "video_id": "v-" + req["q"],
                                                   "artist": "X", "title": req["q"], "duration": 200.0})

    def download(url, d):
        mark("download", d.name)
        time.sleep(0.05)
        (d / "source.m4a").write_bytes(b"x")
        return d / "source.m4a"
    monkeypatch.setattr(W.src, "download_audio", download)
    monkeypatch.setattr(W.src, "lrclib_lyrics", lambda *x: None)
    monkeypatch.setattr(W.src, "lrclib_candidates", lambda *x: [])
    monkeypatch.setattr(W.subprocess, "run", lambda cmd, **k: (tmp_path / cmd[-1]).write_bytes(b"w"))
    stopped = {}
    monkeypatch.setattr(w, "stop_gpu_tool", lambda p: stopped.setdefault(p.sid, threading.Event()).set())

    def separate(audio, d):                                                # a tool: asks its share each tick
        mark("sep+", d.name)
        stop = stopped.setdefault(d.name, threading.Event())
        t_end = time.time() + (5.0 if d.name == lib and not any(e[1] == "sep-" for e in ev) else 0.1)
        while time.time() < t_end:
            pace.current()
            if stop.wait(0.05):
                stop.clear()
                mark("killed", d.name)
                raise W.SourceError("Removing the vocal failed: killed")
        for x in ("instrumental", "vocals"):
            (d / f"{x}.wav").write_bytes(b"w")
        mark("sep-", d.name)
    monkeypatch.setattr(w, "separate", separate)
    monkeypatch.setattr(w, "encode", lambda wav, out: out.write_bytes(b"m"))
    words = [{"w": f"word{i}", "t0": i * 1.5, "t1": i * 1.5 + 1.0} for i in range(100)]
    monkeypatch.setattr(W, "hear", lambda vocal, tl=None: mark("hear", vocal.parent.name) or words)
    monkeypatch.setattr(W, "add_word_times", lambda lines, vocal, shift, heard=None: None)
    monkeypatch.setattr(W, "AUTO_CAREFUL", False)                          # (no careful pass here: its own tests)
    monkeypatch.setattr(W, "careful_lanes", lambda: ([], None))            # (nor this machine's lanes: they ask the live renderer)

    w.start_lanes()
    t_end = time.time() + 10
    while time.time() < t_end and not any(e[1] == "sep+" for e in ev):
        time.sleep(0.02)
    q = st.add_song({"kind": "text", "q": "Q"})["id"]                      # a singer's song, while L separates
    st.queue_add(q)
    t_end = time.time() + 15
    while time.time() < t_end and not all(st.s["songs"][x]["status"] == "ready" for x in (lib, q)):
        time.sleep(0.05)
    assert [st.s["songs"][x]["status"] for x in (lib, q)] == ["ready", "ready"], [st.s["songs"][x] for x in (lib, q)]
    order = [(what, s) for _t, what, s in sorted(ev)]
    assert order.index(("killed", lib)) < order.index(("sep+", q))         # L stopped, then Q at once
    assert order.index(("hear", q)) < [i for i, e in enumerate(order) if e == ("sep+", lib)][1]   # Q done first
    assert [e for e in order if e[0] == "download"] == [("download", lib), ("download", q)]       # L kept its WAV
    assert sum(1 for e in order if e == ("sep+", lib)) == 2                # its stage started over
    assert any("gives way on the GPU to" in m and lib in m and q in m for m in quiet)
    assert any(lib in m and "prep timing" in m and "gave way 1x" in m for m in quiet)
    assert not any("crashed" in m or "failed" in m for m in quiet)


def test_karaoke_batch_work_is_pinned_to_the_last_cores(monkeypatch):
    from routes.karaoke import pace
    monkeypatch.delenv("SM_BATCH_CPUS", raising=False)
    monkeypatch.setattr(pace.os, "cpu_count", lambda: 20)
    assert pace.batch_cpus() == [16, 17, 18, 19]
    monkeypatch.setattr(pace.os, "cpu_count", lambda: 4)
    assert pace.batch_cpus() == []                      # a small machine: all cores, as before
    monkeypatch.setenv("SM_BATCH_CPUS", "2-3,7")
    assert pace.batch_cpus() == [2, 3, 7]
    monkeypatch.setenv("SM_BATCH_CPUS", "")
    assert pace.batch_cpus() == []
    cmd = pace.batch_cmd(["x"], nice=10)
    assert cmd[-3:] == ["nice", "-n", "10"] or cmd[-4:] == ["nice", "-n", "10", "x"]
    assert "chrt" not in cmd                            # GPU tools: not idle
