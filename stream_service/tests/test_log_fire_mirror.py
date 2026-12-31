"""The log fire in a room of two screens: the left one is drawn mirrored (owner, 23 Dec)."""
from pathlib import Path

import pytest

pytest.importorskip("cupy")
import smconfig  # noqa: E402
from stream_service.plugins.sources import log_fire  # noqa: E402


def site(monkeypatch, rooms, at=None):
    put = {f: {"at": p, "plane": {"normal": [1, 0, 0], "up": [0, 0, 1]}} for f, p in (at or {}).items()}
    monkeypatch.setattr(smconfig, "rooms", lambda dep=None: rooms)
    monkeypatch.setattr(smconfig, "destinations", lambda dep=None: [{"id": s, "live": {"fixture": f"tv.{s}"}} for s in "abc"])
    monkeypatch.setattr(smconfig, "path", lambda *p: Path(__file__))
    monkeypatch.setattr(smconfig, "read_data", lambda p: {"appliances": put})


def test_the_left_of_two_is_mirrored_by_where_they_hang(monkeypatch):
    site(monkeypatch, {"r": {"screens": ["a", "b"]}}, {"tv.a": [0, 7, 2], "tv.b": [0, 3, 2]})
    assert (log_fire.mirrored("a"), log_fire.mirrored("b")) == (False, True)


def test_without_a_room_map_the_first_listed_is(monkeypatch):
    site(monkeypatch, {"r": {"screens": ["a", "b"]}})
    assert (log_fire.mirrored("a"), log_fire.mirrored("b")) == (True, False)


def test_a_screen_alone_is_not(monkeypatch):
    site(monkeypatch, {"r": {"screens": ["a"]}})
    assert not log_fire.mirrored("a") and not log_fire.mirrored("elsewhere") and not log_fire.mirrored(None)


def test_the_mirrored_kernels_are_made_from_the_plain_ones():
    src = log_fire._mirror_src()
    assert src.count('extern "C" __global__') == 3 and src.count("w - 1 - x") + src.count("W - 1 - x") == 3
