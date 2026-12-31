"""The big tank's first picture for Unreal: writes <workspace>/assets/big-tank/ (meshes, textures, bigtank.json), which aquarium/unreal/Python/
aq_bigtank.py reads. No Unreal and no graphics card needed. Shape, skin, tank and behaviour are read from their own modules, never copied.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export [manta] [set] [spec]       # default: all three

The manta's mesh follows docs/AQUARIUM.md: nose -Z, back +Y, 1 m from wing tip to wing tip at scale 1, so an instance's scale is its span in metres.
Its origin is the point the behaviour turns it about (bigtank_manta.CENTRE), not its middle. Vertex data:
  UV0      where it is on the sheet: the belly's map in the upper half, the back's in the lower, GUTTER texels in from the edges
  UV1      the wing's axis there: how far aft of the origin, and its slope across the span (body lengths): bigtank_manta_move.hlsl
  colour   r the square root of a plain part's colour, g 1 on plain parts (head fins, mouth, eyes, tail, back fin), b 1 on the eyeball
"""
from __future__ import annotations

import functools
import json
import math
import struct
import sys
import time

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from aquarium.tools import bigtank_behave as B
from aquarium.tools import bigtank_manta as M
from aquarium.tools import bigtank_manta_skin as K
from aquarium.tools import bigtank_tank as T
from aquarium.tools import unreal_run as ur
from aquarium.tools.assets_gltf import image, linear_to_srgb, srgb_to_linear
from aquarium.tools.common import assets, win

OUT = assets() / "big-tank"
SHEET, GUTTER = 4096, 32
FULL = 1.3                                    # the largest share of the stroke that an instance can ask for: Amp 1
# Towards the lamps (across, up, towards the room). They stand over the water, all but upright from the room (8 degrees into the tank, tried first, left a flank black): a back is
# lit, a flank that faces the room is in shade and takes only the blue from the sides and what the sand sends up. Until 24 Dec they leaned 17 degrees
# towards the room ([.22, .93, .29], as bigtank_film lights the animals): every flank facing the room took 0.29 of the lamps directly, which is the light
# of a flash from the viewer's side, and the grey ball of bigtank_look read top 2.7 times its side, two thirds of the side's light being the lamps' own
LAMP = np.array([.20, .97, .04]) / np.linalg.norm([.20, .97, .04])


def glb(path, name, points, faces, normals, uvs, colours):
    """One mesh, no material: positions, normals, any number of UV sets, 8-bit vertex colours."""
    blob, views, acc = bytearray(), [], []

    def add(a, ctype, kind, target, **extra):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target})
        blob.extend(a.tobytes())
        acc.append({"bufferView": len(views) - 1, "componentType": ctype, "count": len(a), "type": kind, **extra})
        return len(acc) - 1

    p = np.asarray(points, "<f4")
    at = {"POSITION": add(p, 5126, "VEC3", 34962, min=p.min(0).tolist(), max=p.max(0).tolist()), "NORMAL": add(np.asarray(normals, "<f4"), 5126, "VEC3", 34962)}
    for i, uv in enumerate(uvs):
        at[f"TEXCOORD_{i}"] = add(np.asarray(uv, "<f4"), 5126, "VEC2", 34962)
    at["COLOR_0"] = add(np.rint(np.clip(colours, 0, 1) * 255).astype("u1"), 5121, "VEC4", 34962, normalized=True)
    index = add(np.asarray(faces, "<u4").reshape(-1), 5125, "SCALAR", 34963)
    doc = {"asset": {"version": "2.0", "generator": "screen-machine aquarium"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": name}],
           "meshes": [{"name": name, "primitives": [{"attributes": at, "indices": index}]}], "accessors": acc, "bufferViews": views,
           "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    part = path.with_suffix(".part")
    part.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js
                     + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    part.replace(path)
    print(f"{path.name}: {len(p)} points, {len(faces)} faces, {path.stat().st_size / 1e6:.1f} MB", flush=True)


def smooth(P, F):
    """Normals shared by points at one place."""
    _, same = np.unique(np.round(P, 6), axis=0, return_inverse=True)
    same = same.ravel()
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    n = np.zeros((same.max() + 1, 3))
    for i in range(3):
        np.add.at(n, same[F[:, i]], fn)
    n[np.linalg.norm(n, axis=1) < 1e-14] = (0, 1, 0)                   # a point with no face of any size round it: any direction but none
    n = n[same]
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def outward(s):
    """The faces wound so that every part's outside is its front: anticlockwise from outside, as glTF wants."""
    P, F, skin = s["points"], s["faces"].copy(), s["skin"]
    link = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), (len(P), len(P)))
    _, part = connected_components(link, False)
    fp = part[F[:, 0]]
    report = []
    for k in np.unique(fp):
        m = fp == k
        f, q = F[m], P[part == k]
        n = np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])
        kind = int(skin[f[0, 0]])
        if kind >= 0:
            way, what = n[:, 1].sum() * (1 if kind else -1), ("belly", "back")[kind]
        elif np.ptp(q[:, 0]) > M.MOUTH and np.abs(q[:, 0].mean()) < .01:      # the mouth's lining is seen from in front
            way, what = -n[:, 2].sum(), "mouth"
        elif np.abs(q[:, 0]).max() < .01 and np.abs(q[:, 0].mean()) > 1e-4:   # a side of the back fin
            way, what = n[:, 0].sum() * np.sign(q[:, 0].mean()), "fin"
        else:
            way, what = (n * (P[f].mean(1) - q.mean(0))).sum(), "round"
        if way < 0:
            F[m] = f[:, ::-1]
        report.append(what + ("*" if way < 0 else ""))
    print("parts (* turned round):", " ".join(report), flush=True)
    return F


def sheet_uv(flat, skin):
    room = SHEET // 2 - 2 * GUTTER
    v = GUTTER + np.clip(flat[:, 1] / K.LENGTH, 0, 1) * room + np.where(skin == 0, 0, SHEET // 2)
    return np.stack([(flat[:, 0] + M.HALF) / (2 * M.HALF), v / SHEET], -1)


def sheet(belly, back):
    """Two maps on one square sheet, their edges carried on into the gutters."""
    def fit(a):
        one = lambda c: np.asarray(Image.fromarray(c.astype(np.float32), "F").resize((SHEET, SHEET // 2 - 2 * GUTTER), Image.Resampling.LANCZOS))
        a = one(a) if a.ndim == 2 else np.stack([one(a[..., i]) for i in range(a.shape[2])], -1)
        return np.pad(a, ((GUTTER, GUTTER),) + ((0, 0),) * (a.ndim - 1), "edge")
    return np.concatenate([fit(belly), fit(back)])


def slopes(gx, gz):
    """A normal map in glTF's sense: u along x, v along z (down the picture), green up the picture."""
    n = np.stack([-gx, gz, np.ones_like(gx)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5


def save(a, name):
    image(a).save(OUT / name, compress_level=1)
    print(f"{name}: {a.shape[1]}x{a.shape[0]}", flush=True)


LOOKS = {"oceanic": 1}                        # the manta's other kinds, as the plug-in finds them: mesh <name>_v<n> with its own material (docs/AQUARIUM.md)


def manta(kind="reef"):
    """The reef kind is the species' own mesh and maps; another kind is SM_BigTankManta_v<n> and bigtank_manta_<kind>_*.png (it shares the grain)."""
    t0 = time.time()
    mesh_name = "SM_BigTankManta" + (f"_v{LOOKS[kind]}" if kind != "reef" else "")
    file = lambda what: f"bigtank_manta_{what}.png" if kind == "reef" else f"bigtank_manta_{kind}_{what}.png"       # noqa: E731
    s = M.shape(481, 140, kind)
    P, F, skin = s["points"], outward(s), s["skin"]
    flat = np.where((skin < 0)[:, None], np.stack([P[:, 0], P[:, 2] + M.CENTRE], -1), s["flat"])
    a = np.minimum(np.abs(P[:, 0]), M.HALF)
    line = np.stack([M.LEAD(a) * .65 + M.TRAIL(a) * .35 - M.CENTRE, M.LEAD(a, 1) * .65 + M.TRAIL(a, 1) * .35], -1)
    plain, grey = skin < 0, s["colours"].mean(1)
    ball = plain & (np.abs(np.abs(P[:, 0]) - .1935) < .012) & (grey < .01) & (P[:, 2] < -.2)      # the eyes' dark balls, where bigtank_manta.shape puts them
    colour = np.stack([np.sqrt(grey), plain, ball, np.ones(len(P))], -1)
    print(f"eyeball points: {ball.sum()}")
    glb(OUT / f"{mesh_name}.glb", mesh_name, P / (2 * M.HALF), F, smooth(P, F), [sheet_uv(flat, skin), line], colour)

    m = K.maps(kind, SHEET)
    print(f"maps {time.time() - t0:.0f}s", flush=True)
    h, w = m["belly"][1].shape
    per = w / (2 * M.HALF)
    x, z = np.abs((np.arange(w) + .5) / per - M.HALF), (np.arange(h) + .5) / per
    lead, trail = M.LEAD(np.minimum(x, M.HALF)), M.TRAIL(np.minimum(x, M.HALF))
    v = np.clip((z[:, None] - lead) / np.maximum(trail - lead, 1e-3), 0, 1)
    thick = M.THICK(np.minimum(x, M.HALF)) * v ** .5 * (1 - v) ** .95 / .447
    thin = np.exp(-thick / .008)
    save(linear_to_srgb(sheet(m["belly"][0], m["back"][0])), file("colour"))
    grads = [np.gradient(m[k][1], axis=(1, 0)) for k in ("belly", "back")]
    g = [sheet(*(np.clip(grad[i] * per, -2, 2) for grad in grads)) for i in (0, 1)]
    print("steepest relief (99.9 %):", [round(float(np.percentile(np.abs(q[::4, ::4]), 99.9)), 2) for q in g])
    save(slopes(*g), file("normal"))
    surf = []
    for k, base in (("belly", .38), ("back", .42)):
        r = m[k][1]
        low = r - gaussian_filter(r[::4, ::4], .016 * per / 4).repeat(4, 0).repeat(4, 1)[:h, :w]
        cavity = np.clip(1 + low * 90, .35, 1)
        fine = r - gaussian_filter(r, 5)
        surf.append(np.stack([np.clip(base + 260 * np.abs(fine) + .25 * (1 - cavity), .25, .9), cavity, thin], -1))
    save(sheet(*surf), file("surf"))
    if kind != "reef":
        print(f"manta {kind} done in {time.time() - t0:.0f}s", flush=True)
        return
    rng = np.random.default_rng(4)                                    # the hide's own grain, a hand's breadth a tile
    q = sum(gaussian_filter(rng.normal(size=(512, 512)), a, mode="wrap") * a * b for a, b in ((1.2, 1), (3, .8), (8, .5)))
    q /= q.std()
    gz, gx = ((np.roll(q, -1, i) - np.roll(q, 1, i)) for i in (0, 1))
    save(slopes(gx * .3, gz * .3), "bigtank_grain.png")
    print(f"manta done in {time.time() - t0:.0f}s", flush=True)


def _field(rng, shape, size):
    """Soft random relief, spread 1, with features of about `size` cells."""
    m = int(4 * size)                                                   # cut from a larger one: at its edge a blurred field is far rougher
    q = gaussian_filter(rng.normal(size=(shape[0] + 2 * m, shape[1] + 2 * m)), size)[m:-m, m:-m]
    return np.clip((q - q.mean()) / q.std(), -2.2, 2.2)


def grid(p):
    n, m = p.shape[:2]
    i = np.arange((n - 1) * m).reshape(n - 1, m)[:, :-1].ravel()
    return p.reshape(-1, 3), np.concatenate([np.stack([i, i + m, i + 1], 1), np.stack([i + 1, i + m, i + m + 1], 1)])


# The new rockwork (24 Dec) and the sand banked against it have names of their own, beside the first set's SM_BigTankSand and SM_BigTankRock: False, the
# live level keeps the first set and only a still with `rockwork` in its pose shows the new one; True, the live level has it (then: spec, and a `live` job)
ROCKWORK = True
BANKED, CRAG = "SM_BigTankSandBanked2", "SM_BigTankCrag2_"              # the second version (sunk further, rubble)
FIRST = {"sand": "SM_BigTankSandBanked", "rocks": ["SM_BigTankCrag_" + g for g in "abcde"]}      # what the live level has until the second is in the project
SECOND = {"sand": BANKED, "rocks": [CRAG + g for g in "abcde"], "first": FIRST}                    # and this one until the third is: the ledges (bigtank_ledge.py)
LEDGED, LEDGE = "SM_BigTankSandLedge", "SM_BigTankLedge_"


def scenery():
    """The floor of sand, and the built rock. The back wall is a plane in the level, painted the water's colour (aq_bigtank.level)."""
    from aquarium.tools import bigtank_rock
    _, floor = T.panes()
    groups, boxes = bigtank_rock.build(floor)
    sand_floor(BANKED, floor, lambda X, Z: (bigtank_rock.drift(X, Z, groups, floor), None))
    rockwork("rocks_built.json", CRAG, groups, boxes)


def ledges():
    """The third set: the ledges, and the sand and gravel banked against them (bigtank_ledge.py)."""
    from aquarium.tools import bigtank_ledge
    _, floor = T.panes()
    made, boxes, maps = bigtank_ledge.build(floor)
    sand_floor(LEDGED, floor, lambda X, Z: bigtank_ledge.drift(X, Z, maps))
    rockwork("ledges_built.json", LEDGE, made, boxes)


def sand_base(floor):
    """The floor's own swells and ripples, before anything is banked on it: the grid (X, Z) and its height, metres."""
    rng = np.random.default_rng(8)
    half = T.across() / 2
    side = np.arange(18, half + .39, .4)                               # far to the sides, seen only at a slant and through 20 m of water: coarser
    x, z = np.concatenate([-side[::-1], np.arange(-17.92, 17.93, .08), side]), np.arange(-T.BACK - 2, .30, .08)
    X, Z = np.meshgrid(x, z)
    shape = X.shape
    swell, ripple = _field(rng, shape, 28), _field(rng, shape, 5)
    y = floor + .05 * swell + .008 * ripple + .010 * np.sin(2 * np.pi * (Z / .34 + .25 * swell)) * np.clip(.6 + .5 * _field(rng, shape, 18), 0, 1)
    return X, Z, y


def sand_floor(name, floor, laid):
    """laid(X, Z): metres of sand to add there, and how much gravel lies there (0..1; it goes into the green as 1 less it) or None."""
    X, Z, y = sand_base(floor)
    more, stones = laid(X, Z)
    y = y + more
    y = y - np.maximum(y - floor, 0) * np.clip(1 + Z / 1.5, 0, 1)                          # never above the room's floor at the glass
    # (it reaches 2 m past the wall, and is as wide as the windows see: T.across)
    p, f = grid(np.stack([X, y, Z], -1))
    n = smooth(p, f)
    if n[:, 1].mean() < 0:
        f, n = f[:, ::-1], -n
    uv = p[:, [0, 2]] / 4
    open_ = np.clip(1 - 2.5 * (gaussian_filter(y, 3) - y), .6, 1).ravel()
    one = np.ones(len(p))
    glb(OUT / f"{name}.glb", name, p, f, n, [uv], np.stack([open_, one if stones is None else 1 - stones.ravel(), one, one], -1))


def rockwork(file, CRAG, groups, boxes):
    """The built rock: scans of real rock, a mesh a group."""
    for g in groups:
        name = CRAG + (g["name"] or "a")
        glb(OUT / f"{name}.glb", name, g["p"], g["f"], g["n"], [g["p"][:, [0, 1]] / 4], g["c"])
    # rocks.json is what the live level has (the animals keep clear of its boxes): copied from this one when these rocks are in it
    (OUT / file).write_text(json.dumps({"about": "metres, the world's axes (y up from the TVs' middle, z negative into the water): the boxes an animal keeps out of",
                                                "meshes": [CRAG + (g["name"] or "a") for g in groups],
                                                "boxes": [{k: v if k == "group" else [round(float(q), 2) for q in v] for k, v in b.items()} for b in boxes]}, indent=1))


def waves(n=14, seed=5, shortest=.38, longest=1.7, slope=.055):
    """(kx, ky, amplitude m, angular frequency, phase): the tank's low surface waves, for the net of light under the lamps."""
    r = np.random.default_rng(seed)
    k = 2 * np.pi / (shortest * (longest / shortest) ** ((np.arange(n) + r.uniform(0, 1, n)) / n))
    a = np.arange(n) * 2.39996 + r.uniform(-.3, .3, n)
    return np.stack([k * np.cos(a), k * np.sin(a), slope * math.sqrt(2 / n) / k, np.sqrt(9.81 * k) * .55, r.uniform(0, 2 * np.pi, n)], 1).round(6).tolist()


def pose(panes, floor):
    """The first manta of the behaviour's own cast at the moment its sweep brings it across the south TV's glass, belly to the room."""
    mid = panes["south-screen"]["mid"][0]
    who, best = B.cast([p["mid"][0] for p in panes.values()])[0], None
    for i in range(24 * 48):
        who.step(1 / 48)
        if who.do == "sweep" and who.pos[2] > -2.5:
            off = abs(who.pos[0] - mid)
            if best is None or off < best[0]:
                lean = np.clip(who.w / .42, -1, 1) * .26
                best = (off, who.t, who.pos + who.A[:, 1] * who.heave, who.A.copy(), who.phase % 1, who.effort, lean / .3, who.held, who.span, who.tail_x.copy())
    if best is None:
        raise SystemExit("the first manta never swept past the south TV")
    _, t, at, A, phase, effort, bend, held, span, tail = best
    print(f"pose at {t:.1f}s: at {at.round(2)}, belly towards the room {-A[2, 1]:.2f}, held {held:.2f}, effort {effort:.2f}, bend {bend:.2f}, tail {tail.round(2).tolist()}")
    pair = lambda v: [round(float(v), 5)] * 2                           # a still: the last frame is this one
    # the plug-in's layout: phase, amp, bend, pect, pamp (held), seed, variant, k1 k2 k3 (not the still's), the tail's twelve and their fine parts; all but two as now, before
    floats = [*pair(phase), *pair(effort / FULL), *pair(bend), 0, 0, *pair(held), .3, 0, *[0] * 6, *[x for v in tail.ravel() for x in pair(v)], *[0] * 24]
    return [*ur.placed(A * span, at), *floats], span


MOTES, MOTE_BOX = 8000, (7.0, 14.0)       # the specks in the water (0: none), and their box: metres in from the glass, metres along it (its height is the water's)


@functools.lru_cache(1)
def floor_m():
    return T.panes()[1]


def motes():
    """SM_BigTankMotes: MOTES quads for bigtank_motes_move.hlsl, which places, moves and turns them to the eye; a vertex's colour is its speck's four
    random numbers. Their places here only give the mesh its size (a cube as long as the box, so the importer's turn does not matter)."""
    import trimesh
    rng = np.random.default_rng(23)
    p = rng.uniform(-.5, .5, (MOTES, 3)) * max(MOTE_BOX)
    v, uv = np.repeat(p, 4, 0), np.tile([[0, 0], [1, 0], [1, 1], [0, 1]], (MOTES, 1)).astype(float)
    q = np.arange(MOTES)[:, None] * 4
    t = trimesh.Trimesh(v + (uv[:, [0, 1, 1]] - .5) * (1e-4, 1e-4, 0), np.concatenate([q + (0, 1, 2), q + (0, 2, 3)]), process=False,     # not degenerate, or the importer drops them
                        visual=trimesh.visual.TextureVisuals(uv=uv))
    t.visual.vertex_attributes["color"] = np.repeat(rng.integers(0, 256, (MOTES, 4)), 4, 0).astype("u1")
    t.export(OUT / "SM_BigTankMotes.glb")
    print(f"SM_BigTankMotes.glb: {MOTES} specks")


def numbers():
    """What the shaders are filled in with."""
    return {"BT_HALF": M.HALF, "BT_ROOT": M.ROOT, "BT_LAG": M.LAG, "BT_SKEW": float(M.SKEW), "BT_TWIST": float(M.TWIST), "BT_K0": float(M.K[0]), "BT_K1": float(M.K[1]),
            "BT_BL_CM": 2 * M.HALF / 100, "BT_TAILZ": M.TAIL_Z, "BT_TAILK": M.TAIL_K, "BT_TAILSEGS": M.TAIL_SEGS, "BT_TAILRUN": M.TAIL_LEN / M.TAIL_SEGS, "BT_LOSS": T.LOSS.tolist(), "BT_LOSS_FOG": float(T.LOSS.min()), "BT_WATER": T.WATER.tolist(),
            "BT_DEEP": T.DEEP, "BT_FLOOR": floor_m(), "BT_TO_LAMP": (ur.C @ LAMP).tolist(), "BT_GAIN": 3.5, "BT_BEAM": [.0125, .30, .80], "BT_SHARE": .60, "BT_GRAIN": [25.0, 28.0],
            # the look of the set (owner, 24 Dec): BT_VEIL the water's own light by sight line: how fast it darkens below level, brightens above it, and the
            # pool of lamplight ahead; BT_NET the net of light on things: how strong (it was .65), how much larger than the waves make it, how soft;
            # BT_FALL the lamps' light just under the surface and what a metre of depth takes; BT_BACK the painted wall
            "BT_VEIL": [2.2, 1.0, .20], "BT_NET": [.16, 1.7, .6], "BT_DAPPLE": [1.05, .45, 14.0], "BT_DAPPLE_DEPTH": [0.8, 2.8], "BT_FALL": [1.05, .09], "BT_BACK": T.BACK,
            # lit as the big tanks are (aquarium/handover/big-tank-rendering.md, section 3): spots over the front, a weak flood behind. BT_FRONT: metres in
            # from the glass where the spots end and where only the flood is left; BT_FLOOD: the flood against a spot's 2; BT_DIM: the light that comes
            # through the surface behind the spots against in front of them (the water's own light behind them is BT_BEHIND, below)
            "BT_FRONT": [6.0, 18.0], "BT_FLOOD": .32, "BT_DIM": .30,
            # Live (24 Dec) the far floor and the wall's foot were a dark stripe with edges: the spots ended over 8 to 13 m, which the eye sees as
            # a twelfth of the picture's height, and the wall's foot rose over 2 m. BT_FRONT is 6 to 18 m and the foot 3.5 m for that, and BT_VEIL's
            # first number 3.8 (it was 4.8). BT_BEAM's red follows the water's loss and the lamps' colour (bigtank_tank.py), so the far water keeps its colour
            # The foot's share goes with the far sand's own darkening (bigtank_ground.hlsl): .08 with that at .35; with it at .6, .08 left the wall
            # 18% under the floor's edge and .5 12% over it. BT_DAPPLE (first try .70, .45, 6 over 1 to 3.5 m): a plate .5 m down carried 1.48 from
            # brightest to darkest and one 2 m down 2.07, the wrong way round
            # BT_BEHIND (24 Dec, the black cards of bigtank_look): the water's own light behind the spots against in front of them, by colour, and
            # BT_SHARE with it. The blue flood lights the far water and the wall; the water at the glass is clear. Before (.30 behind, share .56)
            # most of the water's light lay in the first 8 m, in front of every animal: a black card 10 m in stood at .76 of the water beside it
            # and a manta's lit back passed it. Tried at 3 with share .243: the cards .07 .13 .29 .40, but the open water half as bright again; at 2 with .207: .08 .15 .35 .45 and the water as it was. BT_FOOT (at .5 the wall stood 15% over the floor's edge, a line): the wall's light at its foot and how high that reaches (m), so the floor's far edge is lost
            # BT_WALL (24 Dec, a clear show tank: a black card is to read about 0.1 of the water beside it at 5 m, 0.2 to 0.25 at 10 m, under 0.5 at
            # 18 m; it read .17 / .36 / .48 at 5 / 10 / 15 m): the water's own light in front of things came down by four tenths (BT_SHARE .207 to .12) and
            # the wall, which is where a clear tank's far colour comes from, makes up what the far water lost; the surface mirrors the wall and takes it too
            # Owner, 24 Dec 09:47, on the live tank (cards .08 .15 .35 .45 at 2 5 10 15 m): too clean. So the water has a body again (BT_SHARE .60, the wall no
            # brighter than the water in front of it), but not the flat one of the first look: BT_HAZE makes it carry the light. How bright it is just
            # under the surface and at the floor, how much of it hangs under the lamps' pools, how patchy it is
            "BT_BEHIND": [1.2, 1.2, 1.1], "BT_FOOT": [floor_m(), .33, 3.5], "BT_WALL": .90, "BT_HAZE": [1.45, .50, .55, .30], "BT_NEAR": [.40, 3.0, 8.0], "BT_MURK": [125.0, 1.03, .72], "BT_MURK_FROM": [1.5, 6.0],
            # look, round two (24 Dec). BT_SHAFT, the shafts of light in the water (bigtank_shafts.hlsl): strength (0: none, and the level leaves the
            # sheet out), how far in they are walked (m), (not read), what a metre of depth takes from them. BT_MOTE, the specks that
            # hang in the water (bigtank_motes*.hlsl): light (0: none), their drift along the glass cm/s, size; their box and its middle, cm
            # BT_SHAFT_FROM: where the shafts fan from (a direction: into the tank, across, up); BT_SHAFT_LOW: the floor (m) and how far above it they fade out
            # BT_CURTAIN: how far in the two rows of shafts hang (m); BT_LINES and BT_LINES_SOFT: the net of light where the surface is calm and where it
            # is lively (bt.lively): its strength .75 to 1.9 (of BT_NET: half of what was "overdone" at .65), its focus .55 to 1.35, its lines' softness .30 to .06
            "BT_SHAFT": [.20, 13.0, 0.0, .36], "BT_CURTAIN": [8.5, 12.5], "BT_LINES": [.75, 1.9, .55, 1.35], "BT_LINES_SOFT": [.30, .06], "BT_SHAFT_FROM": [.40, .18, .90], "BT_SHAFT_LOW": [floor_m(), 3.6], "BT_SHAFT_OVER": [6.0, 14.0], "BT_SHAFT_DOWN": [-.01, .18], "BT_MOTE": [2.6, 2.5, 1.3],
            "BT_MOTE_BOX": [MOTE_BOX[0] * 100, MOTE_BOX[1] * 100, (T.DEEP - floor_m()) * 100 - 10],
            "BT_MOTE_AT": [MOTE_BOX[0] * 50 + 15, 0.0, (T.DEEP + floor_m()) * 50],
            # the most of the sheet that a metre of a manta of 1 m span can take, across (all of it) or along (its half less the gutters, for K.LENGTH)
            "BT_SHEET": max(1.0, (SHEET // 2 - 2 * GUTTER) / SHEET * 2 * M.HALF / K.LENGTH)}


def spec():
    panes, floor = T.panes()
    row, span = pose(panes, floor)
    grey = lambda f, want: [round(float(v), 4) for v in np.array(want) / srgb_to_linear(np.asarray(Image.open(f).convert("RGB").resize((64, 64)), float) / 255).mean((0, 1))]
    env = assets() / "environment"
    texture = {n: {"file": win(f), "kind": k, "stamp": ur.stamp(f)} for n, f, k in (
        ("T_BigTankMantaColour", OUT / "bigtank_manta_colour.png", "color"), ("T_BigTankMantaNormal", OUT / "bigtank_manta_normal.png", "normal"),
        ("T_BigTankMantaSurf", OUT / "bigtank_manta_surf.png", "linear"), ("T_BigTankGrain", OUT / "bigtank_grain.png", "normal"),
        ("T_BigTankSand", env / "reef_sand_base.jpg", "color"), ("T_BigTankSandNormal", env / "reef_sand_normal.jpg", "normal"),
        ("T_BigTankRock", env / "live_rock_base.jpg", "color"), ("T_BigTankRockNormal", env / "live_rock_normal.jpg", "normal"))}
    sky = OUT / "bigtank_sky.hdr"
    # lamps' glow above, water round, the dim deep below (the sand hides that one; what comes up is the lamps' light off the sand, BOUNCE in aq_bigtank.py).
    # The round was [.07, .26, .58] until the lamps stood over the tank (LAMP, 24 Dec): it is now the only light on a flank that faces the room
    # ([.175, .65, 1.45] left the grey ball's side at a ninth of its top, as dark as its underside)
    ur.make_sky(sky, *(np.array(c) for c in ([1.05, 1.5, 1.7], [.30, 1.10, 2.4], [.07, .15, .22])))
    texture["T_BigTankSky"] = {"file": win(sky), "kind": "hdr", "stamp": ur.stamp(sky)}
    third = (OUT / "ledges_built.json").exists()
    sand = LEDGED if third else BANKED
    new = json.loads((OUT / ("ledges_built.json" if third else "rocks_built.json")).read_text())["meshes"] if third or (OUT / "rocks_built.json").exists() else []
    entry = {n: {"folder": "BigTank", "file": win(OUT / f"{n}.glb"), "stamp": ur.stamp(OUT / f"{n}.glb"), "nanite": True} for n in ([sand, *new] if new else [])}
    mesh = {n: {"folder": "BigTank", "file": win(OUT / f"{n}.glb"), "stamp": ur.stamp(OUT / f"{n}.glb"), "nanite": True}
            for n in ("SM_BigTankManta", "SM_BigTankSand", "SM_BigTankRock")}
    looks = {}                                                          # the other kinds that have been exported: their meshes and maps go in with the rest
    for kind, n in LOOKS.items():
        files = {w: OUT / f"bigtank_manta_{kind}_{w}.png" for w in ("colour", "normal", "surf")}
        if (OUT / f"SM_BigTankManta_v{n}.glb").exists() and all(f.exists() for f in files.values()):
            tex = {w: f"T_BigTankManta{kind.capitalize()}{w.capitalize()}" for w in files}
            for w, k in (("colour", "color"), ("normal", "normal"), ("surf", "linear")):
                texture[tex[w]] = {"file": win(files[w]), "kind": k, "stamp": ur.stamp(files[w])}
            name = f"SM_BigTankManta_v{n}"
            mesh[name] = {"folder": "BigTank", "file": win(OUT / f"{name}.glb"), "stamp": ur.stamp(OUT / f"{name}.glb"), "nanite": True}
            looks[kind] = {"mesh": name, "material": f"MI_BigTankManta{kind.capitalize()}",
                           "textures": {"ColourTex": tex["colour"], "NormalTex": tex["normal"], "SurfTex": tex["surf"]}}
    P = M.shape(121, 40)["points"]
    move = max(float(np.linalg.norm(M.stroke(P, q, FULL, FULL) - P, axis=1).max()) for q in np.linspace(0, 1, 48, False))
    move = max(move, M.TAIL_FAR)       # the tail curled as far as it goes
    cams = {}
    stand = T.standing()                                                  # the stills' eye: somebody in front of the screen (24 Dec)
    for name, w in stand.items():
        half, high = w["width"] / 2, w["width"] * 9 / 32
        c = [w["mid"] + d for d in ([-half, -high, 0], [half, -high, 0], [-half, high, 0])]
        cams[name] = ur.camera(dict(zip(("eye", "ll", "lr", "ul"), (w["eye"], *c))))
    # two more poses for stills: the processor's own belly still (bigtank_film `belly`: face on, gliding, through a window straight ahead of the eye),
    # and head on through the south TV with the wings at the top of an ordinary stroke (effort 1), which shows that the engine's stroke is the film's
    still = lambda v: [round(float(v), 5)] * 2
    floats = lambda phase, amp, held, tail=(0, 0): [*still(phase), *still(amp / FULL), 0, 0, 0, 0, *still(held), .3, 0, *[0] * 6, *[*still(tail[0]), *still(tail[1])] * M.TAIL_SEGS, *[0] * 24]
    wide, tv = 1.59 * 2 * M.HALF, stand["south-screen"]
    eye = np.asarray(tv["eye"], float)

    def through(x, y, z):
        """The place that shows at (x, y) of the south TV's picture (-.5 .. .5 across and up) at depth z."""
        aim = np.array([tv["mid"][0] + x * tv["width"], tv["mid"][1] + y * tv["width"] * 9 / 16, tv["mid"][2]])
        return eye + (aim - eye) * (eye[2] - z) / (eye[2] - aim[2])

    head_on, side_on = through(.05, -.03, -3.3), through(.12, .05, -5.5)
    to_eye = np.pi - np.arctan2(eye[0] - head_on[0], eye[2] - head_on[2])          # the heading that points its nose at the eye
    poses = {"sweep": row,
             "belly": [*ur.placed(B.turn(np.pi + .07, np.radians(82), 0) * wide, [0, -.05, -2.6]), *floats(0, 1, 1)],
             "raised": [*ur.placed(B.turn(to_eye - .12, .10, 0) * wide, head_on), *floats(.15, 1, 0)],
             # the towed tail curled as a tight turn curls it (bigtank_manta.tail: 0.19 to its right, 0.11 upwards, all along), the whole animal in the picture:
             # crossing to the right 5.5 m back, banked so that its back is to the room and the tail curls towards the glass
             "curled": [*ur.placed(B.turn(np.pi / 2, 0, .9) * wide, side_on), *floats(.15, 1, 0, (.1875, .1125))],
             # for judging the skin beside photographs (24 Dec): its back to the room 1.5 m behind the glass, life size (half of it fills the TV);
             # the same from below; and ten metres off
             "back_near": [*ur.placed(B.turn(np.pi / 2 + .15, 0, 1.25) * wide, through(.10, -.02, -1.5)), *floats(.10, 1, 0)],
             "belly_near": [*ur.placed(B.turn(np.pi / 2 + .15, 0, -1.25) * wide, through(.10, .02, -1.5)), *floats(.10, 1, 0)],
             "far": [*ur.placed(B.turn(np.pi / 2 - .35, .05, .55) * wide, through(-.10, .08, -10.0)), *floats(.30, 1, 0)],
             # three quarters from below and in front: as it sweeps up the glass, nose up and coming over the eye
             "up_glass": [*ur.placed(B.turn(np.pi - .45, np.radians(55), .12) * wide, through(.0, -.10, -2.2)), *floats(.20, 1, 0)]}
    # three alike, backs to the room, 2, 6 and 12 m in: what distance does to a dark thing (bigtank_look.py puts numbers on a still of them)
    for n, (x, z) in {"back2": (-.30, -2.0), "back6": (.02, -6.0), "back12": (.32, -12.0)}.items():
        poses[n] = [*ur.placed(B.turn(np.pi / 2, 0, .9) * wide, through(x, .10, z)), *floats(.15, 1, 0)]
    cams["belly"] = ur.camera({"eye": [0, 0, 2.5], "ll": [-.825, -.825 * 9 / 16, 0], "lr": [.825, -.825 * 9 / 16, 0], "ul": [-.825, .825 * 9 / 16, 0]})
    lamp = ur.C @ LAMP
    d = {"numbers": numbers(),
         "waves": waves(), "full": FULL, "wpo_cm": math.ceil(move * span / (2 * M.HALF) * 100 + 2), "textures": texture, "meshes": mesh, "looks": looks,
         # first still (24 Dec) with sand .50 .47 .41 and rock .17 .165 .15: the sand read 3 times the film's and the back wall stood out of the water
         "sand": [*grey(env / "reef_sand_base.jpg", (.26, .245, .215)), .5], "rock": [*grey(env / "live_rock_base.jpg", (.085, .083, .075)), .4], "crag": [*grey(env / "live_rock_base.jpg", (.150, .145, .125)), .4],
         "ledge": [*grey(env / "live_rock_base.jpg", (.084, .075, .060)), .4],
         **({"motes": {"mesh": "SM_BigTankMotes", "entry": {"folder": "BigTank", "file": win(OUT / "SM_BigTankMotes.glb"), "stamp": ur.stamp(OUT / "SM_BigTankMotes.glb"),
                                                            "nanite": False}}} if MOTES and (OUT / "SM_BigTankMotes.glb").exists() else {}),
         "manta": row, "poses": poses, "cameras": cams, "floor": floor, "deep": T.DEEP, "back": T.BACK, "across": T.across(), "rockwork": {"on": ROCKWORK, "sand": sand, "rocks": new, "meshes": entry, "first": SECOND if third else FIRST, **({"wears": "M_BigTankLedge"} if third else {})}, "light": T.LIGHT.tolist(), "to_lamp": lamp.tolist()}
    (OUT / "bigtank.json").write_text(json.dumps(d, indent=1, default=float))
    print(f"bigtank.json: wing movement limit {d['wpo_cm']} cm, manta row {row}")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    todo = sys.argv[1:] or ["manta", "set", "spec"]
    for n, do in (("manta", manta), ("oceanic", lambda: manta("oceanic")), ("set", scenery), ("ledges", ledges), ("motes", motes), ("spec", spec)):
        if n in todo:
            do()
