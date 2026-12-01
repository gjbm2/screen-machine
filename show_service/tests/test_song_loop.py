"""song_loop.py: the karaoke song itself as the show's hearing (docs/KARAOKE.md "Lights follow the song"): the feed's
loop_state (the setting, the heard position per output, silence when the room is silent), the loop's blocks (timed to
the output's delay, contiguous, pause / seek / stop), the health it shows, and through a real Show and the real DSP:
the gate opens on the song with a silent mic."""
from __future__ import annotations

import numpy as np
import pytest

from show_service import __main__ as main_mod
from show_service import config, contract, dsp
from show_service import karaoke_feed as K
from show_service import song_loop as SL

FS = SL.FS
TICK = 0.01


class Clock:
    def __init__(self, t: float = 1000.0) -> None:
        self.t = t


def reply(state="playing", pos=10.0, at=1000.0, song="k1", follow="song", output="screen:north", delay_ms=0,
          guide=1.0, muted=False, held=False, source="karaoke", up_next=None):
    p = {"state": state, "pos_s": pos, "at": at, "song_id": song, "qid": "q1", "rev": 1}
    if held:
        p["held"] = True
    return {"now": at, "source": source if song else None, "player": p,
            "song": {"id": song, "title": "Happy", "artist": "Pharrell Williams", "audio_s": 200.0} if song else None,
            "settings": {"lights_follow": follow, "output": output, "audio_delay_ms": delay_ms, "guide": guide,
                         "muted": muted},
            "up_next": {"id": up_next, "title": "Next"} if up_next else None}


def make_feed(c: Clock, rs: list) -> K.KaraokeFeed:
    f = K.KaraokeFeed("http://127.0.0.1:5000/", fetch=lambda url: rs[0], clock=lambda: c.t, mono=lambda: c.t)
    f.poll_once()
    return f


def ramp_song(seconds: float = 30.0) -> SL.SongAudio:
    """A backing track whose sample i is worth (i % 20000) / 32768: a block says exactly where in the song it is."""
    n = int(seconds * FS)
    return SL.SongAudio.from_arrays((np.arange(n) % 20000).astype(np.int16), None, FS, chunk=50000)


def idx_of(pcm: np.ndarray) -> np.ndarray:
    return np.rint(pcm.astype(np.float64) * 32768.0).astype(np.int64)


def make_loop(c: Clock, rs: list, songs: dict | None = None) -> tuple[SL.SongLoop, K.KaraokeFeed]:
    f = make_feed(c, rs)
    songs = songs if songs is not None else {"k1": ramp_song()}
    lp = SL.SongLoop(f, load=lambda sid, stop=None: songs.get(sid), sig=lambda sid: None, mono=lambda: c.t)
    lp.load_step()
    return lp, f


def run(lp: SL.SongLoop, c: Clock, seconds: float) -> list:
    """show-rx's ticks for ``seconds`` (the feed reads Flask once a second, as its own thread does)."""
    out = []
    for i in range(int(round(seconds / TICK))):
        c.t += TICK
        if i % 100 == 99:
            lp._feed.poll_once()
        b = lp.tick(c.t)
        if b is not None:
            out.append(b)
    return out


# -- the feed: the setting, and where the room hears the song ----------------------------------------------------------

def test_the_room_is_the_default_and_the_setting_alone_turns_the_loopback_on():
    c = Clock()
    rs = [reply(follow="room")]
    f = make_feed(c, rs)
    assert f.loop_state(c.t) is None and f.loop_wants() == (False, [])
    rs[0] = reply()
    rs[0]["settings"].pop("lights_follow")                      # a Flask from before the setting: the room
    f.poll_once()
    assert f.loop_state(c.t) is None and f.loop_wants() == (False, [])
    rs[0] = reply(up_next="k2")
    f.poll_once()
    assert f.loop_wants() == (True, ["k1", "k2"])               # the song on, then the one to come (decoded ahead)
    assert f.loop_state(c.t) == {"sid": "k1", "pos_s": pytest.approx(10.0), "guide": 1.0}


def test_the_position_is_what_the_room_hears_by_the_selected_outputs_delay():
    c = Clock()
    rs = [reply(pos=10.0, delay_ms=250)]                         # a screen's speakers: heard 250 ms after the clock
    f = make_feed(c, rs)
    c.t += 2.0
    assert f.loop_state(c.t)["pos_s"] == pytest.approx(12.0 - 0.25)
    rs[0] = reply(pos=10.0, at=c.t, output="sonos:drawing-room", delay_ms=0)   # a Sonos: its clock is the room's
    f.poll_once()
    c.t += 1.0
    assert f.loop_state(c.t)["pos_s"] == pytest.approx(11.0)
    rs[0] = reply(pos=-6.0, at=c.t)                              # the lead-in: before the song's first sample
    f.poll_once()
    assert f.loop_state(c.t)["pos_s"] == pytest.approx(-6.0)


def test_silence_whenever_the_room_hears_nothing_of_the_song():
    c = Clock()
    rs = [reply(state="paused")]
    f = make_feed(c, rs)
    assert f.loop_state(c.t) == {"sid": "k1", "pos_s": None, "guide": 1.0}          # paused: on, silent
    for r in (reply(muted=True), reply(output="none"),
              reply(at=c.t + 3600.0, held=True, output="sonos:drawing-room")):     # a Sonos still being sent there
        rs[0] = r
        f.poll_once()
        assert f.loop_state(c.t) == {"sid": "k1", "pos_s": None, "guide": 1.0}
    for r in (reply(state="stopped", song=None),                                    # Stop, the music between songs
              reply(source="sonos:drawing-room")):                                  # a Sonos track isn't karaoke's
        rs[0] = r
        f.poll_once()
        assert f.loop_state(c.t) is None
    assert f.loop_wants() == (True, [])
    c.t += K.STALE_S + 1.0                                        # Flask not answering: the room
    assert f.loop_state(c.t) is None and f.loop_wants() == (False, [])


# -- the loop's blocks -------------------------------------------------------------------------------------------------

def test_blocks_are_the_song_where_the_room_hears_it_contiguous_in_time_and_in_the_song():
    c = Clock()
    lp, _f = make_loop(c, [reply(pos=10.0)])
    blocks = run(lp, c, 0.5)
    assert lp.on_air and len(blocks) >= 48
    n0, t0, pcm, flags = blocks[0]
    assert n0 == 0 and flags == contract.AUDIO_SEGMENT and pcm.dtype == np.float32 and pcm.ndim == 1
    n_next, t_next, i_next = 0, t0, None
    for n0, t0, pcm, flags in blocks:
        assert n0 == n_next and t0 == pytest.approx(t_next, abs=1e-9)             # no gap, no overlap
        idx = idx_of(pcm)
        # sample k sounds at t0 + k / fs; the room hears song time 10 + (t - 1000) then: that sample of the file
        want = int(round((10.0 + (t0 - 1000.0)) * FS))
        assert abs(int(idx[0]) - want % 20000) <= 1
        if i_next is not None:
            assert idx[0] == i_next % 20000 and not flags                         # sample-exact across blocks
        assert np.array_equal(np.diff(idx) % 20000, np.ones(len(idx) - 1, np.int64))
        n_next, t_next, i_next = n0 + len(pcm), t0 + len(pcm) / FS, int(idx[0]) + len(pcm)


def test_a_delayed_output_is_heard_later_by_exactly_its_delay():
    click = np.zeros(20 * FS, np.int16)
    click[10 * FS] = 20000                                       # one click, 10 s into the song

    def click_at(delay_ms: int) -> float:
        """The host time at which the click is in the loopback (sample k of a block sounds at t0 + k / fs)."""
        c = Clock()
        lp, _f = make_loop(c, [reply(pos=9.5, delay_ms=delay_ms)], {"k1": SL.SongAudio.from_arrays(click, None, FS)})
        for _n0, t0, pcm, _flags in run(lp, c, 1.5):
            hit = np.nonzero(pcm)[0]
            if len(hit):
                return t0 + hit[0] / FS
        raise AssertionError("never played")
    assert click_at(0) == pytest.approx(1000.5, abs=2 / FS)      # the player's clock says 10 s at 1000.5: heard then
    assert click_at(300) == pytest.approx(1000.8, abs=2 / FS)    # a TV or speaker 300 ms late: the pulse 300 ms later


def test_the_lead_in_a_pause_and_the_end_are_silence_and_a_seek_jumps_as_a_splice():
    c = Clock()
    rs = [reply(pos=-0.2)]
    lp, f = make_loop(c, rs)
    blocks = run(lp, c, 0.4)
    pcm = np.concatenate([b[2] for b in blocks])
    t0 = blocks[0][1]
    zero_until = int(round((1000.2 - t0) * FS))                  # the song's first sample is heard at 1000.2
    assert not pcm[:zero_until - 2].any() and pcm[zero_until + 2:].any()
    assert abs(int(idx_of(pcm)[zero_until + 100]) - 100) <= 1
    # pause: still on air (the room is silent, so is the show's hearing), zeros
    rs[0] = reply(state="paused", pos=0.2)
    f.poll_once()
    blocks = run(lp, c, 0.2)
    assert lp.on_air and blocks and not any(b[2].any() for b in blocks) and not any(b[3] for b in blocks)
    # resume, then a seek (Flask's clock moves 5 s on): the song from there, the first block a splice
    rs[0] = reply(pos=0.2, at=c.t)
    f.poll_once()
    assert run(lp, c, 0.1)[-1][2].any()
    rs[0] = reply(pos=5.2, at=c.t)
    f.poll_once()
    blocks = run(lp, c, 0.1)
    assert blocks[0][3] == contract.AUDIO_RESUME and not any(b[3] for b in blocks[1:]) and lp.jumps == 1
    assert abs(int(idx_of(blocks[0][2])[0]) - int(round(5.2 * FS)) % 20000) <= 480 + 1
    # past the song's end (30 s): silence, still on air until the player says it is over
    rs[0] = reply(pos=31.0, at=c.t)
    f.poll_once()
    assert not any(b[2].any() for b in run(lp, c, 0.1)) and lp.on_air


def test_a_small_move_of_the_clock_is_walked_off_a_sample_a_block_without_a_splice():
    c = Clock()
    rs = [reply(pos=10.0)]
    lp, f = make_loop(c, rs)
    a = run(lp, c, 0.1)
    assert lp.nudges == 0
    rs[0] = reply(pos=10.0 + 0.1 + 0.012, at=c.t)               # the clock moved 12 ms on (576 samples): under TOL_S
    f.poll_once()
    t_move = c.t
    b = run(lp, c, 0.1)
    last = idx_of(a[-1][2])
    assert idx_of(b[0][2])[0] == (int(last[-1]) + 2) % 20000    # one sample skipped: no jump, no flag
    assert not any(x[3] for x in b) and lp.jumps == 0
    b = run(lp, c, 7.0)                                          # ~576 blocks later it is on the clock, and stays
    n0, t0, pcm, flags = b[-1]
    want = int(round((10.112 + (t0 - t_move)) * FS))
    assert abs(int(idx_of(pcm)[0]) - want % 20000) <= SL.DEAD_N + 1 and lp.jumps == 0
    assert 576 - SL.DEAD_N - 2 <= lp.nudges <= 576 + 2


def test_stop_and_the_setting_leave_the_air_and_the_room_is_heard_again():
    c = Clock()
    rs = [reply()]
    lp, f = make_loop(c, rs)
    assert run(lp, c, 0.05) and lp.on_air and not lp.took_over()
    rs[0] = reply(state="stopped", song=None)
    f.poll_once()
    assert run(lp, c, 0.05) == [] and not lp.on_air
    assert lp.took_over() is True and lp.took_over() is False    # once: the room's next block starts a segment
    lp.load_step()
    assert lp.info()["ready"] == []                              # nothing on, nothing to come: the audio is let go
    rs[0] = reply()
    f.poll_once()
    assert run(lp, c, 0.05) == []                                # its audio isn't ready: the room meanwhile
    lp.load_step()
    blocks = run(lp, c, 0.05)
    assert lp.on_air and blocks[0][3] == contract.AUDIO_SEGMENT
    rs[0] = reply(follow="room")
    f.poll_once()
    assert run(lp, c, 0.05) == [] and not lp.on_air and lp.info()["setting"] == "room"


def test_show_rx_stalled_is_a_new_segment_not_a_burst_and_a_short_stall_catches_up():
    c = Clock()
    lp, _f = make_loop(c, [reply()])
    run(lp, c, 0.05)
    c.t += 0.2                                                   # 200 ms without a tick
    n0, t0, pcm, flags = lp.tick(c.t)
    assert len(pcm) == SL.BLOCK_MAX_N and not flags              # one block's most, the rest on the next ticks
    got = len(pcm) + sum(len(b[2]) for b in run(lp, c, 0.05))
    assert got == pytest.approx((0.2 + 0.05) * FS, abs=SL.MIN_N + 1)
    c.t += 2.0
    n0, t0, pcm, flags = lp.tick(c.t)
    assert flags == contract.AUDIO_SEGMENT and len(pcm) <= SL.TICK_N and t0 == pytest.approx(c.t - 0.01, abs=1e-3)


def test_a_block_that_fails_leaves_the_air_so_the_room_is_heard_and_tries_again_later():
    c = Clock()

    class Bad(SL.SongAudio):
        def mix(self, i0, n, g0, g1):
            raise RuntimeError("bad audio")
    bad = Bad([np.zeros(FS, np.int16)])
    songs = {"k1": bad}
    lp, f = make_loop(c, [reply()], songs)
    assert run(lp, c, 0.05) == [] and not lp.on_air and lp.errors == 1   # one try, then the room
    assert lp.took_over() is True
    songs["k1"] = ramp_song()
    lp._audio = {"k1": songs["k1"]}
    assert run(lp, c, 1.0) == [] and lp.errors == 1                      # not hammering: the room meanwhile
    c.t += SL.BROKEN_S
    f.poll_once()
    assert run(lp, c, 0.05) and lp.on_air


def test_the_levels_feed_gets_the_loopback_under_its_name_only_while_someone_asks():
    c = Clock()
    lp, _f = make_loop(c, [reply()])
    blk = run(lp, c, 0.05)[-1]

    class Levels:
        watched: frozenset = frozenset()

        def __init__(self) -> None:
            self.got: list = []

        def push(self, stream, counter, peak, t_cap_ns, arrival_s, pcm=None, sr=None, active=True, k_s=None):
            self.got.append((stream, counter, peak, t_cap_ns, arrival_s, len(pcm), sr, active, k_s))
    lv = Levels()
    lp.to_levels(lv, blk, c.t)
    assert lv.got == []                                          # nobody named it: nothing (the default tap is the room's)
    lv.watched = frozenset({SL.SONG_STREAM})
    lp.to_levels(lv, blk, c.t)
    stream, counter, peak, t_cap, arrival, n, sr, active, k = lv.got[0]
    assert (stream, t_cap, arrival, n, sr, active) == (SL.SONG_STREAM, None, c.t, len(blk[2]), FS, False)
    assert counter == lp.blocks and 0.0 < peak <= 1.0
    assert k == pytest.approx(blk[1] + (len(blk[2]) - 1) / FS)   # the host time of its last sample, as a mic's "k"


def test_the_voice_level_is_mixed_in_and_fades_to_a_new_one():
    c = Clock()
    n = 20 * FS
    song = SL.SongAudio.from_arrays(np.full(n, 0.25), np.full(n, 0.5), FS)
    rs = [reply(guide=0.0)]
    lp, f = make_loop(c, rs, {"k1": song})
    assert run(lp, c, 0.05)[-1][2][-1] == pytest.approx(0.25, abs=1e-3)           # the backing track alone
    rs[0] = reply(guide=1.0, pos=10.05, at=c.t)
    f.poll_once()
    half = run(lp, c, SL.VOICE_FADE_S / 2)[-1][2][-1]
    assert 0.25 + 0.5 * 0.4 < half < 0.25 + 0.5 * 0.6                             # half way up after half the fade
    assert run(lp, c, SL.VOICE_FADE_S)[-1][2][-1] == pytest.approx(0.75, abs=1e-3)


def test_the_loader_has_the_song_on_and_the_next_ready_and_tries_a_failed_one_again_later():
    c = Clock()
    rs = [reply(up_next="k2")]
    f = make_feed(c, rs)
    calls: list[str] = []
    songs = {"k1": ramp_song(1.0)}

    def load(sid, stop=None):
        calls.append(sid)
        if sid == "k3":
            raise OSError("no such file")
        return songs.get(sid)
    lp = SL.SongLoop(f, load=load, sig=lambda sid: None, mono=lambda: c.t)
    lp.load_step()
    assert calls == ["k1", "k2"] and lp.info()["ready"] == ["k1"]                 # k2 isn't prepared yet
    lp.load_step()
    assert calls == ["k1", "k2"]                                                  # not asked again at once
    songs["k2"] = ramp_song(1.0)
    c.t += SL.LOAD_RETRY_S + 0.1
    f.poll_once()
    lp.load_step()
    assert calls == ["k1", "k2", "k2"] and lp.info()["ready"] == ["k1", "k2"]
    rs[0] = reply(song="k2", up_next="k3")                                        # on to the next: k1 is let go
    f.poll_once()
    lp.load_step()
    assert lp.info()["ready"] == ["k2"] and calls[-1] == "k3"


def test_decoded_stems_from_real_files(tmp_path):
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        pytest.skip("no ffmpeg")
    d = tmp_path / "k1"
    d.mkdir()
    for name, hz in (("instrumental.m4a", 440), ("vocals.m4a", 880)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={hz}:duration=2",
                        "-ac", "2", "-ar", "44100", str(d / name)], check=True)
    a = SL.load_song("k1", folder=d)
    assert a is not None and a.fs == FS and a.voc is not None and a.sig == SL.stems_sig(d)
    assert a.n == pytest.approx(2 * FS, abs=FS // 10)
    x = a.mix(FS // 2, 4800, 0.0, 0.0)
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    assert abs(int(np.argmax(spec)) * FS / len(x) - 440) <= 10                    # the backing track's tone
    assert SL.load_song("k9", folder=tmp_path / "nope") is None


# -- the health every reader sees ---------------------------------------------------------------------------------------

def test_the_health_names_the_song_as_the_active_stream_only_while_on_air():
    c = Clock()
    rs = [reply()]
    lp, f = make_loop(c, rs)
    h = {"active_audio": "room-mic", "streams": {"room-mic": {"kind": "audio", "state": "quiet"}}, "off": []}
    assert lp.over_health(h) is h                                # not on air: the receiver's own
    run(lp, c, 0.6)
    o = lp.over_health(h)
    assert o["active_audio"] == SL.SONG_STREAM and o["room_audio"] == "room-mic" and o["off"] == []
    st = o["streams"][SL.SONG_STREAM]
    assert st["kind"] == "audio" and st["state"] == "streaming" and st["test"] is False
    assert st["audio"]["rms_dbfs"] > -30 and "room-mic" in o["streams"] and SL.SONG_STREAM not in h["streams"]
    rs[0] = reply(state="paused")
    f.poll_once()
    run(lp, c, SL.QUIET_S + 1.0)
    assert lp.over_health(h)["streams"][SL.SONG_STREAM]["state"] == "quiet"       # a silent room reads quiet


# -- through a real Show and the real DSP: the gate ---------------------------------------------------------------------

class FakeRx:
    def health(self) -> dict:
        return {"active_audio": "room-mic", "streams": {"room-mic": {"kind": "audio", "state": "quiet"}}}

    def stop(self) -> None:
        pass


def music(seconds: float) -> SL.SongAudio:
    """Something a room would call music: a 110 Hz + 440 Hz tone with a kick every half second, at about -14 dBFS."""
    n = int(seconds * FS)
    t = np.arange(n) / FS
    x = 0.12 * np.sin(2 * np.pi * 110 * t) + 0.08 * np.sin(2 * np.pi * 440 * t)
    env = np.exp(-((t % 0.5) / 0.03))
    x += 0.5 * env * np.sin(2 * np.pi * 60 * t)
    return SL.SongAudio.from_arrays(np.clip(x, -1, 1), None, FS)


def test_the_gate_opens_on_the_song_with_a_silent_mic_and_closes_when_the_room_is_silent(tmp_path):
    c = Clock()
    rs = [reply(follow="room", pos=1.0)]
    f = make_feed(c, rs)
    show = main_mod.Show(config.Options(config=contract.Config(bus_bind=("127.0.0.1", 0), vban_bind=("127.0.0.1", 0)),
                                        state_dir=tmp_path))
    try:
        published: list[dict] = []
        show.features = dsp.Features(publish=published.append)
        show.rx = FakeRx()
        show.song_loop = SL.SongLoop(f, load=lambda sid, stop=None: music(40.0), sig=lambda sid: None,
                                     mono=lambda: c.t)
        show.song_loop.load_step()
        mic_n = [0]
        rng = np.random.default_rng(1)

        def go(seconds: float) -> dict:
            """The room mic all the while (a near-silent room: -70 dBFS noise), a tick every 10 ms."""
            for i in range(int(round(seconds / TICK))):
                c.t += TICK
                if i % 100 == 99:
                    f.poll_once()                                # (the feed's own thread: once a second)
                pcm = (rng.standard_normal(480) * 3e-4).astype(np.float32)
                show.on_audio("room-mic", mic_n[0], c.t - TICK, pcm, FS, 0)
                mic_n[0] += 480
                show.on_tick(c.t)
            return show.features.latest()

        lf = go(4.0)                                             # the setting on "the room": the mic, a quiet room
        assert lf["stream"] == "room-mic" and lf["gate"] < 0.02 and not show.song_loop.on_air
        assert show.health()["active_audio"] == "room-mic"
        rs[0] = reply(pos=5.0, at=c.t)                           # "the song itself"
        f.poll_once()
        show.song_loop.load_step()
        lf = go(5.0)
        assert show.song_loop.on_air and lf["stream"] == SL.SONG_STREAM
        assert lf["gate"] > 0.9 and lf["energy"] > 0.0           # as a loud room: the gate wide open
        assert show.health()["active_audio"] == SL.SONG_STREAM
        eng = show._engine()                                     # the card: it hears the song; the mic is the room's
        assert eng["active_audio"] == SL.SONG_STREAM and eng["mic"]["stream"] == "room-mic"
        assert eng["input"]["rms_dbfs"] > -40 and SL.SONG_STREAM not in eng["inputs"]["room"]
        assert show.inputs.mic()["stream"] == "room-mic"         # the Mic choice reads the receiver, as before
        hits = [m for m in published if m["type"] == contract.MUSIC_HIT and m["data"]["stream"] == SL.SONG_STREAM]
        assert len(hits) >= 5                                    # its kicks are hits (the lamps' pulses)
        assert show.song_loop.info()["on_air"] is True and show.song_loop.info()["sounding"] is True
        rs[0] = reply(state="paused", pos=10.0, at=c.t)          # pause: the room is silent, so is the hearing
        f.poll_once()
        lf = go(6.0)
        assert show.song_loop.on_air and lf["stream"] == SL.SONG_STREAM and lf["gate"] < 0.02
        rs[0] = reply(pos=10.0, at=c.t)                          # play again: open again
        f.poll_once()
        assert go(5.0)["gate"] > 0.9
        rs[0] = reply(state="stopped", song=None)                # Stop: the room mic again, exactly as before
        f.poll_once()
        lf = go(4.0)
        assert not show.song_loop.on_air and lf["stream"] == "room-mic" and lf["gate"] < 0.02
        assert show.health()["active_audio"] == "room-mic"
        assert not show._g["song_loop"].errors and not show._g["features.process"].errors
    finally:
        show.stop()
