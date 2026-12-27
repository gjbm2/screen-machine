"""Does the penguin move in Unreal as it does in the world? aquarium/unreal/Shaders/penguins_move.hlsl is run here as its own text (shader_run), on every point
of the mesh as it is exported (penguins_bird.Bird and its data()), from the WIRE: the record's bytes as the plug-in gets them. Beside it, two Pythons:
  same numbers   Bird.posed from those very bytes (penguins_motion.sent): is the shader's maths the Python's? (float32 against float64)
  the world      Bird.posed from the world's own pose before it was packed: the shader and the bytes together, what a viewer would see
The worst distance over the frames, in millimetres on the 65 cm bird, is the answer; and the normal, in degrees, against the posed mesh's own.
The previous frame: every input of the movement in the material is a pair of this frame's and the last frame's numbers (aq_scene's g.record, g.extra), so the
engine works out where each point was by the same text; nothing in it reads a clock.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_move_check [--seed 2] [--at 60] [--seconds 1.5] [--every 3] [--level 0]
"""
from __future__ import annotations

import argparse

import numpy as np

from aquarium.service.world import penguins_body as BODY
from aquarium.tools import penguins_bird as PB
from aquarium.tools import penguins_motion as M
from aquarium.tools import scene_glb as G
from aquarium.tools.shader_run import compiled, far, text, turned

INPUTS = {"LP": 3, "Nw": 3, "Part": 2, "More": 2, "VC": 4, "Ex": 3, "Ey": 3, "Ez": 3, "Bend": 1, "K": 3, "WL": 4, "WR": 4, "T7": 2, "Legs": 4, "Far": 1}
# for unreal_dry --nodes: the node aq_penguins.bird() gives Unreal must have exactly the inputs and outputs compared here
NODES = {"penguins_move": (("penguins_move",), ", ".join(f"float{'' if n == 1 else n} {k}" for k, n in INPUTS.items()), "float3 Nrm")}


def numbers(gains=None) -> dict:
    """The shader's @NUMBERS@: the scene's own gains and the bird's constants. The exporter writes these into the import spec, Unreal fills them in from there."""
    g = gains or M.GAINS
    return {"NECK": g.neck, "TRUNK": g.trunk, "TAIL": g.tail, "NECK_FROM": g.neck_from, "NECK_OVER": g.neck_over, "LEN": BODY.LEN, "PIVOT": BODY.PIVOT,
            "LOOK": BODY.LOOK, "ARCH": BODY.ARCH, "FLAP": BODY.FLAP, "SWEEP": BODY.SWEEP, "TWIST": BODY.TWIST_, "LEG": BODY.LEG_, "HINGE": tuple(float(v) for v in BODY.HINGE),
            "HIP": tuple(float(v) for v in BODY.HIP), "REST": tuple(float(v) for v in PB.REST), "REACH": float(PB.REACH)}


def mesh(level=0):
    """The mesh as Unreal has it: LP (cm; x nose, y right, z up), its normal, UV1, UV2, colour; and the bird and its rest points (metres, its own axes)."""
    b = PB.Bird(level)
    (uv0, uv1, uv2), col = b.data()
    n = G.smooth(b.P, b.faces)
    to_ue = lambda v: np.stack([-v[:, 2], v[:, 0], v[:, 1]], 1)      # noqa: E731
    return b, {"LP": to_ue(b.P) * 100, "Nw": to_ue(n), "Part": uv1, "More": uv2, "VC": col, "Ex": (1.0, 0, 0), "Ey": (0, 1.0, 0), "Ez": (0, 0, 1.0), "Far": 0.0}


def wire(bend, k, x) -> dict:
    """The record's numbers as the material reads them (-1..1)."""
    return {"Bend": bend, "K": tuple(k), "WL": tuple(x[0:4]), "WR": tuple(x[5:9]), "T7": (x[4], x[9]), "Legs": tuple(x[10:14])}


def back(ret):
    """The shader's world offset (unit axes) as metres in the bird's own axes."""
    return np.stack([ret[:, 1], ret[:, 2], -ret[:, 0]], 1) / 100


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=2)
    ap.add_argument("--at", type=float, default=60)
    ap.add_argument("--seconds", type=float, default=1.5)
    ap.add_argument("--every", type=int, default=3)
    ap.add_argument("--level", type=int, default=0)
    o = ap.parse_args()
    from aquarium.service.tests.test_scenes import Scene
    w = Scene("aquarium.service.world.penguins").make(seed=o.seed)
    f = compiled(text("penguins_move", **numbers(w.birds.g)), inputs=INPUTS, outputs={"Nrm": 3})
    b, m = mesh(o.level)
    print(f"{b.n} points, level {o.level}; the world from its {o.at:g}th second, {o.seconds:g} s, every {o.every} steps")
    for _ in range(int(o.at * 60)):
        w.step()
    worst = {"same numbers": 0.0, "the world": 0.0, "normal": 0.0}
    typ = {k: [] for k in worst}
    parts, bad, off, where, joint = {}, {}, [], [], []
    frames = 0
    for n in range(int(o.seconds * 60)):
        w.step()
        if n % o.every:
            continue
        rec, pose = w._write()["humboldt"], w.birds.pose()
        under = [i for i in w.who if w.will.mode[i] in (1, 2)] or list(w.who)
        for i in under[:3]:
            q = rec["bend"][i] / 127, rec["k"][i] / 127, rec["x"][i] / 127
            got = f(**m, **wire(*q))
            sh = b.P + back(got["return"])
            same = b.posed(M.sent(*q), gains=w.birds.g)
            world = b.posed(pose, i, gains=w.birds.g)
            d1, d2 = np.linalg.norm(sh - same, axis=1), np.linalg.norm(sh - world, axis=1)
            coarse = b.P + back(f(**{**m, "Far": 1.0}, **wire(*q))["return"])            # a far bird's walk of 20 steps: how far that is from the full one
            typ.setdefault("far walk", []).append(float(np.median(np.linalg.norm(coarse - same, axis=1))) * 1000)
            worst["far walk"] = max(worst.get("far walk", 0.0), float(np.linalg.norm(coarse - same, axis=1).max()) * 1000)
            coarse = b.P + back(f(**{**m, "Far": 2.0}, **wire(*q))["return"])            # and the farthest's, of 10
            typ.setdefault("farthest walk", []).append(float(np.median(np.linalg.norm(coarse - same, axis=1))) * 1000)
            worst["farthest walk"] = max(worst.get("farthest walk", 0.0), float(np.linalg.norm(coarse - same, axis=1).max()) * 1000)
            nrm = G.smooth(same, b.faces)
            ang = turned(np.stack([got["Nrm"][:, 1], got["Nrm"][:, 2], -got["Nrm"][:, 0]], 1), nrm)
            for k, d in (("same numbers", d1), ("the world", d2)):
                worst[k] = max(worst[k], float(d.max()) * 1000)
                typ[k].append(float(np.median(d)) * 1000)
            worst["normal"] = max(worst["normal"], ang["worst"])
            typ["normal"].append(ang["typical"])
            cos = np.sum(got["Nrm"][:, [1, 2, 0]] * [1, 1, -1] * nrm, 1) / np.maximum(np.linalg.norm(nrm, axis=1), 1e-9)
            deg = np.degrees(np.arccos(np.clip(cos, -1, 1)))
            off.append(deg)
            for p in np.unique(b.part):
                bad[int(p)] = max(bad.get(int(p), 0.0), float(np.percentile(deg[b.part == p], 99.9)))
            # the joint's skin (0 < hold < 1), face by face as a pixel in its middle has it (penguins_skin.hlsl): the moved normal interpolated, mixed with the
            # face's own normal (from the place's slopes) by saturate(6 hold (1 - hold)) on a limb's points; against the posed mesh's smooth normal there
            F_ = b.faces
            fn = np.cross(sh[F_[:, 1]] - sh[F_[:, 0]], sh[F_[:, 2]] - sh[F_[:, 0]])
            fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
            unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=1), 1e-12)[:, None]      # noqa: E731
            v = unit(unit(got["Nrm"][:, [1, 2, 0]] * [1, 1, -1])[F_].mean(1))
            ref = unit(unit(nrm)[F_].mean(1))
            fn = np.where((np.sum(fn * v, 1) < 0)[:, None], -fn, fn)
            h, limb = b.hold[F_].mean(1), b.part[F_].mean(1) > .5
            jw = np.where(limb, np.clip(6 * h * (1 - h), 0, 1), 0.0)[:, None]
            mix = unit(v * (1 - jw) + fn * jw)
            ang = lambda a: np.degrees(np.arccos(np.clip(np.sum(a * ref, 1), -1, 1)))        # noqa: E731
            inj = jw[:, 0] > 0
            joint.append((ang(v)[inj], ang(v)[~inj], ang(mix)[inj], ang(mix)))
            far_ = np.flatnonzero(deg > 30)
            if len(far_):
                where.append(np.round(b.P[far_[:3]] * 100, 1).tolist())
            for p in np.unique(b.part):
                on = b.part == p
                parts[int(p)] = max(parts.get(int(p), 0.0), float(d1[on].max()) * 1000)
            frames += 1
    print(f"{frames} birds' frames (beating, gliding, afloat as they came)")
    for k in ("same numbers", "the world"):
        print(f"  shader beside the Python, {k}: typical {np.median(typ[k]):.4f} mm, worst {worst[k]:.4f} mm")
    print(f"  a far bird's walk (20 steps) beside the full one: typical {np.median(typ['far walk']):.3f} mm, worst {worst['far walk']:.3f} mm")
    print(f"  the farthest's walk (10 steps) beside the full one: typical {np.median(typ['farthest walk']):.3f} mm, worst {worst['farthest walk']:.3f} mm")
    print(f"  normal beside the posed mesh's own: typical {np.median(typ['normal']):.2f} deg, worst {worst['normal']:.2f} deg")
    allp = np.concatenate(off)
    print(f"  normal: 99 in 100 points within {np.percentile(allp, 99):.1f} deg, 99.9 in 1000 within {np.percentile(allp, 99.9):.1f} deg; {np.mean(allp > 30) * 100:.3f} % of points over 30 deg")
    print("  normal, 999 in 1000 of each part within (deg):", {("body", "left wing", "right wing", "left foot", "right foot")[p]: round(v, 1) for p, v in sorted(bad.items())})
    jm, jo, jf, al = (np.concatenate([q[k] for q in joint]) for k in range(4))
    pc = lambda a: f"{np.percentile(a, 50):.1f} / {np.percentile(a, 99):.1f} / {np.percentile(a, 99.9):.1f} deg, {np.mean(a > 30) * 100:.2f} % over 30"      # noqa: E731
    print(f"  normal at a face's middle, the moved one alone: in a joint's skin ({jm.size / len(joint):.0f} faces) {pc(jm)}; elsewhere {pc(jo)}")
    print(f"  the same as penguins_skin.hlsl draws it (the face's own normal in a joint's skin): joint {pc(jf)}; every face {pc(al)}")
    print("  some points over 30 deg (cm, the bird's axes):", where[:4])
    print("  worst by part, same numbers (mm):", {("body", "left wing", "right wing", "left foot", "right foot")[p]: round(v, 4) for p, v in sorted(parts.items())})


if __name__ == "__main__":
    main()
