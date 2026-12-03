"""karaoke.pace: the karaoke tools give way to what plays live (owner, 27 Nov: "when we're doing the song extraction
alongside rendering... throttle this so rendering doesn't splutter"; "if we're critically pending a song prep in
order to keep the queue going, we may want to upweight that task. otherwise, real time stuff should probably win";
"'timing carefully' prep jobs should definitely be downweighted -- those are 'when we have time later'").

WSL shares the GPU between processes by time-slicing, with no priorities, so removing a vocal (torch, ~30 s flat out)
takes the GPU time the renderer's frames and the browser playing the song need. Each tool (all torch) imports
tools/karaoke/gpu_pace.py, which after every ~0.1 s of its work waits for the GPU to finish it and then sleeps, so
that it has only ``share`` of the time. The worker sets the share while the tool runs, through a small file
(SM_PACE_FILE), from the policy below; re-read every 0.5 s by the tool.

  nothing live (no stream session live, no song playing)  1.0  flat out
  the song is needed soon                                 1.0  it keeps the queue going
  a song being prepared while something plays live        PREP_SHARE
  the careful pass while something plays live             CAREFUL_SHARE  (it is "when we have time")
  the careful pass on a GPU lane of its own               CAREFUL_LANE_SHARE  (it runs only while no screen renders
                                                          there; flat out for hours it held the whole card)

"Needed soon" (1 Dec; it was a fixed 240 s, shorter than a paced preparation, so a song throttled while further off
than that could never be ready in time): the song on the GPU and each song waiting for it, in the order the GPU takes
them, are laid end to end at the paced speed (Estimates: each stage's seconds, learnt from every run); if any of them
with a turn to come (Store.needed_in) would not be ready SAFETY x that + SLACK_S before its turn, the song on the GPU
goes flat out, and stays flat out until it is ready (must_hurry). A Library-only song has no turn: it never hurries
itself, only to clear the way for one that has.

Measured 27 Nov (the 4K vj stream live, the vocal taken out of a 3:30 song): flat out it took 66 s and the renderer's
frames were late in a median 52 % of each second (worst 98 %, 73 repeated frames); paced at 0.4 it took 130 s and a
median 0 % were late (worst 7 %, 6 repeats). Stopping the process from outside instead (SIGSTOP bursts) stalled the
whole GPU while the tool loaded its model, so the tools pace themselves.
The tools also run at nice NICE (CAREFUL_NICE for the careful pass), so their CPU threads come after the renderer's.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable

import smconfig

PREP_SHARE = 0.4
CAREFUL_SHARE = 0.1
# The careful pass on its own GPU lane(s) (worker.careful_lanes). Owner, 3 Dec, with the whole library being timed
# again flat out on the P4000 (100%, 84 C, for hours): "this job is blocking the machine. you need to throttle it to
# 70% of gpu and spread it over the two gpus".
CAREFUL_LANE_SHARE = 0.7
SAFETY = 1.2              # a song is hurried when SAFETY x its paced time left + SLACK_S passes its turn
SLACK_S = 20.0
NICE = 10
CAREFUL_NICE = 19
LIVE_CACHE_S = 3.0

_live = (0.0, False)
_live_lock = threading.Lock()


def screens_live() -> bool:
    """Any stream session live now (the renderer's GET /api/diag, through room_service); read at most every 3 s."""
    global _live
    with _live_lock:
        at, v = _live
        if time.time() - at < LIVE_CACHE_S:
            return v
    try:
        with urllib.request.urlopen(smconfig.url("room") + "/renderer/api/diag", timeout=1.5) as r:
            d = json.loads(r.read())
        v = any(s.get("state") == "live" for s in d.get("sessions") or [])
    except Exception:
        v = False
    with _live_lock:
        _live = (time.time(), v)
    return v


#: A session in one of these states has left its GPU (stream_service/sessions.py); any other state renders on it.
GPU_FREE_STATES = ("ended", "failed")
GPU_CACHE_S = 1.0         # gpu_busy reads stream_service at most this often (a starting session stops a tool at once)
_gpu_cache: dict[int, tuple[float, bool]] = {}


def screen_gpus() -> dict[str, int]:
    """Each live-capable screen's GPU, from the deployment's publish destinations (``live.gpu``)."""
    out = {}
    try:
        for d in smconfig.destinations():
            g = (d.get("live") or {}).get("gpu") if isinstance(d.get("live"), dict) else None
            if isinstance(g, int):
                out[d["id"]] = g
    except Exception:  # noqa: BLE001
        pass
    return out


def sessions_on_gpu(sessions: list[dict], gpu: int, screens: dict[str, int]) -> list[dict]:
    """The stream sessions rendering on ``gpu`` now: not ended or failed, on that GPU by the session's own ``gpu``,
    else by its screen's ``live.gpu``."""
    out = []
    for s in sessions or []:
        if s.get("state") in GPU_FREE_STATES:
            continue
        g = s.get("gpu")
        if not isinstance(g, int):
            g = screens.get(str(s.get("screen") or ""))
        if g == gpu:
            out.append(s)
    return out


def gpu_busy(gpu: int) -> bool:
    """A stream session renders on ``gpu`` (stream_service's GET /api/sessions), read at most every second. No answer
    from stream_service counts as busy: the screens come first."""
    at, v = _gpu_cache.get(gpu, (0.0, True))
    if time.time() - at < GPU_CACHE_S:
        return v
    try:
        with urllib.request.urlopen(smconfig.url("stream") + "/api/sessions", timeout=2.0) as r:
            d = json.loads(r.read())
        v = bool(sessions_on_gpu(d.get("sessions") or [], gpu, screen_gpus()))
    except Exception:
        v = True
    _gpu_cache[gpu] = (time.time(), v)
    return v


def flat_out() -> float:
    return 1.0


def careful_lane_share() -> float:
    return CAREFUL_LANE_SHARE


#: The share for the tool the worker runs next (set by the worker per job: Worker.prep_share / careful_share).
current: Callable[[], float] = flat_out
current_nice: int = NICE


class Paced:
    """A share file for one tool run: env() for its Popen, and a thread writing ``share()`` into it each second
    while ``p`` runs."""

    def __init__(self, share: Callable[[], float]) -> None:
        self.share = share
        d = smconfig.state("karaoke", "pace")
        d.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=d, suffix=".share")
        os.close(fd)
        self.path = name
        self.shares: list[float] = []
        self._write()

    def _write(self) -> None:
        try:
            v = max(0.05, min(1.0, float(self.share())))
        except Exception:
            v = 1.0
        self.shares.append(v)
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            f.write(f"{v:.2f}")
        os.replace(tmp, self.path)

    def env(self, base: dict | None = None) -> dict:
        return {**(base or os.environ), "SM_PACE_FILE": self.path}

    def follow(self, p: subprocess.Popen) -> "Paced":
        def run() -> None:
            try:
                while p.poll() is None:
                    time.sleep(1.0)
                    self._write()
            finally:
                try:
                    os.unlink(self.path)
                except OSError:
                    pass
        threading.Thread(target=run, name=f"karaoke-pace-{p.pid}", daemon=True).start()
        return self


def batch_cpus() -> list[int]:
    """The cores the karaoke's heavy work may use: the last fifth of this machine's (20 -> 16-19), none on a small one
    (under 8: all cores). SM_BATCH_CPUS overrides ("16-19", or "" for all). Under WSL nice only ranks work inside the
    VM: Windows sees every busy vCPU and starves its own side, which relays the TVs' streams to the kiosk (2 Dec: with
    songs being prepared Windows read up to 107% and the TVs stalled while the renderer's frames were on time)."""
    env = os.environ.get("SM_BATCH_CPUS")
    if env is not None:
        out: list[int] = []
        for part in env.split(","):
            part = part.strip()
            if "-" in part:
                a_, b_ = part.split("-", 1)
                out += list(range(int(a_), int(b_) + 1))
            elif part:
                out.append(int(part))
        return out
    n = os.cpu_count() or 1
    return [] if n < 8 else list(range(n - max(2, n // 5), n))


def batch_cmd(cmd: list[str], nice: int = 19, idle: bool = False) -> list[str]:
    """``cmd`` as karaoke batch work: on batch_cpus(), niced, and (``idle``) SCHED_IDLE: it gets only CPU nothing else
    wants. The GPU tools are not idle (they feed the GPU and have their own pace); the CPU-only jobs are."""
    pre: list[str] = []
    cpus = batch_cpus()
    if cpus and shutil.which("taskset"):
        pre += ["taskset", "-c", ",".join(str(c) for c in cpus)]
    if idle and shutil.which("chrt"):
        pre += ["chrt", "-i", "0"]
    return [*pre, "nice", "-n", str(nice), *cmd]


def popen(cmd: list[str], share: Callable[[], float] | None = None, nice: int | None = None,
          **kw: Any) -> subprocess.Popen:
    """Popen for a karaoke tool: niced, with the current share (kw: stdout, stderr, text, env, cwd). ``share`` and
    ``nice``: this tool's own, not the GPU lane's current ones (the careful pass's own lane)."""
    pc = Paced(share or current)
    p = subprocess.Popen(batch_cmd(cmd, current_nice if nice is None else nice),
                         env=pc.env(kw.pop("env", None)), **kw)
    pc.follow(p)
    return p


def run(cmd: list[str], *, timeout: float, **kw: Any) -> subprocess.CompletedProcess:
    """subprocess.run(cmd, capture_output=True, timeout=...) for a karaoke tool, niced and paced."""
    p = popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        raise
    return subprocess.CompletedProcess(p.args, p.returncode, out, err)


# ------------------------------------------------------------------ how long a song's preparation still needs
#: The GPU lane's stages, in order: the vocal taken out, the words heard, the lyrics fitted and each word timed.
GPU_STAGES = ("separate", "hear", "words")
#: The CPU lane's part before the GPU (find, download with the lyrics looked up beside it, WAV): measured 1 Dec.
FETCH_S = 17.0
#: After the GPU: the encodes' tail (they run beside the hearing), lyrics.json, ready.
FINISH_S = 3.0
DEFAULT_LEN_S = 240.0     # a song whose length isn't known yet
#: Flat-out seconds of a stage = fixed + rate x the song's length; paced (PREP_SHARE) = fixed + rate x length x slow.
#: Seeded from 1 Dec's nine songs on PC22 with both TVs live (separation 10 s start + 0.23x the song, paced runs
#: 15-38 s slower; word timing ~8 s of model start-up); "hear" is the new transcribe engine's guess until it is
#: measured. Every run teaches them again (Estimates.learn), kept beside the store.
SEED = {"separate": {"fixed": 10.0, "rate": 0.23, "slow": 1.5},
        "hear": {"fixed": 5.0, "rate": 0.15, "slow": 2.5},
        "words": {"fixed": 8.0, "rate": 0.02, "slow": 2.0}}


class Estimates:
    """Each GPU stage's seconds for a song of a given length, flat out and paced; learnt from what runs took."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.v = {k: dict(x) for k, x in SEED.items()}
        self.lock = threading.Lock()
        try:
            got = json.loads(path.read_text()) if path and path.is_file() else {}
            for k, x in got.items():
                if k in self.v:
                    self.v[k].update({f: float(x[f]) for f in ("rate", "slow") if f in x})
        except (OSError, ValueError, TypeError):
            pass

    def fixed(self, stage: str) -> float:
        return self.v[stage]["fixed"]

    def seconds(self, stage: str, length: float | None, paced: bool) -> float:
        x = self.v[stage]
        return x["fixed"] + x["rate"] * (length or DEFAULT_LEN_S) * (x["slow"] if paced else 1.0)

    def learn(self, stage: str, length: float | None, wall: float, share: float) -> None:
        """A stage that ran ``wall`` seconds at (on average) ``share``: flat out teaches its rate, paced its
        slowing; a run that changed speed midway teaches nothing."""
        if stage not in self.v or not length or wall <= 0:
            return
        x = self.v[stage]
        work = max(0.0, wall - x["fixed"])
        with self.lock:
            if share >= 0.95:
                x["rate"] = round(min(2.0, max(0.002, 0.5 * x["rate"] + 0.5 * work / length)), 4)
            elif abs(share - PREP_SHARE) <= 0.05 and x["rate"] * length > 1:
                x["slow"] = round(min(1 / 0.05, max(1.0, 0.5 * x["slow"] + 0.5 * work / (x["rate"] * length))), 3)
            else:
                return
            if self.path:
                try:
                    tmp = self.path.with_suffix(".tmp")
                    tmp.write_text(json.dumps(self.v))
                    os.replace(tmp, self.path)
                except OSError:
                    pass


class Progress:
    """One song's way through the GPU stages: what it has left at the paced speed, and each stage's wall seconds
    and the share it ran at (for the timing line and Estimates.learn). ``tick(share)`` each time the share is asked
    (every second while a tool runs); ``begin``/``end`` around each stage."""

    def __init__(self, est: Estimates, length: float | None, todo: tuple[str, ...] = GPU_STAGES,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.est, self.length, self.clock = est, length, clock
        self.todo = list(todo)
        self.stage: str | None = None
        self.t0 = self.last = 0.0
        self.done = 0.0             # flat-out seconds of the stage's work part done (after its fixed start-up)
        self.share = 1.0
        self.share_dt = 0.0         # share x seconds, and seconds, of the work part: its average share
        self.at_share = 0.0

    def begin(self, stage: str) -> None:
        if stage in self.todo:
            self.todo = self.todo[self.todo.index(stage) + 1:]
        self.stage, self.t0, self.done, self.share_dt, self.at_share = stage, self.clock(), 0.0, 0.0, 0.0
        self.last = self.t0

    def tick(self, share: float) -> None:
        now = self.clock()
        if self.stage is not None:
            start = self.t0 + self.est.fixed(self.stage)
            dt = max(0.0, now - max(self.last, start))
            self.done += dt * (1.0 if self.share >= 0.95 else 1.0 / self.est.v[self.stage]["slow"])
            self.share_dt += dt * self.share
            self.at_share += dt
        self.last, self.share = now, share

    def end(self, learn: bool = True) -> tuple[float, float]:
        """-> (wall seconds, average share) of the stage just done."""
        self.tick(self.share)
        wall = self.clock() - self.t0
        share = self.share_dt / self.at_share if self.at_share > 0 else self.share
        if learn and self.stage is not None:
            self.est.learn(self.stage, self.length, wall, share)
        self.stage = None
        return wall, share

    def left(self, paced: bool = True) -> float:
        """Seconds of GPU work it still has (this stage's rest and the stages after it), at the paced speed or flat
        out."""
        t = sum(self.est.seconds(s, self.length, paced) for s in self.todo)
        if self.stage is not None:
            x = self.est.v[self.stage]
            gone = self.clock() - self.t0
            work = x["rate"] * (self.length or DEFAULT_LEN_S)
            if gone < x["fixed"]:
                t += x["fixed"] - gone + work * (x["slow"] if paced else 1.0)
            else:
                self.tick(self.share)
                t += max(2.0, (work - self.done) * (x["slow"] if paced else 1.0))
        return t


def must_hurry(chain: list[tuple[float | None, float, float]]) -> tuple[float, float] | None:
    """``chain``: the song on the GPU, then each song waiting for it in the order the GPU takes them, as (seconds
    until its turn, None for no turn; its GPU seconds left at the paced speed; seconds before it can reach the GPU at
    all, its download). None when every one with a turn is ready in time with the song on the GPU paced; else (its
    turn, when it would be ready) of the first that wouldn't: the song on the GPU goes flat out."""
    t = 0.0
    for due, left, start_after in chain:
        t = max(t, start_after) + left
        if due is not None and SAFETY * (t + FINISH_S) + SLACK_S > due:
            return due, t + FINISH_S
    return None
