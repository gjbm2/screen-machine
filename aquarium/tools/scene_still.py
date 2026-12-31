"""One picture of any scene from the running Unreal build session. Take the session's lock first, a step at a time so that others get in between:

    STILL="flock /tmp/aquarium-unreal.lock nice -n 10 $HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.scene_still --module aq_kelp --shaders 'kelp*.hlsl'"
    $STILL --steps bring                                        # then materials, then level,still
    $STILL --steps level,still --name kelp_north --call "level=level('north-screen')"
    $STILL --steps materials --call "materials=materials(['frond'])"
    $STILL --steps level,still --call "level=level('south-screen', 'posed')" --rest "level('south-screen', 'none')"
    $STILL --steps live                                         # its limits come from aquarium/scene/kelp.json

Normally as a job of the queue, which holds the lock: aquarium/tools/unreal_jobs.py (examples: aquarium/handover/platform/scene-script.md).

--module is the scene's script in aquarium/unreal/Python; it has bring(), materials(), level(), still(out_dir, width, height, ...), leave()
and, for the service, live(). A step runs the call of its own name with no arguments unless --call STEP=TEXT gives another (TEXT is the
text after `aq_<scene>.`; in still's, {out} {w} {h} are filled in: the default is "still({out}, {w}, {h})"). The picture is
<workspace>/renders/unreal/<name>/*.png; still() writes done.txt there when it has finished ("ok", or what went wrong).

--rest: a call made at the end of every run that had a `level` step and no `live` step, for a scene whose `level` saves a level with posed
animals: what is on disk between holds is then always the level the service opens. leave() is called at the end, whatever happens.

It never starts or stops the session. What goes into the project, printed each time: the scene's script; every aq_* module it imports that is not one of
the reef's own (those the session loads by itself); the shaders that these name in their text (a name, or the beginning of names that ends in _), and any that
--shaders adds (comma separated patterns). A shader or a module that belongs to the reef, the big tank or the jellies stays as the project has it. Then the shared
modules are loaded afresh in the order they need, and the scene's script after them, so nobody runs on yesterday's copy.
The scene file and the TVs' cameras are handed over at every run (<workspace>/assets/<view>/view.json), and a mesh or map that was made again since write_spec is marked
for import. Try the script first without the session: aquarium/tools/unreal_dry.py.

--cost: with a clip (--call "still=still({out}, {w}, {h}, frames=120, cost=True)"), the engine's own profile of it is fetched to <the picture's folder>/cost.csv.

Not here: the lock (the line above takes it), exporting the scene's meshes, any step of a scene's own (write that scene a small driver,
as jellies_still.py's `points`). bigtank_still.py and jellies_still.py are those scenes' own drivers and are not changed by this file.
"""
from __future__ import annotations

import argparse
import ast
import shutil
import subprocess
import time
from pathlib import Path

from aquarium.tools import unreal_run as ur
from aquarium.tools import unreal_server as us
from aquarium.tools.common import AQ, renders, win, workspace

STEPS = ("bring", "materials", "level", "still", "live")
ADAPTER = "-graphicsadapter=1"          # the build session's card, as unreal_server starts it (--adapter 1): a session on any other card is left alone


# loaded afresh by unreal_server.session() for every command, and the reef's to change: never copied from here
REEF = ("aq_lib", "aq_waves", "aq_sea", "aq_quality", "aq_import", "aq_materials", "aq_level", "aq_fish", "aq_render", "aq_anemone", "aq_moray", "aq_treeworm", "aq_watchman")
SETTLED = (*REEF, "aq_bigtank", "aq_jellies")            # live scenes: their files go in by their own drivers
PYTHON, SHADERS = AQ / "unreal" / "Python", AQ / "unreal" / "Shaders"


def modules(module: str, python=PYTHON) -> list[str]:
    """The scene's script and the shared modules it stands on, each after those it needs; the script last."""
    from aquarium.tools.unreal_dry import _imports
    return [m for m in _imports(module, python) if m == module or m not in SETTLED]


def named_shaders(script: Path) -> set[Path]:
    """The shader files that a script names in its text: by their name, or by how their names begin ("tank_shell_")."""
    words = {n.value for n in ast.walk(ast.parse(script.read_text(encoding="utf-8"))) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    return {f for f in SHADERS.glob("*.hlsl") if f.stem in words or any(len(w) > 4 and w.endswith("_") and f.stem.startswith(w) for w in words)}


def shaders_of(module: str, python=PYTHON) -> list[Path]:
    of = lambda m: named_shaders(next(f for f in (Path(python) / f"{m}.py", PYTHON / f"{m}.py") if f.is_file()))      # noqa: E731
    theirs = set().union(*(named_shaders(PYTHON / f"{m}.py") for m in SETTLED if m != module))
    return sorted(set().union(*(of(m) for m in modules(module, python))) - theirs)


def own_files(module: str, shaders: str) -> list:
    """What this scene brings with it. A pattern that names nothing is a mistake, not an empty list."""
    if not (PYTHON / f"{module}.py").is_file():
        raise SystemExit(f"no such script: {PYTHON / module}.py")
    out = [PYTHON / f"{m}.py" for m in modules(module)] + shaders_of(module)
    for pattern in [p for p in shaders.split(",") if p]:
        if not (found := sorted(SHADERS.glob(pattern))):
            raise SystemExit(f"no shader is named {pattern} in aquarium/unreal/Shaders")
        out += [f for f in found if f not in out]
    return out


def copy(files: list, project: Path) -> None:
    said = {"new": [], "changed": [], "as it was": []}
    for f in files:
        to = project / f.relative_to(AQ / "unreal")
        how = "new" if not to.exists() else "as it was" if to.read_bytes() == f.read_bytes() else "changed"
        if how != "as it was":
            shutil.copyfile(f, to)
        said[how].append(f.name)
    for how, names in said.items():
        if names:
            print(f"into the project, {how}: {', '.join(names)}", flush=True)


def asked(view: str) -> dict:
    """How far each species' own movement takes a point (cm), by its mesh as the scene file names it. The tank's squash is added inside Unreal."""
    from aquarium.tools.scene_glb import _species, scene_file
    return {r["mesh"]: r["wpo_cm"] for r in _species(scene_file(view)) if "mesh" in r and "wpo_cm" in r}


def profile(since: float, out: Path) -> str:
    """The engine's CSV profile written after `since`, copied beside the picture."""
    user = subprocess.run(["cmd.exe", "/c", "echo %LOCALAPPDATA%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
    local = Path(subprocess.run(["wslpath", user], capture_output=True, text=True).stdout.strip())
    found = [f for p in (ur.proj_dir() / "Saved" / "Profiling" / "CSV", local / "UnrealEngine" / "5.9" / "Saved" / "Profiling" / "CSV")
             for f in p.glob("*.csv") if f.stat().st_mtime > since]
    if not found:
        return "no profile was written"
    shutil.copyfile(max(found, key=lambda f: f.stat().st_mtime), out / "cost.csv")
    return str(out / "cost.csv")


PLAYING = """import unreal
_l = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if _l.is_in_play_in_editor():
    _l.editor_request_end_play()
    raise RuntimeError("still playing a render")
"""


def at_rest(tries: int = 10, wait: float = 2.0) -> bool:
    """No level may be opened while Unreal plays a render: it ends itself (24 Dec, 21:57). It stops only on frames of its own, so it is asked again and again."""
    for _ in range(tries):
        if us.session(PLAYING):
            return True
        time.sleep(wait)
    print("FAILED: Unreal still plays a render, or does not answer (a play that never started cannot be ended). No level is opened now; the session has to be "
          "started again before the next job, or it falls there", flush=True)
    return False


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--module", required=True, help="the scene's script: aq_<scene>")
    ap.add_argument("--view", help="its name in aquarium/scene and in the workspace; left out, from the script's: aq_home_reef is home-reef")
    ap.add_argument("--shaders", default="", help="more shaders than its scripts name, as patterns: 'kelp*.hlsl'")
    ap.add_argument("--steps", default="bring,materials,level,still", help="of " + ", ".join(STEPS))
    ap.add_argument("--call", action="append", default=[], metavar="STEP=TEXT", help="that step's call instead of its plain one")
    ap.add_argument("--rest", default="", metavar="TEXT", help="the call that puts the saved level back as the service opens it")
    ap.add_argument("--cost", action="store_true", help="fetch the engine's profile of a clip made with cost=True")
    ap.add_argument("--name", required=True, help="the picture's folder under <workspace>/renders/unreal/")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--timeout", type=int, default=900, help="seconds for the picture itself")
    a = ap.parse_args(argv)
    steps = a.steps.split(",")
    view = a.view or a.module.removeprefix("aq_").replace("_", "-")
    need = asked(view)
    calls = {s: f"{s}()" for s in STEPS} | {"still": "still({out}, {w}, {h})", "live": f"live({need!r})" if need else "live()"} | dict(c.split("=", 1) for c in a.call)
    if bad := [s for s in [*steps, *calls] if s not in STEPS]:
        raise SystemExit(f"not a step: {bad}; the steps are {', '.join(STEPS)}")
    w, h = (int(x) for x in a.size.split("x"))
    files = own_files(a.module, a.shaders)
    if not us.running():
        raise SystemExit("the build session is not running")
    with open(workspace() / "unreal" / "session.log", errors="replace") as f:
        if ADAPTER not in f.read(20000):
            raise SystemExit("this session was not started on the build card (--adapter 1): nothing done")
    copy(files, ur.proj_dir())
    if (AQ / "scene" / f"{view}.json").is_file():
        from aquarium.tools import scene_glb
        if new := scene_glb.refresh(view):
            print("handed over:", ", ".join(new), flush=True)
    mods = modules(a.module)
    # A shared module may never have been imported in this session, or be the old one: drop them all, then import them in order. Nothing outside the list is touched
    load = f"import importlib, sys\nfor m in {mods!r}: sys.modules.pop(m, None)\nimportlib.invalidate_caches()\nimport {', '.join(mods)}\n"

    def run(text: str) -> bool:
        return us.session(load + f"{a.module}.{text}")
    calm = True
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
            calm = at_rest()
            made = sorted(out.glob("*.png"))
            print(f"still {done} after {time.time() - t0:.0f}s:", *(made if len(made) < 3 else [len(made), "frames,", made[0]]))
            if a.cost:
                time.sleep(2)
                print("its cost:", profile(t0, out))
            if done != "ok" or not calm:
                raise SystemExit(1)
        if "live" in steps:
            print("live", flush=True)
            if not run(calls["live"]):
                raise SystemExit(1)
    finally:
        if calm:
            if a.rest and "level" in steps and "live" not in steps:
                run(a.rest)
            run("leave()")


if __name__ == "__main__":
    main()
