"""The song loopback's latency, with its calibration step (owner, 1 Dec: "any loop back ... should of course properly
account for latency for the selected output devices ... your testing should include a calibration step").

A room is simulated around the real pieces: the karaoke Store (its settings and player clock), the latency store
(smsound.latency), the show's song feed and loopback (show_service/karaoke_feed.py, song_loop.py) and the check that
times the loopback against the room mic (tools/karaoke/evals/loopback_check.py, smsound/align.py). The speaker's true
delay is unknown to all of them: the check measures it, --record's step stores it, and the loopback is then in time.
"""
import json

import numpy as np
import pytest

from routes.karaoke import live_view
from routes.karaoke.store import Store
from show_service import karaoke_feed as K
from show_service import song_loop as SL
from smsound import align
from smsound import latency as L
from tools.karaoke.evals import loopback_check as LC

FS = SL.FS
TICK = 0.01


@pytest.fixture
def lat(tmp_path, monkeypatch):
    p = tmp_path / "latency.json"
    p.write_text(json.dumps({"version": 2, "screens": {}, "sources": {}, "outputs": {}}))
    monkeypatch.setattr(L, "path", lambda dep=None: p)
    monkeypatch.setattr(L, "browser_path", lambda dep=None: tmp_path / "state" / "browser.json")
    return p


def song_audio(seconds: float, seed: int = 7) -> np.ndarray:
    """Something like a song: a noisy hit on every beat (120 bpm), a bass line and a tune, about -12 dBFS."""
    rng = np.random.default_rng(seed)
    n = int(seconds * FS)
    t = np.arange(n) / FS
    hits = rng.standard_normal(n) * np.exp(-((t % 0.5) / 0.04)) * 0.4
    notes = rng.choice([220.0, 262.0, 294.0, 330.0, 392.0], size=int(seconds * 2) + 1)
    tune = 0.15 * np.sin(2 * np.pi * np.cumsum(notes[(t * 2).astype(int)]) / FS)
    return np.clip(hits + tune + 0.1 * np.sin(2 * np.pi * 55 * t), -1, 1)


class Room:
    """The player's clock from the real Store; a speaker that sounds ``true_delay_s`` after it; a mic across the
    room (the song 34 dB down, a short echo, the room's own noise and somebody singing along)."""

    def __init__(self, st: Store, sid: str, song: np.ndarray, true_delay_s: float) -> None:
        self.st, self.sid, self.song, self.true = st, sid, song, true_delay_s
        self.t = 0.0
        self.feed = K.KaraokeFeed("http://flask/", fetch=lambda url: self.st.now_playing(),
                                  clock=lambda: self.t, mono=lambda: self.t)
        self.loop = SL.SongLoop(self.feed, load=lambda s, stop=None: SL.SongAudio.from_arrays(self.song, None, FS),
                                sig=lambda s: None, mono=lambda: self.t)

    def listen(self, seconds: float) -> tuple[np.ndarray, np.ndarray]:
        """(what the show hears, what the room mic hears) over the same ``seconds``, at the check's rate."""
        self.st.control("seek", pos_s=3.0)               # (a seek: a new anchor of the player's clock, now)
        p = self.st.s["player"]
        self.t = p["at"]
        self.feed.poll_once()
        self.loop.load_step()
        blocks = []
        for i in range(int(seconds / TICK)):
            self.t += TICK
            if i % 100 == 99:
                self.feed.poll_once()                    # (the feed's own thread: once a second)
            b = self.loop.tick(self.t)
            if b is not None:
                blocks.append(b)
        heard = np.concatenate([b[2] for b in blocks])
        t0 = blocks[0][1]
        # the room: the song where the speaker has it, true_delay_s after the player's clock
        at = t0 + np.arange(len(heard)) / FS
        idx = np.rint((p["pos_s"] + (at - p["at"]) - self.true) * FS).astype(np.int64)
        ok = (idx >= 0) & (idx < len(self.song))
        direct = np.where(ok, self.song[np.clip(idx, 0, len(self.song) - 1)], 0.0)
        echo = np.concatenate([np.zeros(600), direct[:-600]]) * 0.4            # 12.5 ms later, quieter
        rng = np.random.default_rng(3)
        mic = 0.02 * (direct + echo) + 0.004 * rng.standard_normal(len(direct)) \
            + 0.01 * np.sin(2 * np.pi * 311 * at)                              # the singer
        k = FS // LC.FS
        m = len(heard) // k * k
        return heard[:m].reshape(-1, k).mean(axis=1), mic[:m].reshape(-1, k).mean(axis=1)


@pytest.fixture
def room(tmp_path, lat, monkeypatch):
    monkeypatch.setattr(live_view, "karaoke_screen", lambda setting: setting or "vj")
    st = Store(tmp_path / "state.json")
    s = st.add_song({"kind": "text", "q": "a song"})
    st.update_song(s["id"], status="ready", audio_s=60.0)
    st.settings(output="screen:vj", lights_follow="song", guide=0.0)
    st.queue_add(s["id"])
    st.play(s["id"])
    assert st.s["player"]["state"] == "playing"
    return Room(st, s["id"], song_audio(60.0), true_delay_s=0.237)


def test_the_lag_finder_times_a_quiet_echoing_room_and_knows_when_it_cant():
    x = song_audio(10.0)[::6]                            # (the check's rate)
    rng = np.random.default_rng(1)
    d = int(0.1 * LC.FS)
    y = 0.01 * np.concatenate([np.zeros(d), x[:-d]]) + 0.01 * rng.standard_normal(len(x))   # 100 ms late, in noise
    s, score = align.lag(x, y, LC.FS)
    assert s == pytest.approx(0.1, abs=0.001) and score >= align.SURE
    s, score = align.lag(y, x, LC.FS)
    assert s == pytest.approx(-0.1, abs=0.001)                                    # the other way round: earlier
    _s, score = align.lag(x, rng.standard_normal(len(x)), LC.FS)
    assert score < align.SURE                                                     # another sound: not sure
    assert align.lag(x, np.zeros(len(x)), LC.FS) == (0.0, 0.0)                    # a silent mic
    out = LC.judge(x, rng.standard_normal(len(x)) * 0.01)
    assert out["sure"] is False and out["lag_ms"] is None and out["ok"] is False


def test_an_uncalibrated_output_is_measured_recorded_and_then_the_loopback_is_in_time(room, lat):
    st = room.st
    assert st.settings_view()["audio_delay_ms"] is None           # never calibrated: the loopback runs at 0
    # 1. the check: the room hears the song 237 ms after the lights' feed has it
    before = LC.judge(*room.listen(24.0))
    assert before["sure"] and before["lag_ms"] == pytest.approx(237.0, abs=2.0) and before["ok"] is False
    assert all(w["sure"] for w in before["windows"]) and before["spread_ms"] <= 2.0
    # 2. the calibration step: that lag onto the selected output's stored delay
    rec = LC.record(st.output(), before["lag_ms"])
    assert rec["field"] == "trim_ms" and rec["now"] == pytest.approx(237.0, abs=2.0)
    assert st.settings_view()["audio_delay_ms"] == pytest.approx(237.0, abs=2.0)   # the lyrics and the feed read it
    # 3. the loopback again: on the room
    after = LC.judge(*room.listen(24.0))
    assert after["sure"] and abs(after["lag_ms"]) <= 2.0 and after["ok"] is True
    # ... and a second pass moves nothing that matters
    rec = LC.record(st.output(), after["lag_ms"])
    assert rec["now"] == pytest.approx(237.0, abs=4.0)


def test_a_calibrated_output_needs_no_step_and_a_too_long_delay_reads_early(room, lat):
    L.record("screen:vj", 237.0, method="chirp")                  # the speaker-delay calibration already ran
    got = LC.judge(*room.listen(24.0))
    assert got["sure"] and abs(got["lag_ms"]) <= 2.0 and got["ok"] is True
    L.set_trim("screen:vj", 100.0)                                # someone trimmed it 100 ms too long
    got = LC.judge(*room.listen(24.0))
    assert got["sure"] and got["lag_ms"] == pytest.approx(-100.0, abs=2.0) and got["ok"] is False
    rec = LC.record("screen:vj", got["lag_ms"])
    assert rec == {"output": "screen:vj", "field": "trim_ms", "was": 100.0, "now": pytest.approx(0.0, abs=2.0)}


def test_a_sonos_takes_the_step_on_its_heard_delay_and_nonsense_is_refused(lat):
    rec = LC.record("sonos:living", 12.0)                         # nothing stored: on the default
    assert rec["field"] == "rel_heard_ms" and rec["now"] == rec["was"] + 12.0
    assert L.sound("sonos:living")["rel_heard_ms"] == rec["now"]
    assert LC.record("sonos:living", -5.0)["now"] == rec["now"] - 5.0
    for oid, lag in (("none", 10.0), ("sonos:living", 900.0)):
        with pytest.raises(ValueError):
            LC.record(oid, lag)


def test_the_check_says_why_it_cant_run():
    playing = {"source": "karaoke", "player": {"state": "playing", "song_id": "k1"}, "settings": {"lights_follow": "song"}}
    on = {"song_loop": {"on_air": True}}
    assert LC.ready(playing, on) is None
    assert "Lights follow" in LC.ready({**playing, "settings": {"lights_follow": "room"}}, on)
    assert "No karaoke song" in LC.ready({**playing, "player": {"state": "paused"}}, on)
    assert "restart" in LC.ready(playing, {})
    assert "on air" in LC.ready(playing, {"song_loop": {"on_air": False, "ready": [], "loading": "k1"}})
    assert LC.ready(None, on) and LC.ready(playing, None)


def _quiet_room(x: np.ndarray, delay_s: float, noise: float, seed: int = 5) -> np.ndarray:
    """The room mic: ``x`` ``delay_s`` later, 40 dB down with a reflection 9 ms behind, in the room's noise."""
    d, e = int(round(delay_s * LC.FS)), int(round(0.009 * LC.FS))
    direct = np.concatenate([np.zeros(d), x[:len(x) - d]])
    echo = np.concatenate([np.zeros(e), direct[:-e]]) * 0.6
    return 0.01 * (direct + echo) + noise * np.random.default_rng(seed).standard_normal(len(x))


def test_a_quiet_room_is_timed_from_its_windows_added_up():
    """2 Dec, the room at Sonos volume 8: the mic at -60 dBFS, a 5 s window's peak alone often just under sure."""
    x = song_audio(40.0)[::6]
    y = _quiet_room(x, 0.02, 0.05)
    alone = [align.lag(x[i:i + 5 * LC.FS], y[i:i + 5 * LC.FS], LC.FS)[1] for i in range(0, len(x) - 5 * LC.FS + 1,
                                                                                         5 * LC.FS)]
    assert sum(s >= align.SURE for s in alone) < len(alone)          # not every window is sure on its own
    out = LC.judge(x, y)
    assert out["sure"] and out["lag_ms"] == pytest.approx(20.0, abs=1.0) and out["ok"] and not out["moved"]
    assert out["score"] > max(alone)


def test_the_songs_clock_moving_while_listening_is_said_and_each_side_judged_apart():
    """The loopback follows the player's clock to the sample (2 Dec: 0.0 ms in every run), and a Sonos's clock is
    moved mid-song by its position reads (that night +197, -104, -155 ms within 23 s); the room doesn't move with
    it. The windows either side can't agree; the check says so and judges each side of a move on its own."""
    song = song_audio(50.0)[::6]
    n = 40 * LC.FS
    x = np.concatenate([song[:n // 2], song[n // 2 + int(0.15 * LC.FS):n + int(0.15 * LC.FS)]])  # +150 ms at 20 s
    y = _quiet_room(song[:n], 0.02, 0.01)
    mixed = LC.judge(x, y)                                            # not told: the windows can't agree on one lag
    assert {round(w["lag_ms"]) for w in mixed["windows"]} == {20, 170}
    reads = [(100.0 + i * 0.5, {"at": 100.0 + i * 0.5, "pos_s": 10.0 + i * 0.5 + (0.15 if i * 0.5 >= 20.1 else 0.0)})
             for i in range(81)]
    moves, out_t = LC.clock_moves(reads, 100.0, 140.0)
    assert moves == [(120.5, 150.0)]                                   # +150 ms: the song further on
    skip = [(int((a - 100.0) * LC.FS), int((b - 100.0) * LC.FS)) for a, b in out_t]
    got = LC.judge(x, y, skip=skip)
    assert got["moved"] and [k["lag_ms"] for k in got["stretches"]] == [pytest.approx(20.0, abs=1.0),
                                                                      pytest.approx(170.0, abs=1.0)]
    assert got["sure"] and got["lag_ms"] == pytest.approx(20.0, abs=1.0)   # the longer stretch: before the move


def test_the_check_says_where_each_has_the_song_against_the_players_clock():
    """The two halves of a lag: the loopback on the player's clock (0) and the room off it (the output's clock)."""
    song = song_audio(40.0)[::6]
    t1, delay = 1000.0, 0.0
    reads = [(t1 - 1.0, {"state": "playing", "at": t1 - 1.0, "pos_s": 4.0})]   # the clock: 5 s into the song at t1
    i0 = 5 * LC.FS
    loop = song[i0:i0 + 25 * LC.FS]
    room = _quiet_room(song[i0 + int(0.08 * LC.FS):], 0.0, 0.01)[:25 * LC.FS]   # the room 80 ms early
    lc = LC.against_clock(loop, song, t1, reads, delay, [])
    rc = LC.against_clock(room, song, t1, reads, delay, [])
    assert lc["sure"] and lc["lag_ms"] == pytest.approx(0.0, abs=0.2)
    assert rc["sure"] and rc["lag_ms"] == pytest.approx(-80.0, abs=1.0)
