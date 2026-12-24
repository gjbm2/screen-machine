"""The deep sea through both real windows, grey, in a minute or two and without Unreal: for composing the view (aquarium/handover/deep-sea.md).

    PYTHONPATH=. chrt -i 0 taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
        ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.deep_sea_sketch [--width 400] [--out x.jpg] [--bare] [--slope] [--no-marks]

One space, two windows in one hull. Rays from the room's eye through each TV: the thick pane's rim, the sphere's own gear as plain solids, and
the water as lamplight scattered once on its way to the eye (the sums of research_notes/Aquarium views/prototypes/deep-sea/lamp2.py, with the
lamps placed for two windows). Prints for each window the shares of rim, set, floor, surface and open water, and how bright the water is.

Metres at life size. The glass is the plane z = 0, the water z < 0; x to the viewer's right, 0 midway between the TVs; y up, 0 the TVs' middle.
The windows are aquarium/service/panes.py's, with this view's eye (EYE_BACK, EYE_DROP below). Everything else is this file's constants, for now.

--bare   no gear outside (the owner's other choice)
--slope  a sea bed climbing away (the owner's other choice; the note recommends open water on all sides)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


SCREENS = (("south-screen", "left TV"), ("north-screen", "right TV"))

# --- the eye: this view's own numbers, written here ONCE until aquarium/scene/deep-sea.json holds them. Everything is drawn through
# aquarium/service/panes.py with these two (panes() below; deep_sea_motion.room_panes() reads them from here). They are the room's own
# record's as it stood on 24 Dec (a person 2.5 m from the glass, eyes 6.5 cm below the TVs' middle), as the big tank's.
EYE_BACK = 2.50
EYE_DROP = 0.065

# --- the pane -----------------------------------------------------------------------------------------------------------------------------------
GLASS_M = 0.22                  # thickness of the acrylic. Under (Norway) has 0.25 to 0.28 m panes of about this size
GLASS_N = 1.49                  # so its far face looks GLASS_M / GLASS_N behind the near one
CORNER_M = 0.18                 # corner radius of the opening (deep-sea.md section 8)
LIP = 0.16                      # the outer share of the rim's depth that catches light: the thin bright line

# --- the water (deep-sea.md section 2) ----------------------------------------------------------------------------------------------------------
ABSORB = np.array([0.22, 0.050, 0.012])     # per metre: red, green, blue
SCATTER = 0.10                              # per metre
HAZE = 3.0                                  # how much more the water gives back than clear ocean
FAR = 30.0
GAIN = 1.25                                 # exposure: a white card 3 m out sits at 0.30 x this

# --- the lamps: (name, place, aimed at, degrees from the axis to half brightness, power) -------------------------------------------------------
# One key above the outer corner of each window, out of sight, wide and crossing the sight line about 2 m out (at 18 degrees and 3.5 m, as the
# note had it for one window, nothing in the first metre behind the glass was lit); one wide fill low between them; one mast lamp far out between
# and above them, shining back and down. Neither window can see the mast: their sight lines part, and nothing between x -1.2 and 1.2 is ever in view.
LAMPS = (
    ("key left", (-3.75, 1.10, -0.30), (-2.65, -0.10, -1.8), 30, 2.0),
    ("key right", (3.95, 1.00, -0.30), (2.75, -0.05, -2.4), 28, 1.8),
    ("fill", (0.0, -1.05, -0.30), (0.0, -0.20, -5.0), 38, 0.9),
    ("mast", (0.0, 4.2, -9.0), (0.0, -1.2, -3.6), 34, 26.0),
)

# --- the sphere's own gear, plain solids: ("tube", from, to, radius) | ("box", centre, half sizes) | ("ball", centre, radius) --------------------
GEAR = (
    # left window: a guard rail low across the outer two thirds, turning back to the hull, with one instrument pod on it
    ("tube", (-4.40, -0.46, -0.55), (-2.15, -0.46, -0.55), 0.030),
    ("tube", (-2.15, -0.46, -0.55), (-2.15, -0.46, -0.16), 0.030),
    ("tube", (-3.05, -0.46, -0.55), (-3.05, -0.80, -0.16), 0.022),
    ("tube", (-2.72, -0.37, -0.50), (-2.72, -0.37, -0.74), 0.055),
    # right window: the corner of the sample tray, a post with a float, and the mast's cable going up and inwards
    ("box", (3.05, -0.66, -0.62), (0.55, 0.09, 0.40)),
    ("tube", (2.62, -0.57, -0.86), (2.62, -0.26, -0.86), 0.018),
    ("ball", (2.62, -0.19, -0.86), 0.085),
    ("tube", (2.62, -0.19, -0.86), (2.25, 0.02, -1.6), 0.012),
    ("tube", (2.25, 0.02, -1.6), (1.80, 0.42, -2.6), 0.012),
    ("tube", (1.80, 0.42, -2.6), (1.30, 1.05, -3.9), 0.012),
)

# --- stand-ins for scale only, not part of the set: (label, centre, half lengths along x, y, z) -------------------------------------------------
MARKS = (
    ("football-fish 45 cm at 0.7 m", (-2.55, 0.05, -0.70), (0.225, 0.16, 0.13)),
    ("black seadevil 9 cm at 0.7 m", (-1.95, -0.12, -0.70), (0.045, 0.034, 0.028)),
    ("45 cm at 3.5 m", (3.4, 0.25, -3.5), (0.225, 0.16, 0.13)),
    ("45 cm at 5 m, in front of the far glow", (-2.1, 0.75, -5.0), (0.225, 0.16, 0.13)),
)

MARKS_NOTE = ("The dark ovals are stand-ins for scale, not part of the set: a 45 cm football-fish 0.7 m behind the glass, the film's 9 cm fish beside it,"
              " and the same 45 cm fish at 5 m (left TV, top right) and at 3.5 m (right TV, middle).")

SLOPE = ((0.0, -3.2, -3.0), 0.45, -0.9)  # --slope: a point on the sea bed, how much it climbs for each metre away, and the height of the ridge where it ends


def room_eye() -> tuple[float, float]:
    """This view's eye: metres back from the glass, and below the TVs' middle. Written once, as EYE_BACK and EYE_DROP above."""
    return EYE_BACK, EYE_DROP


def panes() -> dict[str, dict]:
    """Each screen's glass corners and eye at life size: aquarium/service/panes.py's windows and nothing else."""
    from aquarium.service import panes as PN
    return PN.panes(scale=1.0, eye_back=EYE_BACK, eye_drop=EYE_DROP)


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def phase(c, g=0.92, back=0.03):
    """How much of the scattered light goes off at the angle whose cosine is c: nearly all of it forwards."""
    return (1 - back) * (1 - g * g) / (4 * np.pi * (1 + g * g - 2 * g * c) ** 1.5) + back / (4 * np.pi)


def lamplight(p, toward_eye=None):
    """(light arriving at each point, light sent on towards the eye per metre of water there), three colours."""
    arrive, sent = np.zeros(p.shape), np.zeros(p.shape)
    for _, at, aim, half, power in LAMPS:
        at = np.asarray(at, float)
        d = p - at
        r = np.linalg.norm(d, axis=-1)
        u = d / r[..., None]
        off = np.degrees(np.arccos(np.clip(u @ _unit(np.asarray(aim, float) - at), -1, 1)))
        e = power * (np.exp(-0.693 * (off / half) ** 2) / np.maximum(r * r, 0.02))[..., None] * np.exp(-(ABSORB + SCATTER) * r[..., None])
        arrive += e
        if toward_eye is not None:
            sent += e * phase((u * toward_eye).sum(-1))[..., None] * SCATTER
    return arrive, sent


def inside(x, y, half_w, half_h):
    """Metres inside the rounded opening (negative: outside)."""
    qx, qy = np.abs(x) - (half_w - CORNER_M), np.abs(y) - (half_h - CORNER_M)
    return CORNER_M - (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0))


def hit_tube(o, d, a, b, r):
    """Metres along each ray to a round-ended tube, and the surface's direction there (Quilez)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ba, oa = b - a, o - a
    baba, bard, baoa = ba @ ba, d @ ba, oa @ ba
    rdoa, oaoa = (d * oa).sum(-1), (oa * oa).sum(-1)
    A, B, C = baba - bard * bard, baba * rdoa - baoa * bard, baba * oaoa - baoa * baoa - r * r * baba
    h = B * B - A * C
    t = np.full(len(d), np.inf)
    ok = h >= 0
    tt = (-B - np.sqrt(np.where(ok, h, 0))) / np.where(np.abs(A) < 1e-12, 1e-12, A)
    y = baoa + tt * bard
    body = ok & (y > 0) & (y < baba) & (tt > 0)
    t[body] = tt[body]
    for end, oc in ((a, oa), (b, o - b)):                    # the round ends
        bq, cq = (d * oc).sum(-1), (oc * oc).sum(-1) - r * r
        hq = bq * bq - cq
        te = -bq - np.sqrt(np.where(hq > 0, hq, 0))
        cap = ok & ~body & (hq > 0) & (te > 0) & (te < t)
        t[cap] = te[cap]
    p = o + np.where(np.isfinite(t), t, 0)[:, None] * d
    along = np.clip(((p - a) @ ba) / baba, 0, 1)
    n = p - (a + along[:, None] * ba)
    return t, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def hit_box(o, d, c, half):
    c, half = np.asarray(c, float), np.asarray(half, float)
    inv = 1 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    t1, t2 = (c - half - o) * inv, (c + half - o) * inv
    near, far = np.minimum(t1, t2), np.maximum(t1, t2)
    tn, tf = near.max(1), far.min(1)
    t = np.where((tn < tf) & (tn > 0), tn, np.inf)
    side = near.argmax(1)
    n = np.zeros_like(d)
    n[np.arange(len(d)), side] = -np.sign(d[np.arange(len(d)), side])
    return t, n


def hit_ball(o, d, c, radii):
    """A ball, or a stand-in animal with three half lengths."""
    k = 1 / (np.asarray(radii, float) * np.ones(3))
    oc, dd = (o - np.asarray(c, float)) * k, d * k
    A, B, C = (dd * dd).sum(-1), (dd * oc).sum(-1), (oc * oc).sum(-1) - 1
    h = B * B - A * C
    t = (-B - np.sqrt(np.where(h > 0, h, 0))) / A
    t = np.where((h > 0) & (t > 0), t, np.inf)
    n = (oc + np.where(np.isfinite(t), t, 0)[:, None] * dd) * k
    return t, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def nearest(o, d, things):
    t, n = np.full(len(d), np.inf), np.zeros_like(d)
    for kind, *args in things:
        tt, nn = {"tube": hit_tube, "box": hit_box, "ball": hit_ball}[kind](o, d, *args)
        closer = tt < t
        t[closer], n[closer] = tt[closer], nn[closer]
    return t, n


def tone(v, k):
    v = 1 - np.exp(-np.clip(v * k, 0, None) * 1.15)
    return np.where(v <= .0031308, 12.92 * v, 1.055 * np.clip(v, 1e-9, None) ** (1 / 2.4) - .055)


def window(w: dict, size: tuple[int, int], gear, marks, slope, specks: int, seed: int) -> dict:
    """One window: the picture before exposure, each pixel's kind, and the water's own light alone."""
    W, H = size
    u, v = (g.ravel()[:, None] for g in np.meshgrid((np.arange(W) + .5) / W, 1 - (np.arange(H) + .5) / H))
    right, up = w["lr"] - w["ll"], w["ul"] - w["ll"]
    half_w, half_h = np.linalg.norm(right) / 2, np.linalg.norm(up) / 2
    o = w["ll"] + u * right + v * up
    d = o - w["eye"]
    d /= np.linalg.norm(d, axis=1)[:, None]
    mid = w["ll"] + (right + up) / 2
    # the rim: the pane's own depth, as it looks through acrylic
    deep = GLASS_M / GLASS_N
    t0 = deep / -d[:, 2]
    out = o + t0[:, None] * d
    at_room = inside(o[:, 0] - mid[0], o[:, 1] - mid[1], half_w, half_h)
    at_sea = inside(out[:, 0] - mid[0], out[:, 1] - mid[1], half_w, half_h)
    corner = at_room < 0
    wall = ~corner & (at_sea < 0)
    how_deep = np.where(wall, at_room / np.maximum(at_room - at_sea, 1e-9), 0)          # 0 at the room's face, 1 at the sea's
    # solids outside
    t_set, n_set = nearest(out, d, gear) if gear else (np.full(len(d), np.inf), np.zeros_like(d))
    if slope:
        (p0, climb, ridge), n = slope, _unit((0, 1, slope[1]))
        ts = ((np.asarray(p0) - out) @ n) / np.minimum(d @ n, -1e-9)
        ts = np.where((d @ n < 0) & (ts > 0) & (out[:, 1] + ts * d[:, 1] < ridge), ts, np.inf)        # past the ridge there is open water again
    else:
        ts, n = np.full(len(d), np.inf), np.array([0, 1, 0.])
    t_mark, n_mark = nearest(out, d, [("ball", c, r) for _, c, r in marks]) if marks else (np.full(len(d), np.inf), np.zeros_like(d))
    t_end = np.minimum(np.minimum(t_set, ts), FAR)                 # the stand-ins are left out here: the water is measured without them
    # the water between the glass and whatever is first: its own light, scattered once
    steps = 30
    e = np.linspace(0, 1, steps + 1) ** 2
    veil = np.zeros((len(d), 3))
    for i in range(steps):
        ta, tb = t_end * e[i], t_end * e[i + 1]
        tm = (ta + tb) / 2
        _, sent = lamplight(out + tm[:, None] * d, -d)
        veil += HAZE * sent * np.exp(-(ABSORB + SCATTER) * tm[:, None]) * (tb - ta)[:, None]
    img = veil.copy()
    behind = np.isfinite(t_mark) & (t_mark < t_end)                  # a stand-in: only the water in front of it
    if behind.any():
        o2, d2, part = out[behind], d[behind], np.zeros((behind.sum(), 3))
        for i in range(steps):
            ta, tb = t_mark[behind] * e[i], t_mark[behind] * e[i + 1]
            tm = (ta + tb) / 2
            part += HAZE * lamplight(o2 + tm[:, None] * d2, -d2)[1] * np.exp(-(ABSORB + SCATTER) * tm[:, None]) * (tb - ta)[:, None]
        img[behind] = part
    which = np.full(len(d), -1)
    for m, (_, c, r) in enumerate(marks):
        tt = hit_ball(out, d, c, r)[0]
        which[np.isfinite(tt) & (tt <= t_mark + 1e-9) & behind] = m
    kind = np.full(len(d), "water", dtype="<U8")
    for name, tt, nn, grey in (("set", t_set, n_set, .42), ("floor", ts, np.broadcast_to(n, d.shape), .30), ("mark", t_mark, n_mark, .10)):
        first = np.isfinite(tt) & (tt <= np.minimum(t_end, t_mark) + 1e-9)
        p = out[first] + tt[first, None] * d[first]
        arrive = np.zeros((first.sum(), 3))
        for _, at, aim, half, power in LAMPS:                        # plain matt grey, lit by each lamp from its own side
            lp = np.asarray(at, float)
            to = lp - p
            r = np.linalg.norm(to, axis=1)
            off = np.degrees(np.arccos(np.clip((-to / r[:, None]) @ _unit(np.asarray(aim, float) - lp), -1, 1)))
            arrive += (power * np.exp(-0.693 * (off / half) ** 2) / np.maximum(r * r, .02) * np.clip((nn[first] * to).sum(1) / r, 0, 1))[:, None] \
                * np.exp(-(ABSORB + SCATTER) * r[:, None])
        img[first] += grey * arrive / np.pi * np.exp(-(ABSORB + SCATTER) * tt[first, None])
        kind[first] = name
    # specks: lit grains in the water, in front of whatever is first
    rng = np.random.default_rng(seed)
    if specks:
        ps = np.stack([rng.uniform(mid[0] - 9, mid[0] + 9, specks * 30), rng.uniform(-4, 4, specks * 30), rng.uniform(-11, -deep - .05, specks * 30)], 1)
        s = (w["eye"][2]) / (w["eye"][2] - ps[:, 2])                  # where each grain falls on the pane
        px, py = w["eye"][0] + (ps[:, 0] - w["eye"][0]) * s, w["eye"][1] + (ps[:, 1] - w["eye"][1]) * s
        i, j = ((px - w["ll"][0]) / (2 * half_w) * W).astype(int), ((w["ul"][1] - py) / (2 * half_h) * H).astype(int)
        ok = (i >= 0) & (i < W) & (j >= 0) & (j < H)
        ps, i, j = ps[ok][:specks], i[ok][:specks], j[ok][:specks]
        dist = np.linalg.norm(ps - w["eye"], axis=1)
        gone = (dist - w["eye"][2] * dist / (w["eye"][2] - ps[:, 2])) > np.minimum(t_end, t_mark)[j * W + i] + deep
        arrive, _ = lamplight(ps)
        size_m = 0.0007 * np.exp(rng.normal(0, .6, len(ps)))
        cover = np.minimum(np.pi * (size_m / (2 * half_w / W * (w["eye"][2] - ps[:, 2]) / w["eye"][2])) ** 2, 1)
        grain = .5 * arrive / np.pi * np.exp(-(ABSORB + SCATTER) * np.abs(ps[:, 2:3])) * cover[:, None]
        np.add.at(img, (j * W + i)[~gone], grain[~gone])
    kind[wall | corner] = "rim"
    z_set = out[:, 2] + np.where(np.isfinite(t_set), t_set, 0) * d[:, 2]       # how far out the gear is at each pixel (for whatever is drawn behind it)
    return {"img": img, "veil": veil, "kind": kind, "wall": wall, "corner": corner, "how_deep": how_deep, "mid": mid, "size": size, "which": which,
            "z_set": np.where(np.isfinite(t_set), z_set, -np.inf)}


def dress(r: dict, k: float) -> np.ndarray:
    """One window's picture as screen codes (n x 3, 0..255), with the pane's rim painted: nearly black glass edge, a thin line of caught light at
    its outer lip, lit by the water just inside it."""
    size = r["size"]
    code = 255 * tone(r["img"], k)
    lum = code.reshape(size[1], size[0], 3)
    glow = np.array(Image.fromarray(np.clip(lum, 0, 255).astype(np.uint8)).resize((8, 5), Image.BOX).resize(size, Image.BICUBIC), float).reshape(-1, 3)
    lip = r["wall"] & (r["how_deep"] > 1 - LIP)
    code[r["corner"]] = 4
    code[r["wall"]] = (5 + 9 * r["how_deep"][r["wall"]])[:, None]
    code[lip] = 22 + 1.6 * glow[lip]
    return code


def card(w: dict) -> float:
    """A white card facing the eye, 3 m out from the middle of this window: the green it sends back, for the exposure."""
    mid = (w["lr"] + w["ul"]) / 2
    d = _unit(mid - w["eye"])
    p = (mid + 3.0 * d)[None]
    return float((lamplight(p)[0][0] / np.pi * np.exp(-(ABSORB + SCATTER) * 3.0))[1])


def font(px):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
        if Path(f).exists():
            return ImageFont.truetype(f, px)
    return ImageFont.load_default()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=400)
    ap.add_argument("--out", default="")
    ap.add_argument("--bare", action="store_true")
    ap.add_argument("--slope", action="store_true")
    ap.add_argument("--no-marks", action="store_true")
    ap.add_argument("--specks", type=int, default=900)
    a = ap.parse_args()
    all_panes = panes()
    size = a.width, a.width * 9 // 16
    back, drop = room_eye()
    print(f"eye {back:.2f} m from the glass, {drop * 100:.1f} cm below the TVs' middle; pane {GLASS_M * 100:.0f} cm thick, looks {GLASS_M / GLASS_N * 100:.0f} cm deep", flush=True)
    k = 0.30 * GAIN / np.mean([card(all_panes[s]) for s, _ in SCREENS])
    shots = []
    for n, (screen, label) in enumerate(SCREENS):
        w = all_panes[screen]
        r = window(w, size, () if a.bare else GEAR, () if a.no_marks else MARKS, SLOPE if a.slope else None, a.specks, 5 + n)
        code = dress(r, k)
        water_code = 255 * tone(r["veil"], k)
        kind, green = r["kind"], water_code[:, 1]

        def mid_of(mask, q=50):
            return float(np.percentile(green[mask], q)) if mask.any() else float("nan")
        sea = kind == "water"
        third = (np.arange(len(kind)) % size[0]) * 3 // size[0]
        share = {name: float((kind == name).mean()) for name in ("rim", "set", "floor", "water")}
        print(f"{label} ({screen}): glass x {w['ll'][0]:+.2f} to {w['lr'][0]:+.2f}, eye x {w['eye'][0]:+.2f}\n"
              f"  rim {share['rim']:.1%}  set {share['set']:.1%}  floor {share['floor']:.1%}  water surface 0.0%  open water {share['water']:.1%}"
              + ("" if a.no_marks else f"  (stand-ins {float((kind == 'mark').mean()):.1%}, taken out of open water)") + "\n"
              f"  the water's green code: median {mid_of(sea):.0f}, darkest tenth {mid_of(sea, 10):.0f}, brightest tenth {mid_of(sea, 90):.0f};"
              f" of the open water {float((green[sea] >= 30).mean()) if sea.any() else 0:.0%} is at code 30 or more, {float((green[sea] < 8).mean()) if sea.any() else 0:.0%} under 8\n"
              f"  left third {mid_of(sea & (third == 0)):.0f}, middle {mid_of(sea & (third == 1)):.0f}, right third {mid_of(sea & (third == 2)):.0f};"
              f" median water colour {tuple(int(x) for x in np.median(water_code[sea], 0)) if sea.any() else ()}", flush=True)
        for m, (name, _, _) in enumerate(() if a.no_marks else MARKS):
            on = r["which"] == m
            if on.any():
                body, water = np.median((255 * tone(r["img"], k))[on, 1]), np.median(green[on])
                print(f"  stand-in, {name}: {on.reshape(size[1], size[0]).any(0).mean():.0%} of the picture's width; its green code {body:.0f} against water at {water:.0f}"
                      f" ({'darker' if body < water - 2 else 'brighter' if body > water + 2 else 'lost'})", flush=True)
        shots.append((label, screen, np.clip(code, 0, 255).reshape(size[1], size[0], 3).astype(np.uint8)))
    note = "" if a.no_marks else MARKS_NOTE
    gap, foot, f = 16, 54 if note else 30, font(15)
    sheet = Image.new("RGB", (2 * size[0] + 3 * gap, size[1] + 2 * gap + foot), (24, 24, 26))
    draw = ImageDraw.Draw(sheet)
    for n, (label, screen, im) in enumerate(shots):
        x = gap + n * (size[0] + gap)
        sheet.paste(Image.fromarray(im), (x, gap))
        draw.text((x + 2, gap + size[1] + 6), f"{label} ({screen})", fill=(225, 225, 225), font=f)
    draw.text((gap + 2, gap + size[1] + 28), note, fill=(160, 160, 165), font=f)
    if a.out:
        out = Path(a.out)
    else:
        from aquarium.tools.common import renders
        out = renders() / "deep_sea_sketch.jpg"
    sheet.save(out, quality=92)
    print(out)


if __name__ == "__main__":
    main()
