"""The deep sea's shapes as files for Unreal: <workspace>/assets/deep-sea/SM_DeepSea_*.glb, T_DeepSea_*.png and deep-sea.json (scene_glb.write_spec's, which
aq_deep_sea.py reads: what to import, and in "numbers" the shaders' own numbers). Offline.

    aquarium/tools/builder_cpu.sh python -W ignore -m aquarium.tools.deep_sea_export [angler gear comb strings lanternfish spec] [--size 4096]
    (nothing named: all of them, then the spec)

SM_DeepSea_Angler: one metre long by the world's reckoning (deep_sea_angler.py of the world: FULL .60 m from jaw tip to the tail fan's tips, so the shape's metres / .60);
    its axes as the motion model's: x its right, y its back, z toward the tail. Shaders/deep_sea_angler_move.hlsl poses it from these:
    UV0   its place on the maps
    UV1   (u, s): in a fan, across it 0..1 (ray by ray) and along the rays 0..1; on the rod, round it and along it; elsewhere 0
    UV2   (a, b): in a fan, its ray's length there (deep_sea_angler.reach, 1 the mean) and how far off the fan's middle sheet (shape metres); on the rod its radius
    UV3   (y, dy/du): in the back and belly fans, where its ray's root stands on the body (shape metres), and how that changes across the fan;
          in the tail fan and the side fins the ray lengths (as UV2.x) one column either side
    colour R  which part, 32 to a part: 0 body, 32 tail fan, 64 back fan, 96 belly fan, 128 right side fin, 160 left side fin, 192 rod, 224 lure (divide by 32 and round)
           G  how much it goes with the lower jaw, 0..1, which turns about the body's x axis through HINGE
           B  off a fan's middle sheet, along its normal: (B - .5) x .02 shape metres (UV2.y has it exactly)
           A  how clear the skin is, 0 the body .. 1 a fan's web: at the tail it goes over gradually, along the rays furthest, so that no line shows where the fan begins
SM_DeepSea_Comb, _Nanomia, _Rope: deep_sea_meshes.py says what each vertex carries (its top); UV sets as there, TEXCOORD_n = UVn.
SM_DeepSea_Lanternfish: scene_fish's (deep_sea_lanternfish.py's kind), its own maps and LODs.
SM_DeepSea_Rail, _Tray, _RimLeft, _RimRight: the sphere's gear and the panes' edges, in world metres in their places. Colour A 1 where clear (the push cores' tubes).
Maps: _C colour (sRGB), _N normal (green down the map, as Unreal wants it), _S: R open to the light (occlusion), G roughness, B clearness.
"""
from __future__ import annotations

import json
import sys

import numpy as np
from PIL import Image

from aquarium.service.world import deep_sea_angler as AN
from aquarium.tools import deep_sea_angler as A
from aquarium.tools import deep_sea_angler_skin as K
from aquarium.tools import deep_sea_gear as G
from aquarium.tools import deep_sea_lanternfish as LN
from aquarium.tools import deep_sea_meshes as MS
from aquarium.tools import deep_sea_motion as M
from aquarium.tools import scene_fish as SF
from aquarium.tools import scene_glb as S

FULL = .60
JAW = (np.radians(30), np.radians(-6))                # the jaw the record's x16 opens: shut .. wide (deep_sea_film.JAW)
GEAR = {"rail": "Rail", "tray": "Tray", "rim_left": "RimLeft", "rim_right": "RimRight"}
STRINGS = {"nanomia": "Nanomia", "rope": "Rope"}


def save(m, name, size):
    out = S.folder("deep-sea")
    byte = lambda a: np.rint(np.clip(a, 0, 1) * 255).astype(np.uint8)
    c = np.clip(m["colour"], 0, 1)
    c = np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)
    open_ = 1 - .92 * m["shut"]
    for word, a in (("C", c), ("N", m["normal"] * .5 + .5), ("S", np.stack([open_, m["rough"], m["clear"]], -1))):
        Image.fromarray(byte(a)).save(out / f"T_DeepSea_{name}_{word}.png")
    print(f"T_DeepSea_{name}_C, _N, _S: {size} x {size}")


# ------------------------------------------------------------------------------------------------------------------ the shaders' numbers

def numbers() -> dict:
    """Every @NAME@ of the deep sea's move shaders, by shader: aq_deep_sea.py fills them from the spec, deep_sea_move_check.py from here."""
    nu = lambda c: (c["rays"] - 1) * A.PER + 1                                                   # noqa: E731
    angler = dict(FULL=FULL, NG=AN.NG, BEND0=AN.BEND0, ZJ=AN.ZJ, TIP=AN.TIP, WAVE=AN.WAVE, QUICKLY=AN.QUICKLY, REACH_ROOT=AN.REACH_ROOT, REACH_TIP=AN.REACH_TIP,
                  JAW_SHUT=JAW[0], JAW_WIDE=JAW[1], HINGE_Y=A.HINGE[1], HINGE_Z=A.HINGE[2], LATE=M.LATE,
                  TAIL_NU=nu(A.TAIL), TAIL_NA=A.TAIL["na"], TAIL_G0=M.TAIL_G[0], TAIL_G1=M.TAIL_G[1], TAIL_ROOT=A.TAIL["root"], TAIL_Z=A.TAIL["z"], TAIL_LONG=A.TAIL["long"],
                  DORSAL_NU=nu(A.DORSAL), DORSAL_NA=A.DORSAL["na"], DORSAL_Z0=A.DORSAL["z"][0], DORSAL_Z1=A.DORSAL["z"][1], DORSAL_LONG=A.DORSAL["long"],
                  DORSAL_C0=M.DORSAL["closed"][0], DORSAL_C1=M.DORSAL["closed"][1], DORSAL_O0=M.DORSAL["open"][0], DORSAL_O1=M.DORSAL["open"][1],
                  ANAL_NU=nu(A.ANAL), ANAL_NA=A.ANAL["na"], ANAL_Z0=A.ANAL["z"][0], ANAL_Z1=A.ANAL["z"][1], ANAL_LONG=A.ANAL["long"],
                  ANAL_C0=M.ANAL["closed"][0], ANAL_C1=M.ANAL["closed"][1], ANAL_O0=M.ANAL["open"][0], ANAL_O1=M.ANAL["open"][1],
                  PECT_NU=nu(A.PECT), PECT_NA=A.PECT["na"], PECT_G0=M.PECT_G[0], PECT_G1=M.PECT_G[1], PECT_LONG=A.PECT["long"], PECT_ARM=A.PECT["arm"],
                  PECT_AT_X=M.PECT_AT[0], PECT_AT_Y=M.PECT_AT[1], PECT_AT_Z=M.PECT_AT[2], PECT_OUT_X=A.PECT_OUT[0], PECT_OUT_Y=A.PECT_OUT[1], PECT_OUT_Z=A.PECT_OUT[2],
                  ROD_REST=A.ROD_REST, ROD_AT_Y=A.ROD_AT[1], ROD_AT_Z=A.ROD_AT[2], ROD_L=A.ROD_L, LURE=A.LURE)
    shape = MS.ROWS["comb"]["shape"]
    comb = dict(WIDE=shape["wide"], THICK=shape["thick"], ROW_HALF=MS.COMB_ROW_HALF, ROW_OUT=MS.COMB_OUT, DOT_HALF=MS.DOT_HALF)
    out = {"angler": {k: (int(v) if isinstance(v, (int, np.integer)) else float(v)) for k, v in angler.items()}, "comb": comb}
    for name in STRINGS:
        k, row = MS.KINDS[name], MS.ROWS[name]
        out[name] = dict(NPTS=int(row["strand"]["points"]), ROWFIX=2 if name == "nanomia" else -1, STRIDE=int(row["strand"]["points"]), REF_OWN=1.0 if k["ref"] == "own" else 0.0,
                         BELL0=k["bell"][0], BELL1=k["bell"][1], BELL2=k["bell"][2], SPREAD=float(k["spread"]), THREAD_HALF=MS.THREAD_HALF)
    return out


def look_numbers() -> dict:
    """aq_deep_sea's light, from the films' own: LIGHT is the engine's candela (and the clear animals' Gain) for one unit of the scene file's power, chosen so
    that a white card 3 m out from a window (deep_sea_sketch.card) comes out of the engine's film curve (aquarium/handover/wip/hdr/grade.py's copy of it,
    exposure 0 as aq_level.post has it) as bright as the films draw it. water: the film's water, (21, 30, 47), as scene light that the curve gives back.
    The first still checks both."""
    import importlib.util
    from aquarium.tools import deep_sea_sketch as SK
    from aquarium.tools.common import AQ
    spec = importlib.util.spec_from_file_location("deep_sea_grade", AQ / "handover" / "wip" / "hdr" / "grade.py")
    gr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gr)
    panes = SK.panes()
    card = float(np.mean([SK.card(panes[s]) for s, _ in SK.SCREENS]))
    want = 1 - np.exp(-1.15 * .30 * SK.GAIN)                                                      # tone(card, k): the films' card, display light
    lx = np.linspace(-6, 4, 200001)
    curve = gr.filmic(lx)
    back = lambda d: float(10 ** np.interp(d, curve, lx))                                          # noqa: E731  display light -> scene light (the curve rises)
    water = [back(float(gr.unsrgb(c / 255))) for c in (21, 30, 47)]
    return {"LIGHT": back(float(want)) / card, "card": card, "card_display": float(want), "water": [*water, .6], "lure": [.70, .86, .92, 3.0], "colour_most": MS.COLOUR_MOST}


# ------------------------------------------------------------------------------------------------------------------ the anglerfish

def angler_attributes(f=None) -> dict:
    """What SM_DeepSea_Angler carries for its shader: P (the glTF's metres), N, uv0..uv3, colour (see the top)."""
    f = f or A.angler()
    n = A.joined(f["N"])
    late = f["kind"] > 0
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    n[late & (np.abs(n).sum(1) < .5)] = (0, 1, 0)
    part, u, s = f["part"], f["u"], f["s"]
    col = np.stack([part * 32 / 255, f["jaw"], .5 + f["off"] / .02, A.clear_at(part, u, s, f["kind"])], -1)
    fan = (part >= 1) & (part <= 7)
    uv1 = np.stack([u, s], -1) * fan[:, None]
    uv2, uv3 = np.zeros((len(u), 2)), np.zeros((len(u), 2))
    for p, cfg, seed in ((1, A.TAIL, 1), (2, A.DORSAL, 2), (3, A.ANAL, 3), (4, A.PECT, 4), (5, A.PECT, 4)):
        on = part == p
        uv2[on, 0], uv2[on, 1] = A.reach(u[on], cfg, seed), f["off"][on]
    on = part == 6
    uv2[on, 0] = np.interp(s[on], *A.ROD_R)
    for p, cfg, seed in ((1, A.TAIL, 1), (4, A.PECT, 4), (5, A.PECT, 4)):                       # the tail's and side fins' UV3: the next rays' lengths, either side
        on, step_ = part == p, 1 / ((cfg["rays"] - 1) * A.PER)
        uv3[on, 0], uv3[on, 1] = A.reach(np.clip(u[on] - step_, 0, 1), cfg, seed), A.reach(np.clip(u[on] + step_, 0, 1), cfg, seed)
    for p, cfg, side in ((2, A.DORSAL, 1), (3, A.ANAL, -1)):
        on = part == p
        y = lambda U: side * (np.interp(cfg["z"][0] + (cfg["z"][1] - cfg["z"][0]) * U, A.TRUNK[:, 0], A.TRUNK[:, 1 if side > 0 else 2]) - .007)      # noqa: E731
        uv3[on, 0], uv3[on, 1] = y(u[on]), (y(u[on] + 1e-3) - y(u[on] - 1e-3)) / 2e-3
    return {"P": f["P"] / FULL, "F": f["F"], "N": n, "uv": [f["uv"] / A.SIZE, uv1, uv2, uv3], "colour": np.clip(col, 0, 1)}


def angler(size):
    a = angler_attributes()
    out = S.folder("deep-sea") / "SM_DeepSea_Angler.glb"
    S.glb(out, "SM_DeepSea_Angler", a["P"], a["F"], a["N"], a["uv"], a["colour"])
    print(json.dumps(S.check(out)))
    save(K.maps(size), "Angler", size)


# ------------------------------------------------------------------------------------------------------------------ the clear ones and the small fish

def tidy(P, F, centre):
    """A rest shape that the importer and write_spec take: faces of no size left out (they have none in any pose either: a pole's, an egg's tip), every
    face turned away from `centre` (one point a vertex: the middle of the shell it is on), normals from the faces. The shaders make their own."""
    P, F = np.asarray(P, float), np.asarray(F)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    F, fn = F[np.linalg.norm(fn, axis=1) > 1e-12], fn[np.linalg.norm(fn, axis=1) > 1e-12]
    away = (fn * (P[F].mean(1) - centre[F].mean(1))).sum(1) < 0
    F = np.where(away[:, None], F[:, ::-1], F)
    return F, S.smooth(P, F)


def comb_attributes() -> dict:
    m = MS.comb_mesh()
    centre = np.zeros_like(m["P"])
    centre[m["part"] == 2] = m["P"][m["part"] == 2] + [0, 0, -1]                                     # a gut dot faces the mouth: any way will do
    F, N = tidy(m["P"], m["F"], centre)
    col = np.stack([m["part"] * 32 / 255, 0 * m["part"], 0 * m["part"], np.ones(len(m["part"]))], -1)
    return {"P": m["P"], "F": F, "N": N, "uv": [m["uv1"], m["uv1"], m["uv2"]], "colour": col}


def comb():
    a = comb_attributes()
    out = S.folder("deep-sea") / "SM_DeepSea_Comb.glb"
    S.glb(out, "SM_DeepSea_Comb", a["P"], a["F"], a["N"], a["uv"], a["colour"])
    print(json.dumps(S.check(out)))


def string_attributes(name) -> dict:
    m = MS.strand_mesh(name)
    n, long = m["n"], np.mean(MS.ROWS[name]["length_range"])
    rest = np.stack([np.zeros(n), -np.linspace(0, long, n), np.zeros(n)], 1)
    m["P"] = MS.strand_place(m, rest, np.full(n, 100.0), np.eye(3), 1.0, eye=(0.0, -long / 2, 10.0))     # the threads as ribbons, so that they have a size
    uv1 = np.stack([m["t"], m["part"].astype(float)], 1)
    col = np.concatenate([np.clip(m["colour"], 0, 1), m["ribbon"][:, None]], 1)
    centre = m["P"] + [0, 0, -1.0]                                                                # a ribbon or a leaf: any way will do
    for k in np.unique(m["t"][m["part"] == 1]):                                                   # a bell: away from its own middle
        on = (m["part"] == 1) & (m["t"] == k)
        centre[on] = m["P"][on].mean(0)
    on = m["part"] == 0
    i = np.minimum(np.floor(m["t"][on]).astype(int), n - 1)
    centre[on] = rest[i]                                                                          # the stem: away from its line
    F, N = tidy(m["P"], m["F"], centre)
    return {"P": m["P"], "F": F, "N": N, "uv": [m["uv0"], uv1, m["uv2"], m["uv3"]], "colour": col, "mesh": m}


def strings():
    for name, word in STRINGS.items():
        a = string_attributes(name)
        out = S.folder("deep-sea") / f"SM_DeepSea_{word}.glb"
        S.glb(out, f"SM_DeepSea_{word}", a["P"], a["F"], a["N"], a["uv"], a["colour"])
        print(json.dumps(S.check(out)))


def lanternfish() -> dict:
    rows = SF.write("DeepSea", "Lanternfish", SF.build(LN.kind), material="DeepSeaFish")
    (S.folder("deep-sea") / "lanternfish_rows.json").write_text(json.dumps(rows, indent=1, default=float))
    return rows


# ------------------------------------------------------------------------------------------------------------------ the spec

def spec():
    """deep-sea.json: what aq_deep_sea.py brings, with the shaders' numbers."""
    at = S.folder("deep-sea")
    meshes = {"SM_DeepSea_Angler": dict(material="Angler", uv_sets=4, wpo_cm=30), "SM_DeepSea_Comb": dict(material="Comb", uv_sets=3, wpo_cm=6),
              "SM_DeepSea_Nanomia": dict(material="Nanomia", uv_sets=4, wpo_cm=60), "SM_DeepSea_Rope": dict(material="Rope", uv_sets=4, wpo_cm=1500),
              **{f"SM_DeepSea_{w}": dict(material="Rim" if w.startswith("Rim") else w, uv_sets=1) for w in GEAR.values()}}
    maps = {f"T_DeepSea_{n}_{k}": (f"T_DeepSea_{n}_{k}.png", {"C": "color", "N": "normal", "S": "linear"}[k]) for n in ("Angler", "Rail", "Tray", "Rim") for k in "CNS"}
    fish = json.loads((at / "lanternfish_rows.json").read_text())
    nums = {"shaders": numbers(), "look": look_numbers(), **fish["numbers"]}
    return _spec(meshes, maps, fish, nums)


def _spec(meshes, maps, fish, nums):
    fm = {k: dict(v) for k, v in fish["meshes"].items()}
    for k, v in fm.items():
        v["lods"] = [tuple(x) for x in v.get("lods", [])]
        v["looks"] = {int(q): w for q, w in v.get("looks", {}).items()}
    return S.write_spec("deep-sea", meshes={**meshes, **fm}, maps={**maps, **{k: tuple(v) for k, v in fish["maps"].items()}}, numbers=nums, poses=poses())


def poses() -> dict:
    """For the engine's first posed still (level(screen, "hero")): the anglerfish 1 m out from the left window, head down and side on, as it hangs in the film
    at 0:23; two comb jellies and five lanternfish about it. The strings need the plug-in's points, so they are not in a still."""
    x = [0, 0, 0, 0, 1, 1, 0, 0, .6, .6, 0, 0, 0, 0, 0, 0, .3, .3]                            # side fins level, half open; jaw a little open
    hero = [S.pose("SM_DeepSea_Angler", at=(-2.15, -.05, -1.05), length=.55, yaw=95, pitch=-62, roll=0, phase=.3, amp=.35, bend=.2, k=(.2, .4, .3), x=x)]
    comb = [S.pose("SM_DeepSea_Comb", at=a, length=L, yaw=y, pitch=p) for a, L, y, p in (((-1.75, .25, -1.6), .12, 30, 20), ((-2.6, -.35, -2.4), .10, -60, -10))]
    fish = [S.pose("SM_DeepSea_Lanternfish", at=(-1.9 + .12 * i, .30 - .05 * i, -1.8 - .1 * i), length=.07, yaw=80 + 7 * i, pitch=5, phase=.2 * i, amp=.4)
            for i in range(5)]
    return {"hero": hero + comb + fish}


def main():
    a = sys.argv[1:]
    size = int(a[a.index("--size") + 1]) if "--size" in a else 4096
    every = not {"gear", "angler", "comb", "strings", "lanternfish", "spec"} & set(a)
    if "gear" in a or every:
        gear(size)
    if "angler" in a or every:
        angler(size)
    if "comb" in a or every:
        comb()
    if "strings" in a or every:
        strings()
    if "lanternfish" in a or every:
        lanternfish()
    if "spec" in a or every:
        spec()


def gear(size):
    for n, word in GEAR.items():
        g = G.piece(n)
        clear = np.rint(g["stuff"]) == G.CLEAR
        col = np.stack([g["stuff"] / 16, g["tag"], 0 * g["tag"], clear.astype(float)], -1)
        out = S.folder("deep-sea") / f"SM_DeepSea_{word}.glb"
        nn = G.normals(g)
        nn = np.where(np.linalg.norm(nn, axis=1, keepdims=True) > 1e-6, nn, S.smooth(g["P"], g["F"]))     # a point of no face of any size: its neighbours'
        S.glb(out, f"SM_DeepSea_{word}", g["P"], g["F"], nn / np.linalg.norm(nn, axis=1, keepdims=True), [g["uv"] / G.SIZE], col)
        print(json.dumps(S.check(out)))
        if n != "rim_right":                                                                      # the two rims share one set of maps
            s = 512 if n.startswith("rim") else 2048
            save(G.maps(n, s), "Rim" if n.startswith("rim") else word, s)


if __name__ == "__main__":
    main()
