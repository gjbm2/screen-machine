"""The deep sea's shapes as files for Unreal: <workspace>/assets/deep-sea/SM_DeepSea_*.glb and T_DeepSea_*.png. Offline.

    aquarium/tools/builder_cpu.sh python -W ignore -m aquarium.tools.deep_sea_export [angler gear] [--size 4096]

SM_DeepSea_Angler: one metre long by the world's reckoning (deep_sea_angler.py of the world: FULL .60 m from jaw tip to the tail fan's tips, so the shape's metres / .60);
    its axes as the motion model's: x its right, y its back, z toward the tail.
    UV0   its place on the maps
    UV1   (u, s): in a fan, across it 0..1 (ray by ray) and along the rays 0..1; on the rod, round it and along it; elsewhere 0
    colour R  which part, 32 to a part: 0 body, 32 tail fan, 64 back fan, 96 belly fan, 128 right side fin, 160 left side fin, 192 rod, 224 lure (divide by 32 and round)
           G  how much it goes with the lower jaw, 0..1, which turns about the body's x axis through HINGE
           B  off a fan's middle sheet, along its normal: (B - .5) x .02 shape metres
           A  how clear the skin is, 0 the body .. 1 a fan's web: at the tail it goes over gradually, along the rays furthest, so that no line shows where the fan begins
SM_DeepSea_Rail, _Tray, _RimLeft, _RimRight: the sphere's gear and the panes' edges, in world metres in their places. Colour A 1 where clear (the push cores' tubes).
Maps: _C colour (sRGB), _N normal (green down the map, as Unreal wants it), _S: R open to the light (occlusion), G roughness, B clearness.
"""
from __future__ import annotations

import json
import sys

import numpy as np
from PIL import Image

from aquarium.tools import deep_sea_angler as A
from aquarium.tools import deep_sea_angler_skin as K
from aquarium.tools import deep_sea_gear as G
from aquarium.tools import scene_glb as S

FULL = .60
GEAR = {"rail": "Rail", "tray": "Tray", "rim_left": "RimLeft", "rim_right": "RimRight"}


def save(m, name, size):
    out = S.folder("deep-sea")
    byte = lambda a: np.rint(np.clip(a, 0, 1) * 255).astype(np.uint8)
    c = np.clip(m["colour"], 0, 1)
    c = np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)
    open_ = 1 - .92 * m["shut"]
    for word, a in (("C", c), ("N", m["normal"] * .5 + .5), ("S", np.stack([open_, m["rough"], m["clear"]], -1))):
        Image.fromarray(byte(a)).save(out / f"T_DeepSea_{name}_{word}.png")
    print(f"T_DeepSea_{name}_C, _N, _S: {size} x {size}")


def angler(size):
    f = A.angler()
    n = A.joined(f["N"])
    late = f["kind"] > 0
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    n[late & (np.abs(n).sum(1) < .5)] = (0, 1, 0)
    col = np.stack([f["part"] * 32 / 255, f["jaw"], .5 + f["off"] / .02, A.clear_at(f["part"], f["u"], f["s"], f["kind"])], -1)
    out = S.folder("deep-sea") / "SM_DeepSea_Angler.glb"
    fan = (f["part"] >= 1) & (f["part"] <= 7)
    uv1 = np.stack([f["u"], f["s"]], -1) * fan[:, None]
    S.glb(out, "SM_DeepSea_Angler", f["P"] / FULL, f["F"], n, [f["uv"] / A.SIZE, uv1], np.clip(col, 0, 1))
    print(json.dumps(S.check(out)))
    save(K.maps(size), "Angler", size)
    numbers = {"full_m": FULL, "hinge": A.HINGE.tolist(), "jaw_rad": list(A.JAW), "rod": {"at": A.ROD_AT.tolist(), "long": A.ROD_L, "rest_rad": A.ROD_REST, "bow": -.16}, "lure_r": A.LURE,
               "trunk": A.TRUNK.tolist(), "fans": {k: {q: v for q, v in d.items()} for k, d in (("tail", A.TAIL), ("dorsal", A.DORSAL), ("anal", A.ANAL), ("pect", A.PECT))},
               "reach": {k: A.reach(np.linspace(0, 1, (d["rays"] - 1) * A.PER + 1), d, seed).round(4).tolist() for k, d, seed in
                         (("tail", A.TAIL, 1), ("dorsal", A.DORSAL, 2), ("anal", A.ANAL, 3), ("pect", A.PECT, 4))},
               "strips": A.STRIPS, "map_points": A.SIZE}
    (S.folder("deep-sea") / "angler_numbers.json").write_text(json.dumps(numbers, indent=1))


def gear(size):
    for n, word in GEAR.items():
        g = G.piece(n)
        clear = np.rint(g["stuff"]) == G.CLEAR
        col = np.stack([g["stuff"] / 16, g["tag"], 0 * g["tag"], clear.astype(float)], -1)
        out = S.folder("deep-sea") / f"SM_DeepSea_{word}.glb"
        S.glb(out, f"SM_DeepSea_{word}", g["P"], g["F"], G.normals(g), [g["uv"] / G.SIZE], col)
        print(json.dumps(S.check(out)))
        if n != "rim_right":                                                                      # the two rims share one set of maps
            s = 512 if n.startswith("rim") else 2048
            save(G.maps(n, s), "Rim" if n.startswith("rim") else word, s)


def main():
    a = sys.argv[1:]
    size = int(a[a.index("--size") + 1]) if "--size" in a else 4096
    if "gear" in a or not {"gear", "angler"} & set(a):
        gear(size)
    if "angler" in a or not {"gear", "angler"} & set(a):
        angler(size)


if __name__ == "__main__":
    main()
