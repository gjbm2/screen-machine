"""The move shader with the two steering twists (aquarium/handover/wip/manta-swim/), run as C++ beside bigtank_manta.stroke()."""
import ctypes, os, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
os.environ["BIGTANK_SHADERS"] = sys.argv[1]
from aquarium.tools import bigtank_move_check as C, bigtank_manta as M
body = C.filled("bigtank_manta_move")
code = C.SHIM + """
static float3 vertex(float3 LP, float3 Nl, float2 Line, float3 Ex, float3 Ey, float3 Ez, float Phase, float Amp, float Bend, float Held,
                     float TailX, float TailY, float PitchTrim, float RollTrim, float3 &V0, float3 &V1, float3 &V2) {
""" + body + """
}
extern "C" void run(int n, const float *lp, const float *nl, const float *line, const float *ax, const float *k, float *out) {
    float3 X(ax[0], ax[1], ax[2]), Y(ax[3], ax[4], ax[5]), Z(ax[6], ax[7], ax[8]);
    for (int i = 0; i < n; i++) {
        float3 a, b, c, o = vertex(float3(lp[3*i], lp[3*i+1], lp[3*i+2]), float3(nl[3*i], nl[3*i+1], nl[3*i+2]), float2(line[2*i], line[2*i+1]),
                                   X, Y, Z, k[0], k[1], k[2], k[3], k[4], k[5], k[6], k[7], a, b, c);
        float v[12] = {o.x, o.y, o.z, a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z};
        for (int j = 0; j < 12; j++) out[12 * i + j] = v[j];
    }
}
"""
SPAN = 3.0
P = M.shape(121, 40)["points"]
a = np.minimum(np.abs(P[:, 0]), M.HALF)
line = np.stack([M.LEAD(a) * .65 + M.TRAIL(a) * .35 - M.CENTRE, M.LEAD(a, 1) * .65 + M.TRAIL(a, 1) * .35], -1)
rng = np.random.default_rng(1)
rest = rng.normal(size=P.shape); rest /= np.linalg.norm(rest, axis=1, keepdims=True)
turn, _ = np.linalg.qr(rng.normal(size=(3, 3)))
if np.linalg.det(turn) < 0: turn[:, 0] *= -1
axes = turn * SPAN
ue = lambda q: np.stack([-q[..., 2], q[..., 0], q[..., 1]], -1)
f32 = lambda q: np.ascontiguousarray(q, np.float32)
ptr = lambda q: q.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
LP, Nl, Li, Ax = f32(ue(P) * 100 / (2 * M.HALF)), f32(ue(rest) @ turn.T), f32(line), f32(axes.T)
bl = SPAN / (2 * M.HALF); worst, typical, tilt = 0.0, [], []
inner = (np.abs(P[:, 0]) < M.HALF * .985) & (np.abs(P[:, 0]) > 1e-3) & (np.abs(np.abs(P[:, 0]) / M.HALF - M.ROOT) > .02)
with tempfile.TemporaryDirectory() as d:
    src, so = Path(d) / "move.cpp", Path(d) / "move.so"; src.write_text(code)
    subprocess.run(["g++", "-O1", "-fsingle-precision-constant", "-shared", "-fPIC", "-w", str(src), "-o", str(so)], check=True)
    run = ctypes.CDLL(str(so)).run
    for phase in np.linspace(0, 1, 12, False) + .013:
        for amp, bend, held, tx, ty, pt, rt in ((1, 0, 0, 0, 0, 0, 0), (1.3, .87, 0, .35, 0, .3, -.2), (1.1, -.6, .35, -.2, .3, -.4, .4), (.8, 0, .8, 0, -.76, .5, 0), (1, 0, 1, .54, .54, -.25, .5)):
            out = np.empty((len(P), 12), np.float32)
            run(len(P), ptr(LP), ptr(Nl), ptr(Li), ptr(Ax), ptr(f32([phase, amp, bend, held, tx, ty, pt, rt])), ptr(out))
            now = lambda q: M.tail(M.stroke(q, phase, amp + .3 * bend, amp - .3 * bend, held, pitch_trim=pt, roll_trim=rt), q, (tx, ty))
            true = now(P)
            got = P + (out[:, :3] @ turn / SPAN)[:, [1, 2, 0]] * [1, 1, -1] * (2 * M.HALF / 100)
            e = np.linalg.norm(got - true, axis=1) * bl * 1000
            worst = max(worst, e.max()); typical.append(e.mean())
            h, J = 2e-3, []
            for k in range(3):
                s = np.zeros(3); s[k] = h; J.append((now(P + s) - now(P - s)) / (2 * h))
            want = rest[:, :1] * np.cross(J[1], J[2]) + rest[:, 1:2] * np.cross(J[2], J[0]) + rest[:, 2:] * np.cross(J[0], J[1])
            have = (out[:, 3:6] @ turn)[:, [1, 2, 0]] * [1, 1, -1]
            c = (want * have).sum(1) / np.linalg.norm(want, axis=1) / np.linalg.norm(have, axis=1)
            tilt.append(np.degrees(np.arccos(np.clip(c, -1, 1)))[inner])
tilt = np.concatenate(tilt)
print("with steering twists: place typical %.3f mm, worst %.2f mm on a 3 m manta; normal median %.3f deg, 99%% within %.2f, worst %.1f" % (np.mean(typical), worst, np.median(tilt), np.percentile(tilt, 99), tilt.max()))
