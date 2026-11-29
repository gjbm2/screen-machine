"""Sound files a Sonos fetches (docs/SOUND.md): written into piano_render's render cache, which room_service serves at
``/audio/<key>.flac`` on its LAN door (``http://<SM_LAN_HOST>:<room port>/audio/...``; room_service/audio_files.py;
show_service serves the same folder at /show/api/v1/piano/audio/, a hop further). Karaoke's mixes and the calibration's chirps use it, as the piano's renders do.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import time
import wave
from pathlib import Path
from typing import Optional

import numpy as np

import smconfig

PIANO_RENDER_CACHE_ENV = "PIANO_RENDER_CACHE"
PIANO_RENDER_CACHE = Path("~/.cache/screen-machine/piano/renders")
AUDIO_PATH = "/audio/{key}.flac"          # room_service's own (room_service/audio_files.py), no hop into show_service


def cache_dir() -> Path:
    raw = os.environ.get(PIANO_RENDER_CACHE_ENV)
    return Path(raw).expanduser() if raw else PIANO_RENDER_CACHE.expanduser()


_lan: tuple = (-1e9, None)


def lan_host() -> Optional[str]:
    """SM_LAN_HOST from the repo's .env (as show_sender reads it), else the environment: what the Sonos fetches from.
    Read at most every 30 s (karaoke's Sonos driver asks every loop)."""
    global _lan
    if time.monotonic() - _lan[0] < 30.0:
        return _lan[1]
    v = _read_lan_host()
    _lan = (time.monotonic(), v)
    return v


def _read_lan_host() -> Optional[str]:
    try:
        for line in (smconfig.REPO_ROOT / ".env").read_text(encoding="utf-8").splitlines():
            if line.startswith("SM_LAN_HOST="):
                v = line.split("=", 1)[1].strip().strip("\"'")
                if v:
                    return v
    except OSError:
        pass
    return os.environ.get("SM_LAN_HOST") or None


def audio_url(key: str, ext: str = "flac") -> str:
    """``ext`` "wav": a live mix (smsound/live_mix.py)."""
    host = lan_host()
    if not host:
        raise RuntimeError("no SM_LAN_HOST in .env (the address the Sonos fetches the sound from)")
    path = AUDIO_PATH.format(key=key)
    if ext != "flac":
        path = path[: -len("flac")] + ext
    return f"http://{host}:{smconfig.deployment().port('room')}{path}"


def write_flac(sig: np.ndarray, sr: int, folder: Path, tag: str) -> Path:
    """A mono float signal as ``<folder>/<key>.flac`` (stereo, 16-bit; key: 32 hex digits of the signal); made once."""
    folder.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(sig, -1.0, 1.0) * 32767).astype("<i2")
    key = hashlib.md5(tag.encode() + pcm.tobytes()).hexdigest()
    out = folder / f"{key}.flac"
    if out.is_file() and out.stat().st_size > 0:
        out.touch()
        return out
    tmp_wav = folder / f"{key}.part.wav"
    with wave.open(str(tmp_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.repeat(pcm[:, None], 2, axis=1).tobytes())
    tmp = folder / f"{key}.part.flac"
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp_wav), "-c:a", "flac", "-compression_level", "0",
                        str(tmp)], check=True, timeout=60, capture_output=True)
        tmp.replace(out)
    finally:
        tmp_wav.unlink(missing_ok=True)
    return out
