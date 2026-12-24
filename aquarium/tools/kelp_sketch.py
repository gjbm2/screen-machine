"""The kelp forest as plain grey solids through both real windows, in seconds and without Unreal: for composing the view (docs/AQUARIUM_DAY.md, step 2).

    chrt -i 0 taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=. \
        ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.kelp_sketch [--width 640] [--out layout.jpg]

One space behind both TVs, life size. Metres; the glass is the plane z = 0 and the water z < 0; x runs to the viewer's right, 0 midway between the
TVs; y = 0 is the TVs' middle. The windows and the eye come from the room as recorded (aquarium/service/views.py), never from numbers here.

The secret house stands on a rock ledge at the forest's inner edge. Left of a line that runs away to the left the rock drops to the forest's bed, and
the tall plants that stand there pass the windows with their bushy middles. On the ledge stand young plants, seen whole, and boulders. The sea surface
is a little above the windows, so its light and the canopy show along the top of both pictures.

Rays against capsules (plants), spheres (boulders, holdfasts) and three planes (ledge top, ledge face, surface); the water by distance. Prints, for each
window, the share of the picture that is floor and rock, open water, water surface, kelp (near, middle, far) and window edge. The layout's numbers
are the constants below, until the scene has a file of its own.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import views
from aquarium.tools.common import renders

SCREENS = ("south-screen", "north-screen")       # the left TV, the right TV
EYE_BACK = None            # metres from the glass; None: where the room's own viewpoint is
EYE_DROP = None            # metres below the pane's middle; None: the room's

# The water
SURFACE = 2.0              # y of the sea surface: 2.0 m above the TVs' middle
DEEP = -4.6                # y of the forest's bed: 6.6 m of water over it
SIGHT = 12.0               # metres at which a dark thing has 2% of its contrast left
SEEN = 0.08                # contrast below which a thing counts as open water
SURFACE_SEEN = 14.0        # metres from the eye within which the surface counts as seen

# The ledge the house stands on: its top is y = LEDGE_Y + LEDGE_RISE * d at d metres behind the glass; it lies right of x = EDGE_X - EDGE_RUN * d
LEDGE_Y, LEDGE_RISE = -0.95, 0.035
EDGE_X, EDGE_RUN = 0.2, 0.55

# Tall plants on the forest's bed: (x, metres behind the glass, radius of the column of blades, lean of its top to the right)
TALL = [
    (-4.05, 1.7, 0.40, 0.45),         # the near column, as in the film: fills the left third of the left TV
    (-3.7, 4.0, 0.34, 0.5), (-4.2, 6.0, 0.36, 0.6), (-6.6, 5.0, 0.38, 0.6), (-5.7, 7.5, 0.38, 0.7), (-7.5, 9.0, 0.40, 0.8), (-6.0, 9.2, 0.40, 0.8),
    (-9.1, 10.5, 0.42, 0.8), (-7.2, 10.8, 0.40, 0.8), (-10.6, 8.0, 0.42, 0.7), (-11.4, 11.6, 0.44, 0.8),
]
# Young plants on the ledge: (x, behind the glass, radius, lean)
YOUNG = [
    (1.75, 3.3, 0.22, 0.35), (4.3, 3.8, 0.24, 0.4), (3.1, 5.6, 0.24, 0.45), (6.2, 5.2, 0.26, 0.45), (2.3, 7.6, 0.26, 0.5), (5.0, 7.9, 0.28, 0.5),
    (8.2, 7.0, 0.28, 0.5), (7.0, 9.6, 0.30, 0.55), (3.6, 10.4, 0.30, 0.55), (10.4, 9.8, 0.32, 0.55),
    (-1.75, 4.4, 0.20, 0.4), (-2.4, 7.2, 0.22, 0.5), (-1.6, 9.6, 0.24, 0.5), (-3.4, 11.0, 0.26, 0.5),
    (0.1, 5.0, 0.24, 0.4), (-0.4, 8.5, 0.26, 0.5),                      # behind the wall between the TVs: an animal passes them unseen
]
FROND = (3.42, 1.2, 0.17, -0.25)      # the one frond close to the glass: the right TV's right edge, leaning in
# Boulders on the ledge: (x, behind the glass, radius, how much of the radius is buried)
BOULDERS = [(2.9, 2.7, 0.48, 0.5), (3.9, 3.2, 0.36, 0.45), (5.6, 4.6, 0.65, 0.5), (1.9, 5.0, 0.42, 0.5), (4.0, 6.8, 0.75, 0.5), (7.6, 8.2, 0.9, 0.5),
            (-1.9, 3.4, 0.45, 0.45), (-2.7, 5.6, 0.6, 0.5), (-3.6, 8.6, 0.8, 0.5), (0.4, 3.6, 0.5, 0.5)]

FLOOR, WATER, TOP, NEAR, MID, FAR, EDGE = "floor and rock", "open water", "water surface", "kelp within 2.5 m", "kelp 2.5 to 6 m", "kelp beyond 6 m", "window edge"
KINDS = (WATER, TOP, FLOOR, NEAR, MID, FAR, EDGE)


def panes() -> dict[str, dict]:
    """Each TV at life size: its glass corners, and the eye that looks through it. The eye's place from side to side is the one the aquarium uses
    (half way between straight on and the room's viewpoint); its height and its distance from the glass are the room's viewpoint's own."""
    blend = views.windows(scale=1.0)
    room = views.windows(scale=1.0, strength=1.0)
    out = {}
    for s in SCREENS:
        w = {k: np.array(v, float) for k, v in blend[s].items()}
        mid = (w["lr"] + w["ul"]) / 2
        back = float(room[s]["eye"][2]) if EYE_BACK is None else EYE_BACK
        drop = mid[1] - float(room[s]["eye"][1]) if EYE_DROP is None else EYE_DROP
        w["eye"] = np.array([w["eye"][0], mid[1] - drop, back])
        out[s] = w
    return out


def ledge_top(x, d):
    return LEDGE_Y + LEDGE_RISE * np.asarray(d, float)


def solids() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(capsule starts, capsule ends, capsule radii, spheres as x y z r)."""
    a, b, r, balls = [], [], [], []

    def plant(x, d, rad, lean, foot, bare, thin):
        """A column from its foot to the surface: bare stems below, the column of blades above. It bends in its lower half and stands straight above."""
        h = SURFACE - foot
        at = [np.array([x + lean * min(1.0, 1.6 * f) ** 1.5, foot + f * h, -d]) for f in np.linspace(0, 1, 7)]
        for p, q in zip(at[:-1], at[1:]):
            lo, hi = p[1] - foot, q[1] - foot
            if hi <= bare:
                a.append(p), b.append(q), r.append(thin)
            elif lo >= bare:
                a.append(p), b.append(q), r.append(rad)
            else:
                m = p + (q - p) * (bare - lo) / (hi - lo)
                a.extend([p, m]), b.extend([m, q]), r.extend([thin, rad])
        balls.append([x, foot + 0.05, -d, max(0.16, 0.6 * rad)])                  # the holdfast

    for x, d, rad, lean in TALL:
        plant(x, d, rad, lean, DEEP, 1.0, 0.10)
    for x, d, rad, lean in YOUNG:
        plant(x, d, rad, lean, float(ledge_top(x, d)), 0.45, 0.05)
    x, d, rad, lean = FROND
    plant(x, d, rad, lean, float(ledge_top(x, d)), 0.35, 0.03)
    for x, d, rad, sunk in BOULDERS:
        balls.append([x, float(ledge_top(x, d)) + rad * (1 - 2 * sunk), -d, rad])
    return np.array(a), np.array(b), np.array(r), np.array(balls)


def cast(o: np.ndarray, d: np.ndarray, w: dict, size: tuple[int, int]):
    """Rays from the glass, one a pixel, rows from the top. -> (metres to the first thing, its kind, its normal).
    A plant or a boulder is tried only against the rays of the part of the picture it can be in."""
    n = len(o)
    nx, ny = size
    t, kind, normal = np.full(n, 1e9), np.full(n, KINDS.index(WATER)), np.zeros((n, 3))
    a, b, rad, balls = solids()
    eye, wide, high = w["eye"], w["lr"][0] - w["ll"][0], w["ul"][1] - w["ll"][1]

    def rays(points, r):
        """The rays that can meet a thing of radius r round these points; None when it is out of the picture or reaches the glass."""
        lo, hi = np.array([nx, ny]), np.array([0, 0])
        for p in points:
            if p[2] + r >= -0.02:
                return None
            s = eye[2] / (eye[2] - p[2])
            for q in (p - r, p + r):
                g = eye + s * (q - eye)
                px = np.array([(g[0] - w["ll"][0]) / wide * nx, (1 - (g[1] - w["ll"][1]) / high) * ny])
                lo, hi = np.minimum(lo, np.floor(px) - 1), np.maximum(hi, np.ceil(px) + 1)
        lo, hi = np.clip(lo, 0, [nx, ny]).astype(int), np.clip(hi, 0, [nx, ny]).astype(int)
        if lo[0] >= hi[0] or lo[1] >= hi[1]:
            return None
        return (np.arange(lo[1], hi[1])[:, None] * nx + np.arange(lo[0], hi[0])[None, :]).ravel()

    # the ledge: under its top, right of its face, behind the glass
    planes = [(np.array([0.0, 1.0, LEDGE_RISE]), LEDGE_Y), (np.array([-1.0, 0.0, EDGE_RUN]), -EDGE_X), (np.array([0.0, 0.0, 1.0]), 0.0)]
    tin, tout, nin = np.full(n, -1e9), np.full(n, 1e9), np.zeros((n, 3))
    for nrm, c in planes:
        nd, no = d @ nrm, o @ nrm
        with np.errstate(divide="ignore", invalid="ignore"):
            tp = (c - no) / nd
        better = (nd < 0) & (tp > tin)
        tin[better], nin[better] = tp[better], nrm / np.linalg.norm(nrm)
        leave = nd > 0
        tout[leave] = np.minimum(tout[leave], tp[leave])
        tin[(nd == 0) & (no > c)] = 1e9
    ok = (tin < tout) & (tin > 1e-4)
    t[ok], kind[ok], normal[ok] = tin[ok], KINDS.index(FLOOR), nin[ok]
    # the forest's bed
    with np.errstate(divide="ignore"):
        tb = np.where(d[:, 1] < 0, (DEEP - o[:, 1]) / np.minimum(d[:, 1], -1e-9), 1e9)
    ok = tb < t
    t[ok], kind[ok], normal[ok] = tb[ok], KINDS.index(FLOOR), (0.0, 1.0, 0.0)
    # boulders and holdfasts
    for x, y, z, r in balls:
        c = np.array([x, y, z])
        i = rays([c], r)
        if i is None:
            continue
        oc, dd = o[i] - c, d[i]
        bq = np.einsum("ij,ij->i", oc, dd)
        disc = bq * bq - (np.einsum("ij,ij->i", oc, oc) - r * r)
        ts = -bq - np.sqrt(np.maximum(disc, 0))
        ok = (disc > 0) & (ts > 1e-4) & (ts < t[i])
        j = i[ok]
        t[j], kind[j], normal[j] = ts[ok], KINDS.index(FLOOR), (oc[ok] + ts[ok, None] * dd[ok]) / r
    # the plants: capsules
    for pa, pb, r in zip(a, b, rad):
        i = rays([pa, pb], r)
        if i is None:
            continue
        oo, dd = o[i], d[i]
        ba, oa = pb - pa, oo - pa
        baba, bard, baoa = ba @ ba, dd @ ba, oa @ ba
        rdoa, oaoa = np.einsum("ij,ij->i", dd, oa), np.einsum("ij,ij->i", oa, oa)
        qa, qb, qc = baba - bard * bard, baba * rdoa - baoa * bard, baba * oaoa - baoa * baoa - r * r * baba
        h = qb * qb - qa * qc
        ts = (-qb - np.sqrt(np.maximum(h, 0))) / np.maximum(qa, 1e-12)
        y = baoa + ts * bard
        body = (h >= 0) & (y > 0) & (y < baba)
        for end, low in ((pa, True), (pb, False)):                                  # the rounded ends
            oc = oo - end
            bq = np.einsum("ij,ij->i", dd, oc)
            hh = bq * bq - (np.einsum("ij,ij->i", oc, oc) - r * r)
            use = (hh > 0) & (h >= 0) & ~body & ((y <= 0) if low else (y >= baba))
            ts = np.where(use, -bq - np.sqrt(np.maximum(hh, 0)), ts)
            body = body | use
        p = oo + ts[:, None] * dd
        f = np.clip(((p - pa) @ ba) / baba, 0, 1)
        depth = -p[:, 2]
        k = np.where(depth < 2.5, KINDS.index(NEAR), np.where(depth < 6.0, KINDS.index(MID), KINDS.index(FAR)))
        ok = body & (ts > 1e-4) & (ts < t[i]) & (depth > 0)
        j = i[ok]
        t[j], kind[j], normal[j] = ts[ok], k[ok], ((p - (pa + f[:, None] * ba)) / r)[ok]
    # the sea surface, where nothing stands before it
    tsf = np.where(d[:, 1] > 1e-6, (SURFACE - o[:, 1]) / np.maximum(d[:, 1], 1e-6), 1e9)
    up = tsf < t
    t[up], kind[up] = tsf[up], KINDS.index(TOP)
    normal[up] = (0.0, -1.0, 0.0)
    return t, kind, normal


def window(w: dict, size: tuple[int, int]) -> tuple[np.ndarray, dict[str, float]]:
    """(the grey picture through one window, the share of the picture of each kind of thing)."""
    nx, ny = size
    u, v = (g.ravel()[:, None] for g in np.meshgrid((np.arange(nx) + .5) / nx, 1 - (np.arange(ny) + .5) / ny))
    o = w["ll"] + u * (w["lr"] - w["ll"]) + v * (w["ul"] - w["ll"])
    d = o - w["eye"]
    back = np.linalg.norm(d, axis=1)                                 # eye to glass along each ray
    d /= back[:, None]
    t, kind, normal = cast(o, d, w, size)
    c = -np.log(0.02) / SIGHT
    keep = np.exp(-c * np.minimum(t, 200.0))
    # what counts: a solid whose contrast is gone is open water; the surface counts while it is near enough to be a shape of light
    solid = ~np.isin(kind, (KINDS.index(WATER), KINDS.index(TOP)))
    kind[solid & (keep < SEEN)] = KINDS.index(WATER)
    kind[(kind == KINDS.index(TOP)) & (t + back > SURFACE_SEEN)] = KINDS.index(WATER)
    # the window's edge: rounded corners of 5 cm and a line of 8 mm (research_notes/Aquarium views/gaps-and-answers.md, section 1)
    wide, high = np.linalg.norm(w["lr"] - w["ll"]), np.linalg.norm(w["ul"] - w["ll"])
    ex, ey = np.minimum(u[:, 0], 1 - u[:, 0]) * wide, np.minimum(v[:, 0], 1 - v[:, 0]) * high
    corner = (ex < 0.05) & (ey < 0.05)
    inside = np.where(corner, 0.05 - np.hypot(0.05 - ex, 0.05 - ey), np.minimum(ex, ey))
    rim = inside < 0.008
    kind[rim] = KINDS.index(EDGE)
    # the picture: grey solids lit from above and behind, the water's own light brighter upwards, the surface brightest
    sun = np.array([0.25, 0.85, -0.46]); sun /= np.linalg.norm(sun)
    lit = 0.30 + 0.45 * np.clip(normal @ sun, 0, 1) + 0.25 * np.clip(normal[:, 1], 0, 1)
    own = np.where(solid, 0.42 * lit, 0.0)
    veil = 0.50 + 0.42 * np.clip(d[:, 1] / 0.25 + 0.35, 0, 1)
    glow = np.where((t < 1e8) & ~solid, 1.0 * np.exp(-0.5 * c * np.minimum(t, 200.0)), 0.0)        # the surface, seen through the water
    img = own * keep + veil * (1 - keep) + 0.5 * glow * keep ** 0.3
    img[rim] = np.where(inside[rim] < 0, 0.0, 0.92)
    share = {k: float((kind == i).mean()) for i, k in enumerate(KINDS)}
    return np.clip(img, 0, 1).reshape(ny, nx), share


def plan(ws: dict[str, dict], size: tuple[int, int]) -> np.ndarray:
    """The same space from above: what each window can see, the ledge, the plants and the boulders."""
    nx, ny = size
    x0, x1, far = -13.0, 13.0, 13.0
    sc = nx / (x1 - x0)
    im = Image.new("L", (nx, ny), 235)
    dr = ImageDraw.Draw(im)

    def at(x, d):
        return (x - x0) * sc, ny - 14 - d * sc

    dr.polygon([at(EDGE_X, 0), at(EDGE_X - EDGE_RUN * far, far), at(x1, far), at(x1, 0)], fill=205)            # the ledge
    for w in ws.values():
        e = w["eye"]
        edge = [(e[0] + (w[k][0] - e[0]) * (e[2] + far) / e[2], far) for k in ("ll", "lr")]
        dr.polygon([at(w["ll"][0], 0), at(*edge[0]), at(*edge[1]), at(w["lr"][0], 0)], outline=90)
        dr.line([at(w["ll"][0], 0), at(w["lr"][0], 0)], fill=0, width=4)
    dr.line([at(x0, 0), at(x1, 0)], fill=120, width=1)
    for x, d, r, _ in BOULDERS:
        dr.ellipse([*at(x - r, d + r), *at(x + r, d - r)], fill=150)
    for x, d, r, _ in TALL + YOUNG + [FROND]:
        dr.ellipse([*at(x - r, d + r), *at(x + r, d - r)], fill=40)
    for m in range(0, 13, 3):
        dr.text((4, at(0, m)[1] - 6), f"{m} m", fill=90)
    return np.asarray(im, float) / 255


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=640, help="pixels across one window")
    ap.add_argument("--out", default="")
    ap.add_argument("--no-plan", action="store_true")
    a = ap.parse_args()
    ws = panes()
    size = a.width, a.width * 9 // 16
    shots = []
    for s, w in ws.items():
        img, share = window(w, size)
        shots.append(img)
        e = w["eye"]
        print(f"{s}: glass x {w['ll'][0]:+.2f} to {w['lr'][0]:+.2f}, {w['lr'][0] - w['ll'][0]:.2f} m wide; eye {e[2]:.2f} m back, {-(e[1] - (w['lr'][1] + w['ul'][1]) / 2):.3f} m below the middle, at x {e[0]:+.2f}")
        print("   " + ", ".join(f"{k} {share[k]:.1%}" for k in KINDS), flush=True)
        kelp = share[NEAR] + share[MID] + share[FAR]
        print(f"   set (kelp and rock) {kelp + share[FLOOR]:.1%}; kelp {kelp:.1%}")
    gap = 14
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(13, a.width // 34))
    head = font.size + 12
    wall = float(ws[SCREENS[1]]["ll"][0] - ws[SCREENS[0]]["lr"][0])
    rows = [np.concatenate([shots[0], np.full((size[1], gap), 0.1), shots[1]], 1)]
    if not a.no_plan:
        rows.append(np.full((gap, rows[0].shape[1]), 0.1))
        rows.append(plan(ws, (rows[0].shape[1], round(rows[0].shape[1] * 0.55))))
    body = np.concatenate(rows, 0)
    sheet = Image.new("L", (body.shape[1], body.shape[0] + head), 26)
    sheet.paste(Image.fromarray((255 * body).astype(np.uint8)), (0, head))
    dr = ImageDraw.Draw(sheet)
    dr.text((6, 5), "Left TV (south)", fill=235, font=font)
    dr.text((size[0] + gap + 6, 5), f"Right TV (north)   ({wall:.2f} m of wall between the two)", fill=235, font=font)
    if not a.no_plan:
        dr.text((6, head + size[1] + gap + 4), "From above: the glass along the bottom, what each TV sees, the ledge (grey), plants (dark), boulders", fill=60, font=font)
    out = Path(a.out) if a.out else renders() / "kelp_sketch.jpg"
    sheet.save(out, quality=90)
    print(out)


if __name__ == "__main__":
    main()
