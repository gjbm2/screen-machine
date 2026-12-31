"""How many extra builders' jobs the chip has room for just now (owner, 24 Dec: background work shares by headroom; the machine must not stand idle while forty jobs wait).

builder_cpu.sh starts this by itself when a job waits, one for the whole machine, and it ends a minute after the last job. Every 5 s it writes one line to /tmp/aquarium-room:
    <seconds> <extra slots open> <chip load %> <Windows GB free> <Linux GB free> <why>
Linux sees only its own half of the load, so the load is Windows' own counter of the logical processors; one PowerShell runs all the time instead of one a reading.

An extra slot opens when the chip has been under 85 % for 20 s, both memories have room, and those open are all in use. One shuts (its job pauses) after 10 s over 95 %.
All shut at once: a screen in the house is live, somebody watches an aquarium, one of those services does not answer, or the hold file is there.

    touch /tmp/aquarium-room.hold       no extra jobs for the next 10 minutes: for a timing test. Remove it when done.
"""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

MOST = 6
UNDER, OVER = 85.0, 95.0            # % of the chip
OPEN_S, SHUT_S = 20.0, 10.0
WINDOWS_GB, LINUX_GB = 5.0, 4.0     # free, before another job may start
HOLD_S = 600.0
T = Path(os.environ.get("BUILDER_TMP", "/tmp"))
COUNTER = r"""$ErrorActionPreference='Stop'
Get-Counter '\Hyper-V Hypervisor Logical Processor(_Total)\% Total Run Time','\Memory\Available MBytes' -SampleInterval 5 -Continuous | ForEach-Object {
  $c=$_.CounterSamples; [Console]::Out.WriteLine("$([math]::Round($c[0].CookedValue,1)) $([math]::Round($c[1].CookedValue))"); [Console]::Out.Flush() }"""


class Room:
    """The rule alone: step() takes one reading and gives the number of extra slots open."""

    def __init__(self):
        self.extra, self.low, self.high = 0, None, None

    def step(self, now: float, load: float, windows: float, linux: float, used: int, shut: str = "") -> tuple[int, str]:
        self.low = None if load >= UNDER else self.low if self.low is not None else now
        self.high = None if load <= OVER else self.high if self.high is not None else now
        if shut:
            self.extra, self.low = 0, None
            return 0, shut
        if self.high is not None and now - self.high >= SHUT_S:
            self.extra, self.high = max(0, self.extra - 1), now
            return self.extra, "full"
        if self.extra < MOST and self.extra <= used and self.low is not None and now - self.low >= OPEN_S:
            if windows < WINDOWS_GB or linux < LINUX_GB:
                return self.extra, "memory"
            self.extra, self.low = self.extra + 1, now
            return self.extra, "opened"
        return self.extra, "room" if load < UNDER else "steady"


def ask(url: str):
    with urllib.request.urlopen(url, timeout=3) as r:
        return json.load(r)


def shut() -> str:
    hold = T / "aquarium-room.hold"
    try:
        if time.time() - hold.stat().st_mtime < HOLD_S:
            return "held"
    except OSError:
        pass
    import smconfig
    try:
        if ask(smconfig.url("stream") + "/api/state")["sessions"]:
            return "a-screen-is-live"
        if ask("http://127.0.0.1:8707/api/v1/status")["viewers"]:
            return "aquarium-watched"
    except Exception:                       # not knowing is not the same as nobody watching
        return "cannot-tell"
    return ""


def used() -> int:
    """Extra slots with a job in them."""
    n = 0
    for k in range(1, MOST + 1):
        try:
            with open(T / f"aquarium-builder-cpu.x{k}.lock") as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    n += 1
        except OSError:
            pass
    return n


def linux_gb() -> float:
    return next(int(x.split()[1]) for x in open("/proc/meminfo") if x.startswith("MemAvailable")) / 1048576


def jobs() -> bool:
    return subprocess.run(["pgrep", "-f", "bash .*builder_cpu.sh"], stdout=subprocess.DEVNULL).returncode == 0


def main() -> None:
    lock = open(T / "aquarium-room.lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return                              # one is running
    lock.truncate(0)
    lock.write(str(os.getpid()))
    lock.flush()
    counter = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", COUNTER], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, text=True)
    room, seen = Room(), time.time()
    out, new = T / "aquarium-room", T / "aquarium-room.new"
    try:
        for line in counter.stdout:
            now = time.time()
            if jobs():
                seen = now
            elif now - seen > 60:
                break
            try:
                load, windows = float(line.split()[0]), float(line.split()[1]) / 1024
            except (ValueError, IndexError):
                continue
            linux = linux_gb()
            extra, why = room.step(now, load, windows, linux, used(), shut())
            new.write_text(f"{int(now)} {extra} {load:.0f} {windows:.1f} {linux:.1f} {why}\n")
            new.replace(out)
    finally:
        out.unlink(missing_ok=True)
        counter.kill()


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("chip_room")          # it only asks the live services whether a screen is on (smconfig/devices.py)
    main()
