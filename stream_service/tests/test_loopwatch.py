"""loopwatch: a held control loop is seen, measured and placed (1 Dec: the TVs' media waited on it)."""
from __future__ import annotations

import asyncio
import time

from stream_service import loopwatch
from stream_service.loopwatch import LoopWatch


def _hold_the_loop_for(s: float) -> None:
    time.sleep(s)


async def _run() -> LoopWatch:
    w = LoopWatch(asyncio.get_running_loop(), "test").start()
    await asyncio.sleep(0.1)
    assert w.blocks == 0                              # a free loop: nothing
    _hold_the_loop_for(0.15)
    await asyncio.sleep(0.1)
    _hold_the_loop_for(0.02)                          # under BLOCK_MS: not a block
    await asyncio.sleep(0.1)
    w.stop()
    return w


def test_a_held_loop_is_logged_with_where_it_was(caplog):
    caplog.set_level("WARNING", logger="stream_service.loopwatch")
    w = asyncio.run(_run())
    st = w.stats()
    assert st["blocks"] == 1 and 140 <= st["worst_ms"] < 400
    top = st["last"][0]["where"][0]
    assert "_hold_the_loop_for" in top["at"] and top["share"] > 0.5
    assert any("loop held" in r.message and "_hold_the_loop_for" in r.message for r in caplog.records)
    assert isinstance(st["last"][0]["others"], list)


def _spin(stop) -> None:
    while not stop.is_set():
        sum(range(1000))


def test_a_busy_other_thread_is_named():
    import threading

    stop = threading.Event()

    async def run() -> LoopWatch:
        w = LoopWatch(asyncio.get_running_loop(), "test").start()
        t = threading.Thread(target=_spin, args=(stop,), name="spinner", daemon=True)
        t.start()
        await asyncio.sleep(0.05)
        _hold_the_loop_for(0.15)
        await asyncio.sleep(0.05)
        stop.set()
        w.stop()
        return w

    w = asyncio.run(run())
    oth = w.stats()["last"][0]["others"]
    assert any("[spinner]" in o["at"] and "_spin" in o["at"] for o in oth)
    assert loopwatch.LOG_MS == 60.0
