"""home-reef: each animal's movement shader beside the Python it was written from, on every vertex, over a stroke of the world (aquarium/tools/shader_run.py
runs the shader's own text as single-precision C++). Worst and typical distance in millimetres at the animal's real size; normals in degrees.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_move_check            # all three
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_move_check fingers    # or one: fingers, seahorse, shrimp

fingers   Shaders/home_reef_fingers_move.hlsl from the world's points (as the plug-in's texture has them) against home_reef_anemone.Crown.points(),
          the world stepped through a gust, a sample every half second.
seahorse  Shaders/home_reef_seahorse_move.hlsl from the record against home_reef_seahorse.Horse.posed(): the records of the world's five over a minute,
          and the corners of every number (curl, bow, head, snap at their ends, the fins at full work).
shrimp    Shaders/home_reef_shrimp_move.hlsl against home_reef_shrimp.Shrimp.posed(), the same way.
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.tools import home_reef_anemone as A
from aquarium.tools import home_reef_engine as EN
from aquarium.tools.shader_run import compiled, far, text, turned

UE = lambda v: np.stack([-v[..., 2], v[..., 0], v[..., 1]], -1)            # noqa: E731  scene axes -> Unreal's
SCENE_OF = lambda v: np.stack([v[..., 1], v[..., 2], -v[..., 0]], -1)      # noqa: E731


def _world(seconds=0.0):
    from aquarium.service import panes
    from aquarium.service.world import home_reef as HR
    from aquarium.service.world import tank_shell as TS
    w = HR.World(None, 1, panes.as_views(TS.panes()))
    for _ in range(round(seconds * 60)):
        w.step()
    return w


def fingers(seconds=6.0, every=0.5):
    from aquarium.tools import home_reef_shapes as HS
    nums = EN.numbers()["fingers"]
    f = compiled(text("home_reef_fingers_move", **nums), inputs={"UV1": 2, "UV2": 2, "UV3": 2, "UV4": 2, "UV5": 2, "First": 1, "Old": 1, "WP": 3},
                 outputs={"Nrm": 3}, textures=["Points"])
    w = _world(20.0)
    o = w.origin[0]
    crowns, data, first = [], [], 0
    rest = HS.moments()["rest"]
    for row in range(len(HS.ANEMONES)):
        an = HS.crown(row)
        k = an.n * A.PER
        P_rest = an.points(rest[f"fingers{row}"])[:k]                     # the mesh's vertices (tank frame), as the export makes them
        ring = np.tile(np.concatenate([np.repeat(np.arange(A.RINGS), A.SIDES), [A.RINGS]]).astype(float), an.n) + an.turn[:k]
        sides = np.repeat(an.side.reshape(an.n, 6), A.PER, 0)
        data.append(dict(UV1=np.stack([an.finger[:k], an.along[:k]], 1), UV2=np.stack([ring, an.radius[:k]], 1), UV3=sides[:, 0:2], UV4=sides[:, 2:4],
                         UV5=sides[:, 4:6], First=float(first), WP=UE(P_rest + o) * 100.0))
        crowns.append(an)
        first += an.n
    worst, typ = 0.0, []
    t_end = w.t + seconds
    while w.t < t_end:
        for _ in range(round(every * 60)):
            w.step()
        tex = np.zeros((2 * EN.ROWS, EN.WIDE, 4), np.float32)
        pts = EN.world_points(w.nx)
        tex[:pts.shape[0], :pts.shape[1]] = pts
        for row, (an, d) in enumerate(zip(crowns, data)):
            a, b = w.nem_strands[row]
            want = an.points(w.nx[a:b] - o)[:an.n * A.PER]
            got = f(**d, Old=0.0, Points=tex)
            at = SCENE_OF(d["WP"] + got["return"]) / 100.0 - o
            r = far(at * 1000, want * 1000)
            worst, typ = max(worst, r["worst"]), typ + [r["typical"]]
    print(f"fingers: {len(crowns)} anemones, {sum(c.n for c in crowns)} fingers, {seconds:g} s of the world (gust level now {w.gust_level(0):.2f}): "
          f"worst {worst:.4f} mm, typical {np.mean(typ):.5f} mm", flush=True)
    return worst


def _records(kind, seconds=60.0, every=1.0):
    """The world's own records of `kind` (whole numbers, as the plug-in reads them) over `seconds`, one sample every `every` s."""
    from aquarium.tools import home_reef_shapes as HS
    w, out = _world(10.0), []
    for _ in range(int(seconds / every)):
        for _ in range(round(every * 60)):
            w.step()
        rec = w._write()
        sl = w.cast.slots(kind)
        out += [HS.record_pose(kind, w, rec, i) for i in range(sl.start, sl.stop)]
    return out


def seahorse(lengths=(.17,)):
    from aquarium.tools import home_reef_seahorse as SH
    from aquarium.tools import scene_glb as G
    f = compiled(text("home_reef_seahorse_move", **EN.numbers()["seahorse"]),
                 inputs={"LP": 3, "N0": 3, "UV1": 2, "UV2": 2, "UV3": 2, "Phase": 1, "Amp": 1, "Bend": 1, "Pect": 1, "Pamp": 1, "K": 3, "Ex": 3, "Ey": 3, "Ez": 3},
                 outputs={"Nrm": 3})
    it = SH.Horse(0)
    P0 = it.posed(1.0, curl=1.0)
    N0 = G.smooth(P0, it.faces)
    base = dict(LP=UE(P0) * 100, N0=UE(N0), UV1=np.stack([it.u, it.part], 1), UV2=np.stack([it.x, it.o], 1), UV3=np.stack([it.t, it.free], 1),
                Ex=(1.0, 0, 0), Ey=(0, 1.0, 0), Ez=(0, 0, 1.0))
    poses = _records("seahorse")
    for curl in (0.0, 1.0):
        for bow in (-1.0, 1.0):
            for head in (-1.0, 0.0, 1.0):
                poses.append(dict(curl=curl, bow=bow, head=head, snap=float(head > 0), phase=.37, amp=1.0, pect=.81, pamp=1.0))
    worst, typ, nworst = 0.0, [], 0.0
    for q in poses:
        want = it.posed(1.0, **q)
        got = f(**base, Phase=q["phase"], Amp=q["amp"], Bend=q["head"], Pect=q["pect"], Pamp=q["pamp"], K=(q["curl"], q["bow"], q["snap"]))
        at = SCENE_OF(base["LP"] + got["return"]) / 100.0
        r = far(at * 1000 * max(lengths), want * 1000 * max(lengths))
        n = turned(SCENE_OF(got["Nrm"]), G.smooth(want, it.faces))
        worst, typ, nworst = max(worst, r["worst"]), typ + [r["typical"]], max(nworst, n["typical"])
    print(f"seahorse: {len(poses)} poses ({len(poses) - 12} the world's), {len(P0)} vertices, at {max(lengths) * 100:.0f} cm long: worst {worst:.4f} mm, typical {np.mean(typ):.5f} mm; "
          f"normals typically within {nworst:.2f} degrees of the posed mesh's own (worst pose)", flush=True)
    return worst


def shrimp(length=.055):
    from aquarium.tools import home_reef_shrimp as SP
    nums = EN.numbers()["shrimp"]
    f = compiled(text("home_reef_shrimp_move", **nums), inputs={"LP": 3, "UV1": 2, "UV2": 2, "Phase": 1, "Amp": 1, "Pect": 1, "K": 3, "Ex": 3, "Ey": 3, "Ez": 3})
    it = SP.Shrimp()
    base = dict(LP=UE(it.P) * 100, UV1=np.stack([it.along, it.part], 1), UV2=np.stack([it.side, it.limb], 1), Ex=(1.0, 0, 0), Ey=(0, 1.0, 0), Ez=(0, 0, 1.0))
    poses = _records("shrimp")
    for rock in (-1.0, 1.0):
        for fl in (-1.0, 1.0):
            poses.append(dict(phase=.3, amp=1.0, rock=rock, feel=(fl, -fl), rock_most=nums["ROCK_MOST"], beat=.6))
    worst, typ = 0.0, []
    for q in poses:
        want = it.posed(1.0, **q)
        got = f(**base, Phase=q["phase"], Amp=q["amp"], Pect=q["beat"], K=(q["rock"], *q["feel"]))
        at = SCENE_OF(base["LP"] + got["return"]) / 100.0
        r = far(at * 1000 * length, want * 1000 * length)
        worst, typ = max(worst, r["worst"]), typ + [r["typical"]]
    print(f"shrimp: {len(poses)} poses ({len(poses) - 4} the world's), {len(it.P)} vertices, at {length * 100:.1f} cm long: worst {worst:.4f} mm, typical {np.mean(typ):.5f} mm", flush=True)
    return worst


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv) or ["fingers", "seahorse", "shrimp"]
    out = {k: {"fingers": fingers, "seahorse": seahorse, "shrimp": shrimp}[k]() for k in a}
    print("worst, mm:", {k: round(v, 4) for k, v in out.items()})


if __name__ == "__main__":
    main()
