"""routes/clips_pending.py: a clip asked for is made again after a restart (3 Dec: a restart cancelled three of the
day set's clips and nothing made them again)."""
import routes.bucketer as bk
import routes.clips_pending as cp
import routes.generate_handler as gh


def _house(monkeypatch, tmp_path):
    monkeypatch.setattr(bk, "BASE_OUTPUT", str(tmp_path))
    monkeypatch.setattr(bk, "bucket_path", lambda b: tmp_path / b)
    (tmp_path / "north").mkdir()
    asked = []
    monkeypatch.setattr(gh, "animate_still", lambda *a, **k: asked.append((a, k)))
    return asked


def test_a_clip_cut_short_is_asked_for_again_at_start(monkeypatch, tmp_path):
    asked = _house(monkeypatch, tmp_path)
    (tmp_path / "north" / "a.jpg").write_bytes(b"x")
    cp.asked("north", "a.jpg", "", None, None, "scheduler")
    assert cp.resume_pending() == 1
    (a, k), = asked
    assert a[:2] == ("north", "a.jpg") and k["_tries"] == 1


def test_a_finished_clip_is_not(monkeypatch, tmp_path):
    asked = _house(monkeypatch, tmp_path)
    (tmp_path / "north" / "a.jpg").write_bytes(b"x")
    cp.asked("north", "a.jpg", "", None, None, "scheduler")
    cp.finished("north", "a.jpg")
    assert cp.resume_pending() == 0 and not asked


def test_a_gone_still_or_one_cut_short_too_often_is_not(monkeypatch, tmp_path):
    asked = _house(monkeypatch, tmp_path)
    (tmp_path / "north" / "b.jpg").write_bytes(b"x")
    cp.asked("north", "gone.jpg", "", None, None, "scheduler")
    cp.asked("north", "b.jpg", "", None, None, "scheduler", tries=cp.TRIES)
    assert cp.resume_pending() == 0 and not asked
