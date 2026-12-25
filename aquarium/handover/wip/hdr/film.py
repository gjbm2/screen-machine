"""Puts the HDR film's jobs into the Unreal queue (aquarium/tools/unreal_jobs.py); nothing of the shared tools is changed: scene_still is given hdr_unreal.py's
text to run, from the workspace.

    PYTHONPATH=. ~/.venvs/sm-aquarium/bin/python aquarium/handover/wip/hdr/film.py trial        # the recording, the materials, the level, and a few frames of each way
    ... film.py film [--size 2560x1440] [--samples 4]                                          # the 840 frames
"""
import argparse
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from aquarium.tools.common import win, workspace

HERE = Path(__file__).parent
TO = workspace() / "assets" / "open-ocean-hdr" / "hdr_unreal.py"


def step(name, size="2560x1440", timeout=900, cost=False, **do):
    """One scene_still: do = {scene_still's step: what hdr_unreal.py is to do}."""
    a = ["scene_still", "--module", "aq_open_ocean", "--view", "open-ocean", "--steps", ",".join(do), "--name", name, "--size", size, "--timeout", str(timeout)]
    for k, v in do.items():
        out = ", 'OUT': {out}" if k == "still" else ""
        a += ["--call", f"{k}=S and exec(open(r'{win(TO)}', encoding='utf-8').read(), {{'__name__': 'hdr', 'DO': \"{v}\"{out}}})"]
    return shlex.join([*a, *(["--cost"] if cost else [])])


def add(minutes, *steps):
    shutil.copyfile(HERE / "hdr_unreal.py", TO)
    subprocess.run([sys.executable, "-m", "aquarium.tools.unreal_jobs", "add", "open-ocean", "--minutes", str(minutes), "--who", "HDR clip", *steps], check=True)


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("do", choices=("trial", "film"))
ap.add_argument("--size", default="2560x1440")
ap.add_argument("--samples", type=int, default=4)
ap.add_argument("--screen", default="north-screen")
ap.add_argument("--name", default="hdr_film")
a = ap.parse_args()
w, h = a.size.split("x")
if a.do == "trial":
    add(6, step("hdr_none", materials="prepare()", level=f"level('{a.screen}')"),
        step("hdr_tsr", a.size, cost=True, still=f"film(OUT, {w}, {h}, 420, 12, cvars={{'sg.AntiAliasingQuality': 2}}, cost=True)"),
        step("hdr_many", a.size, still=f"film(OUT, {w}, {h}, 420, 12, samples=4)"),
        step("hdr_curve", a.size, still=f"film(OUT, {w}, {h}, 420, 12, samples=4, curve=True)"))
else:
    add(12, step(a.name, a.size, timeout=1300, still=f"film(OUT, {w}, {h}, 0, 840, samples={a.samples})"))
