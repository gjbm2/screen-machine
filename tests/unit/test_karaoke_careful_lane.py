"""The careful pass's own GPU lane (routes/karaoke/worker.py "karaoke-careful"; docs/KARAOKE.md "Lyrics off? The
careful pass"): where the deployment gives it a GPU (host.karaoke_careful_gpu), the careful pass runs there beside
the first pass, pinned to it (CUDA_VISIBLE_DEVICES), only while no stream session renders on it; a session starting
there stops it cleanly and it starts again later. Without one, the old rule: the GPU lane runs it when no song waits
to be prepared."""
import io
import json
import os
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

from routes.karaoke import pace
from routes.karaoke import worker as W
from routes.karaoke.store import Store


@pytest.fixture()
def quiet(monkeypatch):
    lines = []
    monkeypatch.setattr(W, "info", lambda m, *a, **k: lines.append(m))
    monkeypatch.setattr(W, "error", lambda m, *a, **k: lines.append("ERROR " + m))
    return lines


class FakeDep:
    def __init__(self, host):
        self.host = host

    def host_path(self, key, default=None):
        v = self.host.get(key, default)
        return Path(str(v)).expanduser() if v else None


# ------------------------------------------------------------------ which GPU, from the deployment
def test_the_lane_comes_from_the_deployment(monkeypatch):
    dep = FakeDep({"karaoke_python": "/venv/bin/python"})
    monkeypatch.setattr(W.smconfig, "deployment", lambda: dep)
    assert W.careful_lanes() == ([], None)                                 # one GPU: the old rule
    dep.host["karaoke_careful_gpu"] = 1
    assert W.careful_lanes() == ([1], Path("/venv/bin/python"))            # its own GPU, the usual venv
    dep.host["karaoke_careful_python"] = "/cu126/bin/python"
    assert W.careful_lanes() == ([1], Path("/cu126/bin/python"))
    dep.host["karaoke_careful_gpu"] = 0
    assert W.careful_lanes()[0] == [0]                                     # GPU 0 is a GPU, not "none"
    dep.host["karaoke_careful_gpu"] = [1, 0, 1]
    assert W.careful_lanes()[0] == [1, 0]                                  # a lane on each (owner, 3 Dec)
    dep.host["karaoke_careful_gpu"] = ""
    assert W.careful_lanes() == ([], None)
    assert W.prep_gpu() == 0                                               # the first pass: CUDA's first device
    dep.host["karaoke_gpu"] = 1
    assert W.prep_gpu() == 1


# ------------------------------------------------------------------ is a screen on that GPU
def test_sessions_on_a_gpu_by_their_own_gpu_or_their_screens(monkeypatch):
    screens = {"north": 1, "south": 0}
    sessions = [{"screen": "north", "state": "ended", "gpu": 1},
                {"screen": "south", "state": "live", "gpu": 0},
                {"screen": "north", "state": "holding"}]                    # no gpu given: its screen's live.gpu
    assert [s["state"] for s in pace.sessions_on_gpu(sessions, 1, screens)] == ["holding"]
    assert [s["screen"] for s in pace.sessions_on_gpu(sessions, 0, screens)] == ["south"]
    sessions[2]["state"] = "failed"
    assert pace.sessions_on_gpu(sessions, 1, screens) == []


def test_gpu_busy_asks_stream_service_and_an_unanswered_ask_is_busy(monkeypatch):
    answer = {"sessions": [{"screen": "s", "state": "live", "gpu": 0}]}

    def urlopen(url, timeout=None):
        assert url.endswith("/api/sessions")
        if answer is None:
            raise OSError("refused")
        return io.BytesIO(json.dumps(answer).encode())
    monkeypatch.setattr(pace.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(pace, "screen_gpus", lambda: {})
    monkeypatch.setattr(pace, "_gpu_cache", {})
    assert pace.gpu_busy(1) is False and pace.gpu_busy(0) is True
    answer = None
    assert pace.gpu_busy(1) is False                                       # read at most every second
    monkeypatch.setattr(pace, "_gpu_cache", {})
    assert pace.gpu_busy(1) is True                                        # stream_service silent: the screens first


# ------------------------------------------------------------------ the lane, with a fake refine.py
FAKE_REFINE = textwrap.dedent('''
    import json, os, signal, sys, time
    from pathlib import Path
    a = sys.argv
    d = Path(a[a.index("--dir") + 1])
    log = d / "tool.log"
    def note(x):
        with open(log, "a") as f:
            f.write(x + "\\n")
    def stop(*_):
        note("terminated")
        sys.exit(143)
    signal.signal(signal.SIGTERM, stop)
    note("start gpu=" + os.environ.get("CUDA_VISIBLE_DEVICES", "-"))
    lines = json.load(open(a[a.index("--lines") + 1]))
    while (d / "hold").exists():
        time.sleep(0.05)
    print(json.dumps({"heard": [], "lines": [[{"t0": i * 4.0, "t1": i * 4.0 + 1, "score": -0.5}] for i in range(len(lines))],
                      "seconds": 0.1, "stages": {"separate": 0.0, "hear": 0.0, "align": 0.0}, "engine": "fast"}))
''')


def _ready_song(st, tmp_path, title="Song"):
    sid = st.add_song({"kind": "text", "q": title})["id"]
    d = tmp_path / sid
    d.mkdir()
    lines = [{"text": f"line {i} with words", "start": i * 4.0} for i in range(10)]
    (d / "lyrics.json").write_text(json.dumps({"kind": "synced", "source": "lrclib", "lines": lines}))
    (d / "vocals.m4a").write_bytes(b"m")
    st.update_song(sid, status="ready", title=title, artist="A", lyrics={"kind": "synced", "lines": lines},
                   refine={"state": "waiting", "asked_at": time.time()})
    return sid, d


@pytest.fixture()
def lane(tmp_path, monkeypatch, quiet):
    tool = tmp_path / "fake_refine.py"
    tool.write_text(FAKE_REFINE)
    monkeypatch.setattr(W, "REFINE", tool)
    monkeypatch.setattr(W, "song_dir", lambda sid: tmp_path / sid)
    monkeypatch.setattr(W, "audio_seconds", lambda f: 40.0)
    monkeypatch.setattr(W.lyr, "careful_lines", lambda texts, lines, dur, repeat=None: [{"text": t, "start": i * 4.0}
                                                                           for i, t in enumerate(texts)])
    monkeypatch.setattr(W.lyr, "agreement", lambda new, texts, heard: {"heard": 10, "agree": 10, "share": 1.0})
    monkeypatch.setattr(W, "careful_lanes", lambda: ([1], Path(sys.executable)))
    monkeypatch.setattr(W, "prep_gpu", lambda: 0)
    monkeypatch.setattr(W, "STOP_GRACE_S", 5.0)
    monkeypatch.setattr(pace, "smconfig", type("S", (), {"state": staticmethod(lambda *p: tmp_path.joinpath("pace"))}))
    busy = {"v": False}
    monkeypatch.setattr(pace, "gpu_busy", lambda gpu: gpu == 1 and busy["v"])
    st = Store(tmp_path / "state.json")
    w = W.Worker(st)
    monkeypatch.setattr(w.duets, "want", lambda sid: None)
    w.careful_gpus, w.careful_python = W.careful_lanes()
    return st, w, busy


def _wait(cond, secs=10.0):
    t_end = time.time() + secs
    while time.time() < t_end and not cond():
        time.sleep(0.02)
    return cond()


def test_the_lane_runs_beside_preparation_on_its_gpu_and_stops_for_a_screen(tmp_path, lane, quiet):
    st, w, busy = lane
    sid, d = _ready_song(st, tmp_path)
    other = st.add_song({"kind": "text", "q": "being prepared"})["id"]
    st.update_song(other, status="separating")                             # the first pass is busy...
    assert w.prep_wanted()

    # ...and the careful pass runs anyway, pinned to GPU 1, until a screen starts there
    (d / "hold").write_text("x")
    did = {}
    t = threading.Thread(target=lambda: did.setdefault("r", w.careful_step()), daemon=True)
    t.start()
    assert _wait(lambda: (d / "tool.log").is_file() and "start" in (d / "tool.log").read_text())
    assert "start gpu=1" in (d / "tool.log").read_text()
    assert w.careful_on == {1: sid} and w.current is None                     # the GPU lane's own slot is left alone
    busy["v"] = True                                                       # north goes live on GPU 1
    t.join(15)
    assert not t.is_alive() and did["r"] == "ran"
    assert "terminated" in (d / "tool.log").read_text()                    # told to stop: it tidied up and left
    r = st.s["songs"][sid]["refine"]
    assert r["state"] == "waiting" and "GPU 1" in r["detail"]
    assert json.loads((d / "lyrics.json").read_text())["source"] == "lrclib"   # the song as it was
    assert w.careful_on == {}
    assert any("stopped on GPU 1: a screen is live on it" in m for m in quiet)

    # while the screen is live: nothing starts, the song says why
    (d / "tool.log").unlink()
    assert w.careful_step() == "busy"
    assert not (d / "tool.log").exists()

    # free again: it starts from the beginning and finishes
    busy["v"] = False
    (d / "hold").unlink()
    assert w.careful_step() == "ran"
    song = st.s["songs"][sid]
    assert song["refine"]["state"] == "done" and song["lyrics_rev"] == 1
    assert json.loads((d / "lyrics.json").read_text())["source"] == "careful"
    assert (d / "lyrics.first.json").is_file()
    assert w.careful_step() == "idle"
    assert not any(m.startswith("ERROR") for m in quiet)


def test_a_restart_of_the_song_ends_its_careful_pass_on_the_lane(tmp_path, lane, quiet):
    st, w, busy = lane
    sid, d = _ready_song(st, tmp_path)
    (d / "hold").write_text("x")
    t = threading.Thread(target=w.careful_step, daemon=True)
    t.start()
    assert _wait(lambda: (d / "tool.log").is_file())
    assert w.restart(sid) is True
    t.join(15)
    assert not t.is_alive()
    assert _wait(lambda: st.s["songs"][sid]["status"] == "queued")         # prepared again from nothing
    assert w.careful_on == {}


def test_the_gpu_lane_leaves_careful_passes_to_their_own_lane(tmp_path, monkeypatch, quiet):
    st = Store(tmp_path / "state.json")
    sid = st.add_song({"kind": "text", "q": "x"})["id"]
    st.update_song(sid, status="ready", refine={"state": "waiting", "asked_at": 1.0})
    ran = []

    def careful_one(self, job, gpu=None):
        ran.append(gpu)
        st.update_song(job["id"], refine={"state": "done"})
    monkeypatch.setattr(W.Worker, "careful_one", careful_one)
    monkeypatch.setattr(W.Worker, "_cpu_loop", lambda self: None)
    monkeypatch.setattr(W, "careful_lanes", lambda: ([], None))            # one GPU: the GPU lane does it
    w = W.Worker(st)
    w.start_lanes()
    assert [t.name for t in w.threads] == ["karaoke-fetch", "karaoke-gpu"]
    assert _wait(lambda: ran == [None], 3)

    st2 = Store(tmp_path / "state2.json")                                 # (the first worker's lanes still run)
    sid2 = st2.add_song({"kind": "text", "q": "y"})["id"]
    st2.update_song(sid2, status="ready", refine={"state": "waiting", "asked_at": 2.0})
    st = st2
    ran.clear()
    monkeypatch.setattr(W, "careful_lanes", lambda: ([1], Path(sys.executable)))
    w2 = W.Worker(st2)
    w2.careful_blocked = lambda gpu: None                                  # (on the worker: its lanes outlive this test)
    w2.start_lanes()
    assert [t.name for t in w2.threads] == ["karaoke-fetch", "karaoke-gpu", "karaoke-careful-1"]
    assert _wait(lambda: ran == [1], 3)                                    # on GPU 1, by the careful lane only
    time.sleep(0.3)
    assert ran == [1]


# ------------------------------------------------------------------ two lanes, each at 70% (owner, 3 Dec)
def test_two_lanes_take_a_song_each_at_the_lane_share(tmp_path, lane, quiet, monkeypatch):
    """Owner, 3 Dec ("throttle it to 70% of gpu and spread it over the two gpus"): a lane on each GPU, never the same
    song on both, each tool told its share of the GPU."""
    st, w, busy = lane
    w.careful_gpus = [1, 0]
    a, da = _ready_song(st, tmp_path, "One")
    b, db = _ready_song(st, tmp_path, "Two")
    shares = []
    real = pace.popen

    def popen(cmd, share=None, **kw):
        shares.append(share())
        return real(cmd, share=share, **kw)
    monkeypatch.setattr(pace, "popen", popen)
    for d in (da, db):
        (d / "hold").write_text("x")
    ts = [threading.Thread(target=w.careful_step, args=(g,), daemon=True) for g in (1, 0)]
    for t in ts:
        t.start()
    assert _wait(lambda: len(w.careful_on) == 2 and all((d / "tool.log").is_file() for d in (da, db)))
    assert sorted(w.careful_on.values()) == sorted([a, b])                 # a song each
    gpus = {d.name: (d / "tool.log").read_text() for d in (da, db)}
    assert {("gpu=1" in v, "gpu=0" in v) for v in gpus.values()} == {(True, False), (False, True)}
    assert shares == [pace.CAREFUL_LANE_SHARE] * 2 == [0.7, 0.7]
    assert w.careful_step(1) == "idle"                                     # both taken: nothing for a third look
    for d in (da, db):
        (d / "hold").unlink()
    for t in ts:
        t.join(15)
    assert all(st.s["songs"][x]["refine"]["state"] == "done" for x in (a, b))
    assert w.careful_on == {}
    assert not any(m.startswith("ERROR") for m in quiet)


def test_the_lane_on_the_first_passes_gpu_gives_way_to_a_song_being_prepared(tmp_path, lane, quiet):
    st, w, busy = lane
    w.careful_gpus = [1, 0]
    sid, d = _ready_song(st, tmp_path)
    (d / "hold").write_text("x")
    did = {}
    t = threading.Thread(target=lambda: did.setdefault("r", w.careful_step(0)), daemon=True)
    t.start()
    assert _wait(lambda: (d / "tool.log").is_file() and "start gpu=0" in (d / "tool.log").read_text())
    other = st.add_song({"kind": "text", "q": "being prepared"})["id"]
    st.update_song(other, status="separating")                             # a song comes to be prepared on GPU 0
    t.join(15)
    assert not t.is_alive() and did["r"] == "ran"
    r = st.s["songs"][sid]["refine"]
    assert r["state"] == "waiting" and r["detail"] == "waiting for GPU 0: a song is being prepared on it"
    (d / "tool.log").unlink()
    assert w.careful_step(0) == "busy" and not (d / "tool.log").exists()   # not on GPU 0 while it is prepared...
    (d / "hold").unlink()
    assert w.careful_step(1) == "ran"                                      # ...but GPU 1's lane takes it
    assert st.s["songs"][sid]["refine"]["state"] == "done"


# ------------------------------------------------------------------ a Sonos track waits for a live screen (soak, 4 Dec)
def test_a_sonos_track_nobody_queued_waits_while_a_screen_renders_on_the_first_passes_gpu(tmp_path, monkeypatch, quiet):
    st = Store(tmp_path / "state.json")
    sonos = st.add_song({"kind": "lrclib", "artist": "A", "title": "Party track", "origin": "sonos"})["id"]
    mine = st.add_song({"kind": "lrclib", "artist": "B", "title": "Added by hand"})["id"]
    w = W.Worker(st)
    monkeypatch.setattr(W, "prep_gpu", lambda: 0)
    busy = {"v": True}
    monkeypatch.setattr(pace, "gpu_busy", lambda gpu: gpu == 0 and busy["v"])
    assert w.held_back(sonos) and not w.held_back(mine)
    assert st.s["songs"][sonos]["detail"] == "waiting for GPU 0: a screen is live on it"
    w.staged = {sonos: W.Prep(sonos, tmp_path)}
    assert w.next_gpu() is None and sonos in w.staged                 # left waiting
    busy["v"] = False
    assert not w.held_back(sonos)                                     # the screen is off: it goes
    assert w.next_gpu() is not None and not w.staged


def test_a_sonos_track_queued_to_sing_never_waits(tmp_path, monkeypatch, quiet):
    st = Store(tmp_path / "state.json")
    sonos = st.add_song({"kind": "lrclib", "artist": "A", "title": "Party track", "origin": "sonos"})["id"]
    w = W.Worker(st)
    monkeypatch.setattr(W, "prep_gpu", lambda: 0)
    monkeypatch.setattr(pace, "gpu_busy", lambda gpu: True)
    monkeypatch.setattr(st, "to_come", lambda: [{"song_id": sonos}])
    assert not w.held_back(sonos)


# ------------------------------------------------------------------ refine.py's hearing (faster-whisper, the old engine kept)
def _tool(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"careful_{name}", W.smconfig.REPO_ROOT / "tools" / "karaoke" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_careful_pass_hears_with_the_fast_engine_and_falls_back_to_the_old(monkeypatch):
    tr = _tool("transcribe")
    rf = _tool("refine")
    monkeypatch.setitem(sys.modules, "transcribe", tr)
    monkeypatch.delenv("SM_KARAOKE_REFINE_HEAR", raising=False)
    monkeypatch.delenv("SM_KARAOKE_HEAR", raising=False)
    fast = [{"w": "fast", "t0": 1.0, "t1": 1.5}]
    old = [{"w": "old", "t0": 1.0, "t1": 1.5}]
    monkeypatch.setattr(tr, "hear_fast", lambda v, m, lang: (fast, "en"))
    monkeypatch.setattr(rf, "hear_whisper", lambda wav, m: old)
    assert rf.hear(Path("v.wav"), "turbo") == (fast, "fast")
    assert rf.hear(Path("v.wav"), "turbo", "whisper") == (old, "whisper")          # --hear whisper
    monkeypatch.setenv("SM_KARAOKE_REFINE_HEAR", "whisper")
    assert rf.hear(Path("v.wav"), "turbo") == (old, "whisper")                     # or the env
    monkeypatch.delenv("SM_KARAOKE_REFINE_HEAR")

    def broken(v, m, lang):
        raise RuntimeError("CTranslate2 sees no CUDA device")
    monkeypatch.setattr(tr, "hear_fast", broken)
    assert rf.hear(Path("v.wav"), "turbo") == (old, "whisper")                     # the fast one fails: the old


def test_fast_weights_on_a_gpu_without_fast_float16():
    tr = _tool("transcribe")
    assert tr.compute_types({"float16", "int8_float16", "float32", "int8"}) == ("float16", "int8_float16")   # RTX 4060
    assert tr.compute_types({"float32", "int8", "int8_float32"}) == ("float32", "int8_float32")            # P4000
    assert tr.compute_types(set()) == tr.FAST_COMPUTE
