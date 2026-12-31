"""Put the built reef live: copy the workspace's project into the live slot that is not running, then restart the service.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.publish [--no-restart]
    ... publish --only Content/Aquarium/BigTank Content/Aquarium/BigTank.umap      # what is live now, and these from the project
    ... publish --back                                  # the slot before this one

The editor draws the new slot at first. Then its packaged program is made (slot_program.py: some minutes, on three processors, paused while anybody
watches), and the engine's next start takes that: it needs less of the processor. --editor leaves it out.

While several sessions build in the project, publish with --only: the rest of it is other people's unfinished work. It waits for the build
session's lock, so it copies between two jobs.

The engine that feeds the screens runs from a slot (<workspace>/unreal/Live_a or Live_b; live.txt names it), not from the
project that the tools build in: a running engine holds its map and assets open, so nothing could be saved over them. A slot
also carries the scene files that the map was built with, so that the animals swim round the rock that is drawn.
"""
from __future__ import annotations

import argparse
import fcntl
import shutil
import subprocess

from aquarium.service.config import EXHIBITS, SLOTS
from aquarium.tools import slot_program
from aquarium.tools.common import win, workspace
from aquarium.tools.unreal_jobs import LOCK
from aquarium.tools.unreal_run import proj_dir
import smconfig

PARTS = ("Binaries", "Config", "Content", "Plugins")
SCENE = tuple(dict.fromkeys(f for e in EXHIBITS.values() for f in e.files))


def mirror(src, dst, *extra: str) -> None:
    p = subprocess.run(["robocopy.exe", win(src), win(dst), *extra, "/R:2", "/W:1", "/MT:8", "/NJH", "/NDL", "/NFL", "/NP"],
                       capture_output=True, text=True, errors="replace")
    if p.returncode >= 8:                                 # robocopy: below 8 is some form of done
        raise SystemExit(f"copying {src.name} failed ({p.returncode}): {p.stdout[-600:]}")


def only(live, slot, paths: list[str]) -> None:
    """The slot = the live one, and these files and whole folders from the project."""
    project = proj_dir()
    for p in paths:
        if not (project / p).exists() or not (project / p).resolve().is_relative_to(project.resolve()) or p.split("/")[0] not in PARTS:
            raise SystemExit(f"not in the project: {p}")
    for part in (*PARTS, "scene"):
        mirror(live / part, slot / part, "/MIR", "/XD", "Intermediate")
    mirror(live, slot, "Aquarium.uproject")
    with open(LOCK, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for p in paths:
            if (project / p).is_dir():
                mirror(project / p, slot / p, "/MIR")
            else:
                (slot / p).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(project / p, slot / p)
            print("from the project:", p)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--back", action="store_true")
    ap.add_argument("--only", nargs="+", metavar="PATH", help="files and folders of the project; the rest stays as it is live")
    ap.add_argument("--no-restart", action="store_true")
    ap.add_argument("--editor", action="store_true", help="do not make the slot's own program: the editor goes on drawing it")
    a = ap.parse_args()
    root = workspace() / "unreal"
    pointer = root / "live.txt"
    now = pointer.read_text().strip() if pointer.exists() else SLOTS[1]
    slot = root / next(s for s in SLOTS if s != now)
    if not a.back and (slot / "Program").exists():
        shutil.rmtree(slot / "Program")                       # it was made from what the slot held before
    if a.back:
        if not (slot / "Aquarium.uproject").exists():
            raise SystemExit("there is no earlier slot to go back to")
    elif a.only:
        only(root / now, slot, [p.rstrip("/") for p in a.only])
    else:
        slot.mkdir(exist_ok=True)
        for part in PARTS:
            (slot / part).mkdir(exist_ok=True)
            mirror(proj_dir() / part, slot / part, "/MIR", "/XD", "Intermediate")
        mirror(proj_dir(), slot, "Aquarium.uproject")
        (slot / "scene").mkdir(exist_ok=True)
        built = proj_dir() / "scene"                          # left there by `unreal_server level`
        mirror(built if built.is_dir() else workspace() / "scene", slot / "scene", *SCENE)
    pointer.write_text(slot.name + "\n")
    print(f"live is now {slot.name}")
    if not a.no_restart:
        subprocess.run([str(smconfig.REPO_ROOT / "scripts" / "ctl"), "restart", "aquarium"], check=True)
    if not a.back and not a.editor:
        slot_program.make(slot)


if __name__ == "__main__":
    main()
