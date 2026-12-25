"""The terrarium's meshes and maps for the engine: <workspace>/assets/terrarium/SM_Terrarium_*.glb and T_Terrarium_*.png (24 Dec 2026, stage "shapes").

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_export [4096] [turtle] [log] [ground] [litter] [boa] [limbs] [rocks] [wall] [plants] [moss]      # texels; default: all

SM_Terrarium_Turtle   shell lengths (scale it by the shell's length in metres), nose -Z, up +Y. POSITION is the standing pose; a shader poses it from
    UV0      the sheet
    UV1      LEG: along, lat.   NECK: along, right.   HEAD: right, up.          (SHELL: 0, 0)
    UV2      LEG: thick, part.  NECK: up, part.       HEAD: forward, part.      part: 0 shell; 1, 2, 3, 4 the legs (front left, front right, hind left, hind right); 5 neck; 6 head
    UV3      anchor right, up.   UV4   anchor tail, stay: the loose skin at a limb's and the neck's root: the posed point times (1 - stay) plus the anchor times stay
    colour   r 1 on horn (shell, claws), 0 on skin; g 1 on the eyeballs
  as aquarium/tools/terrarium_turtle.pose does: that function is the shader to write.
SM_Terrarium_Log, SM_Terrarium_Ground_South, _North, SM_Terrarium_Litter_South, _North (both on the maps T_Terrarium_Litter)   metres, in their tank's own frame (x right from the middle of the glass, y up from its middle, z = 0 the glass, the tank at -z).
SM_Terrarium_Limbs_South, _North (T_Terrarium_Bark), _Rocks_ (T_Terrarium_Stone): the map REPEATS, its uv runs past 1.   _Wall_ (each its own map, twice as wide as high),
_Plants_ (T_Terrarium_Leaves; single sheets: two sided, light comes through), _Moss_ (T_Terrarium_Moss; two sided).
SM_Terrarium_Boa      POSITION the coil as the world begins; a shader lays it along SHAPE row 0 as aquarium/tools/terrarium_boa.pose does, from
    UV0      the sheet (T_Terrarium_Boa; the body's v is a share of its length: times metres of body / .45, repeating)
    UV1      body: share of the length from the tail, angle round it (0 belly, pi back).   head, eyes: right, up in head lengths from the snout
    UV2      head, eyes: tail-ward;   part: 0 body, 1 head, 2 eyes
Maps: _C colour (sRGB), _N normal (green up), _R roughness.
"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image

from aquarium.tools import scene_glb as G
from aquarium.tools import terrarium_turtle as T
from aquarium.tools.assets_gltf import linear_to_srgb


def _span(P, F, UV, box):
    """Metres a whole sheet's width and height would be, at the scale the mesh has inside `box` of it (the middle one of its faces)."""
    c = UV[F].mean(1)
    k = np.flatnonzero((c[:, 0] > box[0]) & (c[:, 0] < box[2]) & (c[:, 1] > box[1]) & (c[:, 1] < box[3]))
    if not len(k):
        return None
    a, b, d = (F[k, i] for i in range(3))
    e1, e2, d1, d2 = P[b] - P[a], P[d] - P[a], UV[b] - UV[a], UV[d] - UV[a]
    det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    ok = np.abs(det) > 1e-9 * np.abs(det).max()
    if not ok.any():
        return None
    pu = (e1 * d2[:, 1:] - e2 * d1[:, 1:])[ok] / det[ok, None]
    pv = (e2 * d1[:, :1] - e1 * d2[:, :1])[ok] / det[ok, None]
    w = np.abs(det[ok])

    def middle(x):
        i = np.argsort(x)
        q = np.cumsum(w[i])
        return float(x[i][np.searchsorted(q, q[-1] / 2)])
    return middle(np.linalg.norm(pu, axis=1)), middle(np.linalg.norm(pv, axis=1))


def write_maps(name, maps, P, F, UV, boxes):
    """`boxes`: the parts of the sheet that have a scale of their own (shares, x0 y0 x1 y1)."""
    out = G.folder("terrarium")
    h, w = maps["relief"].shape
    gv, gu = np.gradient(maps["relief"])
    nx, ny = np.zeros((h, w)), np.zeros((h, w))
    for b in boxes:
        s = _span(P, F, UV, b)
        if s is None:
            continue
        r, c = slice(round(b[1] * h), round(b[3] * h)), slice(round(b[0] * w), round(b[2] * w))
        nx[r, c], ny[r, c] = -gu[r, c] * w / s[0], gv[r, c] * h / s[1]
    m = np.sqrt(nx ** 2 + ny ** 2 + 1)
    byte = lambda a: np.rint(np.clip(a, 0, 1) * 255).astype(np.uint8)      # noqa: E731
    for tail, a in (("C", byte(linear_to_srgb(np.clip(maps["color"], 0, 1)))), ("N", byte(np.stack([nx / m, ny / m, 1 / m], -1) * .5 + .5)), ("R", byte(maps["rough"]))):
        f = out / f"T_Terrarium_{name}_{tail}.png"
        Image.fromarray(a).save(f.with_suffix(".part.png"))
        f.with_suffix(".part.png").replace(f)
        print(f.name, a.shape, "%.1f MB" % (f.stat().st_size / 1e6), flush=True)


def turtle(n=2048, maps=True):
    from aquarium.tools import terrarium_turtle_skin as K
    m = T.build()
    P = T.pose(m, **T.stance(**T.REST))
    rigid = m["kind"] == T.SHELL
    p = np.where(rigid[:, None], 0, m["p"])
    part = np.select([rigid, m["kind"] == T.LEG, m["kind"] == T.NECK], [0, 1 + m["leg"], 5], 6).astype(float)
    c = np.zeros((len(P), 4))
    c[:, 3] = 1
    for name, a, b, _ in m["names"]:
        c[a:b, 0] = name in ("carapace", "under", "plastron") or name.startswith("claw")
        c[a:b, 1] = name == "eye"
    f = G.folder("terrarium") / "SM_Terrarium_Turtle.glb"
    G.glb(f, "SM_Terrarium_Turtle", P, m["faces"], G.smooth(P, m["faces"]), [m["uv"], p[:, :2], np.stack([p[:, 2], part], 1), m["anchor"][:, :2], np.stack([m["anchor"][:, 2], m["stay"]], 1)], c)
    print(G.check(f))
    if not maps:
        return
    boxes = [(0, 0, .5, .5), (.5, 0, 1, .5)]
    for cell, bs in (("skin", (T.NECK_AT_, T.FORE_AT, T.HIND_AT, T.SOCK_AT, T.TAIL_AT, T.CLAW_AT)), ("head", (T.HEAD_AT_, T.EYE_AT, T.NOSE_AT))):
        cx, cy = T.CELL[cell]
        boxes += [(cx + b[0] / 2, cy + b[1] / 2, cx + b[2] / 2, cy + b[3] / 2) for b in bs]
    write_maps("Turtle", K.maps(n), P * K.LIFE, m["faces"], m["uv"], boxes)


def boa(n=2048):
    from aquarium.tools import terrarium_boa as B
    m = B.build()
    at = B.still()
    P = B.pose(m, *at)
    head = m["kind"] > 0
    uv1 = m["p"][:, :2]
    uv2 = np.stack([np.where(head, m["p"][:, 2], 0), m["kind"]], 1)
    f = G.folder("terrarium") / "SM_Terrarium_Boa.glb"
    G.glb(f, "SM_Terrarium_Boa", P, m["faces"], G.smooth(P, m["faces"]), [m["uv"], uv1, uv2], np.ones((len(P), 4)))
    print(G.check(f))
    write_maps("Boa", B.maps(n), *_once(P, m["faces"], B.uv_of(m, at[0])), [(0, 0, .5, 1), (.5, 0, 1, .5), (.5, .5, 1, 1)])


def _once(P, F, UV):
    """Every face by itself with its uv brought back to the map's first copy."""
    q = UV[F]
    q = q - np.floor(q.mean(1, keepdims=True))
    return P[F].reshape(-1, 3), np.arange(F.size).reshape(-1, 3), q.reshape(-1, 2)


def squash(name, P):
    """The tank's squash under the waterline (aq_tank_shell.squash, tank_shell_squash.hlsl: nearer the glass by 1 / K) baked into a still mesh's points
    (metres, its tank's frame), exactly as the shader moved each point. Was the set materials' world position offset until 25 Dec: an offset, even one that
    never changes, makes the engine draw every lamp's shadow of the whole set again every frame (17 ms a window on the P4000, wip/terrarium/engine.md "Cost").
    The normals stay the unsquashed points' (the offset never turned them). Reads <workspace>/assets/terrarium/tank_shell.json (terrarium_engine record)."""
    import json
    rec = json.loads((G.folder("terrarium") / "tank_shell.json").read_text())
    tv = "north-screen" if name.endswith("_North") else "south-screen"           # the log is the left TV's
    e = rec["screens"][rec.get("stands_in", {}).get(tv, tv)]
    o, high = e["origin"], e["params"]["Box"][1]
    tanks = [s["squash"] for s in rec["screens"].values()]
    a, b = np.array(tanks[0], float), np.array(tanks[-1], float)
    p = np.asarray(P, float)
    X, Y, Z = -100 * (o[2] + p[:, 2]), 100 * (o[0] + p[:, 0]), 100 * (o[1] + high / 2 + p[:, 1])     # aq_scene.row's place, cm
    t = np.where((np.abs(Y - a[2]) <= np.abs(Y - b[2]))[:, None], a[None], b[None])
    under = ~((Z >= t[:, 1]) | (X <= t[:, 0]) | (np.abs(Y - t[:, 2]) > t[:, 3]))
    X = np.where(under, X + (X - t[:, 0]) * (1.0 / float(rec["k"]) - 1.0), X)
    out = p.copy()
    out[:, 2] = -X / 100 - o[2]
    return out


def still(name, m, boxes, maps=""):
    f = G.folder("terrarium") / f"SM_Terrarium_{name}.glb"
    c = np.ones((len(m["points"]), 4))
    G.glb(f, f"SM_Terrarium_{name}", squash(name, m["points"]), m["faces"], G.smooth(m["points"], m["faces"]), [m["uv"]], c)
    print(G.check(f))
    if maps is not None:
        write_maps(maps or name, m["maps"], *(_once if m.get("tile") else lambda *q: q)(m["points"], m["faces"], m["uv"]), boxes)


def outward(P, F):
    """Every closed piece wound to face out (scene_glb's check, 25 Dec: the litter's leaves were wound inside out), by scene_glb.shells' own rules: points
    at one place (as float32, to 6 places) are one, faces with two corners at one place say nothing, a piece is closed when every edge is met once each
    way. Open pieces are left as they are."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    F = np.array(F, np.int64).reshape(-1, 3)
    at, same = np.unique(np.round(np.asarray(P, np.float32).astype(float), 6), axis=0, return_inverse=True)
    G_ = same.ravel()[F]
    ok = (G_[:, 0] != G_[:, 1]) & (G_[:, 1] != G_[:, 2]) & (G_[:, 0] != G_[:, 2])
    n = len(at)
    a, b = G_.ravel(), np.roll(G_, -1, 1).ravel()
    _, part = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n)), directed=False)
    k = part[G_[:, 0]]
    m = k.max() + 1
    g = G_[ok]
    a, b = g.ravel(), np.roll(g, -1, 1).ravel()
    e, back = a * n + b, b * n + a
    order = np.sort(e)
    wrong = np.isin(e, order[1:][order[1:] == order[:-1]]) | ~np.isin(back, order)
    open_ = np.bincount(np.repeat(k[ok], 3), wrong, m) > 0
    mid = np.stack([np.bincount(k[ok], at[g].mean(1)[:, d], m) for d in range(3)], 1) / np.maximum(np.bincount(k[ok], minlength=m), 1)[:, None]
    p0, p1, p2 = (at[g[:, c]] - mid[k[ok]] for c in range(3))
    vol = np.bincount(k[ok], np.einsum("ij,ij->i", p0, np.cross(p1, p2)), m)
    flip = (vol[k] < 0) & ~open_[k]
    F[flip] = F[flip][:, ::-1]
    print(f"  {int(flip.sum())} faces turned to face out")
    return F


SET = ("Log", "Ground_South", "Ground_North", "Litter_South", "Litter_North", "Limbs_South", "Limbs_North", "Rocks_South", "Rocks_North",
       "Wall_South", "Wall_North", "Plants_South", "Plants_North", "Moss_South", "Moss_North")


def squash_made():
    """Once, 25 Dec: the set's glbs made before squash() was in still(), squashed in place. Only a glb whose stamp is still the one terrarium.json imported
    (made unsquashed) is touched, so it can never be squashed twice."""
    import json
    spec = json.loads((G.folder("terrarium") / "terrarium.json").read_text())["meshes"]
    for name in SET:
        f = G.folder("terrarium") / f"SM_Terrarium_{name}.glb"
        s = f.stat()
        if spec[f"SM_Terrarium_{name}"]["stamp"] != f"{s.st_size}:{s.st_mtime_ns}":
            print(f"{f.name}: not the glb terrarium.json imported; left alone")
            continue
        m = G.read(f)
        uvs = [m[k] for k in sorted(k for k in m if k.startswith("TEXCOORD_"))]
        G.glb(f, m["name"], squash(name, m["POSITION"]), m["faces"], m["NORMAL"], uvs, np.asarray(m["COLOR_0"], float) / 255)


def main(which):
    if which == ["squash"]:
        return squash_made()
    n = 4096
    if which and which[0].isdigit():
        n, which = int(which[0]), which[1:]
    if not which or "turtle" in which:
        turtle(n // 2, maps="nomaps" not in which)
    if not which or "log" in which:
        from aquarium.tools import terrarium_wood as W
        still("Log", W.log(n), [p[1] for p in W.PIECES])
    if not which or "ground" in which:
        from aquarium.tools import terrarium_ground as GR
        for k, name in enumerate(("Ground_South", "Ground_North")):
            m = GR.ground(k, n)
            room = GR.enclosure(k)
            top = room.depth / (room.depth + GR.SKIRT)
            still(name, m, [(0, 0, 1, top), (0, top, 1, 1)])
            del m
            GR.ground.cache_clear()
    if not which or "litter" in which:
        from aquarium.tools import terrarium_litter as LI
        third = 1 / 3
        boxes = [(j * third, i * third, (j + 1) * third, (i + 1) * third) for i in (0, 1) for j in (0, 1, 2)] + [(0, 2 * third, 1, 1)]
        for k, name in enumerate(("Litter_South", "Litter_North")):
            m = dict(LI.litter(k))
            m["faces"] = outward(m["points"], m["faces"])
            still(name, m, boxes, maps=None if k or "nomaps" in which else "Litter")

    if not which or "boa" in which:
        boa(n // 2)
    from aquarium.tools import terrarium_plants as PL
    from aquarium.tools import terrarium_rest as RE
    five = [(j / PL.GRID, i / PL.GRID, (j + 1) / PL.GRID, (i + 1) / PL.GRID) for i in range(PL.GRID) for j in range(PL.GRID)]
    for word, make, maps, boxes in (("limbs", RE.limbs, "Bark", [(0, 0, 1, 1)]), ("rocks", RE.rocks, "Stone", [(0, 0, 1, 1)]), ("wall", lambda k: RE.wall(k, n // 2), None, [(0, 0, 1, 1)]),
                                    ("plants", PL.plants, "Leaves", five), ("moss", RE.moss, "Moss", [(0, 0, .5, 1), (.5, 0, 1, 1)])):
        if which and word not in which:
            continue
        for k, side in enumerate(("South", "North")):
            still(f"{word.capitalize()}_{side}", make(k), boxes, maps="" if maps is None else maps if k == 0 else None)


if __name__ == "__main__":
    main(sys.argv[1:])
