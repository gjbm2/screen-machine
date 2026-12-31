"""The kelp forest made ready for Unreal: the plants as meshes that the shader moves by the world's own rule, and the rows that say what to import.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_engine export     # the plants' meshes, cut as each TV draws them (split()), then every row (plants, rock, animals, maps) into kelp.json
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_engine spec       # only the rows, from the files that are there

The plants (`calm()`, `export`): the motion model's forest (aquarium/tools/kelp_motion.py) settled in its tide with the swell and the eddies stilled, so that
each plant leans as the tide leans it and nothing more; then drawn by kelp_plant.build at the detail its distance asks, and written as
  SM_Kelp_NearBlades   every blade of the 29 plants of the layout (the blade material: its map, light through it by its thickness)
  SM_Kelp_NearStems    their stipes, floats, growing ends and holdfasts (a plain material: their own colour)
  SM_Kelp_Far          the far forest's 244 plants and its 86 rafts along the surface (kelp_far.py)
and each cut by what each TV can show (split(): `<name>_<S|N|B><band>`; `SM_Kelp_Shade<Blades|Stems>_<band>`, coarse, what no TV shows;
opaque); Unreal draws the cuts.
Each vertex carries what the shader needs to move it as the world moves that plant's stems (kelp.py `Stems`; Shaders/kelp_plant_move.hlsl):
  UV0  its place on the blade maps (kind k is the k-th fifth of the width), or 0
  UV1  x: metres from where it is tied to its stem (a blade's trail; 0 on a stem); y: its frond's make, 256 * (frond's length, decimetres) + the frond's
       seed (0..255) + the blade's own seed (0..1, in 512ths; 0 on a stem): code() (kelp.py frond_move: every frond moves by its own make)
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
    fr, fl = col["frond"], col["flutter"]
    n = lambda v: f"{float(v):.7g}" if "." in f"{float(v):.7g}" or "e" in f"{float(v):.7g}" else f"{float(v):.7g}.0"      # noqa: E731
    w1 = 2 * np.pi / float(sc["water"]["swell"][0][1])
    return {"LATE": n(col["late_s"]), "TRAIL": n(col["trail_s"]), "SWAY": sway_text(col["sway"]), "GEND": n(col["sway"][-1][1]),
            "SURGE": surge_text(col.get("surge")), "W1": n(w1), "LEN": n(fr["length_m"]), "FLATE": n(fr["late_s"]), "UP": n(fr["up_share"]),
            "LIMP": n(fr["limp"]), "LIFT0": n(fr["lift"][0]), "LIFT1": n(fr["lift"][1]), "STIFF0": n(fr["stiff"][0]), "STIFF1": n(fr["stiff"][1]), "OWN": n(fr["own_m"]), "OWNT": n(fr["own_period_s"]), "SURF": n(sc["water"]["surface"]), "CAN0": n(fr["canopy_m"][0]),
            "CAN1": n(fr["canopy_m"][1]), "CANLATE": n(fr["canopy_late_s"]), "HOLD": n(fr["canopy_hold"]), "FLM": n(fl["m"]), "STILL": n(fl["still"]),
            "FSPEED": n(fl["speed"]), "NB0": n(np.floor(fl["hz"][0] * 3000 + 0.5)), "NBR": n(np.floor((fl["hz"][1] - fl["hz"][0]) * 3000 + 0.5)), "WAVE": n(fl["wave_m"]), "REACH": n(fl["reach_m"])}


def surge_text(rows) -> str:
    """kelp.py surge in Unreal's axes (metres), as lines of HLSL that add each train's travel to `m` at the point p, clock tw."""
    out = []
    for a, w, kx, kz, ph in KW.surge_rows(rows):
        q = np.hypot(kx, kz)
        ku, kv = -kz, kx                                       # world (x, z) -> Unreal (x = -z, y = x)
        out.append(f"m -= float2({ku * a / q:.7g}, {kv * a / q:.7g}) * sin({ku:.7g} * p.x + {kv:.7g} * p.y - {w:.9g} * tw + {ph:.7g});")
    return "\n".join(out)


def code(L, seed, bseed):
    """UV1.y: a frond's length (m), its seed (0..255) and a blade's own seed (0..1, 512ths) in one exact float."""
    Lq = np.clip(np.round(np.asarray(L, float) * 10), 1, 120)
    return Lq * 256 + np.asarray(seed, float) + np.floor(np.asarray(bseed, float) * 512) / 512


def uncode(c):
    c = np.asarray(c, float)
    Lq = np.floor(c / 256)
    seed = np.floor(c - 256 * Lq)
    return Lq * 0.1, seed, c - 256 * Lq - seed


def seed_of(i):
    """A frond's (or a far stand's) seed from its number: 167 is odd, so 256 fronds in a row have 256 seeds."""
    return (np.asarray(i, np.int64) * 167 + 89) % 256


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


def move(water, scene, CP, foot, top, at, S, t, code_=None):
    """The offset (Unreal's axes, cm) of points whose calm place is CP (Unreal, cm) on plants with this foot and top (Unreal z, m) standing at `at`
    (Unreal x, y, m), S metres out along a blade, with UV1.y `code_` (code()), at the water's clock t: kelp.py's frond_move, the rule the shader draws."""
    col = scene["set"]["column"]
    P = from_unreal(np.asarray(CP, float) / 100)
    place = from_unreal(np.stack([at[:, 0], at[:, 1], np.zeros(len(at))], 1))[:, [0, 2]]
    L, seed, bseed = uncode(np.zeros(len(P)) if code_ is None else code_)
    m = KW.frond_move(water, col, P, place, np.asarray(foot, float), np.asarray(top, float), L, t, seed, bseed, np.asarray(S, float), float(scene["water"]["surface"]))
    return to_unreal(m) * 100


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
    """({name: (points world m, faces, uv0, uv1, uv2, uv3, colours)} of the three plant meshes, the same of the two near ones built coarsely for the shadows)."""
    from aquarium.tools import kelp_plant as P
    sc = KW.load()
    geo = KW.geometry(sc)
    forest = calm(seconds)
    f = forest.f
    lengths = np.array([(count - 1) * float(f.rest[first + 1]) for first, count, _ in f.fronds])
    out = _near(P.build(forest, None, None, rock=False), geo["cols"], lengths)
    out.update(_far(sc, geo))
    shade = _near(_coarse_build(forest), geo["cols"], lengths, say="the shadows' copy, ")
    return out, shade


def _coarse_build(forest):
    """The same forest drawn as coarsely as the far plants are (kelp_plant.DETAIL's last row, the small floats, tips and holdfasts) and no other change:
    the same blades, places and colours (build draws its random numbers before it picks a detail), each plant at its own level (so its pieces and widths)."""
    from aquarium.tools import kelp_plant as P
    keep = P.DETAIL, P.float_shape, P.crook, P.holdfast
    fs, cr, hf = keep[1:]
    P.DETAIL = [(row[0], *COARSE) for row in keep[0]]
    P.float_shape, P.crook, P.holdfast = (lambda *a: fs(8, 6)), (lambda seed=0, fine=1: cr(seed, 0)), (lambda R, H, seed=0, detail=1.0: hf(R, H, seed, 0.3))
    try:
        return P.build(forest, None, None, rock=False)
    finally:
        P.DETAIL, P.float_shape, P.crook, P.holdfast = keep


def _near(m, cols, lengths, say=""):
    """{NEAR_BLADES: arrays, NEAR_STEMS: arrays} of one build of the near forest (kelp_plant.build)."""
    from aquarium.tools import kelp_plant as P
    from aquarium.tools import kelp_plant_skin as S
    fo = m["owner"][m["F"][:, 0]]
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
        fid = m["frond"][used]
        has = fid >= 0
        uv1 = np.stack([trail, np.where(has, code(lengths[np.maximum(fid, 0) % len(lengths)], seed_of(fid), np.where(trail > 0, m["bseed"][used], 0.0)), 0.0)], 1)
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
        print(f"{say}{name}: {len(Pw)} points, {len(F)} faces; trail most {trail.max():.2f} m", flush=True)
    return out


def _far(sc, geo):
    """{FAR: arrays}: the far forest and its rafts."""
    from aquarium.tools import kelp_far
    from aquarium.tools import kelp_plant as P
    from aquarium.tools import kelp_plant_skin as S
    out = {}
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
    stand = np.where(raft, len(pl) + (i_r if len(rf) else 0), i_p)                   # each stand its own make: no trail, so no flutter
    uv1 = np.stack([np.zeros(len(Pw)), code(topy - foot, seed_of(stand + 7), 0.0)], 1)
    out[FAR] = (Pw, f["F"], f["uv"] * [1 / S.KINDS, 1], uv1, uv2, U[:, :2], col)
    print(f"{FAR}: {len(Pw)} points, {len(f['F'])} faces; {int(raft.sum())} points on rafts", flush=True)
    return out


# ---------------------------------------------------------------------------------------------------------------- what each TV draws (the cost)
# Each plant mesh was one piece for the whole forest, so each TV drew all 5.1 M triangles, and every shadow level all of them again (25 Dec: 29.5 ms a
# window on the P4000, live 27 frames a second; wip/kelp/engine.md "Cost"). Now each is cut by which TV can ever show a triangle, so the other TV's view
# leaves it out, and by distance, so a shadow level leaves out what it does not cover; what no TV can show (the columns' heights above and below the
# windows) is the same forest built coarsely, which still shades and darkens what is seen (it stays in the game: hidden, Lumen loses it and the column's
# heart grew 5 % brighter), opaque (aq_kelp: the plain material; no mask to test in the shadow's many layers). Tried and left: the seen parts' shadows
# from a coarse copy too (0.8 ms a window, and single blades lit differently).

SEEN_M = 0.40                  # metres: drawn in full within this of a TV's frustum (the plants sway at most 32 cm since 27 Dec, kelp_move_check; and room for the overlap)
SHADE_M = 0.34                 # the coarse forest from this far outside: past the sway (27 Dec, each frond its own make: 0.32 at most), so never in a picture; overlapping the full part, never a gap in a shadow
BANDS = (2.5, 6.0)             # metres behind the glass: kelp_plant.DETAIL's own edges
COARSE = (13, 3, 2, 3)         # blade sections along, across; stipe pieces a link, sides: DETAIL's last row
SHADE = {NEAR_BLADES: "SM_Kelp_ShadeBlades", NEAR_STEMS: "SM_Kelp_ShadeStems", FAR: "SM_Kelp_ShadeStems"}
MATERIAL = {"Blades": "Blade", "Stems": "Plain", "Far": "Plain", "Shade": "Plain"}       # the unseen blades are opaque: only their shadows show


def windows() -> dict:
    """{screen: (eye, glass distance, window middle (y, z), half width, half height)}, Unreal metres, from the TVs' cameras (scene_glb.view_doc)."""
    from aquarium.tools import scene_glb as G
    out = {}
    for k, c in G.view_doc("kelp")["cameras"].items():
        if k in ("south-screen", "north-screen"):
            assert not any(c["rot"]), "a turned camera"
            e = np.asarray(c["loc"], float) / 100
            d = -e[0]
            hw, hh = c["sensor"][0] / 2 / c["focal"] * d, c["sensor"][1] / 2 / c["focal"] * d
            out[k] = (e, d, np.array([e[1] + c["shift"][0] * hw, e[2] + c["shift"][1] * hh]), hw, hh)
    return out


def seen(U, margin, win=None) -> dict:
    """{screen: per point (Unreal metres), whether it lies within `margin` metres of what that TV shows}."""
    out = {}
    for k, (e, d, c, hw, hh) in (win or windows()).items():
        t = d / np.maximum(U[:, 0] - e[0], 1e-3)
        y, z = e[1] + (U[:, 1] - e[1]) * t, e[2] + (U[:, 2] - e[2]) * t
        out[k] = (U[:, 0] > -margin) & (np.abs(y - c[0]) <= hw + margin * t) & (np.abs(z - c[1]) <= hh + margin * t)
    return out


def _sub(arrs, keep):
    Pw, F = arrs[0], arrs[1][keep]
    used = np.unique(F)
    back = np.full(len(Pw), -1, np.int64)
    back[used] = np.arange(len(used))
    return (Pw[used], back[F], *(a[used] for a in arrs[2:]))


def _join(a, b):
    return (np.concatenate([a[0], b[0]]), np.concatenate([a[1], b[1] + len(a[0])]), *(np.concatenate([x, y]) for x, y in zip(a[2:], b[2:])))


def split(made, shade) -> dict:
    """The meshes as drawn: `<name>_<S|N|B><band>` (seen by the south TV, the north, both; band 0 nearer than 2.5 m, 1 to 6 m, 2 beyond) at full detail;
    and `SM_Kelp_Shade<Blades|Stems>_<band>`, the rest, from the coarse build (the far forest's own triangles: it has no coarse build)."""
    win, out, hid = windows(), {}, {}
    south, north = "south-screen", "north-screen"

    def cut(name, arrs, s, band, into):
        for c, keep in (("S", s[south] & ~s[north]), ("N", s[north] & ~s[south]), ("B", s[south] & s[north])):
            for b in range(len(BANDS) + 1):
                if (k := keep & (band == b)).any():
                    into[f"{name}_{c}{b}"] = _sub(arrs, k)

    def put(name, arrs, keep, band):
        for b in range(len(BANDS) + 1):
            if (k := keep & (band == b)).any():
                to = f"{name}_{b}"
                hid[to] = _join(hid[to], _sub(arrs, k)) if to in hid else _sub(arrs, k)
    for name, arrs in made.items():
        U = to_unreal(arrs[0])
        s = {k: v[arrs[1]].any(1) for k, v in seen(U, SEEN_M, win).items()}
        band = np.searchsorted(BANDS, U[arrs[1]].mean(1)[:, 0]) if name != FAR else np.full(len(arrs[1]), len(BANDS))      # the far forest is far: no crumbs
        cut(name, arrs, s, band, out)
        if name == FAR:
            put(SHADE[name], arrs, ~(s[south] | s[north]), band)
    for name, arrs in shade.items():
        U = to_unreal(arrs[0])
        s = {k: v[arrs[1]].any(1) for k, v in seen(U, SHADE_M, win).items()}
        band = np.searchsorted(BANDS, U[arrs[1]].mean(1)[:, 0])
        put(SHADE[name], arrs, ~(s[south] | s[north]), band)
    return {**out, **hid}


def drawn(folder) -> list:
    """[mesh, material, role] of the plant meshes in the folder, as split() named them; role: drawn (seen by a TV) or shade (by none)."""
    import re
    rows = []
    for f in sorted(folder.glob("SM_Kelp_*.glb")):
        if m := re.fullmatch(r"SM_Kelp_(?:Near)?(Blades|Stems|Far)_[SNB][0-9]|SM_Kelp_Shade(?:Blades|Stems)_[0-9]", f.stem):
            rows.append([f.stem, MATERIAL[m.group(1) or "Shade"], "drawn" if m.group(1) else "shade"])
    return rows


def export(seconds=40.0):
    from aquarium.tools import scene_glb as G
    folder = G.folder("kelp")
    made, shade = meshes(seconds)
    parts = split(made, shade)
    for old, _, _ in drawn(folder):                         # a cut of an earlier export that this one does not make again
        if old not in parts:
            (folder / f"{old}.glb").unlink()
    for name, (Pw, F, uv0, uv1, uv2, uv3, col) in {**made, **parts}.items():      # the whole three as well: kelp_move_check reads them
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
    plants = drawn(folder)
    meshes = {**{n: dict(material=m, uv_sets=4) for n, m, _ in plants},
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
            "boulders": boulder_rows(sc), "far": {"plants": int(len(st["plants"])), "rafts": int(len(st["rafts"]))},
            "drawn": [[n, "M_Kelp_" + m, role] for n, m, role in plants]}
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
