"""One batch job in its own process (batch.py): python -m stream_service.batch_run <kind> <json args> <control pid>.

The job is stream_service/batch_jobs/<kind>.py ``run(args, progress)``: it does the work or raises; ``progress(0..1)``
now and then.  This process sees one GPU only, as device 0 (CUDA_VISIBLE_DEVICES, set by batch.py).  Beside a live
session it gets a share of the time: the control sends "share <0-1>" on stdin, and the job calls ``pace()`` after each
piece of work (a frame), which rests for as long as that share asks.  The job may be killed at any moment (cancelled, a
restart): it writes its result as a temp file and renames it at the end.  It dies with the control, and runs niced so
the control's threads stay ahead of it.
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import threading
import time

REST_MAX_S = 1.0        # the longest single rest: a new share is taken up soon
_share = 1.0
_worked_from = None


def _listen(stream) -> None:
    global _share
    for line in stream:
        word, _, value = line.partition(" ")
        if word == "share":
            try:
                _share = min(1.0, max(0.05, float(value)))
            except ValueError:
                pass


def pace() -> None:
    """Called by a job after each piece of work: rests so that work is ``share`` of the time."""
    global _worked_from
    now = time.monotonic()
    if _share < 1.0 and _worked_from is not None:
        time.sleep(min(REST_MAX_S, (now - _worked_from) * (1.0 / _share - 1.0)))
    _worked_from = time.monotonic()


def main(argv: list[str]) -> None:
    kind, args, parent = argv[0], json.loads(argv[1]), int(argv[2]) if len(argv) > 2 else 0
    try:                                        # as a render worker: killed when the control goes
        import ctypes
        import signal

        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGKILL, 0, 0, 0)    # PR_SET_PDEATHSIG
    except Exception:
        pass
    if parent and os.getppid() != parent:
        os._exit(0)
    try:
        os.nice(10)
    except OSError:
        pass
    out = sys.stdout

    def progress(p: float) -> None:
        out.write(f"progress {float(p):.4f}\n")
        out.flush()

    sys.stdout = sys.stderr                     # a job's own prints must not be read as progress
    asks = os.fdopen(os.dup(0), "r")            # the control's words, kept from the ffmpegs a job starts
    nul = os.open(os.devnull, os.O_RDONLY)
    os.dup2(nul, 0)
    os.close(nul)
    threading.Thread(target=_listen, args=(asks,), daemon=True).start()
    importlib.import_module(f"stream_service.batch_jobs.{kind}").run(args, progress)


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("stream_service")          # started by the live service (smconfig/devices.py)
    sys.modules["stream_service.batch_run"] = sys.modules["__main__"]     # the jobs import pace() from here
    main(sys.argv[1:])
