"""Sound mixed as a Sonos fetches it (owner, 29 Nov: the karaoke Voice switch should fade, not stop for seconds).

A Sonos plays one file. With a file per mix, any change to the mix (the Voice level) was a new file: a load, a seek
and the Sonos's own start, 2-3 s of silence. Here the file is a WAV that doesn't exist on disk: room_service serves
``/audio/<key>.wav`` (room_service/audio_files.py) by making its frames as each part is sent, so a change reaches
the next part sent and is heard once what the Sonos already holds has played (the route keeps that to LIVE_LEAD_S:
it sends that much ahead of real time and no more). Range requests (a Seek) are exact: PCM has a fixed number of
bytes per frame.

room_service runs in its own process (since 29 Nov; it was inside Flask), so a mix is described by data, a **spec**,
that whoever wants it (karaoke's Sonos driver, in Flask) sends to room_service over HTTP:

    spec = {"inst": "<render cache>/karaoke-pcm/<..>.instrumental.s16", "voc": ".../vocals.s16" | None,
            "rate": 44100, "pad_s": 10.0, "mutes": [[a, b], ...], "level": 1.0, "fade_in_s": 0.0,
            "voice_fade_s": 0.6, "gain": 0.0}
    publish(key, spec)        PUT  <room>/audio/live/<key>        (room_service builds a StemsMix from it)
    set_gain(key, 0.25)       PUT  <room>/audio/live/<key>/gain   (the Voice level: faded to in the mix)

The stems are raw PCM (s16le, stereo) under the render cache (smsound.files.cache_dir); room_service refuses any
other path. room_service keeps the specs it was given in its state dir, so a room restart doesn't lose a song that
is playing; the registry keeps the newest KEEP.
"""
from __future__ import annotations

import json
import struct
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional, Protocol

import numpy as np

RATE = 44100
CHANNELS = 2
FRAME_B = CHANNELS * 2                # 16-bit
HEADER_B = 44
KEEP = 64                             # sources kept (the newest); an old key is 404 afterwards
CLIENT_TIMEOUT_S = 2.0


class Source(Protocol):
    frames: int
    rate: int

    def reader(self) -> Callable[[int, int], np.ndarray]:
        """A reader for one request: read(frame0, n) -> (n, 2) int16 (its own state, e.g. a fade in progress)."""
        ...


def wav_header(frames: int, rate: int = RATE, channels: int = CHANNELS) -> bytes:
    data = frames * channels * 2
    return (b"RIFF" + struct.pack("<I", 36 + data) + b"WAVE" + b"fmt " +
            struct.pack("<IHHIIHH", 16, 1, channels, rate, rate * channels * 2, channels * 2, 16) +
            b"data" + struct.pack("<I", data))


# ---- the mix

def pcm(path: Path | str | None) -> Optional[np.ndarray]:
    """Raw s16le stereo PCM as a (n, 2) memmap, or None (missing, empty)."""
    if not path:
        return None
    try:
        p = Path(path)
        if not p.is_file() or p.stat().st_size < FRAME_B:
            return None
        return np.memmap(p, dtype="<i2", mode="r").reshape(-1, 2)
    except (OSError, ValueError):
        return None


class StemsMix:
    """A song's live mix: ``pad_s`` of silence, then the backing track plus the lead vocal at ``gain`` (read as each
    part is made, faded to over ``voice_fade_s``) and silent over ``mutes`` (song seconds: child mode's words);
    ``level`` < 1 (the background music): all of it at that level, faded in over ``fade_in_s`` from the song's start.
    ``gain`` is an attribute (set_gain / the route), or a callable for in-process use (the tests)."""

    def __init__(self, inst: np.ndarray, voc: Optional[np.ndarray], gain: Any = 0.0, mutes: list | None = None,
                 level: float = 1.0, rate: int = RATE, pad_s: float = 10.0, fade_in_s: float = 0.0,
                 voice_fade_s: float = 0.6) -> None:
        self.inst, self.voc, self.gain, self.level = inst, voc, gain, float(level)
        self.rate = int(rate or RATE)
        self.pad = int(round(float(pad_s) * self.rate))
        self.n = len(inst) if voc is None else min(len(inst), len(voc))
        self.frames = self.pad + self.n
        self.mutes = [(int(a * self.rate), int(b * self.rate)) for a, b in (mutes or [])]
        self.fade_in_s = float(fade_in_s)
        self.voice_fade_s = max(0.01, float(voice_fade_s))
        self.spec: dict = {}

    @classmethod
    def from_spec(cls, spec: dict) -> Optional["StemsMix"]:
        inst = pcm(spec.get("inst"))
        if inst is None:
            return None
        m = cls(inst, pcm(spec.get("voc")), float(spec.get("gain") or 0.0), list(spec.get("mutes") or []),
                float(spec.get("level", 1.0)), int(spec.get("rate") or RATE), float(spec.get("pad_s", 10.0)),
                float(spec.get("fade_in_s") or 0.0), float(spec.get("voice_fade_s") or 0.6))
        m.spec = dict(spec)
        return m

    def target(self) -> float:
        g = self.gain
        try:
            return max(0.0, min(1.0, float(g() if callable(g) else g)))
        except Exception:  # noqa: BLE001
            return 0.0

    def reader(self) -> Callable[[int, int], np.ndarray]:
        state: dict = {"g": None}

        def read(f0: int, n: int) -> np.ndarray:
            out = np.zeros((n, 2), dtype=np.float32)
            s0 = f0 - self.pad
            a, b = max(s0, 0), min(s0 + n, self.n)
            if b > a:
                seg = self.inst[a:b].astype(np.float32)
                if self.voc is not None:
                    target = self.target()
                    g0 = target if state["g"] is None else state["g"]
                    m = b - a
                    if abs(target - g0) < 1e-4:
                        env = np.full(m, target, dtype=np.float32)
                    else:
                        k = np.arange(1, m + 1, dtype=np.float32) / (self.voice_fade_s * self.rate)
                        env = (g0 + np.sign(target - g0) * np.minimum(k, abs(target - g0))).astype(np.float32)
                    state["g"] = float(env[-1])
                    for ma, mb in self.mutes:
                        lo, hi = max(ma, a), min(mb, b)
                        if hi > lo:
                            env[lo - a:hi - a] = 0.0
                    seg += self.voc[a:b].astype(np.float32) * env[:, None]
                if self.level < 1.0:
                    if self.fade_in_s > 0:
                        t = np.arange(a, b, dtype=np.float32) / (self.fade_in_s * self.rate)
                        seg *= (self.level * np.minimum(1.0, t))[:, None]
                    else:
                        seg *= self.level
                out[a - s0:b - s0] = seg
            return np.clip(out, -32768, 32767).astype("<i2")

        return read


# ---- the registry (room_service's process)

_sources: dict[str, Source] = {}
_lock = threading.Lock()
_on_change: Optional[Callable[[], None]] = None        # room_service: persist the specs


def register(key: str, source: Source) -> None:
    with _lock:
        _sources.pop(key, None)
        _sources[key] = source
        while len(_sources) > KEEP:
            _sources.pop(next(iter(_sources)))
    _changed()


def get(key: str) -> Optional[Source]:
    with _lock:
        return _sources.get(key)


def specs() -> dict[str, dict]:
    """The registered mixes that came from specs (what room_service persists), oldest first."""
    with _lock:
        return {k: {**s.spec, "gain": s.target()} for k, s in _sources.items()
                if isinstance(s, StemsMix) and s.spec}


def set_gain_local(key: str, gain: float) -> bool:
    with _lock:
        s = _sources.get(key)
    if not isinstance(s, StemsMix):
        return False
    s.gain = max(0.0, min(1.0, float(gain)))
    s.spec["gain"] = s.gain
    _changed()
    return True


def _changed() -> None:
    fn = _on_change
    if fn is not None:
        try:
            fn()
        except Exception:  # noqa: BLE001 - persisting is best effort
            pass


def size_b(source: Source) -> int:
    return HEADER_B + source.frames * FRAME_B


def read_bytes(source: Source, read: Callable[[int, int], np.ndarray], start: int, n: int) -> bytes:
    """Bytes [start, start + n) of the WAV (header and frames)."""
    out = b""
    if start < HEADER_B:
        out = wav_header(source.frames, source.rate)[start:start + n]
        n -= len(out)
        start = HEADER_B
    if n <= 0:
        return out
    f0 = (start - HEADER_B) // FRAME_B
    skip = (start - HEADER_B) - f0 * FRAME_B
    nf = min(source.frames - f0, -(-(n + skip) // FRAME_B))
    if nf <= 0:
        return out
    pcm_b = np.ascontiguousarray(read(f0, nf), dtype="<i2").tobytes()
    return out + pcm_b[skip:skip + n]


# ---- the client (karaoke's Sonos driver, in Flask)

def _room_url() -> str:
    import smconfig
    return smconfig.url("room").rstrip("/")


def _put(path: str, body: dict, base: Optional[str] = None) -> bool:
    req = urllib.request.Request((base or _room_url()) + path, data=json.dumps(body).encode(), method="PUT",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=CLIENT_TIMEOUT_S) as r:
            return 200 <= r.status < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


def publish(key: str, spec: dict, base: Optional[str] = None) -> bool:
    """Ask room_service to serve this mix at /audio/<key>.wav. False: room_service didn't take it (down, refused)."""
    return _put(f"/audio/live/{key}", spec, base)


def set_gain(key: str, gain: float, base: Optional[str] = None) -> bool:
    """The mix's Voice level (0-1), faded to from the next part sent. False: room_service doesn't know the key."""
    return _put(f"/audio/live/{key}/gain", {"gain": float(gain)}, base)
