"""The plug-in round: Breeze and the bending bodies go into the build session together. Run it only when the lead says so.

    cd <repo>; taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python aquarium/handover/wip/plugin-round/round.py          # all of it
    ... round.py --check                                       # before the lock: may it run?
    ... round.py --from after                                  # go on from a step, once what stopped it is put right
    ... round.py --undo                                        # patches out, the old plug-in back, the session up again

Steps, in order; it takes the Unreal lock once, stops at the first failure and says what state things are in:
    before    a clip of the fish and one of the sea as they are, with their GPU cost
    patch     the patches go into the working tree; the world's loops compile beside what follows
    sea       the session stops; the new plug-in runs alone on an empty map (AquariumDev, P4000): its shaders, and the sea at Breeze 0, 0.5, 1
    swap      the plug-in built in AquariumDev is copied into the shared project; the session starts with it
    materials water (the surface) and fish
    after     the fish again; stills at Breeze 0, 0.5, 1; a clip at each, with its GPU cost
It never commits, publishes, restarts a service or touches a screen. If a TV goes live it stops before the next render.
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import filecmp
import json
import os
import shutil
import statistics as st
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
os.environ |= {"SM_DEPLOYMENT": "finsbury", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "PYTHONPATH": str(REPO)}
sys.path.insert(0, str(REPO))
from aquarium.tools import unreal_build as ub, unreal_run as ur, unreal_server as us  # noqa: E402
from aquarium.tools.common import renders, workspace  # noqa: E402

STEPS = ["before", "patch", "sea", "swap", "materials", "after"]
PATCHES = ["unreal.patch", "world.patch"]                      # setting.patch is the lead's, after the publish
DEV, MAIN = ub.project_dir("AquariumDev"), ub.project_dir()
BIN = "Plugins/SMAquarium/Binaries/Win64"
OLD = workspace() / "unreal" / "plugin-before-round"
FISH = "anthias,chromis,surgeonfish,parrotfish,wrasse,snapper"
SCREEN = "devtest-l"
OUT = renders() / "clips"
SESSION = workspace() / "unreal" / "session.log"
T0 = time.time()


class Stop(SystemExit):
    pass


def say(*a) -> None:
    print(f"[{(time.time() - T0) / 60:4.1f} min]", *a, flush=True)


def tvs() -> None:
    """Nothing is drawn while somebody watches a TV."""
    try:
        s = json.load(urllib.request.urlopen("http://127.0.0.1:8702/api/state", timeout=5))["sessions"]
    except OSError:
        return                                                  # the renderer is down: nothing is live
    on = [x["screen"] for x in s if x["screen"] in ("north-screen", "south-screen") and x["state"] not in ("ended", "error")]
    if on:
        raise Stop(f"STOPPED: {', '.join(on)} is live")


def run(*cmd: str, need: str | None = None, refuse: tuple[str, ...] = ("DID NOT COMPILE", "FAILED", "Traceback")) -> str:
    say("$", " ".join(cmd))
    p = subprocess.Popen([sys.executable, "-m", *cmd], cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    out = []
    for line in p.stdout:
        out.append(line)
        print("     ", line.rstrip()[:260], flush=True)
    text = "".join(out)
    if p.wait() or any(r in text for r in refuse) or (need and need not in text):
        raise Stop(f"STOPPED: {cmd[0]} failed ({p.returncode})")
    return text


def patch(name: str, *how: str) -> bool:
    return subprocess.run(["patch", "-p1", "--no-backup-if-mismatch", "-s", "-f", "-r", "-", *how, "-i", str(HERE / name)], cwd=REPO,
                          capture_output=how != () and "--dry-run" in how).returncode == 0


def fresh() -> None:
    """The reef's level as it is on disk: the stills change its camera, unsaved."""
    res = us.call("import unreal\nassert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/Aquarium/Reef')", timeout=900)
    if not us.show(res):
        raise Stop("STOPPED: the reef's level does not open")


def on_p4000() -> bool:
    with open(SESSION, errors="replace") as f:
        return "-graphicsadapter=1" in f.read(20000)


def check(patched: bool, locked: bool) -> None:
    tvs()
    for p in PATCHES:
        if not patch(p, "--dry-run", *(["-R"] if patched else [])):
            raise Stop(f"STOPPED: {p} does not {'come out of' if patched else 'go into'} the working tree: nothing was changed. RESUME.md says how to make it again")
    if not (DEV / ub.DLL).exists():
        raise Stop("STOPPED: AquariumDev has no built plug-in (RESUME.md, Compile)")
    if not (us.running() if locked else us.alive()):            # asking the session writes the file that another's command may be in
        raise Stop("STOPPED: the build session is not running")
    if not on_p4000():
        raise Stop("STOPPED: the session is not on the P4000")
    for f in ("reef.json",):
        a, b = ur.workspace() / ur.draft("scene") / f, MAIN / "scene" / f
        if not filecmp.cmp(a, b, shallow=False):
            raise Stop(f"STOPPED: {a} is not the reef that the open level was built from ({b}): set AQ_DRAFT as the lead did for the level")
    say("may run: no TV live, patches fit, the plug-in is built, the session is up on the P4000, one reef")


# ---------------------------------------------------------------- what a clip costs
def profiles() -> set[Path]:
    return {f for p in (MAIN / "Saved/Profiling/CSV", Path("/mnt/c/Users/Greg/AppData/Local/UnrealEngine/5.9/Saved/Profiling/CSV")) for f in p.glob("*.csv")}


def console(*cmds: str) -> None:
    us.call("import unreal\nfor c in %r:\n    unreal.SystemLibrary.execute_console_command(None, c)" % (list(cmds),))


def costed(name: str, frames: int, *cmd: str) -> None:
    """Run it with Unreal's profiler on, and add the GPU milliseconds of its kept frames to the round's table."""
    tvs()
    had = profiles()
    console("r.GPUCsvStatsEnabled 1", "csvprofile start")
    try:
        run(*cmd)
    finally:
        console("csvprofile stop", "r.GPUCsvStatsEnabled 0")
    time.sleep(8)
    csv.field_size_limit(10 ** 9)
    new = sorted(profiles() - had, key=lambda f: f.stat().st_mtime)
    if not new:
        say(name, "no profile was written: cost unknown")
        return
    rows = list(csv.reader(open(new[-1], errors="replace")))
    head = max(rows, key=len)

    def median(i: int) -> float:
        v = []
        for r in rows:
            try:
                v.append(float(r[i]))
            except (ValueError, IndexError):
                pass
        return st.median(v[-frames:]) if v else 0.0
    cost = {n: round(median(i), 2) for i, n in enumerate(head) if n.startswith("GPU")}
    table = HERE / "cost.json"
    all_ = json.loads(table.read_text()) if table.exists() else {}
    all_[name] = {k: v for k, v in sorted(cost.items(), key=lambda x: -x[1]) if v >= 0.05}
    table.write_text(json.dumps(all_, indent=1))
    say(f"GPU cost, {name}:", "; ".join(f"{k} {v}" for k, v in list(all_[name].items())[:12]), "| sea:", {k: v for k, v in cost.items() if "SMSea" in k})


def sea_clip(name: str, *more: str) -> None:
    costed(name, 120, "aquarium.tools.day_stills", "0.7", "--name", name, "--screen", SCREEN, "--size", "1280x720", "--frames", "120", "--mp4", *more)


def fish(name: str) -> None:
    fresh()
    costed(name, 120, "aquarium.tools.fish_clip", name, FISH, "--mp4", f"{name}.mp4")


# ---------------------------------------------------------------- the steps
def before() -> None:
    fish("plug_fish_before")
    sea_clip("plug_before")


def patch_in() -> None:
    for i, p in enumerate(PATCHES):
        if not patch(p):
            for q in PATCHES[:i]:
                patch(q, "-R")
            raise Stop(f"STOPPED: {p} did not go in; the tree is as it was")
    say("patches in")


LOOPS: list[subprocess.Popen] = []


def loops() -> None:
    LOOPS.append(subprocess.Popen([sys.executable, "-m", "aquarium.service.world.compiled"], cwd=REPO))


def stop_session() -> None:
    if us.alive():
        us.stop()
    t = time.time()
    while us.alive():
        if time.time() - t > 120:
            raise Stop("STOPPED: the session does not end")
        time.sleep(2)
    say("session ended")


def sea() -> None:
    ub.sync(DEV)                                                # its shaders; code that differs makes the DLL stale
    if why := ub.stale(DEV):
        raise Stop(f"STOPPED: AquariumDev's plug-in is not the one in the tree ({why})")
    tvs()
    stop_session()
    from aquarium.service import breeze
    steep = []
    for level in (0.0, 0.5, 1.0):
        tvs()
        cvars = [x for k, v in {**breeze.settings(level)[0], "sm.Sea": 2, "sm.Sea.Wander": 0}.items() for x in ("--cvar", f"{k}={v}")]
        said = run("aquarium.tools.sea_check", "--project", "AquariumDev", "--adapter", "1", "--name", f"round_b{round(100 * level):03d}", *cvars, need="all finite: True",
            refuse=("Traceback", "Fatal error", ": error:", "all finite: False"))
        steep.append(float(said.split("steepness ")[1].split()[0]))
    if not (steep[0] < 0.15 and 0.9 < steep[1] < 1.1 and steep[2] > 1.2):
        raise Stop(f"STOPPED: the plug-in says the waves' steepness is {steep} at Breeze 0, 0.5 and 1: it should be about 0.05, 1 and 1.5")


def copy_plugin(src: Path) -> None:
    dst = MAIN / BIN
    ub.free_dlls(MAIN)
    ub.sync(MAIN)
    for f in src.iterdir():
        if ".in-use-" not in f.name and f.is_file():
            shutil.copyfile(f, dst / f.name)                    # a new date: later than the sources, as ub.stale() wants


def swap() -> None:
    stop_session()
    if not OLD.exists():
        shutil.copytree(MAIN / BIN, OLD, ignore=shutil.ignore_patterns("*.in-use-*"))
    copy_plugin(DEV / BIN)
    if why := ub.stale(MAIN):
        raise Stop(f"STOPPED: {why}")
    ur.sync_project()
    tvs()
    run("aquarium.tools.unreal_server", "start", "--adapter", "1", "--timeout", "900", need="shader model 6", refuse=("Traceback",))


def materials() -> None:
    tvs()
    run("aquarium.tools.unreal_server", "materials", "water,fish")


def after() -> None:
    if LOOPS and LOOPS[0].wait():
        raise Stop("STOPPED: the world's loops did not compile")
    fish("plug_fish_after")
    tvs()
    fresh()
    run("aquarium.tools.day_stills", "0.7", "--name", "plug", "--screen", SCREEN, "--size", "2560x1440", "--breeze", "0", "0.5", "1")
    for b in ("0", "0.5", "1"):
        sea_clip("plug_clip", "--breeze", b)
        table = json.loads((HERE / "cost.json").read_text()) if (HERE / "cost.json").exists() else {}
        if "plug_clip" in table:
            table[f"plug_clip breeze {b}"] = table.pop("plug_clip")
            (HERE / "cost.json").write_text(json.dumps(table, indent=1))
    fresh()
    say("done. Look at:", OUT, "(plug_fish_before/after.mp4, night_plug_before_070_*.mp4, night_plug_clip_070_b*.mp4),", renders() / "unreal", "(night_plug_070_b*)")


def undo() -> None:
    """The tree and the shared project as they were."""
    say("undoing")
    stop_session()
    for p in reversed(PATCHES):
        if patch(p, "--dry-run", "-R"):
            patch(p, "-R")
    if OLD.exists():
        copy_plugin(OLD)
    ur.sync_project()
    run("aquarium.tools.unreal_server", "start", "--adapter", "1", "--timeout", "900", need="shader model 6", refuse=("Traceback",))
    say("patches out, old plug-in back, session up. If `materials` had run: unreal_server materials water,fish")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--undo", action="store_true")
    ap.add_argument("--from", dest="start", choices=STEPS, default="before")
    a = ap.parse_args()
    at = STEPS.index(a.start)
    if a.check:
        return check(at > 1, False)
    with open("/tmp/aquarium-unreal.lock", "a") as lock:
        t = time.time()
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.time() - t > 60:
                    raise Stop("STOPPED: somebody has the Unreal lock: nothing was done")
                time.sleep(2)
        if a.undo:
            return undo()
        if a.start in ("before", "patch", "materials", "after"):
            check(at > 1, True)
        now = a.start
        try:
            for now in STEPS[at:]:
                say("== " + now)
                {"before": before, "patch": patch_in, "sea": sea, "swap": swap, "materials": materials, "after": after}[now]()
                if now == "patch" or (at > 1 and now == a.start):
                    loops()
        except BaseException as e:
            say(e if isinstance(e, Stop) else repr(e))
            for p in LOOPS:
                if p.poll() is None:
                    p.terminate()
            if now in ("sea", "swap"):                          # the tree must not stay ahead of the plug-in that everybody uses
                undo()
            else:
                say({"before": "nothing was changed", "patch": "the tree is as it was"}.get(now, "the new plug-in is in and matches the tree"),
                    f"- go on with: round.py --from {now}")
            raise SystemExit(1)


if __name__ == "__main__":
    main()
