"""A restart never loses an important block (owner, 3 Dec: "this can't happen. a restart can't fuck a daily scheduler").

The instruction queue lives in memory, so a Flask restart used to drop whatever block was running: on 3 Dec the
cloud's 03:00 Commission_day was 10 s into its eight pictures when Flask restarted, its RunPod jobs were cancelled
as "left running by a restart", and the screens kept the previous day's set all day.

So every important block (an important or urgent+important trigger's) is written down when it is queued, here, and
crossed off when its last step has run (or a terminate ends it). When a destination's loop starts again
(scheduler_step's first pass) whatever is still written down is queued again, from its first step, as it was
(its event's context included): the block is re-run whole, which for a commission means its pictures are made
after all. At most MAX_ATTEMPTS times, and only within MAX_AGE_S of when it was first queued, so a block that
itself brings Flask down can't loop. A deliberate stop or unload (clear_instruction_queue) crosses everything off.

One small file per destination, beside the scheduler's state file: <state dir>/inflight/<dest>.json.
"""
from __future__ import annotations

import json
import os
import threading
import time
from typing import Any, Dict, List, Optional

from utils.logger import error, info

MAX_ATTEMPTS = 3          # times a block is re-run after restarts
MAX_AGE_S = 18 * 3600     # a block older than this is not re-run (e.g. Flask down most of a day)

_lock = threading.Lock()
_open: Dict[str, set] = {}   # block ids written down, per destination (done() touches the file only for these)


def _path(dest: str) -> str:
    from routes import scheduler_utils as su
    return os.path.join(os.path.dirname(su.get_scheduler_storage_path(dest)), "inflight", f"{dest}.json")


def _read(dest: str) -> List[Dict[str, Any]]:
    try:
        with open(_path(dest)) as f:
            rows = json.load(f)
        return rows if isinstance(rows, list) else []
    except FileNotFoundError:
        return []
    except Exception as e:
        error(f"[inflight] {dest}: unreadable ({e}); starting afresh")
        return []


def _write(dest: str, rows: List[Dict[str, Any]]) -> None:
    p = _path(dest)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w") as f:
        json.dump(rows, f, default=str)
    os.replace(tmp, p)


def record(dest: str, block_id: Optional[str], instructions: List[Dict[str, Any]], source: str, urgent: bool,
           attempts: int = 0, first_at: Optional[float] = None) -> None:
    """An important block was queued."""
    if not block_id or not instructions:
        return
    try:
        with _lock:
            rows = [r for r in _read(dest) if r.get("block") != block_id]
            _open.setdefault(dest, set()).add(block_id)
            rows.append({"block": block_id, "source": source, "urgent": bool(urgent), "instructions": instructions,
                         "attempts": attempts, "first_at": first_at or time.time()})
            _write(dest, rows)
    except Exception as e:
        error(f"[inflight] {dest}: could not record {source}: {e}")


def done(dest: str, block_id: Optional[str]) -> None:
    """The block's last step has run (or it was terminated)."""
    if not block_id or block_id not in _open.get(dest, ()):
        return
    try:
        with _lock:
            _open[dest].discard(block_id)
            rows = _read(dest)
            keep = [r for r in rows if r.get("block") != block_id]
            if len(keep) != len(rows):
                _write(dest, keep)
    except Exception as e:
        error(f"[inflight] {dest}: could not cross off a block: {e}")


def clear(dest: str) -> None:
    """A deliberate stop or unload: nothing is re-run."""
    try:
        with _lock:
            _open.pop(dest, None)
            if os.path.exists(_path(dest)):
                _write(dest, [])
    except Exception as e:
        error(f"[inflight] {dest}: could not clear: {e}")


def resume(dest: str, queue) -> int:
    """The loop is starting: queue again every block a restart cut short. Returns how many."""
    try:
        with _lock:
            rows = _read(dest)
            _open.pop(dest, None)
            if not rows:
                return 0
            _write(dest, [])
    except Exception as e:
        error(f"[inflight] {dest}: could not read what was running: {e}")
        return 0
    n = 0
    now = time.time()
    for r in rows:
        src, tries = r.get("source") or "a block", int(r.get("attempts") or 0) + 1
        first_at = float(r.get("first_at") or now)
        if tries > MAX_ATTEMPTS:
            error(f"[inflight] {dest}: {src} was cut short {tries - 1} times; not running it again")
            continue
        if now - first_at > MAX_AGE_S:
            info(f"[inflight] {dest}: {src} was cut short {int((now - first_at) / 3600)} h ago; too old to run again")
            continue
        block_id = queue.push_block(r.get("instructions") or [], important=True, urgent=bool(r.get("urgent")))
        record(dest, block_id, r.get("instructions") or [], src, bool(r.get("urgent")), attempts=tries,
               first_at=first_at)
        info(f"[inflight] {dest}: {src} was cut short by a restart; running it again from the start (attempt {tries})")
        n += 1
    return n
