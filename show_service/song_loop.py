"""The song loopback: the show hears the karaoke song itself instead of the room (docs/KARAOKE.md "Lights follow the
song"; owner, 1 Dec: "why isn't there a loop back machinery available in karaoke settings? that would help when
testing late at night when you can't just jack up the sound"; "any loop back ... should of course properly account
for latency for the selected output devices").

With the Sonos turned down the room mic hears almost nothing of a karaoke song: the gate closes ("a quiet room"), and
everything that reacts to sound (the lamps' pulses and swell, the look engine, the screens' sound-reactive pictures,
the beat tracker, the ML listener) goes flat, although the beat grid and the song's structure already come from the
file (karaoke_feed.py). The Karaoke setting "Lights follow: the song itself" (settings.lights_follow = "song";
routes/karaoke/store.py) makes the song's own audio an input of its own, the stream ``SONG_STREAM``:

* **What it is.** The song's stems (Flask's ``<state>/karaoke/songs/<id>/instrumental.m4a`` and ``vocals.m4a``)
  decoded once to 48 kHz mono, mixed as the room's sound is: the backing track plus the lead vocal at the Voice level
  in force (settings.guide; a change is faded over VOICE_FADE_S, as smsound/live_mix.py does for a Sonos). File
  level, no gain of its own: the features are normalised to the input's own range, and the gate reads it as a loud
  room. Child mode's muted words are not taken out (the lights don't hear the difference).
* **When.** Where the room HEARS the song now: karaoke_feed.KaraokeFeed.loop_state, the player's clock less the
  selected output's delay (a screen's or a device's measured delay; a Sonos's clock is anchored to what the room
  hears, its rel_heard_ms included). Sample i of a block is the song at the position the room hears at the block's
  time for that sample, so a pulse lands with the sound. Silence (zeros, so the gate closes as in a silent room)
  whenever the room hears nothing of the song: its lead-in (position below 0), a pause, mute, no sound output, a
  Sonos still being sent to its place (the held clock), and past its end.
* **On air** (``on_air``) while the setting says so, the karaoke player has a song on (playing or paused) and its
  audio is ready (decoded on this module's own thread; the song up next is decoded ahead). Otherwise nothing here
  runs and the show hears the room exactly as before: no song, the background music between songs, a Sonos track,
  Stop, the setting on "the room", Flask not answering, stems missing.
* **How it reaches everything.** ``tick(now_s)`` (show-rx, from Show.on_tick, every 10 ms) returns the block for the
  time since the last one: ``(n0, t0_host_s, pcm, flags)``, contract.OnAudio's shape; Show hands it to the same
  consumers as the room's (Features, Clock, Rings, the ML feed) and drops the receiver's own blocks meanwhile, so
  one mechanism covers the gate, loudness, onsets and hits, the spectrum, the beat tracker, the listener's clip and
  the ML worker. ``over_health`` puts the stream in the health Show hands out (the active one, "streaming"/"quiet"),
  so the card, Auto's situations and the listener all read the same hearing, also with the mic switched off.
  The receiver itself is not touched: the mic's stream, its choice (input.json), its meters and the live levels feed
  (WS /v1/levels: the Karaoke page's room mic check, the e2e tools) stay the room's. The loopback's own samples
  are on that feed under its name (``?stream=song-loopback``, while a client asks: ``to_levels``), so the
  calibration check (tools/karaoke/evals/loopback_check.py) can time it against the room mic.
* **Timing.** Blocks are contiguous in time (each starts where the last ended, on time.monotonic, the receiver's
  clock) and in the song (sample-exact) while the feed's clock keeps within 1 ms of where the last block ended. A
  small move of that clock (under TOL_S: a page's own report of where its sound is, a little jitter) is walked off
  one sample a block (about 2 ms a second: no click, nothing for the onset detector); a larger one (a seek, the
  Sonos anchored again) jumps there and the block carries AUDIO_RESUME (a splice is not a transient). show-rx stalled for more than MAX_GAP_S, or the loop coming on air: a new segment
  (AUDIO_SEGMENT). The feed reads Flask once a second, so a pause, a seek or a stop is followed within about 1 s.

Nothing here goes to the network. The AI listener's rule is its own (its switch): while the loopback is on air the
clip it may send is the song's, not the room's.

Threads: ``tick`` and ``took_over`` on show-rx only (no locks, no I/O); ``show-songloop`` decodes (ffmpeg at nice
19, one stem at a time) and swaps the ready songs in by reference; ``over_health`` and ``info`` are for any thread.
"""
from __future__ import annotations

import logging
import math
import pathlib
import shutil
import subprocess
import threading
import time
from typing import Any, Callable, Optional

import numpy as np

from . import contract

log = logging.getLogger("show.songloop")

SONG_STREAM = "song-loopback"  # the input's stream name (never a test stream, never a mic)
FS = 48000                     # what the room mics send: no rate change when the hearing switches
CHUNK_N = 1 << 18              # a decoded stem is kept in pieces of this many samples (512 KB of int16 each: under
                               # the 4 MB at which numpy asks for huge pages, which stalls on this host)
TICK_N = 480                   # a new segment starts with this much (one show-rx tick)
MIN_N = 64                     # fewer frames than this are left for the next tick
BLOCK_MAX_N = 4096             # one block's most frames (receiver.COALESCE_MAX_FRAMES); the rest goes next tick
MAX_GAP_S = 0.5                # show-rx away longer than this: a new segment, not a burst
TOL_S = 0.03                   # the feed's clock this near where the last block ended: the song carries on
DEAD_N = 48                    # ... sample-exact within this many samples (1 ms); further: one sample a block closer
VOICE_FADE_S = 0.6             # the Voice level reaches a new value over this (smsound/live_mix.py's)
QUIET_POWER = 1e-6             # -60 dBFS mean square (receiver.QUIET_POWER)
QUIET_S = 5.0                  # under it this long: the stream's health state reads "quiet" (receiver.QUIET_AUDIO_S)
METER_S = 0.5                  # the health's peak/rms window
BROKEN_S = 30.0                # a block that raised: the room is heard this long before the loopback tries again
LOAD_POLL_S = 0.5              # show-songloop looks at what is wanted this often
LOAD_RETRY_S = 10.0            # a song whose stems didn't decode (still being prepared): again after this
DECODE_TIMEOUT_S = 180.0
STEMS = ("instrumental.m4a", "vocals.m4a")


def song_dir(sid: str) -> pathlib.Path:
    """A karaoke library song's folder (Flask's state: routes/karaoke/store.py song_dir)."""
    import smconfig
    return smconfig.state("karaoke", "songs", sid)


def stems_sig(folder: pathlib.Path) -> Optional[tuple]:
    """The stems' sizes and times (a new separation is a new song to decode); None without the backing track."""
    out = []
    for name in STEMS:
        try:
            st = (folder / name).stat()
            out.append((st.st_size, st.st_mtime_ns))
        except OSError:
            out.append(None)
    return tuple(out) if out[0] is not None else None


def decode(path: pathlib.Path, fs: int = FS, *, ffmpeg: str = "ffmpeg", timeout_s: float = DECODE_TIMEOUT_S,
           stop: Optional[threading.Event] = None) -> list[np.ndarray]:
    """An audio file as mono int16 at ``fs``, in CHUNK_N pieces (read-only). ffmpeg at nice 19, one thread.
    OSError / ValueError when it can't be read."""
    cmd = [ffmpeg, "-nostdin", "-v", "error", "-threads", "1", "-i", str(path), "-map", "0:a:0", "-f", "s16le",
           "-ac", "1", "-ar", str(int(fs)), "-"]
    if shutil.which("nice"):
        cmd = ["nice", "-n", "19"] + cmd
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    chunks: list[np.ndarray] = []
    t_end = time.monotonic() + timeout_s
    try:
        while True:
            if time.monotonic() > t_end or (stop is not None and stop.is_set()):
                raise ValueError("decode stopped")
            b = proc.stdout.read(CHUNK_N * 2)            # type: ignore[union-attr]  (all of it, or the file's end)
            if len(b) >= 2:
                chunks.append(np.frombuffer(b, dtype="<i2", count=len(b) // 2))
            if len(b) < CHUNK_N * 2:
                break
    finally:
        if proc.poll() is None:
            proc.kill()
        try:
            proc.stdout.close()                          # type: ignore[union-attr]
        except OSError:
            pass
        proc.wait()
    if not chunks:
        raise ValueError(f"{path.name}: no audio")
    return chunks


class SongAudio:
    """A song's stems, decoded: the backing track and (when it has one) the lead vocal, mono int16 at ``fs``."""

    def __init__(self, inst: list[np.ndarray], voc: Optional[list[np.ndarray]] = None, fs: int = FS,
                 sig: Any = None) -> None:
        self.inst, self.voc, self.fs, self.sig = inst, voc, int(fs), sig
        self.n = sum(len(c) for c in inst)
        self.n_voc = sum(len(c) for c in voc) if voc else 0
        self._starts = self._offsets(inst)
        self._vstarts = self._offsets(voc) if voc else []

    @staticmethod
    def _offsets(chunks: list[np.ndarray]) -> list[int]:
        out, k = [], 0
        for c in chunks:
            out.append(k)
            k += len(c)
        return out

    @classmethod
    def from_arrays(cls, inst: Any, voc: Any = None, fs: int = FS, chunk: int = CHUNK_N) -> "SongAudio":
        """From whole arrays (floats -1..1 or int16): the tests' songs."""
        def cut(x: Any) -> Optional[list[np.ndarray]]:
            if x is None:
                return None
            a = np.asarray(x)
            if a.dtype != np.int16:
                a = np.clip(np.rint(a.astype(np.float64) * 32767.0), -32768, 32767).astype(np.int16)
            return [a[i:i + chunk] for i in range(0, len(a), chunk)] or [a]
        return cls(cut(inst), cut(voc), fs)              # type: ignore[arg-type]

    @staticmethod
    def _add(chunks: list[np.ndarray], starts: list[int], total: int, i0: int, out: np.ndarray,
             gain: Any = None) -> None:
        """out[k] += chunk sample (i0 + k) x gain (a number or a per-sample array), for the samples that exist."""
        n = out.shape[0]
        a, b = max(i0, 0), min(i0 + n, total)
        if b <= a:
            return
        size = len(chunks[0])
        j = min(a // size, len(chunks) - 1) if size else 0
        while j > 0 and starts[j] > a:
            j -= 1
        while a < b and j < len(chunks):
            c0 = starts[j]
            c = chunks[j]
            take = min(b, c0 + len(c)) - a
            if take <= 0:
                j += 1
                continue
            seg = c[a - c0:a - c0 + take].astype(np.float32)
            seg *= 1.0 / 32768.0
            if gain is not None:
                seg *= gain if isinstance(gain, float) else gain[a - i0:a - i0 + take]
            out[a - i0:a - i0 + take] += seg
            a += take
            j += 1

    def mix(self, i0: int, n: int, g0: float, g1: float) -> np.ndarray:
        """Samples [i0, i0 + n) of the song as the room's mix: the backing track + the lead vocal at a level going
        from ``g0`` to ``g1`` across the block; zeros outside the song. A new float32 array."""
        out = np.zeros(n, np.float32)
        self._add(self.inst, self._starts, self.n, i0, out)
        if self.voc and (g0 > 0.0 or g1 > 0.0):
            gain: Any = float(g1) if g0 == g1 else np.linspace(g0, g1, n, dtype=np.float32)
            self._add(self.voc, self._vstarts, self.n_voc, i0, out, gain)
            np.clip(out, -1.0, 1.0, out=out)
        return out


def load_song(sid: str, *, folder: Optional[pathlib.Path] = None, stop: Optional[threading.Event] = None,
              decode_fn: Callable[..., list] = decode) -> Optional[SongAudio]:
    """A library song's audio for the loopback, or None while its backing track isn't there."""
    d = folder if folder is not None else song_dir(sid)
    sig = stems_sig(d)
    if sig is None:
        return None
    inst = decode_fn(d / STEMS[0], stop=stop)
    voc = None
    if sig[1] is not None:
        try:
            voc = decode_fn(d / STEMS[1], stop=stop)
        except (OSError, ValueError) as e:               # the backing track alone
            log.info("song loop: %s's lead vocal not decoded (%s): the backing track alone", sid, e)
    return SongAudio(inst, voc, FS, sig)


class SongLoop:
    def __init__(self, feed: Any, *, load: Callable[..., Optional[SongAudio]] = load_song,
                 sig: Optional[Callable[[str], Any]] = None, mono: Callable[[], float] = time.monotonic) -> None:
        self._feed = feed                                # karaoke_feed.KaraokeFeed: loop_state / loop_wants
        self._load = load
        self._sig = sig if sig is not None else (lambda sid: stems_sig(song_dir(sid)))
        self._mono = mono
        self.stream = SONG_STREAM
        self.fs = FS
        self._audio: dict[str, SongAudio] = {}           # the ready songs (swapped whole by show-songloop)
        self._failed: dict[str, float] = {}              # a song that didn't decode -> when
        self._loading: Optional[str] = None
        # show-rx
        self.on_air = False
        self._t_end: Optional[float] = None              # the host time the last block ended at
        self._n = 0                                      # the stream's sample count (n0 of the next block)
        self._idx: Optional[int] = None                  # the song sample after the last one sent (None: silence)
        self._g = 0.0                                    # the Voice level as last mixed
        self._sid: Optional[str] = None
        self._left = False                               # it went off air: the room's next block starts a segment
        self._broken_until = -math.inf                   # a block failed: off air until then
        self._t_loud = -math.inf
        self._m_t, self._m_peak, self._m_ss, self._m_n = -math.inf, 0.0, 0.0, 0
        self._meter: tuple[float, float] = (0.0, 0.0)    # (peak, mean square) over the last METER_S
        self.blocks = self.segments = self.jumps = self.nudges = self.silent_blocks = 0
        self.errors = 0
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    # -- show-rx ------------------------------------------------------------------------------------------------------
    def tick(self, now_s: float) -> Optional[tuple[int, float, np.ndarray, int]]:
        """The block for the time up to ``now_s`` (time.monotonic, the receiver's clock): (n0, t0_host_s, pcm, flags)
        for contract.OnAudio at ``fs``, mono float32; None while the loopback isn't on air, or nothing is due."""
        if now_s < self._broken_until:
            return None
        try:
            return self._tick(now_s)
        except Exception:                                # noqa: BLE001 - never leave the show deaf: the room again
            self.errors += 1
            self._broken_until = now_s + BROKEN_S
            log.exception("song loop: a block failed: the show hears the room for %.0f s, then it tries again",
                          BROKEN_S)
            if self.on_air:
                self._off("a fault")
            return None

    def _tick(self, now_s: float) -> Optional[tuple[int, float, np.ndarray, int]]:
        st = self._feed.loop_state(now_s)
        audio = self._audio.get(st["sid"]) if st else None
        if audio is None:
            if self.on_air:
                self._off("no song on, or the setting says the room" if st is None else "its audio isn't ready")
            return None
        fs = self.fs
        flags = 0
        t_end = self._t_end
        if not self.on_air or t_end is None or not (0.0 <= now_s - t_end <= MAX_GAP_S):
            t_end = now_s - TICK_N / fs                  # a new segment: one tick's worth, up to now
            flags = contract.AUDIO_SEGMENT
            self._idx = None
            self._g = st["guide"]
            self.segments += 1
            if not self.on_air or self._sid != st["sid"]:
                log.info("song loop: on air: the show hears song %s itself, not the room (the Voice at %.2f)",
                         st["sid"], st["guide"])
            self.on_air = True
        elif self._sid != st["sid"]:
            self._idx = None                             # the next song, without leaving the air
            log.info("song loop: on air: song %s", st["sid"])
        self._sid = st["sid"]
        n = min(int((now_s - t_end) * fs), BLOCK_MAX_N)
        if n < MIN_N:
            self._t_end = t_end
            return None
        t0 = t_end
        te = t0 + n / fs
        self._t_end = te
        pos = st["pos_s"]
        if pos is None:                                  # the room hears nothing of it: silence
            pcm = np.zeros(n, np.float32)
            self._idx = None
            self._g = st["guide"]
            self.silent_blocks += 1
        else:
            start = int(round((pos - (now_s - te)) * fs)) - n   # the song sample the room hears at t0
            if self._idx is not None:
                d = start - self._idx
                if abs(d) <= TOL_S * fs:                 # the song carries on; a small error is walked off a
                    start = self._idx + (0 if abs(d) <= DEAD_N else 1 if d > 0 else -1)   # sample a block (~2 ms/s)
                    self.nudges += start != self._idx
                else:
                    flags |= contract.AUDIO_RESUME       # a seek, or its clock anchored again: a splice
                    self.jumps += 1
            g0 = self._g
            step = n / (VOICE_FADE_S * fs)
            g1 = g0 + max(-step, min(step, st["guide"] - g0))
            pcm = audio.mix(start, n, g0, g1)
            self._g = g1
            self._idx = start + n
        self._metered(pcm, te)
        n0 = self._n
        self._n = n0 + n
        self.blocks += 1
        return n0, t0, pcm, flags

    def to_levels(self, levels: Any, blk: tuple, now_s: float) -> None:
        """The block to the live levels feed's tap of this stream's name, only while a client names it (WS
        /v1/levels?stream=<SONG_STREAM>&pcm=1: the calibration check hears the loopback beside the room mic). ``k``:
        the host time of the block's last sample, as a mic's. The default tap stays the room's."""
        if self.stream not in getattr(levels, "watched", ()):
            return
        n0, t0, pcm, _flags = blk
        peak = float(np.abs(pcm).max()) if pcm.any() else 0.0
        levels.push(self.stream, self.blocks, peak, None, now_s, pcm=pcm, sr=self.fs, active=False,
                    k_s=t0 + (len(pcm) - 1) / self.fs)

    def took_over(self) -> bool:
        """True once after the loopback went off air (Show.on_audio: the room's next block starts a new segment)."""
        if self._left:
            self._left = False
            return True
        return False

    def _off(self, why: str) -> None:
        self.on_air = False
        self._t_end, self._idx, self._sid = None, None, None
        self._left = True
        log.info("song loop: off air (%s): the show hears the room", why)

    def _metered(self, pcm: np.ndarray, t: float) -> None:
        ss = float(np.dot(pcm, pcm))
        n = pcm.shape[0]
        if ss >= QUIET_POWER * n:
            self._t_loud = t
        if t - self._m_t >= METER_S:
            if self._m_n:
                self._meter = (self._m_peak, self._m_ss / self._m_n)
            self._m_t, self._m_peak, self._m_ss, self._m_n = t, 0.0, 0.0, 0
        if ss > 0.0:
            self._m_peak = max(self._m_peak, float(np.abs(pcm).max()))
        self._m_ss += ss
        self._m_n += n

    # -- any thread ---------------------------------------------------------------------------------------------------
    def over_health(self, h: dict) -> dict:
        """Receiver health with this stream in it as the active one, while on air (else ``h`` itself): what every
        reader of "the active audio" should see. The receiver's own active stream is kept as ``room_audio``."""
        if not self.on_air:
            return h
        t_end = self._t_end
        peak, ms = self._meter
        quiet = t_end is not None and t_end - self._t_loud > QUIET_S
        streams = dict(h.get("streams") or {}) if isinstance(h.get("streams"), dict) else {}
        streams[self.stream] = {
            "kind": "audio", "test": False, "loopback": True, "state": "quiet" if quiet else "streaming",
            "format": {"sr": self.fs, "channels": 1, "fmt": "FLOAT32"},
            "audio": {"peak_dbfs": _db(peak * peak), "rms_dbfs": _db(ms), "silent": quiet},
            "line": f"{self.stream} · the karaoke song itself · {self.fs // 1000}k/1ch"}
        return {**h, "active_audio": self.stream, "room_audio": h.get("active_audio"), "streams": streams}

    def info(self) -> dict:
        """For GET /api/v1/state (``song_loop``)."""
        try:
            on, sids = self._feed.loop_wants()
        except Exception:                                # noqa: BLE001
            on, sids = False, []
        return {"setting": "song" if on else "room", "on_air": self.on_air, "stream": self.stream,
                "song": self._sid, "sounding": self.on_air and self._idx is not None,
                "voice": round(self._g, 3), "wanted": sids, "ready": sorted(self._audio),
                "loading": self._loading, "blocks": self.blocks, "segments": self.segments, "jumps": self.jumps,
                "nudges": self.nudges,
                "silent_blocks": self.silent_blocks, "errors": self.errors}

    # -- show-songloop: the songs' audio ------------------------------------------------------------------------------
    def load_step(self) -> None:
        """Have the wanted songs' audio ready (the one on first), and let go of the rest."""
        on, sids = self._feed.loop_wants()
        have = self._audio
        if not on or not sids:                           # the setting says the room, or no song on or to come
            if have:
                self._audio = {}
            return
        for sid in sids:
            sig = self._sig(sid)
            a = have.get(sid)
            if a is not None and (a.sig is None or a.sig == sig):
                continue
            now = self._mono()
            if now - self._failed.get(sid, -math.inf) < LOAD_RETRY_S:
                continue
            self._loading = sid
            t = time.perf_counter()
            try:
                a = self._load(sid, stop=self._stop)
            except Exception as e:                       # noqa: BLE001 - this song plays without the loopback
                a = None
                log.info("song loop: %s's audio not decoded (%s: %s)", sid, type(e).__name__, e)
            finally:
                self._loading = None
            if a is None:
                self._failed[sid] = now
                continue
            self._failed.pop(sid, None)
            log.info("song loop: %s ready (%.0f s of audio%s, decoded in %.1f s)", sid, a.n / a.fs,
                     "" if a.voc else ", no lead vocal", time.perf_counter() - t)
            have = {**{k: v for k, v in have.items() if k in sids}, sid: a}
            self._audio = have
        if any(k not in sids for k in have):
            self._audio = {k: v for k, v in have.items() if k in sids}

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="show-songloop", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.load_step()
            except Exception:                            # noqa: BLE001
                self.errors += 1
                log.exception("song loop: the loader failed (it carries on)")
            self._stop.wait(LOAD_POLL_S)


def _db(power: float) -> float:
    return round(10.0 * math.log10(power), 1) if power > 1e-12 else -120.0
