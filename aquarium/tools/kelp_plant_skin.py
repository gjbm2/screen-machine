"""Giant kelp's skin as maps: for each kind of blade its outline (with the teeth of its margin, tears and holes), its colour, how thick it
is to light, and the relief of its wrinkled face. Laid flat: across the blade is the map's width, from the float to the tip its height.

Drawn from photographs (their sources: <workspace>/assets/kelp/references/photos-sources.txt, by number on the first sheet):
- 7 and 8, a blade on sand: long welts that run the blade's length and join and part, 5 to 8 mm from one to the next; a margin of
  fine spines, about a centimetre apart, each leaning toward the tip; a narrow wedge of a base; a pointed tip.
- 5, 6 and 10, blades in aquarium tanks, and the film's own frames (33:21 to 33:42): broad straps three to four times as long as wide,
  blunt or torn at the end, edges in big folds; lit through they are yellow where one sheet is, orange brown where two overlap; the
  wrinkles show as a darker net in the light that comes through. Old blades carry pale crusts, holes and ragged ends (9).
- 1, 2 and 3: the base of every blade is a narrow neck out of its float; the youngest blades by the tip are narrow, pale and toothed.

    from aquarium.tools import kelp_plant_skin as S
    m = S.maps()            # {"alpha" k h w, "albedo" k h w 3 (linear), "thick" k h w, "height" k h w (in blade widths), "left"/"right" k n}
    S.through(thick)        # the share of light that passes a sheet of that thickness, red green blue

Kinds: 0 a broad strap with a round end; 1 a young pointed blade; 2 an old blade, torn and crusted; 3 a broad blade a little sickle
shaped with a bite out of it; 4 the growing tip, a sickle slit into the blades it is becoming.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter

PX_U, PX_V = 512, 2048                         # a map: across, along
MAP_WIDE = 1.2                                 # the map spans this many blade widths across (room for teeth and a wavy margin)
LONG = (3.8, 5.4, 3.8, 3.3, 5.0)               # each kind's length over its width, as photographed
KINDS = 5
NAMES = ("strap", "young", "old", "broad", "tip")
ABSORB = np.array([0.45, 0.95, 3.2])           # of one blade's thickness, red green blue: one sheet passes gold, two orange brown
BROWN = np.array([0.165, 0.105, 0.030])         # a blade's own colour in light that falls on it (linear)
YOUNG = np.array([0.26, 0.17, 0.035])
CRUST = np.array([0.55, 0.56, 0.50])
WRINKLE = 0.011                                # blade widths: the welts' height, crest to trough (about 1.3 mm on a 12 cm blade)


def through(thick):
    """What passes a sheet: red, green, blue."""
    return np.exp(-np.asarray(thick, float)[..., None] * ABSORB)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _soft(rng, n, size):
    """Smooth random numbers along a line, spread 1, changing over about `size` samples."""
    g = gaussian_filter(rng.normal(size=n + 8 * int(size)), size, mode="wrap")[4 * int(size):4 * int(size) + n]
    return g / max(g.std(), 1e-9)


def margins(kind, n=PX_V, seed=0):
    """The blade's two margins: half widths left and right of its middle line, in blade widths, from the float (0) to the tip (1)."""
    rng = np.random.default_rng(100 + kind + 17 * seed)
    s = np.linspace(0, 1, n)
    if kind == 0:                                                   # strap: a wedge of a base, even sides, a round end
        hw = 0.5 * np.clip(s / 0.20, 0, 1) ** 0.8 * (1 - 0.24 * step(0.45, 0.95, s)) * np.sqrt(np.clip(1 - np.clip((s - 0.88) / 0.12, 0, 1) ** 2.2, 0, 1))
        wob = 0.045
    elif kind == 1:                                                 # young: widest a third of the way, a long point
        hw = 0.5 * np.sin(np.pi * np.clip(s, 0, 1) ** 0.60) ** 0.9 * (1 - 0.15 * s)
        wob = 0.03
    elif kind == 2:                                                 # old: a strap whose end is gone (the tears are cut out of the map)
        hw = 0.5 * np.clip(s / 0.17, 0, 1) ** 0.8 * (1 - 0.25 * step(0.5, 1.0, s))
        wob = 0.07
    elif kind == 3:                                                 # broad: widest past the middle, blunt
        hw = 0.5 * np.clip(s / 0.26, 0, 1) ** 0.85 * (0.86 + 0.14 * np.sin(np.pi * np.clip((s - 0.2) / 0.75, 0, 1)))
        hw *= np.sqrt(np.clip(1 - np.clip((s - 0.84) / 0.16, 0, 1) ** 2.0, 0, 1))
        wob = 0.05
    else:                                                           # the growing tip: broadest near its base, a curved point
        hw = 0.5 * np.clip(s / 0.10, 0, 1) ** 0.7 * (1 - step(0.25, 1.0, s)) ** 0.75
        wob = 0.02
    hw = np.maximum(hw, 0.028 * (1 - step(0.0, 0.08, s)))            # the neck out of the float
    left = hw * (1 + wob * _soft(rng, n, n / 9) + 0.4 * wob * _soft(rng, n, n / 40))
    right = hw * (1 + wob * _soft(rng, n, n / 9) + 0.4 * wob * _soft(rng, n, n / 40))
    if kind == 3:                                                   # a sickle: one side fuller than the other
        left, right = left * 1.08, right * 0.92
    return np.clip(left, 0.0, 0.56), np.clip(right, 0.0, 0.56)


def _alpha(kind, left, right, rng):
    """Where the blade is: its outline with the margin's spines, less its tears, bites and holes. Drawn at twice the size and brought down."""
    from PIL import Image, ImageDraw
    k = 2
    w, h = PX_U * k, PX_V * k
    per_w = w / MAP_WIDE                                            # pixels a blade width, across
    n = len(left)
    y = np.linspace(0, h - 1, n)
    xl, xr = w / 2 - left * per_w, w / 2 + right * per_w
    im = Image.new("L", (w, h), 0)
    dr = ImageDraw.Draw(im)
    dr.polygon([*zip(xl, y), *zip(xr[::-1], y[::-1])], fill=255)
    # the spines: about a centimetre apart on a half-metre blade, 3 to 5 mm long, leaning to the tip
    per_l = h / LONG[kind]                                          # pixels a blade width, along
    long = {1: 0.030, 4: 0.026}.get(kind, 0.024)
    for side, edge in ((-1, xl), (1, xr)):
        s = 0.07
        while s < 0.985:
            s += rng.uniform(0.018, 0.036) * (0.7 if kind in (1, 4) else 1.0)
            i = int(s * (n - 1))
            if i >= n - 2 or (left[i] + right[i]) < 0.08:
                continue
            ln = long * rng.uniform(0.4, 1.25) * per_w
            base = 0.0075 * per_l * rng.uniform(0.8, 1.3)
            y0, x0 = y[i], edge[i]
            dr.polygon([(x0 - side * 3, y0 - base), (x0 - side * 3, y0 + 1.6 * base), (x0 + side * ln, y0 + base + 0.8 * ln * per_l / per_w)], fill=255)
    cut = ImageDraw.Draw(im)

    def tear(s0, side, deep, wide):
        """A wedge torn in from the margin toward the middle, its point leaning to the base (blades split along their length)."""
        i = int(s0 * (n - 1))
        x0 = (xl if side < 0 else xr)[i]
        cut.polygon([(x0 + side * 12, y[i] - wide * h), (x0 + side * 12, y[i] + wide * h), (x0 - side * deep * per_w, y[i] - rng.uniform(1.5, 4) * wide * h)], fill=0)

    def hole(s0, a0, r):
        cx, cy = w / 2 + a0 * per_w, s0 * h
        pts = [(cx + r * per_w * rng.uniform(0.6, 1.2) * np.cos(t), cy + r * per_l * rng.uniform(0.7, 1.6) * np.sin(t)) for t in np.linspace(0, 6.28, 11)[:-1]]
        cut.polygon(pts, fill=0)

    if kind == 2:
        # the end is gone: a ragged line across at 0.84 to 0.93, and splits running back from it
        xs = np.linspace(0, w, 15)
        ys = (0.885 + 0.045 * _soft(rng, 15, 1.2)) * h
        cut.polygon([(0, h), *zip(xs, ys), (w, h)], fill=0)
        for _ in range(3):
            x0 = w / 2 + rng.uniform(-0.32, 0.32) * per_w
            cut.polygon([(x0 - 0.02 * per_w, 0.9 * h), (x0 + 0.02 * per_w, 0.9 * h), (x0 + rng.uniform(-0.03, 0.03) * per_w, rng.uniform(0.62, 0.8) * h)], fill=0)
        for _ in range(4):
            tear(rng.uniform(0.3, 0.8), rng.choice([-1, 1]), rng.uniform(0.12, 0.3), rng.uniform(0.004, 0.012))
        for _ in range(5):
            hole(rng.uniform(0.3, 0.8), rng.uniform(-0.3, 0.3), rng.uniform(0.012, 0.035))
    elif kind == 3:
        i = int(0.58 * (n - 1))                                     # a bite out of one margin
        cx, cy = xr[i] + 0.02 * per_w, y[i]
        cut.ellipse([cx - 0.13 * per_w, cy - 0.10 * per_l, cx + 0.13 * per_w, cy + 0.10 * per_l], fill=0)
        hole(0.33, -0.18, 0.02)
        tear(0.78, -1, 0.14, 0.006)
    elif kind == 0:
        tear(rng.uniform(0.55, 0.8), 1, 0.10, 0.004)
        i = int(0.985 * (n - 1))                                    # a notch in the round end
        cut.polygon([(w / 2 + 0.04 * per_w, h), (w / 2 + 0.11 * per_w, h), (w / 2 + 0.06 * per_w, 0.93 * h)], fill=0)
    elif kind == 4:
        # the tip is splitting into blades: slits from near the base, running out toward the end, on the side the old blades are
        for j, a0 in enumerate(np.linspace(-0.24, 0.10, 3)):
            s0, s1 = 0.05 + 0.02 * j, 0.34 + 0.13 * j + rng.uniform(-0.02, 0.02)
            ss = np.linspace(s0, s1, 24)
            mid = w / 2 + (a0 * np.interp(ss, np.linspace(0, 1, n), (left + right)) / 1.0 + 0.0) * per_w
            wd = 0.007 * per_w * np.sin(np.pi * (ss - s0) / (s1 - s0)) ** 0.5 + 1.0
            cut.polygon([*zip(mid - wd, ss * h), *zip((mid + wd)[::-1], (ss * h)[::-1])], fill=0)
    a = np.asarray(im, np.float32) / 255
    a = gaussian_filter(a, 0.7)
    return a.reshape(PX_V, k, PX_U, k).mean((1, 3))


def _welts(rng, left, right, across=5.5, along=30.0):
    """The wrinkled face: soft welts that run the blade's length and join and part. They follow the margins, so they crowd together at
    the base and at a pointed tip. -1 to 1."""
    g = gaussian_filter(rng.normal(size=(PX_V + 200, PX_U)), (along, across), mode="wrap")
    g -= gaussian_filter(g, (along * 2.5, across * 3.5), mode="wrap")
    g = np.tanh(2.4 * g / g.std())[100:-100]
    fine = gaussian_filter(rng.normal(size=(PX_V, PX_U)), (10, 3.2), mode="wrap")
    g = g + 0.22 * fine / fine.std()
    # from the blade's own co-ordinate (-1 margin .. 1 margin) to the map's
    a = (np.arange(PX_U) + 0.5) / PX_U * MAP_WIDE - MAP_WIDE / 2
    half = np.where(a[None] < 0, np.interp(np.linspace(0, 1, PX_V), np.linspace(0, 1, len(left)), left)[:, None],
                    np.interp(np.linspace(0, 1, PX_V), np.linspace(0, 1, len(right)), right)[:, None])
    q = np.clip(a[None] / np.maximum(half, 0.02), -1.3, 1.3)
    wander = gaussian_filter(rng.normal(size=(PX_V, PX_U)), (34, 22), mode="wrap")
    wander = 11.0 * wander / wander.std()                           # the welts wander from side to side as they run
    col = np.clip((q / 1.3 * 0.5 + 0.5) * (PX_U - 1) + wander, 0, PX_U - 1)      # the noise's width is the blade from margin to margin, and a little over
    j = np.clip(col.astype(int), 0, PX_U - 2)
    f = col - j
    rows = np.arange(PX_V)[:, None]
    return g[rows, j] * (1 - f) + g[rows, j + 1] * f, q


def maps(seed=0):
    """Every kind's maps. A second or two a kind; kept in ~/.cache/sm-aquarium-film until this file changes."""
    from aquarium.tools import scene_film as F
    return F.kept(f"kelp-blade-maps-{seed}", lambda: _maps(seed), __file__)


def _maps(seed):
    out = {k: [] for k in ("alpha", "albedo", "thick", "height", "left", "right")}
    s = np.linspace(0, 1, PX_V)[:, None]
    for kind in range(KINDS):
        rng = np.random.default_rng(7 + kind + 31 * seed)
        left, right = margins(kind, PX_V, seed)
        alpha = _alpha(kind, left, right, rng)
        welt, q = _welts(rng, left, right)
        cloud = gaussian_filter(rng.normal(size=(PX_V, PX_U)), (90, 40), mode="wrap")
        cloud /= cloud.std()
        blot = gaussian_filter(rng.normal(size=(PX_V, PX_U)), (22, 12), mode="wrap")
        blot /= blot.std()
        strength = (0.85, 0.40, 1.0, 0.75, 0.25)[kind]
        # smooth by the float, and a smooth thin band along the margin
        env = step(0.06, 0.24, s) * (1 - 0.75 * step(0.80, 1.0, np.abs(q))) * strength
        cup = gaussian_filter(rng.normal(size=(PX_V, PX_U)), (70, 34), mode="wrap")
        height = WRINKLE * (0.5 * welt * env + 0.5 * strength * cup / cup.std() * step(0.1, 0.3, s))
        gv, gu = np.gradient(welt * env)
        slope = np.hypot(gu * 3.0, gv * 8.0)
        slope = slope / max(np.percentile(slope, 97), 1e-9)
        age = (0.0, -0.25, 0.45, 0.12, -0.35)[kind]
        thick = (1.0 + age + 0.55 * np.exp(-s / 0.07) + 0.32 * np.clip(slope, 0, 1.3) + 0.16 * cloud + 0.08 * blot
                 - 0.22 * step(0.72, 1.0, np.abs(q)) + 0.10 * step(0.5, 1.0, s) * (kind == 2))
        albedo = (YOUNG if kind in (1, 4) else BROWN) * (1 + 0.16 * cloud[..., None] + 0.08 * blot[..., None])
        albedo = albedo * (1 - 0.22 * np.clip(slope, 0, 1))[..., None]
        albedo = albedo * (1 + 0.25 * step(0.7, 1.0, np.abs(q)))[..., None]         # a paler margin
        if kind in (2, 3):
            # old tissue: darker, redder blotches; pale crusts of small animals in patches; a bleached, eroding end
            dark = step(0.6, 1.6, blot + 0.6 * cloud)[..., None] * (0.8 if kind == 2 else 0.4)
            albedo = albedo * (1 - 0.45 * dark) * np.array([1.0, 0.86, 0.75]) ** dark
            thick = thick + 0.5 * dark[..., 0]
            spots = gaussian_filter(rng.normal(size=(PX_V, PX_U)), (5, 4), mode="wrap")
            where = step(1.4, 2.2, gaussian_filter(rng.normal(size=(PX_V, PX_U)), (60, 30), mode="wrap") / 0.004 + (0.5 if kind == 2 else 0.0))
            crust = (step(0.9, 1.5, spots / spots.std()) * where)[..., None]
            albedo = albedo * (1 - crust) + CRUST * crust
            thick = thick + 2.5 * crust[..., 0]
            if kind == 2:
                pale = (step(0.72, 0.9, s) * (0.6 + 0.4 * step(-0.5, 1.0, blot)))[..., None]
                albedo = albedo * (1 - 0.5 * pale) + np.array([0.42, 0.33, 0.14]) * 0.5 * pale
                thick = thick - 0.35 * pale[..., 0]
        if kind == 4:
            # the small floats swelling at the base of each slit: thick beads in a row
            for j, a0 in enumerate(np.linspace(-0.24, 0.10, 3)):
                s0 = 0.045 + 0.02 * j
                a = (np.arange(PX_U) + 0.5) / PX_U * MAP_WIDE - MAP_WIDE / 2
                wide = np.interp(s0, np.linspace(0, 1, PX_V), left + right)
                bead = np.exp(-(((a[None] - (a0 + 0.04) * wide) / 0.022) ** 2 + ((s - s0) / 0.016) ** 2))
                thick = thick + 1.2 * bead
                height = height + 0.012 * bead
        out["alpha"].append(alpha.astype(np.float32))
        out["albedo"].append(np.clip(albedo, 0.004, 0.9).astype(np.float32))
        out["thick"].append(np.clip(thick, 0.25, 5.0).astype(np.float32))
        out["height"].append(height.astype(np.float32))
        out["left"].append(left), out["right"].append(right)
    return {k: np.stack(v) for k, v in out.items()}


def write(folder, m=None):
    """The maps as pictures for the engine, all kinds side by side (kind k is the k-th fifth of the width):
    T_KelpBlade_C.png  colour in light that falls on it (sRGB) and, in alpha, where the blade is (a masked material: the teeth are in the mask);
    T_KelpBlade_T.png  red: thickness to light, 0..1 for 0..4 sheets (what passes is exp(-thickness * ABSORB)); green: relief height, 0.5 flat,
                       +-0.5 = +-0.02 blade widths; blue: free;
    T_KelpBlade_N.png  the relief as a tangent-space normal map (x across the blade, y to its tip), for a blade 0.12 m wide."""
    from pathlib import Path
    from PIL import Image
    m = m or maps()
    folder = Path(folder)
    srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)
    side = lambda a: np.concatenate(list(a), 1)
    col = np.concatenate([srgb(side(m["albedo"])), side(m["alpha"])[..., None]], -1)
    Image.fromarray(np.rint(np.clip(col, 0, 1) * 255).astype(np.uint8), "RGBA").save(folder / "T_KelpBlade_C.png")
    t = np.stack([side(m["thick"]) / 4, 0.5 + side(m["height"]) / 0.04, np.zeros_like(side(m["thick"]))], -1)
    Image.fromarray(np.rint(np.clip(t, 0, 1) * 255).astype(np.uint8), "RGB").save(folder / "T_KelpBlade_T.png")
    nm = []
    for k in range(KINDS):
        h = m["height"][k].astype(float)                           # blade widths
        gv, gu = np.gradient(h)
        nx = -gu * PX_U / MAP_WIDE                                  # height per blade width across
        ny = -gv * PX_V / LONG[k]                                   # and along (the map's length is LONG widths)
        nz = np.ones_like(nx)
        q = np.sqrt(nx * nx + ny * ny + nz * nz)
        nm.append(np.stack([nx / q, ny / q, nz / q], -1) * 0.5 + 0.5)
    Image.fromarray(np.rint(np.clip(side(nm), 0, 1) * 255).astype(np.uint8), "RGB").save(folder / "T_KelpBlade_N.png")
    return ["T_KelpBlade_C.png", "T_KelpBlade_T.png", "T_KelpBlade_N.png"]


def sheet(path, m=None):
    """The maps as one picture to look at: for each kind its colour on black, what passes it against white light, its relief."""
    from PIL import Image
    m = m or maps()
    srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)
    cols = []
    for k in range(KINDS):
        a = m["alpha"][k][..., None]
        lit = srgb(np.clip(m["albedo"][k] * 3.0, 0, 1) * a)
        thru = srgb(through(m["thick"][k]) * a + 0.02 * (1 - a))
        h = m["height"][k]
        rel = np.repeat((0.5 + h / (4 * WRINKLE))[..., None], 3, 2) * a
        cols.append(np.concatenate([lit, thru, np.clip(rel, 0, 1)], 1))
    pic = np.concatenate(cols, 1)
    Image.fromarray(np.rint(np.clip(pic, 0, 1) * 255).astype(np.uint8)).save(path, quality=90)
    return path


if __name__ == "__main__":
    import sys
    print(sheet(sys.argv[1] if len(sys.argv) > 1 else "kelp_blade_maps.jpg"))
