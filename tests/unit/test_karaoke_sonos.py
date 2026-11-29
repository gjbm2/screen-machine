"""Karaoke on a Sonos (routes/karaoke/sonos_out.py): the driver against a simulated Sonos player."""
import pytest

from routes.karaoke import sonos_out
from routes.karaoke.sonos_out import PAD_S, KaraokeSonos, SonosFault
from routes.karaoke.store import Store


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

    def read(self):
        t1 = self.clock.t
        self.clock.t += self.read_s / 2              # the position is read somewhere inside the call
        pos = self._now_pos()
        self.clock.t += self.read_s / 2
        return self.state, self.uri, int(pos), t1, self.clock.t

    def names(self):
        return [c[0] for c in self.calls]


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
    st = Store(tmp_path / "state.json")
    clock = Clock()
    sonos = FakeSonos(clock)
    made: list = []
    room = {"switching": False}

    def mixer(sid, guide, mutes, level=1.0, urgent=True):
        made.append((sid, guide, mutes, urgent))
        p = tmp_path / "cache" / f"{sonos_out.mix_key(sid, guide, mutes, level)}.flac"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"fLaC")
        return p

    d = KaraokeSonos(st, transport_factory=lambda zone: sonos, mixer=mixer, url_for=lambda k: f"http://lan/x/{k}.flac",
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
    st.queue_add(sid)                                # idle add: it plays, with a lead-in (first line at 2 s: 6 s)
    assert _held(st) and st.position() == pytest.approx(-6.0)   # a whole second: where the Sonos is sent
    run(1, mix=False)                                # the mix isn't made yet: held, nothing sent
    assert sonos.calls == [] and _held(st)
    run(3)                                           # made, but the room is still switching: held
    assert made[0][:2] == (sid, 0.0) and made[0][3] is True and sonos.calls == [] and _held(st)
    room["switching"] = False
    clock.t += 0.5                                   # the room's state is read every 0.5 s
    run(1)
    assert sonos.names() == ["load", "seek", "play"]
    assert sonos.calls[1] == ("seek", 4)            # the whole second: -6 s in the song = 4 s into the padded file
    assert sonos.calls[0][2] == "Karaoke: a"
    run(1)                                           # the Sonos reads PLAYING: still held (its position hasn't moved)
    assert _held(st)
    run(12)                                          # its position's first tick: anchored there
    played = clock.t - sonos.t0 - 4                  # the fake Sonos's time since it started (the store's is real)
    assert not _held(st) and -5.0 - 0.15 <= st.position() <= -6.0 + played + 0.15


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


def test_the_voice_switch_is_a_mix_made_ahead_loaded_where_the_song_is(rig):
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(3)
    assert {m[1] for m in made} == {0.0, 0.25, 1.0}  # the other guide levels made ahead
    st.control("seek", pos_s=30.0)
    run(2)
    st.settings(guide=1.0)
    run(2)
    assert sonos.calls[-3][0] == "load" and sonos_out.mix_key(sid, 1.0, []) in sonos.calls[-3][1]
    assert sonos.calls[-2][0] == "seek" and 39 <= sonos.calls[-2][1] <= 41
    assert sonos.state == "PLAYING"


def test_a_voice_switch_while_the_song_runs_never_holds_or_rewinds_the_lyrics(rig):
    """29 Nov: the Voice switch held the clock while the new file loaded: the song went back ~3.5 s each time."""
    st, d, sonos, clock, made, room, run = rig
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    run(20)
    assert not _held(st) and d._play["t0"] is not None
    pos = st.position()
    st.settings(guide=1.0)
    run(1)
    assert sonos.calls[-3][0] == "load" and sonos_out.mix_key(sid, 1.0, []) in sonos.calls[-3][1]
    assert sonos.calls[-2] == ("seek", __import__("math").ceil(pos + PAD_S + sonos_out.NEW_FILE_LEAD_S))
    assert not _held(st) and st.position() >= pos
    run(15)
    assert not _held(st) and abs(d._play["t0"] - sonos.t0) < 0.2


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


def test_make_mix_pads_the_song_and_mixes_the_vocal_with_mutes(tmp_path, monkeypatch):
    import subprocess

    import numpy as np
    import soundfile as sf
    d = tmp_path / "song"
    d.mkdir()
    for name, f in (("instrumental", 220), ("vocals", 880)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={f}:duration=4",
                        "-c:a", "aac", str(d / f"{name}.m4a")], check=True)
    monkeypatch.setattr(sonos_out, "song_dir", lambda sid: d)
    out = sonos_out.make_mix("k1", 1.0, [[2.0, 2.5]], folder=tmp_path / "cache")
    assert out.suffix == ".flac" and len(out.stem) == 32
    info = sf.info(str(out))
    assert info.samplerate == 48000 and info.subtype == "PCM_16"
    a, sr = sf.read(str(out))
    assert abs(len(a) / sr - (4.0 + PAD_S)) < 0.15             # the whole song, after the pad
    seg = lambda t0, t1: np.abs(a[int((t0 + PAD_S) * sr):int((t1 + PAD_S) * sr), 0]).max()
    assert np.abs(a[: int((PAD_S - 0.1) * sr)]).max() < 1e-3     # the pad is silent
    assert seg(2.1, 2.4) < seg(1.2, 1.8) * 0.8                  # the vocal is out over the muted word
    raw, i, kinds = out.read_bytes(), 4, []
    while True:                                                  # a seek table (Sonos seeks with one Range request)
        kinds.append(raw[i] & 0x7F)
        n = int.from_bytes(raw[i + 1:i + 4], "big")
        if kinds[-1] == 3:
            assert n // 18 >= 13                                 # a point a second, pad included
        if raw[i] & 0x80:
            break
        i += 4 + n
    assert 3 in kinds
    assert sonos_out.make_mix("k1", 1.0, [[2.0, 2.5]], folder=tmp_path / "cache") == out   # made once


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
    bg_a = sonos_out.mix_key(a, 1.0, [], sonos_out.BG_LEVEL)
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
    assert sonos_out.mix_key(b, 0.0, []) in sonos.uri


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
