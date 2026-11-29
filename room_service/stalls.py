"""Stalls: a log line whenever this process stands still for a second or more.

Device reads time out in clusters (28 Nov: Sonos, show, blinds and Hue within seconds of each other, some sixty times
in a day of live modes), and nothing said whether the devices were slow or room_service was not running. Two clocks
tell them apart: a task on the event loop and a plain thread each sleep TICK_S and see how late they wake.

  the loop late, the thread on time   something blocked the loop (a slow call made on it)
  both late                           the whole process stood still (the GIL held, or the machine)
  neither                             the device was slow

A blocked loop is named: while it is stuck the thread reads where the loop's thread is (its innermost frames), and
the log line carries that. The first night's lines (29 Nov, karaoke) had the loop somewhere different each time (a
socket write, a log line, a stat): not stuck but starved, by another thread of this process (Flask's) keeping the
GIL. So the line also names the busiest other threads over the stall (their share of a CPU, from
/proc/self/task, read every BASE_S and when the loop is late) and where the busiest is. This thread is kept waiting
by the same thing, sometimes for most of a stall, so it names them at its first wake in one, against the reading
from before it, and it is this thread that writes the line (the loop only says how late it woke): by then it has
finished its own reading. Only a log line; nothing is acted on.
"""

from __future__ import annotations

import asyncio
import collections
import logging
import os
import sys
import threading
import time
import traceback

log = logging.getLogger("room_service.stalls")

TICK_S = 0.25
WARN_S = 1.0            # a wake this late is a stall
FRAMES = 5              # of the loop's stack, innermost last, in the log line
BUSY = 3                # other threads named, busiest first
BUSY_MIN = 0.2          # ... of those that used this much of a CPU
BASE_S = 2.0            # every Python thread's CPU time is read this often (~2 ms; ~0.5% of a core when the GIL is fought over)
TICKS = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100


class StallWatch:
    def __init__(self, tick_s: float = TICK_S, warn_s: float = WARN_S) -> None:
        self.tick_s, self.warn_s = tick_s, warn_s
        self.count, self.worst_s, self.last = 0, 0.0, None
        self._late: collections.deque = collections.deque(maxlen=32)     # the thread's late wakes: (when, how late, who was busy)
        self._stop = threading.Event()
        self._task: asyncio.Task | None = None
        self._beat, self._tid = time.monotonic(), 0                      # the loop's last wake, and its thread
        self._where: tuple[float, str] | None = None                     # (which beat, where the loop was stuck)
        self._base: collections.deque = collections.deque(maxlen=3)      # (when, each thread's CPU time then)
        self._noted: collections.deque = collections.deque()             # the loop's late wakes: (when, how late, beat)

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
            late, beat = now - t - self.tick_s, self._beat
            if late >= self.warn_s / 2:                       # this thread was kept waiting too: by whom?
                self._late.append((now, late, self._busy_since(now - late - self.tick_s)))
            elif now - beat >= self.warn_s and (self._where is None or self._where[0] != beat):
                # only the loop is late: where is it, and who has been busy since it stopped?
                self._where = (beat, "; ".join(x for x in (self._stack(self._tid), self._busy_since(beat)) if x))
            elif not self._base or now - self._base[-1][0] >= BASE_S:
                self._base.append((now, self._cpu()))
            while self._noted:                                # the loop woke late: say so, with what was read above
                at, by, stuck = self._noted.popleft()
                self.note(at, by, self._where[1] if self._where and self._where[0] == stuck else "")
            t = now

    def _busy_since(self, then: float) -> str:
        """The busiest other threads since the last reading taken before ``then``."""
        base = next((b for b in reversed(self._base) if b[0] <= then), self._base[0] if self._base else None)
        if base is None:
            return ""
        cpu = self._cpu()                                 # reading it waits for the GIL too: the span ends after it
        return self._busiest(base[1], cpu, time.monotonic() - base[0])

    @staticmethod
    def _stack(ident: int) -> str:
        frame = sys._current_frames().get(ident)
        if frame is None:
            return ""
        rows = traceback.extract_stack(frame)[-FRAMES:]
        return " > ".join(f"{r.filename.rsplit('/', 1)[-1]}:{r.lineno} {r.name}" for r in rows)

    @staticmethod
    def _cpu() -> dict[int, tuple[str, float]]:
        """Every Python thread of this process: native id -> (its kernel name, CPU seconds so far). Only they can
        keep the GIL; and three system calls a thread, because each one hands the GIL over and waits to get it back
        (with open() it was seven, for every thread: 3% of a core in a process that had none to spare)."""
        out = {}
        for tid in [t.native_id for t in threading.enumerate()]:
            if tid is None:
                continue
            try:
                fd = os.open(f"/proc/self/task/{tid}/stat", os.O_RDONLY)
                try:
                    name, _, rest = os.read(fd, 1024).decode("ascii", "replace").rpartition(") ")
                finally:
                    os.close(fd)
                v = rest.split()
                out[tid] = (name.partition("(")[2], (int(v[11]) + int(v[12])) / TICKS)
            except (OSError, ValueError, IndexError):         # a thread that ended meanwhile
                continue
        return out

    def _busiest(self, a: dict, b: dict, span: float) -> str:
        """The other threads that used most CPU between two readings, and where the busiest is now."""
        py = {t.native_id: t for t in threading.enumerate()}
        skip = {threading.get_native_id(), next((n for n, t in py.items() if t.ident == self._tid), -1)}
        used = sorted(((b[n][1] - a[n][1], n) for n in b if n in a and n not in skip), reverse=True)[:BUSY]
        rows = []
        for cpu, n in used:
            if span <= 0 or cpu / span < BUSY_MIN:
                break
            row = f"{py[n].name if n in py else b[n][0]} {min(999, round(100 * cpu / span))}%"
            if not rows and n in py:
                row += f" at {self._stack(py[n].ident)}"
            rows.append(row)
        return "busiest: " + ", ".join(rows) if rows else ""

    async def _loop(self) -> None:
        t = time.monotonic()
        while True:
            await asyncio.sleep(self.tick_s)
            now = time.monotonic()
            late, t, beat = now - t - self.tick_s, now, self._beat
            self._beat = now
            if late >= self.warn_s:
                self._noted.append((now, late, beat))

    def note(self, now: float, late: float, where: str = "") -> None:
        """The loop woke ``late`` s late at ``now``: was the thread late over the same span?"""
        mine = [(l, w) for at, l, w in self._late if now - late - 0.5 <= at <= now + 0.5]     # this thread, over the same span
        whole, who = sum(l for l, _ in mine), max(mine, default=(0.0, ""))[1]
        what = "process" if whole >= late / 2 else "loop"
        self.count, self.worst_s = self.count + 1, max(self.worst_s, late)
        if "busiest: " not in where:                      # not read while it lasted: over the stall, read now
            where = "; ".join(x for x in (where, who or self._busy_since(now - late)) if x)
        self.last = {"at": time.time(), "s": round(late, 1), "what": what, "where": where}
        if what == "process":
            log.warning("stall: the whole process stood still for %.1f s (the GIL held, or the machine)%s", late,
                        f": {where}" if where else "")
        else:
            log.warning("stall: the event loop was blocked for %.1f s (the rest of the process ran)%s", late,
                        f": {where}" if where else "")
