"""When the engine runs. ``Supervisor`` decides (no I/O, its own clock); ``EngineProcess`` does it.

    OFF --wanted--> STARTING --picture--> LIVE --last viewer gone--> IDLE --idle_s--> STOPPING --exited--> OFF
                        |                   |                          `--viewer--> LIVE
                        `----- FAILED <-----'   (retries while wanted)
    LIVE or IDLE --another scene, the quick way--> CHANGING --picture--> LIVE   (rule 9)

Rules:
1. *Wanted* = someone is watching, or ``start()`` was called; never after ``stop()`` (until a new viewer or ``start()``)
   and never once closing. ``start()`` is used up when the engine has loaded: from there the idle time decides.
2. One process at a time: nothing is started while the last one is alive. One that should be dead (OFF, FAILED) is killed,
   again every ``KILL_AGAIN_S``.
3. STARTING ends with the first video frame if anyone is watching, else (viewers left, or a warm start) at IDLE once the
   engine has loaded: a start is never thrown away half way, except by ``stop()``.
4. No picture ``start_s`` after a start, no video for ``VIDEO_GAP_S`` while LIVE (``FIRST_GAP_S`` until this engine's picture has lasted ``STEADY_S``), or the control link gone for ``LINK_GAP_S``
   once loaded: the engine is killed and that is a failure. So is an exit while STARTING or LIVE.
5. After a failure the next start waits RETRY_S by the number of failures in a row; a picture that lasted ``STEADY_S``
   clears the count, so a crash in a good run is retried after the first wait. Viewers coming and going do not shorten it.
6. The engine leaving while IDLE is not a failure: OFF.
7. STOPPING: ``quit``, terminate after ``QUIT_S``, kill after ``TERM_S`` more: inside scripts/ctl's 15 s. One still loading
   cannot hear ``quit`` and is terminated at once. A viewer who comes now gets a new engine when this one has gone.
8. ``change()``: the next engine is to show something else. The one running stops as in 7, the next start follows by rule 1, and
   what went wrong with the old scene does not hold up the new one.
9. ``change(quick=True)`` from LIVE or IDLE, when ``change_s`` is set: the engine that is running is asked to open the other scene
   itself (``Process.change``) and the state is CHANGING. Its link goes and comes back (``link_lost``, ``engine_loaded``); the first
   picture after that is LIVE (IDLE if nobody watches by then), and its materials are new again (``FIRST_GAP_S``). If the engine
   says no (``change_failed``), or there is no picture ``change_s`` after the change began, it is rule 8 after all: stop and start.
   That is not counted as a failure. Nor is an engine that ends while CHANGING: the next one starts at once. After ``QUICK_TRIES``
   changes in a row that ran out of time or ended the engine, the quick way is not tried again (``quick_off`` says why; a
   refusal does not count, and one that reaches its picture clears the count).
"""
from __future__ import annotations

import asyncio
import ctypes
import logging
import os
import signal
import subprocess
import time
from pathlib import Path
from typing import Callable, Protocol

log = logging.getLogger("aquarium.supervisor")

OFF, STARTING, LIVE, IDLE, CHANGING, STOPPING, FAILED = "off", "starting", "live", "idle", "changing", "stopping", "failed"
RETRY_S = (1.0, 10.0, 30.0, 60.0)
VIDEO_GAP_S = 10.0          # a shader compiled on the way can hold a frame for seconds; a restart costs a minute
FIRST_GAP_S = 120.0         # in a new engine: a card builds each material the first time it draws it, and a kill throws that away
LINK_GAP_S = 10.0
STEADY_S = 60.0
QUICK_TRIES = 2             # quick changes in a row that may go wrong before every change is a stop and start again
QUIT_S, TERM_S, KILL_AGAIN_S = 6.0, 2.0, 5.0
RECHECK_S = 5.0             # something the engine needs is missing: look again this often while wanted


class Process(Protocol):
    alive: bool
    def spawn(self) -> None: ...
    def change(self) -> None: ...
    def quit(self) -> None: ...
    def terminate(self) -> None: ...
    def kill(self) -> None: ...


class Supervisor:
    def __init__(self, proc: Process, missing: Callable[[], str | None], *, idle_s: float, start_s: float,
                 change_s: float = 0.0, clock: Callable[[], float] = time.monotonic):
        self.proc, self.missing, self.clock = proc, missing, clock
        self.idle_s, self.start_s = idle_s, start_s
        self.change_s = change_s        # how long a change inside the running engine may take to show a picture; 0: never tried
        self.changed = False            # CHANGING: the engine's link is back and set up for the new scene
        self.quick_off = ""             # why the quick way is no longer tried
        self.quick_fails, self.quick_fault = 0, ""      # how many in a row went wrong, and how the last one did
        self.changes = 0                # quick changes that reached a picture
        self.swap_s = 5.0               # how long the last one took, for the next one's estimate
        self.state, self.why, self.since = OFF, "", clock()
        self.viewers = 0
        self.warm = self.blocked = self.closing = False
        self.unavailable = False        # FAILED because something is missing, not because it broke
        self.loaded = False             # the engine's control link is up and set up
        self.link_lost_at: float | None = None
        self.last_video = 0.0
        self.steady = False             # this engine has shown a picture for STEADY_S on end: its materials are built
        self.failures, self.retry_at = 0, 0.0
        self.starts = 0
        self.load_s = 22.0              # how long the last start took, for the next one's estimate
        self.killed_at = float("-inf")
        self.terminated_at: float | None = None

    @property
    def wanted(self) -> bool:
        return (self.viewers > 0 or self.warm) and not self.blocked and not self.closing

    # -- what happens

    def set_viewers(self, n: int) -> None:
        if n > self.viewers:
            self.blocked = False
        self.viewers = n
        if self.state == LIVE and n == 0:
            self._go(IDLE)
        elif self.state == IDLE and n > 0:
            self.last_video = self.clock()
            self._go(LIVE)
        self.tick()

    def start(self) -> None:
        self.blocked, self.warm = False, self.state not in (LIVE, IDLE)
        self.tick()

    def stop(self) -> None:
        self.blocked, self.warm = True, False
        if self.state in (STARTING, LIVE, IDLE, CHANGING):
            self._stopping("stopped by hand")
        self.tick()

    def change(self, why: str, quick: bool = False) -> None:
        """quick: the caller knows the engine is set up and listening, so it can be asked to change by itself."""
        quick = (quick and self.change_s > 0 and not self.quick_off and self.state in (LIVE, IDLE) and self.loaded
                 and self.link_lost_at is None)
        self.failures, self.retry_at, self.link_lost_at = 0, 0.0, None
        if quick:
            self._go(CHANGING, why)
            self.changed = self.steady = False
            self.proc.change()
        elif self.state in (STARTING, LIVE, IDLE, CHANGING):
            self._stopping(why)
        self.tick()

    def change_failed(self, why: str) -> None:
        """The engine would not open the other scene by itself: the long way."""
        if self.state == CHANGING:
            log.info("the engine does not change by itself (%s): stopping it and starting another", why)
            self._stopping(self.why)
            self.tick()

    def forgive(self) -> None:
        """What went wrong is long ago: the next start does not wait for it."""
        self.failures, self.retry_at = 0, 0.0

    def close(self) -> None:
        """The service is ending."""
        self.closing = True
        if self.state in (STARTING, LIVE, IDLE, CHANGING):
            self._stopping("the service is stopping")
        self.tick()

    def engine_loaded(self) -> None:
        self.loaded, self.link_lost_at = True, None
        self.changed = self.state == CHANGING
        self.tick()

    def link_lost(self) -> None:
        if self.state == CHANGING:
            self.loaded = False             # as it should: the engine lets go of the old scene. change_s is the only clock
        elif self.loaded and self.link_lost_at is None:
            self.link_lost_at = self.clock()

    def video(self) -> None:
        if self.state == CHANGING and not self.changed:
            return                          # the last of the old scene
        self.last_video = self.clock()
        self.steady = self.steady or (self.state == LIVE and self.last_video - self.since > STEADY_S)
        if self.state == STARTING and self.viewers > 0:
            self.load_s = self.last_video - self.since
            self.warm = False
            self._go(LIVE)
        elif self.state == CHANGING and self.viewers > 0:
            self.swap_s, self.changes, self.quick_fails = self.last_video - self.since, self.changes + 1, 0
            self.warm = False
            log.info("the engine changed scene by itself in %.1f s", self.swap_s)
            self._go(LIVE)

    def exited(self, how: str) -> None:
        if self.state in (STARTING, LIVE):
            self._fail(f"the engine stopped ({how})")
        elif self.state == CHANGING:
            self._quick_failed(f"the engine stopped while changing scene ({how})")
            self._go(OFF, self.why)         # and the next one starts at once, with the new scene
        elif self.state == IDLE:
            self._go(OFF, f"the engine stopped while idle ({how})")
        elif self.state == STOPPING:
            self._go(OFF, self.why)
        self.tick()

    def tick(self) -> None:
        now = self.clock()
        if self.state == STARTING and self.loaded and not self.viewers:
            self.warm = False
            self._go(IDLE)
        if self.state == CHANGING:
            if self.changed and not self.viewers:
                self.warm = False
                self._go(IDLE)
            elif now - self.since > self.change_s:
                self._quick_failed(f"no picture {self.change_s:.0f} s after a change of scene")
                self._stopping(self.why)
        if self.state in (STARTING, LIVE, IDLE):
            if self.link_lost_at is not None and now - self.link_lost_at > LINK_GAP_S:
                self._fail("the engine's link was lost")
            elif self.state == STARTING and now - self.since > self.start_s:
                self._fail(f"no picture {self.start_s:.0f} s after the start")
            elif self.state == LIVE and now - self.last_video > self._gap():
                self._fail(f"no video for {self._gap():.0f} s")
            elif self.state == LIVE and self.failures and now - self.since > STEADY_S:
                self.failures = 0
            elif self.state == IDLE and now - self.since >= self.idle_s:
                self._stopping("nobody is watching")
        if self.state == STOPPING:
            self._stop_steps(now)
        if self.state in (OFF, FAILED):
            self._maybe_start(now)

    def _quick_failed(self, how: str) -> None:
        self.quick_fails, self.quick_fault = self.quick_fails + 1, how
        if self.quick_fails >= QUICK_TRIES:
            self.quick_off = f"{how}, {self.quick_fails} times running"
        log.warning("%s: the engine is stopped and started instead%s", how,
                    "; changes go that way from now on" if self.quick_off else "")

    def _gap(self) -> float:
        return VIDEO_GAP_S if self.steady else FIRST_GAP_S

    # -- how

    def _go(self, state: str, why: str = "") -> None:
        if state != self.state:
            log.info("engine %s -> %s%s", self.state, state, f": {why}" if why else "")
            self.since = self.clock()
        self.state, self.why, self.unavailable = state, why, False

    def _fail(self, why: str) -> None:
        now = self.clock()
        self.failures += 1
        self.retry_at = now + RETRY_S[min(self.failures, len(RETRY_S)) - 1]
        self._go(FAILED, why)
        self._kill(now)

    def _kill(self, now: float) -> None:
        if self.proc.alive and now - self.killed_at >= KILL_AGAIN_S:
            self.killed_at = now
            self.proc.kill()

    def _stopping(self, why: str) -> None:
        self._go(STOPPING, why)
        self.terminated_at = None
        if self.loaded:
            self.proc.quit()
        else:
            self._terminate()

    def _terminate(self) -> None:
        self.terminated_at = self.clock()
        self.proc.terminate()

    def _stop_steps(self, now: float) -> None:
        if not self.proc.alive:
            self._go(OFF, self.why)
        elif self.terminated_at is None and now - self.since >= QUIT_S:
            self._terminate()
        elif self.terminated_at is not None and now - self.terminated_at >= TERM_S:
            self._kill(now)

    def _maybe_start(self, now: float) -> None:
        if self.proc.alive:
            self._kill(now)
            return
        if not self.wanted:
            if self.state == FAILED:
                self._go(OFF, self.why)
            return
        if now < self.retry_at:
            if self.state == OFF:
                self._go(FAILED, self.why)
            return
        if lacking := self.missing():
            self._go(FAILED, lacking)
            self.unavailable, self.retry_at = True, now + RECHECK_S
            return
        self.loaded, self.link_lost_at = False, None
        self.starts += 1
        self._go(STARTING)
        self.steady = False
        self.proc.spawn()

    def news(self) -> dict | None:
        """What a waiting viewer is told; None while LIVE (the hub's ``live`` message says that)."""
        now = self.clock()
        if self.state == LIVE:
            return None
        if self.state == STARTING:
            return {"state": "starting", "why": "opening the window" if self.loaded else "engine loading",
                    "eta_s": max(1, round(self.load_s - (now - self.since)))}
        if self.state == CHANGING:
            return {"state": "starting", "why": "changing the scene", "eta_s": max(1, round(self.swap_s - (now - self.since)))}
        if self.state == FAILED and not self.unavailable:
            return {"state": "starting", "why": f"{self.why}; starting it again",
                    "eta_s": round(max(0.0, self.retry_at - now) + self.load_s)}
        if self.state == STOPPING and self.wanted:
            return {"state": "starting", "why": "the last engine is closing", "eta_s": round(self.load_s + QUIT_S)}
        return {"state": "off", "why": self.why or "the engine is off"}

    def status(self) -> dict:
        now = self.clock()
        return {"state": self.state, "why": self.why or None, "for_s": round(now - self.since, 1), "loaded": self.loaded,
                "starts": self.starts, "failures": self.failures, "last_start_s": round(self.load_s, 1),
                "retry_in_s": round(max(0.0, self.retry_at - now), 1) if self.state == FAILED else None,
                "quick_changes": self.changes, "last_change_s": round(self.swap_s, 1) if self.changes else None,
                "quick_off": self.quick_off or ("not asked for" if self.change_s <= 0 else None),
                "quick_fault": self.quick_fault or None}


# ---------------------------------------------------------------- the process

def _die_with_parent() -> None:
    ctypes.CDLL(None).prctl(1, signal.SIGTERM, 0, 0, 0)          # PR_SET_PDEATHSIG: the service was killed outright


def _environment() -> dict[str, str]:
    """Unreal calls its build tool at a start, to look at the compilers installed, and waits while anybody compiles (24 Dec: no
    picture for as long as a plug-in build ran). It only has to draw, so it leaves that out."""
    share = [v for v in os.environ.get("WSLENV", "").split(":") if v and not v.startswith("UE_SKIP_UBT_SDK_SETUP")]
    return {**os.environ, "UE_SKIP_UBT_SDK_SETUP": "1", "WSLENV": ":".join([*share, "UE_SKIP_UBT_SDK_SETUP"])}


class EngineProcess:
    """The engine as our direct child through WSL interop: ending the WSL side ends the Windows process. On Windows it is
    found by its -SMRun value, which only an engine we started has."""

    def __init__(self, command: Callable[[], tuple[list[str], Path, str]], log_file: Path, *,
                 on_quit: Callable[[], None], on_exit: Callable[[str], None], on_change: Callable[[], None] = lambda: None,
                 priority: str = "BelowNormal"):
        self.command, self.log_file, self.on_quit, self.on_exit, self.on_change = command, log_file, on_quit, on_exit, on_change
        self.priority = priority                        # Windows' word for it (PRIORITIES in config.py)
        self.alive, self.pid = False, None
        self.proc: asyncio.subprocess.Process | None = None
        self.task: asyncio.Task | None = None

    def spawn(self) -> None:
        self.alive, self.proc = True, None
        self.task = asyncio.create_task(self._run())

    def quit(self) -> None:
        self.on_quit()

    def change(self) -> None:
        self.on_change()

    def terminate(self) -> None:
        self._signal(signal.SIGTERM)

    def kill(self) -> None:
        self._signal(signal.SIGKILL)

    def _signal(self, sig: int) -> None:
        if self.proc is not None and self.proc.returncode is None:
            self.proc.send_signal(sig)

    async def _run(self) -> None:
        how, helper = "", None
        try:
            argv, cwd, run = self.command()
            on_windows = argv[0].endswith(".exe")
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            with self.log_file.open("wb") as out:
                self.proc = await asyncio.create_subprocess_exec(
                    *argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True,
                    env=_environment(), preexec_fn=_die_with_parent)
            self.pid = self.proc.pid
            log.info("engine started: run %s, pid %s, output in %s", run, self.pid, self.log_file)
            if on_windows:
                helper = asyncio.create_task(self._set_priority(run))
            code = await self.proc.wait()
            how = f"exit {code}"
            if on_windows and code != 0:
                await _windows(run, "Stop-Process -Id $_.ProcessId -Force")     # whatever interop left behind
        except (OSError, subprocess.SubprocessError) as e:
            how = str(e)
        finally:
            if helper:
                helper.cancel()
            self.alive, self.pid = False, None
        log.info("engine ended: %s", how)
        self.on_exit(how)

    async def _set_priority(self, run: str) -> None:
        for wait in (1, 3, 10):
            await asyncio.sleep(wait)
            if pid := await _windows(run, f"(Get-Process -Id $_.ProcessId).PriorityClass = '{self.priority}'"):
                log.info("engine is Windows pid %s, priority %s", pid, self.priority)
                return
        log.warning("the engine was not found on Windows: its priority is unchanged")


async def _windows(run: str, action: str) -> str:
    """Do something to our own Unreal, on Windows, the packaged program or the editor; its pid, or ""."""
    ps = (f"Get-CimInstance Win32_Process -Filter \"Name='Aquarium.exe' or Name='UnrealEditor-Cmd.exe'\" | "
          f"Where-Object {{ $_.CommandLine -like '*-SMRun={run}*' }} | ForEach-Object {{ {action}; $_.ProcessId }}")
    p = None
    try:
        p = await asyncio.create_subprocess_exec("powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps,
                                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                                 cwd="/mnt/c")
        out, _ = await asyncio.wait_for(p.communicate(), 4.0)
        return out.decode(errors="replace").strip()
    except (OSError, asyncio.TimeoutError):
        return ""
    finally:
        if p and p.returncode is None:
            p.kill()
