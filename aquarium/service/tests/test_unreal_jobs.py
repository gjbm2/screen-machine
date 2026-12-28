"""The queue of the one Unreal build session, beside a live picture."""
import json

import pytest

from aquarium.tools import unreal_jobs as Q
from aquarium.tools.unreal_jobs import rest_s


class Over(BaseException):
    pass


def test_without_a_build_session_no_job_is_taken(monkeypatch, tmp_path):
    for sub in ("waiting", "running", "done"):
        (tmp_path / sub).mkdir()
    (tmp_path / "waiting" / "a.json").write_text(json.dumps(dict(id="a", scene="reef", who="x", minutes=1, steps=["x"], asked=1.0)))
    there, ran, naps = iter([False, False, True, False, True, True]), [], []       # gone; back, but dead by the time the lock is ours; back

    def nap(s):
        naps.append(s)
        if ran:
            raise Over
    monkeypatch.setattr(Q, "folder", lambda: tmp_path)
    monkeypatch.setattr(Q, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(Q, "session", lambda: next(there))
    monkeypatch.setattr(Q.time, "sleep", nap)
    monkeypatch.setattr(Q, "run_job", lambda job: ran.append(job["id"]) or {**job, "began": 1.0, "ended": 2.0})
    with pytest.raises(Over):
        Q.runner([])
    assert ran == ["a"] and naps[:2] == [10, 10] and next(there, None) is None


def test_it_starts_a_new_session_when_the_last_one_died_or_is_stuck(monkeypatch, tmp_path):
    """Told a card, it starts one itself: at once for a dead session, and after a job that says Unreal is stuck; a second death soon after waits."""
    for sub in ("waiting", "running", "done"):
        (tmp_path / sub).mkdir()
    for n in "ab":
        (tmp_path / "waiting" / f"{n}.json").write_text(json.dumps(dict(id=n, scene="reef", who="x", minutes=1, steps=["x"], asked=float(ord(n)))))
    up, ran, began, naps = [False], [], [], []

    def new(why, adapter, end=False):
        began.append((adapter, end))
        up[0] = True
        return True

    def job(j):
        ran.append(j["id"])
        (tmp_path / "done" / f"{j['id']}.txt").write_text(Q.STUCK + " ...\n" if j["id"] == "a" else "")
        up[0] = j["id"] == "a"                              # a: alive but stuck; b: it dies
        return {**j, "began": 1.0, "ended": 2.0, **({"failed": "x: exit 1"} if j["id"] == "a" else {})}

    def nap(s):
        naps.append(s)
        if s == 10 or len(ran) == 2:
            raise Over
    monkeypatch.setattr(Q, "folder", lambda: tmp_path)
    monkeypatch.setattr(Q, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(Q, "session", lambda: up[0])
    monkeypatch.setattr(Q, "new_session", new)
    monkeypatch.setattr(Q, "run_job", job)
    monkeypatch.setattr(Q.time, "sleep", nap)
    with pytest.raises(Over):
        Q.runner([], 1)
    assert ran == ["a", "b"] and began == [(1, False), (1, True)]
    (tmp_path / "waiting" / "a.json").write_text(json.dumps(dict(id="a", scene="reef", who="x", minutes=1, steps=["x"], asked=1.0)))
    ran.clear(), began.clear()
    monkeypatch.setattr(Q, "new_session", lambda *a, **k: began.append(1) or False)      # it does not come up: one try, then the job waits
    with pytest.raises(Over):
        Q.runner([], 1)
    assert ran == [] and began == [1] and (tmp_path / "waiting" / "a.json").exists()


def test_beside_a_live_picture_it_rests_as_long_as_it_worked_and_then_goes_on():
    last = {"began": 1000.0, "ended": 1300.0}
    assert rest_s(last, 1300.0) == 300 and rest_s(last, 1500.0) == 100
    assert rest_s(last, 1600.0) == 0 and rest_s(last, 9999.0) == 0, "never held up for good"
    assert rest_s(None, 5.0) == 0, "the first job starts at once"


@pytest.fixture
def editor(monkeypatch, tmp_path):
    """A build session on paper: its two files, and what is done to it."""
    from aquarium.tools import unreal_server as U
    (tmp_path / "unreal").mkdir()
    pid, cmd = tmp_path / "unreal" / "session.pid", tmp_path / "unreal" / "push_cmd.py"
    pid.write_text("77"), cmd.write_text("pass")
    e = dict(up=True, quits=True, did=[], cmd=cmd, now=[0.0])

    def stop():
        e["did"].append("quit")
        e["up"] = not e["quits"]

    def kill():
        e["did"].append("kill")
        e["up"] = False
    monkeypatch.setattr(Q, "workspace", lambda: tmp_path)
    monkeypatch.setattr(Q, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(U, "alive", lambda: e["up"])
    monkeypatch.setattr(U, "stop", stop)
    monkeypatch.setattr(Q, "kill", kill)
    t0 = Q.time.time()
    monkeypatch.setattr(Q.time, "time", lambda: t0 + e["now"][0])
    monkeypatch.setattr(Q.time, "sleep", lambda s: e["now"].__setitem__(0, e["now"][0] + s))
    return e


def test_a_session_nobody_uses_is_closed_and_only_once(editor):
    assert Q.close_idle("") == "" and editor["did"] == [], "just used"
    editor["now"][0] = Q.IDLE_S + 1
    gone = Q.close_idle("")
    assert gone == "77" and editor["did"] == ["quit"]
    assert Q.close_idle(gone) == "77" and editor["did"] == ["quit"], "not asked for again"


def test_a_session_in_use_stays(editor):
    import fcntl
    import os
    editor["now"][0] = Q.IDLE_S + 1
    with open(Q.LOCK, "a") as mine:
        fcntl.flock(mine, fcntl.LOCK_EX)
        assert Q.close_idle("") == "", "somebody holds the lock"
    os.utime(editor["cmd"], (Q.time.time() - 5,) * 2)
    assert Q.close_idle("") == "" and editor["did"] == [], "told to do something 5 s ago, outside the queue"


def test_a_session_that_does_not_quit_is_ended(editor):
    editor["now"][0], editor["quits"] = Q.IDLE_S + 1, False
    assert Q.close_idle("") == "77" and editor["did"] == ["quit", "kill"]


def test_the_next_job_opens_a_new_one_at_once(monkeypatch, tmp_path):
    for sub in ("waiting", "running", "done"):
        (tmp_path / sub).mkdir()
    up, did = [True], []

    def close(gone):
        if up[0]:
            did.append("close")
            up[0] = False
            (tmp_path / "waiting" / "a.json").write_text(json.dumps(dict(id="a", scene="reef", who="x", minutes=1, steps=["x"], asked=1.0)))
        return "77"

    def new(why, adapter, end=False):
        did.append("open")
        up[0] = True
        return True

    def job(j):
        did.append("job")
        (tmp_path / "done" / "a.txt").write_text("")
        return {**j, "began": 1.0, "ended": 2.0}

    def nap(s):
        if "job" in did:
            raise Over
    monkeypatch.setattr(Q, "folder", lambda: tmp_path)
    monkeypatch.setattr(Q, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(Q, "session", lambda: up[0])
    full = ["the aquarium is there"] * 2
    monkeypatch.setattr(Q, "no_room", lambda adapter: did.append("wait") or full.pop() if full else "")
    monkeypatch.setattr(Q, "close_idle", close)
    monkeypatch.setattr(Q, "new_session", new)
    monkeypatch.setattr(Q, "run_job", job)
    monkeypatch.setattr(Q.time, "sleep", nap)
    with pytest.raises(Over):
        Q.runner([], 1)
    assert did == ["close", "wait", "wait", "open", "job"]


def test_no_room_beside_the_live_aquarium(monkeypatch):
    import io
    engines, free = [{"adapter": 0, "pid": 5}, {"adapter": 1, "pid": 6}], ["4200\n"]
    monkeypatch.setattr(Q.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(json.dumps({"engines": engines}).encode()))
    monkeypatch.setattr(Q.subprocess, "run", lambda *a, **k: type("P", (), {"stdout": free[0]}))
    assert "4200 MB are free" in Q.no_room(1)
    free[0] = "7900\n"
    assert Q.no_room(1) == "", "room for both"
    free[0], engines[1]["pid"] = "100\n", None
    assert Q.no_room(1) == "", "the aquarium is not on that card"

    def nobody(*a, **k):
        raise OSError
    monkeypatch.setattr(Q.urllib.request, "urlopen", nobody)
    assert Q.no_room(1) == "", "the service is down: jobs run as before"


def test_the_live_aquarium_gets_the_card_at_once(monkeypatch, tmp_path):
    """27 Dec 2026: an idle build session held the P4000, and the other card drew both TVs. A job is stopped, waits, and is done again."""
    import io
    for sub in ("waiting", "running", "done"):
        (tmp_path / sub).mkdir()
    (tmp_path / "waiting" / "a.json").write_text(json.dumps(dict(id="a", scene="reef", who="x", minutes=1, steps=["x"], asked=1.0)))
    did = []

    def job(j):
        did.append("job")
        if did.count("job") == 1:
            Q.WANTED.set()
            return {**j, "gave_way": True, "ended": 2.0}
        (tmp_path / "done" / "a.txt").write_text("")
        return {**j, "began": 1.0, "ended": 2.0}

    def close(gone, now=False):
        if did.count("job") == 2:
            raise Over
        did.append(("close", now))
        assert (tmp_path / "waiting" / "a.json").exists()
        Q.WANTED.clear()
        return "77"

    def nap(s):
        if did.count("job") == 2:
            raise Over
    monkeypatch.setattr(Q, "folder", lambda: tmp_path)
    monkeypatch.setattr(Q, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(Q, "session", lambda: True)
    monkeypatch.setattr(Q, "kill", lambda: did.append("kill"))
    monkeypatch.setattr(Q, "close_idle", close)
    monkeypatch.setattr(Q, "run_job", job)
    monkeypatch.setattr(Q.time, "sleep", nap)
    try:
        with pytest.raises(Over):
            Q.runner([], 1)
    finally:
        Q.WANTED.clear()
    assert did[:4] == ["job", "kill", ("close", True), "job"]

    engines = [{"adapter": 0, "crowded": None}, {"adapter": 1, "crowded": "4786 MiB are free"}]
    monkeypatch.setattr(Q.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(json.dumps({"engines": engines}).encode()))
    assert Q.crowded(1) and not Q.crowded(0) and not Q.crowded(None)
    engines[1] = {"adapter": 1, "crowded": None, "screens": ["north-screen"], "free_mb": 2100}      # a scene opens on it: before it is thrown off
    assert Q.crowded(1)
    engines[1]["free_mb"] = 3900                                                                    # it is alone there
    assert not Q.crowded(1)
    engines[1].update(screens=[], free_mb=2100)                                                     # nobody watches: the job goes on
    assert not Q.crowded(1)


def test_a_job_that_runs_is_stopped_for_the_live_aquarium(monkeypatch, tmp_path):
    (tmp_path / "done").mkdir()
    monkeypatch.setattr(Q, "folder", lambda: tmp_path)
    monkeypatch.setattr(Q.sys, "executable", "/bin/sleep")
    real = Q.subprocess.Popen
    monkeypatch.setattr(Q.subprocess, "Popen", lambda cmd, **k: real(["/bin/sleep", "30"], **k))
    Q.WANTED.set()
    try:
        out = Q.run_job(dict(id="a", scene="reef", who="x", minutes=1, steps=["x"], asked=1.0))
    finally:
        Q.WANTED.clear()
    assert out["gave_way"] and "failed" not in out and not (tmp_path / "done" / "a.json").exists()
