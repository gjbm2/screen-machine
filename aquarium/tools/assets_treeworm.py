"""The Christmas tree worm's mesh, and its shape and colours on the processor: the shader's own text (unreal/Shaders/worm_move.hlsl) compiled as C++.

A vertex says what it is, not only where: UV0 (t, u), UV1 (part, spare), colour its dice. It stands where the shader puts it when the worm is
out. The mesh is 1 m high; an instance's scale is its crown's height in metres. No textures: at 25 pixels a colour at each corner says it all.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.assets_treeworm --out <folder> [--looks]     # --looks: posed ones to look at, with textures
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import math
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SHADER = HERE.parent / "unreal" / "Shaders" / "worm_move.hlsl"
FORMS = "yellow", "cobalt", "barred", "orange", "cream", "wine", "gold", "grey"      # worm_move's colour forms, in its order
FEATHERS = 136                                                                          # to a crown
CROWN, STEM, TUBE, LID = range(4)
WRAP = r"""
extern "C" void run(int n, const float* v, const float* s, float* p, float* nrm, float* tell) {
	WORM a; a.hid = s[0]; a.seed = s[1]; a.form = s[2]; a.dir = float2(s[3], s[4]); a.amp = s[5]; a.angle = s[6];
	for (int i = 0; i < n; i++, v += 7, p += 3, nrm += 3, tell += 4) {
		float3 m, q = a.point_(v[2], v[0], v[1], float3(v[4], v[5], v[6]), m);
		float4 t = a.skin(v[2], v[0], v[1], float3(v[4], v[5], v[6]));
		p[0] = q.x; p[1] = q.y; p[2] = q.z; nrm[0] = m.x; nrm[1] = m.y; nrm[2] = m.z; tell[0] = t.x; tell[1] = t.y; tell[2] = t.z; tell[3] = t.w;
	}
}
"""
_lib = None


def lib():
    global _lib
    if _lib is None:
        text = re.sub(r"\b(?:in)?out (float\d?) (\w+)", r"\1& \2", SHADER.read_text())
        src = (HERE / "anemone_hlsl.h").read_text() + "\n" + text + "\n" + WRAP
        so = Path(tempfile.gettempdir()) / f"treeworm_{hashlib.sha1(src.encode()).hexdigest()[:12]}.so"
        if not so.exists():
            c = so.with_suffix(".cpp")
            c.write_text(src)
            subprocess.run(["g++", "-O2", "-shared", "-fPIC", "-w", "-o", str(so) + ".part", str(c)], check=True)
            Path(str(so) + ".part").replace(so)
        _lib = ctypes.CDLL(str(so))
    return _lib


def names(seed: int = 4) -> tuple[np.ndarray, np.ndarray]:
    """What each vertex is (t, u, part, 0, dice x3) and the faces."""
    rng = np.random.default_rng(seed)
    V, F = [], []

    def put(rows, faces):
        F.extend([[len(V) + i for i in f] for f in faces])
        V.extend(rows)

    for side in (0.0, 1.0):
        # a crown: along the spiral a sheet from the stem to where the feathers part, then a point for each
        at = np.linspace(0, 1, FEATHERS + 1) ** 0.82                                     # as close together at the narrow top as lower down
        for k in range(FEATHERS):
            a, b = at[k], at[k + 1]
            d = [side, *rng.random(2)]
            put([[a, 0.0, CROWN, 0, *d], [b, 0.0, CROWN, 0, *d], [b, 0.70, CROWN, 0, *d], [a, 0.70, CROWN, 0, *d], [(a + b) / 2, 1.0, CROWN, 0, *d]],
                [(0, 1, 2), (0, 2, 3), (3, 2, 4)])
        put([[0, j / 3, STEM, 0, side, 0, 0] for j in range(3)] + [[1, 0, STEM, 0, side, 0, 0]], [(0, 1, 3), (1, 2, 3), (2, 0, 3)])
    n = 12
    rows = [[t, j / n, TUBE, 0, 0, 0, 0] for t in (0.1, 0.35, 0.65) for j in range(n)] + [[0.9, j / n, TUBE, 0, 0, 0, 0] for j in range(1)]
    put(rows, [f for r in range(2) for j in range(n) for f in ((r * n + j, r * n + (j + 1) % n, (r + 1) * n + (j + 1) % n), (r * n + j, (r + 1) * n + (j + 1) % n, (r + 1) * n + j))]
        + [(2 * n + j, 2 * n + (j + 1) % n, 3 * n) for j in range(n)])
    put([[0.1, u, LID, 0, 0, w, 0] for w in (0.0, 1.0) for u in (0.0, 1.0)], [(0, 1, 3), (0, 3, 2)])
    m = 9
    put([[0.4, 0, LID, 0, 0, 0, 0]] + [[0.6, j / m, LID, 0, 0, 0, 0] for j in range(m)], [(0, 1 + j, 1 + (j + 1) % m) for j in range(m)])
    for j in (0.20, 0.30):                                                                  # its two horns
        put([[0.6, j - 0.03, LID, 0, 0, 0, 0], [0.6, j + 0.03, LID, 0, 0, 0, 0], [0.95, j, LID, 0, 0, 1, 0]], [(0, 1, 2)])
    v, f = np.array(V, np.float32), np.array(F, np.int32)
    p, n = (gltf(a) for a in pose(v)[:2])                                                   # every face looks the way its normals do, in the file's frame
    inward = (np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]) * n[f].sum(1)).sum(1) < 0
    f[inward] = f[inward][:, [0, 2, 1]]
    return v, f


def pose(v: np.ndarray, hid=0.0, seed=0.3, form=0, direction=(1.0, 0.0), amp=0.0, angle=0.0):
    """(points, normals, colour and light) in the worm's own units: a hundredth of its height."""
    s = np.array([hid, seed, form, *direction, amp, angle], np.float32)
    v = np.ascontiguousarray(v, np.float32)
    p, n, t = np.empty((len(v), 3), np.float32), np.empty((len(v), 3), np.float32), np.empty((len(v), 4), np.float32)
    f = lambda x: x.ctypes.data_as(ctypes.POINTER(ctypes.c_float))      # noqa: E731
    lib().run(len(v), f(v), f(s), f(p), f(n), f(t))
    return p, n, t


def gltf(a: np.ndarray) -> np.ndarray:
    return np.stack([a[:, 1], a[:, 2], -a[:, 0]], -1)                   # Unreal X Y Z -> glTF (docs/AQUARIUM.md section 2)


def make(out: Path) -> Path:
    from aquarium.tools.make_anemones import glb
    v, f = names()
    v[:, 4:] = np.rint(v[:, 4:] * 255) / 255                            # as the colour will carry them
    p, n, _ = pose(v)
    path = out / "tree_worm" / "tree_worm.glb"
    glb(path, "tree_worm", gltf(p) * 0.01, gltf(n), f, v[:, :2], v[:, 2:4], np.c_[v[:, 4:], np.ones(len(v))])
    print(f"  tree_worm {len(f)} faces  {len(v)} vertices  {path.stat().st_size / 1e3:.0f} kB  {path}")
    return path


def looks(out: Path) -> list[Path]:
    """The eight forms out, and one going in, as ordinary models with a texture each (a texel for every corner), for assets_preview.py."""
    from PIL import Image

    from aquarium.tools.assets_gltf import image, linear_to_srgb, write_glb
    v, f = names()
    made = []
    for name, form, hid, seed in [(n, k, 0.0, 0.137 * k + 0.05) for k, n in enumerate(FORMS)] + [(f"in{h:02.0f}", 1, h / 100, 0.187) for h in (0, 15, 35, 55, 70, 85, 100)]:
        p, n, t = pose(v, hid, seed, form)
        p, n, t = p[f].reshape(-1, 3), n[f].reshape(-1, 3), t[f].mean(1)                    # a face its own colour: nothing runs between texels
        shown = p[:, 2] > (-6 if hid == 0 else -14)                                         # what the coral hides
        keep = shown.reshape(-1, 3).any(1)
        side = math.ceil(math.sqrt(len(t)))
        tex = np.ones((side, side, 3))
        tex[np.arange(len(t)) // side, np.arange(len(t)) % side] = linear_to_srgb(t[:, :3] * t[:, 3:])
        uv = np.repeat(np.stack([(np.arange(len(t)) % side + 0.5) / side, (np.arange(len(t)) // side + 0.5) / side], -1), 3, 0)
        big = image(tex).resize((side * 8, side * 8), Image.NEAREST)
        path = out / "looks" / f"{name}.glb"
        path.parent.mkdir(parents=True, exist_ok=True)
        p[:, 2] = np.maximum(p[:, 2], -14)
        i = np.arange(len(p)).reshape(-1, 3)[keep]
        write_glb(path, name, gltf(p) * 0.01, i, gltf(n), uv, np.ones((len(p), 4)), base=big, normal=Image.new("RGB", (4, 4), (128, 128, 255)),
                  orm=Image.new("RGB", (4, 4), (255, 140, 0)), double_sided=True, quality=100)
        made.append(path)
    return made


def unreal_mesh(fish: Path):
    """(mesh, its file, its material's numbers) when it has been made: for unreal_run.prepare."""
    f = fish / "tree_worm" / "tree_worm.glb"
    if f.exists():
        yield f.stem, f, {"Light": (0.75, 0.02, 0, 0)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--looks", action="store_true")
    a = ap.parse_args()
    make(a.out)
    if a.looks:
        print(*looks(a.out), sep="\n")
