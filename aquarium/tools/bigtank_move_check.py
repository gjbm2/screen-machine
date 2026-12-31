"""Does the manta move in Unreal as it does in the films? Runs aquarium/unreal/Shaders/bigtank_manta_move.hlsl itself, compiled here as C++ in single
precision with the handful of HLSL's words it uses, beside bigtank_manta.stroke(). Also gives every big tank shader to Microsoft's HLSL compiler,
with stand-ins for what the engine supplies. No Unreal, no graphics card.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_move_check [move] [compile]
    BIGTANK_SHADERS=<folder>          # check drafts there instead of aquarium/unreal/Shaders
"""
from __future__ import annotations

import ctypes
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from aquarium.tools import bigtank_export as E
from aquarium.tools import bigtank_manta as M
from aquarium.tools import bigtank_tank as T
from aquarium.tools.common import AQ, win, workspace

SHADERS = Path(os.environ.get("BIGTANK_SHADERS", AQ / "unreal" / "Shaders"))
SPAN = 3.0

SHIM = """
#include <cmath>
#include <algorithm>
struct float2 { float x, y; float2() {} float2(float a, float b) : x(a), y(b) {} };
struct float3 { float x, y, z; float3() {} float3(float a, float b, float c) : x(a), y(b), z(c) {} };
static float3 operator+(float3 a, float3 b) { return float3(a.x + b.x, a.y + b.y, a.z + b.z); }
static float3 operator-(float3 a, float3 b) { return float3(a.x - b.x, a.y - b.y, a.z - b.z); }
static float3 operator*(float3 a, float k) { return float3(a.x * k, a.y * k, a.z * k); }
static float3 operator/(float3 a, float k) { return a * (1.0f / k); }
static float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static float length(float3 a) { return sqrtf(dot(a, a)); }
static float3 cross(float3 a, float3 b) { return float3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static float saturate(float a) { return a < 0 ? 0 : a > 1 ? 1 : a; }
#define min(a, b) fminf(a, b)
#define max(a, b) fmaxf(a, b)
#define abs fabsf
#define sin sinf
#define cos cosf
#define pow powf
#define sqrt sqrtf
"""


def filled(name: str) -> str:
    """A shader with its numbers in, as aq_bigtank.code() makes it."""
    s = (SHADERS / f"{name}.hlsl").read_text()
    s = s.replace("@BT_WAVES@", "\n".join("\t\tWAVE(%.6g, %.6g, %.6g, %.6g, %.6g)" % tuple(w) for w in E.waves()))
    for k, v in E.numbers().items():
        s = s.replace(f"@{k}@", ", ".join("%.8g" % x for x in v) if isinstance(v, (list, tuple)) else "%.8g" % v)
    if "@" in s:
        raise SystemExit(f"{name}: unfilled token {s[s.index('@'):][:30]}")
    return s


def library(folder: Path):
    body = filled("bigtank_manta_move")
    code = SHIM + """
static float3 vertex(float3 LP, float3 Nl, float2 Line, float3 Ex, float3 Ey, float3 Ez, float Phase, float Amp, float Bend, float Held,
                     float2 Tail1, float2 Tail2, float2 Tail3, float2 Tail4, float2 Tail5, float2 Tail6, float PitchTrim, float RollTrim, float3 &V0, float3 &V1, float3 &V2) {
""" + body + """
}
extern "C" void run(int n, const float *lp, const float *nl, const float *line, const float *ax, const float *k, float *out) {
    float3 X(ax[0], ax[1], ax[2]), Y(ax[3], ax[4], ax[5]), Z(ax[6], ax[7], ax[8]);
    for (int i = 0; i < n; i++) {
        float3 a, b, c, o = vertex(float3(lp[3*i], lp[3*i+1], lp[3*i+2]), float3(nl[3*i], nl[3*i+1], nl[3*i+2]), float2(line[2*i], line[2*i+1]),
                                   X, Y, Z, k[0], k[1], k[2], k[3], *(float2 *)(k + 6), *(float2 *)(k + 8), *(float2 *)(k + 10), *(float2 *)(k + 12), *(float2 *)(k + 14),
                                   *(float2 *)(k + 16), k[4], k[5], a, b, c);
        float v[12] = {o.x, o.y, o.z, a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z};
        for (int j = 0; j < 12; j++) out[12 * i + j] = v[j];
    }
}
"""
    src, so = folder / "move.cpp", folder / "move.so"
    src.write_text(code)
    subprocess.run(["g++", "-O1", "-fsingle-precision-constant", "-shared", "-fPIC", "-w", str(src), "-o", str(so)], check=True)
    return ctypes.CDLL(str(so)).run


def move() -> bool:
    """Largest and typical distance between the two, in mm on a 3 m manta, over phases, shares and glides; and the normals' angle."""
    P = M.shape(121, 40)
    P = P["points"]
    a = np.minimum(np.abs(P[:, 0]), M.HALF)
    line = np.stack([M.LEAD(a) * .65 + M.TRAIL(a) * .35 - M.CENTRE, M.LEAD(a, 1) * .65 + M.TRAIL(a, 1) * .35], -1)
    rng = np.random.default_rng(1)
    rest = rng.normal(size=P.shape)
    rest /= np.linalg.norm(rest, axis=1, keepdims=True)                      # any normal will do: what is checked is how it is carried
    turn, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    if np.linalg.det(turn) < 0:
        turn[:, 0] *= -1
    axes = turn * SPAN                                                       # columns: the instance's axes in the world, as long as its scale
    ue = lambda q: np.stack([-q[..., 2], q[..., 0], q[..., 1]], -1)          # body frame -> the mesh's own frame in Unreal
    f32 = lambda q: np.ascontiguousarray(q, np.float32)
    ptr = lambda q: q.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
    LP, Nl, Li, Ax = f32(ue(P) * 100 / (2 * M.HALF)), f32(ue(rest) @ turn.T), f32(line), f32(axes.T)
    bl = SPAN / (2 * M.HALF)
    worst, typical, tilt, rows = 0.0, [], [], 0
    inner = (np.abs(P[:, 0]) < M.HALF * .985) & (np.abs(P[:, 0]) > 1e-3) & (np.abs(np.abs(P[:, 0]) / M.HALF - M.ROOT) > .02)
    wavy, tight = rng.uniform(-1, 1, (M.TAIL_SEGS, 2)), np.outer(np.linspace(.2, 1, M.TAIL_SEGS), (.6, -.8))      # tails: every arc its own way; and curling up to the tip
    with tempfile.TemporaryDirectory() as d:
        run = library(Path(d))
        for phase in np.linspace(0, 1, 12, False) + .013:
            for amp, bend, held, tx, ty, pt, rt in ((1, 0, 0, 0, 0, 0, 0), (1.3, .87, 0, .35, 0, .3, -.2), (1.1, -.6, .35, wavy, 0, -.4, .3), (.8, 0, .8, tight, 0, .45, 0),
                                                   (1, 0, 1, .54, .54, -.25, .3)):
                arcs = tx if isinstance(tx, np.ndarray) else np.tile([float(tx), float(ty)], (M.TAIL_SEGS, 1))
                out = np.empty((len(P), 12), np.float32)
                run(len(P), ptr(LP), ptr(Nl), ptr(Li), ptr(Ax), ptr(f32([phase, amp, bend, held, pt, rt, *arcs.ravel()])), ptr(out))
                now = lambda q: M.tail(M.stroke(q, phase, amp + .3 * bend, amp - .3 * bend, held, pitch_trim=pt, roll_trim=rt), q, arcs)
                true = now(P)
                got = P + (out[:, :3] @ turn / SPAN)[:, [1, 2, 0]] * [1, 1, -1] * (2 * M.HALF / 100)
                e = np.linalg.norm(got - true, axis=1) * bl * 1000
                worst, rows = max(worst, e.max()), rows + 1
                typical.append(e.mean())
                # normals: the cofactors of the stroke's own Jacobian, by small steps of the Python
                h, J = 2e-3, []
                for k in range(3):
                    s = np.zeros(3)
                    s[k] = h
                    J.append((now(P + s) - now(P - s)) / (2 * h))
                want = rest[:, :1] * np.cross(J[1], J[2]) + rest[:, 1:2] * np.cross(J[2], J[0]) + rest[:, 2:] * np.cross(J[0], J[1])
                have = (out[:, 3:6] @ turn)[:, [1, 2, 0]] * [1, 1, -1]
                c = (want * have).sum(1) / np.linalg.norm(want, axis=1) / np.linalg.norm(have, axis=1)
                tilt.append(np.degrees(np.arccos(np.clip(c, -1, 1)))[inner])
    tilt = np.concatenate(tilt)
    ok = worst < 3.0 and np.percentile(tilt, 99) < 2.0
    print(f"place, {rows} poses x {len(P)} points on a {SPAN:g} m manta: typical {np.mean(typical):.3f} mm, worst {worst:.2f} mm")
    print(f"normal: median {np.median(tilt):.3f} deg, 99 % within {np.percentile(tilt, 99):.2f} deg, worst {tilt.max():.1f} deg -> {'ok' if ok else 'NOT ok'}")
    return ok


ENGINE = """
struct PIX { float3x3 TangentToWorld; float TwoSidedSign; };
static PIX Parameters;
float4 UnpackNormalMap(float4 t) { float2 n = t.xy * 2 - 1; return float4(n, sqrt(saturate(1 - dot(n, n))), 1); }
"""
PLACE = "float3 WP, float3 Cam, float3 Fwd, float Near"
TEX = lambda *n: ", ".join(f"Texture2D {t}, SamplerState {t}Sampler" for t in n)
# shader -> (files, the inputs as the Custom node declares them, outputs), as wired in aq_bigtank.py
NODES = {
    "bigtank_manta_move": (("bigtank_manta_move",), "float3 LP, float3 Nl, float2 Line, float3 Ex, float3 Ey, float3 Ez, float Phase, float Amp, float Bend, float Held, float2 Tail1, float2 Tail2, float2 Tail3, float2 Tail4, float2 Tail5, float2 Tail6, float PitchTrim, float RollTrim",
                           "float3 V0, float3 V1, float3 V2"),
    "bigtank_manta_skin": (("bigtank", "bigtank_manta_skin"), f"{PLACE}, float2 UV, float4 VC, {TEX('ColourTex', 'NormalTex', 'SurfTex', 'GrainTex')}, float3 V0, float3 V1, float3 V2, float Span, float4 Skin",
                           "float3 Nrm, float Rough, float Spec, float Ao, float3 Sss"),
    "bigtank_ground": (("bigtank", "bigtank_ground"), f"{PLACE}, {TEX('ColourTex', 'NormalTex')}, float4 VC, float4 Tint, float4 Face, float4 More", "float3 Nrm, float Rough, float Spec, float Ao"),
    "bigtank_water": (("bigtank", "bigtank_water"), f"{PLACE}, float Time", "float3 Albedo"),
    "bigtank_surface": (("bigtank", "bigtank_surface"), f"{PLACE}, float Time", ""),
    "bigtank_lamp": (("bigtank", "bigtank_lamp"), "float3 WP, float Time", ""),
}


def compile_all() -> bool:
    """Every shader inside a function of the shape the engine makes for a Custom node, through dxc as a shader model 6 pixel shader."""
    dxc = sorted(Path("/mnt/c/Program Files (x86)/Windows Kits/10/bin").glob("*/x64/dxc.exe"))[-1]
    folder = workspace() / "assets" / "big-tank" / "check"                    # dxc is a Windows program
    folder.mkdir(parents=True, exist_ok=True)
    good = True
    for name, (files, ins, outs) in NODES.items():
        body = "\n".join(filled(f) for f in files)
        outs_ = ", ".join("inout " + o.strip() for o in outs.split(",") if o.strip())
        args, decl, sig, slot = [], "", [], 0
        for q in ins.split(","):
            ty, n = q.split()
            if ty in ("Texture2D", "SamplerState"):
                decl += f"{ty} g{n};\n"
                args.append("g" + n)
            else:
                sig.append(f"{ty} i{n} : A{slot}")
                args.append("i" + n)
                slot += 1
        got = [o.split() for o in outs.split(",") if o.strip()]
        local = "".join(f"  {ty} {n} = 0;\n" for ty, n in got)
        total = " + ".join(["Node(" + ", ".join(args + [n for _, n in got]) + ")"] + [(n if ty == "float3" else f"{n}.xxx") for ty, n in got])
        f = folder / f"{name}.hlsl"
        f.write_text(f"{ENGINE}{decl}float3 Node({ins}{', ' + outs_ if outs_ else ''})\n{{\n{body}\n}}\n"
                     f"float4 main({', '.join(sig)}, float3 iT0 : T0, float3 iT1 : T1, float3 iT2 : T2) : SV_Target\n{{\n  Parameters.TangentToWorld = float3x3(iT0, iT1, iT2);\n"
                     f"  Parameters.TwoSidedSign = 1;\n{local}  float3 r = {total};\n  return float4(r, 1);\n}}\n")
        p = subprocess.run([str(dxc), "-T", "ps_6_6", "-E", "main", "-HV", "2021", "-Fo", win(folder) + f"\\{name}.dxil", win(f)], capture_output=True, text=True, errors="replace")
        said = (p.stdout + p.stderr).strip()
        good &= p.returncode == 0
        size = (folder / f"{name}.dxil").stat().st_size if p.returncode == 0 else 0
        print(f"{name}: {'compiles' if p.returncode == 0 else 'DOES NOT COMPILE'} ({size} bytes)" + (f"\n{said[:1500]}" if said else ""))
    return good


if __name__ == "__main__":
    todo = sys.argv[1:] or ["move", "compile"]
    sys.exit(0 if all([f() for n, f in (("move", move), ("compile", compile_all)) if n in todo]) else 1)
