"""Fetch every asset the scene takes from elsewhere, once, into the workspace. What, from whom and under which licence is
scene/SOURCES.json; re-running skips what is already there.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.fetch_assets [smithsonian] [polyhaven] [files]

Then: assets_scans (the corals; its own bpy venv), make_corals, assets_fish, make_environment. Fish scans that need an
account come through assets_sketchfab.
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

from aquarium.tools.common import AQ, assets

UA = {"User-Agent": "aquarium-assets/1"}
SOURCES = AQ / "scene" / "SOURCES.json"


def sources() -> dict:
    return json.loads(SOURCES.read_text())


def get(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(tmp, "wb") as f:
        while block := r.read(1 << 20):
            f.write(block)
    tmp.replace(dest)
    print(f"  {dest.relative_to(assets())}  {dest.stat().st_size / 1e6:.1f} MB", flush=True)


def listing(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def smithsonian() -> None:
    for k, s in sources()["smithsonian"].items():
        get(s["url"], assets() / "source" / "smithsonian" / f"{int(k):03d}.glb")


def polyhaven() -> None:
    for name, s in sources()["polyhaven_models"].items():
        d = assets() / "rocks" / name
        if (d / f"{name}.gltf").exists():
            continue
        g = listing(s["url"])["gltf"]["2k"]["gltf"]
        for rel, f in g["include"].items():
            if not (d / rel).resolve().is_relative_to(d.resolve()):
                raise ValueError(f"{name}: {rel} leaves its folder")
            get(f["url"], d / rel)
        get(g["url"], d / f"{name}.gltf")
    for name, s in sources()["polyhaven_textures"].items():
        want = {key: assets() / "sand" / f"{name}_{short}_2k.jpg" for key, short in (("Diffuse", "diff"), ("nor_gl", "nor_gl"), ("arm", "arm"), ("Displacement", "disp"))}
        if not all(p.exists() for p in want.values()):
            files = listing(s["url"])
            for key, path in want.items():
                get(files[key]["2k"]["jpg"]["url"], path)


def files() -> None:
    for rel, s in sources()["files"].items():
        get(s["url"], assets() / rel)


GROUPS = {"smithsonian": smithsonian, "polyhaven": polyhaven, "files": files}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("groups", nargs="*", metavar="|".join(GROUPS))
    for g in ap.parse_args().groups or GROUPS:
        print(g)
        GROUPS[g]()


if __name__ == "__main__":
    main()
