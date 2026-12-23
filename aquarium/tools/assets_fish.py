"""Build the cast's meshes: <workspace>/assets/fish/<species>/<species>.glb, variants <species>_v1.glb.

With no names it leaves alone the species a real scan has replaced (assets_sketchfab.py).

glTF frame: nose -Z, back +Y, the fish's right side +X; 1 m from snout (z = -0.5) to tail tip, rays 1 m across.
Vertex colour: R pectoral fin or ray wing, 0 root to 1 tip; G fin membrane; B eye; A 1. ORM: occlusion, roughness, guanine.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.assets_fish [anthias chromis ...] [--size 2048]
"""
from __future__ import annotations

import argparse
import json
from multiprocessing import Pool

from aquarium.tools.assets_fish_cast import CAST
from aquarium.tools.assets_fish_ray import eagle_ray
from aquarium.tools.assets_fish_shape import parts
from aquarium.tools.assets_gltf import write_glb
from aquarium.tools.assets_surface import bake, mesh, pack
from aquarium.tools.common import assets

SLENDER = {"fusilier", "wrasse", "cleaner_wrasse", "shark"}              # their atlases fit in half the height


def build(name: str, size: int = 2048) -> dict:
    if name == "eagle_ray":
        ps, w, h = eagle_ray(), size, size
    else:
        shape, colour, iris = CAST[name]()
        ps = parts(shape, colour, iris, seed=1 + sorted(CAST).index(name))
        w, h = size, size // 2 if name in SLENDER else size
    density = pack(ps, w, h)
    base, normal, orm = bake(ps, w, h)
    m = mesh(ps, w, h)
    path = assets() / "fish" / name.removesuffix("_v1") / f"{name}.glb"
    size_b = write_glb(path, name, m["verts"], m["faces"], m["normals"], m["uv"], m["colours"], base=base, normal=normal, orm=orm)
    info = {"file": str(path.relative_to(assets())), "faces": int(len(m["faces"])), "vertices": int(len(m["verts"])), "texture": [w, h],
            "texels_per_metre": round(density), "source": "modelled (aquarium/tools/assets_fish.py)", "licence": "own work"}
    print(f"  {name:15s} {info['faces']:6d} faces  {w}x{h}  {density:5.0f} texels/m  {size_b / 1e6:.1f} MB", flush=True)
    return name, info


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--size", type=int, default=2048)
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args()
    index = assets() / "fish" / "index.json"
    known = json.loads(index.read_text()) if index.exists() else {}
    scanned = {n for n, e in known.items() if e["licence"] != "own work"}           # replaced by a real scan (assets_sketchfab.py)
    names = a.names or [n for n in (*CAST, "eagle_ray") if n not in scanned]
    with Pool(a.jobs) as pool:
        done = dict(pool.starmap(build, [(n, a.size) for n in names], chunksize=1))
    index.write_text(json.dumps(dict(sorted({**known, **done}.items())), indent=1))


if __name__ == "__main__":
    main()
