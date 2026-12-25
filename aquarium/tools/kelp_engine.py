"""The kelp forest made ready for Unreal: the plants as meshes that the shader moves by the world's own rule, and the rows that say what to import.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_engine export     # the plants' three meshes, then every row (plants, rock, animals, maps) into kelp.json
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_engine spec       # only the rows, from the files that are there

The plants (`calm()`, `export`): the motion model's forest (aquarium/tools/kelp_motion.py) settled in its tide with the swell and the eddies stilled, so that
each plant leans as the tide leans it and nothing more; then drawn by kelp_plant.build at the detail its distance asks, and written as
  SM_Kelp_NearBlades   every blade of the 29 plants of the layout (the blade material: its map, light through it by its thickness)
  SM_Kelp_NearStems    their stipes, floats, growing ends and holdfasts (a plain material: their own colour)
  SM_Kelp_Far          the far forest's 244 plants and its 86 rafts along the surface (kelp_far.py)
Each vertex carries what the shader needs to move it as the world moves that plant's stems (kelp.py `Stems`; Shaders/kelp_plant_move.hlsl):
  UV0  its place on the blade maps (kind k is the k-th fifth of the width), or 0
  UV1  x: metres from where it is tied to its stem (a blade's trail; 0 on a stem); y: 1 on a blade, 0 elsewhere
  UV2  its plant's foot and top, metres up in Unreal (z); a holdfast has 100, 101: it does not move
  UV3  its plant's place, metres in Unreal (x, y), where the shader asks the water how far it has carried
  Colour  (glTF's own, linear) a blade: rgb its tint of the map / TINT, alpha its share of the map's thickness / 2; the rest: rgb its own colour, alpha its
          thickness to light / 4 sheets
`move()` is the same rule in numpy, the one aquarium/tools/kelp_move_check.py lays the shader beside.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from aquarium.service.world import kelp as KW

NEAR_BLADES, NEAR_STEMS, FAR = "SM_Kelp_NearBlades", "SM_Kelp_NearStems", "SM_Kelp_Far"
STILL = (100.0, 101.0)                 # a foot and top that put every point at the share 0 of its height: it does not move
TINT = 1.25                            # a blade's tint goes to 1.2 and a little over: kept as a share of this in 8 bits


def to_unreal(P):
    """World metres (x right, y up, z towards the viewer) to Unreal's axes, metres (x away from the viewer, y right, z up)."""
    P = np.asarray(P, float)
    return np.stack([-P[..., 2], P[..., 0], P[..., 1]], -1)


def from_unreal(U):
    U = np.asarray(U, float)
    return np.stack([U[..., 1], U[..., 2], -U[..., 0]], -1)


# ---------------------------------------------------------------------------------------------------------------- the rule

def numbers(scene=None) -> dict:
    """What the shader is filled in with (kelp_plant_move.hlsl's @...@), from the scene file."""
    sc = scene or KW.load()
    col = sc["set"]["column"]
    return {"LATE": float(col["late_s"]), "TRAIL": float(col["trail_s"]), "SWAY": sway_text(col["sway"])}


def sway_text(table) -> str:
    """np.interp of the column's table, as lines of HLSL (a constant array is all zeros in a Custom node)."""
    t = np.asarray(table, float)

    def n(v):
        s = f"{v:.6g}"
        return s if "." in s or "e" in s else s + ".0"
    out = [f"g = {n(t[0, 1])};"]
    for (a, b), (c, d) in zip(t[:-1], t[1:]):
        out.append(f"g = f >= {n(a)} ? lerp({n(b)}, {n(d)}, saturate((f - {n(a)}) / {n(c - a)})) : g;")
    return "\n".join(out)


def move(water, scene, CP, foot, top, at, S, t):
    """The offset (Unreal's axes, cm) of points whose calm place is CP (Unreal, cm) on plants with this foot and top (Unreal z, m) standing at `at`
    (Unreal x, y, m), S metres out along a blade, at the water's clock t: kelp.py's Stems rule, with a blade's own lateness. water: flow.Flow."""
    col = scene["set"]["column"]
    tb = np.asarray(col["sway"], float)
    f = np.clip((np.asarray(CP, float)[:, 2] / 100 - foot) / np.maximum(top - foot, 1e-3), 0, 1)
    g = np.interp(f, tb[:, 0], tb[:, 1])
    tops = from_unreal(np.stack([at[:, 0], at[:, 1], top], 1))
    out = np.zeros((len(f), 3))
    when = t - col["late_s"] - col["trail_s"] * np.asarray(S, float)
    for w in np.unique(when):                                     # flow.full asks one clock for all the points it is given
        k = when == w
        m = water.full(tops[k], float(w))[2]
        out[k] = to_unreal(m * [1.0, 0.0, 1.0]) * 100 * g[k, None]
    return out


# ---------------------------------------------------------------------------------------------------------------- the plants

def calm(seconds=40.0):
    """The motion model's forest from its kept moment, given this long in still water with only the tide."""
    from aquarium.tools import kelp_plant as P
    sc = P.forest()
    sc.wv[:, 0] = 0.0                                              # no swell
    sc.tb[:, 6] = 0.0                                              # no eddies
    sc.advance(seconds)
    return sc


def _trail(P, root):
    """Metres from each point to the nearest of its plant's stem points (where a blade is tied, near enough)."""
    from scipy.spatial import cKDTree
    return cKDTree(root).query(P)[0]


def meshes(seconds=40.0):
    """{name: (points world m, faces, uv0, uv1, uv2, uv3, colours)} of the three plant meshes."""
    from aquarium.tools import kelp_far
    from aquarium.tools import kelp_plant as P
    from aquarium.tools import kelp_plant_skin as S
    sc = KW.load()
    geo = KW.geometry(sc)
    forest = calm(seconds)
    m = P.build(forest, None, None, rock=False)
    fo = m["owner"][m["F"][:, 0]]
    cols = geo["cols"]
    out = {}
    blade_f = m["kind"] >= 0
    for name, faces in ((NEAR_BLADES, blade_f), (NEAR_STEMS, ~blade_f)):
        F = m["F"][faces]
        used = np.unique(F)
        back = np.full(len(m["P"]), -1, np.int64)
        back[used] = np.arange(len(used))
        Pw = m["P"][used]
        own = np.full(len(m["P"]), -1, np.int64)
        own[m["F"][:, 0]], own[m["F"][:, 1]], own[m["F"][:, 2]] = fo, fo, fo
        own = own[used]
        kind = np.full(len(m["P"]), -1, np.int64)
        kd = m["kind"]
        kind[m["F"][:, 0]], kind[m["F"][:, 1]], kind[m["F"][:, 2]] = kd, kd, kd
        kind = kind[used]
        uv0 = np.where((kind >= 0)[:, None], (m["uv"][used] * [1 / S.KINDS, 1]) + np.stack([(kind % S.KINDS) / S.KINDS, 0 * kind], 1), 0.0)
        trail = np.zeros(len(used))                              # kept to the millimetre: kelp_move_check asks the water once a trail
        if name == NEAR_BLADES:
            stem = m["part"] == P.STIPE
            for k in np.unique(own):
                mine = own == k
                trail[mine] = np.round(_trail(Pw[mine], m["P"][stem & (m["owner"] == k)]), 3)
        uv1 = np.stack([trail, np.where(kind >= 0, 1.0, 0.0)], 1)
        mine = own >= 0
        c = cols[np.maximum(own, 0)]
        U = to_unreal(np.stack([c[:, 0], c[:, 3], c[:, 1]], 1))
        uv2 = np.where(mine[:, None], np.stack([to_unreal(np.stack([c[:, 0], c[:, 2], c[:, 1]], 1))[:, 2], U[:, 2]], 1), STILL)
        uv3 = np.where(mine[:, None], U[:, :2], 0.0)
        if name == NEAR_BLADES:
            col = np.concatenate([np.clip(m["col"][used] / TINT, 0, 1), np.clip(m["thk"][used] / 2, 0, 1)[:, None]], 1)
        else:
            col = np.concatenate([np.clip(m["col"][used], 0, 1), (np.clip(m["thk"][used], 0, 4) / 4)[:, None]], 1)
        out[name] = (Pw, back[F], uv0, uv1, uv2, uv3, col)
        print(f"{name}: {len(Pw)} points, {len(F)} faces; trail most {trail.max():.2f} m", flush=True)
    # the far forest and its rafts
    far = P.Mesh()
    kelp_far.into(far, sc)
    f = far.done()
    st = kelp_far.stands(sc)
    pl, rf = st["plants"], st["rafts"]
    Pw = f["P"]
    # which stand each point belongs to: the nearest foot (x, z) of a plant, or a raft's middle if it lies along the surface
    from scipy.spatial import cKDTree
    d_p, i_p = cKDTree(pl[:, [0, 2]]).query(Pw[:, [0, 2]])
    surf = geo["top"]
    raft = Pw[:, 1] > surf - .7
    if len(rf):
        d_r, i_r = cKDTree(rf[:, :2]).query(Pw[:, [0, 2]])
        raft &= d_r < d_p + .5
    foot = np.where(raft, geo["bed"], pl[i_p, 1])
    topy = np.full(len(Pw), surf)
    x = np.where(raft, rf[i_r, 0] if len(rf) else 0, pl[i_p, 0])
    z = np.where(raft, rf[i_r, 1] if len(rf) else 0, pl[i_p, 2])
    U = to_unreal(np.stack([x, topy, z], 1))
    uv2 = np.stack([to_unreal(np.stack([x, foot, z], 1))[:, 2], U[:, 2]], 1)
    col = np.concatenate([np.clip(f["col"], 0, 1), (np.clip(f["thk"], 0, 4) / 4)[:, None]], 1)
    out[FAR] = (Pw, f["F"], f["uv"] * [1 / S.KINDS, 1], np.zeros((len(Pw), 2)), uv2, U[:, :2], col)
    print(f"{FAR}: {len(Pw)} points, {len(f['F'])} faces; {int(raft.sum())} points on rafts", flush=True)
    return out


def export(seconds=40.0):
    from aquarium.tools import scene_glb as G
    folder = G.folder("kelp")
    made = meshes(seconds)
    for name, (Pw, F, uv0, uv1, uv2, uv3, col) in made.items():
        G.glb(folder / f"{name}.glb", name, Pw, F, G.smooth(Pw, F), [uv0, uv1, uv2, uv3], col)
        c = G.check(folder / f"{name}.glb")
        print(name, {k: c[k] for k in ("faces", "finite", "winding_agrees", "flat_faces", "uv_sets")}, flush=True)
    return spec()


# ---------------------------------------------------------------------------------------------------------------- the rows

ROCK = ["SM_KelpLedge", *[f"SM_KelpBoulder_{k}_L{lv}" for k in "ABC" for lv in (0, 1)]]       # the weed tufts and urchins have no places written yet (kelp_plant.growth)


def spec(strict=True):
    """Every row aq_kelp.py brings: the plants, the rock and its growth, the blade and rock maps, the eight animals (kelp_fish.py write's rows)."""
    from aquarium.tools import scene_glb as G
    folder = G.folder("kelp")
    animals = json.loads((folder / "kelp-animals.json").read_text())["spec"]
    meshes = {NEAR_BLADES: dict(material="Blade", uv_sets=4), NEAR_STEMS: dict(material="Plain", uv_sets=4), FAR: dict(material="Plain", uv_sets=4),
              **{n: dict(material="Rock", uv_sets=2) for n in ROCK}, **animals["meshes"]}      # the animals' rows are kelp_fish.py write's, in write_spec's own form
    maps = {"T_KelpBlade_C": ("T_KelpBlade_C.png", "color"), "T_KelpBlade_T": ("T_KelpBlade_T.png", "linear"), "T_KelpBlade_N": ("T_KelpBlade_N.png", "normal"),
            "T_KelpRock_C": ("T_KelpRock_C.png", "color"), "T_KelpRock_N": ("T_KelpRock_N.png", "normal")}
    if (folder / "ambient.hdr").is_file():
        maps["T_Kelp_Ambient"] = ("ambient.hdr", "hdr")
    sc = KW.load()
    from aquarium.tools.kelp_far import stands
    st = stands(sc)
    from aquarium.tools import kelp_plant_skin as S
    nums = {**animals["numbers"], "plants": numbers(sc), "absorb": S.ABSORB.tolist(), "kinds": S.KINDS,
            "boulders": boulder_rows(sc), "far": {"plants": int(len(st["plants"])), "rafts": int(len(st["rafts"]))}}
    return G.write_spec("kelp", meshes=meshes, maps={**maps, **{k: tuple(v) for k, v in animals["maps"].items()}}, numbers=nums, poses=poses(), strict=strict)


def poses() -> dict:
    """For a still: `hero`, the film's moment (33:21): a dark rockfish gliding across beside the near column in the left TV, its tail all but still, and the
    leopard shark going by further back. World metres; yaw 90 is to the viewer's right."""
    from aquarium.tools import scene_glb as G
    # `strip` (the engine stage's motion check): one body at several moments of its beat, in rows across the right of the left TV, in open water
    # in front of the far plants, so that a tear, a gap or a spike at a fin root shows. Sharks 2.6 m back at a third of a beat apart, the rockfish
    # 1.6 m back with its side fins at three moments of their row, the seal 3.2 m back at the top of its stroke.
    strip = [G.pose("SM_Kelp_LeopardShark", at=(-1.45, 0.62 - 0.36 * i, -2.6), length=1.3, yaw=90, phase=i / 3, amp=.8, x=(0.0, 0.0)) for i in range(3)]
    strip += [G.pose("SM_Kelp_BlueRockfish", at=(-1.05 + 0.42 * i, -0.38, -1.6), length=0.38, yaw=90, phase=i / 3, amp=.3, pect=i / 3, pamp=.8, x=(0.0, 0.0))
              for i in range(3)]
    strip += [G.pose("SM_Kelp_HarbourSeal", at=(-1.6, -0.95, -3.2), length=1.6, yaw=90, roll=20, phase=.25, amp=.8, x=(0.0, 0.0))]
    return {"hero": [G.pose("SM_Kelp_BlueRockfish", at=(-2.55, -0.05, -2.1), length=0.38, yaw=96, pitch=-4, phase=.3, amp=.12, pect=.2, pamp=.3, x=(0.0, 0.0)),
                     G.pose("SM_Kelp_LeopardShark", at=(-1.3, -0.55, -4.2), length=1.3, yaw=80, phase=.6, amp=.6, x=(0.0, 0.0))],
            "strip": strip}


def boulder_rows(sc=None):
    """Each boulder of the layout as kelp_plant.build sets it down: [x y z (scene metres), turn about up (degrees), size]: its mesh is a metre across."""
    sc = sc or KW.load()
    lg = sc["set"]["ledge"]
    out = []
    for k, (x, d, r, sunk) in enumerate(sc["set"]["boulders"]):
        y = lg["top"] + lg["rise"] * d + r * (1 - 2 * sunk)
        out.append({"mesh": f"SM_KelpBoulder_{'ABC'[k % 3]}_L{0 if d < 5 else 1}", "at": [x, y, -d], "turn": float(np.degrees(1.9 * k)), "size": 2 * r})
    return out


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    if a[:1] == ["export"]:
        print(export(float(opt.get("seconds", 40))))
    elif a[:1] == ["spec"]:
        print(spec())
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
