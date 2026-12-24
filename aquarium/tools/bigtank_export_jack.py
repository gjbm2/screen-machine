"""The big tank's trevally for Unreal: writes into <workspace>/assets/big-tank/ beside the manta and the sharks: one mesh and three textures for
the bigeye trevally, the same mesh with yellow fins and one more colour sheet for the golden trevally (the species' variant 1), and
bigtank_jack.json, which says everything aq_bigtank.py needs (it is laid out as bigtank_sharks.json is: the sharks' stroke moves it, filled in
with the trevally's own numbers; the skin is its own, bigtank_jack_skin.hlsl, since 24 Dec). No Unreal and no graphics card needed. Shape, skin and swimming are read
from bigtank_jack.py and bigtank_jack_skin.py, never copied.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export_jack [mesh] [maps] [spec]      (no step: all three; under a minute)

The mesh follows docs/AQUARIUM.md: nose -Z, back +Y, 1 m from snout to tail tip at scale 1, so an instance's scale is its length in metres. Its
origin is the place the animal turns about (bigtank_jack.PIVOT). Vertex data, as the sharks':
  UV0      on the skin, where it is on the sheet: along the body from left to right; three bands down it: the flanks' map (both flanks share
           it), the belly's, the back's, each GUTTER texels clear of the next. On a fin, its own place: x from the root to the free edge or the
           tip, y from the front edge to the hind one (the skin's shader draws the rays from it)
  UV1      x: 0 skin from the sheet, 1 a plain part (every fin); y: 1 on the flanks, whose map runs up the body, and on the side fins, which are nearly clear; else 0. No point is an eyeball
           (2): the skin's shader draws the eye on the flank, from where the point is on the body at rest (numbers(): BT_JK_EYE, BT_JK_PUPIL)
  colour   a plain part's colour, as its square root

The record that moves it is the sharks': phase = the tail beat (turns), amp = effort (1 = the full beat: the tail's tip 0.23 of the length from
side to side; 0 = a glide, the body straight but for the bend), bend = the turn (1 = BEND radians between snout and tail tip, to the right; a
curve of the spine that the beat does not change). What the wave is, as numbers: bigtank_jack.DRAWN and bigtank_jack.silhouette().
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

from aquarium.tools import bigtank_jack as S
from aquarium.tools import bigtank_jack_skin as K
from aquarium.tools.assets_gltf import linear_to_srgb

SHEET = {"bigeye": 1024}                         # texels along the body: half a millimetre on a fish of 0.55 m
NAME = {"bigeye": "Jack"}
LOOKS = {"golden": 1}                            # the other looks on the same body: the species' variant number
ROWS, ROUND = 58, 5                              # the mesh: slices along, and points across the back
BEND = 1.3                                       # radians between snout and tail tip when the record's bend is 1: the sharks' own, so one record does for both
GRAIN = 60.0                                     # tiles of the hide's grain along the body: a scale's size


def numbers() -> dict:
    """What the sharks' stroke and the trevally's own skin are filled in with, beside bigtank_export.numbers()."""
    px, k = SHEET["bigeye"], S.KINDS["bigeye"]
    o, e = sheet_uv(np.array([[0., 0.], [.1, S.LENGTH]]), np.zeros(2), px)            # where a place on the flank is on the sheet: along 0 and LENGTH, up 0 and .1
    form = S.Form("bigeye")                                              # how the flank behind the side fin leans: its normal's tip up, a straight line through it
    s, y = (v.ravel() for v in np.meshgrid(np.linspace(.29, .48, 12), np.linspace(-.06, .01, 15)))
    tip = -(form.out(y + 1e-3, s) - form.out(y - 1e-3, s)) / 2e-3
    k1, k0 = np.polyfit(y, tip, 1)
    return {"BT_JK_LEAN": [round(float(k0), 4), round(float(k1), 4)], "BT_JK_FLANK": [round(float(v), 6) for v in (o[0], (e[0] - o[0]) / S.LENGTH, o[1], (e[1] - o[1]) / .1)],
            "BT_JK_EYE": list(k.eye), "BT_JK_PUPIL": list(k.pupil),
            "BT_SK_A0": S.AMP[0], "BT_SK_A1": S.AMP[1], "BT_SK_A2": S.AMP[2], "BT_SK_PIVOT": S.PIVOT, "BT_SK_BEND": BEND, "BT_SK_GRAIN": [GRAIN, GRAIN],
            "BT_SK_SHEET": (px - 2 * bands(px)[1]) / px}


def bands(px: int):
    """(a map's texels across, the gutter, a band's height) on a sheet px square."""
    w, g = int(px * 2 * S.HALF / S.LENGTH), max(px // 128, 8)
    return w, g, w + 2 * g


def sheet_uv(flat, skin, px):
    """A point's `flat` (across -HALF..HALF, along 0..LENGTH) on its map -> its place on the sheet."""
    w, g, band = bands(px)
    u = (g + np.clip(flat[:, 1] / S.LENGTH, 0, 1) * (px - 2 * g)) / px
    v = (np.maximum(skin, 0) * band + g + np.clip((flat[:, 0] + S.HALF) / (2 * S.HALF), 0, 1) * w) / px
    return np.stack([u, v], -1)


def sheet(maps, px):
    """Three maps (each along down, across right) on one square sheet: turned to lie along it, their edges carried on into the gutters."""
    w, g, band = bands(px)
    if 3 * band > px:
        raise SystemExit(f"three bands of {band} texels do not fit a sheet of {px}: bigtank_jack.HALF is too wide")

    def fit(a):
        one = lambda c: np.asarray(Image.fromarray(np.ascontiguousarray(c.T, np.float32), "F").resize((px - 2 * g, w), Image.Resampling.LANCZOS))
        a = one(a) if a.ndim == 2 else np.stack([one(a[..., i]) for i in range(a.shape[2])], -1)
        return np.pad(a, ((g, g), (g, g)) + ((0, 0),) * (a.ndim - 2), "edge")
    out = np.concatenate([fit(m) for m in maps])
    return np.pad(out, ((0, px - len(out)), (0, 0)) + ((0, 0),) * (out.ndim - 2), "edge")


def outward(s, kind="bigeye"):
    """The faces wound so that every part's outside is its front (anticlockwise from outside, as glTF wants)."""
    P, F, skin, hint = s["points"], s["faces"].copy(), s["skin"], s["hint"]
    form = S.Form(kind)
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
        else:                                                           # one face of a fin: away from its other face
            out = hint[f].mean(1)
        if (n * out).sum() < 0:
            F[m] = f[:, ::-1]
            turned += 1
    print(f"parts: {count}, of which turned round: {turned}", flush=True)
    return F


def mesh(kind="bigeye"):
    from aquarium.tools.bigtank_export import OUT, glb, smooth
    for look, name in (("bigeye", "SM_BigTankJack"), *((k, f"SM_BigTankJack_v{n}") for k, n in LOOKS.items())):
        s = S.shape(kind, ROWS, ROUND, look)
        P, skin = s["points"], s["skin"]
        F = outward(s, kind)
        plain = skin < 0
        uv = sheet_uv(s["flat"], skin, SHEET[kind])
        uv[plain] = np.clip(s["flat"][plain] - 1, 0, 1)                 # a fin's own place (bigtank_shark._sheet keeps it as `flat` plus one)
        clear = plain & (s["flat"][:, 1] > 2.5)                         # the side fins (bigtank_jack.shape marks them): UV1's y says so
        uv[clear, 1] = np.clip(s["flat"][clear, 1] - 3, 0, 1)
        what = np.stack([plain.astype(float), ((skin == 0) | clear).astype(float)], -1)
        colour = np.concatenate([np.where(plain[:, None], np.sqrt(s["colours"]), 1.0), np.ones((len(P), 1))], 1)
        n = smooth(P, F)
        fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
        agree = (fn * n[F[:, 0]]).sum(1) > 0
        print(f"{name} ({look}): {len(P)} points, {len(F)} triangles, faces that look the way their points' normals do: {agree.mean():.4f}", flush=True)
        glb(OUT / f"{name}.glb", name, P, F, n, [uv, what], colour)


def maps(kind="bigeye"):
    from aquarium.tools.bigtank_export import OUT, save, slopes
    from aquarium.tools.bigtank_film import kept
    t0, px = time.time(), SHEET[kind]
    per = px / S.LENGTH                                                 # texels to a body length: the relief is in body lengths
    for look in K.LOOKS:
        m = kept(f"jack7-{look}-{px}", lambda: dict(zip(("maps", "relief", "mirror"), K.maps(look, px))), K.__file__, S.__file__)
        colour, relief = m["maps"], m["relief"]
        save(linear_to_srgb(sheet(colour, px)), "bigtank_jack_colour.png" if look == "bigeye" else f"bigtank_jack_{look}_colour.png")
        if look != "bigeye":                                            # the relief is the body's, whatever its colours
            continue
        g = [sheet([np.clip(np.gradient(r, axis=a) * per, -2, 2) for r in relief], px) for a in (0, 1)]
        print("steepest relief (99.9 %):", [round(float(np.percentile(np.abs(q[::4, ::4]), 99.9)), 2) for q in g], flush=True)
        save(slopes(*g), "bigtank_jack_normal.png")
        surf = []
        for r, silver in zip(relief, m["mirror"]):                      # r how rough, g how open: as the sharks'; b how much of a mirror the skin is
            cavity = np.clip(1 + (r - gaussian_filter(r[::2, ::2], .016 * per / 2).repeat(2, 0).repeat(2, 1)[:r.shape[0], :r.shape[1]]) * 90, .35, 1)
            fine = r - gaussian_filter(r, 3)
            surf.append(np.stack([np.clip(.50 + 200 * np.abs(fine) + .25 * (1 - cavity), .40, .9), cavity, silver], -1))
        save(sheet(surf, px), "bigtank_jack_surf.png")
    print(f"trevally: textures done in {time.time() - t0:.0f}s", flush=True)


def reach(kind="bigeye", bend=BEND):
    """The furthest any point of it moves from rest, in body lengths: every phase, the fullest beat, the hardest turn either way."""
    P = S.shape(kind, 100, 8)["points"]
    return max(float(np.linalg.norm(S.swim(P, q, 1.0, b, S.KINDS[kind].wave) - P, axis=1).max()) for q in np.linspace(0, 1, 24, False) for b in (-bend, 0, bend))


def spec():
    from aquarium.tools import bigtank_behave as B
    from aquarium.tools import bigtank_tank as T
    from aquarium.tools import unreal_run as ur
    from aquarium.tools.bigtank_export import OUT
    from aquarium.tools.common import win
    tv = T.standing()["south-screen"]                                   # the stills' eye: somebody in front of the screen
    eye = np.asarray(tv["eye"], float)
    k = S.KINDS["bigeye"]

    def through(x, y, z):
        """The place that shows at (x, y) of the south TV's picture (-.5 .. .5 across and up) at depth z (bigtank_export.spec has the same)."""
        aim = np.array([tv["mid"][0] + x * tv["width"], tv["mid"][1] + y * tv["width"] * 9 / 16, tv["mid"][2]])
        return eye + (aim - eye) * (eye[2] - z) / (eye[2] - aim[2])

    still = lambda v: [round(float(v), 5)] * 2                          # a still: the last frame is this one
    floats = lambda phase, bend, amp=1.0: [*still(phase), *still(amp), *still(bend / BEND), 0, 0, 0, 0, .3, 0]      # the plug-in's twelve
    textures, meshes = {}, {}
    files = {"T_BigTankJackColour": ("bigtank_jack_colour.png", "color"), "T_BigTankJackNormal": ("bigtank_jack_normal.png", "normal"),
             "T_BigTankJackSurf": ("bigtank_jack_surf.png", "linear"),
             **{f"T_BigTankJack{look.capitalize()}Colour": (f"bigtank_jack_{look}_colour.png", "color") for look in LOOKS}}
    for name, (file, how) in files.items():
        if (OUT / file).exists():
            textures[name] = {"file": win(OUT / file), "kind": how, "stamp": ur.stamp(OUT / file)}
    for name in ("SM_BigTankJack", *(f"SM_BigTankJack_v{n}" for n in LOOKS.values())):
        if (OUT / f"{name}.glb").exists():
            meshes[name] = {"folder": "BigTank", "file": win(OUT / f"{name}.glb"), "stamp": ur.stamp(OUT / f"{name}.glb"), "nanite": True}
    looks = {look: {"mesh": f"SM_BigTankJack_v{n}", "material": f"MI_BigTankJack{look.capitalize()}", "textures": {"ColourTex": f"T_BigTankJack{look.capitalize()}Colour"}}
             for look, n in LOOKS.items() if f"SM_BigTankJack_v{n}" in meshes and f"T_BigTankJack{look.capitalize()}Colour" in textures}
    along = B.turn(np.pi / 2, 0, 0) * k.metres                          # heading right, along the glass
    # a loose group crossing the south TV a metre and more behind the glass, at different places in the beat, and one turning towards the room
    poses = {"a": [*ur.placed(along, through(-.22, .14, -.95)), *floats(.20, 0)],
             "b": [*ur.placed(B.turn(np.pi / 2 + .08, .04, 0) * k.metres, through(.12, .24, -1.30)), *floats(.55, .1)],
             "c": [*ur.placed(B.turn(np.pi / 2 - .06, -.03, 0) * k.metres, through(.02, -.10, -1.10)), *floats(.85, -.1)],
             "d": [*ur.placed(B.turn(np.pi / 2 + .03, 0, 0) * k.metres, through(-.30, -.22, -1.55)), *floats(.40, 0, .7)],
             # at the glass, as near as the school comes (a quarter of a metre behind it, 1.75 m from the eye): one level, one turned and rolled away;
             # side by side: one above the other, the upper one's shadow lay on the lower one's back and read as a dark patch in its skin
             "near": [*ur.placed(B.turn(np.pi / 2 + .06, .02, .04) * k.metres, through(-.23, .16, -.25)), *floats(.20, 0, .6)],
             "near2": [*ur.placed(B.turn(np.pi / 2 - .30, -.03, -.10) * k.metres, through(.23, -.15, -.25)), *floats(.70, .15, .6)],
             "hard": [*ur.placed(B.turn(np.pi / 2 - .35, .45, -.25) * k.metres, through(.30, .05, -.70)), *floats(.25, BEND)],     # the hardest bend, seen a little from above
             "turn": [*ur.placed(B.turn(np.pi / 2 + .75, 0, .25) * k.metres, through(.32, -.20, -.85)), *floats(.60, .9)]}
    # a school of forty at mixed headings and rolls, 3 to 6 m behind the glass: the still that measures how far the flanks differ (s00 .. s39)
    rng = np.random.default_rng(40)
    for i in range(40):
        yaw = (np.pi / 2 if rng.random() < .65 else -np.pi / 2) + rng.uniform(-1.0, 1.0)
        poses[f"s{i:02d}"] = [*ur.placed(B.turn(yaw, rng.uniform(-.12, .12), rng.uniform(-.32, .32)) * k.metres,
                                         through(rng.uniform(-.46, .46), rng.uniform(-.36, .36), rng.uniform(-6.0, -3.0))), *floats(rng.random(), rng.uniform(-.3, .3))]
    far = reach()
    kind = {"name": "Jack", "metres": k.metres, "wave": k.wave, "hertz": k.hertz, "speed": k.speed, "wpo_cm": math.ceil(far * k.metres * 100 + 2),
            "mesh": "SM_BigTankJack", "material": "M_BigTankJack", "looks": looks, "poses": poses,
            # the look (bigtank_jack_skin.hlsl, whose head says what each number is): under water the skin's own shine is small and the eye's
            # front is wet; the flank is a mirror whose plates stand upright in the fish's own frame
            "skin": (1.0, 0.05, 0.45, 1.0), "wet": (0.06, 0.20, 0.16, 0.0), "sheen": (0.90, 0.22, 1.0, 0.90), "mirror": (0.94, 3.1, 1.9, 4.1),
            "fin": (0.60, 0.0, 0.6, 0.0), "eye": (*K.IRIS["bigeye"], 0.10)}
    print(f"trevally: movement limit {kind['wpo_cm']} cm at {k.metres} m (at the record's hardest turn; {reach(bend=0) * k.metres * 100:.0f} cm swimming straight); "
          f"{k.hertz:.2f} beats a second at {k.speed} m/s", flush=True)
    d = {"numbers": numbers(), "bend": BEND, "textures": textures, "meshes": meshes, "kinds": {"jack": kind}}
    (OUT / "bigtank_jack.json").write_text(json.dumps(d, indent=1, default=float))
    print(f"bigtank_jack.json: {len(meshes)} meshes, {len(textures)} textures, looks {list(looks)}")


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
