"""The big tank's sharks for Unreal: writes into <workspace>/assets/big-tank/ beside the manta (bigtank_export.py): a mesh and three textures for
each kind, and bigtank_sharks.json, which says everything aq_bigtank.py needs to import them and build their materials (the note
aquarium/handover/big-tank-sharks.md has the function). No Unreal and no graphics card needed. Shape, skin and swimming are read from
bigtank_shark.py and bigtank_shark_skin.py, never copied.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export_shark [sandtiger] [blacktip] [mesh] [maps] [wear] [spec]
    (no kind: both; no step: all four. `maps` is the long one: about a minute a kind at 2048, four at 4096; it is kept between runs)

A mesh follows docs/AQUARIUM.md: nose -Z, back +Y, 1 m from snout to tail tip at scale 1, so an instance's scale is its length in metres. Its origin
is the place the animal turns about (bigtank_shark.PIVOT). Vertex data:
  UV0      where it is on the sheet: along the body from left to right; three bands down it: the flanks' map (both flanks share it), the belly's,
           the back's, each GUTTER texels clear of the next. On an eyeball: its own place, towards the tail and up, 1 at its rim (the skin's
           shader draws the eye from it: painted on its points, the importer's thinning left a pale blob)
           On a fin: its own place, x from root to tip, y from the front edge to the hind one (under 0.99; the other plain parts sit at 0.999)
  UV1      x: 0 skin from the sheet, 1 a plain part (fins, tail, teeth), 2 an eyeball; y: 1 on the flanks, whose map runs up the body, else 0;
           on an eyeball y says whose: 0 the sand tiger's, 1 the blacktip's
  colour   a plain part's colour, as its square root

The joins between the bands (24 Dec): they lie well inside each band and the maps agree across them (bigtank_shark_check `seam`). The pale dashed
line of the first Unreal still was the sampler, which read the sheet's smallest copy wherever the place on the sheet jumps between neighbours on the
screen; bigtank_shark_skin.hlsl now gives it its steps.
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

from aquarium.tools import bigtank_shark as S
from aquarium.tools import bigtank_shark_skin as K
from aquarium.tools.assets_gltf import linear_to_srgb

SHEET = {"sandtiger": 4096, "blacktip": 4096}    # texels along the body: 0.6 mm on the sand tiger, 0.35 mm on the blacktip
NAME = {"sandtiger": "Sandtiger", "blacktip": "Blacktip"}
ROWS, ROUND = 560, 40                            # the mesh: slices along, and points round a quarter
BEND = 1.3                                       # radians between snout and tail tip when the record's bend is 1 (bigtank_shark_behave.Shark.record)
GRAIN = 28.0                                     # tiles of the hide's grain along the body
# What the skin's shader is given for each kind (bigtank_shark_skin.hlsl; aq_bigtank.shark() passes them on). `detail`: dark flecks, clouding, the
# fins' rays, each 1 = as in the photographs. `wet`: the skin's specular and the eye's, the eye's roughness, 1 = the eye as photographed. Under water
# a skin mirrors little (its index is close to the water's): 0.28 and an eye of 0.5 were the air's, and looked like plastic with a white-ringed eye.
# `wear` (24 Dec, the owner: "a bit polished / perfect"): the marks' strength, their relief, the rusty spots, the blotches; its sheet is bigtank_shark_skin.wear.
LOOK = {"sandtiger": {"detail": (1.0, 0.8, 0.6, 0.46), "wet": (0.07, 0.05, 0.45, 1.0), "skin": (1.3, 0.55, 0.62, 1.0), "wear": (1.0, 1.0, 1.5, 0.50)},
        "blacktip": {"detail": (0.75, 0.7, 0.6, 0.38), "wet": (0.07, 0.05, 0.45, 1.0), "skin": (1.3, 0.50, 0.62, 1.0), "wear": (1.0, 0.9, 0.0, 0.45)}}


def numbers() -> dict:
    """What the sharks' shaders are filled in with, beside bigtank_export.numbers()."""
    share = {(px - 2 * bands(px)[1]) / px for px in SHEET.values()}    # of the sheet's width that a body length takes: the same on every sheet
    if len(share) != 1:
        raise SystemExit(f"the sheets give a body length different shares of their width: {share}")
    return {"BT_SK_A0": S.AMP[0], "BT_SK_A1": S.AMP[1], "BT_SK_A2": S.AMP[2], "BT_SK_PIVOT": S.PIVOT, "BT_SK_BEND": BEND, "BT_SK_GRAIN": [GRAIN, GRAIN],
            "BT_SK_SHEET": share.pop(), "BT_SK_WEAR": K.WEAR}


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

    def fit(a):
        one = lambda c: np.asarray(Image.fromarray(np.ascontiguousarray(c.T, np.float32), "F").resize((px - 2 * g, w), Image.Resampling.LANCZOS))
        a = one(a) if a.ndim == 2 else np.stack([one(a[..., i]) for i in range(a.shape[2])], -1)
        return np.pad(a, ((g, g), (g, g)) + ((0, 0),) * (a.ndim - 2), "edge")
    out = np.concatenate([fit(m) for m in maps])
    return np.pad(out, ((0, px - len(out)), (0, 0)) + ((0, 0),) * (out.ndim - 2), "edge")


def outward(s, kind):
    """The faces wound so that every part's outside is its front (anticlockwise from outside, as glTF wants), and which points are eyeballs."""
    P, F, skin = s["points"], s["faces"].copy(), s["skin"]
    form, k = S.Form(kind), S.KINDS[kind]
    link = coo_matrix((np.ones(2 * len(F)), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), (len(P), len(P)))
    count, part = connected_components(link, False)
    first = np.array([np.argmax(part == q) for q in range(count)])
    size = np.bincount(part, minlength=count)
    fp, eye, report = part[F[:, 0]], np.zeros(len(P), bool), []
    for q in range(count):
        m = fp == q
        f, pts = F[m], P[part == q]
        n = np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])
        mid = P[f].mean(1)
        twin = next((t for t in (q - 1, q + 1) if 0 <= t < count and size[t] == size[q] and size[q] > 500 and skin[first[q]] < 0
                     and s["flat"][first[q], 0] >= 1 and np.array_equal(s["flat"][part == q], s["flat"][part == t])), None)
        if skin[first[q]] >= 0:                                         # the body's skin: away from its middle line
            out, what = mid - np.stack([0 * mid[:, 0], form.mid(np.clip(mid[:, 2] + S.PIVOT, 0, 1)), mid[:, 2]], -1), "skin"
        elif twin is not None:                                          # one face of a fin: away from its other face
            away = np.zeros_like(P)
            away[part == q] = pts - P[part == twin]
            out, what = away[f].mean(1), "fin"
        elif size[q] > 500:                                             # an eye: away from the head's middle
            out, what = np.stack([np.sign(mid[:, 0]), 0 * mid[:, 0], 0 * mid[:, 0]], -1), "eye"
            eye |= part == q
        else:
            out, what = mid - pts.mean(0), "tooth"
        way = (n * out).sum()
        if way < 0:
            F[m] = f[:, ::-1]
        report.append(what + ("*" if way < 0 else ""))
    tally = {w: (sum(r.rstrip("*") == w for r in report), sum(r == w + "*" for r in report)) for w in ("skin", "fin", "eye", "tooth")}
    print("parts (of which turned round):", ", ".join(f"{n} {w} ({t})" for w, (n, t) in tally.items()), flush=True)
    if tally["eye"][0] != 2 or abs(P[eye][:, 2].mean() - (k.eye[0] - S.PIVOT)) > .02:
        raise SystemExit("the eyes were not found where the kind says they are")
    return F, eye


def mesh(kind):
    from aquarium.tools.bigtank_export import OUT, glb, smooth
    s = S.shape(kind, ROWS, ROUND)
    P, skin = s["points"], s["skin"]
    F, eye = outward(s, kind)
    plain = skin < 0
    uv = sheet_uv(s["flat"], skin, SHEET[kind])
    uv[plain] = (.5, .999)                                              # nothing is read there
    fin = plain & (s["flat"][:, 0] >= 1)                                # a fin's own place: root to tip, front edge to hind edge (under 0.99)
    uv[fin] = (s["flat"][fin] - 1) * (1, .98)
    at, up, r = S.KINDS[kind].eye
    uv[eye] = np.stack([P[eye, 2] + S.PIVOT - at, P[eye, 1] - up], -1) / r      # an eye's own place: bigtank_shark._eyes's b and c
    if np.abs(uv[eye]).max() > 1.001:
        raise SystemExit("an eyeball's points are not where the kind's eye is")
    what = np.stack([plain + eye.astype(float), np.where(eye, float(kind == "blacktip"), (skin == 0).astype(float))], -1)
    colour = np.concatenate([np.where(plain[:, None], np.sqrt(s["colours"]), 1.0), np.ones((len(P), 1))], 1)
    n = smooth(P, F)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    agree = (fn * n[F[:, 0]]).sum(1) > 0
    print(f"{kind}: {len(P)} points, eyeball points {eye.sum()}, faces that look the way their points' normals do: {agree.mean():.4f}", flush=True)
    glb(OUT / f"SM_BigTank{NAME[kind]}.glb", f"SM_BigTank{NAME[kind]}", P, F, n, [uv, what], colour)


def maps(kind):
    from aquarium.tools.bigtank_export import OUT, save, slopes
    from aquarium.tools.bigtank_film import kept
    t0, px = time.time(), SHEET[kind]
    m = kept(f"shark-{kind}-{px}", lambda: dict(zip(("maps", "relief"), K.maps(kind, px))), K.__file__, S.__file__)
    print(f"{kind}: maps {time.time() - t0:.0f}s", flush=True)
    colour, relief = m["maps"], m["relief"]
    per = px / S.LENGTH                                                 # texels to a body length: the relief is in body lengths
    low = NAME[kind].lower()
    save(linear_to_srgb(sheet(colour, px)), f"bigtank_{low}_colour.png")
    # slopes along the sheet (the body's length) and down it (across the map)
    g = [sheet([np.clip(np.gradient(r, axis=a) * per, -2, 2) for r in relief], px) for a in (0, 1)]
    print("steepest relief (99.9 %):", [round(float(np.percentile(np.abs(q[::4, ::4]), 99.9)), 2) for q in g], flush=True)
    save(slopes(*g), f"bigtank_{low}_normal.png")
    surf, flesh = [], K.wet(kind, px)
    for r, gum in zip(relief, flesh):                                                    # r how rough, g how open: as the manta's
        cavity = np.clip(1 + (r - gaussian_filter(r[::4, ::4], .016 * per / 4).repeat(4, 0).repeat(4, 1)[:r.shape[0], :r.shape[1]]) * 90, .35, 1)
        fine = r - gaussian_filter(r, 5)
        surf.append(np.stack([np.clip(.50 + 260 * np.abs(fine) + .25 * (1 - cavity), .3, .9) * (1 - .46 * gum), cavity, np.ones_like(r)], -1))
    save(sheet(surf, px), f"bigtank_{low}_surf.png")
    print(f"{kind}: textures done in {time.time() - t0:.0f}s", flush=True)


def wear(kind):
    from aquarium.tools.bigtank_export import OUT
    a = np.round(K.wear(kind) * 255).astype(np.uint8)
    Image.fromarray(a, "RGBA").save(OUT / f"bigtank_{NAME[kind].lower()}_wear.png", compress_level=1)
    print(f"{kind}: wear sheet {a.shape[1]}x{a.shape[0]}", flush=True)


def reach(kind, bend=BEND):
    """The furthest any point of it moves from rest, in body lengths: every phase, the fullest beat, the hardest turn either way."""
    P = S.shape(kind, 100, 8)["points"]
    return max(float(np.linalg.norm(S.swim(P, q, 1.0, b, S.KINDS[kind].wave) - P, axis=1).max()) for q in np.linspace(0, 1, 24, False) for b in (-bend, 0, bend))


def stroke(kind):
    """The moment of the beat at which the tail's tip is furthest to one side."""
    P = S.shape(kind, 100, 8)["points"]
    tip = int(np.argmax(P[:, 2]))
    return float(max(np.linspace(0, 1, 48, False), key=lambda q: np.linalg.norm(S.swim(P, q, 1.0, 0, S.KINDS[kind].wave)[tip] - P[tip])))


def spec():
    from aquarium.tools import bigtank_behave as B
    from aquarium.tools import bigtank_tank as T
    from aquarium.tools import unreal_run as ur
    from aquarium.tools.bigtank_export import OUT
    from aquarium.tools.common import win
    panes, _ = T.panes()
    south = float(panes["south-screen"]["mid"][0])
    # the window's eye stands between the TVs: nine metres back, the south TV's picture is centred here
    eye, mid = panes["south-screen"]["eye"], panes["south-screen"]["mid"]
    deep = eye + (mid - eye) * (9.0 + eye[2]) / eye[2]
    back = lambda d: eye + (mid - eye) * (d + eye[2]) / eye[2]           # the picture's centre, d metres behind the glass
    still = lambda v: [round(float(v), 5)] * 2                          # a still: the last frame is this one
    floats = lambda phase, bend, seed=.3: [*still(phase), *still(1), *still(bend / BEND), 0, 0, 0, 0, seed, 0]      # the plug-in's twelve
    textures, meshes, kinds = {}, {}, {}
    # the far poses stand apart (sand tiger high on the left, blacktip on the right, the turtle low in the middle): one picture holds all three
    for kind, name in NAME.items():
        k, low = S.KINDS[kind], name.lower()
        for part, how in (("Colour", "color"), ("Normal", "normal"), ("Surf", "linear"), ("Wear", "mask")):
            f = OUT / f"bigtank_{low}_{part.lower()}.png"
            if f.exists():
                textures[f"T_BigTank{name}{part}"] = {"file": win(f), "kind": how, "stamp": ur.stamp(f)}
        f = OUT / f"SM_BigTank{name}.glb"
        if f.exists():
            meshes[f"SM_BigTank{name}"] = {"folder": "BigTank", "file": win(f), "stamp": ur.stamp(f), "nanite": True}
        near = -(.24 * k.metres + .12)                                  # where a pass along the glass holds it (bigtank_shark_behave)
        along = B.turn(np.pi / 2, 0, 0) * k.metres                      # heading right, along the glass
        kinds[kind] = {"name": name, "metres": k.metres, "wave": k.wave, "wpo_cm": math.ceil(reach(kind) * k.metres * 100 + 2),
                       "mesh": f"SM_BigTank{name}", "material": f"M_BigTank{name}", **LOOK[kind],
                       "poses": {"side": [*ur.placed(along, [south, -.12, near]), *floats(.2, 0)],
                                 "turn": [*ur.placed(B.turn(np.pi / 2 + .5, 0, .2) * k.metres, [south, -.05, near - .9]), *floats(.6, .8)],
                                 # for judging the skin beside photographs: the head close to the glass, coming on at an angle; and ten metres off
                                 "head": [*ur.placed(B.turn(np.pi / 2 + .75, 0, .05) * k.metres,
                                                     [south + .30 - S.PIVOT * k.metres * math.cos(.75), -.02, -.30 - S.PIVOT * k.metres * math.sin(.75)]), *floats(.35, .25)],
                                 # the second round's views: a metre behind the glass coming on at an angle, and side on five metres back
                                 "one": [*ur.placed(B.turn(np.pi / 2 + .75, 0, .05) * k.metres,
                                                    [back(1)[0] + .45 - S.PIVOT * k.metres * math.cos(.75), back(1)[1], -1.0 - S.PIVOT * k.metres * math.sin(.75)]), *floats(.35, .25)],
                                 "five": [*ur.placed(along, [back(5)[0] + (-.5 if kind == "sandtiger" else 1.3), back(5)[1] + (.45 if kind == "sandtiger" else -.55), -5.0]), *floats(.2, 0)],
                                 # another of its kind, by its seed alone; and from above at the end of a tail stroke (its back turned to the glass)
                                 "other": [*ur.placed(along, [back(5)[0] + (-.5 if kind == "sandtiger" else -.6), back(5)[1] + (-.45 if kind == "sandtiger" else .15), -5.0]), *floats(.45, 0, .77)],
                                 "above": [*ur.placed(B.turn(np.pi / 2, 0, np.pi / 2) * k.metres, [back(1.6)[0] + .12 * k.metres, back(1.6)[1], -1.6]), *floats(stroke(kind), 0)],
                                 # its tail from behind: going off into the tank to the right, the middle of the tail half a metre from the glass
                                 "behind": [*ur.placed(B.turn(.60, 0, 0) * k.metres, [back(.55)[0] + .50 * k.metres * math.sin(.60), back(.55)[1] - .03 * k.metres,
                                                                                      -.55 - .50 * k.metres * math.cos(.60)]), *floats(.2, 0)],
                                 "far": [*ur.placed(along, [deep[0] + (1.2 if kind == "sandtiger" else 2.9), deep[1] + (.6 if kind == "sandtiger" else -.2), -9.0]), *floats(.2, 0)]}}
        print(f"{kind}: movement limit {kinds[kind]['wpo_cm']} cm (at the hardest turn; {reach(kind, 1.04) * k.metres * 100:.0f} cm at the hardest the behaviour makes, "
              f"{reach(kind, 0) * k.metres * 100:.0f} cm swimming straight)", flush=True)
    d = {"numbers": numbers(), "bend": BEND, "textures": textures, "meshes": meshes, "kinds": kinds}
    (OUT / "bigtank_sharks.json").write_text(json.dumps(d, indent=1, default=float))
    print(f"bigtank_sharks.json: {len(meshes)} meshes, {len(textures)} textures")


if __name__ == "__main__":
    from aquarium.tools.bigtank_export import OUT
    OUT.mkdir(parents=True, exist_ok=True)
    todo = sys.argv[1:]
    which = [k for k in NAME if k in todo] or list(NAME)
    steps = [s for s in ("mesh", "maps", "wear", "spec") if s in todo] or ["mesh", "maps", "wear", "spec"]
    for kind in which:
        if "mesh" in steps:
            mesh(kind)
        if "maps" in steps:
            maps(kind)
        if "wear" in steps:
            wear(kind)
    if "spec" in steps:
        spec()
