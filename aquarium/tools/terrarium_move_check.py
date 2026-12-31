"""Do the turtle and the frog move in Unreal exactly as the world moves them? Runs aquarium/unreal/Shaders/terrarium_turtle.hlsl (and terrarium_frog.hlsl) itself (aquarium/tools/shader_run.py: the
node's own text as C++ in single precision) on every vertex of the turtle's mesh, beside aquarium/tools/terrarium_turtle.pose() given the same record, for
poses taken from the running world (climbing, lying, swimming, walking), and the rest pose. No Unreal, no graphics card.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_move_check [seconds=90] [turtle|frog|boa|both|all]

The frog: its two numbers (the record's amp, reach; bend, crouch) over a grid from 0 to 1 and as the world's frogs had them, rounded as sent.

Prints, in millimetres on the animal's own size, the typical, 99th and worst distance between the two over every vertex and pose; and the angle between the
shader's turned normal and the normal of the posed mesh worked out afresh (the skin's normals; where the skin stretches and folds the two differ a little).
The record goes through the same rounding the world gives it (signed bytes: aquarium/service/world/base.py, signed()).
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.service.world import base
from aquarium.service.world import terrarium_turtle as TT
from aquarium.tools import scene_glb as G
from aquarium.tools import shader_run as SR
from aquarium.tools import terrarium_climbs as C
from aquarium.tools import terrarium_boa as TB
from aquarium.tools import terrarium_frog as TF
from aquarium.tools import terrarium_turtle as TU

INPUTS = {"LP": 3, "Nl": 3, "UV1": 2, "UV2": 2, "UV3": 2, "UV4": 2, "Ex": 3, "Ey": 3, "Ez": 3, "Out": 1, "Look": 2,
          **{f"{c}{j}": 3 for c in "ATP" for j in range(4)}, "Spread": 4}


def mesh():
    """The turtle as the export writes it: its POSITION (the rest pose), its uv sets, its normals."""
    m = TU.build()
    P = TU.pose(m, **TU.stance(**TU.REST))
    rigid = m["kind"] == TU.SHELL
    p = np.where(rigid[:, None], 0, m["p"])
    part = np.select([rigid, m["kind"] == TU.LEG, m["kind"] == TU.NECK], [0, 1 + m["leg"], 5], 6).astype(float)
    return m, P, {"UV1": p[:, :2], "UV2": np.stack([p[:, 2], part], 1), "UV3": m["anchor"][:, :2], "UV4": np.stack([m["anchor"][:, 2], m["stay"]], 1)}, G.smooth(P, m["faces"])


def records(seconds):
    """(x, spread, R, L) of every turtle every 6 s of the climbs harness (turtles only), rounded as sent; and the rest and swimming poses by hand."""
    w = C.turtles(2)
    out = []
    for k in range(int(seconds * 60)):
        w.tick()
        if k % 360 == 180:
            s, R, L = w.s, w.swim.R, w.L[:, None, None]
            f = w.frame()
            feet = (w.ankle - TT.REC_HIP[None] * L) / (1.25 * TT.REC_LEG[None, :, None] * L)
            x = np.column_stack([f["out"], f["look"] / 1.2, feet.reshape(w.n, 12), w.toe.reshape(w.n, 12), w.palm.reshape(w.n, 12), w.wet, w.lids])
            for i in range(w.n):
                out.append((base.signed(x[i]) / 127, base.signed(s["spread"][i]) / 127, R[i].copy(), float(w.L[i]), w.doing[i]))
    for name in ("REST", "SWIM"):
        q = TU.stance(**getattr(TU, name))
        x = np.concatenate([[q["out"]], np.asarray(q["look"]) / 1.2, ((q["ankle"] - TT.REC_HIP) / (1.25 * TT.REC_LEG[:, None])).ravel(), q["toe"].ravel(), q["palm"].ravel(), [0, 0]])
        out.append((base.signed(x) / 127, base.signed(q["spread"]) / 127, np.eye(3), .33, name.lower()))
    return out


def check(seconds=90.0) -> bool:
    m, P, uv, N = mesh()
    f = SR.compiled(SR.text("terrarium_turtle", **TU.shader_numbers()), INPUTS, {"Nrm": 3})
    rng = np.random.default_rng(1)
    gaps, tilts, words = [], [], []
    for x, spread, R, L, word in records(seconds):
        turn, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        if np.linalg.det(turn) < 0:
            turn[:, 0] *= -1
        W = turn @ R                                                         # the body's axes in some world (columns right, up, tail); Unreal's world: z up
        ue = lambda v: np.stack([-v[..., 2], v[..., 0], v[..., 1]], -1)      # noqa: E731  (body or world frame, y up -> Unreal's, z up)
        right, up, tail = (ue(W[:, c]) for c in range(3))
        Ex, Ey, Ez = -tail * L, right * L, up * L                           # nose, right, top: as long as its scale
        world_up = np.array([0.0, 0, 1])
        up_body = np.array([right @ world_up, up @ world_up, tail @ world_up])
        q = TU.of_record(x, spread, np.eye(3), L)
        q["up"] = up_body
        true = TU.pose(m, **q)
        Nw = N @ np.stack([right, up, tail])                                 # rest normals in the world
        got = f(LP=ue(P) * 100, Nl=Nw, **uv, Ex=Ex, Ey=Ey, Ez=Ez, Out=x[0], Look=x[1:3],
                **{f"A{j}": x[3 + 3 * j:6 + 3 * j] for j in range(4)}, **{f"T{j}": x[15 + 3 * j:18 + 3 * j] for j in range(4)},
                **{f"P{j}": x[27 + 3 * j:30 + 3 * j] for j in range(4)}, Spread=spread)
        off = got["return"]
        d = np.stack([off @ Ey, off @ Ez, -(off @ Ex)], 1) / (100 * L * L)  # back into the body's frame, shell lengths
        gaps.append(np.linalg.norm(P + d - true, axis=1) * L * 1000)
        fresh = G.smooth(true, m["faces"]) @ np.stack([right, up, tail])
        tilts.append(np.degrees(np.arccos(np.clip((got["Nrm"] * fresh).sum(1) / np.linalg.norm(got["Nrm"], axis=1) / np.linalg.norm(fresh, axis=1), -1, 1))))
        words.append(word)
    g, t = np.concatenate(gaps), np.concatenate(tilts)
    worst = [max(a.max() for a, w in zip(gaps, words) if w == k) for k in sorted(set(words))]
    print(f"place: {len(gaps)} poses x {len(P)} vertices: typical {np.mean(g):.4f} mm, 99 in 100 under {np.percentile(g, 99):.4f} mm, worst {g.max():.3f} mm "
          f"(worst by what it was doing: {dict(zip(sorted(set(words)), np.round(worst, 3)))})")
    print(f"normal against the posed mesh's own: median {np.median(t):.2f} deg, 95 in 100 under {np.percentile(t, 95):.1f}, 99 under {np.percentile(t, 99):.1f}")
    return g.max() < 1.0


FROG_IN = {"LP": 3, "Nl": 3, "UV0": 2, "UV1": 2, "UV2": 2, "UV3": 2, "Ex": 3, "Ey": 3, "Ez": 3, "Reach": 1, "Crouch": 1}


def frog_numbers() -> dict:
    return {"TILT": TF.TILT, "GROUND": TF.GROUND, "THIGH": TF.THIGH, "SHANK": TF.SHANK, "FOOT": TF.FOOT, "UPPER": TF.UPPER, "FORE": TF.FORE}


def frog_poses(seconds) -> list:
    """(reach, crouch) on a grid, and as the world's frogs had them every half second (the world of seed 2), rounded as the record sends them."""
    out = [(a, b) for a in np.linspace(0, 1, 6) for b in np.linspace(0, 1, 5)]
    from aquarium.service import panes
    from aquarium.service.world.terrarium import World
    from aquarium.tools.terrarium_engine import the_panes
    w = World(None, 2, panes.as_views(the_panes()))
    for k in range(int(seconds * 60)):
        w.step()
        if k % 30 == 0:
            out += list(zip(w.frogs.reach, w.frogs.crouch))
    return [(round(float(np.clip(a, 0, 1)) * 255) / 255, base.signed(np.array([b]))[0] / 127) for a, b in out]


def check_frog(seconds=30.0) -> bool:
    m = TF.build()
    P = TF.pose(m)
    uv = {"UV0": m["bone"].astype(float), "UV1": np.stack([m["share"], m["eye"]], 1), "UV2": m["p"][:, :2], "UV3": np.stack([m["p"][:, 2], 0 * m["share"]], 1)}
    N = G.smooth(P, m["faces"])
    f = SR.compiled(SR.text("terrarium_frog", **frog_numbers()), FROG_IN, {"Nrm": 3})
    rng = np.random.default_rng(2)
    ue = lambda v: np.stack([-v[..., 2], v[..., 0], v[..., 1]], -1)          # noqa: E731
    gaps, tilts = [], []
    L = .045
    for reach, crouch in frog_poses(seconds):
        W, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        if np.linalg.det(W) < 0:
            W[:, 0] *= -1
        right, up, tail = (ue(W[:, c]) for c in range(3))
        Ex, Ey, Ez = -tail * L, right * L, up * L
        true = TF.pose(m, reach, crouch)
        got = f(LP=ue(P) * 100, Nl=N @ np.stack([right, up, tail]), **uv, Ex=Ex, Ey=Ey, Ez=Ez, Reach=reach, Crouch=crouch)
        off = got["return"]
        d = np.stack([off @ Ey, off @ Ez, -(off @ Ex)], 1) / (100 * L * L)
        gaps.append(np.linalg.norm(P + d - true, axis=1) * L * 1000)
        fresh = G.smooth(true, m["faces"]) @ np.stack([right, up, tail])
        tilts.append(np.degrees(np.arccos(np.clip((got["Nrm"] * fresh).sum(1) / np.linalg.norm(got["Nrm"], axis=1) / np.linalg.norm(fresh, axis=1), -1, 1))))
    g, t = np.concatenate(gaps), np.concatenate(tilts)
    print(f"frog place: {len(gaps)} poses x {len(P)} vertices, {L * 100:.1f} cm long: typical {np.mean(g):.4f} mm, 99 in 100 under {np.percentile(g, 99):.4f} mm, worst {g.max():.4f} mm")
    print(f"frog normal against the posed mesh's own: median {np.median(t):.2f} deg, 95 in 100 under {np.percentile(t, 95):.1f}, 99 under {np.percentile(t, 99):.1f}")
    return g.max() < .2


BOA_IN = {"LP": 3, "Nl": 3, "UV1": 2, "UV2": 2, "Ex": 3, "Ey": 3, "Ez": 3, "WP": 3, "Old": 1}
UE = lambda v: np.stack([-v[..., 2], v[..., 0], v[..., 1]], -1)             # noqa: E731  a scene's place or way (y up) in Unreal's axes (z up)


def boa_still():
    """The boa as exported (terrarium_export.boa): its mesh's places and normals, and the head's axes it was made with."""
    m = TB.build()
    line, thick, at, axes = TB.still()
    P = TB.pose(m, line, thick, at, axes)
    head = m["kind"] > 0
    uv = {"UV1": m["p"][:, :2], "UV2": np.stack([np.where(head, m["p"][:, 2], 0), m["kind"]], 1)}
    return m, P, uv, G.smooth(P, m["faces"]), axes


def boa_numbers(axes) -> dict:
    h = TB.HEAD
    w, t, b = (float(TB._h[k](TB.NAPE)) for k in "wtb")
    return {"N": 64, "HEAD": 100 * h, "NAPE": TB.NAPE, "NAPE_W": 100 * w * h, "NAPE_H": 100 * (t - b) / 2 * h, "NAPE_MID": 100 * (t + b) / 2 * h,
            "SR0": tuple(axes[:, 0]), "SR1": tuple(axes[:, 1]), "SR2": tuple(axes[:, 2])}


def boa_moments(seconds) -> list:
    """(line, thick, at, axes) of the world's boa, every 5 s, by day and at dusk (night .6), in the world's metres."""
    from aquarium.service import panes
    from aquarium.service.world.terrarium import World
    from aquarium.tools.terrarium_engine import the_panes
    out = []
    for night in (0.0, 0.6):
        w = World(None, 2, panes.as_views(the_panes()), night=night)
        for k in range(int(seconds * 60)):
            w.step()
            if k % 300 == 0:
                out.append((*w.boa.line(64), *w.boa.head()))
    return out


def check_boa(seconds=30.0) -> bool:
    m, P, uv, N, still_axes = boa_still()
    f = SR.compiled(SR.text("terrarium_boa", **boa_numbers(still_axes)), BOA_IN, {"Nrm": 3}, textures=["Points"])
    gaps, tilts = [], []
    L = .055
    for line, thick, at, axes in boa_moments(seconds):
        line32 = np.asarray(line, np.float32).astype(float)                # the plug-in's points are floats
        tex = np.zeros((160, 64, 4))
        tex[0, :, :3], tex[0, :, 3] = UE(line32) * 100, np.asarray(thick) * 100
        right, up, tail = (UE(axes[:, c]) for c in range(3))
        Ex, Ey, Ez = -tail * L, right * L, up * L
        home = UE(np.asarray(at)) * 100
        LP = UE(P) * 100                                                    # the mesh as made, cm (Unreal's import of the glb)
        WP = home + LP[:, :1] * Ex + LP[:, 1:2] * Ey + LP[:, 2:3] * Ez
        Nw = (N @ np.stack([right, up, tail]))
        true = TB.pose(m, line32, thick, at, axes)
        got = f(LP=LP, Nl=Nw, **uv, Ex=Ex, Ey=Ey, Ez=Ez, WP=WP, Old=0.0, Points=(tex, "clamp"))
        gaps.append(np.linalg.norm((WP + got["return"]) / 100 - UE(true), axis=1) * 1000)
        fresh = UE(G.smooth(true, m["faces"]))
        tilts.append(np.degrees(np.arccos(np.clip((got["Nrm"] * fresh).sum(1) / np.linalg.norm(got["Nrm"], axis=1) / np.linalg.norm(fresh, axis=1), -1, 1))))
    g, t = np.concatenate(gaps), np.concatenate(tilts)
    print(f"boa place: {len(gaps)} moments x {len(P)} vertices: typical {np.mean(g):.4f} mm, 99 in 100 under {np.percentile(g, 99):.4f} mm, worst {g.max():.4f} mm")
    print(f"boa normal against the posed mesh's own: median {np.median(t):.2f} deg, 95 in 100 under {np.percentile(t, 95):.1f}, 99 under {np.percentile(t, 99):.1f}")
    return g.max() < 1.0


if __name__ == "__main__":
    secs, which = float(sys.argv[1]) if len(sys.argv) > 1 else 90.0, sys.argv[2] if len(sys.argv) > 2 else "both"
    ok = True
    if which in ("turtle", "both", "all"):
        ok &= check(secs)
    if which in ("frog", "both", "all"):
        ok &= check_frog(min(secs, 30.0))
    if which in ("boa", "all"):
        ok &= check_boa(min(secs, 30.0))
    sys.exit(0 if ok else 1)
