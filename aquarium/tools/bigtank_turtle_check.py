"""Does the turtle move in Unreal as it does in the films? Runs aquarium/unreal/Shaders/bigtank_turtle_move.hlsl itself, compiled here as C++ in
single precision, beside bigtank_turtle.stroke(), over poses from a real run of the behaviour (cruise, glide, the glass with a flipper folded,
breathing, resting). Three comparisons, in mm on a 1 m shell:
  maths      the shader against stroke() given the same record: is the shader the film's stroke?
  wire       the shader, fed the record as the wire rounds it, against the behaviour's own pose: what the record costs, with k
  no k       the same with no k (today's record): what is lost until the plug-in sends it
Also gives both turtle shaders to Microsoft's HLSL compiler, as bigtank_move_check does the manta's. No Unreal, no graphics card.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_turtle_check [move] [compile]
"""
from __future__ import annotations

import ctypes
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from aquarium.tools import bigtank_export as E
from aquarium.tools import bigtank_export_turtle as X
from aquarium.tools import bigtank_move_check as MC
from aquarium.tools import bigtank_turtle as T
from aquarium.tools.common import win, workspace

SHIM = MC.SHIM + """
static float clamp(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
#define floor floorf
#define sqrt sqrtf
static float3 lerp(float3 a, float3 b, float t) { return a + (b - a) * t; }
"""
INPUTS = "float3 LP, float3 Nl, float2 Par, float2 Par2, float Kind, float3 Ex, float3 Ey, float3 Ez, float Phase, float Amp, float Bend, float Pect, float PAmp, float3 K, float HasK"
PARTS = {"shell": (0,), "front flippers": (1, 6), "hind flippers": (2,), "head": (3, 4, 5, 7)}


def filled(name: str) -> str:
    s = (MC.SHADERS / f"{name}.hlsl").read_text()
    for k, v in (E.numbers() | X.numbers()).items():
        s = s.replace(f"@{k}@", ", ".join("%.8g" % x for x in v) if isinstance(v, (list, tuple)) else "%.8g" % v)
    s = s.replace("@BT_WAVES@", "")
    if "@" in s:
        raise SystemExit(f"{name}: unfilled token {s[s.index('@'):][:30]}")
    return s


def library(folder: Path):
    code = SHIM + f"\nstatic float3 vertex({INPUTS}, float3 &V0, float3 &V1, float3 &V2) {{\n" + filled("bigtank_turtle_move") + """
}
extern "C" void run(int n, const float *lp, const float *nl, const float *par, const float *face, const float *kind, const float *ax, const float *k, float *out) {
    float3 X(ax[0], ax[1], ax[2]), Y(ax[3], ax[4], ax[5]), Z(ax[6], ax[7], ax[8]);
    for (int i = 0; i < n; i++) {
        float3 a, b, c, o = vertex(float3(lp[3*i], lp[3*i+1], lp[3*i+2]), float3(nl[3*i], nl[3*i+1], nl[3*i+2]), float2(par[3*i], par[3*i+2]),
                                   float2(par[3*i+1], face[i]), kind[i], X, Y, Z, k[0], k[1], k[2], k[3], k[4], float3(k[5], k[6], k[7]), k[8], a, b, c);
        float v[12] = {o.x, o.y, o.z, a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z};
        for (int j = 0; j < 12; j++) out[12 * i + j] = v[j];
    }
}
"""
    src, so = folder / "turtle.cpp", folder / "turtle.so"
    src.write_text(code)
    subprocess.run(["g++", "-O1", "-fsingle-precision-constant", "-shared", "-fPIC", "-w", str(src), "-o", str(so)], check=True)
    return ctypes.CDLL(str(so)).run


def rounded(rec: dict) -> dict:
    """The record as it comes off the wire (aquarium/service/world/bigtank.py packs it, the plug-in scales it back)."""
    u16 = lambda v: (int(v % 1.0 * 65536) & 0xFFFF) / 65536
    return {"phase": u16(rec["phase"]), "pect": u16(rec["pect"]), "amp": round(min(max(rec["amp"], 0), 1) * 255) / 255,
            "pamp": round(min(max(rec["pamp"], 0), 1) * 255) / 255, "bend": round(min(max(rec["bend"], -1), 1) * 127) / 127,
            "k": tuple(round(min(max(v, -1), 1) * 127) / 127 for v in rec["k"])}


def run_of_poses(seconds=230, every=.8):
    """The behaviour itself, through everything it does: each sample is (what it was doing, the record, stroke()'s true arguments)."""
    from aquarium.tools import bigtank_turtle_behave as UB
    t = UB.Turtle((-4, .1, -5), 1.2, 1.0, plan=[(2, "glass", (-1.99, 1)), (4, "breathe", None), (4, "rest", (.5, -3.5, 12.0)), (4, "glass", (1.99, -1))])
    out, step = [], 1 / 30
    for i in range(int(seconds / step)):
        t.step(step)
        if i % int(every / step) == 0:
            g = 1 - t.held
            rudder = -.75 * np.clip(t.w / .36, -1, 1) * (1 - t.flat)
            true = dict(phase=t.phase, left=t.effort[0] * g, right=t.effort[1] * g, fold=tuple(t.fold), look=tuple(t.look), rudder=rudder,
                        lift=.5 * np.clip(t.climb - t.pitch, -.4, .4) - .06 * t.flat, spread=.42 + .30 * t.flat)
            out.append((f"{t.do}{t.stage}" if t.do != "cruise" else ("glide" if t.gliding else "cruise"), T.record(t.phase, t.effort, t.held, t.fold, t.look, rudder), true))
        if not t.busy() and t.t > 60:
            break
    return out


def move() -> bool:
    s = T.shape(.35)
    P, F, kind = s["points"], X.outward(s), X.kinds(s)
    at = X.rest(P)
    normal = E.smooth(at, F)
    rng = np.random.default_rng(1)
    turn, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    if np.linalg.det(turn) < 0:
        turn[:, 0] *= -1
    ue = lambda q: np.stack([-q[..., 2], q[..., 0], q[..., 1]], -1)          # body frame -> the mesh's own frame in Unreal
    f32 = lambda q: np.ascontiguousarray(q, np.float32)
    ptr = lambda q: q.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
    LP, Nl, Par, Kind, Ax = f32(ue(at) * 100), f32(ue(normal) @ turn.T), f32(P[:, :3]), f32(kind / 7), f32(turn.T)
    uv = X.sheet_uv(s["flat"], s["skin"])
    Face = f32(X.facing(at, F, uv))
    back = lambda v: (v @ turn)[:, [1, 2, 0]] * [1, 1, -1]
    which = {name: np.isin(kind, ks) for name, ks in PARTS.items()}
    poses = run_of_poses()
    did = sorted({d for d, _, _ in poses})
    err = {m: {name: [] for name in PARTS} for m in ("maths", "wire", "no k")}
    tilt, far, doing, guess, along = [], 0.0, {}, {"flat": 0.0, "lift": 0.0}, ([], [])
    slip = self_swum = turned = 0.0
    with tempfile.TemporaryDirectory() as d:
        run = library(Path(d))

        def shader(rec, has_k):
            out = np.empty((len(P), 12), np.float32)
            k = rec["k"] if has_k else (0, 0, 0)
            run(len(P), ptr(LP), ptr(Nl), ptr(Par), ptr(Face), ptr(Kind), ptr(Ax), ptr(f32([rec["phase"], rec["amp"], rec["bend"], rec["pect"], rec["pamp"], *k, float(has_k)])), ptr(out))
            return at + back(out[:, :3]) / 100, back(out[:, 3:6]), back(out[:, 6:9]), back(out[:, 9:12])

        for n, (_, rec, true) in enumerate(poses):
            want = T.stroke(P, **true)
            far = max(far, float(np.linalg.norm(want - at, axis=1).max()))
            got, v0, v1, v2 = shader(rec, True)
            same = T.stroke(P, rec["phase"], **T.posed(rec, True))
            wire = shader(rounded(rec), True)[0]
            bare = shader(rounded(rec), False)[0]
            hind = np.linalg.norm(wire - want, axis=1)[which["hind flippers"]].max() * 1000
            doing[poses[n][0]] = max(doing.get(poses[n][0], 0), hind)
            for name, alt in (("flat", dict(spread=true["spread"])), ("lift", dict(lift=true["lift"]))):      # which guess costs what
                e = np.linalg.norm(T.stroke(P, rec["phase"], **(T.posed(rec, True) | alt)) - want, axis=1)[which["hind flippers"]].max() * 1000
                guess[name] = max(guess[name], e)
            if n % 4 == 0:                                                   # the same pose from a turtle on its own flippers: the trim
                mine = rec | {"pect": (1 + (rec["pect"] - .5) / 2) % 1.0}
                for r in (mine, rounded(mine)):
                    e = np.linalg.norm(shader(r, True)[0] - T.stroke(P, r["phase"], **T.posed(r, True)), axis=1)
                    self_swum = max(self_swum, float(e.max()) * 1000)
                    turned = max(turned, float(np.abs(T.posed(mine, True)["trim"]).max()))
            if n % 4 == 0:
                twin = T.stroke(P, rec["phase"], **T.posed(rec, False))
                slip = max(slip, float(np.linalg.norm(shader(rec, False)[0] - twin, axis=1).max()) * 1000)
            for m, a, b in (("maths", got, same), ("wire", wire, want), ("no k", bare, want)):
                e = np.linalg.norm(a - b, axis=1) * 1000
                for name, w in which.items():
                    err[m][name].append((e[w].mean(), e[w].max()))
            if n % 5 == 0:                                                   # the normals against the posed mesh's own
                own = E.smooth(same, F)
                c = (own * v0).sum(1) / np.maximum(np.linalg.norm(v0, axis=1), 1e-9)
                tilt.append(np.degrees(np.arccos(np.clip(c, -1, 1)))[kind < 5])
                # the relief's two directions against the posed sheet's own: where u and v of the sheet really run on the surface
                e1, e2 = same[F[:, 1]] - same[F[:, 0]], same[F[:, 2]] - same[F[:, 0]]
                d1, d2 = uv[F[:, 1]] - uv[F[:, 0]], uv[F[:, 2]] - uv[F[:, 0]]
                det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
                fine_ = np.abs(det) > 1e-12
                det = np.where(fine_, det, 1)[:, None]
                tu, tv = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det, (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det
                for got_, true_, bag in ((v1, tu, along[0]), (v2, tv, along[1])):
                    acc = np.zeros_like(same)
                    for j in range(3):
                        np.add.at(acc, F[fine_, j], true_[fine_] * np.abs(det[fine_]))
                    n0 = own / np.maximum(np.linalg.norm(own, axis=1, keepdims=True), 1e-9)
                    q = got_ - n0 * (got_ * n0).sum(1, keepdims=True)
                    a = acc - n0 * (acc * n0).sum(1, keepdims=True)
                    c = (q * a).sum(1) / np.maximum(np.linalg.norm(q, axis=1) * np.linalg.norm(a, axis=1), 1e-12)
                    bag.append(np.degrees(np.arccos(np.clip(c, -1, 1))))
    tilt = np.concatenate(tilt)
    print(f"{len(poses)} poses x {len(P)} points, a 1 m shell; the run did: {' '.join(did)}")
    for m, rows in err.items():
        print(f"  {m:6}" + "".join(f" | {name}: typical {np.mean([a for a, _ in r]):.2f}, worst {max(b for _, b in r):.1f} mm" for name, r in rows.items()))
    worst = max(b for r in err["maths"].values() for _, b in r)
    print("  the wire's hind flippers, worst by what it was doing: " + ", ".join(f"{k} {v:.0f}" for k, v in sorted(doing.items())) + " mm")
    print(f"  with the true spread instead of the guess from the folds the worst is {guess['flat']:.0f} mm; with the true lift instead of the guess from the look, {guess['lift']:.0f} mm")
    for name, ks in (("shell above", (0,)), ("front flippers", (1,)), ("hind flippers", (2,)), ("head above", (3,)), ("head's sides", (4,))):
        w = np.isin(kind, ks) & (s["skin"] >= 0)
        if name == "shell above":
            for nm, sk in (("shell above", 0), ("shell below", 1)):
                ww = s["skin"] == sk
                print(f"  relief's directions, {nm}: along u median {np.median(np.concatenate([a[ww] for a in along[0]])):.1f}, 95 % within {np.percentile(np.concatenate([a[ww] for a in along[0]]), 95):.1f} deg;"
                      f" along v median {np.median(np.concatenate([a[ww] for a in along[1]])):.1f}, 95 % within {np.percentile(np.concatenate([a[ww] for a in along[1]]), 95):.1f} deg")
            continue
        print(f"  relief's directions, {name}: along u median {np.median(np.concatenate([a[w] for a in along[0]])):.1f}, 95 % within {np.percentile(np.concatenate([a[w] for a in along[0]]), 95):.1f} deg;"
              f" along v median {np.median(np.concatenate([a[w] for a in along[1]])):.1f}, 95 % within {np.percentile(np.concatenate([a[w] for a in along[1]]), 95):.1f} deg")
    print(f"  normals against the posed mesh's own: median {np.median(tilt):.2f} deg, 99 % within {np.percentile(tilt, 99):.1f} deg")
    every = X.moved()
    print(f"  furthest from the mesh's glide: {far * 100:.1f} cm in this run, {every * 100:.1f} cm over every pose the record can ask for")
    print(f"  with no k, the shader against its own twin in Python (bigtank_turtle.posed): worst {slip:.1f} mm")
    print(f"  as a turtle on its own flippers (they follow its head, by up to {np.degrees(turned):.0f} degrees in this run), the shader against its twin: worst {self_swum:.1f} mm")
    ok = worst < 2.0 and slip < 2.0 and self_swum < 2.0
    print("  the shader is the film's stroke" if ok else "  THE SHADER IS NOT THE FILM'S STROKE")
    return ok


NODES = {
    "bigtank_turtle_move": (("bigtank_turtle_move",), INPUTS, "float3 V0, float3 V1, float3 V2"),
    "bigtank_turtle_skin": (("bigtank", "bigtank_turtle_skin"), f"{MC.PLACE}, float2 UV, float4 VC, {MC.TEX('ColourTex', 'NormalTex', 'SurfTex', 'GrainTex')}, float3 V0, float3 V1, float3 V2, float4 Skin, float3 LP, float4 Wet",
                            "float3 Nrm, float Rough, float Spec, float Ao, float3 Sss"),
}


def compile_all() -> bool:
    """As bigtank_move_check.compile_all, for the turtle's two: each inside a function of the shape the engine makes for a Custom node."""
    dxc = sorted(Path("/mnt/c/Program Files (x86)/Windows Kits/10/bin").glob("*/x64/dxc.exe"))[-1]
    folder = workspace() / "assets" / "big-tank" / "check"
    folder.mkdir(parents=True, exist_ok=True)
    good = True
    for name, (files, ins, outs) in NODES.items():
        body = "\n".join((MC.filled(f) if f == "bigtank" else filled(f)) for f in files)
        outs_ = ", ".join("inout " + o.strip() for o in outs.split(","))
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
        got = [o.split() for o in outs.split(",")]
        local = "".join(f"  {ty} {n} = 0;\n" for ty, n in got)
        total = " + ".join(["Node(" + ", ".join(args + [n for _, n in got]) + ")"] + [(n if ty == "float3" else f"{n}.xxx") for ty, n in got])
        f = folder / f"{name}.hlsl"
        f.write_text(f"{MC.ENGINE}{decl}float3 Node({ins}, {outs_})\n{{\n{body}\n}}\n"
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
