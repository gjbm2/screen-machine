"""The anemones' meshes and their movement on the processor. The movement is the shader's own text (aquarium/unreal/Shaders/anemone_move.hlsl)
compiled as C++, so that what the mesh, the preview and the tests see is what Unreal draws."""
from __future__ import annotations

import ctypes
import hashlib
import math
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SHADER = next(p for p in (HERE.parent / "unreal" / "Shaders" / "anemone_move.hlsl", HERE / "anemone_move.hlsl") if p.exists())
# Shape and Shut: column's height, disc's radius, tentacle's length, its radius (hundredths of the open crown's width). The rest: anemone_move.hlsl.
KINDS = {
    "magnifica": dict(shape=(26, 33, 24, 0.92), shut=(36, 6.0, 7.5, 0.85), kind=(17, 1.0, 10.0, 3), ball=(21, 21.5, 15, 1.0), rest=(-40, 5.5, 1.0, 0), knob=(0.42, 0.945, 0.045, 0.955),
                      tentacles=620, sides=5, mouth=0.17, along=(0, .14, .28, .42, .56, .70, .82, .90, .945, .98, 1)),
    "quadricolor": dict(shape=(14, 24, 32, 1.10), shut=(11, 11, 8.5, 1.25), kind=(6, 2.0, 3.0, 3), ball=(15, 8, 11, 0.6), rest=(8, 3.0, 0.9, 0), knob=(1.40, 0.895, 0.066, 0.955),
                        tentacles=210, sides=7, mouth=0.14, along=(0, .15, .30, .45, .58, .69, .78, .82, .855, .885, .915, .945, .965, .985, 1)),
}
# The colour forms (linear): column, disc and the tentacles' feet, tentacle, tip. After photographs of both in the wild.
FORMS = {
    "magnifica": [((.24, .018, .022), (.15, .11, .10), (.34, .26, .19), (.52, .52, .20)), ((.21, .10, .30), (.16, .12, .15), (.26, .19, .17), (.42, .50, .22)),
                  ((.060, .016, .030), (.15, .10, .08), (.36, .28, .16), (.60, .54, .28))],
    "quadricolor": [((.12, .05, .03), (.10, .055, .03), (.13, .085, .045), (.42, .36, .24)), ((.10, .06, .04), (.07, .06, .035), (.085, .095, .055), (.26, .36, .27))],
}
SKIN = {"magnifica": {"Nipple": (0, 0, 0, 0), "Light": (0.8, 0.02, 0, 0)}, "quadricolor": {"Nipple": (.34, .16, .20, 0.7), "Light": (0.7, 0.02, 0, 0)}}


def unreal_meshes(fish: Path):
    """(mesh, its file, its material's numbers) of each sort that make_anemones has made: for unreal_run.prepare."""
    for sort, k in KINDS.items():
        f = fish / f"anemone_{sort}" / f"anemone_{sort}.glb"
        if f.exists():
            forms = {f"{n}{i}": c for i in range(3) for n, c in zip(("Column", "Foot", "Shaft", "Tip"), FORMS[sort][i % len(FORMS[sort])])}
            yield f.stem, f, {**{n.capitalize(): k[n] for n in ("shape", "shut", "kind", "ball", "rest", "knob")}, **SKIN[sort], **forms}


WRAP = r"""
extern "C" void run(int n, const float* v, const float* s, float* p, float* nrm, float* tell) {
	ANEMONE a;
	a.shape = float4(s[0], s[1], s[2], s[3]); a.shut = float4(s[4], s[5], s[6], s[7]); a.kind = float4(s[8], s[9], s[10], s[11]);
	a.open = s[12]; a.clock = s[13]; a.seed = s[14]; a.dir = float2(s[15], s[16]); a.drift = float2(s[17], s[18]);
	a.amp = s[19]; a.angle = s[20]; a.touch = float3(s[21], s[22], s[23]); a.nest = float3(s[24], s[25], s[26]); a.up = float3(s[27], s[28], s[29]);
	a.ball = float4(s[30], s[31], s[32], s[33]); a.knob = float4(s[34], s[35], s[36], s[37]);
	a.rest = float4(s[38], s[39], s[40], s[41]);
	for (int i = 0; i < n; i++, v += 8, p += 3, nrm += 3, tell += 4) {
		float3 m; float4 t;
		float3 q = a.point_(v[0], v[1], v[2], v[3], float4(v[4], v[5], v[6], v[7]), m, t);
		p[0] = q.x; p[1] = q.y; p[2] = q.z; nrm[0] = m.x; nrm[1] = m.y; nrm[2] = m.z; tell[0] = t.x; tell[1] = t.y; tell[2] = t.z; tell[3] = t.w;
	}
}
"""
_lib = None


def lib():
    global _lib
    if _lib is None:
        text = re.sub(r"\bout (float\d?) (\w+)", r"\1& \2", SHADER.read_text())
        src = (HERE / "anemone_hlsl.h").read_text() + "\n" + text + "\n" + WRAP
        so = Path(tempfile.gettempdir()) / f"anemone_{hashlib.sha1(src.encode()).hexdigest()[:12]}.so"
        if not so.exists():
            c = so.with_suffix(".cpp")
            c.write_text(src)
            subprocess.run(["g++", "-O3", "-march=native", "-ffast-math", "-shared", "-fPIC", "-w", "-o", str(so) + ".part", str(c)], check=True)
            Path(str(so) + ".part").replace(so)
        _lib = ctypes.CDLL(str(so))
    return _lib


def names(kind: str, seed: int = 1):
    """What each vertex is (ring, turn, along, round, dice x4) and the faces."""
    k, rng = KINDS[kind], np.random.default_rng(seed)
    V, F, count = [], [], 0

    def grid(rows, cols, make, flip=False):
        nonlocal count
        i = np.arange(rows * cols).reshape(rows, cols) + count
        p, q, r, s = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
        F.append(np.concatenate([np.stack([p, q, r], -1), np.stack([p, r, s], -1)]))
        V.append(make)
        count += rows * cols

    around = 128
    ring = np.r_[0, 0.05, 0.08, 0.10, 0.125, np.linspace(0.15, 1, 18), np.linspace(1, 1.97, 9)[1:]]
    a = np.linspace(0, 2 * math.pi, around + 1)
    R, A = np.meshgrid(ring, a, indexing="ij")
    b = np.zeros((R.size, 8))
    b[:, 0], b[:, 1], b[:, 2] = R.ravel(), A.ravel(), -1
    grid(len(ring), around + 1, b)
    n, sides, u = k["tentacles"], k["sides"], np.array(k["along"], float)
    w = np.linspace(0, 2 * math.pi, sides + 1)
    for i in range(n):
        q = math.sqrt(k["mouth"] ** 2 + (1 - k["mouth"] ** 2) * (i + 0.5) / n)
        t = (i * 2.39996323 + rng.normal(0, 0.05)) % (2 * math.pi)
        q = float(np.clip(q + rng.normal(0, 0.012), 0.1, 0.995))
        U, W = np.meshgrid(u, w, indexing="ij")
        v = np.zeros((U.size, 8))
        v[:, 0], v[:, 1], v[:, 2], v[:, 3], v[:, 4:] = q, t, U.ravel(), W.ravel(), rng.random(4)
        grid(len(u), sides + 1, v)
    return np.concatenate(V).astype(np.float32), np.concatenate(F).astype(np.int32)


def pose(kind: str, v: np.ndarray, open_=1.0, clock=0.0, seed=0.3, direction=(1, 0), drift=(0, 0), amp=0.0, angle=0.0, touch=(0, 0, 0), nest=(0, 0, 0),
         up=(0, 0, 1)):
    k = KINDS[kind]
    s = np.array([*k["shape"], *k["shut"], *k["kind"], open_, clock, seed, *direction, *drift, amp, angle, *touch, *nest, *up, *k["ball"], *k["knob"], *k["rest"]], np.float32)
    v = np.ascontiguousarray(v, np.float32)
    p, n, t = np.empty((len(v), 3), np.float32), np.empty((len(v), 3), np.float32), np.empty((len(v), 4), np.float32)
    f = lambda x: x.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
    lib().run(len(v), f(v), f(s), f(p), f(n), f(t))
    return p, n, t
