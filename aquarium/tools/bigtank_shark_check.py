"""Do the sharks swim in Unreal as they do in the films? Runs aquarium/unreal/Shaders/bigtank_shark_move.hlsl itself, compiled here as C++ in
single precision (as bigtank_move_check.py does the manta's), beside bigtank_shark.swim(); says how far any point moves (the material's movement
limit); gives both shark shaders to Microsoft's HLSL compiler with stand-ins for what the engine supplies; and reads the exported sheets where
the skin's bands join on the animal (`seam`: after bigtank_export_shark). No Unreal, no graphics card.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_shark_check [move] [compile] [seam]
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
                           f"{C.PLACE}, float2 UV, float2 Kind, float4 VC, {C.TEX('ColourTex', 'NormalTex', 'SurfTex', 'GrainTex', 'WearTex')}, float3 V0, float3 V1, float3 V2, float4 Skin, float3 LP, float4 Detail, float4 Wet, float4 Sheen, float3 Up, float4 Wear, float Seed",
                           "float3 Nrm, float Rough, float Spec, float Ao, float Metal, float3 Glow"),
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


def _copies(a):
    """A sheet and its smaller copies, each half the last (what a graphics card keeps of a texture)."""
    out = [a]
    while min(out[-1].shape[:2]) > 1:
        a = out[-1]
        out.append(.25 * (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]))
    return out


def _read(copies, uv, level):
    """As a sampler reads: between the four texels round the place, and between the two copies either side of `level`."""
    level = np.clip(np.broadcast_to(np.asarray(level, float), (len(uv),)), 0, len(copies) - 1)
    out = np.zeros((len(uv), copies[0].shape[2]))
    for k in np.unique(np.floor(level).astype(int)):
        m = np.floor(level).astype(int) == k
        f = (level[m] - k)[:, None]
        out[m] = _at(copies, k, uv, m) * (1 - f) + _at(copies, min(k + 1, len(copies) - 1), uv, m) * f
    return out


def _at(copies, k, uv, m):
    h, w = copies[k].shape[:2]
    x, y = np.clip(uv[m, 0] * w - .5, 0, w - 1), np.clip(uv[m, 1] * h - .5, 0, h - 1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    x1, y1, fx, fy = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1), (x - x0)[:, None], (y - y0)[:, None]
    a = copies[k]
    return (a[y0, x0] * (1 - fx) + a[y0, x1] * fx) * (1 - fy) + (a[y1, x0] * (1 - fx) + a[y1, x1] * fx) * fy


def given(step_uv, even):
    """bigtank_shark_skin.hlsl's rule for the sheet's step from one point of the screen to the next: the screen's own, unless it is more than
    eight times what unbroken skin makes here (`even`, from the smaller of the pixel's two steps), and then that. Lengths, in the sheet's widths."""
    return np.where(step_uv > 8 * even, even, step_uv)


def seam() -> bool:
    """Where the skin's bands join on the animal, read from the exported sheets (run bigtank_export_shark first).
    1. The maps: either side of each join, and against the next point in from it, at the sheet's first six sizes. A fault of the sheet (a gutter
       bled into, a band's edge off its map) shows here as a step much larger than the skin's own change. At the small sizes (a sixteenth and
       less: the animal under 250 points of the screen long) the snout's tip and the tail's stalk do differ, because there the body is narrower
       than the texels being averaged and each band's unused margin (its outline's colours carried outwards) comes in.
    2. The sampler: a point of the screen on one side of a join whose neighbour is on the other. Left to itself it takes the jump on the sheet for
       distance and reads a copy that small (the fault of the first Unreal still: the sheet's average colour); given its steps by the shader's
       rule it reads what unbroken skin reads. Also for skin beside a fin or an eye, which are not on the sheet."""
    from PIL import Image

    from aquarium.tools.assets_gltf import linear_to_srgb, srgb_to_linear
    from aquarium.tools.bigtank_export import OUT
    ok = True
    for kind, name in X.NAME.items():
        px, low = X.SHEET[kind], name.lower()
        sheets = {}
        for part in ("colour", "normal", "surf"):
            a = np.asarray(Image.open(OUT / f"bigtank_{low}_{part}.png").convert("RGB"), np.float32) / 255
            if a.shape[0] != px:
                raise SystemExit(f"{kind}: the {part} sheet is {a.shape[0]} across, the export says {px}: run bigtank_export_shark")
            sheets[part] = _copies(srgb_to_linear(a) if part == "colour" else a)
        seen = lambda part, v: linear_to_srgb(np.clip(v, 0, 1)) if part == "colour" else v       # steps are told as the screen shows them
        s = S.shape(kind, X.ROWS, X.ROUND)
        P, skin, flat, F = s["points"], s["skin"], s["flat"], s["faces"]
        uv = X.sheet_uv(flat, skin, px)
        body = np.where(skin >= 0)[0]
        _, same = np.unique(np.round(P[body], 6), axis=0, return_inverse=True)
        order = np.argsort(same.ravel(), kind="stable")
        a, b = body[order[:-1]], body[order[1:]]
        pair = (same.ravel()[order[:-1]] == same.ravel()[order[1:]]) & (skin[a] != skin[b])
        a, b = a[pair], b[pair]
        # the next point in from the join, on the same slice of the body
        edges = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]], F[:, [1, 0]], F[:, [2, 1]], F[:, [0, 2]]])
        on = np.zeros(len(P), bool)
        on[a] = on[b] = True
        e = edges[on[edges[:, 0]] & ~on[edges[:, 1]] & (np.abs(flat[edges[:, 0], 1] - flat[edges[:, 1], 1]) < 1e-9)]
        inner = np.full(len(P), -1)
        inner[e[:, 0]] = e[:, 1]
        keep = (inner[a] >= 0) & (inner[b] >= 0)
        a, b = a[keep], b[keep]
        w, g, band = X.bands(px)
        v = uv[np.r_[a, b], 1] * px % band
        print(f"{kind}, sheet {px}: {len(a)} places along the joins; they lie {min(v.min(), (band - v).min()):.0f} texels or more inside their bands (gutter {g})")
        # the normal sheet's second number is the slope across its own map (up the flank, or over the belly and the back): only the first,
        # the slope along the body, means the same either side of a join
        worst = 0.0
        for part, copies in sheets.items():
            cut = (lambda q: q[:, :1]) if part == "normal" else (lambda q: q)
            step = lambda i, j, q: np.abs(cut(seen(part, _read(copies, uv[i], q))) - cut(seen(part, _read(copies, uv[j], q)))).max(1)
            full, near, far = step(a, b, 0), max(step(a, b, q).max() for q in (0, 1, 2)), max(step(a, b, q).max() for q in (3, 4, 5))
            own = max(step(i, inner[i], 0).max() for i in (a, b))
            where = np.unique(np.round(P[a[np.maximum(step(a, b, 1), step(a, b, 4)) > .08], 2] + S.PIVOT, 2))
            worst = max(worst, float(np.percentile(full, 99)) if part == "colour" else 0.0)
            print(f"  {part}{' (slope along)' if part == 'normal' else ''}: either side of a join at full size: typical {np.median(full):.3f}, 99 % within "
                  f"{np.percentile(full, 99):.3f}, largest {full.max():.3f} (a join against the next point in: {own:.3f}); largest at sizes 0-2 {near:.3f}, "
                  f"at sizes 3-5 {far:.3f}" + (f" (over 0.08 only at {', '.join('%g' % v for v in where[:8])} of the length)" if len(where) else ""))
        # the sampler, at one and at four texels to a point of the screen
        colour = sheets["colour"]
        for t in (1.0, 4.0):
            even = t / px
            jump = np.linalg.norm(uv[b] - uv[a], axis=1) + even            # the neighbour on the screen is over the join
            true = seen("colour", _read(colour, uv[a], np.log2(t)))
            alone = seen("colour", _read(colour, uv[a], np.log2(jump * px)))
            ruled = seen("colour", _read(colour, uv[a], np.log2(given(jump, even) * px)))
            off = np.full(len(a), np.linalg.norm(uv[a] - (.5, .999), axis=1).min() + even)      # beside a fin: the plain parts' one place
            fin = seen("colour", _read(colour, uv[a], np.log2(given(off, even) * px)))
            ok &= float(np.abs(ruled - true).max()) < .004 and float(np.abs(fin - true).max()) < .004
            print(f"  the sampler at {t:g} texels to a point: smallest jump at a join {jump.min() * px:.0f} texels (the rule takes over above {8 * t:g}); "
                  f"left to itself, off by typically {np.median(np.abs(alone - true).max(1)):.3f}, at most {np.abs(alone - true).max():.3f}; "
                  f"with its steps given {np.abs(ruled - true).max():.3f}; beside a fin {np.abs(fin - true).max():.3f}")
        good = worst < .03                                                  # the colour, at 99 in 100 places (the snout's very tip is shut in the
                                                                            # mesh and not on the maps: its last centimetre or two does step)
        print(f"  -> the maps {'agree' if good else 'DO NOT agree'} across the joins" + ("" if ok else "; the rule does NOT hold"))
        ok &= good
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
    sys.exit(0 if all([f() for n, f in (("move", move), ("compile", compile_all), ("seam", seam)) if n in todo]) else 1)
