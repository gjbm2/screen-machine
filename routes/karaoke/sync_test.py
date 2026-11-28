"""The sync test song (tools/karaoke/evals/sonos_e2e.py): a library song whose backing track is a train of the
speaker calibration's chirps (smsound.chirps) over a quiet noise bed, so the room mic can say exactly when each one is
heard against where the player's clock had it. Made on request (POST /karaoke/test-song {op: add}), removed after the
run ({op: remove, id}); its song carries ``test_clicks`` (the chirps' song times) and ``test_specs`` (their sweeps).
"""
from __future__ import annotations

import json
import subprocess
import time
import wave
from typing import Any

import numpy as np

from smsound import chirps as C

from .store import Store, new_id, song_dir

TITLE = "Sync test (e2e)"
DUR_S = 150.0
SR = 48000
FIRST_S = 1.0
GAPS_S = (0.9, 1.25, 1.05, 1.4, 0.95, 1.15)       # uneven: one lag fits


def clicks() -> list[float]:
    out, t, k = [], FIRST_S, 0
    while t < DUR_S - 2:
        out.append(round(t, 3))
        t += GAPS_S[k % len(GAPS_S)]
        k += 1
    return out


def add(store: Store) -> dict[str, Any]:
    """A ready test song (module docstring)."""
    with store.lock:
        old = next((sid for sid, s in store.s["songs"].items() if s.get("title") == TITLE), None)
    if old:
        store.remove_song(old)
    request = {"kind": "test", "q": TITLE, "title": TITLE, "artist": "", "at": time.time()}
    sid = new_id(json.dumps(request, sort_keys=True))
    cl = clicks()
    specs = C.chirp_specs(len(cl))
    sig = C.render(SR, cl, specs, bed_s=0.0, tail_s=DUR_S - max(cl) - 0.2)
    d = song_dir(sid)
    d.mkdir(parents=True, exist_ok=True)
    wav = d / "instrumental.wav"
    pcm = (np.clip(sig, -1, 1) * 32767).astype("<i2")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", "192k", "-ac", "2",
                    str(d / "instrumental.m4a")], check=True, timeout=120)
    wav.unlink()
    with store.lock:                                # in whole and ready at once: the worker never sees it
        store.s["songs"][sid] = {
            "id": sid, "status": "ready", "detail": "", "error": None, "request": request, "title": TITLE, "artist": "",
            "duration": None, "video_id": None, "source_url": None, "offset_ms": 0, "user_offset_ms": 0,
            "created_at": time.time(), "ready_at": time.time(), "audio_s": round(len(sig) / SR, 3),
            "test_clicks": cl, "test_specs": specs,
            "lyrics": {"kind": "synced", "lines": [{"start": 2.0, "end": 4.0, "text": "Sync test", "words": []}]}}
        store.commit()
        return dict(store.s["songs"][sid])

def remove(store: Store, sid: str) -> bool:
    with store.lock:
        s = store.s["songs"].get(sid) or {}
    if s.get("title") != TITLE:
        return False
    import shutil
    shutil.rmtree(song_dir(sid), ignore_errors=True)
    return store.remove_song(sid)
