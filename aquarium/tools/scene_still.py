"""One picture of any scene from the running Unreal build session. Take the session's lock first, a step at a time so that others get in between:

    STILL="flock /tmp/aquarium-unreal.lock nice -n 10 $HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.scene_still --module aq_kelp --shaders 'kelp*.hlsl'"
    $STILL --steps bring                                        # then materials, then level,still
    $STILL --steps level,still --name kelp_north --call "level=level('north-screen')"
    $STILL --steps materials --call "materials=materials(['frond'])"
    $STILL --steps level,still --call "level=level('south-screen', 'posed')" --rest "level('south-screen', 'none')"
    $STILL --steps live --call "live=live({'SM_KelpFrond': 40})"

--module is the scene's script in aquarium/unreal/Python; it has bring(), materials(), level(), still(out_dir, width, height, ...), leave()
and, for the service, live(). A step runs the call of its own name with no arguments unless --call STEP=TEXT gives another (TEXT is the
text after `aq_<scene>.`; in still's, {out} {w} {h} are filled in: the default is "still({out}, {w}, {h})"). The picture is
<workspace>/renders/unreal/<name>/*.png; still() writes done.txt there when it has finished ("ok", or what went wrong).

--rest: a call made at the end of every run that had a `level` step and no `live` step, for a scene whose `level` saves a level with posed
animals: what is on disk between holds is then always the level the service opens. leave() is called at the end, whatever happens.

It never starts or stops the session. Only the scene's own files go into the project: the shaders that --shaders names (aquarium/unreal/
Shaders, comma separated patterns) and its script, so nobody else's unfinished shaders go with them. Try the script first without the
session: aquarium/tools/unreal_dry.py.

Not here: the lock (the line above takes it), exporting the scene's meshes, any step of a scene's own (write that scene a small driver,
as jellies_still.py's `points`). bigtank_still.py and jellies_still.py are those scenes' own drivers and are not changed by this file.
"""
from __future__ import annotations

import argparse
import shutil
import time

from aquarium.tools import unreal_run as ur
from aquarium.tools import unreal_server as us
from aquarium.tools.common import AQ, renders, win, workspace

STEPS = ("bring", "materials", "level", "still", "live")
ADAPTER = "-graphicsadapter=1"          # the build session's card, as unreal_server starts it (--adapter 1): a session on any other card is left alone


def own_files(module: str, shaders: str) -> list:
    """The scene's script and its shaders. A pattern that names nothing is a mistake, not an empty list."""
    out = [AQ / "unreal" / "Python" / f"{module}.py"]
    if not out[0].is_file():
        raise SystemExit(f"no such script: {out[0]}")
    for pattern in [p for p in shaders.split(",") if p]:
        if not (found := sorted((AQ / "unreal" / "Shaders").glob(pattern))):
            raise SystemExit(f"no shader is named {pattern} in aquarium/unreal/Shaders")
        out += found
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--module", required=True, help="the scene's script: aq_<scene>")
    ap.add_argument("--shaders", default="", help="its shaders, as patterns: 'kelp*.hlsl'")
    ap.add_argument("--steps", default="bring,materials,level,still", help="of " + ", ".join(STEPS))
    ap.add_argument("--call", action="append", default=[], metavar="STEP=TEXT", help="that step's call instead of its plain one")
    ap.add_argument("--rest", default="", metavar="TEXT", help="the call that puts the saved level back as the service opens it")
    ap.add_argument("--name", required=True, help="the picture's folder under <workspace>/renders/unreal/")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--timeout", type=int, default=900, help="seconds for the picture itself")
    a = ap.parse_args(argv)
    steps = a.steps.split(",")
    calls = {s: f"{s}()" for s in STEPS} | {"still": "still({out}, {w}, {h})"} | dict(c.split("=", 1) for c in a.call)
    if bad := [s for s in [*steps, *calls] if s not in STEPS]:
        raise SystemExit(f"not a step: {bad}; the steps are {', '.join(STEPS)}")
    w, h = (int(x) for x in a.size.split("x"))
    files = own_files(a.module, a.shaders)
    if not us.running():
        raise SystemExit("the build session is not running")
    with open(workspace() / "unreal" / "session.log", errors="replace") as f:
        if ADAPTER not in f.read(20000):
            raise SystemExit("this session was not started on the build card (--adapter 1): nothing done")
    for f in files:
        shutil.copyfile(f, ur.proj_dir() / f.relative_to(AQ / "unreal"))
    load = f"import importlib, {a.module}\nimportlib.reload({a.module})\n"

    def run(text: str) -> bool:
        return us.session(load + f"{a.module}.{text}")
    try:
        for s in ("bring", "materials", "level"):
            if s in steps:
                print(s, flush=True)
                if not run(calls[s]):
                    raise SystemExit(1)
        if "still" in steps:
            out = renders() / "unreal" / a.name
            out.mkdir(parents=True, exist_ok=True)
            for f in [*out.glob("*.png"), out / "done.txt"]:
                f.unlink(missing_ok=True)
            with ur.gpu_lock():
                t0 = time.time()
                if not run(calls["still"].replace("{out}", f"r'{win(out)}'").replace("{w}", str(w)).replace("{h}", str(h))):
                    raise SystemExit(1)
                while not (out / "done.txt").exists() and time.time() - t0 < a.timeout:
                    time.sleep(.5)
            done = (out / "done.txt").read_text() if (out / "done.txt").exists() else "timed out"
            print(f"still {done} after {time.time() - t0:.0f}s:", *out.glob("*.png"))
            if done != "ok":
                raise SystemExit(1)
        if "live" in steps:
            print("live", flush=True)
            if not run(calls["live"]):
                raise SystemExit(1)
    finally:
        if a.rest and "level" in steps and "live" not in steps:
            run(a.rest)
        run("leave()")


if __name__ == "__main__":
    main()
