"""Karaoke on a Sonos (routes/karaoke/sonos_out.py): the driver against a simulated Sonos player."""
import pytest

from routes.karaoke import sonos_out
from routes.karaoke.store import LEAD_IN_S
from routes.karaoke.sonos_out import PAD_S, KaraokeSonos, SonosFault
from routes.karaoke.store import Store
from smsound import live_mix as LM


class Clock:
    """Monotonic time that moves a little at every read (the driver's settle loops always end)."""

    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        self.t += 0.001
        return self.t


class FakeSonos:
    """A Sonos player's transport: STOPPED / PLAYING / PAUSED_PLAYBACK / TRANSITIONING, RelTime in whole seconds."""

    def __init__(self, clock: Clock) -> None:
        self.clock, self.state, self.uri, self.pos, self.t0 = clock, "STOPPED", "", 0.0, None
        self.calls: list = []
        self.refuse_pause = 0                        # this many Pauses refused (701, as while TRANSITIONING)
        self.starts_late = False                     # Play leaves it TRANSITIONING (the test moves it on)

    def _now_pos(self) -> float:
        return self.clock.t - self.t0 if self.state == "PLAYING" else self.pos

    def load(self, uri, title):
        self.calls.append(("load", uri, title))
        self.uri, self.state, self.pos = uri, "STOPPED", 0.0

    def seek(self, s):
        self.calls.append(("seek", s))
        self.pos = float(s)
        if self.state == "PLAYING":
            self.t0 = self.clock.t - self.pos

    def play(self):
        self.calls.append(("play",))
        if self.starts_late:
            self.state = "TRANSITIONING"
            return
        self.t0, self.state = self.clock.t - self.pos, "PLAYING"

    def pause(self):
        self.calls.append(("pause",))
        if self.refuse_pause > 0 or self.state != "PLAYING":
            self.refuse_pause -= 1
            raise SonosFault("Pause", "701")
        self.pos, self.state = self._now_pos(), "PAUSED_PLAYBACK"

    def stop(self):
        self.calls.append(("stop",))
        self.state = "STOPPED"

    read_s = 0.0                                     # each read takes this long (a Sonos taking in a new file: 0.6-2.7 s)
    read_seq: list = []                              # ... or these, in turn
    sample_at = 0.5                                  # where in the call the position is read (0: as asked, 1: as answered)
    slow_answer_s = None                             # a call this slow or slower: its ANSWER was the slow leg (read as asked)
    reads = 0

    def read(self):
        t1 = self.clock.t
        dur = self.read_seq[self.reads % len(self.read_seq)] if self.read_seq else self.read_s
        self.reads += 1
        at = 0.0 if self.slow_answer_s is not None and dur >= self.slow_answer_s else self.sample_at
        self.clock.t += dur * at                     # the position is read somewhere inside the call
        pos = self._now_pos()
        self.clock.t += dur * (1.0 - at)
        return self.state, self.uri, int(pos), t1, self.clock.t

    def names(self):
        return [c[0] for c in self.calls]


class FakeRoomLive:
    """room_service's live-mix routes, in this process: specs published, gains set (as the route does)."""

    def __init__(self) -> None:
        self.specs: dict = {}
        self.gains: list = []
        self.up = True

    def publish(self, key, spec):
        if not self.up:
            return False
        self.specs[key] = dict(spec)
        return True

    def set_gain(self, key, gain):
        if not self.up or key not in self.specs:
            return False
        self.specs[key]["gain"] = gain
        self.gains.append((key, gain))
        return True


def _ready(st, title, secs, first_line=2.0):
    s = st.add_song({"kind": "text", "q": title})
    st.update_song(s["id"], status="ready", audio_s=secs,
                   lyrics={"kind": "synced", "lines": [{"start": first_line, "end": first_line + 2, "text": "fucking hell",
                                                        "words": [{"t0": 2.0, "t1": 2.4}, {"t0": 2.4, "t1": 2.8}]}]})
    return s["id"]


@pytest.fixture
def rig(tmp_path, monkeypatch):
    monkeypatch.setattr(sonos_out, "heard_ms", lambda zone: 0.0)
    monkeypatch.setattr(sonos_out, "cache_dir", lambda: tmp_path / "cache")
    songs = tmp_path / "songs"
    monkeypatch.setattr(sonos_out, "song_dir", lambda sid: songs / sid)
    st = Store(tmp_path / "state.json")
    clock = Clock()
    sonos = FakeSonos(clock)
    made: list = []
    room = {"switching": False}

    room_live = FakeRoomLive()

    def mixer(sid, urgent=True):                     # the stems decoded: a second of PCM each
        made.append((sid, urgent))
        inst, voc = sonos_out.stems_paths(sid)
        inst.parent.mkdir(parents=True, exist_ok=True)
        voc.write_bytes(b"\0" * 4 * 44100)
        inst.write_bytes(b"\0" * 4 * 44100)
        return inst

    d = KaraokeSonos(st, transport_factory=lambda zone: sonos, mixer=mixer, live=room_live, url_for=lambda k: f"http://lan/x/{k}.wav",
                     room_switching=lambda: room["switching"], mono=clock,
                     sleep=lambda s: setattr(clock, "t", clock.t + s))
    st.settings(output="sonos:living")

    def run(n=1, mix=True):
        for _ in range(n):
            if mix:
                while d._mixer.want:
                    d._mixer.run_once()
            d.step()
            clock.t += 0.11                          # past the read interval
    return st, d, sonos, clock, made, room, run


def _held(st):
    return bool(st.s["player"].get("held"))


def test_the_song_clock_waits_for_the_mix_and_the_mode_switch_then_follows_the_sonos(rig):
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    room["switching"] = True
    st.queue_add(sid)                                # idle add: it plays, with a lead-in (LEAD_IN_S less the first line's 2 s)
    lead = LEAD_IN_S - 2.0
    assert _held(st) and st.position() == pytest.approx(-lead)   # a whole second: where the Sonos is sent
    run(1, mix=False)                                # the mix isn't made yet: held, nothing sent
    assert sonos.calls == [] and _held(st)
    run(3)                                           # decoded, but the room is still switching: held
    assert made[0] == (sid, True) and sonos.calls == [] and _held(st)
    room["switching"] = False
    clock.t += 0.5                                   # the room's state is read every 0.5 s
    run(1)
    assert sonos.names() == ["load", "seek", "play"]
    seek = int(sonos_out.PAD_S - lead)               # the whole second: -lead s in the song, into the padded file
    assert sonos.calls[1] == ("seek", seek)
    assert sonos.calls[0][2] == "Karaoke: a"
    run(1)                                           # the Sonos reads PLAYING: still held (its position hasn't moved)
    assert _held(st)
    run(12)                                          # its position's first tick: anchored there
    played = clock.t - sonos.t0 - seek               # the fake Sonos's time since it started (the store's is real)
    assert not _held(st) and -lead + 1.0 - 0.15 <= st.position() <= -lead + played + 0.15


def test_slow_reads_still_anchor_within_seconds_then_tighten(rig):
    """29 Nov: while the Sonos took in a new file every read took 0.6-2.7 s and the RelTime jumped 2-3 s a read: no
    read pair bracketed a tick tightly, so the lyrics held 30 s while the song played."""
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    sonos.read_s = 1.2
    st.queue_add(sid)
    while "play" not in sonos.names():
        run(1)
    assert _held(st)
    t_play = clock.t
    while _held(st) and clock.t - t_play < 6:
        run(1)
    assert not _held(st) and clock.t - t_play < 6

    def off():                                       # where the driver has the file starting against the Sonos
        return d._play["t0"] - sonos.t0
    assert abs(off()) < 1.3
    sonos.read_s = 0.02                              # the file taken in: reads fast again
    for _ in range(40):
        run(1)
    assert abs(off()) < 0.2 and d._play["width"] <= sonos_out.EDGE_MAX_S


def test_slow_answers_mid_song_never_move_the_clock_off_the_room_but_a_real_stall_does(rig):
    """2 Dec (the song loopback's check, the room mic against the Sonos's own song): the room never moved, yet the
    clock was moved back mid-song by its slow reads (one song: in time at its start, -49 ms at 35 s on "edges8:53ms",
    -161 ms at 83 s on "edges1:70ms": the room ~200 ms ahead of the lyrics and the lights). Read twice a second, two
    reads' answers come close together only after a slow one, and that one's answer time is not when its position
    was read. A bracket is only what is sure: after the earlier read was ASKED, by the time this one ANSWERED."""
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 300.0)
    st.queue_add(sid)
    sonos.sample_at, sonos.slow_answer_s = 1.0, 0.15  # read as answered (the request is the slow leg), but now and
    sonos.read_seq = [0.03, 0.06, 0.02, 0.25, 0.045, 0.025, 0.07]   # then the answer is slow: read long before it
    for _ in range(120):                             # placed and anchored tightly at its start (fast reads)
        run(1)

    def off():                                       # the driver's file start against the Sonos's (+: the clock behind)
        return d._play["t0"] - sonos.t0
    assert abs(off()) < 0.03 and d._play["width"] <= sonos_out.EDGE_MAX_S
    sonos.read_seq = [0.45, 0.03, 0.2, 0.03, 0.63, 0.03]
    worst = 0.0
    for _ in range(900):                             # ~2 min of the song, read slowly now
        run(1)
        worst = max(worst, abs(off()))
    assert worst < 0.03
    sonos.t0 += 0.3                                  # the Sonos stalls 300 ms (the room hears the rest that much later)
    for _ in range(300):
        run(1)
    assert abs(off()) < 0.03


def test_pause_resume_and_seek_move_the_sonos_in_the_same_file(rig):
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(3)
    loads = sonos.names().count("load")
    st.control("pause")
    run(1)
    assert sonos.state == "PAUSED_PLAYBACK"
    st.control("resume")
    run(2)
    assert sonos.state == "PLAYING" and sonos.names().count("load") == loads     # no new file, no restart
    st.control("seek", pos_s=40.0)
    run(2)
    assert sonos.calls[-2:] == [("seek", 50), ("play",)] or ("seek", 50) in sonos.calls
    assert st.position() == pytest.approx(40.0, abs=0.5)
    assert sonos.names().count("load") == loads


def test_the_voice_switch_changes_the_live_mix_with_no_new_file_no_seek_and_no_hold(rig):
    """29 Nov (owner: "why doesn't it fade between them still? now it stops for several seconds"): a file per Voice
    level made each switch a new file on the Sonos (2-3 s of silence). One live mix: the switch is only a fade in it."""
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(20)
    assert not _held(st) and d._play["t0"] is not None
    calls, pos = len(sonos.calls), st.position()
    for g in (1.0, 0.25, 0.0):
        st.settings(guide=g)
        run(2)
    assert sonos.names()[calls:].count("load") == 0 and sonos.names()[calls:].count("seek") == 0
    assert sonos.state == "PLAYING" and not _held(st) and st.position() >= pos
    assert any(e["ev"] == "voice" for e in d.events)
    key = sonos_out.live_key(sid, False)                         # each change went to room_service as a gain
    assert [g for k, g in d._room_live.gains if k == key] == [1.0, 0.25, 0.0]


def test_the_song_is_published_to_room_service_as_a_spec_it_can_make(rig):
    st, d, sonos, clock, made, room, run = rig
    st.settings(guide=0.25)
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(3)
    key = sonos_out.live_key(sid, False)
    spec = d._room_live.specs[key]
    inst, voc = sonos_out.stems_paths(sid)
    assert key in sonos.uri and spec["inst"] == str(inst) and spec["voc"] == str(voc)
    assert spec["level"] == 1.0 and spec["gain"] == 0.25 and spec["pad_s"] == PAD_S and spec["mutes"] == []
    mix = LM.StemsMix.from_spec(spec)                            # what room_service builds from it
    assert mix is not None and mix.frames == int(PAD_S * LM.RATE) + 44100 and mix.target() == 0.25


def test_room_service_down_holds_the_song_then_it_plays_once_room_service_is_back(rig):
    st, d, sonos, clock, made, room, run = rig
    d._room_live.up = False
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(5)
    assert sonos.calls == [] and _held(st) and "room_service" in (d.error or "")
    d._room_live.up = True
    clock.t += sonos_out.PUBLISH_RETRY_S
    run(3)
    assert sonos.names()[:3] == ["load", "seek", "play"]


def test_a_mix_room_service_lost_is_published_again(rig):
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(20)
    key = sonos_out.live_key(sid, False)
    d._room_live.specs.clear()                                   # room_service restarted with no state dir
    st.settings(guide=1.0)
    run(1)                                                       # its gain is refused: forgotten here too
    assert key not in d._published
    st.control("seek", pos_s=30.0)
    run(3)
    assert d._room_live.specs[key]["gain"] == 1.0 and sonos.state == "PLAYING"
    clock.t += sonos_out.REPUBLISH_S + 1                         # and every REPUBLISH_S while it is wanted
    n = len(d._room_live.specs)
    d._room_live.specs.clear()
    st.control("seek", pos_s=40.0)
    run(3)
    assert len(d._room_live.specs) == n


def test_the_background_musics_spec_is_quiet_faded_in_and_keeps_its_vocal(rig):
    st, d, sonos, clock, made, room, run = rig
    d._in_karaoke = lambda: True
    a = _ready(st, "a", 100.0)
    st.queue_add(a)
    run(3)
    st.control("stop")
    run(3)
    spec = d._room_live.specs[sonos_out.live_key(a, False, sonos_out.BG_LEVEL)]
    assert spec["level"] == sonos_out.BG_LEVEL and spec["fade_in_s"] == sonos_out.BG_FADE_IN_S and spec["gain"] == 1.0
    st.settings(guide=0.0)                                       # the Voice switch leaves the background alone
    run(2)
    assert spec["gain"] == 1.0


def test_the_live_mix_fades_the_vocal_to_a_new_level_and_mutes_childs_words():
    import numpy as np
    rate = 1000
    n = 5 * rate
    inst = np.zeros((n, 2), dtype="<i2")
    voc = np.full((n, 2), 10000, dtype="<i2")
    g = {"v": 0.0}
    mix = LM.StemsMix(inst, voc, lambda: g["v"], [[3.0, 3.5]], rate=rate, pad_s=PAD_S, voice_fade_s=sonos_out.VOICE_FADE_S)
    pad = int(PAD_S * rate)
    assert mix.frames == pad + n
    read = mix.reader()
    assert np.abs(read(0, pad)).max() == 0                       # the pad: silence
    assert np.abs(read(pad, rate)).max() == 0                    # guide 0: no vocal
    g["v"] = 1.0
    a = read(pad + rate, rate)[:, 0].astype(float)               # faded up over VOICE_FADE_S, not a step
    k = int(sonos_out.VOICE_FADE_S * rate)
    assert a[0] < 100 and 4000 < a[k // 2] < 6000 and a[k + 5] == 10000
    b = read(pad + 3 * rate, rate)[:, 0]                         # the muted word (3.0-3.5 s): out
    assert b[: rate // 2].max() == 0 and b[rate // 2 + 5:].min() == 10000
    bg = LM.StemsMix(np.full((n, 2), 10000, dtype="<i2"), None, 1.0, [], level=0.5, rate=rate, pad_s=PAD_S, fade_in_s=4.0)
    c = bg.reader()(pad, n)[:, 0].astype(float)                  # the background: faded in, then at its level
    assert c[0] == 0 and c[-1] == 5000


def test_the_live_wav_header_and_ranges_are_exact():
    import struct

    import numpy as np
    from smsound import live_mix as LM
    rate, n = 1000, 3000
    src = LM.StemsMix(np.arange(n * 2, dtype="<i2").reshape(n, 2) % 100, None, 0.0, [], rate=rate)
    read = src.reader()
    whole = LM.read_bytes(src, read, 0, LM.size_b(src))
    assert len(whole) == LM.size_b(src) and whole[:4] == b"RIFF" and whole[8:12] == b"WAVE"
    assert struct.unpack("<I", whole[24:28])[0] == rate and struct.unpack("<I", whole[40:44])[0] == src.frames * 4
    for start, m in ((44, 400), (1001, 37), (40, 10), (LM.size_b(src) - 7, 7)):   # any byte range, mid-frame too
        assert LM.read_bytes(src, src.reader(), start, m) == whole[start:start + m]


def test_a_refused_pause_is_sent_again_and_a_stuck_one_becomes_a_stop(rig):
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(3)
    sonos.refuse_pause = 1
    st.control("pause")
    run(1)
    assert sonos.state == "PAUSED_PLAYBACK" and sonos.names().count("pause") == 2
    st.control("resume")
    run(2)
    sonos.refuse_pause = 99
    st.control("stop")
    run(1)
    assert sonos.state == "STOPPED" and sonos.names()[-1] == "stop"


def test_the_sonos_paused_from_elsewhere_pauses_karaoke(rig):
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(3)
    sonos.pos, sonos.state = sonos._now_pos(), "PAUSED_PLAYBACK"          # the Sonos app's pause
    for _ in range(25):
        run(1)
    assert st.s["player"]["state"] == "paused" and "elsewhere" in (d.error or "")


def test_a_sonos_that_never_starts_lets_the_lyrics_run_and_says_so(rig):
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    sonos.starts_late = True
    st.queue_add(sid)
    run(3)
    assert _held(st)
    clock.t += sonos_out.START_S + 1
    run(1)
    assert not _held(st) and "didn't start" in (d.error or "")


def test_muted_pauses_the_sonos_and_unmuted_places_it_where_the_song_is(rig):
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(3)
    st.settings(muted=True)
    run(1)
    assert sonos.state == "PAUSED_PLAYBACK"
    st.control("seek", pos_s=40.0)                   # muted: the clock runs on, the Sonos stays quiet
    run(1)
    assert sonos.state == "PAUSED_PLAYBACK"
    st.settings(muted=False)
    run(1)
    # the clock ran on: the Sonos starts a second ahead (the seek's own start), the lyrics not held
    assert sonos.state == "PLAYING" and sonos.calls[-2] == ("seek", 52) and not _held(st)


def test_another_output_pauses_the_sonos(rig, monkeypatch):
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(3)
    st.settings(output="none")
    run(1)
    assert sonos.state == "PAUSED_PLAYBACK"


def test_leaving_karaoke_never_pauses_music_the_next_mode_already_put_back(rig):
    """2 Dec: Karaoke -> Party puts Party's playlist back on the Sonos (the mode's put-back); the driver, seeing the
    player stopped a moment later, paused it (it paused whatever played while its own song had been on)."""
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(3)
    assert sonos.state == "PLAYING" and d._ours
    sonos.load("x-rincon-cpcontainer:party-playlist", "Party"); sonos.play()   # the room's put-back, first
    st.control("stop", by="mode")
    run(2)
    assert sonos.state == "PLAYING" and sonos.uri == "x-rincon-cpcontainer:party-playlist"
    assert "pause" not in sonos.names()


def test_decode_stems_makes_pcm_once_named_by_the_stems(tmp_path, monkeypatch):
    import subprocess

    import numpy as np
    d = tmp_path / "song"
    d.mkdir()
    for name, f in (("instrumental", 220), ("vocals", 880)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={f}:duration=2",
                        "-c:a", "aac", str(d / f"{name}.m4a")], check=True)
    monkeypatch.setattr(sonos_out, "song_dir", lambda sid: d)
    inst = sonos_out.decode_stems("k1", folder=tmp_path / "cache")
    a = sonos_out._pcm(inst)
    assert a is not None and a.shape[1] == 2 and abs(len(a) / 44100 - 2.0) < 0.1
    assert sonos_out._pcm(sonos_out.stems_paths("k1", tmp_path / "cache")[1]) is not None
    m = inst.stat().st_mtime_ns
    assert sonos_out.decode_stems("k1", folder=tmp_path / "cache") == inst and np.asarray(a).any()
    assert inst.stat().st_mtime_ns >= m                          # made once (touched)


def test_in_karaoke_with_nothing_on_the_next_song_is_preloaded_then_play_needs_no_new_file(rig):
    st, d, sonos, clock, made, room, run = rig
    d._in_karaoke = lambda: True
    st.queue_add(_ready(st, "a", 100.0))             # plays at once (an idle add); b waits; stopped: b is to come
    sid = _ready(st, "b", 100.0)
    st.queue_add(sid)
    st.control("stop")
    run(1)
    assert st.s["player"]["state"] == "stopped" and [e["song_id"] for e in st.to_come()][:1] == [sid]
    run(3)
    assert sonos.names()[:3] == ["load", "seek", "play"] and sonos.calls[1] == ("seek", 0)
    for _ in range(15):                              # the pad plays until the position moves: then paused
        run(1)
    assert sonos.state == "PAUSED_PLAYBACK"
    loads = sonos.names().count("load")
    st.play()
    run(3)
    assert sonos.state == "PLAYING" and sonos.names().count("load") == loads     # the file it already has


def test_in_karaoke_with_nothing_chosen_the_background_music_plays_quietly_one_song_after_another(rig):
    st, d, sonos, clock, made, room, run = rig
    d._in_karaoke = lambda: True
    a, b, c = _ready(st, "a", 100.0), _ready(st, "b", 60.0), _ready(st, "c", 60.0)
    st.queue_add(a)                                  # sung: it is the background's first song
    run(3)
    st.control("stop")
    run(3)
    bg_a = sonos_out.live_key(a, False, sonos_out.BG_LEVEL)
    assert sonos.state == "PLAYING" and bg_a in sonos.uri
    assert sonos.calls[-2] == ("seek", int(sonos_out.PAD_S) - 1)
    loads = sonos.names().count("load")
    for _ in range(110):                             # past its end: the Sonos stops by itself, the next one starts
        clock.t += 1.0
        if sonos.state == "PLAYING" and sonos._now_pos() >= 100 + sonos_out.PAD_S:
            sonos.state, sonos.pos = "STOPPED", 0.0
        run(1)
    assert sonos.names().count("load") == loads + 1 and sonos.state == "PLAYING" and bg_a not in sonos.uri
    prep = st.add_song({"kind": "text", "q": "still being made"})["id"]
    st.queue_add(prep)                               # a song still being prepared: the music plays on
    run(3)
    assert sonos.state == "PLAYING" and bg_a not in sonos.uri and sonos.names().count("load") == loads + 1
    st.queue_add(b)                                  # a song: its own (full) file replaces the music
    run(4)
    assert sonos_out.live_key(b, False) in sonos.uri


def test_the_background_music_never_plays_over_someone_elses_music_or_outside_karaoke(rig):
    st, d, sonos, clock, made, room, run = rig
    a = _ready(st, "a", 100.0)
    st.queue_add(a)
    run(3)
    st.control("stop")
    run(3)
    assert sonos.state != "PLAYING"                  # not in a karaoke mode: quiet
    d._in_karaoke = lambda: True
    sonos.uri, sonos.state, sonos.t0 = "x-sonos-spotify:theirs", "PLAYING", clock.t
    run(5)
    assert sonos.uri == "x-sonos-spotify:theirs" and sonos.state == "PLAYING"


class _EndedFile(FakeSonos):
    """A Sonos whose foreign file is over: a Play on it leaves it STOPPED (a calibration's chirps, played out)."""

    def play(self):
        if self.uri.startswith("x-ended:"):
            self.calls.append(("play",))
            self.state = "STOPPED"
            return
        super().play()


@pytest.mark.parametrize("flagged", [True, False])
def test_after_a_calibration_puts_its_file_on_the_song_resumes_on_ours(rig, flagged):
    """29 Nov: a failed calibration left its chirps on the Sonos; the resume sought and played in them (STOPPED, again
    and again) because the driver still thought it had the song's file."""
    st, d, sonos, clock, made, room, run = rig
    sonos.__class__ = _EndedFile
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(3)
    ours = sonos.uri
    st.control("pause")                              # the calibration's before hook
    run(1)
    if flagged:
        st.set_calibration({"state": "running"})
        run(1)
    sonos.load("x-ended:chirps", "calibration")      # its file, played and stopped
    sonos.state = "STOPPED"
    st.set_calibration({"state": "failed"})
    st.control("resume")
    for _ in range(60):
        run(1)
    assert sonos.uri == ours and sonos.state == "PLAYING"
