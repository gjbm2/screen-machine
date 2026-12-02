"""Record session (owner, 2 Dec): show_service only says when; the sender records (tools/show_sender Tape). Start
puts the id in every SUBSCRIBE and survives a restart, Stop says null then nothing and runs the fetch, and the view
carries the sender's own word."""

from __future__ import annotations

import json
import sys
import time

from show_service import session_tape as st
from show_service import vban


class FakeRx:
    def __init__(self):
        self.record = "never"
        self.tape = {}

    def set_record(self, r):
        self.record = r

    def tapes(self):
        return self.tape


def make(tmp_path, wall, rx=None):
    return st.SessionTape(rx or FakeRx(), state_file=tmp_path / "session.json", out_dir=tmp_path / "out",
                          wall=lambda: wall[0])


def test_start_stop_and_what_the_subscribe_says(tmp_path):
    wall = [1_800_000_000.0]
    rx = FakeRx()
    t = make(tmp_path, wall, rx)
    assert rx.record is vban._NO_RECORD and not t.active()
    woke = []
    t.on_change = lambda: woke.append(1)
    v = t.set_on(True)
    assert v["recording"] and rx.record == v["id"] and woke == [1]
    rid = v["id"]
    assert json.loads((tmp_path / "session.json").read_text())["id"] == rid
    rx2 = FakeRx()
    t2 = make(tmp_path, wall, rx2)                       # a restart: the same recording carries on
    assert t2.active() and t2.id == rid and rx2.record == rid
    t2.set_on(False)
    assert rx2.record is None and t2.view()["fetch"]["state"] == "waiting"
    wall[0] += st.STOP_SAY_S + 1
    t2._tell()
    assert rx2.record is vban._NO_RECORD
    t3 = make(tmp_path, wall)
    assert not t3.active()


def test_the_view_carries_the_senders_word(tmp_path):
    wall = [1_800_000_000.0]
    rx = FakeRx()
    t = make(tmp_path, wall, rx)
    rid = t.set_on(True)["id"]
    rx.tape = {"room-mic": {"id": rid, "s": 12, "notes": 40, "audio_s": 11, "rec_audio": True, "age_s": 0.4},
               "old": {"id": "x", "age_s": 60}}
    v = t.view()
    assert v["box"]["notes"] == 40 and v["elapsed_s"] == 0


def test_stop_runs_the_fetch(tmp_path, monkeypatch):
    fake = tmp_path / "fetch.py"
    fake.write_text("import json,sys\nprint(json.dumps({'id': sys.argv[sys.argv.index('--id')+1], 'audio': 'a.m4a',"
                    " 'midi': 'a.mid', 'notes': 3}))\n")
    monkeypatch.setattr(st, "FETCH", fake)
    monkeypatch.setattr(st, "FETCH_AFTER_S", 0.0)
    wall = [time.time()]
    t = st.SessionTape(FakeRx(), state_file=tmp_path / "s.json", out_dir=tmp_path / "out", python=sys.executable,
                       wall=lambda: wall[0])
    t.start()
    rid = t.set_on(True)["id"]
    t.set_on(False)
    for _ in range(100):
        if t.view()["fetch"]["state"] == "done":
            break
        time.sleep(0.1)
    f = t.view()["fetch"]
    assert f["state"] == "done" and f["id"] == rid and f["notes"] == 3
