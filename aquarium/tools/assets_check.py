"""Check every built fish and coral against the mesh contract (docs/AQUARIUM.md) and add up what they cost.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.assets_check
"""
from __future__ import annotations

import io
import json
import struct
import sys

import numpy as np
from PIL import Image

from aquarium.tools.assets_fish_cast import CAST
from aquarium.tools.common import assets

KINDS = set("table staghorn bushy pocillopora massive finger brain plate encrusting fire goniopora mushroom leather softtree fan sponge "
            "featherstar clam anemone rubble".split())
SOFT = {"fan", "softtree", "leather", "goniopora", "anemone", "featherstar"}


def read(path):
    """(positions, faces, colours 0..1, texture sizes) of a GLB."""
    b = path.read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    doc, blob = json.loads(b[20:20 + n]), b[28 + n:]

    def get(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        t = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]]
        w = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(blob, t, a["count"] * w, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, w)

    p = doc["meshes"][0]["primitives"][0]
    c = get(p["attributes"]["COLOR_0"])
    c = c / {np.dtype("u1"): 255, np.dtype("<u2"): 65535}.get(c.dtype, 1)
    views = [doc["bufferViews"][i["bufferView"]] for i in doc["images"]]
    sizes = [Image.open(io.BytesIO(blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])).size for v in views]
    return get(p["attributes"]["POSITION"]), get(p["indices"]).reshape(-1, 3), c, sizes


def fish(name, v, f, c, sizes):
    red, fin, eye, x = c[:, 0], c[:, 1], c[:, 2], v[:, 0]
    ray = name == "eagle_ray"
    yield "snout at z -0.5", abs(v[:, 2].min() + 0.5) < 0.012
    yield "1 m long (a ray 1 m across)", abs(np.ptp(v[:, 0 if ray else 2]) - 1) < 0.02
    body = x[(red < 0.01) & (fin < 0.01)]
    yield "straight: its body lies about x 0", ray or abs(np.percentile(body, 2) + np.percentile(body, 98)) < 0.02
    yield "three maps, 2K or less", len(sizes) == 3 and max(map(max, sizes)) <= 2048
    yield "alpha 1", np.allclose(c[:, 3], 1)
    yield "both pectorals or wings red to the tip", all((red[x * s > 0] > 0.9).any() for s in (-1, 1)) and (v[red > 0.5, 2] < 0.35).all()
    yield "both eyes blue, on the head", all((eye[x * s > 0] > 0.9).any() for s in (-1, 1)) and (v[eye > 0.5, 2] < -0.15).all()
    yield "tail is membrane", ray or (fin[v[:, 2] > 0.44] > 0.5).mean() > 0.5


def coral(e, v, f, c, sizes):
    yield "a kind of the contract", e["kind"] in KINDS or e["kind"] == "star"
    yield "faces as indexed", len(f) == e["faces"]
    yield "foot at y 0 (soft skirts may hang below)", (-0.4 if e["soft"] else -0.05) * e["height_m"] - 1e-6 <= v[:, 1].min() <= 1e-3
    yield "height as indexed", abs(v[:, 1].max() - e["height_m"]) < 1e-3
    yield "sways only if soft", (c[:, 0].max() > 0.6) == e["soft"] == (e["kind"] in SOFT)
    yield "has open and shut-in places", e["kind"] == "rubble" or c[:, 2].max() > 0.9 > 0.75 > c[:, 2].min()
    yield "finite", np.isfinite(v).all() and f.max() < len(v)
    yield "licensed", bool(e["licence"])


def main() -> None:
    bad, total = 0, {}
    index = json.loads((assets() / "corals" / "index.json").read_text())
    jobs = [("fish", n, assets() / "fish" / n.removesuffix("_v1") / f"{n}.glb", None) for n in (*CAST, "eagle_ray")]
    jobs += [("corals", n, assets() / e["file"], e) for n, e in index.items()]
    for group, name, path, e in jobs:
        v, f, c, sizes = read(path)
        for what, ok in fish(name, v, f, c, sizes) if group == "fish" else coral(e, v, f, c, sizes):
            if not ok:
                bad += 1
                print(f"{name}: not {what}")
        n, faces, mb = total.get(group, (0, 0, 0.0))
        # BC7 and BC5 are a byte a texel, a third more with mips
        total[group] = n + 1, faces + len(f), mb + sum(w * h for w, h in sizes) * 4 / 3 / 1e6
    for group, (n, faces, mb) in total.items():
        print(f"{group}: {n} meshes, {faces:,} faces, {mb:.0f} MB of textures on the GPU if all three maps are loaded")
    lacking = KINDS - {e["kind"] for e in index.values()}
    if lacking:
        bad += 1
        print("no shapes of:", *sorted(lacking))
    print("all as the contract says" if not bad else f"{bad} faults")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
