"""Lets Flask's karaoke worker slow a karaoke tool down while something plays live (routes/karaoke/pace.py).

install() after torch is imported: every module's forward then checks the clock, and after each RUN_S of work it
waits for the GPU to finish what it was given (so nothing is left queued) and sleeps long enough that the tool has
only ``share`` of the time. The share is read from the file SM_PACE_FILE names (the worker rewrites it each second;
re-read here every 0.5 s); no file, or 1.0: flat out. Never fails the tool.

A tool whose GPU work is not torch (transcribe.py's faster-whisper: CTranslate2) has no forward to hook: it calls a
Pacer after each of its GPU calls instead, to the same share.
"""
from __future__ import annotations

import os
import time

RUN_S = float(os.environ.get("SM_PACE_RUN_S") or 0.1)   # GPU work between sleeps (a live screen on the GPU waits
                                                        # behind a burst: shorter bursts, shorter waits)
MAX_SLEEP_S = 2.0
_installed = False


def read_share(path: str | None) -> float:
    """The share the worker last wrote into ``path``, 0.05-1; 1.0 when there is no file or nothing readable in it."""
    if not path:
        return 1.0
    try:
        with open(path) as f:
            return max(0.05, min(1.0, float(f.read().strip() or 1)))
    except (OSError, ValueError):
        return 1.0


def install() -> None:
    global _installed
    path = os.environ.get("SM_PACE_FILE")
    if not path or _installed:
        return
    try:
        import torch
        if not torch.cuda.is_available():
            return
    except Exception:
        return
    st = {"t": time.monotonic(), "share": 1.0, "read": 0.0}

    def share() -> float:
        now = time.monotonic()
        if now - st["read"] >= 0.5:
            st["read"] = now
            st["share"] = read_share(path)
        return st["share"]

    def hook(_mod, _inp, _out):
        if time.monotonic() - st["t"] < RUN_S:
            return
        s = share()
        if s < 1.0:
            torch.cuda.synchronize()
            ran = time.monotonic() - st["t"]
            time.sleep(min(MAX_SLEEP_S, ran * (1.0 / s - 1.0)))
        st["t"] = time.monotonic()

    torch.nn.modules.module.register_module_forward_hook(hook)
    _installed = True


class Pacer:
    """The same pacing for a tool whose GPU work is not torch (CTranslate2: tools/karaoke/transcribe.py). Call it each
    time a piece of GPU work has returned (CTranslate2's calls return when the GPU has finished them, so there is
    nothing to wait for): after RUN_S of work it sleeps so that the tool has only ``share`` of the time. No
    SM_PACE_FILE: it never sleeps. ``clock`` and ``sleep`` are for tests."""

    def __init__(self, path: str | None = None, clock=time.monotonic, sleep=time.sleep) -> None:
        self.path = os.environ.get("SM_PACE_FILE") if path is None else path
        self.clock, self.sleep = clock, sleep
        self.t = clock()
        self._share, self._read = 1.0, None
        self.slept = 0.0

    def share(self) -> float:
        now = self.clock()
        if self._read is None or now - self._read >= 0.5:
            self._read = now
            self._share = read_share(self.path)
        return self._share

    def __call__(self) -> float:
        """Sleeps what the share asks for the work since the last call; returns the seconds slept."""
        if not self.path:
            return 0.0
        ran = self.clock() - self.t
        if ran < RUN_S:
            return 0.0
        s, d = self.share(), 0.0
        if s < 1.0:
            d = min(MAX_SLEEP_S, ran * (1.0 / s - 1.0))
            self.sleep(d)
            self.slept += d
        self.t = self.clock()
        return d

    def wrap(self, obj, names: tuple[str, ...]):
        """``obj`` with each method in ``names`` paced after it returns; everything else passes through."""
        pacer = self

        class Paced:
            def __getattr__(self, k):
                v = getattr(obj, k)
                if k not in names:
                    return v

                def call(*a, **kw):
                    try:
                        return v(*a, **kw)
                    finally:
                        pacer()
                return call
        return Paced()
