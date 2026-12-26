"""The green turtle for Unreal: writes its mesh, three sheets of maps and bigtank_turtle.json into <workspace>/assets/big-tank/, beside the manta's
(bigtank_export.py), in the same forms. No Unreal and no graphics card needed. Shape, stroke and skin are read from their modules, never copied.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export_turtle [mesh] [maps] [spec]       # default: all three

The mesh stands in the glide (stroke at no effort): nose -Z, back +Y, the shell 1 m long at scale 1, so an instance's scale is its shell in metres.
Vertex data, read by aquarium/unreal/Shaders/bigtank_turtle_move.hlsl and bigtank_turtle_skin.hlsl:
  UV0      where it is on the sheets: shell above | shell below over flippers | head, each a quarter, GUTTER texels in from its edges
  UV1      the point in its own part (bigtank_turtle.shape): its first and third numbers. Front flipper: side x distance along it, across it.
           Hind flipper: side x (0.5 + across it), along it. Shell and head: their place itself.
  UV2      x: its second number (out of the flipper's upper face); y: which face of its sheet it is on, 1 or -1 (facing())
  colour   rgb the square root of a plain part's colour; alpha KIND / 7: 0 shell, 1 front flipper, 2 hind flipper, 3 head above, 4 head's sides,
           5 lids, 6 claw, 7 eyeball. Kinds 5, 6, 7 are plain: they take their colour from here, not from the sheet.
"""
from __future__ import annotations

import json
import math
import sys
import time

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from aquarium.tools import bigtank_export as E
from aquarium.tools import bigtank_turtle as T
from aquarium.tools import unreal_run as ur
from aquarium.tools.assets_gltf import linear_to_srgb
from aquarium.tools.common import win

OUT = E.OUT
SHEET, GUTTER = 4096, 32
QUARTER = {0: (0, 0), 1: (1, 0), 2: (0, 1), 3: (1, 1), 4: (1, 1)}       # skin -> column and row of its quarter of the sheet
REST = dict(phase=0.0, left=0.0, right=0.0)                              # the pose the mesh stands in


def numbers() -> dict:
    """What bigtank_turtle_move.hlsl is filled in with."""
    v = lambda a: [float(x) for x in a]
    n = {f"TU_D{i}": v(T.DIR[i]) for i in range(9)} | {f"TU_E{i}": v(T.ELBOW[i]) for i in range(1, 5)}
    return n | {"TU_UPPER": v(T.UPPER), "TU_FORE": T.FORE, "TU_ARM": T.ARM, "TU_SHOULDER": v(T.SHOULDER), "TU_GLIDE_D": v(T.GLIDING[0]),
                "TU_GLIDE_T": float(T.GLIDING[2]), "TU_FOLD_D": v(T.FOLDED[0]), "TU_FOLD_E": v(T.FOLDED[1]), "TU_FOLD_T": float(T.FOLDED[2]),
                "TU_HIP": v(T.HIP), "TU_HIND": T.HIND, "TU_CLEAR_A": T.CLEAR[0], "TU_CLEAR_B": T.CLEAR[1], "TU_CLEAR_S": T.CLEAR[2], "TU_NECK": -T.FRONT + .10} | eye_frame()


def eye_frame() -> dict:
    """Where the right eye sits in the mesh as it was exported (the file Unreal imports: the mesh is not made again for this), for the skin's
    shader to draw the iris, the pupil and the lid from a point's own place: the ball's centre, the way out of the head through it, and the way
    along the lids' opening towards the snout. Body frame, shell lengths; the left eye is its mirror."""
    import struct
    glb = OUT / "SM_BigTankTurtle.glb"
    if not glb.exists():
        return {"TU_EYE_C": [.03, .03, -.4], "TU_EYE_OUT": [1.0, 0.0, 0.0], "TU_EYE_E1": [0.0, 0.0, -1.0]}
    raw = glb.read_bytes()
    n = struct.unpack_from("<I", raw, 12)[0]
    doc, start = json.loads(raw[20:20 + n]), 28 + n

    def read(i, kind, wide):
        a = doc["accessors"][i]
        return np.frombuffer(raw, kind, a["count"] * wide, start + doc["bufferViews"][a["bufferView"]]["byteOffset"]).reshape(-1, wide)
    has = doc["meshes"][0]["primitives"][0]["attributes"]
    P, part = read(has["POSITION"], "<f4", 3).astype(float), np.rint(read(has["COLOR_0"], "u1", 4)[:, 3] / 255 * 7)
    ball, lid = P[(part == 7) & (P[:, 0] > 0)], P[(part == 5) & (P[:, 0] > 0)]
    A = np.concatenate([2 * ball, np.ones((len(ball), 1))], 1)          # a sphere through the ball's points
    c = np.linalg.lstsq(A, (ball ** 2).sum(1), rcond=None)[0][:3]
    out = lid.mean(0) - c
    out /= np.linalg.norm(out)
    q = lid - lid.mean(0)
    q = q - np.outer(q @ out, out)
    e1 = np.linalg.eigh(q.T @ q)[1][:, -1]                              # the opening is longer than it is high
    e1 = e1 * -np.sign(e1[2])                                           # towards the snout
    return {"TU_EYE_C": [float(v) for v in c], "TU_EYE_OUT": [float(v) for v in out], "TU_EYE_E1": [float(v) for v in e1]}


def kinds(s) -> np.ndarray:
    """Each point's KIND (the module's note)."""
    part, skin = s["points"][:, 3], s["skin"]
    kind = np.select([skin == 3, skin == 4, part == 1, part == 2, part == 3], [3, 4, 1, 2, 5], 0)
    plain = skin < 0
    kind[plain & (part == 1)] = 6
    # of the head's plain parts, each eyeball is one piece of 22 x 30 points, each ring of lids one of 44 x 14
    F = s["faces"]
    link = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), (len(part), len(part)))
    _, piece = connected_components(link, False)
    balls = 0
    for k in np.unique(piece[plain & (part == 3)]):
        if (piece == k).sum() == 22 * 30:
            kind[piece == k] = 7
            balls += 1
    if balls != 2 or (kind == 6).sum() != 2 * 81:
        raise SystemExit(f"the turtle's plain parts are not as expected: {balls} eyeballs, {(kind == 6).sum()} claw points")
    return kind


def outward(s) -> np.ndarray:
    """The faces wound so that every piece's outside is its front. A sheet (shell, flipper face) is judged in its own part's frame, where its
    outside is the side its second number lies on; the frame turns into the body without mirroring. A round piece by its middle."""
    P, F, skin = s["points"], s["faces"].copy(), s["skin"]
    link = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), (len(P), len(P)))
    _, piece = connected_components(link, False)
    fp, turned = piece[F[:, 0]], 0
    for k in np.unique(fp):
        m = fp == k
        f, q = F[m], P[piece == k, :3]
        n = np.cross(P[f[:, 1], :3] - P[f[:, 0], :3], P[f[:, 2], :3] - P[f[:, 0], :3])
        if skin[f[0, 0]] in (0, 1, 2):
            way = n[:, 1].sum() * (1 if q[:, 1].mean() > (T.RIM(.5) if skin[f[0, 0]] < 2 else 0) else -1)
        else:
            way = (n * (P[f, :3].mean(1) - q.mean(0))).sum()
        if way < 0:
            F[m] = f[:, ::-1]
            turned += 1
    print(f"pieces: {len(np.unique(fp))}, turned round: {turned}", flush=True)
    return F


def facing(at, F, uv) -> np.ndarray:
    """1 where the sheet's u, the way out of the surface and the sheet's v make a right hand; -1 where a left: one answer a piece, from its faces.
    The stroke's shader needs it to stand the relief's two directions on the surface (the upper and lower faces of a flipper share one map)."""
    link = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), (len(at), len(at)))
    _, piece = connected_components(link, False)
    e1, e2 = at[F[:, 1]] - at[F[:, 0]], at[F[:, 2]] - at[F[:, 0]]
    d1, d2 = uv[F[:, 1]] - uv[F[:, 0]], uv[F[:, 2]] - uv[F[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]                     # the map's turn against the surface's: the two agree on a right hand
    hand = np.bincount(piece[F[:, 0]], -np.sign(det) * np.linalg.norm(np.cross(e1, e2), axis=1), piece.max() + 1)     # faces are wound outwards: u x v points in
    return np.where(hand >= 0, 1.0, -1.0)[piece]


def sheet_uv(flat, skin) -> np.ndarray:
    room = SHEET // 2 - 2 * GUTTER
    col, row = (np.array([QUARTER.get(int(k), (0, 0))[i] for k in skin]) for i in (0, 1))
    u = GUTTER + np.clip((flat[:, 0] + T.HALF) / (2 * T.HALF), 0, 1) * room + col * (SHEET // 2)
    v = GUTTER + np.clip(flat[:, 1] / T.LENGTH, 0, 1) * room + row * (SHEET // 2)
    return np.stack([u, v], -1) / SHEET


def sheet(maps) -> np.ndarray:
    """Four maps on one square sheet, each in its quarter, its edges carried on into the gutters."""
    room = SHEET // 2 - 2 * GUTTER

    def fit(a):
        one = lambda c: np.asarray(Image.fromarray(np.ascontiguousarray(c, np.float32), "F").resize((room, room), Image.Resampling.LANCZOS))
        a = one(a) if a.ndim == 2 else np.stack([one(a[..., i]) for i in range(a.shape[2])], -1)
        return np.pad(a, ((GUTTER, GUTTER), (GUTTER, GUTTER)) + ((0, 0),) * (a.ndim - 2), "edge")
    q = [fit(m) for m in maps]
    return np.concatenate([np.concatenate(q[:2], 1), np.concatenate(q[2:], 1)])


def rest(P):
    return T.stroke(P, **REST)


def mesh(fine=1.0):
    s = T.shape(fine)
    P, F, kind = s["points"], outward(s), kinds(s)
    at = rest(P)
    grey = np.minimum(s["colours"], np.where((kind == 7)[:, None], .05, 1.0))        # the eyeball's painted glint goes: the engine's lamps make one
    colour = np.concatenate([np.where((kind >= 5)[:, None], np.sqrt(grey), 1.0), (kind / 7)[:, None]], 1)
    n = E.smooth(at, F)
    uv = sheet_uv(s["flat"], s["skin"])
    face = facing(at, F, uv)
    E.glb(OUT / "SM_BigTankTurtle.glb", "SM_BigTankTurtle", at, F, n, [uv, P[:, [0, 2]], np.stack([P[:, 1], face], -1)], colour)
    print("faces:", {int(k): sorted({int(f) for f in face[s["skin"] == k]}) for k in range(5)}, flush=True)
    print("kinds:", {int(k): int((kind == k).sum()) for k in np.unique(kind)}, "box", at.min(0).round(3), at.max(0).round(3), flush=True)


def zoomed(rs, size, n):
    """Smooth noise, about -1.5 .. 1.5, with n patches across."""
    from scipy.ndimage import zoom
    q = zoom(rs.normal(0, 1, (n + 4, n + 4)), (size[0] / n, size[1] / n), order=3)[:size[0], :size[1]]
    return q / q.std()


def maps():
    """Colour, slopes and surface (r roughness, g cavity, b how thin the flesh is), as the manta's three sheets."""
    from aquarium.tools.bigtank_turtle_skin import maps as make, matt
    t0 = time.time()
    colour, relief = make(SHEET // 2)
    film = matt(SHEET // 2)                                              # the shell's matt film: where it lies the horn does not shine
    rs = np.random.default_rng(9)
    patch = sum(a * zoomed(rs, relief.shape[1:], n) for a, n in ((.6, 14), (.5, 45), (.35, 150)))      # where the horn is worn dull or still wet-smooth, in patches
    print(f"maps {time.time() - t0:.0f}s", flush=True)
    h, w = relief.shape[1:]
    per = w / (2 * T.HALF)
    use = (0, 1, 2, 3)
    E.save(linear_to_srgb(sheet([colour[k] for k in use])), "bigtank_turtle_colour.png")
    grow = (1, 1, 1, T.HEAD_MAP)                                        # the head is drawn larger on its map: its relief is that much steeper
    g = [[np.clip(np.gradient(relief[k], axis=1 - i) * per * grow[k], -2, 2) for k in use] for i in (0, 1)]
    print("steepest relief (99.9 %):", [round(float(np.percentile(np.abs(np.stack(q)[:, ::4, ::4]), 99.9)), 2) for q in g])
    E.save(E.slopes(sheet(g[0]), sheet(g[1])), "bigtank_turtle_normal.png")
    # how thin: only the front flippers' blades, from their own section
    X = np.abs((np.arange(w) + .5) / per - T.HALF)
    z = ((np.arange(h) + .5) / h * T.LENGTH)[:, None]
    r = np.minimum(X, T.REACH)[None]
    thin = np.zeros((h, w))
    for off in (.13, .40):
        t = (z - off - T.LEAD(r)) / np.maximum(T.TRAIL(r) + T.HEM(r) - T.LEAD(r), 1e-3)
        blade = (t > 0) & (t < 1) & (X[None] < T.REACH) & (z < .62 - .02)
        thick = T.THICK(r) * np.clip(t, 0, 1) ** .5 * np.clip(1 - t, 0, 1) ** .8 / .47
        thin = np.where(blade, np.exp(-thick / .008), thin)
    surf = []
    for k, base in zip(use, (.44, .50, .46, .44)):                      # the shell's scutes are the glossiest, wet horn
        q = relief[k]
        low = q - gaussian_filter(q[::4, ::4], .016 * per / 4).repeat(4, 0).repeat(4, 1)[:h, :w]
        cavity = np.clip(1 + low * 90 * grow[k], .35, 1)
        fine = q - gaussian_filter(q, 5)
        rough = base + 260 * np.abs(fine) + .25 * (1 - cavity) + ((.36 * film + .13 * patch) if k == 0 else 0)
        surf.append(np.stack([np.clip(rough, .25, .9), cavity, thin if k == 2 else 0 * thin], -1))
    E.save(sheet(surf), "bigtank_turtle_surf.png")
    print(f"maps done in {time.time() - t0:.0f}s; now `spec`: it carries the files' stamps, and without it Unreal does not import these maps", flush=True)


def moved(fine=.3, has_k=True) -> float:
    """The furthest any point of it goes from where the mesh has it, in shell lengths, over every pose the record can ask for."""
    P = T.shape(fine)["points"]
    at, most = rest(P), 0.0
    for phase in np.linspace(0, 1, 48, False):
        for fold in ((0, 0), (1, 0), (0, 1), (.5, .5), (1, 1)):
            for left, right in ((1, 1), (1, .1), (.1, 1), (0, 0)):
                for look, rudder, lift in (((.55, .5), .75, .2), ((-.55, -.4), -.75, -.26)):
                    q = T.stroke(P, phase, left, right, fold, look, rudder, lift, .72 if fold == (1, 1) else .42)
                    most = max(most, float(np.linalg.norm(q - at, axis=1).max()))
    return most


def floats(rec) -> list[float]:
    """A record as the instance's floats for a still: now and before the same. 0-1 phase, 2-3 amp, 4-5 bend, 6-7 pect, 8-9 pamp, 10 seed,
    11 variant, 12-17 k."""
    pair = lambda v: [round(float(v), 5)] * 2
    return [*pair(rec["phase"] % 1), *pair(rec["amp"]), *pair(rec["bend"]), *pair(rec["pect"]), *pair(rec["pamp"]), .3, 0,
            *(x for k in rec["k"] for x in pair(k))]


def poses(panes, floor) -> dict:
    """Three moments of the behaviour's own glass visit at the south TV, as rows for a still: coming on with a full beat, the turn in front of the
    glass, and along it with the near flipper folded."""
    from aquarium.tools import bigtank_turtle_behave as UB
    at = panes["south-screen"]["mid"][0]
    t = UB.Turtle((at - 2.6, -.05, -5.2), np.radians(20), 1.0, floor=floor, plan=[(0, "glass", (at, 1))])
    want, out = {"beat": lambda: t.stage == 1 and t.pos[2] > -3.2 and not t.gliding and .18 < t.phase % 1 < .24,
                 "turn": lambda: t.stage == 2 and abs(t.w) > .3,
                 "along": lambda: t.stage == 2 and t.fold.max() > .9 and abs(t.pos[0] - at) < .25}, {}
    seen = {}
    for _ in range(70 * 48):
        t.step(1 / 48)
        for name, when in want.items():
            if name not in out and when():
                rec = T.record(t.phase, t.effort, t.held, t.fold, t.look, -.75 * np.clip(t.w / .36, -1, 1) * (1 - t.flat))
                out[name] = [*ur.placed(t.A * t.shell, t.pos + t.A[:, 1] * t.heave), *floats(rec)]
                seen[name] = (t.A.copy() * t.shell, rec)
                print(f"pose {name} at {t.t:.1f}s: at {t.pos.round(2)}, stage {t.stage}, fold {t.fold.round(2)}, effort {t.effort.round(2)}, held {t.held:.2f}")
    missing = set(want) - set(out)
    if missing:
        raise SystemExit(f"the glass visit never showed: {sorted(missing)}")
    # for judging the skin beside photographs: the head close to the glass, coming on at an angle; and ten metres off
    from aquarium.tools import bigtank_behave as B
    out["head"] = [*ur.placed(B.turn(np.pi / 2 + .85, .08, .12) * t.shell, [at - .05, -.02, -.95]), *floats(seen["beat"][1])]
    eye, mid = panes["south-screen"]["eye"], panes["south-screen"]["mid"]     # the eye stands between the TVs: the picture's centre, nine metres back
    deep = eye + (mid - eye) * (9.0 + eye[2]) / eye[2]
    out["far"] = [*ur.placed(seen["along"][0], [deep[0] + .7, deep[1] - 1.1, -9.0]), *floats(seen["along"][1])]
    five = eye + (mid - eye) * (5.0 + eye[2]) / eye[2]                    # the second round: five metres back (its `head` is a metre back)
    out["five"] = [*ur.placed(seen["along"][0], [five[0] + .5, five[1] - .75, -5.0]), *floats(seen["along"][1])]
    # fifth round, for judging the look beside photographs a metre behind the glass: coming on at a quarter with its flippers raised, side on in
    # the glide, seen from above (its back turned to the glass) and from below (its belly)
    glide = floats(T.record(.66, (0.0, 0.0), 0.0, (0.0, 0.0)))
    for name, att, where, fl in (("quarter", (np.pi - .60, .06, .0), (at + .05, -.05, -1.15), floats(seen["beat"][1])),
                                 ("side", (np.pi / 2, .03, .0), (at, -.05, -1.0), glide),
                                 ("above", (np.radians(80), np.radians(-15), np.radians(58)), (at, -.15, -1.25), glide),
                                 ("below", (np.pi + .1, np.radians(72), .0), (at, .05, -1.35), glide)):
        out[name] = [*ur.placed(B.turn(*att) * t.shell, where), *fl]
    return out


def spec():
    from aquarium.tools import bigtank_tank
    panes, floor = bigtank_tank.panes()
    texture = {n: {"file": win(OUT / f), "kind": k, "stamp": ur.stamp(OUT / f)} for n, f, k in (
        ("T_BigTankTurtleColour", "bigtank_turtle_colour.png", "color"), ("T_BigTankTurtleNormal", "bigtank_turtle_normal.png", "normal"),
        ("T_BigTankTurtleSurf", "bigtank_turtle_surf.png", "linear"))}
    glb = OUT / "SM_BigTankTurtle.glb"
    far = moved()
    d = {"numbers": numbers(), "wpo_cm": math.ceil(far * 100 + 3), "textures": texture,
         "meshes": {"SM_BigTankTurtle": {"folder": "BigTank", "file": win(glb), "stamp": ur.stamp(glb), "nanite": True}},
         "mesh": "SM_BigTankTurtle", "material": "M_BigTankTurtle", "metres": 1.0,
         "poses": poses(panes, floor), "floats": "0-1 phase, 2-3 amp, 4-5 bend, 6-7 pect, 8-9 pamp, 10 seed, 11 variant, 12-17 k (now, before)",
         "k": {"look_right_rad": T.LOOK[0], "look_up_rad": T.LOOK[1], "rudder_rad": T.RUDDER}}
    (OUT / "bigtank_turtle.json").write_text(json.dumps(d, indent=1, default=float))
    print(f"bigtank_turtle.json: furthest move {far * 100:.1f} cm on a 1 m shell -> limit {d['wpo_cm']} cm at scale 1; poses {list(d['poses'])}")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    todo = sys.argv[1:] or ["mesh", "maps", "spec"]
    for n, do in (("mesh", mesh), ("maps", maps), ("spec", spec)):
        if n in todo:
            do()
