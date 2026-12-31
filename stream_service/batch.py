"""Batch GPU jobs: work that wants a GPU but is not a live session (the first: easing a screen clip onto its still).

Owner, 23 Nov: the renderer is the one place that decides GPU use ("we don't want multiple sessions competing for a
resource that becomes scarce during live mode").  So such work is asked for here and runs where, and as fast as, the
renderer says:

  * only on the GPUs the deployment lists (``--batch-gpus`` in its services/sm-stream.env).  A GPU that also drives a
    desktop is left off the list.  No list: there is no GPU batch work here, and a caller does it its own way;
  * one job at a time per GPU, first come first served, each in its own process (batch_run.py), never in a render
    process;
  * live comes first, by degrees (owner, 24 Dec: "you don't have to wait until a processor is completely unused --
    EVER"): a job runs beside whatever is live and is given a share of the time (``pace``).  While the live frames keep
    time it works flat out; when they start late its share falls, down to SHARE_MIN, and it comes back as they recover.
    It is never stopped.  (Until 24 Dec any live screen kept every job off the GPU, however idle: the clips gave up
    waiting and went to the CPU together, and the PC ran out of memory.)  A job writes its result as a temp file and
    renames it, so one cut short by a restart leaves nothing half made.

  POST   /api/batch {"kind", "args"}  -> 202 the job          (503 no_batch_gpu: nothing listed here)
  GET    /api/batch                   -> {"gpus", "jobs"}
  GET    /api/batch/<id>              -> the job              state: queued | running | done | failed | cancelled
  DELETE /api/batch/<id>              -> the job, cancelled

``kind`` is a module of stream_service/batch_jobs with ``run(args, progress)``; ``args`` go to it untouched.  A
finished job is kept KEEP_S; a restart of the service forgets them all.  No auth, as the rest of the control API.
"""
from __future__ import annotations

import asyncio
import collections
import importlib.util
import itertools
import json
import logging
import os
import signal
import sys
import time
from typing import Callable, Optional, Sequence

log = logging.getLogger("stream_service.batch")

TICK_S = 0.2            # how soon a freed GPU is used
KEEP_S = 600.0          # a finished job stays readable this long
ERR_TAIL = 2000         # of a failed job's stderr
PACE_S = 1.0            # how often a job's share is set again
LATE_OK = 0.02          # the share of live frames that may start late before a job gives way
SHARE_MIN, SHARE_UP = 0.1, 0.1   # a job's smallest share of the time; how much it wins back each PACE_S
NEED_MB = 1200          # GPU memory a job wants free to start (a live scene may have the card nearly full)
QUEUED, RUNNING, DONE, FAILED, CANCELLED = "queued", "running", "done", "failed", "cancelled"


def known_kind(kind: object) -> bool:
    if not isinstance(kind, str) or not kind.isidentifier() or kind.startswith("_"):
        return False
    try:
        return importlib.util.find_spec(f"stream_service.batch_jobs.{kind}") is not None
    except (ImportError, ValueError):
        return False


class Job:
    def __init__(self, jid: str, kind: str, args: dict):
        self.id, self.kind, self.args = jid, kind, args
        self.state = QUEUED
        self.progress = 0.0
        self.gpu: Optional[int] = None
        self.waiting: Optional[str] = None      # why it is not running yet, in plain words
        self.error: Optional[str] = None
        self.created = time.time()
        self.started: Optional[float] = None
        self.finished: Optional[float] = None
        self.proc: Optional[asyncio.subprocess.Process] = None
        self.stopping = False                   # cancelled: its process is being killed
        self.share = 1.0                        # of the time, beside a live session (Batch._pace)
        self.err = collections.deque(maxlen=40)

    def describe(self) -> dict:
        return {"id": self.id, "kind": self.kind, "state": self.state, "progress": round(self.progress, 4),
                "gpu": self.gpu, "waiting": self.waiting, "share": round(self.share, 2), "error": self.error,
                "created": self.created, "started": self.started, "finished": self.finished}


class Batch:
    """``gpus``: where jobs may run.  ``live(gpu)``: {session id: (its frames so far, how many started late)} for the
    sessions on that GPU.  ``free_mb(gpu)``: its free memory, or None if that can't be read."""

    def __init__(self, gpus: Sequence[int], live: Callable[[int], dict], *, free_mb: Callable[[int], Optional[int]] = lambda gpu: None,
                 python: str = sys.executable, keep_s: float = KEEP_S, tick_s: float = TICK_S, pace_s: float = PACE_S):
        self.gpus = list(dict.fromkeys(int(g) for g in gpus))
        self.live, self.free_mb, self.python = live, free_mb, python
        self.keep_s, self.tick_s, self.pace_s = keep_s, tick_s, pace_s
        self._seen: dict[int, tuple[float, dict]] = {}      # gpu -> when its live frames were last read, and what they were
        self._room: dict[int, tuple[float, bool]] = {}      # gpu -> when its memory was last read, and whether a job fits
        self.jobs: dict[str, Job] = {}
        self._ids = itertools.count(1)
        self._tasks: set = set()

    # ---------------------------------------------------------------- the API's side

    def submit(self, kind: str, args: dict) -> Job:
        job = Job(f"b{next(self._ids)}-{os.urandom(3).hex()}", kind, args)
        self.jobs[job.id] = job
        log.info("batch %s (%s) queued", job.id, kind)
        return job

    def cancel(self, jid: str) -> Optional[Job]:
        job = self.jobs.get(jid)
        if job is None:
            return None
        if job.state == QUEUED:
            self._finish(job, CANCELLED)
        elif job.state == RUNNING:
            self._kill(job)
        return job

    def describe(self) -> dict:
        return {"gpus": self.gpus, "jobs": [j.describe() for j in self.jobs.values()]}

    # ---------------------------------------------------------------- the loop

    async def run(self) -> None:
        while True:
            try:
                self.tick()
            except Exception:
                log.exception("batch tick")
            await asyncio.sleep(self.tick_s)

    def tick(self) -> None:
        now = time.time()
        for jid in [j.id for j in self.jobs.values() if j.finished and now - j.finished > self.keep_s]:
            del self.jobs[jid]
        running = {j.gpu: j for j in self.jobs.values() if j.state == RUNNING}
        for gpu, job in running.items():
            self._pace(job, gpu, now)
        queued = [j for j in self.jobs.values() if j.state == QUEUED]
        idle = [g for g in self.gpus if g not in running] if queued else []
        free = [g for g in idle if self._fits(g, now)]
        for job, gpu in zip(queued, free):
            self._start(job, gpu)
        for job in queued[len(free):]:
            job.waiting = "the GPU's memory is full" if idle and not free else "another job is running"

    def _fits(self, gpu: int, now: float) -> bool:
        at, fits = self._room.get(gpu, (0.0, True))
        if now - at >= self.pace_s:
            try:
                mb = self.free_mb(gpu)
            except Exception:
                mb = None
            fits = mb is None or mb >= NEED_MB
            self._room[gpu] = now, fits
        return fits

    def _pace(self, job: Job, gpu: int, now: float) -> None:
        """The job's share of the time, from how the live frames beside it have kept time since the last look."""
        at, before = self._seen.get(gpu, (0.0, {}))
        if now - at < self.pace_s:
            return
        try:
            seen = dict(self.live(gpu))
        except Exception:
            log.exception("batch: the live frames")
            seen = {}
        self._seen[gpu] = now, seen
        if now - at > 5 * self.pace_s:                  # the first look in a while: nothing to compare with yet
            return
        late = max(((l - before[s][1]) / (f - before[s][0]) for s, (f, l) in seen.items()
                    if s in before and f > before[s][0]), default=0.0)
        share = max(SHARE_MIN, job.share * 0.6) if late > LATE_OK else min(1.0, job.share + SHARE_UP)
        if share != job.share:
            job.share = share
            if job.proc is not None and job.proc.stdin is not None and not job.proc.stdin.is_closing():
                job.proc.stdin.write(f"share {share:.3f}\n".encode())

    def _start(self, job: Job, gpu: int) -> None:
        job.state, job.gpu, job.waiting, job.progress, job.share = RUNNING, gpu, None, 0.0, 1.0
        job.started = time.time()
        job.err.clear()
        task = asyncio.ensure_future(self._run(job, gpu))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _run(self, job: Job, gpu: int) -> None:
        env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=str(gpu), PYTHONUNBUFFERED="1")
        try:
            # its own process group, so a kill takes anything it started; batch_run dies with this process
            proc = job.proc = await asyncio.create_subprocess_exec(
                self.python, "-m", "stream_service.batch_run", job.kind, json.dumps(job.args), str(os.getpid()),
                env=env, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE, start_new_session=True)
        except Exception as e:
            self._finish(job, FAILED, f"could not start: {e}")
            return
        if job.stopping:                            # asked to stop while it was being started
            self._signal(proc)
        if job.share < 1.0:                         # set while it was being started
            proc.stdin.write(f"share {job.share:.3f}\n".encode())
        log.info("batch %s (%s) running on GPU %d, pid %d", job.id, job.kind, gpu, proc.pid)

        async def out() -> None:
            async for line in proc.stdout:
                word, _, value = line.decode("utf-8", "replace").strip().partition(" ")
                if word == "progress":
                    try:
                        job.progress = min(1.0, max(job.progress, float(value)))
                    except ValueError:
                        pass

        async def err() -> None:
            async for line in proc.stderr:
                job.err.append(line.decode("utf-8", "replace").rstrip())

        await asyncio.gather(out(), err(), return_exceptions=True)
        code = await proc.wait()
        job.proc = None
        if job.stopping:
            self._finish(job, CANCELLED)
        elif code == 0:
            job.progress = 1.0
            self._finish(job, DONE)
        else:
            self._finish(job, FAILED, ("\n".join(job.err) or f"exit {code}")[-ERR_TAIL:])

    def _kill(self, job: Job) -> None:
        job.stopping = True
        if job.proc is not None:
            self._signal(job.proc)

    @staticmethod
    def _signal(proc: asyncio.subprocess.Process) -> None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass

    def _finish(self, job: Job, state: str, error: Optional[str] = None) -> None:
        job.state, job.error, job.finished, job.waiting = state, error, time.time(), None
        took = f" in {job.finished - job.started:.1f} s" if job.started else ""
        (log.warning if state == FAILED else log.info)("batch %s (%s) %s%s%s", job.id, job.kind, state, took,
                                                       f": {error[-300:]}" if error else "")

    async def close(self) -> None:
        for job in self.jobs.values():
            if job.state == RUNNING:
                self._kill(job)
        if self._tasks:
            await asyncio.wait(list(self._tasks), timeout=5.0)
