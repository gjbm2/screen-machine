"""The one Unreal build session, in turns: a folder of job files and one runner that takes them.

    PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
    $PY add kelp --minutes 6 --who "Aquarium scenes" "scene_still --module aq_kelp --steps materials" "scene_still --module aq_kelp --steps level,still"
    $PY wait <id>                 # until it has run; prints the end of its output; exit 0 when every step worked
    $PY list                      # what runs, what waits in which order, the last results
    $PY drop <id>                 # take back one that has not started
    $PY run --make-way-for north-screen,south-screen,devtest-l,devtest-r       # the runner: one, started by the reef's lead

A step is a module of ``aquarium.tools`` with its arguments. The runner holds the build session's lock for the whole job, so a step must
not take it. The steps run in the working tree as it is when their turn comes. The first step that fails ends its job, and one that takes
more than twice its ``minutes`` (3 at least) is stopped; then the session has to answer again before the next job starts.

Who is next: the scenes in ``order`` (a line each, the lead's file beside the jobs) first; then the scene that ran last, three jobs in a row at
most, because it still has its level open; then who has waited longest. While a screen named in ``--make-way-for`` shows a live picture, jobs go on
slower, never not at all (the owner, 24 Dec): after each the session rests for as long as the job took, and it has NARROW processors: its idle priority makes way for Windows' programs only, not for WSL, where the
animals are worked out (24 Dec: a job took six cores beside the owner's live picture and doubled the time of every step).

With ``--adapter`` the runner also closes a session that nobody has used for IDLE_S, and starts one when the next job comes (the owner, 26 Dec: one
was left open all night, with 4.7 GB and a third of the P4000). While the aquarium has an engine on that card and there is no room for both, the
next session waits: it would push the live picture off the card. A session that is open already goes on.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from aquarium.tools.common import workspace

LOCK = Path("/tmp/aquarium-unreal.lock")
REPO = Path(__file__).resolve().parents[2]
IN_A_ROW = 3
AGAIN_S = 900.0                  # a session that dies again sooner than this after a new start is left for the lead to look at
STUCK = "FAILED: Unreal still plays a render"      # scene_still.py's own words
IDLE_S = 600.0                  # as the live aquarium's own (--idle-s)
QUIT_S = 60.0                   # it is ended the hard way when it has not gone by then
ROOM_MB = 3400 + 1000           # a build session's own, and what the aquarium's engine wants left on its card (KEEP_MB in service/engine.py)
CLEAR_MB = 1000 + 2400           # below this the aquarium's engine may be thrown off its card (KEEP_MB) while it goes from resting to a scene on the screens
NARROW = 2                      # logical processors for the build session while somebody watches


def folder() -> Path:
    d = workspace() / "unreal" / "jobs"
    for sub in ("waiting", "running", "done"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


def add(scene: str, steps: list[str], minutes: float, who: str) -> str:
    if not re.fullmatch(r"[a-z0-9-]+", scene):
        sys.exit(f"a scene's name has small letters, digits and '-': {scene!r}")
    for s in steps:
        tool = (shlex.split(s) or [""])[0]
        if not re.fullmatch(r"\w+", tool) or not (REPO / "aquarium" / "tools" / f"{tool}.py").exists():
            sys.exit(f"no such tool in aquarium/tools: {tool!r}")
        if tool in ("publish", "unreal_jobs"):
            sys.exit(f"{tool} is not a job")
    d, now = folder(), time.time()
    name = f"{time.strftime('%d-%H%M%S', time.localtime(now))}-{scene}"
    job = dict(id=name, scene=scene, who=who, minutes=minutes, steps=steps, asked=now)
    part = d / f"{name}.part"
    part.write_text(json.dumps(job, indent=1))
    n = 1
    while True:                                             # two in the same second: the second one gets a number
        try:
            os.link(part, d / "waiting" / f"{job['id']}.json")
            break
        except FileExistsError:
            n += 1
            job["id"] = f"{name}-{n}"
            part.write_text(json.dumps(job, indent=1))
    part.unlink()
    return job["id"]


def jobs(where: str) -> list[dict]:
    out = []
    for f in (folder() / where).glob("*.json"):
        try:
            out.append(json.loads(f.read_text()))
        except (OSError, ValueError):                       # taken back or moved on while we looked
            pass
    return sorted(out, key=lambda j: j["asked"])


def in_turn(waiting: list[dict], order: list[str], ran: list[str]) -> list[dict]:
    """The waiting jobs, next first. ``ran``: the scenes of the jobs so far, the last one last."""
    last = ran[-1] if ran else None
    stays = last is not None and ran[-IN_A_ROW:] != [last] * IN_A_ROW
    return sorted(waiting, key=lambda j: (order.index(j["scene"]) if j["scene"] in order else len(order),
                                          not (stays and j["scene"] == last), j["asked"]))


def ordered() -> list[str]:
    f = folder() / "order"
    return [s.strip() for s in f.read_text().splitlines() if s.strip()] if f.exists() else []


def live(screens: list[str]) -> list[str]:
    """Which of these show a live picture now. A renderer that does not answer shows none."""
    if not screens:
        return []
    import smconfig
    try:
        with urllib.request.urlopen(smconfig.url("stream") + "/api/state", timeout=4) as r:
            return [s["screen"] for s in json.load(r)["sessions"] if s["screen"] in screens]
    except (OSError, ValueError, KeyError):
        return []


def rest_s(last: dict | None, now: float) -> float:
    """Beside a live picture: how much longer the session rests, as long in all as its last job took."""
    return max(0.0, 2 * last["ended"] - last["began"] - now) if last else 0.0


def narrow(pid: str, on: bool) -> str:
    """Keep the build session and its shader compilers to the last NARROW processors, or give them all back."""
    ps = (f"$n=[Environment]::ProcessorCount; $all=[long]([math]::Pow(2,$n)-1); $m=if({int(on)}){{$all -bxor [long]([math]::Pow(2,$n-{NARROW})-1)}}else{{$all}}; "
          f"$p=@(Get-Process -Id {int(pid)} -ErrorAction SilentlyContinue | ? ProcessName -like 'UnrealEditor*'); if($p){{"
          "$p+=@(Get-CimInstance Win32_Process -Filter \"ParentProcessId=$($p[0].Id) AND Name='ShaderCompileWorker.exe'\" | % { Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }); "
          "$p | % { try { $_.ProcessorAffinity=[IntPtr]$m; \"$($_.ProcessName) $('{0:x}' -f [long]$_.ProcessorAffinity)\" } catch {} } }")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=30)
    return "; ".join(r.stdout.split("\n")).strip("; \r")


WANTED = threading.Event()      # the live aquarium needs the memory of the build session's card: it comes first


def crowded(adapter: int | None) -> bool:
    """Does the live aquarium's engine on this card need the memory? When it says that it has no room, and before that: when somebody has opened a
    scene that it draws, and little is left. (28 Dec, 01:20: a job started 10 s before the TVs opened a scene, and by the time it was stopped the
    live engine had left the card. It takes about 8 s from the first viewer to that.)"""
    import smconfig
    if adapter is None:
        return False
    try:
        with urllib.request.urlopen(smconfig.url("aquarium") + "/api/v1/status", timeout=3) as r:
            mine = [e for e in json.load(r).get("engines") or [] if e.get("adapter") == adapter]
        return any(e.get("crowded") or (e.get("screens") and (e.get("free_mb") or CLEAR_MB) < CLEAR_MB) for e in mine)
    except (OSError, ValueError):
        return False


def make_way(screens: list[str], adapter: int | None = None, every_s: float = 1.0) -> None:
    """For as long as the runner lives: whoever watches comes before a job that is already running."""
    done: tuple | None = None
    while True:
        (WANTED.set if crowded(adapter) else WANTED.clear)()
        try:
            pid = (workspace() / "unreal" / "session.pid").read_text().strip()
            now = (pid, bool(live(screens)))
            if now != done:
                if now[1] or done is not None:
                    print(f"{time.strftime('%T')} the build session {'makes way' if now[1] else 'has the processor back'}: {narrow(*now)}", flush=True)
                done = now
        except (OSError, ValueError, subprocess.SubprocessError):
            pass                                            # no session, or Windows is slow to answer: again soon
        time.sleep(every_s)


def session() -> bool:
    """Is there an Unreal to build with? No answer from Windows counts as yes: a job finds out for itself."""
    from aquarium.tools import unreal_server
    try:
        return unreal_server.alive()
    except (OSError, ValueError, subprocess.SubprocessError):
        return True


def kill() -> None:
    pid = int((workspace() / "unreal" / "session.pid").read_text())
    subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                    f"Get-Process -Id {pid} -ErrorAction SilentlyContinue | Where-Object ProcessName -like 'UnrealEditor*' | Stop-Process -Force"], timeout=120)


def used() -> tuple[str, float]:
    """The session's process id, and when it was last started or told to do something (every ``unreal_server.call`` writes push_cmd.py)."""
    d = workspace() / "unreal"
    try:
        pid = d / "session.pid"
        return pid.read_text().strip(), max(f.stat().st_mtime for f in (pid, d / "push_cmd.py") if f.exists())
    except (OSError, ValueError):
        return "", 0.0


def close_idle(gone: str, now: bool = False) -> str:
    """Close a session that nobody has used for IDLE_S, or that has no job ``now``. ``gone``: the last one known to have ended; returns the same for next time."""
    from aquarium.tools import unreal_server
    pid, at = used()
    if not pid or pid == gone or not now and time.time() - at < IDLE_S:
        return gone
    with open(LOCK, "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:                             # somebody has it in hand
            return gone
        if used() != (pid, at):
            return gone
        try:
            if unreal_server.alive():
                print(f"{time.strftime('%T')} the build session is closed: {'the live aquarium needs its card' if now else f'nobody has used it for {(time.time() - at) / 60:.0f} min'}", flush=True)
                unreal_server.stop()
                t0 = time.time()
                while unreal_server.alive():
                    if time.time() - t0 > QUIT_S:
                        kill()
                        break
                    time.sleep(3)
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            print(f"{time.strftime('%T')} the idle build session could not be closed: {e}", flush=True)
            return gone                                     # used() is new now, so not again before another IDLE_S
    return pid


def no_room(adapter: int) -> str:
    """Why a build session cannot open beside the aquarium's own engine on this card now, or ""."""
    import smconfig
    try:
        with urllib.request.urlopen(smconfig.url("aquarium") + "/api/v1/status", timeout=3) as r:
            engines = json.load(r).get("engines") or []
        mine = [e for e in engines if e.get("adapter") == adapter and e.get("pid")]
        if not mine:
            return ""
        need = ROOM_MB - 1000 + CLEAR_MB if any(e.get("screens") for e in mine) else ROOM_MB         # with less it would be stopped again at once (crowded)
        free = int(subprocess.run([shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi", "-i", str(adapter), "--query-gpu=memory.free",
                                   "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return ""                                       # nobody can say: as before
    return f"the aquarium is on card {adapter} and {free} MB are free, {need} are needed" if free < need else ""


def new_session(why: str, adapter: int, end: bool = False) -> bool:
    """A build session in place of one that died or is stuck. The lock is held. ``end``: the old one is still there and has to go first."""
    from aquarium.tools import unreal_server
    print(f"{time.strftime('%T')} a new build session: {why}", flush=True)
    try:
        if end:
            kill()
            time.sleep(5)
        unreal_server.start(timeout=900, spare=22, adapter=adapter)
        return True
    except (SystemExit, OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"{time.strftime('%T')} it did not come up: {e}", flush=True)
        return False


def run_job(job: dict) -> dict:
    """Every step, one after the other, its output in done/<id>.txt. The lock is held. ``gave_way``: stopped for the live aquarium, to be done again."""
    d, job["began"] = folder(), time.time()
    steps = job["steps"]
    with open(d / "done" / f"{job['id']}.txt", "w") as out:
        for s in steps:
            out.write(f"$ {s}\n")
            out.flush()
            p = subprocess.Popen([sys.executable, "-m", *shlex.split("aquarium.tools." + s)], cwd=REPO, stdout=out,
                                 stderr=subprocess.STDOUT, start_new_session=True)
            end = job["began"] + max(3.0, 2 * job["minutes"]) * 60
            while (code := p.poll()) is None:
                if WANTED.is_set() or time.time() > end:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
                    if WANTED.is_set():
                        out.write("stopped: the live aquarium needs the card; it is done again later\n")
                        return {**job, "gave_way": True, "ended": time.time()}
                    code = "stopped: it took more than twice its minutes"
                    break
                time.sleep(0.5)
            if code:
                job["failed"] = f"{s}: {code if isinstance(code, str) else f'exit {code}'}"
                out.write(f"FAILED {job['failed']}\n")
                break
    job["ended"] = time.time()
    (d / "done" / f"{job['id']}.json").write_text(json.dumps(job, indent=1))
    return job


def runner(screens: list[str], adapter: int | None = None) -> None:
    d = folder()
    mine = open(d / "runner.lock", "a")
    try:
        fcntl.flock(mine, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("a runner is already at work")
    for f in (d / "running").glob("*.json"):                # a runner that was killed left it: it goes again
        f.rename(d / "waiting" / f.name)
    ran: list[str] = []
    last: dict | None = None
    rests = gone = False
    full = ""
    tried = looked = 0.0
    shut = ""
    if screens:
        threading.Thread(target=make_way, args=(screens, adapter), daemon=True).start()
    while True:
        if WANTED.is_set() and adapter is not None:
            shut = close_idle(shut, now=True)
            time.sleep(3)
            continue
        next_ones = in_turn(jobs("waiting"), ordered(), ran)
        rest = rest_s(last, time.time()) if next_ones else 0.0
        busy = live(screens) if rest else []
        if busy and not rests:
            print(f"{time.strftime('%T')} a rest of {rest / 60:.1f} min: {', '.join(busy)} is live", flush=True)
        rests = bool(busy)
        if not next_ones and adapter is not None and time.time() - looked > 30:
            looked, was = time.time(), shut
            shut = close_idle(shut)
            if shut != was:
                tried = 0.0                                 # it did not die: the next job starts a new one at once
        if not next_ones or rests:
            time.sleep(min(5.0, rest) if rests else 1)
            continue
        there = session()                                   # it can die (24 Dec 17:07, a graphics crash): no job is lost, and it is started again
        if not there and adapter is not None and (why := no_room(adapter)):
            if not full:
                print(f"{time.strftime('%T')} the jobs wait: {why}", flush=True)
            full = why
            time.sleep(10)
            continue
        full = ""
        if not there and adapter is not None and time.time() - tried > AGAIN_S:     # not again and again: a second death soon after is for the reef's lead to look at
            tried = time.time()
            with open(LOCK, "a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                there = session() or new_session("none is open", adapter)
        if not there and not gone:
            print(f"{time.strftime('%T')} no build session: the jobs wait until the reef's lead has started one", flush=True)
        gone = not there
        if gone:
            time.sleep(10)
            continue
        with open(LOCK, "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if not session():                               # it died while we waited for the lock
                continue
            job = next(iter(in_turn(jobs("waiting"), ordered(), ran)), None)        # it may have changed while we waited
            if job is None:
                continue
            here = d / "running" / f"{job['id']}.json"
            try:
                (d / "waiting" / here.name).rename(here)
            except FileNotFoundError:                       # taken back
                continue
            print(f"{time.strftime('%T')} {job['id']} ({job['who']}, about {job['minutes']:g} min)", flush=True)
            job = run_job(job)
            if job.get("gave_way"):
                here.rename(d / "waiting" / here.name)
                print(f"{time.strftime('%T')} {job['id']} is stopped and waits: the live aquarium needs the card", flush=True)
                kill()                                      # it is in the middle of something; the next job opens a new one
                continue
            last = job
            here.unlink(missing_ok=True)
            ran.append(job["scene"])
            print(f"{time.strftime('%T')} {job['id']}: {job.get('failed') or 'ok'}, {(job['ended'] - job['began']) / 60:.1f} min", flush=True)
            if adapter is not None and job.get("failed") and STUCK in (d / "done" / f"{job['id']}.txt").read_text(errors="replace"):    # no level can be opened in it again
                tried = time.time()
                new_session("the old one is stuck in a render that never started", adapter, end=True)
            elif "stopped" in job.get("failed", ""):        # Unreal is still at it
                from aquarium.tools import unreal_server
                while unreal_server.alive() and not unreal_server.call("pass", wait=60).get("success"):
                    time.sleep(5)


def wait(name: str) -> int:
    d = folder()
    while not (d / "done" / f"{name}.json").exists():
        if not any((d / w / f"{name}.json").exists() for w in ("waiting", "running", "done")):
            time.sleep(1)                                   # between two folders
            if not any((d / w / f"{name}.json").exists() for w in ("waiting", "running", "done")):
                print(f"no job {name}: never there, or taken back")
                return 2
        time.sleep(2)
    print("\n".join((d / "done" / f"{name}.txt").read_text(errors="replace").splitlines()[-40:]))
    return 1 if json.loads((d / "done" / f"{name}.json").read_text()).get("failed") else 0


def show() -> None:
    now = time.time()
    for j in jobs("running"):
        print(f"runs     {j['id']}  {j['who']}, about {j['minutes']:g} min")
    done = jobs("done")
    for j in in_turn(jobs("waiting"), ordered(), [x["scene"] for x in sorted(done, key=lambda x: x["ended"])]):
        print(f"waits    {j['id']}  {j['who']}, about {j['minutes']:g} min, asked {(now - j['asked']) / 60:.0f} min ago")
    for j in sorted(done, key=lambda x: x["ended"])[-8:]:
        print(f"done     {j['id']}  {j.get('failed') or 'ok'}, {(j['ended'] - j['began']) / 60:.1f} min, waited {(j['began'] - j['asked']) / 60:.0f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    a = sub.add_parser("add")
    a.add_argument("scene")
    a.add_argument("steps", nargs="+")
    a.add_argument("--minutes", type=float, required=True, help="how long it should take")
    a.add_argument("--who", required=True, help="whose job it is")
    for name in ("wait", "drop"):
        sub.add_parser(name).add_argument("id")
    sub.add_parser("list")
    run = sub.add_parser("run")
    run.add_argument("--make-way-for", default="", help="screens beside whose live picture it works slower, with commas")
    run.add_argument("--adapter", type=int, help="the graphics card on which it starts a new build session when none is open or it is stuck, and closes one nobody uses; without it the jobs wait for one")
    o = ap.parse_args()
    if o.do == "add":
        print(add(o.scene, o.steps, o.minutes, o.who))
    elif o.do == "wait":
        sys.exit(wait(o.id))
    elif o.do == "drop":
        try:
            (folder() / "waiting" / f"{o.id}.json").unlink()
        except FileNotFoundError:
            sys.exit(f"{o.id} is not waiting")
    elif o.do == "list":
        show()
    else:
        runner([s for s in o.make_way_for.split(",") if s], o.adapter)


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("unreal_jobs")        # it only asks the renderer which screens are live (smconfig/devices.py)
    main()
