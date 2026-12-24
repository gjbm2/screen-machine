"""One picture of the big tank from the running Unreal session. Take the session's lock first, a step at a time so that others get in between:

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export                          # beforehand: needs neither lock nor card
    flock /tmp/aquarium-unreal.lock nice -n 10 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.bigtank_still --steps bring      # then materials, then level,still
    ... bigtank_still --steps level,still --screen north-screen --name bigtank_north               # after a change of the pose or the light alone

It never starts or stops the session. Only the big tank's own files are copied into the project, so nobody else's unfinished shaders go with them, and the
level that was open before is opened again at the end, whatever happens.
"""
from __future__ import annotations

import argparse
import shutil
import time

from aquarium.tools import unreal_run as ur
from aquarium.tools import unreal_server as us
from aquarium.tools.common import AQ, renders, win, workspace

LOAD = "import importlib, aq_bigtank\nimportlib.reload(aq_bigtank)\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", default="bring,materials,level,still")
    ap.add_argument("--only", default="", help="materials: which (manta sand rock water surface lamp)")
    ap.add_argument("--screen", default="south-screen", help="whose camera: a TV, or `belly` (straight ahead of the eye)")
    ap.add_argument("--pose", default="sweep", help="sweep, belly or raised (bigtank_export.spec)")
    ap.add_argument("--name", default="bigtank_first")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--percent", type=float, default=60)
    ap.add_argument("--warmup", type=int, default=60)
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
        for s, call in (("bring", "bring()"), ("materials", f"materials({only!r})"), ("level", f"level({a.screen!r}, {a.pose!r})")):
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
                if not us.session(LOAD + f"aq_bigtank.still(r'{win(out)}', {w}, {h}, {a.warmup}, {a.percent})"):
                    raise SystemExit(1)
                while not (out / "done.txt").exists() and time.time() - t0 < a.timeout:
                    time.sleep(.5)
            done = (out / "done.txt").read_text() if (out / "done.txt").exists() else "timed out"
            print(f"still {done} after {time.time() - t0:.0f}s:", *out.glob("*.png"))
            if done != "ok":
                raise SystemExit(1)
    finally:
        us.session(LOAD + "aq_bigtank.leave()")


if __name__ == "__main__":
    main()
