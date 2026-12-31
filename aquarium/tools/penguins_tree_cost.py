"""penguins_engine_cost run from another copy of the repo, with the exhibit's eye given here: for measuring a window whose service files are not in the repo
yet (28 Dec: the panel, its files in a builder's copy). The copy's own world and scene file are used; its exhibit record is left as it is, only the eye is
changed in the running process. A job of the queue:

    unreal_jobs add penguins --minutes 5 --who X "penguins_tree_cost --tree /path/to/copy --eye-back 1.5 --frames 2400 --project AquariumPanel --scene penguins --view n=north-screen,resolution=0.5,hdr=1 --settle 20 --secs 45 --name pc"

Without --tree: the repo, so the same tool measures before and after.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

RUN = """
import dataclasses, sys
from aquarium.service import config
eye = {eye!r}
if eye is not None:
    config.EXHIBITS[{scene!r}] = dataclasses.replace(config.EXHIBITS[{scene!r}], eye_back=eye)
print("tree", config.__file__, "eye_back", config.EXHIBITS[{scene!r}].eye_back, flush=True)
from aquarium.tools import penguins_engine_cost
sys.argv = ["penguins_engine_cost", *sys.argv[1:]]
penguins_engine_cost.main()
"""


def main() -> None:
    args, tree, eye = sys.argv[1:], Path(__file__).resolve().parents[2], None
    while args[:1] in (["--tree"], ["--eye-back"]):
        if args[0] == "--tree":
            tree = Path(args[1])
        else:
            eye = float(args[1])
        args = args[2:]
    scene = args[args.index("--scene") + 1] if "--scene" in args else "open-ocean"
    env = {**os.environ, "PYTHONPATH": str(tree)}
    sys.exit(subprocess.run([sys.executable, "-c", RUN.format(eye=eye, scene=scene), *args], cwd=tree, env=env).returncode)


if __name__ == "__main__":
    main()
