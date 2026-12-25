"""One artwork as plain SDR and placed in PQ with its white at 203 nits (nothing brightened): raw frames for encode.py.

    aquarium/tools/builder_cpu.sh python .../art.py <picture> <out prefix> [--white 203] [--frames 60]
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

import grade as g

ap = argparse.ArgumentParser()
ap.add_argument("picture")
ap.add_argument("prefix")
ap.add_argument("--white", type=float, default=203.0)
ap.add_argument("--frames", type=int, default=60)
a = ap.parse_args()
s = np.asarray(Image.open(a.picture).convert("RGB"), np.float32) / 255
s = np.ascontiguousarray(s[:s.shape[0] & ~1, :s.shape[1] & ~1])
light = np.clip(g.unsrgb(s) @ g.R709_2020.T, 0, 1)
d = g.pq(light * a.white).astype(np.float32)
n = (light.max(2) * a.white).astype(np.float32)
h, w = s.shape[:2]
Y, C = np.empty((h, w), np.uint16), np.empty((2, h // 2, w // 2), np.uint16)
with open(f"{a.prefix}.sdr.yuv", "wb") as f, open(f"{a.prefix}.hdr.yuv", "wb") as f2:
    g.yuv(s, Y, C, .2126, .0722, 8, 0)                                 # the same picture every time, noise too: nothing in it moves
    one = Y.astype(np.uint8).tobytes() + C.astype(np.uint8).tobytes()
    g.yuv(d, Y, C, .2627, .0593, 10, 0)
    two = Y.tobytes() + C.tobytes()
    for _ in range(a.frames):
        f.write(one)
        f2.write(two)
out = {"size": f"{w}x{h}", **g.numbers(s, d, n, a.white)}
Path(f"{a.prefix}.json").write_text(json.dumps([out]))
print(out)
