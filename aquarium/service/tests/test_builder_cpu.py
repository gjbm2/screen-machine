"""The builders' queue (tools/builder_cpu.sh) and its extra slots (tools/chip_room.py), in a folder of their own with a made-up load."""
import os
import signal
import subprocess
import threading
import time
from pathlib import Path

import pytest

from aquarium.tools.chip_room import MOST, Room

REPO = Path(__file__).resolve().parents[3]
SCRIPT = os.environ.get("BUILDER_SCRIPT", str(REPO / "aquarium/tools/builder_cpu.sh"))


def run(room, seconds, load, start=0.0, used=99, windows=20, linux=20, shut=""):
    for t in range(0, seconds, 5):
        room.step(start + t, load, windows, linux, used, shut)
    return room.extra


def test_opens_one_at_a_time_and_never_more_than_the_most():
    r = Room()
    assert run(r, 20, 50) == 0                      # 0 to 15 s
    assert run(r, 20, 50, 20) == 1                  # 20 s of room: the first
    assert run(r, 20, 50, 40) == 2
    assert run(r, 600, 50, 60) == MOST


def test_opens_no_more_while_one_is_empty():
    r = Room()
    run(r, 600, 50, used=0)
    assert r.extra == 1


def test_shuts_one_by_one_when_full_and_holds_between():
    r = Room()
    run(r, 600, 50)
    assert run(r, 300, 90, 600) == MOST
    assert run(r, 15, 99, 900) == MOST - 1
    assert run(r, 300, 99, 915) == 0


def test_no_memory_none_opened():
    assert run(Room(), 300, 50, windows=3) == 0
    assert run(Room(), 300, 50, linux=2) == 0


def test_a_live_screen_shuts_all_at_once():
    r = Room()
    run(r, 600, 50)
    assert r.step(600, 50, 20, 20, 6, "a-screen-is-live") == (0, "a-screen-is-live")
    assert run(r, 15, 50, 605) == 0                 # and it waits its 20 s again


@pytest.fixture
def queue(tmp_path):
    """add(name): a job that writes a line every 0.1 s. room(n): so many extra slots open."""
    (tmp_path / "status.json").write_text('{"viewers": 0}')
    state, stop, jobs = {"n": 0, "fresh": True}, threading.Event(), []

    def keep():
        while not stop.wait(0.3):
            if state["fresh"]:
                (tmp_path / "r").write_text(f"{int(time.time())} {state['n']} 50 20 20 test\n")
                (tmp_path / "r").replace(tmp_path / "aquarium-room")
    th = threading.Thread(target=keep, daemon=True)
    th.start()
    env = {**os.environ, "BUILDER_TMP": str(tmp_path), "BUILDER_NO_ROOM": "1", "WATCH_URL": f"file://{tmp_path}/status.json"}

    class Q:
        dir = tmp_path

        def add(self, name, slots="1"):
            jobs.append(subprocess.Popen(["bash", SCRIPT, "bash", "-c", f"while true; do echo . >> {tmp_path}/{name}; sleep 0.1; done"], cwd=REPO,
                                         env={**env, "BUILDER_SLOTS": slots}, stderr=subprocess.DEVNULL, start_new_session=True))
            return jobs[-1]

        def room(self, n, fresh=True):
            state.update(n=n, fresh=fresh)

        def going(self, name, seconds=1.2):
            f = tmp_path / name
            a = f.stat().st_size if f.exists() else 0
            time.sleep(seconds)
            return (f.stat().st_size if f.exists() else 0) > a + 2

        def until(self, name, want, seconds=12):
            end = time.time() + seconds
            while time.time() < end:
                if self.going(name, 0.6) is want:
                    return True
            return False
    yield Q()
    for j in jobs:
        j.send_signal(signal.SIGTERM)
    time.sleep(1.5)
    for j in jobs:
        try:
            os.killpg(j.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    stop.set()


def test_an_extra_job_runs_pauses_and_takes_the_next_ordinary_slot(queue):
    one = queue.add("one")
    assert queue.until("one", True)
    queue.add("two")
    assert not queue.going("two")                   # no room: it waits
    queue.room(1)
    assert queue.until("two", True)
    queue.room(0)
    assert queue.until("two", False)                # full: the extra job pauses, the ordinary one goes on
    assert queue.going("one")
    queue.add("three")                              # a job that has not begun does not get in before it
    one.send_signal(signal.SIGTERM)
    assert queue.until("two", True)
    assert not queue.going("three")
    queue.room(1)                                   # and its extra slot is free again
    assert queue.until("three", True)


def test_an_old_reading_or_a_watched_aquarium_is_no_room(queue):
    queue.add("one")
    assert queue.until("one", True)
    queue.room(1)
    queue.add("two")
    assert queue.until("two", True)
    (queue.dir / "status.json").write_text('{"viewers": 1}')
    assert queue.until("two", False)
    assert queue.until("one", True)                 # the present rule: one goes on
    (queue.dir / "status.json").write_text('{"viewers": 0}')
    assert queue.until("two", True)
    queue.room(1, fresh=False)
    (queue.dir / "aquarium-room").write_text(f"{int(time.time()) - 60} 1 50 20 20 test\n")
    assert queue.until("two", False)
