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


FIRE = {"s-1": {"screen": "north-screen", "sound": "fire"}}


def test_normalize_takes_standard_outputs_the_fire_can_play_on(tmp_path):
    ad, _ = make(tmp_path)
    assert ad.value["fire"] == "screen" and ad.normalize("fire", "screen") == "screen"
    assert ad.normalize("fire", "off") == "off"
    assert ad.normalize("fire", {"output": "none"}) == "off"
    assert ad.normalize("fire", {"output": "screen:devtest"}) == {"output": "screen:devtest"}
    assert ad.normalize("fire", {"output": "sonos:drawing-room", "volume": 22}) == \
        {"output": "sonos:drawing-room", "volume": 22}
    for bad in ({"output": "pc22"}, {"output": "device:x"}, {"output": "nowhere"}, {"output": "screen:a", "volume": 101},
                {"output": "screen:a", "loud": 1}, "on"):
        with pytest.raises(ValueError):
            ad.normalize("fire", bad)


def test_the_row_says_where_and_can_never_start_a_sound(tmp_path):
    """Owner, 22 Dec: the fire was heard on devtest with no fire on the screen. No fire on a screen: nothing plays,
    whatever the row says."""
    sonos = FakeSonos()
    ad, sent = make(tmp_path, sonos)
    for v in ("screen", {"output": "screen:devtest"}, {"output": "sonos:drawing-room", "volume": 22}):
        out = asyncio.run(ad.apply({"fire": v}))
        assert out.status == "ok" and "no fire is on a screen" in out.detail
    assert sent == [] and sonos.applied == [] and ad.playing == {}
    assert ad.page_state("devtest")["play"] is False


def test_a_fire_is_heard_on_its_own_screen_and_stops_with_it(tmp_path):
    ad, sent = make(tmp_path)
    asyncio.run(ad.scene_sounds(FIRE))
    assert sent == [("north-screen", A.MSG, {"sound": "fire", "play": True, "path": "/audio/scene/s-1.wav"})]
    assert ad.page_state("north-screen") == {"sound": "fire", "play": True, "path": "/audio/scene/s-1.wav"}
    assert ad.page_state("devtest")["play"] is False
    asyncio.run(ad.scene_sounds({**FIRE, "s-2": {"screen": "devtest", "sound": "fire"}}))    # a second fire: its own
    assert sent[-1] == ("devtest", A.MSG, {"sound": "fire", "play": True, "path": "/audio/scene/s-2.wav"})
    asyncio.run(ad.scene_sounds({}))                                                          # the fires go
    assert {(s, d["play"]) for s, _, d in sent[-2:]} == {("north-screen", False), ("devtest", False)}
    assert ad.playing == {}


def test_a_named_screen_plays_only_its_own_fire_and_off_is_silent(tmp_path):
    ad, sent = make(tmp_path)
    asyncio.run(ad.apply({"fire": {"output": "screen:devtest"}}))
    asyncio.run(ad.scene_sounds(FIRE))                          # the fire is on north: devtest's page stays silent
    assert sent == [] and ad.playing == {}
    asyncio.run(ad.scene_sounds({"s-2": {"screen": "devtest", "sound": "fire"}}))
    assert sent == [("devtest", A.MSG, {"sound": "fire", "play": True, "path": "/audio/scene/s-2.wav"})]
    asyncio.run(ad.apply({"fire": "off"}))
    assert sent[-1] == ("devtest", A.MSG, {"sound": "fire", "play": False}) and ad.playing == {}
    again, _ = make(tmp_path)                                   # kept across a restart
    again.restore()
    assert again.value["fire"] == "off"


def test_a_sonos_plays_the_fire_and_is_put_back_when_the_fire_goes(tmp_path):
    sonos = FakeSonos(playback="paused", volume=10)
    ad, _ = make(tmp_path, sonos)
    asyncio.run(ad.apply({"fire": {"output": "sonos:drawing-room", "volume": 22}}))
    assert sonos.applied == []                                  # no fire yet
    asyncio.run(ad.scene_sounds(FIRE))
    want, _ = sonos.applied[-1]
    assert want["drawing-room.playback"]["uri"] == "http://lan:8700/audio/scene/s-1.wav"
    assert want["drawing-room.playback"]["only_if_idle"] and want["drawing-room.volume"] == 22
    asyncio.run(ad.scene_sounds({}))                            # the fire leaves the screen
    want, opts = sonos.applied[-1]
    assert want == {"drawing-room.playback": "paused", "drawing-room.volume": 10}
    assert opts["put_back"] == ["drawing-room.playback"]


def test_a_new_fire_session_takes_over_the_sonos_and_what_was_kept_stays_kept(tmp_path):
    sonos = FakeSonos(playback="paused", volume=10)
    ad, _ = make(tmp_path, sonos)
    asyncio.run(ad.apply({"fire": {"output": "sonos:drawing-room", "volume": 22}}))
    asyncio.run(ad.scene_sounds(FIRE))
    asyncio.run(ad.scene_sounds({"s-9": {"screen": "north-screen", "sound": "fire"}}))
    assert sonos.applied[-1][0]["drawing-room.playback"]["uri"] == "http://lan:8700/audio/scene/s-9.wav"
    asyncio.run(ad.scene_sounds({}))
    assert sonos.applied[-1][0] == {"drawing-room.playback": "paused", "drawing-room.volume": 10}


def test_music_already_playing_is_left_alone_and_never_put_back(tmp_path):
    sonos = FakeSonos(playback={"favourite": "Radio 3"}, volume=30)
    ad, _ = make(tmp_path, sonos)
    asyncio.run(ad.apply({"fire": {"output": "sonos:drawing-room", "volume": 22}}))
    asyncio.run(ad.scene_sounds(FIRE))
    assert sonos.applied == []
    asyncio.run(ad.scene_sounds({}))
    assert sonos.applied == []


def test_moving_the_fire_from_the_sonos_to_a_screen(tmp_path):
    sonos = FakeSonos()
    ad, sent = make(tmp_path, sonos)
    asyncio.run(ad.apply({"fire": {"output": "sonos:drawing-room"}}))
    asyncio.run(ad.scene_sounds(FIRE))
    asyncio.run(ad.apply({"fire": "screen"}))
    assert sonos.applied[-1][0]["drawing-room.playback"] == "stopped"      # put back as it was
    assert sent[-1][0] == "north-screen" and sent[-1][2]["play"] is True


# ---- room_service/scene_sound.py: screen control makes the sounds

class Ctl:
    def __init__(self, sid, layer="art", session=None):
        from room_service.util import Notifier
        self.id, self.layer, self.session, self.changed = sid, layer, session, Notifier()


def test_scene_sounds_are_exactly_the_fires_screen_control_has_live(tmp_path):
    from room_service.scene_sound import SceneSounds
    ctl = {"devtest": Ctl("devtest"), "north-screen": Ctl("north-screen")}
    renderer = [{"session": "s-1", "screen": "devtest", "state": "live", "current_scene": "log-fire",
                 "scene_params": {"style": "victorian", "fire_size": 0.6, "crackle": 0.2},
                 "scene_state": {"power": 0.5, "flare": 1.0}},
                {"session": "s-2", "screen": "north-screen", "state": "live", "current_scene": "aurora"}]
    seen = []

    async def go():
        async def sessions():
            return renderer

        async def changed(s):
            seen.append(s)
        ss = SceneSounds(ctl, sessions, changed, {"log-fire": "log_fire"}.get)
        await ss.reconcile()                                    # the renderer runs a fire, but no screen shows it
        assert ss.live == {} and seen == []
        ctl["devtest"].layer, ctl["devtest"].session = "live", {"id": "s-1"}
        ctl["north-screen"].layer, ctl["north-screen"].session = "live", {"id": "s-2"}
        await ss.reconcile()                                    # screen control has it live: its sound exists
        assert seen == [{"s-1": {"screen": "devtest", "sound": "fire"}}] and ss.has("s-1") and not ss.has("s-2")
        st = ss.state("s-1")()
        assert st.style == "victorian" and abs(st.size - 0.3) < 1e-9 and st.sparks == 0.2 and st.flare == 1.0
        await ss.reconcile()                                    # nothing changed: nobody told again
        assert len(seen) == 1
        from smsound import fire
        assert st.flames is None and abs(fire.heat(st) - 0.55 * 0.3 / 0.5) < 1e-9
        renderer[0]["scene_state"]["flames"] = 3.2              # the scene's own measure of its flames now
        await ss.reconcile()
        assert fire.heat(ss.state("s-1")()) == 3.2              # ... is the fire's size, whatever the setting
        renderer[0]["current_scene"] = "aurora"                 # the session moves to another scene
        await ss.reconcile()
        assert seen[-1] == {} and not ss.has("s-1")
        renderer[0]["current_scene"] = "log-fire"
        await ss.reconcile()
        ctl["devtest"].layer = "art"                            # back to art
        await ss.reconcile()
        assert seen[-1] == {} and ss.live == {}
    asyncio.run(go())
