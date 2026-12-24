"""Do the sharks swim in Unreal as they do in the films? Runs aquarium/unreal/Shaders/bigtank_shark_move.hlsl itself, compiled here as C++ in
single precision (as bigtank_move_check.py does the manta's), beside bigtank_shark.swim(); says how far any point moves (the material's movement
limit); and gives both shark shaders to Microsoft's HLSL compiler with stand-ins for what the engine supplies. No Unreal, no graphics card.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_shark_check [move] [compile]
    BIGTANK_SHADERS=<folder>          # check drafts there instead of aquarium/unreal/Shaders
"""
from __future__ import annotations

import ctypes
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from aquarium.tools import bigtank_export as E
from aquarium.tools import bigtank_export_shark as X
from aquarium.tools import bigtank_move_check as C
from aquarium.tools import bigtank_shark as S

INS = "float3 LP, float3 Nl, float2 Kind, float3 Ex, float3 Ey, float3 Ez, float Phase, float Amp, float Bend, float Wave"
NODES = {
    "bigtank_shark_move": (("bigtank_shark_move",), INS, "float3 V0, float3 V1, float3 V2"),
    "bigtank_shark_skin": (("bigtank", "bigtank_shark_skin"),
                           f"{C.PLACE}, float2 UV, float2 Kind, float4 VC, {C.TEX('ColourTex', 'NormalTex', 'SurfTex', 'GrainTex')}, float3 V0, float3 V1, float3 V2, float4 Skin",
                           "float3 Nrm, float Rough, float Spec, float Ao"),
}


def filled(name: str) -> str:
    """A shader with its numbers in, as aq_bigtank.code() makes it once the sharks' numbers are added to the manta's."""
    s = (C.SHADERS / f"{name}.hlsl").read_text()
    s = s.replace("@BT_WAVES@", "\n".join("\t\tWAVE(%.6g, %.6g, %.6g, %.6g, %.6g)" % tuple(w) for w in E.waves()))
    for k, v in {**E.numbers(), **X.numbers()}.items():
        s = s.replace(f"@{k}@", ", ".join("%.8g" % x for x in v) if isinstance(v, (list, tuple)) else "%.8g" % v)
    if "@" in s:
        raise SystemExit(f"{name}: unfilled token {s[s.index('@'):][:30]}")
    return s


def library(folder: Path):
    code = C.SHIM + "#define atan atanf\n" + f"""
static float3 vertex({INS}, float3 &V0, float3 &V1, float3 &V2) {{
""" + filled("bigtank_shark_move") + """
}
extern "C" void run(int n, const float *lp, const float *nl, const float *kind, const float *ax, const float *k, float *out) {
    float3 X(ax[0], ax[1], ax[2]), Y(ax[3], ax[4], ax[5]), Z(ax[6], ax[7], ax[8]);
    for (int i = 0; i < n; i++) {
        float3 a, b, c, o = vertex(float3(lp[3*i], lp[3*i+1], lp[3*i+2]), float3(nl[3*i], nl[3*i+1], nl[3*i+2]), float2(kind[2*i], kind[2*i+1]),
                                   X, Y, Z, k[0], k[1], k[2], k[3], a, b, c);
        float v[12] = {o.x, o.y, o.z, a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z};
        for (int j = 0; j < 12; j++) out[12 * i + j] = v[j];
    }
}
"""
    src, so = folder / "shark.cpp", folder / "shark.so"
    src.write_text(code)
    subprocess.run(["g++", "-O1", "-fsingle-precision-constant", "-shared", "-fPIC", "-w", str(src), "-o", str(so)], check=True)
    return ctypes.CDLL(str(so)).run


def move() -> bool:
    """Largest and typical distance between the shader and swim(), in mm at each kind's own length, over phases, strengths and bends; the same
    against swim() with its line drawn sixteen times finer (what is left is the shader's own error); the normals' angle; and how far a point moves."""
    from aquarium.tools.bigtank_shark_behave import Shark
    probe = Shark((0, 0, -5), 0.0)
    probe.bend = X.BEND
    if abs(probe.record()["bend"] - 1.0) > 1e-9:
        raise SystemExit(f"the record's bend is no longer 1 at {X.BEND} rad: bigtank_export_shark.BEND is out of step with Shark.record")
    rng = np.random.default_rng(1)
    turn, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    if np.linalg.det(turn) < 0:
        turn[:, 0] *= -1
    ue = lambda q: np.stack([-q[..., 2], q[..., 0], q[..., 1]], -1)          # body frame -> the mesh's own frame in Unreal
    f32 = lambda q: np.ascontiguousarray(q, np.float32)
    ptr = lambda q: q.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
    ok = True
    with tempfile.TemporaryDirectory() as d:
        run = library(Path(d))
        for kind, k in S.KINDS.items():
            sh = S.shape(kind, 120, 10)
            P, flank = sh["points"], (sh["skin"] == 0).astype(float)
            rest = rng.normal(size=P.shape)
            rest /= np.linalg.norm(rest, axis=1, keepdims=True)              # any normal will do: what is checked is how it is carried
            axes = turn * k.metres                                          # columns: the instance's axes in the world, as long as its scale
            LP, Nl, Ki, Ax = f32(ue(P) * 100), f32(ue(rest) @ turn.T), f32(np.stack([0 * flank, flank], -1)), f32(axes.T)
            inner = (P[:, 2] + S.PIVOT > .02) & (P[:, 2] + S.PIVOT < .98)
            worst, fine, typical, tilt, far, rows = 0.0, 0.0, [], [], 0.0, 0
            coarse = S.S
            for phase in np.linspace(0, 1, 12, False) + .013:
                for amp, bend in ((1, 0), (1, .5), (1, -X.BEND), (.6, X.BEND), (.35, -.8), (1, 1.04)):
                    out = np.empty((len(P), 12), np.float32)
                    run(len(P), ptr(LP), ptr(Nl), ptr(Ki), ptr(Ax), ptr(f32([phase, amp, bend / X.BEND, k.wave])), ptr(out))
                    now = lambda q: S.swim(q, phase, amp, bend, k.wave)
                    true = now(P)
                    got = P + (out[:, :3] @ turn / k.metres)[:, [1, 2, 0]] * [1, 1, -1] / 100
                    e = np.linalg.norm(got - true, axis=1) * k.metres * 1000
                    worst, rows, far = max(worst, e.max()), rows + 1, max(far, np.linalg.norm(true - P, axis=1).max())
                    typical.append(e.mean())
                    S.S = np.linspace(0, 1, 1025)                            # the same swim with its line drawn finer
                    fine = max(fine, (np.linalg.norm(got - now(P), axis=1) * k.metres * 1000).max())
                    S.S = coarse
                    h, J = 2e-3, []                                          # normals: the cofactors of the swim's own Jacobian, by small steps
                    for a in range(3):
                        s = np.zeros(3)
                        s[a] = h
                        J.append((now(P + s) - now(P - s)) / (2 * h))
                    want = rest[:, :1] * np.cross(J[1], J[2]) + rest[:, 1:2] * np.cross(J[2], J[0]) + rest[:, 2:] * np.cross(J[0], J[1])
                    have = (out[:, 3:6] @ turn)[:, [1, 2, 0]] * [1, 1, -1]
                    c = (want * have).sum(1) / np.linalg.norm(want, axis=1) / np.linalg.norm(have, axis=1)
                    tilt.append(np.degrees(np.arccos(np.clip(c, -1, 1)))[inner])
                    # the two relief axes: V2 along the body, V1 up the flank or across the belly and the back
                    for col, axis in ((9, 2), (6, None)):
                        have = (out[:, col:col + 3] @ turn)[:, [1, 2, 0]] * [1, 1, -1]
                        for part, ax in (((flank > .5), 1), ((flank < .5), 0)) if axis is None else ((np.ones(len(P), bool), axis),):
                            a, b = (ax + 1) % 3, (ax + 2) % 3
                            want = np.cross(J[a], J[b])
                            c = (want * have).sum(1) / np.maximum(np.linalg.norm(want, axis=1) * np.linalg.norm(have, axis=1), 1e-12)
                            tilt.append(np.degrees(np.arccos(np.clip(c, -1, 1)))[inner & part])
            tilt = np.concatenate(tilt)
            good = worst < 3.0 and np.percentile(tilt, 99) < 2.0
            ok &= good
            print(f"{kind}, {rows} poses x {len(P)} points at {k.metres:g} m: typical {np.mean(typical):.3f} mm, worst {worst:.2f} mm from swim(); "
                  f"worst {fine:.3f} mm from swim() with a finer line")
            print(f"  normals: median {np.median(tilt):.3f} deg, 99 % within {np.percentile(tilt, 99):.2f} deg, worst {tilt.max():.1f} deg -> {'ok' if good else 'NOT ok'}")
            print(f"  furthest any point moves: {far * k.metres * 100:.1f} cm in these poses; {X.reach(kind) * k.metres * 100:.1f} cm at the record's hardest turn, "
                  f"{X.reach(kind, 1.04) * k.metres * 100:.1f} cm at the behaviour's hardest, {X.reach(kind, 0) * k.metres * 100:.1f} cm swimming straight")
    return ok


def compile_all() -> bool:
    """Both shaders through dxc, wrapped as bigtank_move_check wraps the manta's."""
    old = C.NODES, C.filled
    C.NODES, C.filled = NODES, filled
    try:
        return C.compile_all()
    finally:
        C.NODES, C.filled = old


if __name__ == "__main__":
    todo = sys.argv[1:] or ["move", "compile"]
    sys.exit(0 if all([f() for n, f in (("move", move), ("compile", compile_all)) if n in todo]) else 1)
