"""A still's clip, once asked for, is made even if Flask restarts meanwhile (owner, 3 Dec: "a restart can't fuck a
daily scheduler"; that morning a restart cancelled three of the day set's clips mid-make, and nothing made them again).

animate_still (routes/generate_handler.py) makes a clip on a thread of its own, which goes with the process. So each
asked-for clip is written down (output/.pending-clips.json) until its thread is done, and at Flask's start
(resume_pending, from app.py beside the transitions' own) each one still written down is asked for again, unless the
still has gone or has a clip by now. At most TRIES times in all, so a clip that itself brings Flask down can't loop.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from utils.logger import error, info, warning

TRIES = 3
_lock = threading.Lock()


def _file() -> Path:
    from routes.bucketer import BASE_OUTPUT
    return Path(BASE_OUTPUT) / ".pending-clips.json"


def _rows() -> list[dict]:
    try:
        rows = json.loads(_file().read_text("utf-8"))
        return rows if isinstance(rows, list) else []
    except FileNotFoundError:
        return []
    except Exception as e:
        error(f"[clips] pending list unreadable ({e}); starting afresh")
        return []


def _save(rows: list[dict]) -> None:
    f = _file()
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows), "utf-8")
    tmp.replace(f)


def _same(r: dict, bucket: str, filename: str) -> bool:
    return (r.get("bucket"), r.get("filename")) == (bucket, filename)


def asked(bucket: str, filename: str, prompt: str, pace, space, source: str, tries: int = 0, continuous=None) -> None:
    try:
        with _lock:
            rows = [r for r in _rows() if not _same(r, bucket, filename)]
            rows.append({"bucket": bucket, "filename": filename, "prompt": prompt or "", "pace": pace, "space": space,
                         "source": source, "tries": tries + 1, "at": round(time.time(), 1),
                         "continuous": continuous})
            _save(rows)
    except Exception as e:
        error(f"[clips] could not note the clip of {filename}: {e}")


def finished(bucket: str, filename: str) -> None:
    try:
        with _lock:
            rows = _rows()
            keep = [r for r in rows if not _same(r, bucket, filename)]
            if len(keep) != len(rows):
                _save(keep)
    except Exception as e:
        error(f"[clips] could not cross off the clip of {filename}: {e}")


def resume_pending() -> int:
    """At Flask's start: each clip asked for and not made when the last process stopped, asked for again."""
    from routes.bucketer import bucket_path
    from routes.clips import clips_of
    from routes.generate_handler import animate_still
    with _lock:
        rows = _rows()
        if rows:
            _save([])
    n = 0
    for r in rows:
        bucket, filename, tries = r.get("bucket"), r.get("filename"), int(r.get("tries") or 0)
        try:
            folder = bucket_path(bucket)
            if not filename or not (folder / filename).exists() or clips_of(folder, filename):
                continue
            if tries >= TRIES:
                warning(f"[clips] {filename}: cut short {tries} times; not made")
                continue
            animate_still(bucket, filename, r.get("prompt") or "", r.get("pace"), r.get("space"),
                          source=r.get("source") or "scheduler", _tries=tries, continuous=r.get("continuous"))
            n += 1
        except Exception as e:
            error(f"[clips] could not ask again for the clip of {filename}: {e}")
    if n:
        info(f"[clips] {n} clip(s) asked for before the restart and not made: making them now")
    return n
