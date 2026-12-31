"""The goby, the shrimp and the burrow as the shaders pose them, on the processor: fish_move, pistol_move and burrow_move compiled as C++ from their
own text, and driven by the records of a STATE message. For the tests and tools/watchman_look.py."""
from __future__ import annotations

import ctypes
import hashlib
import json
import re
import struct
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SHADERS = HERE.parent / "unreal" / "Shaders"
WRAP = r"""
#define F4(s, i) float4(s[i], s[i + 1], s[i + 2], s[i + 3])
static float3 fish_(float3 LP, float3 VC, float Phase, float Amp, float3 K, float Pect, float Pamp, float4 Wave, float4 Fin, float& Turn) {
@FISH@
}
extern "C" void fish(int n, const float* v, const float* c, const float* s, float* p) {
	for (int i = 0; i < n; i++, v += 3, c += 4, p += 3) {
		float t; float3 q = fish_(float3(v[0], v[1], v[2]), float3(c[0], c[1], c[2]), s[0], s[1], float3(s[4], s[5], s[6]), s[2], s[3], F4(s, 8), F4(s, 12), t);
		p[0] = v[0] + q.x; p[1] = v[1] + q.y; p[2] = v[2] + q.z;
	}
}
extern "C" void pistol(int n, const float* v, const float* c, const float* s, float* p) {
	PISTOL a; a.phase = s[0]; a.amp = s[1]; a.beat = s[2]; a.push = s[3]; a.k = float3(s[4], s[5], s[6]); a.pitch = s[7]; a.seed = s[8];
	for (int i = 0; i < n; i++, v += 3, c += 4, p += 3) {
		float3 spin; float3 q = a.place(float3(v[0], v[1], v[2]), c[0], c[1], c[2], spin);
		p[0] = q.x; p[1] = q.y; p[2] = q.z;
	}
}
extern "C" void burrow(int n, const float* v, const float* c, const float* s, float* p) {
	BURROW a; a.heap = float4(saturate(s[0] * 2.0f) * 60.0f - 20.0f, s[4] * 20.0f, s[1] * 6.0f, s[3]); a.shut = s[2] * 2.0f; a.seed = s[8]; a.spoil = float3(s[5] * 50.0f, s[6] * 20.0f, (s[7] > 0 ? s[7] : 0) * 3.4f);
	for (int i = 0; i < n; i++, v += 3, c += 4, p += 3) { p[0] = v[0]; p[1] = v[1]; p[2] = v[2] + a.height(float2(v[0], v[1])) * c[0]; }
}
"""
KIND = {"watchman_goby": "fish", "pistol_shrimp": "pistol", "pistol_shrimp_v1": "burrow"}
_lib = None


def lib():
    global _lib
    if _lib is None:
        text = {n: (SHADERS / f"{n}.hlsl").read_text() for n in ("fish_move", "pistol_move", "burrow_move")}
        fish = text["fish_move"].replace("VC.r", "VC.x")
        src = f'#include "{HERE / "watchman_hlsl.h"}"\n' + text["pistol_move"] + text["burrow_move"] + WRAP.replace("@FISH@", fish)
        src = re.sub(r"\bout (float\d?) (\w+)", r"\1& \2", src)
        key = src + "".join((HERE / h).read_text() for h in ("watchman_hlsl.h", "anemone_hlsl.h"))
        so = Path(tempfile.gettempdir()) / f"watchman_{hashlib.sha1(key.encode()).hexdigest()[:12]}.so"
        if not so.exists():
            c = so.with_suffix(".cpp")
            c.write_text(src)
            subprocess.run(["g++", "-O2", "-shared", "-fPIC", "-w", "-o", str(so) + ".part", str(c)], check=True)
            Path(str(so) + ".part").replace(so)
        _lib = ctypes.CDLL(str(so))
    return _lib


def read_glb(path):
    """verts (Unreal's axes, cm of the mesh), faces, uv, colours 0..1, base and ORM pictures (0..1)."""
    b = Path(path).read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    js, blob = json.loads(b[20:20 + n]), b[28 + n:]

    def acc(i):
        a = js["accessors"][i]
        v = js["bufferViews"][a["bufferView"]]
        dt, c = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]], {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(blob, dt, a["count"] * c, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, c)
    p = js["meshes"][0]["primitives"][0]
    at = {k: acc(i) for k, i in p["attributes"].items()}
    pics = []
    for im in js.get("images", []):
        v = js["bufferViews"][im["bufferView"]]
        pics.append(np.asarray(Image.open(BytesIO(blob[v["byteOffset"]:v["byteOffset"] + v["byteLength"]])).convert("RGB"), np.float32) / 255)
    q = at["POSITION"]
    return dict(verts=np.stack([-q[:, 2], q[:, 0], q[:, 1]], -1).astype(np.float32) * 100, faces=acc(p["indices"]).reshape(-1, 3).astype(np.int32), uv=at["TEXCOORD_0"],
                colours=(at["COLOR_0"] / 255).astype(np.float32), base=pics[0] if pics else None, orm=pics[2] if len(pics) > 2 else None)


def pose(mesh: dict, kind: str, phase=0.0, amp=0.0, pect=0.0, pamp=0.0, k=(0, 0, 0), bend=0.0, seed=0.3, wave=(0.0, 0.0, 0.1, 1.0), fin=(0.8, 0.35, 0, 0)) -> np.ndarray:
    """The mesh's vertices in its own axes, cm."""
    s = np.array([phase, amp, pect, pamp, *k, bend, *((seed, 0, 0, 0) if kind != "fish" else wave), *fin], np.float32)
    v, c = np.ascontiguousarray(mesh["verts"], np.float32), np.ascontiguousarray(mesh["colours"], np.float32)
    out = np.empty_like(v)
    f = lambda x: x.ctypes.data_as(ctypes.POINTER(ctypes.c_float))      # noqa: E731
    getattr(lib(), kind)(len(v), f(v), f(c), f(s), f(out))
    return out
