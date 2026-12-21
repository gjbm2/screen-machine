"""room_service/adapters/ambience.py: the fire's sound on a standard sound output (docs/SOUND.md)."""
import asyncio

import pytest

from room_service.adapters import ambience as A
from room_service.roomstate.contract import Adapter, Outcome, Reading


class FakeSonos(Adapter):
    subsystem = "sonos"
    kind = "level"

    def __init__(self, playback="stopped", volume=10):
        self.vals = {"drawing-room.playback": playback, "drawing-room.volume": volume}
        self.applied = []
        self.members = list(self.vals)

    async def read(self, members):
        return {m: Reading(self.vals[m]) for m in members}

    async def apply(self, desired, opts=None):
        self.applied.append((dict(desired), dict(opts or {})))
        for m, v in desired.items():
            self.vals[m] = {"uri": v["uri"]} if isinstance(v, dict) and "uri" in v else v
        return Outcome("ok")


@pytest.fixture(autouse=True)
def _outputs(monkeypatch):
    monkeypatch.setattr(A.O, "room_of", lambda oid, dep=None: "drawing-room" if oid == "sonos:drawing-room" else None)
    monkeypatch.setattr(A.O, "label_of", lambda oid, dep=None: str(oid))


def make(tmp_path, sonos=None):
    sent = []
    ad = A.AmbienceAdapter(tmp_path, lambda s, t, d: sent.append((s, t, d)) or 1, sonos=sonos,
                           lan_url=lambda p: "http://lan:8700" + p)
    return ad, sent


def test_normalize_takes_standard_outputs_the_fire_can_play_on(tmp_path):
    ad, _ = make(tmp_path)
    assert ad.normalize("fire", "off") == "off"
    assert ad.normalize("fire", {"output": "none"}) == "off"
    assert ad.normalize("fire", {"output": "screen:devtest"}) == {"output": "screen:devtest"}
    assert ad.normalize("fire", {"output": "sonos:drawing-room", "volume": 22}) == \
        {"output": "sonos:drawing-room", "volume": 22}
    for bad in ({"output": "pc22"}, {"output": "device:x"}, {"output": "nowhere"}, {"output": "screen:a", "volume": 101},
                {"output": "screen:a", "loud": 1}, "on"):
        with pytest.raises(ValueError):
            ad.normalize("fire", bad)


def test_a_screen_output_tells_that_screens_pages_and_its_welcome(tmp_path):
    ad, sent = make(tmp_path)
    asyncio.run(ad.apply({"fire": {"output": "screen:devtest"}}))
    assert sent == [("devtest", A.MSG, {"sound": "fire", "play": True,
                                        "path": "/audio/ambience/log-fire.wav?screen=devtest"})]
    assert ad.page_state("devtest")["play"] is True and ad.page_state("north-screen")["play"] is False
    asyncio.run(ad.apply({"fire": "off"}))
    assert sent[-1] == ("devtest", A.MSG, {"sound": "fire", "play": False})
    again, _ = make(tmp_path)                                   # kept across a restart
    again.restore()
    assert again.value["fire"] == "off"


def test_a_sonos_plays_the_fire_and_is_put_back(tmp_path):
    sonos = FakeSonos(playback="paused", volume=10)
    ad, _ = make(tmp_path, sonos)
    out = asyncio.run(ad.apply({"fire": {"output": "sonos:drawing-room", "volume": 22}}))
    assert out.status == "ok"
    want, _ = sonos.applied[-1]
    assert want["drawing-room.playback"]["uri"] == "http://lan:8700/audio/ambience/log-fire.wav?room=drawing-room"
    assert want["drawing-room.playback"]["only_if_idle"] and want["drawing-room.volume"] == 22
    asyncio.run(ad.apply({"fire": "off"}))
    want, opts = sonos.applied[-1]
    assert want == {"drawing-room.playback": "paused", "drawing-room.volume": 10}
    assert opts["put_back"] == ["drawing-room.playback"]


def test_music_already_playing_is_left_alone_and_never_put_back(tmp_path):
    sonos = FakeSonos(playback={"favourite": "Radio 3"}, volume=30)
    ad, _ = make(tmp_path, sonos)
    out = asyncio.run(ad.apply({"fire": {"output": "sonos:drawing-room", "volume": 22}}))
    assert out.status == "ok" and "left alone" in out.detail and sonos.applied == []
    asyncio.run(ad.apply({"fire": "off"}))
    assert sonos.applied == []


def test_moving_the_fire_from_the_sonos_to_a_screen(tmp_path):
    sonos = FakeSonos()
    ad, sent = make(tmp_path, sonos)
    asyncio.run(ad.apply({"fire": {"output": "sonos:drawing-room"}}))
    asyncio.run(ad.apply({"fire": {"output": "screen:devtest"}}))
    assert sonos.applied[-1][0]["drawing-room.playback"] == "stopped"      # put back as it was
    assert sent[-1][0] == "devtest" and sent[-1][2]["play"] is True
