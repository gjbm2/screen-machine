"""The big tank's fusilier for Unreal: writes into <workspace>/assets/big-tank/ beside the trevally: one mesh and three textures for the
yellowback fusilier, the same mesh with its fins in the other colours and two more sheets (colour, surface) for the blue-and-gold fusilier
(the species' variant 1), and bigtank_fusilier.json, which says everything aq_bigtank.py needs (laid out as bigtank_jack.json is: the sharks'
move shader is filled in with the fusilier's own numbers; its skin is its own, aquarium/unreal/Shaders/bigtank_fusilier_skin.hlsl). No Unreal
and no graphics card needed. Shape, skin and swimming are read from bigtank_fusilier.py and bigtank_fusilier_skin.py, never copied.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export_fusilier [mesh] [maps] [spec]      (no step: all three; under a minute)

The mesh follows docs/AQUARIUM.md: nose -Z, back +Y, 1 m from snout to the tail's tips at scale 1, so an instance's scale is its length in
metres. Its origin is the place the animal turns about (bigtank_fusilier.PIVOT). Vertex data:
  UV0      on the skin, where it is on the sheet: along the body from left to right; three bands down it: the flanks' map (both flanks share
           it), the belly's, the back's, each GUTTER texels clear of the next. On a fin, its own place: x from the root to the tip (the free
           edge), y from the front edge to the hind one
  UV1      x: 0 skin from the sheet, 1 a fin; y: 1 on the flanks, whose map runs up the body, else 0. The eye is painted on the flanks' map
  colour   a fin's colour, as its square root; alpha: how solid the fin is there (1 opaque; less: the water shows through its web)
The surface sheet: r how rough (under 0.16 only on the eye, which the shader reads as an eye: smooth and wet), g how open, b how much of a mirror
the skin is there (bigtank_fusilier_skin.py says why).

The record that moves it is the sharks' and the trevally's: phase = the tail beat (turns), amp = effort (1 = the full beat; 0 = a glide), bend =
the turn (1 = BEND radians between snout and tail tips, to the right). What the wave is, as numbers: bigtank_fusilier.DRAWN.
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

from aquarium.tools import bigtank_fusilier as S
from aquarium.tools import bigtank_fusilier_skin as K
from aquarium.tools.assets_gltf import linear_to_srgb

KIND = "yellowback"
SHEET = {KIND: 1024}                             # texels along the body: a quarter of a millimetre on a fish of 0.26 m, 9.5 to a scale (at 512 a scale was under 5 and could not be drawn)
NAME = {KIND: "Fusilier"}                        # (both as the sharks' and the trevally's exports have them: bigtank_shark_check reads them)
LOOKS = {"bluegold": 1}                          # the other looks on the same body: the species' variant number
ROWS, ROUND = 54, 4                              # the mesh: slices along, and points across the back
BEND = 1.3                                       # radians between snout and tail tips when the record's bend is 1: the sharks' own, so one record does for all
GRAIN = 40.0                                     # tiles of the hide's grain along the body: a scale's size
LENGTHS = (.22, .30)                             # the row's shortest and longest, metres
LOOK = {"skin": (1.8, 0.25, 0.45, 1.0), "wet": (0.06, 0.50, 0.02, 0.72), "sheen": (0.80, 0.22, 3.0, 0.60), "fin": (0.35, 0.70, 0.9, 0.009)}      # what each is: in spec()
GROUP = 40                                       # how many stand in the group's still (poses g00 ..)


def low() -> str:
    """The animal's name in file names; NAME[KIND] is its name in the project's asset names."""
    return NAME[KIND].lower()


def numbers() -> dict:
    """What the sharks' move shader and the fusilier's skin are filled in with, beside bigtank_export.numbers()."""
    return {"BT_SK_A0": S.AMP[0], "BT_SK_A1": S.AMP[1], "BT_SK_A2": S.AMP[2], "BT_SK_PIVOT": S.PIVOT, "BT_SK_BEND": BEND, "BT_SK_GRAIN": [GRAIN, GRAIN],
            "BT_SK_SHEET": (SHEET[KIND] - 2 * bands(SHEET[KIND])[1]) / SHEET[KIND], "BT_SK_BAND": bands(SHEET[KIND])[2] / SHEET[KIND]}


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
        raise SystemExit(f"three bands of {band} texels do not fit a sheet of {px}: bigtank_fusilier.HALF is too wide")

    def fit(a):
        one = lambda c: np.asarray(Image.fromarray(np.ascontiguousarray(c.T, np.float32), "F").resize((px - 2 * g, w), Image.Resampling.LANCZOS))
        a = one(a) if a.ndim == 2 else np.stack([one(a[..., i]) for i in range(a.shape[2])], -1)
        return np.pad(a, ((g, g), (g, g)) + ((0, 0),) * (a.ndim - 2), "edge")
    out = np.concatenate([fit(m) for m in maps])
    return np.pad(out, ((0, px - len(out)), (0, 0)) + ((0, 0),) * (out.ndim - 2), "edge")


def outward(s):
    """The faces wound so that every part's outside is its front (anticlockwise from outside, as glTF wants)."""
    P, F, skin, hint = s["points"], s["faces"].copy(), s["skin"], s["hint"]
    form = S.Form(KIND)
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


def mesh():
    from aquarium.tools.bigtank_export import OUT, glb, smooth
    for look, name in ((KIND, f"SM_BigTank{NAME[KIND]}"), *((k, f"SM_BigTank{NAME[KIND]}_v{n}") for k, n in LOOKS.items())):
        s = S.shape(KIND, ROWS, ROUND, look)
        P, skin = s["points"], s["skin"]
        F = outward(s)
        plain = skin < 0
        uv = sheet_uv(s["flat"], skin, SHEET[KIND])
        uv[plain] = np.clip(s["flat"][plain] - 1, 0, 1)                 # a fin's own place
        what = np.stack([plain.astype(float), (skin == 0).astype(float)], -1)
        colour = np.concatenate([np.where(plain[:, None], np.sqrt(s["colours"][:, :3]), 1.0), np.where(plain, s["colours"][:, 3], 1.0)[:, None]], 1)
        n = smooth(P, F)
        fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
        agree = (fn * n[F[:, 0]]).sum(1) > 0
        print(f"{name} ({look}): {len(P)} points, {len(F)} triangles, faces that look the way their points' normals do: {agree.mean():.4f}", flush=True)
        glb(OUT / f"{name}.glb", name, P, F, n, [uv, what], colour)


def maps():
    from aquarium.tools.bigtank_export import OUT, save, slopes
    from aquarium.tools.bigtank_film import kept
    t0, px = time.time(), SHEET[KIND]
    per = px / S.LENGTH                                                 # texels to a body length: the relief is in body lengths
    for look in K.LOOKS:
        m = kept(f"{low()}2-{look}-{px}", lambda: dict(zip(("maps", "relief", "silver", "gloss"), K.maps(look, px))), K.__file__, S.__file__)
        colour, relief, silver, gloss = m["maps"], m["relief"], m["silver"], m["gloss"]
        tag = "" if look == KIND else f"_{look}"
        save(linear_to_srgb(sheet(colour, px)), f"bigtank_{low()}{tag}_colour.png")
        surf = []
        for r, sv, gl in zip(relief, silver, gloss):                    # r how rough, g how open, b how much of a mirror
            cavity = np.clip(1 + (r - gaussian_filter(r, .016 * per)) * 90, .35, 1)
            # (second still: at .30 the lamps' sheen on the yellow washed it to lemon; pigment is the rougher, the mirror has its own roughness.
            # Second round: every scale has its own roughness, and its hind edge is the smoother; the eye alone is under 0.16)
            rough = np.clip(.34 + .26 * (1 - sv) + gl + .20 * (1 - cavity), .22, .9)
            surf.append(np.stack([np.where(gl < -.5, .10, np.where(gl < -.25, .10 + (gl + .5) * .48, rough)), cavity, sv], -1))
        save(sheet(surf, px), f"bigtank_{low()}{tag}_surf.png")
        if look != KIND:                                                # the relief is the body's, whatever its colours
            continue
        g = [sheet([np.clip(np.gradient(r, axis=a) * per, -2, 2) for r in relief], px) for a in (0, 1)]
        print("steepest relief (99.9 %):", [round(float(np.percentile(np.abs(q[::4, ::4]), 99.9)), 2) for q in g], flush=True)
        save(slopes(*g), f"bigtank_{low()}_normal.png")
    print(f"{low()}: textures done in {time.time() - t0:.0f}s", flush=True)


def reach(kind=None, bend=BEND):
    """The furthest any point of it moves from rest, in body lengths: every phase, the fullest beat, the hardest turn either way."""
    kind = kind or KIND
    P = S.shape(kind, 80, 8)["points"]
    return max(float(np.linalg.norm(S.swim(P, q, 1.0, b, S.KINDS[kind].wave) - P, axis=1).max()) for q in np.linspace(0, 1, 24, False) for b in (-bend, 0, bend))


def spec():
    from aquarium.tools import bigtank_behave as B
    from aquarium.tools import bigtank_tank as T
    from aquarium.tools import unreal_run as ur
    from aquarium.tools.bigtank_export import OUT
    from aquarium.tools.common import win
    panes, _ = T.panes()
    tv = panes["south-screen"]
    eye = np.asarray(tv["eye"], float)
    k = S.KINDS[KIND]

    def through(x, y, z):
        """The place that shows at (x, y) of the south TV's picture (-.5 .. .5 across and up) at depth z (bigtank_export.spec has the same)."""
        aim = np.array([tv["mid"][0] + x * tv["width"], tv["mid"][1] + y * tv["width"] * 9 / 16, tv["mid"][2]])
        return eye + (aim - eye) * (eye[2] - z) / (eye[2] - aim[2])

    still = lambda v: [round(float(v), 5)] * 2                          # a still: the last frame is this one
    floats = lambda phase, bend, amp=1.0: [*still(phase), *still(amp), *still(bend / BEND), 0, 0, 0, 0, .3, 0]      # the plug-in's twelve
    textures, meshes = {}, {}
    files = {f"T_BigTank{NAME[KIND]}Colour": (f"bigtank_{low()}_colour.png", "color"), f"T_BigTank{NAME[KIND]}Normal": (f"bigtank_{low()}_normal.png", "normal"),
             f"T_BigTank{NAME[KIND]}Surf": (f"bigtank_{low()}_surf.png", "linear"),
             **{f"T_BigTank{NAME[KIND]}{look.capitalize()}Colour": (f"bigtank_{low()}_{look}_colour.png", "color") for look in LOOKS},
             **{f"T_BigTank{NAME[KIND]}{look.capitalize()}Surf": (f"bigtank_{low()}_{look}_surf.png", "linear") for look in LOOKS}}
    for name, (file, how) in files.items():
        if (OUT / file).exists():
            textures[name] = {"file": win(OUT / file), "kind": how, "stamp": ur.stamp(OUT / file)}
    for name in (f"SM_BigTank{NAME[KIND]}", *(f"SM_BigTank{NAME[KIND]}_v{n}" for n in LOOKS.values())):
        if (OUT / f"{name}.glb").exists():
            meshes[name] = {"folder": "BigTank", "file": win(OUT / f"{name}.glb"), "stamp": ur.stamp(OUT / f"{name}.glb"), "nanite": True}
    looks = {look: {"mesh": f"SM_BigTank{NAME[KIND]}_v{n}", "material": f"MI_BigTank{NAME[KIND]}{look.capitalize()}",
                    "textures": {"ColourTex": f"T_BigTank{NAME[KIND]}{look.capitalize()}Colour", "SurfTex": f"T_BigTank{NAME[KIND]}{look.capitalize()}Surf"}}
             for look, n in LOOKS.items() if f"SM_BigTank{NAME[KIND]}_v{n}" in meshes and f"T_BigTank{NAME[KIND]}{look.capitalize()}Colour" in textures}
    m = k.metres
    along = B.turn(np.pi / 2, 0, 0) * m                                 # heading right, along the glass
    # close: one a hand's breadth behind the glass, side on, as the photographs have it (the still beside the photograph); a few passing at half a
    # metre and a metre, at different places in the beat; one turning towards the room
    # (second round: `metre`, one side on a metre behind the glass, as the tank shows most of them; `head`, one 12 cm behind it for a still made
    # large, to see the head and the eye)
    poses = {"side": [*ur.placed(along, through(.0, .0, -.22)), *floats(.20, 0)],
             "metre": [*ur.placed(along, through(.0, .05, -1.00)), *floats(.20, 0)],
             "head": [*ur.placed(B.turn(np.pi / 2 - .10, 0, 0) * m, through(.04, .0, -.12)), *floats(.20, 0, .3)],
             "a": [*ur.placed(along, through(-.22, .14, -.55)), *floats(.20, 0)],
             "b": [*ur.placed(B.turn(np.pi / 2 + .08, .04, 0) * m, through(.12, .24, -.80)), *floats(.55, .1)],
             "c": [*ur.placed(B.turn(np.pi / 2 - .06, -.03, 0) * m, through(.02, -.10, -.65)), *floats(.85, -.1)],
             "d": [*ur.placed(B.turn(np.pi / 2 + .03, 0, 0) * m, through(-.30, -.22, -1.00)), *floats(.40, 0, .7)],
             "turn": [*ur.placed(B.turn(np.pi / 2 + .75, 0, .1) * m, through(.32, -.20, -.50)), *floats(.60, .9)]}
    # the group: GROUP of them from a metre to seven behind the glass (second round: at one to three every fish was as bright as the next: the
    # tank's water takes a fifth of the light in three metres and two fifths in seven), all much the same way, no two alike
    rng = np.random.default_rng(7)
    lengths = rng.uniform(*LENGTHS, GROUP)
    for i in range(GROUP):
        at = through(rng.uniform(-.46, .46), rng.uniform(-.30, .40), -(1.0 + 6.0 * rng.uniform(0, 1) ** 1.5))
        way = B.turn(np.pi / 2 + rng.normal(0, .14), rng.normal(0, .06), rng.normal(0, .04)) * lengths[i]
        poses[f"g{i:02d}"] = [*ur.placed(way, at), *floats(rng.uniform(0, 1), rng.normal(0, .12), rng.uniform(.6, 1.0))]
    far = reach()
    kind = {"name": NAME[KIND], "metres": m, "wave": k.wave, "hertz": k.hertz, "speed": k.speed, "wpo_cm": math.ceil(far * LENGTHS[1] * 100 + 2), "wpo_at_m": LENGTHS[1],
            "mesh": f"SM_BigTank{NAME[KIND]}", "material": f"M_BigTank{NAME[KIND]}", "looks": looks, "poses": poses, "group": GROUP,
            # the look (bigtank_fusilier_skin.hlsl): Skin (relief, grain, a fin's roughness, gain); Wet (the skin's own shine under water: small);
            # Sheen (how much of a mirror the mirror parts are, the mirror's roughness, how bright the lit water is in it); Fin (light through a fin, its rays)
            # Second round: Wet y the eye's shine; Fin y how much of the water behind shows through a fin's web where it is not solid
            **LOOK}
    print(f"{low()}: movement limit {kind['wpo_cm']} cm for one of {kind['wpo_at_m']} m (the row's longest; at the record's hardest turn; "
          f"{reach(bend=0) * LENGTHS[1] * 100:.0f} cm swimming straight); {k.hertz:.2f} beats a second at {k.speed} m/s for one of {m} m", flush=True)
    d = {"numbers": numbers(), "bend": BEND, "textures": textures, "meshes": meshes, "kinds": {low(): kind}}
    (OUT / f"bigtank_{low()}.json").write_text(json.dumps(d, indent=1, default=float))
    print(f"bigtank_{low()}.json: {len(meshes)} meshes, {len(textures)} textures, looks {list(looks)}")


def run(asked):
    from aquarium.tools.bigtank_export import OUT
    OUT.mkdir(parents=True, exist_ok=True)
    for name, do in (("mesh", mesh), ("maps", maps), ("spec", spec)):
        if name in asked or not asked:
            do()


if __name__ == "__main__":
    run(sys.argv[1:])
