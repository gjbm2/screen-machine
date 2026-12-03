"""sonos adapter against a fake SoCo player: reads the playback context (favourite or uri), sets volume and playback,
rejects bad values at load, and never retries a favourite that doesn't exist. No LAN."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from room_service.adapters.sonos import SonosAdapter

R4 = "x-sonosapi-hls:stations%7eplayable%7e%7ebbc_radio_fourfm?sid=325&flags=8232&sn=1"


class FakeSoCo:
    def __init__(self, ip: str) -> None:
        self.ip, self.player_name, self.volume, self.mute = ip, "Drawing Room", 61, False
        self.uid, self.all_zones = "RINCON_1", [self]
        self.state, self.uri = "STOPPED", R4
        self.group = SimpleNamespace(coordinator=self, members=[self])
        self.avTransport = SimpleNamespace(GetMediaInfo=lambda args: {"CurrentURI": self.uri})
        favs = [SimpleNamespace(title="BBC Radio 4", resources=[SimpleNamespace(uri=R4.split("?")[0])],
                                resource_meta_data="<meta/>", reference=None),
                SimpleNamespace(title="Disco", resources=[SimpleNamespace(uri="x-rincon-cpcontainer:disco")],
                                resource_meta_data="", reference="container")]
        self.music_library = SimpleNamespace(get_sonos_favorites=lambda: favs)
        self.queue: list = []
        self.shuffle = False
        self.play_mode, self.index, self.position, self.seeks = "NORMAL", 0, "0:01:00", []

    def get_sonos_playlists(self):
        return [SimpleNamespace(title="Dinner", item_id="SQ:1")]

    def get_current_transport_info(self):
        return {"current_transport_state": self.state}

    def get_current_track_info(self):
        return {"title": "Today", "artist": "", "album": "", "position": self.position, "duration": "", "uri": self.uri,
                "playlist_position": str(self.index + 1)}

    def get_queue(self, start, n):
        return self.queue[start:start + n]

    def add_multiple_to_queue(self, items):
        self.queue += list(items)

    def seek(self, pos):
        self.seeks.append(pos)
        self.position = pos

    def pause(self):
        self.state = "PAUSED_PLAYBACK"

    def play(self):
        self.state, self.resumed = "PLAYING", getattr(self, "resumed", 0) + 1

    def stop(self):
        self.state = "STOPPED"

    def play_uri(self, uri, meta=""):
        if uri.startswith("x-rincon-cpcontainer"):
            raise RuntimeError("UPnP 714: illegal MIME type")      # a playlist: the adapter goes through the queue
        self.uri, self.state = uri, "PLAYING"

    def clear_queue(self):
        self.queue = []

    def add_to_queue(self, ref):
        self.queue.append(ref)

    def play_from_queue(self, i, start=True):
        self.uri, self.index = "x-rincon-queue:RINCON_1#0", i
        self.state = "PLAYING" if start else "STOPPED"


def adapter() -> tuple[SonosAdapter, FakeSoCo]:
    dev = FakeSoCo("192.168.1.17")
    a = SonosAdapter({"drawing-room": {"room": "Drawing Room", "ip": dev.ip}}, factory=lambda ip: dev, ramp_s=0.05)
    a.change_time_s = 1.0
    return a, dev


def test_reads_the_playback_context_and_now_playing():
    async def body():
        a, dev = adapter()
        r = await a.read(a.members)
        assert r["drawing-room.volume"].value == 61 and r["drawing-room.playback"].value == "stopped"
        dev.state = "PLAYING"
        r = await a.read(["drawing-room.playback", "drawing-room.now_playing"])
        assert r["drawing-room.playback"].value == {"favourite": "BBC Radio 4"}       # query string ignored
        np = r["drawing-room.now_playing"].value
        assert np["state"] == "playing" and np["source"] == "radio" and np["group"] == ["Drawing Room"]
        dev.uri = "x-rincon-mp3radio://example/stream"
        assert (await a.read(["drawing-room.playback"]))["drawing-room.playback"].value == {"uri": dev.uri}
    asyncio.run(body())


def test_sets_volume_and_playback_and_confirms():
    async def body():
        a, dev = adapter()
        out = await a.apply({"drawing-room.volume": 40}, {"over_s": 0.2})
        assert out.status == "ok" and dev.volume == 40
        out = await a.apply({"drawing-room.playback": {"favourite": "BBC Radio 4"}})
        assert out.status == "ok" and dev.state == "PLAYING"
        out = await a.apply({"drawing-room.playback": {"favourite": "Disco"}})       # a playlist: via the queue
        assert out.status == "ok" and dev.queue == ["container"]
        out = await a.apply({"drawing-room.playback": "paused"})
        assert out.status == "ok" and dev.state == "PAUSED_PLAYBACK"
        out = await a.apply({"drawing-room.playback": {"favourite": "Nope"}})
        assert out.status == "failed" and out.retry is False
    asyncio.run(body())


def test_putting_back_what_a_mode_paused_carries_on_from_there():
    """Normal → Piano (fade out, pause) → Normal: the stored music resumes where it paused, fading up to the stored
    volume; a playlist isn't started again from its first track. Something else stored: played afresh."""
    async def body():
        a, dev = adapter()
        await a.apply({"drawing-room.playback": {"sonos_playlist": "Dinner"}})
        dev.uri = "x-rincon-queue:RINCON_1#0"                     # what a queue reads back as
        a.zones["drawing-room"].played = ("x-rincon-queue:RINCON_1#0", {"sonos_playlist": "Dinner"})
        stored = (await a.read(["drawing-room.playback"]))["drawing-room.playback"].value
        assert stored == {"sonos_playlist": "Dinner"}
        await a.apply({"drawing-room.volume": 0, "drawing-room.playback": "paused"})
        assert dev.state == "PAUSED_PLAYBACK" and dev.volume == 0
        dev.queue = ["kept"]
        out = await a.apply({"drawing-room.volume": 30, "drawing-room.playback": stored})
        assert out.status == "ok" and dev.state == "PLAYING" and dev.resumed == 1 and dev.queue == ["kept"]
        assert dev.volume == 30
        dev.state, dev.uri = "PAUSED_PLAYBACK", "x-rincon-mp3radio://example/stream"     # someone else's stream
        await a.apply({"drawing-room.playback": {"uri": "x-rincon-mp3radio://example/stream"}})
        assert dev.resumed == 2
        dev.state = "PAUSED_PLAYBACK"
        await a.apply({"drawing-room.playback": {"favourite": "BBC Radio 4"}})          # paused on another: play it
        assert dev.resumed == 2 and dev.uri.startswith("x-sonosapi-hls")
    asyncio.run(body())


def test_values_are_checked_at_load_and_now_playing_is_read_only():
    a, _ = adapter()
    assert a.normalize("drawing-room.volume", 40.4) == 40
    for member, value in [("drawing-room.volume", 120), ("drawing-room.playback", "loud"),
                          ("drawing-room.playback", {"favourite": 3}), ("drawing-room.now_playing", {})]:
        with pytest.raises(ValueError):
            a.normalize(member, value)
    assert a.poll_all and "drawing-room.now_playing" in a.members


def test_the_playback_schema_offers_the_real_favourites_and_playlists_after_a_poll():
    """c8 review #7: oneOf pause / stop / a favourite / a Sonos playlist / a Spotify link, each object with shuffle,
    volume and only_if_idle; music is never fought by default; "only if music was playing" for put-back."""
    async def body():
        a, dev = adapter()
        s = a.value_schema("drawing-room.playback")
        assert [b.get("const") or b["required"][0] for b in s["oneOf"]] == \
            ["paused", "stopped", "favourite", "sonos_playlist", "spotify_link", "playing"]
        assert s["oneOf"][2]["properties"]["favourite"]["enum"] == []                  # no I/O before a poll
        await a.read(["drawing-room.playback"])
        s = a.value_schema("drawing-room.playback")
        assert s["oneOf"][2]["properties"]["favourite"]["enum"] == ["BBC Radio 4", "Disco"]
        assert s["oneOf"][3]["properties"]["sonos_playlist"]["enum"] == ["Dinner"]
        assert set(s["oneOf"][2]["properties"]) == {"favourite", "shuffle", "volume", "only_if_idle", "fade_s"}
        assert s["oneOf"][2]["properties"]["fade_s"]["x-ui"]["advanced"] is True
        assert s["x-ui"]["default_policy"] == "ignore" and s["x-ui"]["store_if_labels"][0]["value"][0] == "favourite"
        assert a.value_schema("drawing-room.now_playing")["readOnly"] is True
        v = a.value_schema("drawing-room.volume")["x-ui"]
        assert v["unit"] == "%" and v["ends"] == {"min": "Silent", "max": "Loud"} and a.subsystem_label == "Music"
    asyncio.run(body())


def test_playback_objects_take_their_options_and_words():
    a, _ = adapter()
    n = a.normalize("drawing-room.playback", {"sonos_playlist": "Dinner", "shuffle": True, "volume": 30.2})
    assert n == {"sonos_playlist": "Dinner", "shuffle": True, "volume": 30}
    assert a.normalize("drawing-room.playback", {"spotify_link": "https://open.spotify.com/playlist/x"})
    for bad in [{"favourite": "A", "sonos_playlist": "B"}, {"favourite": "A", "loud": True},
                {"spotify_link": "https://example.com/x"}, {"favourite": "A", "shuffle": "yes"},
                {"favourite": "A", "volume": 101}, {"shuffle": True}]:
        with pytest.raises(ValueError):
            a.normalize("drawing-room.playback", bad)
    assert a.words("drawing-room.playback", "paused") == "Paused"
    assert a.words("drawing-room.playback", {"favourite": "Disco", "shuffle": True, "only_if_idle": True}) == \
        "Play Disco, shuffled, unless music is already playing"
    assert a.label("drawing-room.playback") == "Drawing Room music"


def test_a_playlist_plays_shuffled_and_only_if_idle_leaves_music_alone():
    async def body():
        a, dev = adapter()
        out = await a.apply({"drawing-room.playback": {"sonos_playlist": "Dinner", "shuffle": True}}, {"over_s": 0.05})
        assert out.status == "ok" and dev.queue[-1].title == "Dinner" and dev.shuffle is True
        dev.uri = R4                                                     # someone put the radio on
        out = await a.apply({"drawing-room.playback": {"favourite": "Disco", "only_if_idle": True}}, {"over_s": 0.05})
        assert out.status == "ok" and "left alone" in out.members["drawing-room.playback"].detail and dev.uri == R4
    asyncio.run(body())


def test_fades_pause_restores_volume_and_play_fades_up():
    """Owner, 16 Oct: mode-driven Sonos changes are smooth. A pause fades out, pauses and puts the volume back silently;
    starting music begins at 0 and fades up to where the volume was; a newer change cancels a running ramp."""
    async def body():
        a, dev = adapter()
        dev.state, dev.volume = "PLAYING", 50
        seen = []
        orig = type(dev).volume if isinstance(type(dev).__dict__.get("volume"), property) else None
        await a.apply({"drawing-room.playback": "paused"}, {"over_s": 0.4})
        assert dev.state == "PAUSED_PLAYBACK" and dev.volume == 50          # faded out, paused, volume restored
        await a.apply({"drawing-room.playback": {"favourite": "BBC Radio 4"}}, {"over_s": 0.4})
        assert dev.state == "PLAYING" and dev.volume == 50                  # started at 0, faded up to 50
        z = a.zones["drawing-room"]
        task = asyncio.create_task(a.apply({"drawing-room.volume": 0}, {"over_s": 2.0}))
        await asyncio.sleep(0.5)
        newer = asyncio.create_task(a.apply({"drawing-room.volume": 30}, {"over_s": 0.0}))
        await asyncio.sleep(0.3)
        assert z.gen >= 2 and dev.volume == 30                              # the newer change took over at once
        await asyncio.sleep(0.5)
        assert dev.volume == 30                                             # and the old ramp thread really stopped
        await asyncio.gather(task, newer, return_exceptions=True)
    asyncio.run(body())


def test_a_cancelled_wait_still_lets_the_pause_finish():
    """Contract rule 6, e2e test 3 Dec: a mode switch cancelled a hand Pause while it faded out, and the music played on
    at part volume. Cancelling stops the wait; the fade still ends in a pause with the volume put back."""
    async def body():
        a, dev = adapter()
        dev.state, dev.volume = "PLAYING", 50
        task = asyncio.create_task(a.apply({"drawing-room.playback": "paused"}, {"over_s": 0.6}))
        await asyncio.sleep(0.2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await asyncio.sleep(0.8)
        assert dev.state == "PAUSED_PLAYBACK" and dev.volume == 50
    asyncio.run(body())


def test_entering_piano_with_the_player_stopped_sends_nothing(tmp_path):
    """mo-2: Piano wants "paused"; a stopped player already means no music. No playback row, no reconcile retry,
    and the switch isn't partial."""
    from .harness import boot, example, fake_adapters, go, make_room, row, sent

    def lounge(raw):                       # the real adapter adds now_playing: name the two settable members
        house = raw["modes"]["house"]["state"]
        house.pop("sonos.lounge")
        house.update({"sonos.lounge.volume": {"retrieve": "pre_live"}, "sonos.lounge.playback": {"retrieve": "pre_live"}})

    async def body():
        dev = FakeSoCo("192.168.1.17")
        a = fake_adapters()
        a.sonos = SonosAdapter({"lounge": {"room": "Lounge", "ip": dev.ip}}, factory=lambda ip: dev, ramp_s=0.05)
        a.sonos.change_time_s = 1.0
        r = make_room(tmp_path, example(lounge), adapters=a)
        await boot(r)
        n = len(sent(r, "sonos"))
        tr = await go(r, "piano")
        assert tr["status"] == "ok" and row(tr, "sonos.lounge.playback") is None
        assert len(sent(r, "sonos")) == n and dev.state == "STOPPED"
        d = r.c.s["desired"]["sonos.lounge.playback"]
        assert d["settled"] and d["retry"] is None
        await r.c.reconcile_once()
        assert len(sent(r, "sonos")) == n and r.c.s["desired"]["sonos.lounge.playback"]["retry"] is None
    asyncio.run(body())


class TitledSoCo(FakeSoCo):
    """SoCo's real play_uri signature (title=...), and every volume set and play_uri call, in order."""

    def __init__(self, ip: str) -> None:
        self.events: list[tuple] = []
        self._volume = 0
        super().__init__(ip)
        self.events.clear()

    @property
    def volume(self):
        return self._volume

    @volume.setter
    def volume(self, v):
        self._volume = v
        self.events.append(("volume", v))

    def play_uri(self, uri, meta="", title=""):
        self.events.append(("play_uri", uri, title))
        super().play_uri(uri, meta)


PIANO = "http://192.168.1.205:8080/output/piano/chopin-op9-2.flac"


def titled() -> tuple[SonosAdapter, TitledSoCo, list]:
    dev = TitledSoCo("192.168.1.17")
    a = SonosAdapter({"drawing-room": {"room": "Drawing Room", "ip": dev.ip}}, factory=lambda ip: dev, ramp_s=0.05)
    a.change_time_s = 1.0
    z, ramps = a.zones["drawing-room"], []
    orig = z.ramp

    def ramp(target, over_s, gen):
        ramps.append((target, over_s))
        return orig(target, over_s, gen)
    z.ramp = ramp
    return a, dev, ramps


def test_fade_s_0_sets_the_volume_then_plays_at_once_and_title_is_shown():
    """Our own piano sound (owner, 22 Oct): no fade-out of what's playing, no fade-in, the volume first, then
    play_uri(uri, title=...); it reads back as the same playback, so confirm (and the room's settle) holds."""
    async def body():
        a, dev, ramps = titled()
        dev.state, dev._volume = "PLAYING", 50                    # the radio is on
        v = a.normalize("drawing-room.playback", {"uri": PIANO, "title": "Chopin", "fade_s": 0, "volume": 40})
        out = await a.apply({"drawing-room.playback": v}, {"over_s": 4.0})
        assert out.status == "ok" and ramps == []
        assert dev.events == [("volume", 40), ("play_uri", PIANO, "Chopin")] and dev.state == "PLAYING"
        got = (await a.read(["drawing-room.playback"]))["drawing-room.playback"].value
        assert got == v
        a.zones["drawing-room"].played = None                    # e.g. after a restart: only the address is known
        got = (await a.read(["drawing-room.playback"]))["drawing-room.playback"].value
        assert got == {"uri": PIANO} and a.equivalent(got, {"uri": PIANO, "title": "Chopin", "fade_s": 0})
        assert not a.equivalent(got, {"uri": PIANO + "x", "title": "Chopin"}) and not a.equivalent(got, v)
        assert (await a._confirm("drawing-room.playback", {"uri": PIANO, "title": "Chopin"})).status == "ok"
    asyncio.run(body())


def test_fade_s_sets_this_changes_fade_and_without_it_nothing_changes():
    async def body():
        a, dev, ramps = titled()
        dev.state, dev._volume = "PLAYING", 50
        out = await a.apply({"drawing-room.playback": {"uri": PIANO, "fade_s": 0.1}}, {"over_s": 4.0})
        assert out.status == "ok" and ramps == [(0, 0.1), (50, 0.1)]        # out and back in over fade_s
        assert ("play_uri", PIANO, "") in dev.events and dev._volume == 50
        ramps.clear()
        out = await a.apply({"drawing-room.playback": {"favourite": "BBC Radio 4"}}, {"over_s": 0.05})
        assert out.status == "ok" and ramps == [(0, 0.05), (50, 0.05)]       # no fade_s: the usual fade
    asyncio.run(body())


def test_fade_s_and_title_are_checked_and_worded():
    a, _ = adapter()
    n = a.normalize("drawing-room.playback", {"uri": PIANO, "title": "Chopin", "fade_s": 0, "volume": 40})
    assert n == {"uri": PIANO, "title": "Chopin", "fade_s": 0, "volume": 40}
    assert a.normalize("drawing-room.playback", {"favourite": "A", "fade_s": 1.5})["fade_s"] == 1.5
    for bad in [{"favourite": "A", "title": "x"}, {"uri": PIANO, "title": ""}, {"uri": PIANO, "title": 3},
                {"uri": PIANO, "fade_s": -1}, {"uri": PIANO, "fade_s": "0"}, {"uri": PIANO, "fade_s": True},
                {"uri": PIANO, "fade_s": float("nan")}, {"uri": PIANO, "fade_s": float("inf")}]:
        with pytest.raises(ValueError):
            a.normalize("drawing-room.playback", bad)
    assert a.words("drawing-room.playback", n) == "Play Chopin, at 40%, without a fade"
    assert a.words("drawing-room.playback", {"favourite": "Disco", "fade_s": 2}) == "Play Disco, fading over 2 s"
    assert a.words("drawing-room.playback", {"uri": PIANO}) == "Play a stream"
    assert a.show("drawing-room.playback", n) == "play Chopin"


def test_putting_back_music_a_mode_replaced_carries_on_from_its_track_and_position():
    """Normal (the house's own queue, track 7 at 2:34) → Disco (its playlist replaces the queue) → Normal: the queue,
    the track and the position come back (owner, 12 Nov: "resumes broadly from where it was"). Disco's own music,
    set afresh, starts at its top."""
    async def body():
        a, dev = adapter()
        house = [f"track-{i}" for i in range(250)]                # more than one get_queue batch
        dev.uri, dev.state, dev.queue, dev.index, dev.position = "x-rincon-queue:RINCON_1#0", "PLAYING", list(house), 6, "0:02:34"
        dev.play_mode = "SHUFFLE_NOREPEAT"
        stored = (await a.read(["drawing-room.playback"]))["drawing-room.playback"].value
        assert stored == {"uri": "x-rincon-queue:RINCON_1#0"}
        out = await a.apply({"drawing-room.playback": {"sonos_playlist": "Dinner"}})     # Disco: its own, afresh
        assert out.status == "ok" and dev.queue[-1].title == "Dinner" and dev.index == 0
        dev.play_mode = "NORMAL"
        out = await a.apply({"drawing-room.playback": stored}, {"put_back": ["drawing-room.playback"]})
        assert out.status == "ok", out
        assert dev.queue == house and dev.index == 6 and dev.seeks[-1] == "0:02:34" and dev.state == "PLAYING"
        assert dev.play_mode == "SHUFFLE_NOREPEAT"
        assert (await a.read(["drawing-room.playback"]))["drawing-room.playback"].value == stored
    asyncio.run(body())


def test_socos_calls_keep_their_connection_and_try_once_more_when_it_has_gone():
    import requests

    from room_service.adapters.sonos import _KeptAlive

    class Session:
        def __init__(self, fails):
            self.fails, self.calls = list(fails), []

        def post(self, url, **kw):
            self.calls.append(url)
            if self.fails:
                raise self.fails.pop(0)
            return "ok"

    s = Session([requests.exceptions.ConnectionError("reset")])
    assert _KeptAlive(requests, s).post("http://amp:1400/x", timeout=20) == "ok" and len(s.calls) == 2
    s = Session([requests.exceptions.ConnectTimeout("not there")])      # an absent player is not waited for twice
    with pytest.raises(requests.exceptions.ConnectTimeout):
        _KeptAlive(requests, s).post("http://amp:1400/x")
    assert len(s.calls) == 1
    s = Session([requests.exceptions.ConnectionError("reset")] * 2)     # ... and gone is gone
    with pytest.raises(requests.exceptions.ConnectionError):
        _KeptAlive(requests, s).post("http://amp:1400/x")
    assert _KeptAlive(requests, s).exceptions is requests.exceptions    # the rest of requests is SoCo's as before


def test_play_carries_on_with_what_is_queued():
    """Owner, 2 Dec: the Room page's Play (the pianist has the app, not the Sonos app): "playing" resumes the paused
    player, faded up to its volume, and reads back as whatever plays; a player that can't carry on says so."""
    async def body():
        a, dev = adapter()
        await a.apply({"drawing-room.playback": {"sonos_playlist": "Dinner"}}, {"over_s": 0.05})
        await a.apply({"drawing-room.playback": "paused"}, {"over_s": 0.05})
        assert dev.state == "PAUSED_PLAYBACK" and dev.volume == 61
        out = await a.apply({"drawing-room.playback": "playing"}, {"over_s": 0.05})
        assert out.status == "ok" and dev.state == "PLAYING" and dev.volume == 61
        assert a.equivalent("playing", {"sonos_playlist": "Dinner"}) and not a.equivalent("playing", "paused")
        assert a.normalize("drawing-room.playback", "playing") == "playing"
        assert a.words("drawing-room.playback", "playing") == "Playing"
        out = await a.apply({"drawing-room.playback": "playing"}, {"over_s": 0.05})      # already playing: no-op
        assert out.status == "ok" and dev.resumed == 1
        dev.pause()

        def refuse():
            raise RuntimeError("UPnP 701: transition not available")
        dev.play = refuse
        out = await a.apply({"drawing-room.playback": "playing"}, {"over_s": 0.05})
        assert out.status == "failed" and "choose a playlist" in out.detail and out.retry is False
        assert dev.volume == 61
    asyncio.run(body())


class _Player(FakeSoCo):
    """A player of the household for grouping: uid, name, its group (shared object), join/unjoin."""

    def __init__(self, name: str, uid: str) -> None:
        super().__init__("0.0.0.0")
        self.player_name, self.uid = name, uid
        self.delegated: list = []
        self.avTransport.DelegateGroupCoordinationTo = self._delegate

    def join(self, master) -> None:
        self.unjoin()
        g = master.group
        g.members.append(self)
        self.group = g

    def unjoin(self) -> None:
        g = self.group
        if len(g.members) > 1:
            g.members.remove(self)
            if g.coordinator is self:
                g.coordinator = g.members[0]
        self.group = SimpleNamespace(coordinator=self, members=[self])

    def _delegate(self, args) -> None:
        new = dict(args)["NewCoordinator"]
        g = self.group
        g.coordinator = next(m for m in g.members if m.uid == new)
        self.delegated.append(new)
        g.members.remove(self)
        self.group = SimpleNamespace(coordinator=self, members=[self])


def grouped_adapter():
    a, dev = adapter()
    lib, snug = _Player("Library", "RINCON_LIB"), _Player("Snug", "RINCON_SNUG")
    snug.join(lib)
    dev.all_zones = [dev, lib, snug]
    dev.join = lambda master: _Player.join(dev, master)
    dev.unjoin = lambda: _Player.unjoin(dev)
    dev.avTransport.DelegateGroupCoordinationTo = lambda args: _Player._delegate(dev, args)
    dev.delegated = []
    return a, dev, lib, snug


def test_the_drawing_room_joins_the_library_s_group_and_leaves_it_with_the_others_playing_on():
    """Owner, 3 Dec: Event's music "through all three as a group"; in Party the drawing room on its own while the
    snug and library keep the background playlist."""
    async def body():
        a, dev, lib, snug = grouped_adapter()
        r = await a.read(["drawing-room.group"])
        assert r["drawing-room.group"].value == "alone"
        out = await a.apply({"drawing-room.group": {"with": "Library"}})
        assert out.status == "ok" and dev.group is lib.group and lib.group.coordinator is lib
        assert (await a.read(["drawing-room.group"]))["drawing-room.group"].value == {"with": ["Library", "Snug"]}
        assert a.equivalent({"with": ["Library", "Snug"]}, {"with": "Library"})
        out = await a.apply({"drawing-room.group": "alone"})
        assert out.status == "ok" and dev.group.members == [dev] and lib.group.members == [lib, snug]
        # leading the group itself (grouped from the Sonos app, the drawing room first): the lead goes to another
        lib.join(dev); snug.join(dev)
        assert dev.group.coordinator is dev
        out = await a.apply({"drawing-room.group": "alone"})
        assert out.status == "ok" and dev.delegated == ["RINCON_LIB"] and lib.group.coordinator is lib
        assert snug in lib.group.members and dev.group.members == [dev]
        out = await a.apply({"drawing-room.group": {"with": "Nowhere"}})
        assert out.status == "failed" and out.retry is False
        schema = a.value_schema("drawing-room.group")
        assert schema["oneOf"][1]["properties"]["with"]["enum"] == ["Library", "Snug"]
        assert a.words("drawing-room.group", {"with": ["Library", "Snug"]}) == "With Library and Snug"
    asyncio.run(body())
