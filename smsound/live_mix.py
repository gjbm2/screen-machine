"""Sound mixed as a Sonos fetches it (owner, 29 Nov: the karaoke Voice switch should fade, not stop for seconds).

A Sonos plays one file. With a file per mix, any change to the mix (the Voice level) was a new file: a load, a seek
and the Sonos's own start, 2-3 s of silence. Here the file is a WAV that doesn't exist on disk: room_service serves
``/audio/<key>.wav`` (room_service/audio_files.py) by asking the registered Source for its frames as each part is
sent, so a change reaches the next part sent and is heard once what the Sonos already holds has played (the route
keeps that to LEAD_S: it sends that much ahead of real time and no more). Range requests (a Seek) are exact: PCM
has a fixed number of bytes per frame.

    live_mix.register(key, source)      # source: frames, rate, reader() -> read(frame0, n) -> (n, 2) int16
    live_mix.get(key)

The registry lives in this process (room_service runs inside Flask, with karaoke: room_in_app.py).
"""
from __future__ import annotations

import struct
import threading
from typing import Callable, Optional, Protocol

import numpy as np

RATE = 44100
CHANNELS = 2
FRAME_B = CHANNELS * 2                # 16-bit
HEADER_B = 44
KEEP = 64                             # sources kept (the newest); an old key is 404 afterwards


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


_sources: dict[str, Source] = {}
_lock = threading.Lock()


def register(key: str, source: Source) -> None:
    with _lock:
        _sources.pop(key, None)
        _sources[key] = source
        while len(_sources) > KEEP:
            _sources.pop(next(iter(_sources)))


def get(key: str) -> Optional[Source]:
    with _lock:
        return _sources.get(key)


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
    pcm = np.ascontiguousarray(read(f0, nf), dtype="<i2").tobytes()
    return out + pcm[skip:skip + n]
