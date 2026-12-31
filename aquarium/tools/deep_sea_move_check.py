"""Do the deep sea's animals move in Unreal as they do in the films? Each move shader (Shaders/deep_sea_*_move.hlsl) run on the processor as C++ in single
precision (shader_run.py) on every vertex of its real mesh, beside the Python that the films draw with: deep_sea_angler.posed (the anglerfish, from the
world's record through deep_sea_angler.pose), deep_sea_meshes.comb_place and strand_place. Worst and typical distance in millimetres at the animal's
largest size; the mesh's numbers as Unreal keeps them (colours in bytes, coordinates in single precision, as aq_scene.bring sets: "as kept"), and exactly.

    aquarium/tools/builder_cpu.sh python -W ignore -m aquarium.tools.deep_sea_move_check [angler comb strings]
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.service.world import deep_sea_angler as AW
from aquarium.tools import deep_sea_angler as A
from aquarium.tools import deep_sea_export as E
from aquarium.tools import deep_sea_meshes as MS
from aquarium.tools.shader_run import compiled, far, text

ue = lambda q: np.stack([-q[..., 2], q[..., 0], q[..., 1]], -1)           # noqa: E731  the scene's (and a mesh's glTF) axes -> Unreal's
back = lambda q: np.stack([q[..., 1], q[..., 2], -q[..., 0]], -1)         # noqa: E731
RNG = np.random.default_rng(7)


def turn():
    q, _ = np.linalg.qr(RNG.normal(size=(3, 3)))
    return q * (1 if np.linalg.det(q) > 0 else -1)


def axes(R, scale):
    """The instance's axes in Unreal, as long as its scale, from its axes R in the scene (columns right, up, tail): X the nose, Y right, Z up."""
    return ue(-R[:, 2]) * scale, ue(R[:, 0]) * scale, ue(R[:, 1]) * scale


def kept(uv, colour, exact):
    if exact:
        return uv, colour
    return [np.asarray(u, np.float32) for u in uv], np.rint(np.clip(colour, 0, 1) * 255) / 255       # whole-precision coordinates: aq_scene's bring() sets them


def angler(exact=False):
    f = A.angler()
    a = E.angler_attributes(f)
    uv, col = kept(a["uv"], a["colour"], exact)
    LP, N0 = ue(a["P"]) * 100, ue(a["N"])
    code = text("deep_sea_angler_move", **E.numbers()["angler"])
    run = compiled(code, {"LP": 3, "N0": 3, "UV1": 2, "UV2": 2, "UV3": 2, "VC": 4, "Phase": 1, "Amp": 1, "Bend": 1, "K": 3, "XA": 4, "XB": 4, "XC": 4, "XD": 4, "XE": 2,
                          "Ex": 3, "Ey": 3, "Ez": 3}, {"Nrm": 3})
    L = .60
    R = turn()
    Ex, Ey, Ez = axes(R, L)
    home = RNG.normal(size=3) * 100
    fish = dict(f)
    fish["jaw"] = col[:, 1]                                                                       # the jaw's share as the engine has it
    worst, typical, by = 0.0, [], {}
    poses = [(0.0, 0.0, 0.0, (-1, -1, -1), np.zeros(18))]
    for i in range(10):
        x = np.r_[RNG.uniform(-.8, .8, 4), RNG.normal(size=4), RNG.uniform(0, 1, 2), RNG.uniform(-.35, .35), RNG.uniform(-.6, .6, 2), RNG.uniform(-1, 1, 3), RNG.uniform(0, 1), 0]
        poses.append((RNG.uniform(0, 1), RNG.uniform(0, 1.1), RNG.uniform(-1, 1), RNG.uniform(-1, 1, 3), x))
    for phase, amp, bend, k, x in poses:
        x = np.asarray(x, float)
        jaw = E.JAW[0] + x[16] * (E.JAW[1] - E.JAW[0])
        true = A.posed(fish, AW.pose(phase, amp, bend, np.asarray(k, float), x), 0, jaw)
        want = home + (ue(true) * 100 / E.FULL) @ np.stack([Ex, Ey, Ez])
        rest = home + LP @ np.stack([Ex, Ey, Ez])
        got = run(LP=LP, N0=N0, UV1=uv[1], UV2=uv[2], UV3=uv[3], VC=col, Phase=phase, Amp=amp, Bend=bend, K=k, XA=x[0:4], XB=x[4:8], XC=x[8:12], XD=x[12:16], XE=x[16:18],
                  Ex=Ex, Ey=Ey, Ez=Ez)
        d = np.linalg.norm(rest + got["return"] - want, axis=1) * 10                                 # cm -> mm
        worst, typical = max(worst, d.max()), typical + [d.mean()]
        for p in range(8):
            on = f["part"] == p
            by[p] = max(by.get(p, 0.0), float(d[on].max()))
    names = ("body", "tail fan", "back fan", "belly fan", "right side fin", "left side fin", "rod", "lure")
    print(f"angler ({'exact' if exact else 'as kept'}), {len(poses)} poses x {len(LP)} vertices, at {L} m: worst {worst:.3f} mm, typical {np.mean(typical):.4f} mm; worst by part:",
          ", ".join(f"{names[p]} {v:.3f}" for p, v in by.items()))
    return worst


def comb(exact=False):
    m = MS.comb_mesh()
    a = E.comb_attributes()
    uv, col = kept(a["uv"], a["colour"], exact)
    LP = ue(m["P"]) * 100
    run = compiled(text("deep_sea_comb_move", **E.numbers()["comb"]), {"LP": 3, "UV1": 2, "UV2": 2, "VC": 4, "Lobes": 1, "Ex": 3, "Ey": 3, "Ez": 3, "WP": 3, "Eye": 3, "Dots": 1},
                   {"Nrm": 3, "Part": 1})
    L = .16
    Ex, Ey, Ez = axes(turn(), L)
    home = RNG.normal(size=3) * 100
    worst = 0.0
    shell = m["part"] < 2
    for lobes in (0.0, .3, .7, 1.0):
        rest = home + LP @ np.stack([Ex, Ey, Ez])
        want = home + (ue(MS.comb_place(m, lobes)) * 100) @ np.stack([Ex, Ey, Ez])
        got = run(LP=LP, UV1=uv[1], UV2=uv[2], VC=col, Lobes=lobes, Ex=Ex, Ey=Ey, Ez=Ez, WP=rest, Eye=(0, 0, 0), Dots=1.0)
        d = np.linalg.norm(rest + got["return"] - want, axis=1)[shell] * 10
        worst = max(worst, d.max())
        dots = np.linalg.norm((rest + got["return"] - want)[~shell], axis=1)                       # a dot: its corner turned to the eye, about its middle
        ok = np.allclose(dots, MS.DOT_HALF * 100 * L * np.sqrt(2), rtol=1e-3)
    print(f"comb ({'exact' if exact else 'as kept'}), 4 openings x {shell.sum()} vertices, at {L} m: worst {worst:.4f} mm; gut dots their size: {ok}")
    return worst


def strings(exact=False):
    out = 0.0
    for name in E.STRINGS:
        a = E.string_attributes(name)
        m = a["mesh"]
        uv, col = kept(a["uv"], a["colour"], exact)
        nums = E.numbers()[name]
        run = compiled(text("deep_sea_strand_move", **nums), {"Row": 1, "Old": 1, "UV0": 2, "UV1": 2, "UV2": 2, "UV3": 2, "VC": 4, "Ex": 3, "Ey": 3, "Ez": 3, "WP": 3, "LP": 3,
                                                               "Eye": 3, "Ribbon": 1}, {"Nrm": 3, "Part": 1}, textures=["Points"])
        n = m["n"]
        long = max(MS.ROWS[name]["length_range"])
        worst = 0.0
        for which in (0, 1):
            step = RNG.normal(size=(n, 3)) * .3 + [1, -.3 if name == "rope" else -1.5, .2]
            step = np.cumsum(step, 0)
            step = np.gradient(step, axis=0)
            step /= np.linalg.norm(step, axis=1, keepdims=True)
            P = RNG.normal(size=3) + np.vstack([np.zeros(3), np.cumsum(step[1:], 0) * long / (n - 1)])
            w = RNG.uniform(0, 100, n)
            R, scale = turn(), RNG.uniform(.8, 1.3)
            Ex, Ey, Ez = axes(R, scale)
            home = ue(P[0]) * 100
            tex = np.zeros((160, 300, 4), np.float32)
            row, first = (which, 0) if nums["ROWFIX"] < 0 else (nums["ROWFIX"], nums["STRIDE"] * which)
            tex[row, first:first + n, :3] = ue(P - P[0]) * 100
            tex[row, first:first + n, 3] = w
            eye = np.array([.3, .1, 2.5])
            LP = ue(m["P"]) * 100
            WP = home + LP @ np.stack([Ex, Ey, Ez])
            want = ue(MS.strand_place(m, P, w, R, scale, eye)) * 100
            got = run(Row=which, Old=0.0, UV0=uv[0], UV1=uv[1], UV2=uv[2], UV3=uv[3], VC=col, Ex=Ex, Ey=Ey, Ez=Ez, WP=WP, LP=LP, Eye=ue(eye) * 100, Ribbon=1.0, Points=(tex, "clamp"))
            d = np.linalg.norm(WP + got["return"] - want, axis=1) * 10
            worst = max(worst, d.max())
            parts = ", ".join(f"{p} {d[m['part'] == p].max():.3f}" for p in range(4))
        print(f"{name} ({'exact' if exact else 'as kept'}), 2 shapes x {len(m['t'])} vertices: worst {worst:.3f} mm (last shape by part, stem bell leaf thread: {parts})")
        out = max(out, worst)
    return out


def main():
    a = sys.argv[1:] or ["angler", "comb", "strings"]
    for word in a:
        for exact in (True, False):
            {"angler": angler, "comb": comb, "strings": strings}[word](exact)


if __name__ == "__main__":
    main()
