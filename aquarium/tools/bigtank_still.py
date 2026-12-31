"""One picture of the big tank from the running Unreal session. Take the session's lock first, a step at a time so that others get in between:

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export                          # beforehand: needs neither lock nor card
    flock /tmp/aquarium-unreal.lock nice -n 10 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.bigtank_still --steps bring      # then materials, then level,still
    ... bigtank_still --steps level,still --screen north-screen --name bigtank_north               # after a change of the pose or the light alone
    ... bigtank_still --steps bring --only turtle                                                  # one animal's import: manta sandtiger blacktip turtle
    ... bigtank_still --steps materials --only sandtiger                                           # one material
    ... bigtank_still --steps level,still --pose sandtiger_side --name bigtank_sandtiger_side      # one still a hold
    ... bigtank_still --steps level,still --pose turtle_beat --show --name bigtank_turtle_kept     # what the import kept of the mesh, as colours
    ... bigtank_still --steps live                                                                 # ready for the service: see aq_bigtank.live()

The level the service opens is the one with no animals in it. A `level` step saves one with a posed animal, so every run that has one ends by saving
the empty one again: what is on disk between holds is always the live level.

Poses: the manta's sweep belly (with --screen belly) raised curled; sandtiger_side sandtiger_turn blacktip_side blacktip_turn; turtle_beat turtle_turn
turtle_along; several joined by + stand in one picture. The round's ordered list of holds: aquarium/handover/big-tank-unreal.md.

It never starts or stops the session. Only the big tank's own files are copied into the project, so nobody else's unfinished shaders go with them, and the
level that was open before is opened again at the end, whatever happens.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path

from aquarium.tools import unreal_run as ur
from aquarium.tools import unreal_server as us
from aquarium.tools.common import AQ, renders, win, workspace

LOAD = "import importlib, aq_bigtank\nimportlib.reload(aq_bigtank)\n"
LIVE_SCREEN = "south-screen"          # whose camera stays in the saved level; the plug-in makes its own views and does not use it


def asked() -> dict:
    """How far each species' row says its material must be allowed to move a point (cm), by mesh name: what the plug-in checks."""
    rows = json.loads((AQ / "scene" / "big-tank.json").read_text())["species"]
    rows = rows.values() if isinstance(rows, dict) else rows
    return {r["mesh"].rsplit("/", 1)[-1]: r["wpo_cm"] for r in rows if "mesh" in r and "wpo_cm" in r}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", default="bring,materials,level,still")
    ap.add_argument("--only", default="", help="bring: which animals (manta sandtiger blacktip turtle); materials: which (manta sand rock water surface lamp "
                                               "sandtiger blacktip turtle show). Nothing: all")
    ap.add_argument("--screen", default="south-screen", help="whose camera: a TV, or `belly` (straight ahead of the eye)")
    ap.add_argument("--pose", default="sweep", help="see above; + joins several")
    ap.add_argument("--show", action="store_true", help="level: the animals wear M_BigTankShow (build it first: --steps materials --only show)")
    ap.add_argument("--name", default="bigtank_first")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--percent", type=float, default=60)
    ap.add_argument("--warmup", type=int, default=60)
    ap.add_argument("--frames", type=int, default=1, help="more than one: a clip, the water moving and the animals still")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--cost", action="store_true", help="with a clip: time its frames pass by pass (out/cost.csv; read it with bench --read)")
    ap.add_argument("--timeout", type=int, default=900, help="seconds for the picture itself")
    a = ap.parse_args()
    if not us.running():
        raise SystemExit("the build session is not running")
    with open(workspace() / "unreal" / "session.log", errors="replace") as f:
        if "-graphicsadapter=1" not in f.read(20000):
            raise SystemExit("this session was not started on the P4000 (--adapter 1): nothing done")
    for f in [*(AQ / "unreal" / "Shaders").glob("bigtank*.hlsl"), AQ / "unreal" / "Python" / "aq_bigtank.py"]:
        shutil.copyfile(f, ur.proj_dir() / f.relative_to(AQ / "unreal"))
    steps, (w, h) = a.steps.split(","), (int(x) for x in a.size.split("x"))
    only = [x for x in a.only.split(",") if x]
    try:
        for s, call in (("bring", f"bring({only!r})"), ("materials", f"materials({only!r})"), ("level", f"level({a.screen!r}, {a.pose!r}, {a.show!r})")):
            if s in steps:
                print(s, flush=True)
                if not us.session(LOAD + f"aq_bigtank.{call}"):
                    raise SystemExit(1)
        if "still" in steps:
            out = renders() / "unreal" / a.name
            out.mkdir(parents=True, exist_ok=True)
            for f in [*out.glob("*.png"), out / "done.txt"]:
                f.unlink(missing_ok=True)
            with ur.gpu_lock():
                t0 = time.time()
                if not us.session(LOAD + f"aq_bigtank.still(r'{win(out)}', {w}, {h}, {a.warmup}, {a.percent}, frames={a.frames}, fps={a.fps}, cost={a.cost})"):
                    raise SystemExit(1)
                while not (out / "done.txt").exists() and time.time() - t0 < a.timeout:
                    time.sleep(.5)
            done = (out / "done.txt").read_text() if (out / "done.txt").exists() else "timed out"
            made = sorted(out.glob("*.png"))
            print(f"still {done} after {time.time() - t0:.0f}s:", *(made if len(made) < 3 else [len(made), "frames,", made[0]]))
            if a.cost:                                            # the profiler writes where the engine keeps its own
                time.sleep(2)
                user = subprocess.run(["cmd.exe", "/c", "echo %LOCALAPPDATA%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
                local = Path(subprocess.run(["wslpath", user], capture_output=True, text=True).stdout.strip())
                found = [f for p in (ur.proj_dir() / "Saved" / "Profiling" / "CSV", local / "UnrealEngine" / "5.9" / "Saved" / "Profiling" / "CSV")
                         for f in p.glob("*.csv") if f.stat().st_mtime > t0]
                if found:
                    shutil.copyfile(max(found, key=lambda f: f.stat().st_mtime), out / "cost.csv")
                print("its cost:", out / "cost.csv" if found else "no profile was written")
            if done != "ok":
                raise SystemExit(1)
        if "live" in steps:
            print("live", flush=True)
            if not us.session(LOAD + f"aq_bigtank.live({asked()!r}, {LIVE_SCREEN!r})"):
                raise SystemExit(1)
    finally:
        if "level" in steps and "live" not in steps:
            us.session(LOAD + f"aq_bigtank.level({LIVE_SCREEN!r}, 'none')")
        us.session(LOAD + "aq_bigtank.leave()")


if __name__ == "__main__":
    main()
