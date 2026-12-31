"""Does the tank run for days? Watches the running aquarium service, a line of numbers a minute and a verdict at the end.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.soak --minutes 720 --name night1
    ... --screens vj north        # default: the deployment's first live screen. Watching starts Unreal, as any viewer does
    ... --no-view                 # only read the service's status: no viewer, no pictures, no motion
    ... --url http://127.0.0.1:18707                  # another service than the deployment's
    ... --read <folder>           # the verdict again, from the lines of an earlier (or a running) soak

Writes <workspace>/renders/soak/<name>/: minutes.jsonl, verdict.txt, and <screen>-<minute>.jpg from a key frame it asks
for once a minute. Every MOTION_EVERY minutes it decodes MOTION_FRAMES frames in a row and measures two things:

    motion   how much the luma changes from one frame to the next, in levels of 255
    pace     that, as a share of the change over the whole run of frames: 1 / frames for a slow drift, towards 1 for
             flicker. It does not depend on how bright or busy the picture is.

Motion that speeds up with running time shows best from an engine's first minute, so start it with a fresh engine.
Ctrl-C ends it early, with a verdict; so does a service that stays away for AWAY_S. Exit code 0 is a pass, 1 a fail, 3 a run
in which nothing failed but which was too short to see memory grow (about an hour is the least).
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

import numpy as np

import smconfig
from aquarium.service import protocol as P
from aquarium.service.daylight import STEP as DAY_PATHS

# ---------------------------------------------------------------- what is a pass

MIN_RECEIVED = 0.98         # of the frames due since the first one, outages included
MAX_GAP_S = 3.0             # the scene holds its last frame this long, then goes back to the poster
MAX_LATE = 0.02             # share of frames LATE_MS later than is usual in their minute
LATE_MS = 50.0
MAX_BEHIND_MS = 150.0       # a minute's usual delay against the source's first minute: video that slips behind world time
MAX_STILL_S = 2.0           # the animals' news this old while the engine is live: they stand still in moving water
MAX_CRASHES = MAX_WORLD_RESTARTS = MAX_SERVICE_RESTARTS = 0
ENGINE_MB_H, GPU_MB_H, WORLD_MB_H, SERVICE_MB_H = 100.0, 50.0, 10.0, 10.0       # growth an hour
STEP_HOURS = 3              # what one step up may come to, in hours' worth of that; more is a leak that began late
MAX_GPU_MS_GROWTH = 1.3     # last third of the run against the first
WORLD_P99_MS = 14.0         # of a 16.7 ms tick
MAX_GPU_C = 88.0
MIN_POWER_LIMIT = 0.8       # of the card's default: below it the laptop's stuck power cap is back
BLACK_MEAN, BLANK_STD = 8.0, 4.0
WHITE_SHARE = 0.25          # of the picture at 250 or more
FROZEN_DIFF = 0.3           # levels between pictures a minute apart, twice running; or motion below FROZEN_MOTION
FROZEN_MOTION = 0.01
MAX_DRIFT = 0.25            # brightness or contrast, last third against the first
MOTION_RANGE, PACE_RANGE = (0.6, 1.6), (0.7, 1.4)     # the same: either is about double or half the speed (measured on known pans)

MAX_BLIND, BLIND_MINUTES = 0.1, 3         # looks at the picture that may fail: this share, or this many if that is more

# ---------------------------------------------------------------- how it measures

POLL_S = 10.0
AWAY_S = 60.0
RETRY_S = 2.0
KEY_WAIT_S = 5.0
MOTION_EVERY, MOTION_FRAMES = 5, 21      # the first pair is left out: a key frame is coded unlike the frames after it
WIDTH = 640                 # pictures are looked at and kept this wide
WARM_MIN = 10               # an engine's first minutes say nothing about its memory
TREND_MIN = 45              # a trend needs this many minutes after them
TREND_SAMPLES = 9           # and this many samples
SAME_HOUR = 0.25            # of the reef's day, when it follows the clock
ENDS = TIME_UP, BY_HAND = "the time was up", "stopped by hand"
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def raw_clock() -> float:
    return time.clock_gettime(time.CLOCK_MONOTONIC_RAW)     # the clock world time is counted on


# ---------------------------------------------------------------- the frames of one viewer

class Frames:
    """Counts a minute at a time. A gap runs on over the end of a minute, and over an outage."""

    def __init__(self) -> None:
        self.fps, self.last_at, self.last_seq = 60.0, None, None
        self.first_delay: float | None = None       # of this source: the usual one in its first minute of 5 s or more
        self._clear()

    def _clear(self) -> None:
        self.n = self.keys = self.bytes = self.missed = self.skips = self.worst = self.cuts = 0
        self.gap = 0.0
        self.delays: list[list[float]] = [[]]       # arrival minus world time, by source: each has its own zero

    def live(self, fps: float) -> None:
        """A new source: frame numbers and the clock's zero start again."""
        self.fps, self.last_seq, self.first_delay = float(fps), None, None
        self.delays.append([])

    def frame(self, head: P.Header, at: float) -> None:
        if self.last_at is not None:
            self.gap = max(self.gap, at - self.last_at)
        if self.last_seq is not None:
            if (lost := head.seq - self.last_seq - 1) > 0:
                self.cuts += bool(head.flags & P.DISCONTINUITY)     # the plug-in's queue was full, or the hub's for us
                self.missed, self.skips, self.worst = self.missed + lost, self.skips + 1, max(self.worst, lost)
        self.last_at, self.last_seq = at, head.seq
        self.n, self.bytes, self.keys = self.n + 1, self.bytes + head.size, self.keys + bool(head.flags & P.KEY)
        self.delays[-1].append(at - head.time)

    def take(self, now: float, seconds: float) -> dict:
        """The minute so far, and start the next."""
        gap = max(self.gap, now - self.last_at) if self.last_at is not None else None
        after = np.concatenate([np.asarray(d) - np.median(d) for d in self.delays if d] or [np.zeros(0)]) * 1000
        drift = None
        if self.delays[-1]:
            usual = float(np.median(self.delays[-1]))
            if self.first_delay is None and len(self.delays[-1]) >= 5 * self.fps:
                self.first_delay = usual
            drift = None if self.first_delay is None else round((usual - self.first_delay) * 1000, 1)
        out = {"frames": self.n, "fps_due": self.fps, "missed": self.missed, "skips": self.skips, "worst_miss": self.worst,
               "gap_s": None if gap is None else round(gap, 3), "keys": self.keys, "cuts": self.cuts,
               "late": int((after > LATE_MS).sum()), "late_p95_ms": round(float(np.percentile(after, 95)), 1) if len(after) else None,
               "late_max_ms": round(float(after.max()), 1) if len(after) else None, "clock_drift_ms": drift,
               "mbps": round(self.bytes * 8 / max(seconds, 1e-6) / 1e6, 1)}
        self._clear()
        return out


# ---------------------------------------------------------------- the pictures

def decode(aus: list[bytes], w: int, h: int) -> np.ndarray:
    """HEVC access units from a key frame on -> (n, height, WIDTH, 3) uint8, on one core of the CPU."""
    height = round(WIDTH * h / w / 2) * 2
    p = subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-threads", "1", "-f", "hevc", "-i", "pipe:0", "-vf",
                        f"scale={WIDTH}:{height}:flags=area:in_color_matrix=bt709:in_range=tv:out_range=pc", "-fps_mode",
                        "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"],
                       input=b"".join(aus), capture_output=True, timeout=30)
    n = len(p.stdout) // (WIDTH * height * 3)
    if n == 0:
        raise ValueError(f"nothing decoded: {p.stderr.decode(errors='replace').strip()[-200:]}")
    return np.frombuffer(p.stdout, np.uint8, n * WIDTH * height * 3).reshape(n, height, WIDTH, 3)


def measure(rgb: np.ndarray, before: np.ndarray | None) -> tuple[dict, np.ndarray]:
    """One picture's numbers, and its luma for the next one's difference."""
    y = rgb.astype(np.float32) @ LUMA
    return {"mean": round(float(y.mean()), 2), "std": round(float(y.std()), 2), "white": round(float((y >= 250).mean()), 4),
            "rgb": [round(float(v), 1) for v in rgb.reshape(-1, 3).mean(0)],
            "diff": round(float(np.abs(y - before).mean()), 3) if before is not None and before.shape == y.shape else None}, y


def motion(frames: np.ndarray, seqs: list[int]) -> dict:
    """motion and pace (see the top) of frames in a row; a missing number counts as time that passed."""
    y = [f.astype(np.float32) @ LUMA for f in frames[1:]]
    steps = np.diff(seqs[1:len(y) + 1])
    if len(y) < 5 or (steps <= 0).any():
        raise ValueError(f"{len(y)} usable frames in a row")
    m = float(np.median([np.abs(b - a).mean() / s for a, b, s in zip(y, y[1:], steps)]))
    whole = float(np.abs(y[-1] - y[0]).mean())
    return {"motion": round(m, 4), "pace": round(m / whole, 4) if whole > 0.05 else None, "frames": len(y)}


# ---------------------------------------------------------------- the machine

def windows_memory(run: str, pid: int | None) -> dict | None:
    """Unreal's memory, in MB. The status has the pid of WSL's stand-in for it, so on Windows it is found by its -SMRun value
    (as service/supervisor.py does), once: later calls pass its own pid."""
    find = str(pid) if pid else ("(Get-CimInstance Win32_Process -Filter \"Name='Aquarium.exe' or Name='UnrealEditor-Cmd.exe'\" | Where-Object { "
                                 f"$_.CommandLine -like '*-SMRun={run}*' }} | Select-Object -First 1).ProcessId")
    ps = (f"$ErrorActionPreference = 'Stop'; $i = {find}; $p = Get-Process -Id $i; $g = @(); "
          "foreach ($c in 'Dedicated', 'Shared') { try { $g += ((Get-Counter \"\\GPU Process Memory(pid_${i}_*)\\$c Usage\")."
          "CounterSamples | Measure-Object CookedValue -Sum).Sum } catch { $g += '' } }; "
          "\"$i,$($p.WorkingSet64),$($p.PrivateMemorySize64),$($g[0]),$($g[1])\"")
    try:
        out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps], stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=20, cwd="/mnt/c").stdout
        found, *sizes = out.strip().split(",")
        mb = [round(float(v) / 2 ** 20, 1) if v else None for v in sizes]       # a process that has not used the GPU has no counter
        return {"win_pid": int(found), **dict(zip(("working_mb", "private_mb", "gpu_mb", "gpu_shared_mb"), mb, strict=True))}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def linux_memory(pid: int | None) -> float | None:
    """Resident MB of a process here."""
    with contextlib.suppress(OSError, StopIteration, TypeError):
        lines = Path(f"/proc/{int(pid)}/status").read_text().splitlines()
        return round(int(next(x for x in lines if x.startswith("VmRSS")).split()[1]) / 1024, 1)
    return None


def service_pid(port: int) -> int | None:
    for p in Path("/proc").glob("[0-9]*/cmdline"):
        with contextlib.suppress(OSError):
            args = p.read_bytes().decode(errors="replace").split("\0")
            if "aquarium.service" in args and "--port" in args and args[args.index("--port") + 1] == str(port):
                return int(p.parent.name)
    return None


GPU_QUERY = {"temp_c": "temperature.gpu", "core_mhz": "clocks.gr", "mem_mhz": "clocks.mem", "limit_w": "enforced.power.limit",
             "default_w": "power.default_limit", "power_w": "power.draw", "use_pct": "utilization.gpu", "used_mb": "memory.used"}


def gpus() -> list[dict]:
    def number(s: str) -> float | None:
        try:
            return float(s)
        except ValueError:
            return None                     # [N/A]
    try:
        out = subprocess.run(["nvidia-smi", f"--query-gpu={','.join(GPU_QUERY.values())}", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    rows = [[number(v.strip()) for v in line.split(",")] for line in out.splitlines()]
    return [dict(zip(GPU_QUERY, r)) for r in rows if len(r) == len(GPU_QUERY)]


# ---------------------------------------------------------------- trends

def slope(x: list[float], y: list[float], most: int = 300) -> float | None:
    """The middle slope of all pairs of points (Theil-Sen): a few odd minutes do not move it."""
    if len(x) < 2:
        return None
    parts = np.array_split(np.arange(len(x)), min(most, len(x)))
    x, y = (np.array([np.median(np.asarray(v, float)[p]) for p in parts]) for v in (x, y))
    i, j = np.triu_indices(len(x), 1)
    return float(np.median((y[j] - y[i]) / (x[j] - x[i])))


def growth(y: list[float]) -> float | None:
    """The middle of the last third over the middle of the first."""
    k = len(y) // 3
    first = float(np.median(y[:k])) if k else 0.0
    return float(np.median(y[-k:])) / first if first > 0 else None


def day_on_day(x: list[float], hours: list[float], y: list[float]) -> list[float]:
    """Each value over the first day's at the same hour of the reef's day, for those that have one: the light and the animals
    change through the day on purpose."""
    x, hours, y = (np.asarray(v, float) for v in (x, hours, y))
    out = []
    for i in range(len(x)):
        near = np.abs((hours - hours[i] + 12) % 24 - 12) <= SAME_HOUR
        same = near & (x < x[0] + 24) & (x < x[i] - 20)
        if same.any() and (was := np.median(y[same])) > 0:
            out.append(float(y[i] / was))
    return out


def windows(x: list[float], y: list[float]) -> list[tuple[float, float, float]]:
    """(hours, slope, rise) over all of it, then its last half, quarter and so on: a leak may begin late."""
    x, y, out = np.asarray(x), np.asarray(y, float), []
    span = x[-1] - x[0]
    while span >= TREND_MIN / 60 and (k := x >= x[-1] - span - 1e-9).sum() >= TREND_SAMPLES:
        out.append((float(span), slope(x[k], y[k]), float(np.median(y[k][-5:]) - np.median(y[k][:5]))))
        span /= 2
    return out


def get(row: dict, path: str):
    for k in path.split("."):
        row = row.get(k) if isinstance(row, dict) else None
    return row


def longest(rows: list[dict], who: str) -> list[dict]:
    """The longest stretch of minutes in which ``who`` (a run or a pid) stayed the same."""
    best, cur, last = [], [], None
    for r in rows:
        now = get(r, who)
        cur = [*cur, r] if now is not None and now == last and cur else ([r] if now is not None else [])
        last = now
        best = cur if len(cur) > len(best) else best
    return best


def series(rows: list[dict], path: str, warm: int = 0) -> tuple[list[float], list[float]]:
    """(hours, values) of the minutes that have the number, without the first ``warm`` minutes."""
    got = [(r["min"], v) for r in rows if r["min"] >= rows[0]["min"] + warm and isinstance(v := get(r, path), (int, float))]
    return [m / 60 for m, _ in got], [v for _, v in got]


# ---------------------------------------------------------------- the verdict: from the lines alone

def verdict(rows: list[dict]) -> tuple[bool | None, str]:
    """(True, False or None: nothing failed but it was too short, the text)"""
    checks: list[tuple[bool | None, str, str]] = []
    trends: set[str] = set()
    live = [r for r in rows if get(r, "engine.state") == "live"]
    unreal = [r for r in live if get(r, "engine.kind") == "unreal"]

    def check(ok: bool | None, what: str, text: str) -> None:
        checks.append((ok, what, text))

    def unread(what: str, got: int, due: list[dict]) -> bool:
        """A number that should have been there and mostly was not: that is no pass."""
        if bad := len(due) >= TREND_MIN and got < len(due) / 2:
            check(False, what, f"read in only {got} of {len(due)} minutes")
        return bad

    def leak(what: str, who: str, path: str, most: float, due: list[dict]) -> None:
        run = longest(rows, who)
        x, y = series(run, path, WARM_MIN) if run else ([], [])
        if unread(what, len(series(due, path)[1]) if due else 0, due):
            return
        if not y:
            _, early = series(run, path) if run else ([], [])
            check(None, what, f"{early[-1]:.0f} MB; too short for a trend" if early else "not measured")
        elif x[-1] - x[0] < TREND_MIN / 60 or len(y) < TREND_SAMPLES:
            check(None, what, f"{y[0]:.0f} -> {y[-1]:.0f} MB; too short for a trend")
        else:
            trends.add(what)
            (h, s, rise), *late = windows(x, y)
            going = late and late[-1][1] > most             # at the very end; a step up in the last hour cannot be told from it
            late = [w for w in late if going and w[1] > most and w[2] > STEP_HOURS * most]
            check(s <= most and rise <= (h + STEP_HOURS) * most and not late, what,
                  f"{s:+.1f} MB an hour over {h:.1f} h, {rise:+.0f} in all ({y[0]:.0f} -> {y[-1]:.0f} MB; at most +{most:.0f} an hour)"
                  + (f", and {late[0][1]:+.1f} an hour in the last {late[0][0]:.1f} h" if late else ""))

    def level(what: str, path: str, low: float, high: float, unit: str = "", by_day: bool = False) -> None:
        x, y = series(run, path) if (run := longest(rows, "engine.run")) else ([], [])
        hours = [get(r, "day.hour") for r in run if isinstance(get(r, path), (int, float))]
        if by_day and y and None not in hours and np.ptp(hours) > SAME_HOUR:
            ratios = day_on_day(x, hours, y)
            g = float(np.median(ratios)) if len(ratios) >= TREND_SAMPLES else None
            check(None if g is None else low <= g <= high, what, f"median {np.median(y):.3g}{unit}; the reef's hour moved, and " + (
                "there is no earlier day to compare with" if g is None else f"it is x{g:.2f} of the day before at the same hour "
                f"(allowed x{low:g} to x{high:g})"))
        elif len(y) < TREND_SAMPLES or not (g := growth(y)):
            check(None, what, f"median {np.median(y):.3g}{unit}; too short for a trend" if y else "not measured"
                  + (" in the longest run of one engine" if series(rows, path)[1] else ""))
        else:
            k = len(y) // 3
            check(low <= g <= high, what, f"x{g:.2f} from the first third to the last ({np.median(y[:k]):.3g} -> "
                                          f"{np.median(y[-k:]):.3g}{unit}; allowed x{low:g} to x{high:g})")

    def count(path: str) -> int:
        return sum(get(r, path) or 0 for r in rows)

    end = rows[-1].get("end")
    check(end in ENDS if end else None, "end", end or "it was cut off, or is still running")
    n = count("engine.crashes")
    why = next((e[1] for r in rows for e in r["events"] if "; starting it again" in e[1]), "")
    check(n <= MAX_CRASHES, "engine failures", f"{n}, in {count('engine.starts')} starts" + (f"; first: {why}" if why else ""))
    n = count("world.restarts")
    check(n <= MAX_WORLD_RESTARTS, "world restarts", str(n))
    news = [(r["min"], max(get(r, "world.age_s") or 0, (get(r, "engine.feed_age_ms_max") or 0) / 1000)) for r in live[1:]]
    still = [m for m, age in news if age > MAX_STILL_S]
    check(not still if news else None, "the animals' news", f"at most {max(a for _, a in news):.1f} s old (allowed {MAX_STILL_S:g})"
          + (f"; they stood still in {len(still)} minutes, first in minute {still[0]}" if still else "") if news else "too short to say")
    n = count("service.restarts")
    check(n <= MAX_SERVICE_RESTARTS, "service restarts", str(n))

    screens, watched = sorted({s for r in rows for s in r["screens"]}), False
    for s in screens or sorted({v for r in rows for v in r["views"]}):
        where = "screens" if screens else "views"
        if screens:                         # from the first frame on; without a viewer of ours, only minutes that were live throughout
            first = next((i for i, r in enumerate(rows) if get(r, f"screens.{s}.frames")), len(rows))
            due = [r for r in rows[first:] if r["screens"].get(s)]
            due = due[1:] if len(due) > 1 else due                  # it began somewhere in that minute
        else:
            due = [r for r in rows if get(r, f"views.{s}.steady")]
        got = [r[where][s] for r in due]
        want = sum(r["seconds"] * g["fps_due"] for r, g in zip(due, got))
        if not want:
            check(False if screens else None, f"{s}: frames", "none came" if screens else "nobody watched for a whole minute")
            continue
        watched = True
        n, missed = sum(g["frames"] for g in got), sum(g["missed"] for g in got)
        rate = [g["frames"] / r["seconds"] for r, g in zip(due, got)]
        whole = [i for i, r in enumerate(due) if r["seconds"] > 30] or range(len(due))
        worst = min(whole, key=lambda i: rate[i])
        fps = slope([r["min"] / 60 for r in due], rate) if len(due) >= TREND_MIN else None
        check(n >= MIN_RECEIVED * want, f"{s}: frames", f"{n / want:.2%} of those due, median {np.median(rate):.2f} fps, worst minute "
              f"{due[worst]['min']} with {rate[worst]:.1f}" + (f", {fps:+.3f} fps an hour" if fps is not None else ""))
        miss = f"{missed} frames ({missed / max(1, n + missed):.3%})"
        if not screens:
            check(None, f"{s}: missed", miss)
            continue
        gap = max(g["gap_s"] or 0 for g in got)
        late = sum(g["late"] for g in got)
        check(gap <= MAX_GAP_S, f"{s}: longest gap", f"{gap:.2f} s (at most {MAX_GAP_S:g}); missed {miss}, at most "
              f"{max(g['worst_miss'] for g in got)} in a row")
        slip = max((g["clock_drift_ms"] or 0 for g in got), key=abs)
        check(late <= MAX_LATE * max(1, n) and abs(slip) <= MAX_BEHIND_MS, f"{s}: late", f"{late / max(1, n):.2%} of frames over "
              f"{LATE_MS:.0f} ms later than is usual, the worst {max(g['late_max_ms'] or 0 for g in got):.0f} ms; the usual moved by up to "
              f"{slip:+.0f} ms (at most {MAX_BEHIND_MS:.0f})")
        if cuts := sum(g["cuts"] for g in got):
            ours = max(0, missed - sum(get(r, f"views.{s}.missed") or 0 for r in due))      # what the hub had and we did not get
            check(None, f"{s}: cut-offs", f"{cuts}, each up to the next key frame; about {ours} of the missed frames were lost on the way "
                                          "to this checker, the others in the engine")
        asked = [r for r in due if r.get("end") in (None, TIME_UP)]
        moved = [r for r in asked if r["min"] % MOTION_EVERY == 1]
        blind = [[r for r in a if get(r, f"screens.{s}.{path}") is None] for a, path in ((asked, "picture.mean"), (moved, "motion.motion"))]
        why = [e for r in asked for k in ("picture", "motion") if (e := get(r, f"screens.{s}.{k}.error"))]
        check(all(not a or len(b) < len(a) and len(b) <= max(BLIND_MINUTES, MAX_BLIND * len(a)) for a, b in zip((asked, moved), blind))
              if asked else None, f"{s}: looks", f"a picture in {len(asked) - len(blind[0])} of {len(asked)} minutes, motion in "
              f"{len(moved) - len(blind[1])} of {len(moved)}" + (f"; most often: {max(set(why), key=why.count)}" if why else ""))
        look = [(r["min"], p) for r in rows if (p := get(r, f"screens.{s}.picture")) and "mean" in p]
        if not look:
            continue
        still = [m for (_, a), (m, b) in zip(look, look[1:])
                 if a["diff"] is not None and b["diff"] is not None and max(a["diff"], b["diff"]) < FROZEN_DIFF]
        still += [r["min"] for r in rows if (v := get(r, f"screens.{s}.motion.motion")) is not None and v < FROZEN_MOTION]
        bad = {"black or blank": [m for m, p in look if p["mean"] < BLACK_MEAN or p["std"] < BLANK_STD],
               "blown out": [m for m, p in look if p["white"] > WHITE_SHARE], "frozen": sorted(set(still))}
        said = [f"{what} in {len(m)} (first in minute {m[0]})" for what, m in bad.items() if m]
        check(not said, f"{s}: pictures", f"{len(look)} seen: " + (", ".join(said) or "none black, blank, blown out or frozen"))
        level(f"{s}: brightness", f"screens.{s}.picture.mean", 1 - MAX_DRIFT, 1 + MAX_DRIFT, by_day=True)
        level(f"{s}: contrast", f"screens.{s}.picture.std", 1 - MAX_DRIFT, 1 + MAX_DRIFT, by_day=True)
        level(f"{s}: motion", f"screens.{s}.motion.motion", *MOTION_RANGE, by_day=True)
        level(f"{s}: pace", f"screens.{s}.motion.pace", *PACE_RANGE, by_day=True)
    if not screens and not watched:
        check(False, "frames", "nobody was watching a running engine for a whole minute: nothing to judge")

    leak("the engine's memory", "engine.run", "engine.private_mb", ENGINE_MB_H, live)
    leak("the engine's GPU memory", "engine.run", "engine.gpu_all_mb", GPU_MB_H, unreal)
    leak("the world's memory", "world.pid", "world.rss_mb", WORLD_MB_H, live)
    leak("the service's memory", "service.pid", "service.rss_mb", SERVICE_MB_H, rows)
    if not unread("GPU time a frame", len(series(unreal, "engine.gpu_ms")[1]) if unreal else 0, unreal):
        level("GPU time a frame", "engine.gpu_ms", 0.0, MAX_GPU_MS_GROWTH, " ms")
    _, p99 = series(rows, "world.p99_ms")
    if not unread("world tick", len(p99), live):
        check(float(np.median(p99)) <= WORLD_P99_MS if p99 else None, "world tick", f"99% within {np.median(p99):.1f} ms, "
              f"{max(p99):.1f} in the worst minute; {count('world.late')} late" if p99 else "not measured")
    cards = [g for r in rows for g in r["gpus"]]
    unread("the graphics card", sum(bool(r["gpus"]) for r in unreal), unreal)
    if hot := [g["temp_c"] for g in cards if g["temp_c"] is not None]:
        check(max(hot) <= MAX_GPU_C, "GPU temperature", f"median {np.median(hot):.0f}, highest {max(hot):.0f} C (at most {MAX_GPU_C:.0f})")
    if limits := [(g["limit_w"], g["default_w"]) for g in cards if g["limit_w"] and g["default_w"]]:
        clocks = [g["core_mhz"] for g in cards if g["core_mhz"]]
        check(all(a >= MIN_POWER_LIMIT * b for a, b in limits), "GPU power limit", f"lowest {min(a for a, _ in limits):.0f} W of "
              f"{limits[0][1]:.0f}" + (f"; core clock median {np.median(clocks):.0f}, lowest {min(clocks):.0f} MHz" if clocks else ""))

    good = False if any(ok is False for ok, *_ in checks) else True if "the engine's memory" in trends else None
    open_ = sum(ok is None for ok, *_ in checks)
    mark = {True: "ok  ", False: "FAIL", None: " -  "}
    cpu = [r["checker"]["cpu"] for r in rows]
    word = {True: "PASS", False: "FAIL", None: "TOO SHORT FOR A VERDICT, nothing failed"}[good]
    text = [f"{word}: {sum(r['seconds'] for r in rows) / 60:.1f} minutes from {rows[0]['at']}, engine "
            f"{next((k for r in rows if (k := get(r, 'engine.kind'))), 'unknown')}" + (f"; {open_} not judged (-)" if open_ else ""), ""]
    text += [f"{mark[ok]} {what + ':':28s} {t}" for ok, what, t in checks]
    events = [(t, what) for r in rows for t, what in r["events"]]
    kept = events if len(events) <= 60 else [e for e in events if not e[1].startswith("settings: ")]
    said = [f"  {t / 60:7.1f} min  {what}" for t, what in kept]
    text += ["", "what happened:", *(said if len(said) <= 200 else [*said[:150], f"  ... {len(said) - 200} more ...", *said[-50:]])]
    if len(kept) < len(events):
        text.append(f"  and {len(events) - len(kept)} changes of settings (minutes.jsonl has them)")
    lag = [r["checker"]["lag_ms"] for r in rows]
    text += ["", f"this checker used {np.median(cpu):.1%} of a core (most {max(cpu):.1%}), and was itself held up {np.median(lag):.0f} ms "
                 f"at worst in a usual minute, {max(lag):.0f} ms in the worst"]
    return good, "\n".join(text) + "\n"


def write_verdict(folder: Path) -> int:
    """Writes and prints it; the exit code."""
    lines = (folder / "minutes.jsonl").read_text().splitlines() if (folder / "minutes.jsonl").exists() else []
    rows = []
    for line in lines:
        with contextlib.suppress(ValueError):       # the last line of a run that was killed while writing it
            rows.append(json.loads(line))
    good, text = verdict(rows) if rows else (False, "FAIL: no minute was recorded\n")
    (folder / "verdict.txt").write_text(text)
    print(text + f"\n{folder}")
    return {True: 0, False: 1, None: 3}[good]


# ---------------------------------------------------------------- the soak

class Screen:
    """An ordinary viewer of one screen."""

    def __init__(self, soak: "Soak", name: str):
        self.soak, self.name, self.frames = soak, name, Frames()
        self.live: dict | None = None
        self.want, self.got, self.full = 0, [], asyncio.Event()
        self.ws = self.before = None

    async def watch(self, session) -> None:
        import aiohttp
        q = {"screen": self.name, "w": 3840, "h": 2160, "fps": 60, "exhibit": "reef"}
        while True:
            with contextlib.suppress(aiohttp.ClientError, OSError, asyncio.TimeoutError):
                async with session.ws_connect(self.soak.url + "/v1/view", params=q, max_msg_size=P.MAX_PAYLOAD + 1024) as self.ws:
                    async for msg in self.ws:
                        if msg.type == aiohttp.WSMsgType.BINARY:
                            self.frame(msg.data)
                        elif msg.type == aiohttp.WSMsgType.TEXT:
                            self.told(json.loads(msg.data))
            self.live = self.ws = None
            await asyncio.sleep(RETRY_S)

    def told(self, msg: dict) -> None:
        self.live = msg if msg["state"] == "live" else None
        if self.live:
            self.frames.live(msg["fps"])
        self.want = 0
        self.soak.event(f"{self.name}: {msg['state']}" + (f": {msg['why']}" if msg.get("why") else ""))

    def frame(self, data: bytes) -> None:
        head = P.unpack_header(data[:P.HEADER_BYTES])
        self.frames.frame(head, raw_clock())
        if self.want:
            if head.flags & P.KEY:
                self.got = []                       # so too after a cut: the frames before it are of no use
            elif not self.got:
                return
            self.got.append((head.seq, data[P.HEADER_BYTES:]))
            if len(self.got) == self.want:
                self.want = 0
                self.full.set()

    async def look(self, minute: int, whole: bool) -> dict:
        """Ask for a key frame; its picture, and with ``whole`` how the frames after it move."""
        if not self.live or not self.ws:
            return {}
        self.full.clear()
        self.got, self.want = [], MOTION_FRAMES if whole else 1
        try:
            await self.ws.send_str('{"op":"idr"}')
            await asyncio.wait_for(self.full.wait(), KEY_WAIT_S)
        except (asyncio.TimeoutError, ConnectionError):
            self.want = 0
            return {"picture": {"error": "no key frame came"}}
        live = self.live
        return await asyncio.to_thread(self._look, self.got, live["w"], live["h"], minute, whole) if live else {}

    def _look(self, got: list, w: int, h: int, minute: int, whole: bool) -> dict:
        from PIL import Image
        out = {}
        try:
            frames = decode([au for _, au in got], w, h)
            out["picture"], self.before = measure(frames[0], self.before)
            Image.fromarray(frames[0]).save(self.soak.folder / f"{self.name}-{minute:05d}.jpg", quality=80)
            if whole:
                out["motion"] = motion(frames, [s for s, _ in got])
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            out["motion" if "picture" in out else "picture"] = {"error": str(e)[:300]}
        return out


class Soak:
    def __init__(self, folder: Path, url: str, screens: list[str], minutes: int):
        self.folder, self.url, self.minutes = folder, url, minutes
        self.screens = [Screen(self, s) for s in screens]
        self.t0 = self.row_at = time.monotonic()
        self.stop, self.why = asyncio.Event(), TIME_UP
        self.events: list[list] = []
        self.polls: list[dict] = []
        self.last: dict[str, float] = {}            # counters as last seen
        self.said: dict = {}
        self.sets: dict = {}
        self.away: float | None = None
        self.win_pid: tuple[str, int] | None = None
        self.cpu, self.lag = self._cpu(), 0.0

    def event(self, what: str) -> None:
        self.events.append([round(time.monotonic() - self.t0, 1), what])

    def end(self, why: str) -> None:
        if not self.stop.is_set():
            self.why = why
            self.event(why)
            self.stop.set()

    @staticmethod
    def _cpu() -> float:
        return sum(u.ru_utime + u.ru_stime for u in map(resource.getrusage, (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)))

    def rise(self, key: str, now: float | None) -> float:
        """How much a counter went up since it was last seen; one that is lower than it was has started again from 0."""
        if now is None:
            return 0
        old = self.last.get(key, now)
        self.last[key] = now
        return now - old if now >= old else now

    async def own_lag(self) -> None:
        """How late this process itself runs: a frame may look late only because we were."""
        while True:
            t = time.monotonic()
            await asyncio.sleep(0.1)
            self.lag = max(self.lag, time.monotonic() - t - 0.1)

    # -- the service's status

    async def poll(self, session) -> None:
        import aiohttp
        while True:
            try:
                async with session.get(self.url + "/api/v1/status", timeout=aiohttp.ClientTimeout(total=5)) as r:
                    self.status(await r.json())
            except (aiohttp.ClientError, OSError, ValueError, asyncio.TimeoutError):
                now = time.monotonic()
                if self.away is None:
                    self.away = now
                    self.event("the service does not answer")
                elif now - self.away >= AWAY_S:
                    self.end("the service went away")
            await asyncio.sleep(POLL_S)

    def status(self, st: dict) -> None:
        eng, world = st["engine"], st["world"] or {}
        if self.away is not None:
            self.away = None
            self.event("the service answers again")
        if not world:
            self.last["restarts"] = self.last["world_late"] = 0         # the next one counts from nought
        if not eng["stats"]:
            self.last["late"] = 0
        up, starts = st["uptime_s"], self.rise("starts", eng["starts"])
        again = up < self.last.get("uptime", 0)
        self.last["uptime"] = up
        p = {"st": st, "service_restarts": int(again), "starts": starts,
             "crashes": starts if eng["failures"] else 0,       # `failures` stands for a minute after the start that follows one
             "engine_late": self.rise("late", (eng["stats"] or {}).get("late")),
             "world_restarts": self.rise("restarts", world.get("restarts")), "world_late": self.rise("world_late", world.get("late")),
             "views": {s: {"frames": self.rise(f"{s} frames", v["frames"]), "missed": self.rise(f"{s} missed", v["missed"])}
                       for s, v in st["views"].items()}}
        if again:
            self.event("the service was started again")
        if p["world_restarts"]:
            self.event("the world was started again")
        by_clock = get(st, "day.follows") == "auto"
        sets = {k: v for k, v in st["sets"].items() if not (by_clock and k in DAY_PATHS)}       # those move all day long
        new = {k: v for k, v in sets.items() if v != self.sets.get(k)}
        self.sets = sets
        if new:
            self.event(f"settings: {json.dumps(new)}")
        said = {"engine": eng["state"] + (f": {eng['why']}" if eng["why"] else ""), "daylight": get(st, "day.follows"),
                "problems": eng["problems"]}
        for k, v in said.items():
            if v != self.said.get(k) and (v or k in self.said):
                self.event(f"{k}: {v if isinstance(v, str) else json.dumps(v)}")
        self.said = said
        self.polls.append(p)

    # -- a line

    async def row(self, minute: int, whole: bool) -> dict:
        now, raw = time.monotonic(), raw_clock()
        seconds, self.row_at = now - self.row_at, now
        polls, self.polls = self.polls, []
        events, self.events = self.events, []
        st = polls[-1]["st"] if polls else {}
        eng, world = st.get("engine") or {}, st.get("world") or {}
        up = [p["st"] for p in polls if p["st"]["engine"]["state"] == "live"]
        stats = [s for p in up if (s := p["engine"]["stats"])]
        # news that never came is as old as the picture
        ages = [age if (age := get(p, "world.age_s")) is not None else p["engine"]["for_s"] for p in up]
        feeds = [age if (age := p["engine"]["stats"].get("feed_age_ms", 0)) >= 0 else p["engine"]["for_s"] * 1000
                 for p in up if p["engine"]["stats"]]

        def stat(name: str, how) -> float | None:
            v = [s[name] for s in stats if isinstance(s.get(name), (int, float))]
            return round(float(how(v)), 2) if v else None

        def total(name: str) -> int:
            return sum(p[name] for p in polls)

        steady = polls and all(p["st"]["engine"]["state"] == "live" and not p["starts"] for p in polls)
        out = {"min": minute, "at": datetime.now().isoformat(timespec="seconds"), "seconds": round(seconds, 2), "events": events,
               "screens": {s.name: s.frames.take(raw, seconds) for s in self.screens},
               "views": {s: {"frames": sum(p["views"].get(s, {}).get("frames", 0) for p in polls),
                             "missed": sum(p["views"].get(s, {}).get("missed", 0) for p in polls), "viewers": v["viewers"],
                             "fps_due": st["render"]["fps"], "steady": bool(steady and self._watched(polls, s) and whole and minute > 1)}
                         for s, v in (st.get("views") or {}).items()},
               "engine": {"kind": eng.get("kind"), "run": eng.get("run") if eng.get("pid") else None, "state": eng.get("state"),
                          "crashes": total("crashes"), "starts": total("starts"), "fps": stat("fps", np.median), "fps_min": stat("fps", min),
                          **{k: stat(k, np.median) for k in ("gt_ms", "rt_ms", "gpu_ms", "encode_ms")}, "gpu_ms_max": stat("gpu_ms", max),
                          "feed_age_ms_max": max(feeds, default=None), "late": total("engine_late")},
               "day": st.get("day"),
               "world": {"pid": world.get("pid"), **{k: world.get(k) for k in ("p50_ms", "p99_ms", "max_ms", "animals")},
                         "age_s": max(ages, default=None), "late": total("world_late"),
                         "restarts": total("world_restarts"), "rss_mb": linux_memory(world.get("pid"))},
               "gpus": []}
        pid = service_pid(urllib.parse.urlsplit(self.url).port or 80)
        out["service"] = {"pid": pid, "rss_mb": linux_memory(pid), "restarts": total("service_restarts"),
                          "states_skipped": st.get("states_skipped")}
        if whole:
            for s in self.screens:
                out["screens"][s.name] |= await s.look(minute, minute % MOTION_EVERY == 1)
            memory, out["gpus"] = await asyncio.gather(asyncio.to_thread(self._engine_memory, eng), asyncio.to_thread(gpus))
            out["engine"] |= memory
        cpu, self.cpu = self.cpu, self._cpu()
        out["checker"] = {"cpu": round((self.cpu - cpu) / max(seconds, 1.0), 3), "rss_mb": linux_memory(os.getpid()),
                          "lag_ms": round(self.lag * 1000, 1)}
        self.lag = 0.0
        return out

    @staticmethod
    def _watched(polls: list[dict], screen: str) -> bool:
        return all(get(p, f"st.views.{screen}.viewers") for p in polls)

    def _engine_memory(self, eng: dict) -> dict:
        if not eng.get("pid"):
            return {}
        if eng["kind"] != "unreal":
            return {"private_mb": linux_memory(eng["pid"])}
        known = self.win_pid[1] if self.win_pid and self.win_pid[0] == eng["run"] else None
        got = windows_memory(eng["run"], known)
        self.win_pid = (eng["run"], got["win_pid"]) if got else None
        if got and got["gpu_mb"] is not None:       # a full card spills into shared memory, so a leak may show only there
            got["gpu_all_mb"] = round(got["gpu_mb"] + (got["gpu_shared_mb"] or 0), 1)
        return got or {}

    async def run(self) -> None:
        import aiohttp
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            loop.add_signal_handler(sig, self.end, BY_HAND)
        async with aiohttp.ClientSession() as session:
            tasks = [asyncio.create_task(self.poll(session)), asyncio.create_task(self.own_lag()),
                     *(asyncio.create_task(s.watch(session)) for s in self.screens)]
            for t in tasks:
                t.add_done_callback(lambda t: None if t.cancelled() else self.end(f"this checker broke: {t.exception()!r}"))
            minute = 0
            with (self.folder / "minutes.jsonl").open("w") as f:
                while True:
                    minute += 1
                    with contextlib.suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(self.stop.wait(), max(0.0, self.t0 + 60 * minute - time.monotonic()))
                    row = await self.row(minute, not self.stop.is_set())
                    last = self.stop.is_set() or minute >= self.minutes
                    if last:
                        row["end"], row["events"] = self.why, row["events"] + self.events
                    f.write(json.dumps(row) + "\n")
                    f.flush()
                    if last:
                        break
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--minutes", type=int, default=60)
    ap.add_argument("--name", default=datetime.now().strftime("%m%d-%H%M"))
    ap.add_argument("--screens", nargs="+", help="default: the first live screen")
    ap.add_argument("--no-view", action="store_true")
    ap.add_argument("--url", help="default: the deployment's aquarium service")
    ap.add_argument("--read", type=Path, metavar="FOLDER")
    a = ap.parse_args()
    if a.read:
        sys.exit(write_verdict(a.read))
    known = smconfig.live_screens()
    if wrong := set(a.screens or []) - set(known):      # the service would quietly show the first screen instead
        ap.error(f"no screen {', '.join(sorted(wrong))}: {', '.join(known)}")
    from aquarium.tools.common import renders
    folder = renders() / "soak" / a.name
    if (folder / "minutes.jsonl").exists():
        sys.exit(f"{folder} has a soak already: give another --name")
    folder.mkdir(parents=True, exist_ok=True)
    screens = [] if a.no_view else a.screens or known[:1]

    async def go() -> None:
        await Soak(folder, (a.url or smconfig.url("aquarium")).rstrip("/"), screens, a.minutes).run()
    asyncio.run(go())
    sys.exit(write_verdict(folder))


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("aquarium soak")          # it watches the running service (smconfig/devices.py)
    main()
