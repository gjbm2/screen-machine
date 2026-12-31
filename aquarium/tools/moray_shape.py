"""The moray's numbers, and its movement on the processor: the shader's own text (unreal/Shaders/moray_move.hlsl) compiled as C++, so that
the preview, the search for holes and the tests see what Unreal draws. Lengths in hundredths of the mesh, which is ``FRONT_M`` long."""
from __future__ import annotations

import ctypes
import hashlib
import math
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from aquarium.service.world.moray import FRONT_M, HINGE, JAW, RANGE, REACH, SKULL

HERE = Path(__file__).resolve().parent
SHADER = HERE.parent / "unreal" / "Shaders" / "moray_move.hlsl"
# the material's numbers (aq_moray.py), for unreal_run.prepare
VECTORS = {"Hinge": HINGE, "Skull": SKULL, "Reach": (*REACH, 0, 0), "Range": RANGE, "Jaw": (*JAW, 0)}
WRAP = r"""
extern "C" void run(int n, const float* v, const float* s, float* p, float* spin, float* hole) {
	MORAY m;
	m.hinge = float4(s[0], s[1], s[2], s[3]); m.skull = float4(s[4], s[5], s[6], s[7]);
	m.tip = s[8]; m.lean = float2(s[9], s[15]); m.gape = s[10]; m.breath = s[11]; m.bend = float3(s[12], s[13], s[14]);
	for (int i = 0; i < n; i++, v += 4, p += 3, spin += 3) {
		float3 t; float h;
		float3 q = m.point_(float3(v[0], v[1], v[2]), v[3], t, h);
		p[0] = q.x; p[1] = q.y; p[2] = q.z; spin[0] = t.x; spin[1] = t.y; spin[2] = t.z; hole[i] = h;
	}
}
"""
_lib = None


def lib():
    global _lib
    if _lib is None:
        text = re.sub(r"\bout (float\d?) (\w+)", r"\1& \2", SHADER.read_text())
        src = (HERE / "anemone_hlsl.h").read_text() + "\n" + text + "\n" + WRAP
        so = Path(tempfile.gettempdir()) / f"moray_{hashlib.sha1(src.encode()).hexdigest()[:12]}.so"
        if not so.exists():
            c = so.with_suffix(".cpp")
            c.write_text(src)
            subprocess.run(["g++", "-O2", "-shared", "-fPIC", "-w", "-o", str(so) + ".part", str(c)], check=True)
            Path(str(so) + ".part").replace(so)
        _lib = ctypes.CDLL(str(so))
    return _lib


def pose(v: np.ndarray, jaw: np.ndarray, out: float, bend=(0, 0, 0), lean=(0, 0), gape=0.0, breath=0.0):
    """v (n, 3): the mesh in Unreal's own axes, 100 long. (where it goes, from the lip; its turn as axis x angle; how far before the lip)."""
    s = np.array([*HINGE, *SKULL, out, lean[0], gape, breath, *bend, lean[1]], np.float32)
    a = np.ascontiguousarray(np.c_[v, jaw], np.float32)
    p, t, h = np.empty((len(a), 3), np.float32), np.empty((len(a), 3), np.float32), np.empty(len(a), np.float32)
    f = lambda x: x.ctypes.data_as(ctypes.POINTER(ctypes.c_float))        # noqa: E731
    lib().run(len(a), f(a), f(s), f(p), f(t), f(h))
    return p, t, h


def turn(n: np.ndarray, spin: np.ndarray) -> np.ndarray:
    """Normals turned by axis x angle (n, 3)."""
    a = np.linalg.norm(spin, axis=1, keepdims=True)
    k = spin / np.maximum(a, 1e-9)
    return n * np.cos(a) + np.cross(k, n) * np.sin(a) + k * (k * n).sum(1, keepdims=True) * (1 - np.cos(a))


def from_record(rec, front_m: float = FRONT_M) -> dict:
    """One STATE record as moray_place.hlsl reads it: the arguments of ``pose``."""
    beat = math.sin(2 * math.pi * rec["pect"] / 65536)
    k = np.asarray(rec["k"], float) / 127 * RANGE[:3]
    return dict(out=REACH[0] + 2 * rec["phase"] / 65536 * REACH[1], bend=tuple(k), lean=(rec["bend"] / 127 * RANGE[3], (int(rec["amp"]) - 128) / 127.5 * RANGE[3]), breath=beat,
                gape=JAW[0] + JAW[1] * (0.5 + 0.5 * beat) + JAW[2] * rec["pamp"] / 255)
