"""The jellies in the private engine with a mesh that is still under work. A job of the queue, as private_engine is:

    unreal_jobs add jellies --minutes 4 --who "jellies look" "jellies_private --mesh SM_JellyMoonNext --project AquariumJelliesLook --scene jellies --view n=north-screen,w=3840,h=2160,resolution=0.77,hdr=1 --settle 30 --secs 20 --name jellies_cost"

A mesh under work has another name until it is published (jellies_export.py, JELLIES_MESH), so the build project never holds a half-made
SM_JellyMoon. The scene file, which is live, names SM_JellyMoon; here the plug-in is told the other name instead, and everything else is
private_engine's own: every argument but --mesh goes to it as it stands. The private project's set must hold that mesh
(jellies_still --steps materials --draft FOLDER --keep NAME copies the whole of the build project's folder, the mesh under work with it).
"""
from __future__ import annotations

import sys

from aquarium.tools import private_engine as pe


def main() -> None:
    argv = sys.argv[1:]
    if "--mesh" not in argv or argv.index("--mesh") + 1 >= len(argv):
        raise SystemExit("jellies_private --mesh NAME, then private_engine's own arguments")
    i = argv.index("--mesh")
    name = argv[i + 1]
    sys.argv = [sys.argv[0], *argv[:i], *argv[i + 2:]]
    real = pe.Run.animals

    def animals(self):
        rows = real(self)
        for r in rows:
            if str(r.get("mesh", "")).endswith("/SM_JellyMoon"):
                r["mesh"] = r["mesh"].rsplit("/", 1)[0] + "/" + name
        print("the animals' mesh:", sorted({r.get("mesh") for r in rows}), flush=True)
        return rows

    pe.Run.animals = animals
    pe.main()


if __name__ == "__main__":
    main()
