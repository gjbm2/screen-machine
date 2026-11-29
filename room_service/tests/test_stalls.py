"""The stall watch: a blocked loop and a process that stood still are told apart, and a quiet service says nothing."""

from __future__ import annotations

import asyncio
import logging
import time

from room_service.stalls import StallWatch


def test_a_blocked_loop_is_logged_as_the_loop(caplog):
    async def go():
        w = StallWatch(tick_s=0.02, warn_s=0.2)
        w.start()
        await asyncio.sleep(0.1)
        assert w.count == 0                               # nothing while all is well
        time.sleep(0.5)                                   # a slow call made on the loop; the thread keeps its time
        await asyncio.sleep(0.15)
        w.stop()
        return w

    with caplog.at_level(logging.WARNING, logger="room_service.stalls"):
        w = asyncio.run(go())
    assert w.count == 1 and w.last["what"] == "loop" and 0.3 <= w.worst_s <= 1.0
    assert "event loop was blocked" in caplog.text
    assert "test_stalls.py" in w.last["where"] and w.last["where"].split(";")[0].endswith(" go")   # ... and names where


def test_a_stalls_line_names_the_thread_that_was_busy():
    import threading

    stop = threading.Event()

    def spin():
        while not stop.is_set():
            sum(range(2000))

    async def go():
        w = StallWatch(tick_s=0.02, warn_s=0.4)
        w.start()
        await asyncio.sleep(0.05)
        time.sleep(1.0)
        await asyncio.sleep(0.1)
        w.stop()
        return w

    threading.Thread(target=spin, name="the-hog", daemon=True).start()
    try:
        w = asyncio.run(go())
    finally:
        stop.set()
    assert w.count >= 1 and "busiest: the-hog " in w.last["where"] and " spin" in w.last["where"]


def test_a_process_that_stood_still_is_told_apart():
    w = StallWatch(warn_s=1.0)
    now = time.monotonic()
    w._late.append((now + 0.01, 3.9, "busiest: waitress-3 97%"))     # the thread woke late over the same span
    w.note(now, 4.0)
    assert w.last["what"] == "process" and (w.count, w.worst_s) == (1, 4.0) and "waitress-3" in w.last["where"]
    w._late.append((now - 60.0, 5.0, ""))                 # an old one says nothing about this stall
    w._late.popleft()
    w.note(now, 2.0)
    assert w.last["what"] == "loop" and w.count == 2
