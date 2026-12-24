"""Does the giant grouper move in Unreal as it does in the films? Runs aquarium/unreal/Shaders/bigtank_grouper_move.hlsl itself, compiled here
as C++ in single precision (as bigtank_shark_check.py does the sharks'), beside bigtank_grouper.pose(): the jaw, the side fins, the spine; says
how far any point moves (the material's movement limit); and gives both grouper shaders to Microsoft's HLSL compiler with stand-ins for what
the engine supplies. No Unreal, no graphics card.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_grouper_check [move] [compile]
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
from aquarium.tools import bigtank_export_grouper as X
from aquarium.tools import bigtank_grouper as S
from aquarium.tools import bigtank_move_check as C

INS = ("float3 LP, float3 Nl, float2 Kind, float2 Fin, float Jaw, float3 Ex, float3 Ey, float3 Ez, float Phase, float Amp, float Bend, float Pect, "
       "float Yawn, float3 K")
NODES = {
    "bigtank_grouper_move": (("bigtank_grouper_move",), INS, "float3 V0, float3 V1, float3 V2"),
    "bigtank_grouper_skin": (("bigtank", "bigtank_grouper_skin"),
                             f"{C.PLACE}, float2 UV, float2 Kind, float4 VC, {C.TEX('ColourTex', 'NormalTex', 'SurfTex', 'GrainTex')}, float3 V0, float3 V1, float3 V2, "
                             "float4 Skin, float3 LP, float4 Detail, float4 Wet, float Clock, float Seed, float Turn", "float3 Nrm, float Rough, float Spec, float Ao, float3 Sss"),
}


def filled(name: str) -> str:
    """A shader with its numbers in, as aq_bigtank.code() makes it once the grouper's numbers are added to the tank's."""
    s = (C.SHADERS / f"{name}.hlsl").read_text()
    s = s.replace("@BT_WAVES@", "\n".join("\t\tWAVE(%.6g, %.6g, %.6g, %.6g, %.6g)" % tuple(w) for w in E.waves()))
    for k, v in {**E.numbers(), **X.numbers()}.items():
        s = s.replace(f"@{k}@", ", ".join("%.8g" % x for x in v) if isinstance(v, (list, tuple)) else "%.8g" % v)
    if "@" in s:
        raise SystemExit(f"{name}: unfilled token {s[s.index('@'):][:30]}")
    return s


def library(folder: Path):
    code = C.SHIM + "#define atan atanf\n#define exp expf\n#define tanh tanhf\n" + """
static float smoothstep(float a, float b, float x) { float t = (x - a) / (b - a); t = t < 0 ? 0 : t > 1 ? 1 : t; return t * t * (3 - 2 * t); }
static float3 normalize(float3 v) { return v * (1.0f / sqrtf(v.x * v.x + v.y * v.y + v.z * v.z)); }
""" + f"""
static float3 vertex({INS}, float3 &V0, float3 &V1, float3 &V2) {{
""" + filled("bigtank_grouper_move") + """
}
extern "C" void run(int n, const float *lp, const float *nl, const float *kind, const float *fin, const float *jaw, const float *ax, const float *k, float *out) {
    float3 X(ax[0], ax[1], ax[2]), Y(ax[3], ax[4], ax[5]), Z(ax[6], ax[7], ax[8]);
    for (int i = 0; i < n; i++) {
        float3 a, b, c, o = vertex(float3(lp[3*i], lp[3*i+1], lp[3*i+2]), float3(nl[3*i], nl[3*i+1], nl[3*i+2]), float2(kind[2*i], kind[2*i+1]),
                                   float2(fin[2*i], fin[2*i+1]), jaw[i], X, Y, Z, k[0], k[1], k[2], k[3], k[4], float3(k[5], k[6], k[7]), a, b, c);
        float v[12] = {o.x, o.y, o.z, a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z};
        for (int j = 0; j < 12; j++) out[12 * i + j] = v[j];
    }
}
"""
    src, so = folder / "grouper.cpp", folder / "grouper.so"
    src.write_text(code)
    subprocess.run(["g++", "-O1", "-fsingle-precision-constant", "-shared", "-fPIC", "-w", str(src), "-o", str(so)], check=True)
    return ctypes.CDLL(str(so)).run


def move() -> bool:
    """Largest and typical distance between the shader and pose(), in mm at the animal's own length, over the tail's beat, turns, the fins'
    sculling either way, swept back, and a yawn; the normals' angle to what pose() itself does to a small step; and how far a point moves."""
    rng = np.random.default_rng(1)
    turn, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    if np.linalg.det(turn) < 0:
        turn[:, 0] *= -1
    ue = lambda q: np.stack([-q[..., 2], q[..., 0], q[..., 1]], -1)          # noqa: E731: body frame -> the mesh's own frame in Unreal
    f32 = lambda q: np.ascontiguousarray(q, np.float32)                       # noqa: E731
    ptr = lambda q: q.ctypes.data_as(ctypes.POINTER(ctypes.c_float))          # noqa: E731
    m, metres = S.shape(120, 10), S.METRES
    P, part = m["points"], m["part"]
    side = np.select([part == 1, part == 2], [1.0, -1.0], 0.0)
    rest = rng.normal(size=P.shape)
    rest /= np.linalg.norm(rest, axis=1, keepdims=True)
    axes = turn * metres
    LP, Nl, Ax = f32(ue(P) * 100), f32(ue(rest) @ turn.T), f32(axes.T)
    Ki = f32(np.stack([(m["skin"] < 0) + (part == 3).astype(float), (m["skin"] == 0).astype(float)], -1))
    Fi, Ja = f32(np.stack([np.where(side != 0, m["fu"], 0.0), side], -1)), f32(np.round(np.clip(m["jaw"], 0, 1) * 255) / 255)      # the jaw's weight as the mesh carries it: 8 bits
    m8 = dict(m, jaw=Ja.astype(float))
    worst, typical, tilt, far, rows = 0.0, [], [], 0.0, 0
    # normals are checked away from the jaw's stretched skin, the eyeballs and the very ends (where a small step leaves the body)
    whole = (part != 3) & ((m["jaw"] < .02) | (m["jaw"] > .98)) & (P[:, 2] + S.PIVOT > .02) & (P[:, 2] + S.PIVOT < .98)
    with tempfile.TemporaryDirectory() as d:
        run = library(Path(d))
        cases = [(1, 0, (0, 0), 0, 0), (1, .5, (0, 0), .6, 0), (1, -S.BEND, (0, 0), -1, 0), (.6, S.BEND, (.5, .5), 0, 0), (0, 0, (1, 1), 0, 0), (0, .3, (-1, 1), 0, .12),
                 (0, 0, (0, 0), 1, 0), (0, -.4, (0, 0), -1, 1), (.3, 0, (.7, -.2), 0, .5), (0, 0, (-.6, -.9), 0, 1)]
        for phase in np.linspace(0, 1, 8, False) + .013:
            for amp, bend, rows_, flap, yawn in cases:
                pect = (phase * 1.7 + .31) % 1
                out = np.empty((len(P), 12), np.float32)
                run(len(P), ptr(LP), ptr(Nl), ptr(Ki), ptr(Fi), ptr(Ja), ptr(Ax), ptr(f32([phase, amp, bend / S.BEND, pect, yawn, rows_[0], rows_[1], flap])), ptr(out))
                now = lambda q: S.pose(dict(m8, points=q), phase, amp, bend, pect, rows_, flap, yawn)      # noqa: E731
                true = now(P)
                got = P + (out[:, :3] @ turn / metres)[:, [1, 2, 0]] * [1, 1, -1] / 100
                e = np.linalg.norm(got - true, axis=1) * metres * 1000
                worst, rows, far = max(worst, e.max()), rows + 1, max(far, np.linalg.norm(true - P, axis=1).max())
                typical.append(e.mean())
                h, J = 1e-3, []
                for a in range(3):
                    s = np.zeros(3)
                    s[a] = h
                    J.append((now(P + s) - now(P - s)) / (2 * h))
                want = rest[:, :1] * np.cross(J[1], J[2]) + rest[:, 1:2] * np.cross(J[2], J[0]) + rest[:, 2:] * np.cross(J[0], J[1])
                have = (out[:, 3:6] @ turn)[:, [1, 2, 0]] * [1, 1, -1]
                c = (want * have).sum(1) / np.maximum(np.linalg.norm(want, axis=1) * np.linalg.norm(have, axis=1), 1e-12)
                tilt.append(np.degrees(np.arccos(np.clip(c, -1, 1)))[whole])
                if '--where' in sys.argv:
                    ang = np.degrees(np.arccos(np.clip(c, -1, 1)))
                    print((amp, bend, rows_, flap, yawn), 'body %.2f fin %.2f jaw %.2f (99 %%)' % tuple(np.percentile(ang[q], 99) for q in (whole & (side == 0) & (m['jaw'] < .5), side != 0, m['jaw'] > .98))) if phase < .1 else None
    tilt = np.concatenate(tilt)
    good = worst < 3.0 and np.percentile(tilt, 99) < 4.0
    print(f"grouper, {rows} poses x {len(P)} points at {metres:g} m: typical {np.mean(typical):.3f} mm, worst {worst:.2f} mm from pose()")
    print(f"  normals: median {np.median(tilt):.3f} deg, 99 % within {np.percentile(tilt, 99):.2f} deg, worst {tilt.max():.1f} deg -> {'ok' if good else 'NOT ok'}")
    print(f"  furthest any point moves: {far * metres * 100:.1f} cm in these poses; {S.reach() * metres * 100:.1f} cm at the most (the material's limit must be above it)")
    return bool(good)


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
