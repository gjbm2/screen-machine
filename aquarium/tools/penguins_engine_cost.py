"""private_engine.py with the engine's own profile of its frames: what each pass of the live view costs on the card, which a still job (Movie Render Queue)
cannot say for a living world. Same arguments as private_engine, and one of its own first: --frames N (default 2400), the frames the profile takes from
the engine's start; make --settle + --secs long enough for them. The CSV lands in <project>/Saved/Profiling/CSV/; read it with
aquarium/handover/wip/terrarium/cost_read.py (27 Dec: the penguins on the P4000).

    unreal_jobs add penguins --minutes 5 --who X "penguins_engine_cost --frames 2400 --project AquariumPenguins --scene penguins --view n=north-screen,resolution=0.5,hdr=1 --settle 20 --secs 45 --name pc"
"""
from __future__ import annotations

import subprocess
import sys

from aquarium.tools import private_engine


def main() -> None:
    frames = 2400
    if sys.argv[1:2] == ["--frames"]:
        frames = int(sys.argv[2])
        del sys.argv[1:3]
    plain = subprocess.Popen

    def popen(argv, *a, **k):
        if isinstance(argv, list) and any(str(x).startswith("-SMRun=") for x in argv):
            argv = [*argv, f"-csvCaptureFrames={frames}"]
        return plain(argv, *a, **k)

    subprocess.Popen = popen
    private_engine.main()


if __name__ == "__main__":
    main()
