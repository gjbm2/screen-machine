"""Put the built reef live: copy the workspace's project into the live slot that is not running, then restart the service.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.publish [--no-restart]
    ... publish --back                                  # the slot before this one

The engine that feeds the screens runs from a slot (<workspace>/unreal/Live_a or Live_b; live.txt names it), not from the
project that the tools build in: a running engine holds its map and assets open, so nothing could be saved over them. A slot
also carries the scene files that the map was built with, so that the animals swim round the rock that is drawn.
"""
from __future__ import annotations

import argparse
import subprocess

from aquarium.service.config import EXHIBITS, SLOTS
from aquarium.tools.common import win, workspace
from aquarium.tools.unreal_run import proj_dir
import smconfig

PARTS = ("Binaries", "Config", "Content", "Plugins")
SCENE = tuple(dict.fromkeys(f for e in EXHIBITS.values() for f in e.files))


def mirror(src, dst, *extra: str) -> None:
    p = subprocess.run(["robocopy.exe", win(src), win(dst), *extra, "/R:2", "/W:1", "/MT:8", "/NJH", "/NDL", "/NFL", "/NP"],
                       capture_output=True, text=True, errors="replace")
    if p.returncode >= 8:                                 # robocopy: below 8 is some form of done
        raise SystemExit(f"copying {src.name} failed ({p.returncode}): {p.stdout[-600:]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--back", action="store_true")
    ap.add_argument("--no-restart", action="store_true")
    a = ap.parse_args()
    root = workspace() / "unreal"
    pointer = root / "live.txt"
    now = pointer.read_text().strip() if pointer.exists() else SLOTS[1]
    slot = root / next(s for s in SLOTS if s != now)
    if a.back:
        if not (slot / "Aquarium.uproject").exists():
            raise SystemExit("there is no earlier slot to go back to")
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


if __name__ == "__main__":
    main()
