"""The big tank's giant grouper for Unreal: writes into <workspace>/assets/big-tank/ beside the others: one mesh, three textures and
bigtank_grouper.json, which says everything aq_bigtank.py needs. No Unreal and no graphics card needed. Shape, skin and movement are read from
bigtank_grouper.py and bigtank_grouper_skin.py, never copied.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export_grouper [mesh] [maps] [spec]      (no step: all three; a few minutes)

The mesh follows docs/AQUARIUM.md: nose -Z, back +Y, 1 m from snout to tail tip at scale 1, so an instance's scale is its length in metres. Its
origin is the place the animal turns about (bigtank_grouper.PIVOT). Vertex data:
  UV0      where it is on the sheet, as the sharks': along the body from left to right; three bands down it: the flanks' map (both flanks share
           it), the belly's, the back's. The body ends at bigtank_grouper.END of the sheet's width; the strip beyond it holds a map for every fin,
           at one scale whatever its size (bigtank_grouper_fins.PLACE). On an eyeball its own place: towards the tail and up, 1 at its rim
  UV1      x: 0 skin from the sheet, 1 a plain part (every fin), 2 an eyeball; y: 1 on the flanks, whose map runs up the body, else 0
  UV2      on a side fin only: x how far the point is from the fin's root to its tip (0..1), y which fin: 1 the right, -1 the left. Else 0, 0
  colour   rgb a plain part's colour, as its square root; on a fin r how far from its root to its edge, likewise; alpha how much of the lower jaw's swing the point takes (bigtank_grouper.jaw_weight)

The record that moves it (bigtank_grouper_swim.SwimGrouper.record; the shader: bigtank_grouper_move.hlsl, which is bigtank_grouper.pose):
  phase    the tail's beat, in turns          amp   its strength, 0..1: 1 travelling; the side fins are swept back flat by as much
  bend     the turn, as the sharks': 1 = BEND radians between snout and tail tip, to the right
  pect     the side fins' sculling beat, in turns
  k        the left fin's rowing, the right fin's rowing, both fins' flapping, each -1..1 (rowing: forward thrust positive; flapping: lifting
           positive, and travelling the tilt of the swept fins as planes)
  pamp     0 .. BREATH a breath: 0 the mouth a little open, BREATH shut and the gill covers lifted; above that the yawn, 1 wide
"""
from __future__ import annotations

import json
import math
import sys
import time

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.sparse import coo_matrix
from PIL import Image
from scipy.sparse.csgraph import connected_components

from aquarium.tools import bigtank_grouper as S
from aquarium.tools import bigtank_grouper_fins as R
from aquarium.tools import bigtank_grouper_skin as K
from aquarium.tools.assets_gltf import linear_to_srgb

SHEET = 4096                                     # texels along the body: 0.4 mm on a fish of 1.6 m
ROWS, ROUND = 300, 22                            # the mesh: slices along, and points across the back
GRAIN = 110.0                                    # tiles of the hide's grain along the body


HALVES = (S.HALF, .062, .062, S.HALF)            # how far each band reaches either way across: the flanks, and the belly and the back, which are narrow


def bands(px: int):
    """(the gutter, each band's first texel down the sheet, its texels across without the gutters) on a sheet px square."""
    g = max(px // 128, 8)
    w = [2 * int(px * h / S.LENGTH) for h in HALVES]
    return g, np.r_[0, np.cumsum([q + 2 * g for q in w])], w


def strip(px: int) -> int:
    """The first texel of the free strip beyond the body's end, clear of what the sheet's smaller copies mix in."""
    g = bands(px)[0]
    return int(math.ceil(g + S.END * (px - 2 * g))) + 24


def numbers() -> dict:
    """What the grouper's two shaders are filled in with, beside bigtank_export.numbers()."""
    k, px = S.SCULL, SHEET
    base = S.fin_base(1)
    return {"BT_GR_A0": S.AMP[0], "BT_GR_A1": S.AMP[1], "BT_GR_A2": S.AMP[2], "BT_GR_PIVOT": S.PIVOT, "BT_GR_BEND": S.BEND, "BT_GR_WAVE": S.WAVE,
            "BT_GR_GRAIN": [GRAIN, GRAIN], "BT_GR_SHEET": (px - 2 * bands(px)[0]) / px,
            "BT_GR_HINGE": [S.HINGE[1], S.HINGE[0] - S.PIVOT], "BT_GR_GAPE": S.GAPE,
            "BT_GR_BASE": [float(v) for v in base], "BT_GR_REST": list(k["rest"]), "BT_GR_HOVER": list(k["hover"]), "BT_GR_FOLD": list(k["fold"]),
            "BT_GR_SWING": k["swing"], "BT_GR_LAG": k["lag"], "BT_GR_FEATHER": k["feather"], "BT_GR_FLUTTER": k["flutter"], "BT_GR_PLANE": k["plane"][0], "BT_GR_ASIDE": k["plane"][1],
            "BT_GR_BREATH": S.BREATH, "BT_GR_AJAR": S.AJAR, "BT_GR_FLARE": S.FLARE, "BT_GR_COVER": S.COVER[0], "BT_GR_COVERK": S.COVER[1], "BT_GR_COVERY": S.COVER[2],
            "BT_GR_SWAY": list(S.RIPPLE), "BT_GR_BELLY": list(S.BELLY_WAY),
            "BT_GR_FINPER": 100 * px / R.PER / S.METRES}                  # a step of 1 on the sheet, in cm of fin on a fish 1 m long


def sheet_uv(flat, skin, px):
    g, first, w = bands(px)
    k = np.maximum(skin, 0).astype(int)
    half = np.array(HALVES)[k]
    u = (g + np.clip(flat[:, 1] / S.LENGTH, 0, 1) * (px - 2 * g)) / px
    if (np.abs(flat[skin >= 0, 0]) > half[skin >= 0]).any():
        raise SystemExit("the skin reaches past its band of the sheet: bigtank_export_grouper.HALVES")
    v = (first[k] + g + np.clip((flat[:, 0] + half) / (2 * half), 0, 1) * np.array(w)[k]) / px
    return np.stack([u, v], -1)


def sheet(maps, px):
    """Four maps (each along down, across right) on one square sheet: turned to lie along it, their edges carried on into the gutters."""
    g, first, w = bands(px)
    if first[-1] > px:
        raise SystemExit(f"bands of {first[-1]} texels do not fit a sheet of {px}: HALVES are too wide")

    def fit(a, h, w):
        mid, r = a.shape[1] / 2, h / S.HALF * a.shape[1] / 2              # the part of the map that the band shows
        a = a[:, int(round(mid - r)):int(round(mid + r))]
        one = lambda c: np.asarray(Image.fromarray(np.ascontiguousarray(c.T, np.float32), "F").resize((px - 2 * g, w), Image.Resampling.LANCZOS))     # noqa: E731
        a = one(a) if a.ndim == 2 else np.stack([one(a[..., i]) for i in range(a.shape[2])], -1)
        return np.pad(a, ((g, g), (g, g)) + ((0, 0),) * (a.ndim - 2), "edge")
    out = np.concatenate([fit(m, h, q) for m, h, q in zip(maps, HALVES, w)])
    return np.pad(out, ((0, px - len(out)), (0, 0)) + ((0, 0),) * (out.ndim - 2), "edge")


def outward(s):
    """The faces wound so that every part's outside is its front (anticlockwise from outside, as glTF wants)."""
    P, F, skin, hint = s["points"], s["faces"].copy(), s["skin"], s["hint"]
    form = S.Form()
    link = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), (len(P), len(P)))
    count, part = connected_components(link, False)
    fp, turned = part[F[:, 0]], 0
    for q in range(count):
        m = fp == q
        f = F[m]
        n = np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])
        mid = P[f].mean(1)
        if skin[f[0, 0]] >= 0:                                          # the body's skin: away from its middle line
            out = mid - np.stack([0 * mid[:, 0], form.mid(np.clip(mid[:, 2] + S.PIVOT, 0, 1)), mid[:, 2]], -1)
        else:                                                           # one face of a fin, an eyeball: away from what its points say
            out = hint[f].mean(1)
        if (n * out).sum() < 0:
            F[m] = f[:, ::-1]
            turned += 1
    print(f"parts: {count}, of which turned round: {turned}", flush=True)
    return F


def kind_of(s):
    """UV1: x 0 the skin, 1 a plain part, 2 an eyeball; y 1 on the flanks; on a fin its number (bigtank_grouper.FINS)."""
    return np.stack([(s["skin"] < 0) + (s["part"] == 3).astype(float), np.isin(s["skin"], (0, 3)) + s["which"]], -1)


def fins_of(s):
    """UV2, for the movement: x how far along a side fin, or how much of the soft fins' ripple a point takes; y 1 the right side fin, -1 the left,
    .25 the back and anal fins, .5 and -.5 the right and left belly fin, else 0."""
    side = np.select([s["part"] == 1, s["part"] == 2], [1.0, -1.0], 0.0)
    return np.stack([np.where(side != 0, s["fu"], s["soft"]), side + np.select([s["sway"] == 2, s["sway"] != 0], [.25, .5 * s["sway"]], 0.0)], -1)


def mesh():
    from aquarium.tools.bigtank_export import OUT, glb, smooth
    s = S.shape(ROWS, ROUND)
    P, skin, part = s["points"], s["skin"], s["part"]
    F = outward(s)
    plain, eye, side = skin < 0, part == 3, np.select([part == 1, part == 2], [1.0, -1.0], 0.0)
    uv = sheet_uv(s["flat"], skin, SHEET)
    uv[plain] = (.5, .999)                                              # nothing is read there
    fin = plain & ~eye & (s["flat"][:, 0] >= 1)
    for name in R.FINS:
        q = fin & (s["fin"] == list(S.FINS).index(name))
        uv[q] = R.sheet_uv(name, *(s["flat"][q] - 1).T, strip(SHEET), SHEET)
    uv[eye] = s["flat"][eye]
    if np.abs(uv[eye]).max() > 1.001:
        raise SystemExit("an eyeball's points are not in its own place")
    what = kind_of(s)
    fins = fins_of(s)
    own = np.where(fin[:, None], np.stack([s["fu"], 0 * s["fu"], 0 * s["fu"]], -1), s["colours"])
    colour = np.concatenate([np.where(plain[:, None], np.sqrt(own), 1.0), np.clip(s["jaw"], 0, 1)[:, None]], 1)
    n = smooth(P, F)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    agree = (fn * n[F[:, 0]]).sum(1) > 0
    print(f"grouper: {len(P)} points, {len(F)} triangles, eyeball points {eye.sum()}, side fin points {(side != 0).sum()}, jaw points {(s['jaw'] > .5).sum()}, "
          f"faces that look the way their points' normals do: {agree.mean():.4f}", flush=True)
    glb(OUT / "SM_BigTankGrouper.glb", "SM_BigTankGrouper", P, F, n, [uv, what, fins], colour)


def maps():
    from aquarium.tools.bigtank_export import save, slopes
    from aquarium.tools.bigtank_film import kept
    t0, px = time.time(), SHEET
    m = kept(f"grouper-{px}", lambda: dict(zip(("maps", "relief"), K.maps(px))), K.__file__, S.__file__)
    print(f"grouper: maps {time.time() - t0:.0f}s", flush=True)
    colour, relief = m["maps"], m["relief"]
    per = px / S.LENGTH                                                 # texels to a body length: the relief is in body lengths
    first = strip(px)
    save(linear_to_srgb(R.lay(sheet(colour, px), "colour", first, R.WEB)), "bigtank_grouper_colour.png")
    g = [sheet([np.clip(np.gradient(r, axis=a) * per, -2, 2) for r in relief], px) for a in (0, 1)]
    for a in (0, 1):
        R.lay(g[a], "relief", first, 0, lambda name, a=a: np.clip(np.gradient(R.paint(name)["relief"], axis=a) * R.PER, -2, 2))
    print("steepest relief (99.9 %):", [round(float(np.percentile(np.abs(q[::4, ::4]), 99.9)), 2) for q in g], flush=True)
    save(slopes(*g), "bigtank_grouper_normal.png")
    surf = []
    for r in relief:                                                    # r how rough, g how open, b (fins) how much light comes through; a grouper's skin is slimy: duller
        cavity = np.clip(1 + (r - gaussian_filter(r[::2, ::2], .016 * per / 2).repeat(2, 0).repeat(2, 1)[:r.shape[0], :r.shape[1]]) * 90, .35, 1)
        fine = r - gaussian_filter(r, 3)
        surf.append(np.stack([np.clip(.70 + 90 * np.abs(fine) + .20 * (1 - cavity), .66, .95), cavity, np.zeros_like(r)], -1))
    fins = lambda name: np.stack([np.full(R.size(name), .84), .72 + .28 * R.ridge(name, *R.places(name)), R.paint(name)["through"]], -1)      # noqa: E731
    save(R.lay(sheet(surf, px), "", first, (.84, 1, 0), fins), "bigtank_grouper_surf.png")
    print(f"grouper: textures done in {time.time() - t0:.0f}s", flush=True)


def floats(phase=0.0, amp=0.0, bend=0.0, pect=0.0, rows=(0.0, 0.0), flap=0.0, pamp=0.0) -> list:
    """A record as the instance's floats for a still: now and before the same. 0-1 phase, 2-3 amp, 4-5 bend, 6-7 pect, 8-9 pamp, 10 seed,
    11 variant, 12-17 k (the left fin's rowing, the right's, both fins' flapping)."""
    pair = lambda v: [round(float(v), 5)] * 2                             # noqa: E731
    return [*pair(phase), *pair(amp), *pair(bend / S.BEND), *pair(pect), *pair(pamp), .3, 0, *pair(rows[0]), *pair(rows[1]), *pair(flap)]


def spec():
    from aquarium.tools import bigtank_behave as B
    from aquarium.tools import bigtank_tank as T
    from aquarium.tools import unreal_run as ur
    from aquarium.tools.bigtank_export import OUT
    from aquarium.tools.common import win
    panes, _ = T.panes()
    tv = panes["south-screen"]
    eye = np.asarray(tv["eye"], float)

    def through(x, y, z):
        """The place that shows at (x, y) of the south TV's picture (-.5 .. .5 across and up) at depth z (bigtank_export.spec has the same)."""
        aim = np.array([tv["mid"][0] + x * tv["width"], tv["mid"][1] + y * tv["width"] * 9 / 16, tv["mid"][2]])
        return eye + (aim - eye) * (eye[2] - z) / (eye[2] - aim[2])

    textures, meshes = {}, {}
    for name, (file, how) in {"T_BigTankGrouperColour": ("bigtank_grouper_colour.png", "color"), "T_BigTankGrouperNormal": ("bigtank_grouper_normal.png", "normal"),
                              "T_BigTankGrouperSurf": ("bigtank_grouper_surf.png", "linear")}.items():
        if (OUT / file).exists():
            textures[name] = {"file": win(OUT / file), "kind": how, "stamp": ur.stamp(OUT / file)}
    if (OUT / "SM_BigTankGrouper.glb").exists():
        meshes["SM_BigTankGrouper"] = {"folder": "BigTank", "file": win(OUT / "SM_BigTankGrouper.glb"), "stamp": ur.stamp(OUT / "SM_BigTankGrouper.glb"), "nanite": True}
    m = S.METRES
    along = lambda yaw=0.0, pitch=0.0: B.turn(np.pi / 2 + yaw, pitch, 0) * m      # noqa: E731: heading right, along the glass
    # through the south TV: side on at the glass, hovering (the photographs' view); hovering, from the front quarter, all of it; its head, three quarters; a yawn; travelling, in a turn
    poses = {"side": [*ur.placed(along(), through(0, -.02, -.62)), *floats(pect=.20, rows=(.12, .12))],
             "front": [*ur.placed(along(.95), through(.04, -.02, -1.35)), *floats(pect=.55, rows=(.12, .12))],
             "head": [*ur.placed(along(.95), through(.10, -.02, -.80)), *floats(pect=.30, rows=(.6, -.6))],
             "yawn": [*ur.placed(along(.60), through(.05, -.02, -.85)), *floats(pect=.10, pamp=1.0)],
             "swim": [*ur.placed(along(.25), through(0, 0, -1.3)), *floats(.20, 1.0, .5, flap=.4)],
             "far": [*ur.placed(along(-.3), through(-.1, -.1, -4.5)), *floats(pect=.6, flap=.7)]}
    far = S.reach()
    kind = {"name": "Grouper", "metres": m, "wave": S.WAVE, "hertz": S.HERTZ, "speed": S.SPEED, "wpo_cm": math.ceil(far * m * 100 + 2),
            "mesh": "SM_BigTankGrouper", "material": "M_BigTankGrouper", "poses": poses,
            # the look: Skin, Detail and Wet as bigtank_grouper_skin.hlsl says
            # (a sheen of any kind was plastic: 24 Dec, three rounds of stills)
            "skin": (1.0, 0.45, 0.80, 1.35), "detail": (0.0, 0.55, 1.0, 0.0), "wet": (0.055, 0.35, 0.10, 0.16)}
    print(f"grouper: movement limit {kind['wpo_cm']} cm at {m} m (reach {far:.3f} body lengths); {S.HERTZ:.2f} beats a second at {S.SPEED} m/s", flush=True)
    d = {"numbers": numbers(), "bend": S.BEND, "textures": textures, "meshes": meshes, "kinds": {"grouper": kind}}
    (OUT / "bigtank_grouper.json").write_text(json.dumps(d, indent=1, default=float))
    print(f"bigtank_grouper.json: {len(meshes)} meshes, {len(textures)} textures, poses {list(poses)}")


if __name__ == "__main__":
    from aquarium.tools.bigtank_export import OUT
    OUT.mkdir(parents=True, exist_ok=True)
    steps = [s for s in ("mesh", "maps", "spec") if s in sys.argv[1:]] or ["mesh", "maps", "spec"]
    if "mesh" in steps:
        mesh()
    if "maps" in steps:
        maps()
    if "spec" in steps:
        spec()
