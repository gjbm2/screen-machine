"""The build session's queue: whose turn it is, and what becomes of a job that works, fails or hangs. No Unreal."""
import json
import threading
import time

import pytest

from aquarium.tools import unreal_jobs as J


@pytest.fixture
def queue(tmp_path, monkeypatch):
    tools = tmp_path / "repo" / "aquarium" / "tools"
    tools.mkdir(parents=True)
    for d in (tools.parent, tools):
        (d / "__init__.py").write_text("")
    (tools / "good.py").write_text("import sys; print('made', *sys.argv[1:])")
    (tools / "bad.py").write_text("import sys; print('no'); sys.exit(3)")
    (tools / "slow.py").write_text("import time; time.sleep(60)")
    monkeypatch.setattr(J, "REPO", tmp_path / "repo")
    monkeypatch.setattr(J, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(J, "workspace", lambda: tmp_path)
    monkeypatch.setattr(J, "session", lambda: True)          # no Windows from a test
    monkeypatch.delenv("PYTHONPATH", raising=False)
    return tmp_path


def test_whose_turn_it_is():
    j = lambda scene, asked: {"id": f"{scene}{asked}", "scene": scene, "asked": asked}      # noqa: E731
    waiting = [j("kelp", 1), j("reef", 2), j("jellies", 3), j("kelp", 4)]
    ids = lambda *a: [x["id"] for x in J.in_turn(waiting, *a)]                               # noqa: E731
    assert ids([], []) == ["kelp1", "reef2", "jellies3", "kelp4"]                            # who has waited longest
    assert ids(["reef"], []) == ["reef2", "kelp1", "jellies3", "kelp4"]                      # the lead's order
    assert ids([], ["jellies"]) == ["jellies3", "kelp1", "reef2", "kelp4"]                   # its level is still open
    assert ids([], ["jellies"] * 3) == ["kelp1", "reef2", "jellies3", "kelp4"]               # but three in a row is enough


def test_a_job_runs_its_steps_and_stops_at_the_first_that_fails(queue):
    one = J.add("kelp", ["good a 'b c'", "bad", "good never"], 5, "me")
    two = J.add("kelp", ["good fine"], 5, "me")
    assert one != two and [x["id"] for x in J.jobs("waiting")] == [one, two]
    threading.Thread(target=J.runner, args=([],), daemon=True).start()
    assert J.wait(one) == 1 and J.wait(two) == 0
    said = (queue / "unreal/jobs/done" / f"{one}.txt").read_text()
    assert "made a b c" in said and "bad: exit 3" in said and "never" not in said.replace("$ good never", "")
    assert not J.jobs("waiting")
    assert J.wait("no-such-job") == 2
    with pytest.raises(SystemExit):                         # one runner only
        J.runner([])


def test_a_job_that_hangs_is_stopped(queue, monkeypatch):
    monkeypatch.setattr(J, "max", lambda a, b: 0.02, raising=False)
    J.folder()
    t = time.time()
    job = J.run_job(dict(id="x", scene="kelp", who="me", minutes=1, steps=["slow", "good"], asked=t))
    assert "twice" in job["failed"] and time.time() - t < 20
    assert json.loads((queue / "unreal/jobs/done/x.json").read_text())["failed"] == job["failed"]


def test_what_is_refused(queue):
    for scene, step in (("Kelp Forest", "good"), ("kelp", "nothing_there"), ("kelp", "../x"), ("kelp", "")):
        with pytest.raises(SystemExit):
            J.add(scene, [step], 1, "me")
    assert not J.jobs("waiting")
