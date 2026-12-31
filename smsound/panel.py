"""The sound of a picture that moves before a scene (the false painting; stream_service/plugins/transitions): an electric
motor winding it down or up, made to the length of the move (owner, 27 Dec: "a whirring motor noise, like a blind rising
and falling").

Two BBC recordings of a car's electric window, heard from inside (it clunks as it starts, whirrs, and thuds home): down it
runs light, up it strains.  Each is cut into a start, a steady run and an end; a move's sound is the start, as much of the
run as it needs, and the end on the move's last moment.  Fetched once from the BBC, kept in the render cache
(cache_dir()/panel/): never in git (the archive's licence, as smsound/fire.py's).

``python -m smsound.panel`` fetches and prepares them.
"""
from __future__ import annotations

import functools
import io
import logging
import subprocess
import threading
import zipfile
from pathlib import Path
from typing import Callable

import numpy as np

from . import travel
from .fire import BBC_URL, _fetch

log = logging.getLogger("smsound.panel")

RATE = 48000
VERSION = 1
LEVEL_DBFS = -41.0          # the steady run's RMS (owner, 27 Dec: -26 was "about 2x as loud as it ought to be", then -36 30% too loud)
SLOW = 0.7                  # the motor's pitch and loudness at a standstill, against full speed
MADE = 3                    # goes up when the sound a move gets changes: pages keep the old one for an hour
PEAK = 0.7
XFADE_S = 0.06
MIN_S, MAX_S = 0.4, 60.0
#: sound -> way -> the recording, and where in it (s) the start, the steady run and the end are
SOUNDS = {"motor": {
    "down": {"id": "07055170", "start": (0.25, 0.80), "run": (1.05, 2.35), "end": (3.10, 3.50)},
    "up": {"id": "07055171", "start": (0.05, 0.62), "run": (3.75, 4.95), "end": (4.95, 5.68)},
}}
_made = threading.Lock()


def raw_path(sound: str, way: str) -> Path:
    from .files import cache_dir
    return cache_dir() / "panel" / f"{sound}-{way}-{SOUNDS[sound][way]['id']}-v{VERSION}.f32"


def prepare(sound: str, way: str, fetch: Callable[[str], bytes] = _fetch) -> Path:
    p = raw_path(sound, way)
    with _made:
        if p.is_file():
            return p
        with zipfile.ZipFile(io.BytesIO(fetch(BBC_URL.format(id=SOUNDS[sound][way]["id"])))) as z:
            wav = z.read(next(n for n in z.namelist() if n.lower().endswith(".wav")))
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                             input=wav, capture_output=True, check=True, timeout=60).stdout
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".part")
        tmp.write_bytes(pcm)
        tmp.replace(p)
        log.info("panel: %s ready", p.name)
        return p


def _join(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    n = min(int(XFADE_S * RATE), len(a), len(b))
    t = np.linspace(0.0, np.pi / 2, n, endpoint=False, dtype=np.float32)
    return np.concatenate([a[:-n], a[-n:] * np.cos(t) + b[:n] * np.sin(t), b[n:]])


def lay(x: np.ndarray, spec: dict, seconds: float, way: str = "up") -> np.ndarray:
    """The recording cut to a move of ``seconds``, its pitch and loudness following the panel's speed."""
    whole = int(round(seconds * RATE))
    u = (np.arange(whole) + 0.5) / whole
    pace = SLOW + (1.0 - SLOW) * travel.speed(u if way == "up" else 1.0 - u)
    t = np.cumsum(pace)
    y = _cut(x, spec, int(np.ceil(t[-1])) + 1)
    y = np.interp(t, np.arange(len(y)), y).astype(np.float32) * pace.astype(np.float32)
    f = int(0.004 * RATE)
    y[:f] *= np.linspace(0, 1, f, dtype=np.float32)
    y[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    return PEAK * np.tanh(y / PEAK)                  # the clunks rounded off, not cut


def _cut(x: np.ndarray, spec: dict, n: int) -> np.ndarray:
    """``n`` samples: its start, as much of the run as that needs, and its end."""
    start, run, end = (x[int(a * RATE): int(b * RATE)] for a, b in (spec["start"], spec["run"], spec["end"]))
    gain = 10 ** (LEVEL_DBFS / 20) / max(1e-6, float(np.sqrt(np.mean(run ** 2))))
    if n < len(start) + len(end):                   # a quick move: less of its start and its end
        k = n / (len(start) + len(end))
        start, end = start[: int(len(start) * k)], end[-int(len(end) * k):]
    out = start
    while len(out) < n - len(end) + int(XFADE_S * RATE):
        out = _join(out, run)
    return _join(out[: n - len(end) + int(XFADE_S * RATE)], end) * gain


@functools.lru_cache(maxsize=16)
def wav(sound: str, way: str, ms: int) -> bytes:
    """The WAV of a move (blocking: the first time ever it fetches the recording). KeyError: no such sound."""
    spec = SOUNDS[sound][way]
    x = np.fromfile(prepare(sound, way), np.float32)
    y = lay(x, spec, min(MAX_S, max(MIN_S, ms / 1000.0)), way)
    import wave
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(np.clip(np.rint(y * 32767.0), -32768, 32767).astype("<i2").tobytes())
    return out.getvalue()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for s, ways in SOUNDS.items():
        for w in ways:
            prepare(s, w)
