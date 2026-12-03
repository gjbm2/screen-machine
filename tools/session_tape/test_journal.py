"""The journal's own pieces: its files (rotation, gzip, numbering after a restart) and the room status as changes."""

from __future__ import annotations

import gzip
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import journal  # noqa: E402


def test_a_stream_rotates_gzips_and_carries_on_numbering(tmp_path, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(journal, "now", lambda: clock[0])
    s = journal.Stream(tmp_path, "bus")
    s.write({"t": 1, "a": 1})
    clock[0] += journal.ROTATE_S
    s.write({"t": 2, "a": 2})                                    # the first file closes
    s.close()
    journal.gzip_pending()
    files = sorted(p.name for p in tmp_path.iterdir())
    assert files == ["bus.0001.jsonl.gz", "bus.0002.jsonl.gz"]
    assert [json.loads(x)["a"] for x in gzip.open(tmp_path / files[1], "rt")] == [2]
    again = journal.Stream(tmp_path, "bus")                      # the journal started again: the next number
    again.write({"t": 3})
    assert again.files == ["bus.0003.jsonl"]


def test_the_room_status_flattens_to_what_changes_and_drops_the_noise():
    st = {"mode": {"current": "event", "target": None}, "config": {"revision": "abc", "error": None},
          "screens": {"north": {"observed": {"layer": "art", "kiosk_state": {"heap_mb": 80}}, "age_s": 3}},
          "subsystems": {"sonos": {"believed": {"drawing-room.volume": 25}},
                         "hue": {"believed": {"ne": "dmx"}, "available": False}}}
    f = journal._flatten_status(st)
    assert f["mode.current"] == "event" and f["config.revision"] == "abc"
    assert f["sonos.drawing-room.volume"] == 25 and f["hue.ne"] == "dmx" and f["hue.available"] is False
    assert f["screens"] == {"north": {"observed": {"layer": "art"}}}


def test_a_playing_tracks_position_alone_is_not_a_change():
    a = {"title": "x", "state": "playing", "position": "0:00:04"}
    assert journal._steady("sonos.drawing-room.now_playing", a) == journal._steady(
        "sonos.drawing-room.now_playing", {**a, "position": "0:00:08"})
    assert journal._steady("sonos.drawing-room.now_playing", a) != journal._steady(
        "sonos.drawing-room.now_playing", {**a, "state": "paused_playback"})
    assert journal._steady("blinds.west", {"position": 3}) != journal._steady("blinds.west", {"position": 4})
