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
