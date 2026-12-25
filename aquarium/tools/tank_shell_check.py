"""Are the tank shell's shaders sound, and do they say what the processor's model says? No Unreal, no graphics card.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.tank_shell_check [compile] [numbers]

  compile   every shader (aquarium/unreal/Shaders/tank_shell*.hlsl), with the record's numbers in, inside a function of the shape the engine
            makes for a Custom node, through Microsoft's HLSL compiler as a shader model 6 pixel shader; the engine's own words stand in
  numbers   the shared part (tank_shell.hlsl: waves, rings, the lamps' net, their light in the water; and tank_shell_squash.hlsl) compiled here as C++ in single
            precision with the few words of HLSL it uses, beside aquarium/service/world/tank_shell.py and the tracer at the same points

NODES is the table that aquarium/tools/unreal_dry.py compares aq_tank_shell.py's Custom nodes with:
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.unreal_dry aq_tank_shell "materials()" --nodes aquarium.tools.tank_shell_check
"""
from __future__ import annotations

import ctypes
import re
import subprocess
import sys
import tempfile
from dataclasses import fields, replace
from pathlib import Path

import numpy as np

from aquarium.service.world import tank_shell as TS
from aquarium.tools import tank_shell_export as E
from aquarium.tools import tank_shell_motion as M
from aquarium.tools.common import AQ, win, workspace

SHADERS = AQ / "unreal" / "Shaders"
PARAMS = ("Org", "Box", "Bed", "Wet", "Veil", "Ends", "Mist", "Mark", "Lamp0", "Lamp1", "Lamp2", "Lamp3", "Src0", "Src1", "Src2", "Src3", "Col0", "Col1", "Col2", "Col3")
SHELL = "float Time, float Level, " + ", ".join("float4 " + p for p in PARAMS)
# shader -> (files, the inputs as the Custom node declares them, the outputs it writes besides its answer), as wired in aq_tank_shell.py
NODES = {
    # before the solid's: its node holds the solid's whole text too, and unreal_dry takes the first table whose LAST file is in a node (ORDER: the true order)
    "tank_shell_bed": (("tank_shell", "tank_shell_stone", "tank_shell_solid", "tank_shell_bed"), "float3 WP, float4 Data, float3 N, float3 Look, float3 Fwd, " + SHELL,
                       "float3 Base, float3 Nrm, float Mask, float Depth, float Cast"),
    "tank_shell_solid": (("tank_shell", "tank_shell_stone", "tank_shell_solid"), "float3 WP, float4 Data, float3 N, " + SHELL, "float3 Base, float3 Nrm"),
    "tank_shell_mirror": (("tank_shell", "tank_shell_mirror"), "float3 WP, float3 Cam, float Kind, float4 Here, float Dither, float Steady, float Px, " + SHELL, ""),
    "tank_shell_line": (("tank_shell", "tank_shell_line"), "float3 WP, " + SHELL, "float Alpha"),
    "tank_shell_water": (("tank_shell", "tank_shell_water"), "float3 WP, float3 Cam, float3 Fwd, float Depth, float Own, " + SHELL, ""),
    "tank_shell_haze": (("tank_shell", "tank_shell_haze"), "float3 WP, float3 Cam, float3 Fwd, float Depth, float Own, float Dither, float Px, " + SHELL, ""),
    "tank_shell_lamp": (("tank_shell", "tank_shell_lamp"), "float3 WP, float4 Which, " + SHELL, ""),
    "tank_shell_stone_move": (("tank_shell_stone", "tank_shell_stone_move"), "float3 P, float3 N, float Kind", ""),
    "tank_shell_squash": (("tank_shell_squash",), "float3 P, float3 Moved, float4 TankA, float4 TankB", ""),
}
ORDER = {"tank_shell_bed": ("tank_shell", "tank_shell_stone", "tank_shell_bed", "tank_shell_solid")}         # the files as aq_tank_shell joins them, where NODES lists them otherwise
# what the engine supplies to a material's code, as far as these shaders use it (the names are the installed engine's: MaterialTemplate.ush, Common.ush)
ENGINE = """
struct VIEWS { float4x4 TranslatedWorldToClip; float4 ScreenPositionScaleBias; float4 BufferBilinearUVMinMax; float4 ViewSizeAndInvSize; float3 TranslatedWorldCameraOrigin; float3 ViewForward; };
cbuffer Views { VIEWS ResolvedView; };
Texture2D gDepth; Texture2D gColour; SamplerState gSampler;
float CalcSceneDepth(float2 uv) { return gDepth.SampleLevel(gSampler, uv, 0).r; }
float3 DecodeSceneColorForMaterialNode(float2 uv) { return gColour.SampleLevel(gSampler, uv, 0).rgb; }
"""


def filled(rec: dict, *names: str) -> str:
    """Shader files joined with the record's numbers in: the same text aq_tank_shell.code() makes."""
    s = "\n".join((SHADERS / f"{n}.hlsl").read_text(encoding="utf-8") for n in names)
    s = s.replace("@TS_WAVES@", "\n".join("\t\tW(%.6g, %.6g, %.6g, %.6g, %.6g)" % tuple(w) for w in rec["waves"]))
    text = lambda v: ", ".join("%.8g" % x for x in v) if isinstance(v, (tuple, list)) else "%.8g" % v      # noqa: E731
    for k in ("k", "n", "gain", "ring", "drops", "card", "glow", "room", "soft", "fill", "end", "dip"):
        v = rec[k]
        s = s.replace(f"@TS_{k.upper()}@", str(v) if isinstance(v, int) else text(v))
    if "@" in s:
        raise SystemExit(f"{names}: unfilled token {s[s.index('@'):][:30]}")
    return s


def records() -> dict:
    """The shell's two own records, made here (nothing is read from the workspace)."""
    out = {}
    for which, name in (("tank", "tank-shell"), ("terrarium", "tank-shell-terrarium")):
        shells, panes = M.tanks(which)
        out[which] = (E.record(name, "TankShell", shells, panes), shells, panes)
    return out


def compile_all() -> bool:
    dxc = sorted(Path("/mnt/c/Program Files (x86)/Windows Kits/10/bin").glob("*/x64/dxc.exe"))[-1]
    folder = workspace() / "assets" / "tank-shell" / "check"                  # dxc is a Windows program
    folder.mkdir(parents=True, exist_ok=True)
    rec = records()["tank"][0]
    good = True
    for name, (files, ins, outs) in NODES.items():
        body = filled(rec, *ORDER.get(name, files))
        got = [o.split() for o in outs.split(",") if o.strip()]
        sig = [f"{q.split()[0]} i{q.split()[1]} : A{i}" for i, q in enumerate(ins.split(","))]
        args = ["i" + q.split()[1] for q in ins.split(",")] + [n for _, n in got]
        local = "".join(f"  {ty} {n} = 0;\n" for ty, n in got)
        total = " + ".join([f"Node({', '.join(args)})"] + [(n if ty == "float3" else f"{n}.xxx") for ty, n in got])
        f = folder / f"{name}.hlsl"
        f.write_text(f"{ENGINE}float3 Node({ins}{''.join(', inout ' + ty + ' ' + n for ty, n in got)})\n{{\n{body}\n}}\n"
                     f"float4 main({', '.join(sig)}) : SV_Target\n{{\n{local}  float3 r = {total};\n  return float4(r, 1);\n}}\n")
        p = subprocess.run([str(dxc), "-T", "ps_6_6", "-E", "main", "-HV", "2021", "-Fo", win(folder) + f"\\{name}.dxil", win(f)], capture_output=True, text=True, errors="replace")
        said = (p.stdout + p.stderr).strip()
        good &= p.returncode == 0
        size = (folder / f"{name}.dxil").stat().st_size if p.returncode == 0 else 0
        print(f"{name}: {'compiles' if p.returncode == 0 else 'DOES NOT COMPILE'} ({size} bytes)" + (f"\n{said[:2500]}" if said else ""))
    return good


SHIM = """
#include <cmath>
struct float2 { float x, y; float2() : x(0), y(0) {} float2(float a) : x(a), y(a) {} float2(float a, float b) : x(a), y(b) {}
  float2 &operator-=(float2 o) { x -= o.x; y -= o.y; return *this; } float2 &operator+=(float2 o) { x += o.x; y += o.y; return *this; } };
struct float3 { float x, y, z; float3() : x(0), y(0), z(0) {} float3(float a) : x(a), y(a), z(a) {} float3(float a, float b, float c) : x(a), y(b), z(c) {}
  float2 xz() const { return float2(x, z); } float2 xy() const { return float2(x, y); }
  float3 &operator-=(float3 o) { x -= o.x; y -= o.y; z -= o.z; return *this; } float3 &operator+=(float3 o) { x += o.x; y += o.y; z += o.z; return *this; }
  float3 &operator/=(float k) { x /= k; y /= k; z /= k; return *this; } };
struct float4 { float x, y, z, w; float4() : x(0), y(0), z(0), w(0) {} float4(float a) : x(a), y(a), z(a), w(a) {} float operator[](int i) const { return (&x)[i]; } float4(float a, float b, float c, float d) : x(a), y(b), z(c), w(d) {}
  float2 xy() const { return float2(x, y); } float2 xz() const { return float2(x, z); } float3 xyz() const { return float3(x, y, z); } float3 rgb() const { return float3(x, y, z); } };
static float2 operator+(float2 a, float2 b) { return float2(a.x + b.x, a.y + b.y); }
static float2 operator+(float2 a, float k) { return float2(a.x + k, a.y + k); }
static float2 operator-(float2 a, float2 b) { return float2(a.x - b.x, a.y - b.y); }
static float2 operator*(float2 a, float k) { return float2(a.x * k, a.y * k); }
static float2 operator*(float k, float2 a) { return float2(a.x * k, a.y * k); }
static float3 operator+(float3 a, float3 b) { return float3(a.x + b.x, a.y + b.y, a.z + b.z); }
static float3 operator-(float3 a, float3 b) { return float3(a.x - b.x, a.y - b.y, a.z - b.z); }
static float3 operator*(float3 a, float k) { return float3(a.x * k, a.y * k, a.z * k); }
static float3 operator*(float k, float3 a) { return float3(a.x * k, a.y * k, a.z * k); }
static float dot(float2 a, float2 b) { return a.x * b.x + a.y * b.y; }
static float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static float length(float2 a) { return sqrtf(dot(a, a)); }
static float length(float3 a) { return sqrtf(dot(a, a)); }
static float saturate(float a) { return a < 0 ? 0 : a > 1 ? 1 : a; }
static float frac(float a) { return a - floorf(a); }
#define min(a, b) fminf(a, b)
#define max(a, b) fmaxf(a, b)
#define abs fabsf
#define sin sinf
#define cos cosf
#define exp expf
#define floor floorf
#define sqrt sqrtf
#define atan atanf
static float clamp(float a, float lo, float hi) { return a < lo ? lo : a > hi ? hi : a; }
"""


def drawn(s):
    """The shell as Unreal draws it: a full tank's water OVER higher than its world's (TS.OVER, Shell.drawn). The export draws walls, mirrors, the lamps'
    net and light and the squash's limit there; the waves are the world's own, so they are checked against `s` itself."""
    class Drawn(type(s)):
        level = property(lambda self: s.drawn)
        drawn = property(lambda self: s.drawn)
    return Drawn(**{f.name: getattr(s, f.name) for f in fields(s)})


def library(folder: Path, rec: dict):
    """tank_shell.hlsl's struct and tank_shell_squash.hlsl as a C library."""
    body = filled(rec, "tank_shell")
    body = body[:body.index("TANKSHELL ts;")]
    body = re.sub(r"\bout (float\d?) (\w+)", r"\1 &\2", body)
    body = re.sub(r"\.(xyz|xy|xz|rgb)\b", r".\1()", body)
    squash = filled(rec, "tank_shell_squash")
    code = SHIM + body + """
static float3 squash(float3 P, float3 Moved, float4 TankA, float4 TankB) {
""" + squash + """
}
extern "C" void run(int n, const float *v, float t, const float *pts, float *out) {
    TANKSHELL ts;
    const float4 *q = (const float4 *)v;
    ts.Org = q[0].xyz(); ts.Box = q[1]; ts.Bed = q[2]; ts.Wet = q[3]; ts.Veil = q[4]; ts.Ends = q[5]; ts.Mist = q[6]; ts.Mark = q[7]; ts.T = t;
    for (int j = 0; j < 4; j++) { ts.L[j] = q[8 + j]; ts.S[j] = q[12 + j]; ts.C[j] = q[16 + j]; }
    for (int i = 0; i < n; i++) {
        float3 p(pts[3 * i], pts[3 * i + 1], pts[3 * i + 2]);
        float2 g, gw; float3 h; float y, yw;
        g = ts.slope(p.xz(), y);
        ts.waves(p.xz(), float2(0, 0), gw, h, yw);
        float *o = out + 13 * i;
        o[0] = y; o[1] = g.x; o[2] = g.y; o[3] = h.x; o[4] = h.y; o[5] = h.z;
        for (int j = 0; j < 4; j++) o[6 + j] = ts.L[j].w > 0 ? ts.caustic(j, p) : 0;
        float3 d = ts.drawn(ts.undrawn(p)), e = ts.passing(p);
        o[10] = length(d - p); o[11] = e.x; o[12] = e.z;
    }
}
extern "C" void squashed(int n, const float *a, const float *b, const float *pts, float *out) {
    float4 A(a[0], a[1], a[2], a[3]), B(b[0], b[1], b[2], b[3]);
    for (int i = 0; i < n; i++) {
        float3 o = squash(float3(pts[3 * i], pts[3 * i + 1], pts[3 * i + 2]), float3(0, 0, 0), A, B);
        out[3 * i] = o.x; out[3 * i + 1] = o.y; out[3 * i + 2] = o.z;
    }
}
"""
    src, so = folder / "shell.cpp", folder / "shell.so"
    src.write_text(code)
    p = subprocess.run(["g++", "-O1", "-shared", "-fPIC", "-o", str(so), str(src)], capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("the shared shader does not compile as C++:\n" + p.stderr[:3000])
    lib = ctypes.CDLL(str(so))
    F = ctypes.POINTER(ctypes.c_float)
    lib.run.argtypes = [ctypes.c_int, F, ctypes.c_float, F, F]
    lib.squashed.argtypes = [ctypes.c_int, F, F, F, F]
    return lib


def numbers() -> bool:
    """The shaders' water beside the world's, at the same points and moments."""
    f32 = lambda a: np.ascontiguousarray(a, np.float32)                       # noqa: E731
    ptr = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_float))          # noqa: E731
    rng = np.random.default_rng(7)
    ok = True
    with tempfile.TemporaryDirectory() as d:
        for which, (rec, shells, panes) in records().items():
            lib = library(Path(d), rec)
            for sc, s in shells.items():
                e = rec["screens"][sc]
                v = f32([e["params"][k] for k in PARAMS])
                rip = TS.Ripple(s)
                still = TS.Ripple(drawn(replace(s, drip=0.0)))                # the engine's net of light does not carry the drops' rings; it is drawn at the drawn level
                n = 4000
                P = np.stack([rng.uniform(-s.width / 2, s.width / 2, n), rng.uniform(0.0, s.level * 0.98, n), rng.uniform(-s.depth, 0, n)], 1)
                worst = dict(height=0.0, slope=0.0, bend=0.0, net=0.0, place=0.0, light=0.0)
                _, L, _ = M.packed(s)
                for t in (0.37, 3.1, 11.9, 47.3):
                    out = np.empty((n, 13), np.float32)
                    lib.run(n, ptr(v), ctypes.c_float(t), ptr(f32(P)), ptr(out))
                    h, (sx, sz), (hxx, hxz, hzz) = rip.height(P[:, 0], P[:, 2], t), rip.slope(P[:, 0], P[:, 2], t), still.bend(P[:, 0], P[:, 2], t)
                    worst["height"] = max(worst["height"], float(np.abs(out[:, 0] - h).max()) / max(float(np.abs(h).max()), 1e-9))
                    worst["slope"] = max(worst["slope"], float(np.hypot(out[:, 1] - sx, out[:, 2] - sz).max()) / max(float(np.hypot(sx, sz).max()), 1e-9))
                    worst["bend"] = max(worst["bend"], float(np.abs(out[:, 3:6] - np.stack([hxx, hxz, hzz], 1)).max()) / max(float(np.abs(hxx).max()), 1e-9))
                    for j, lamp in enumerate(s.lamps):
                        c = still.caustic(lamp, P[:, 0], P[:, 1], P[:, 2], t)
                        worst["net"] = max(worst["net"], float(np.abs(out[:, 6 + j] - c).max()))
                    worst["place"] = max(worst["place"], float(out[:, 10].max()))
                    if t < 1:                                                 # the lamps' light that passes a point: the haze's
                        for ch, o in ((7, 11), (9, 12)):
                            want = [sum(M.passing(*q, j, L, s.drawn) * L[j, ch] for j in range(len(L))) for q in P[:400]]
                            worst["light"] = max(worst["light"], float(np.abs(out[:400, o] - want).max()))
                # the squash for a view's things: the shader's offset beside the world's own squash
                o = np.asarray(e["origin"])
                Q = np.stack([rng.uniform(-s.width / 2, s.width / 2, n), rng.uniform(-0.05, s.height, n), rng.uniform(-s.depth, 0.1, n)], 1)
                U = (E.C @ (o + Q).T).T * 100
                got = np.empty((n, 3), np.float32)
                a = f32(e["squash"])
                lib.squashed(n, ptr(a), ptr(a), ptr(f32(U)), ptr(got))
                want = (E.C @ (o + TS.squash(Q, drawn(s))).T).T * 100
                worst["squash cm"] = float(np.abs(U + got - want).max())
                # the net: 1 part in 100 of its brightest (about 4), for single precision moves the edge where the light comes together
                good = worst["height"] < 2e-3 and worst["slope"] < 2e-3 and worst["bend"] < 2e-3 and worst["net"] < 4e-2 and worst["place"] < 2e-4 and worst["squash cm"] < 0.02 and worst["light"] < 1e-3
                ok &= good
                print(f"{which} {sc}: " + ", ".join(f"{k} {x:.2g}" for k, x in worst.items()) + (" -> ok" if good else " -> NOT ok"))
    return ok


if __name__ == "__main__":
    todo = sys.argv[1:] or ["compile", "numbers"]
    sys.exit(0 if all([f() for n, f in (("compile", compile_all), ("numbers", numbers)) if n in todo]) else 1)
