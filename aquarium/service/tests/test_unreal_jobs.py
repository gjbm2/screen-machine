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


def test_beside_a_live_picture_it_rests_as_long_as_it_worked_and_then_goes_on():
    last = {"began": 1000.0, "ended": 1300.0}
    assert rest_s(last, 1300.0) == 300 and rest_s(last, 1500.0) == 100
    assert rest_s(last, 1600.0) == 0 and rest_s(last, 9999.0) == 0, "never held up for good"
    assert rest_s(None, 5.0) == 0, "the first job starts at once"
