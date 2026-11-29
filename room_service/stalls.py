"""Stalls: a log line whenever this process stands still for a second or more.

Device reads time out in clusters (28 Nov: Sonos, show, blinds and Hue within seconds of each other, some sixty times
in a day of live modes), and nothing said whether the devices were slow or room_service was not running. Two clocks
tell them apart: a task on the event loop and a plain thread each sleep TICK_S and see how late they wake.

  the loop late, the thread on time   something blocked the loop (a slow call made on it)
  both late                           the whole process stood still (the GIL held, or the machine)
  neither                             the device was slow

A blocked loop is named: while it is stuck the thread reads where the loop's thread is (its innermost frames), and
the log line carries that. Only a log line; nothing is acted on.
"""

from __future__ import annotations

import asyncio
import collections
import logging
import sys
import threading
import time
import traceback

log = logging.getLogger("room_service.stalls")

TICK_S = 0.25
WARN_S = 1.0            # a wake this late is a stall
FRAMES = 5              # of the loop's stack, innermost last, in the log line


class StallWatch:
    def __init__(self, tick_s: float = TICK_S, warn_s: float = WARN_S) -> None:
        self.tick_s, self.warn_s = tick_s, warn_s
        self.count, self.worst_s, self.last = 0, 0.0, None
        self._late: collections.deque = collections.deque(maxlen=32)     # the thread's late wakes: (when, how late)
        self._stop = threading.Event()
        self._task: asyncio.Task | None = None
        self._beat, self._tid = time.monotonic(), 0                      # the loop's last wake, and its thread
        self._where: tuple[float, str] | None = None                     # (which beat, where the loop was stuck)

    def start(self) -> None:
        self._beat, self._tid = time.monotonic(), threading.get_ident()
        threading.Thread(target=self._thread, name="room-stall-watch", daemon=True).start()
        self._task = asyncio.ensure_future(self._loop())

    def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            self._task.cancel()

    def _thread(self) -> None:
        t = time.monotonic()
        while not self._stop.wait(self.tick_s):
            now = time.monotonic()
            if now - t - self.tick_s >= self.warn_s / 2:
                self._late.append((now, now - t - self.tick_s))
            elif now - self._beat >= self.warn_s and (self._where is None or self._where[0] != self._beat):
                self._where = (self._beat, self._stack())     # the loop is stuck and this thread is not: where?
            t = now

    def _stack(self) -> str:
        frame = sys._current_frames().get(self._tid)
        if frame is None:
            return ""
        rows = traceback.extract_stack(frame)[-FRAMES:]
        return " > ".join(f"{r.filename.rsplit('/', 1)[-1]}:{r.lineno} {r.name}" for r in rows)

    async def _loop(self) -> None:
        t = time.monotonic()
        while True:
            await asyncio.sleep(self.tick_s)
            now = time.monotonic()
            late, t, beat = now - t - self.tick_s, now, self._beat
            self._beat = now
            if late >= self.warn_s:
                await asyncio.sleep(self.tick_s)          # the thread wakes from the same stall about now
                self.note(now, late, self._where[1] if self._where and self._where[0] == beat else "")
                t = time.monotonic()

    def note(self, now: float, late: float, where: str = "") -> None:
        """The loop woke ``late`` s late at ``now``: was the thread late over the same span?"""
        whole = max((l for at, l in self._late if now - late - 1.0 <= at <= now + 1.0), default=0.0)
        what = "process" if whole >= late / 2 else "loop"
        self.count, self.worst_s = self.count + 1, max(self.worst_s, late)
        self.last = {"at": time.time(), "s": round(late, 1), "what": what, "where": where}
        if what == "process":
            log.warning("stall: the whole process stood still for %.1f s (the GIL held, or the machine)", late)
        else:
            log.warning("stall: the event loop was blocked for %.1f s (the rest of the process ran)%s", late,
                        f": {where}" if where else "")
