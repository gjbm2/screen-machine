"""The moon jellies in the running Unreal build session: what goes in, their level, and one picture, a step at a time. Normally jobs of the queue
(aquarium/tools/unreal_jobs.py), which holds the session's lock; one step a job, so that others get in between:

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.jellies_still --steps points --seconds 40        # no Unreal: a moment of the scene's own world
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.jellies_still --steps points --moment FILE.npz   # or one kept from the page
    PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
    $PY add jellies --minutes 5 --who "jellies" "jellies_still --steps bring"                               # then materials, then level,still
    $PY add jellies --minutes 5 --who "jellies" "jellies_still --steps level,still --name jellies_flat --vector Gel=.17,.66,.75,0 --scalar Side=-1"
    $PY add jellies --minutes 5 --who "jellies" "jellies_still --steps still --as-live --size 2560x1440 --name jellies_as_live"
    $PY add jellies --minutes 5 --who "jellies" "jellies_still --steps live"                                # the level that the service opens

The steps: points (the still's animals, assets/jellies/still.exr and still.json, and every screen's camera; the levels need it once), bring, materials,
level (the still's, with those animals), still (its picture), live (the service's level, without animals, and whether the plug-in has all it needs).
Each prints "ok" or "FAILED" with its name, and the whole ends with an error if one failed.

It never starts or stops the session. Into the project go the jellies' script and shaders and the shared modules they stand on, nothing else, and the reef's
level is opened again at the end, whatever happens. The same picture without Unreal: jellies_shader_check picture --world 40.

--draft FOLDER: an experiment that must not stand in the shared tree. Files of that folder with the names of the scene's own (jellies_*.hlsl, aq_jellies.py)
go into the project in place of the tree's for this one command, and the tree's go back at its end. What was built from them (materials, the still's level)
stays in the project until it is built again without --draft: always end on that.
--keep NAME (with --steps materials): the scene's folder as it was just built goes to the private project as its set NAME
(<workspace>/unreal/AquariumJelliesLook/sets/NAME, for private_engine), and the same materials are built once more from the tree, in the same job.
So an experiment (a draft, or --no-depth) never stays in the build project, which the keeper may publish from at any moment.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import struct
import time
from pathlib import Path

import numpy as np

from aquarium.tools.common import assets, renders, win, workspace

OUT = assets() / "jellies"
WIDE = 2048                                 # the plug-in's points are always as wide as this (SMPointsTexture.h); an animal uses the first 1,232
STEPS = ("points", "bring", "materials", "level", "still", "live")
EYE = dict(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)       # the scene's own, as its exhibit has it


def exr(path, a: np.ndarray) -> None:
    """An OpenEXR file of 32-bit floats, one scan line a block, not compressed: a [high, wide, RGBA]."""
    high, wide = a.shape[:2]
    text = lambda s: s.encode() + b"\0"                                                                     # noqa: E731
    item = lambda name, kind, data: text(name) + text(kind) + struct.pack("<i", len(data)) + data          # noqa: E731
    box = struct.pack("<4i", 0, 0, wide - 1, high - 1)
    head = struct.pack("<II", 20000630, 2) + b"".join((
        item("channels", "chlist", b"".join(text(c) + struct.pack("<iB3xii", 2, 0, 1, 1) for c in "ABGR") + b"\0"), item("compression", "compression", b"\0"),
        item("dataWindow", "box2i", box), item("displayWindow", "box2i", box), item("lineOrder", "lineOrder", b"\0"), item("pixelAspectRatio", "float", struct.pack("<f", 1)),
        item("screenWindowCenter", "v2f", struct.pack("<2f", 0, 0)), item("screenWindowWidth", "float", struct.pack("<f", 1)))) + b"\0"
    line = wide * 16
    at = len(head) + 8 * high + (8 + line) * np.arange(high)
    lines = np.ascontiguousarray(a[:, :, ::-1].transpose(0, 2, 1), "<f4")                                   # each line: all A, all B, all G, all R
    path.write_bytes(head + at.astype("<u8").tobytes() + b"".join(struct.pack("<ii", y, line) + lines[y].tobytes() for y in range(high)))


def points(a) -> bool:
    """One real moment, as the plug-in would have it: every animal's row, the specks', and the same again as the frame before, for nothing moves in a still."""
    from aquarium.service import panes as pn
    from aquarium.tools import jellies_shader_check as sc
    from aquarium.tools.unreal_run import camera
    windows = pn.panes(**EYE)
    if a.moment:
        got, homes, _, _ = sc.from_moment(a.moment, sc.UE(windows[a.screen]["mid"]))
    else:
        got, homes, _, _ = sc.from_world(a.seconds, windows, a.seed)
    wide = np.zeros((got.shape[0], WIDE, 4), np.float32)
    wide[:, :got.shape[1]] = got
    there = [i for i in range(len(homes)) if got[i, 0, 3] > 0]                  # the world sends every row it has; one without a radius is nobody
    many, specks, reach = len(there), int((got[64:66, :, 3] > 0).sum()), float(np.abs(got[there, :, :3]).max()) if there else 0.0
    OUT.mkdir(parents=True, exist_ok=True)
    exr(OUT / "still.exr", wide)
    (OUT / "still.json").write_text(json.dumps({
        "wide": WIDE, "from": f"the page's {a.moment.rsplit('/', 1)[-1]}" if a.moment else f"the world after {a.seconds:g} s",
        "animals": [[*np.round(homes[i], 3).tolist(), i] for i in there],
        "cameras": {s: camera(v) for s, v in zip(windows, pn.as_views(windows))}}, indent=1))
    print(f"   {many} animals, the furthest point {reach:.0f} cm from its animal's centre; {specks} specks; cameras for {', '.join(windows)}")
    return many > 0 and specks > 0 and bool(np.isfinite(wide).all())


def drafted(folder: str, files: list, project) -> None:
    """The draft's files over the tree's, in the project only."""
    from aquarium.tools.common import AQ
    d = Path(folder)
    if not d.is_dir():
        raise SystemExit(f"FAILED: --draft {folder}: no such folder")
    took = []
    for f in files:
        if (d / f.name).is_file():
            shutil.copyfile(d / f.name, project / f.relative_to(AQ / "unreal"))
            took.append(f.name)
    if not took:
        raise SystemExit(f"FAILED: --draft {folder}: none of the scene's files is in it ({', '.join(f.name for f in files)})")
    print(f"from the draft {d.name}: {', '.join(took)}", flush=True)


def said(step: str, good: bool) -> None:
    print(f"{step}: {'ok' if good else 'FAILED'}", flush=True)
    if not good:
        raise SystemExit(1)


def pairs(given: list[str], many: int) -> dict:
    """NAME=number, or NAME=a,b,c,d."""
    out = {}
    for g in given:
        k, _, v = g.partition("=")
        n = [float(x) for x in v.split(",")] if v else []
        if len(n) != many:
            raise SystemExit(f"{g!r}: a name, = and {many} number{'s' if many > 1 else ''}")
        out[k] = n[0] if many == 1 else tuple(n)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", required=True, help="of " + ", ".join(STEPS))
    ap.add_argument("--seconds", type=float, default=40, help="points: how long the world has run")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--moment", default="", metavar="FILE.npz", help="points: a moment kept from the page, in front of --screen, instead of the world's")
    ap.add_argument("--only", default="", help="materials: which of moon,specks,water,grade")
    ap.add_argument("--no-depth", action="store_true", help="materials: the animals without the second pass that puts them in the scene's depth (1.4 ms cheaper on the P4000). The grade's lens reads that depth since stage 3 of the realism pass: without it nothing is soft with distance")
    ap.add_argument("--velocity", action="store_true", help="(does nothing: the second pass is the default again since stage 3. Kept so that older command lines run)")
    ap.add_argument("--screen", default="south-screen")
    ap.add_argument("--scalar", action="append", default=[], metavar="NAME=N", help="level: another number for the still's jelly, such as Side=-1")
    ap.add_argument("--vector", action="append", default=[], metavar="NAME=A,B,C,D", help="level: another value of a vector of its look (jellies.json)")
    ap.add_argument("--name", default="jellies_first", help="still: the picture's folder under <workspace>/renders/unreal/")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--percent", type=float, default=100, help="still: how much of the picture's width is really drawn")
    ap.add_argument("--as-live", action="store_true", help="still: with the service's own settings, at half the width and height")
    ap.add_argument("--cvar", action="append", default=[], metavar="NAME=N")
    ap.add_argument("--timeout", type=int, default=600, help="seconds for the picture itself")
    ap.add_argument("--draft", default="", metavar="FOLDER", help="files of this folder in place of the tree's own, in the project and for this command only")
    ap.add_argument("--keep", default="", metavar="NAME", help="materials: what was built, kept as the private project's set NAME, and then the tree's own built again in its place")
    a = ap.parse_args(argv)
    steps, (w, h) = a.steps.split(","), (int(x) for x in a.size.split("x"))
    if bad := [s for s in steps if s not in STEPS]:
        raise SystemExit(f"not a step: {', '.join(bad)}; the steps are {', '.join(STEPS)}")
    scalars, vectors, cvars = pairs(a.scalar, 1), pairs(a.vector, 4), pairs(a.cvar, 1)
    if "points" in steps:
        said("points", points(a))
    if not set(steps) - {"points"}:
        return
    from aquarium.tools import scene_still as ss
    from aquarium.tools import unreal_run as ur
    from aquarium.tools import unreal_server as us
    files, mods, need = ss.own_files("aq_jellies", ""), ss.modules("aq_jellies"), ss.asked("jellies")
    if not us.running():
        raise SystemExit("FAILED: the build session is not running")
    with open(workspace() / "unreal" / "session.log", errors="replace") as f:
        if ss.ADAPTER not in f.read(20000):
            raise SystemExit("FAILED: this session was not started on the build card (--adapter 1): nothing done")
    ss.copy(files, ur.proj_dir())
    if a.draft:
        drafted(a.draft, files, ur.proj_dir())
    # a shared module may be an old one, or never have been loaded in this session: all of them again, in the order they need
    load = f"import importlib, sys\nfor m in {mods!r}: sys.modules.pop(m, None)\nimportlib.invalidate_caches()\nimport {', '.join(mods)}\n"
    run = lambda text: us.session(load + "aq_jellies." + text)                                              # noqa: E731
    only = [x for x in a.only.split(",") if x]
    calls = {"bring": "bring()", "materials": f"materials({only!r}, {not a.no_depth})", "level": f"level({a.screen!r}, True, {scalars!r}, {vectors!r})"}
    if a.keep and (steps != ["materials"] or not re.fullmatch(r"\w+", a.keep)):
        raise SystemExit("FAILED: --keep NAME goes with --steps materials alone, and NAME is letters, digits and _")
    try:
        for s, text in calls.items():
            if s in steps:
                said(s, run(text))
        if a.keep:
            kept = workspace() / "unreal" / "AquariumJelliesLook" / "sets" / a.keep
            kept.mkdir(parents=True, exist_ok=True)
            for f in (ur.proj_dir() / "Content" / "Aquarium" / "Jellies").iterdir():
                if f.is_file():
                    shutil.copy2(f, kept / f.name)
            print(f"kept as the private project's set {a.keep}", flush=True)
        if "still" in steps:
            out = renders() / "unreal" / a.name
            out.mkdir(parents=True, exist_ok=True)
            for f in [*out.glob("*.png"), out / "done.txt"]:
                f.unlink(missing_ok=True)
            percent = 50.0 if a.as_live else a.percent
            with ur.gpu_lock():
                t0 = time.time()
                if not run(f"still(r'{win(out)}', {w}, {h}, percent={percent}, clean={not a.as_live}, cvars={cvars!r})"):
                    said("still", False)
                while not (out / "done.txt").exists() and time.time() - t0 < a.timeout:
                    time.sleep(.5)
            how, made = (out / "done.txt").read_text() if (out / "done.txt").exists() else "timed out", sorted(out.glob("*.png"))
            print(f"   {how} after {time.time() - t0:.0f} s:", *made)
            said("still", how == "ok" and bool(made))
        if "live" in steps:
            said("live", run(f"live({need!r}, {a.screen!r})"))
    finally:
        if a.draft:
            ss.copy(files, ur.proj_dir())                                                                   # the tree's own again
        try:
            if a.keep:
                said("materials, the tree's own again", run(f"materials({only!r}, True)"))
        finally:
            run("leave()")


if __name__ == "__main__":
    main()
