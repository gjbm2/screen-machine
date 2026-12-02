"""Loop watch: when the control's asyncio loop stops answering, log where its thread was.

1 Dec: the control's loop went 97-134 ms without answering at cues and session starts (an outside probe of /healthz at
20 Hz), and the same loop relays every TV's media (workers.py posts each packet onto it), so both TV pages' 120 ms
buffers ran dry in the same second.  This finds what holds it.

A heartbeat on the loop every TICK_S stamps the time; a daemon thread checks the stamp every TICK_S, and while it is more
than BLOCK_MS old samples the loop thread's Python stack (sys._current_frames) every SAMPLE_S.  When the loop answers
again, a block of LOG_MS or more is logged once: its length and the places seen most often (the innermost frame and
the innermost few in this package), and what the process's other threads were doing meanwhile (``others``: a loop
thread found in select() or a stat while held is waiting for the GIL, so the thread that had it is the cause; idle
waits are left out).  Diagnostics only: it never changes what the loop does.  ``stats()`` (/api/diag
``loop``): blocks seen, the worst, the last few.
"""
from __future__ import annotations

import collections
import logging
import sys
import threading
import time
from typing import Any, Optional

log = logging.getLogger("stream_service.loopwatch")

TICK_S = 0.01
BLOCK_MS = 40.0          # the stamp this old: the loop is held, start sampling
LOG_MS = 60.0            # a block this long is logged
SAMPLE_S = 0.005
IDLE = ("wait", "select", "poll", "_wait", "get", "sleep", "accept", "recv", "recv_into", "_recv", "read", "readinto",
        "epoll", "_worker", "_run_once", "acquire", "join", "_bootstrap_inner", "serve_forever", "_poll")
PKG = "stream_service"
DEPTH = 4                # frames of this package per place


def where(frame: Any) -> str:
    """The innermost frame, then the innermost DEPTH frames in this package: "json/encoder.py:257 iterencode <
    sessions.py:1234 _pick < ..."."""
    out: list[str] = []
    inner = None
    f = frame
    while f is not None and len(out) < DEPTH:
        co = f.f_code
        fn = co.co_filename.replace("\\", "/")
        here = f"{'/'.join(fn.split('/')[-2:])}:{f.f_lineno} {co.co_name}"
        if inner is None:
            inner = here
        if f"/{PKG}/" in fn and here != inner:
            out.append(here)
        f = f.f_back
    return " < ".join([inner or "?"] + out)


class LoopWatch:
    def __init__(self, loop: Any, name: str = "control"):
        self.loop = loop
        self.name = name
        self.beat = time.monotonic()
        self.tid: Optional[int] = None
        self.blocks = 0
        self.worst_ms = 0.0
        self.last: collections.deque = collections.deque(maxlen=8)
        self._stop = threading.Event()

    def start(self) -> "LoopWatch":
        """Call on the loop's thread."""
        self.tid = threading.get_ident()
        self.beat = time.monotonic()
        self.loop.call_soon(self._tick)
        threading.Thread(target=self._run, name=f"loopwatch-{self.name}", daemon=True).start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _tick(self) -> None:
        self.beat = time.monotonic()
        if not self._stop.is_set():
            self.loop.call_later(TICK_S, self._tick)

    def _run(self) -> None:
        while not self._stop.is_set():
            time.sleep(TICK_S)
            t0 = self.beat
            if (time.monotonic() - t0) * 1000.0 < BLOCK_MS:
                continue
            seen: collections.Counter = collections.Counter()
            others: collections.Counter = collections.Counter()
            me = threading.get_ident()
            while not self._stop.is_set() and self.beat == t0:
                frames = sys._current_frames()
                names = {t.ident: t.name for t in threading.enumerate()}
                for tid, f in frames.items():
                    try:
                        if tid == self.tid:
                            seen[where(f)] += 1
                        elif tid != me and f.f_code.co_name not in IDLE:
                            others[f"[{names.get(tid, tid)}] {where(f)}"] += 1
                    except Exception:   # noqa: BLE001 - a frame torn down under us: skip the sample
                        pass
                del frames
                time.sleep(SAMPLE_S)
            ms = (self.beat - t0) * 1000.0
            if ms < LOG_MS:
                continue
            self.blocks += 1
            self.worst_ms = max(self.worst_ms, ms)
            top = seen.most_common(3)
            n = max(1, sum(seen.values()))
            oth = others.most_common(4)
            self.last.append({"t": round(time.time(), 3), "ms": round(ms, 1),
                              "where": [{"share": round(c / n, 2), "at": w} for w, c in top],
                              "others": [{"share": round(c / n, 2), "at": w} for w, c in oth]})
            log.warning("%s loop held %.0f ms: %s || others: %s", self.name, ms,
                        " | ".join(f"{100 * c / n:.0f}% {w}" for w, c in top) or "no stack seen",
                        " | ".join(f"{100 * c / n:.0f}% {w}" for w, c in oth) or "idle")

    def stats(self) -> dict:
        return {"blocks": self.blocks, "worst_ms": round(self.worst_ms, 1), "log_ms": LOG_MS, "last": list(self.last)}
