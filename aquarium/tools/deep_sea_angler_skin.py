"""The anglerfish's maps: colour, relief, and how rough, how shut in and how see-through its skin is. Drawn, not projected from photographs.

    from aquarium.tools import deep_sea_angler_skin as K
    m = K.maps(4096)            # {"colour": h x w x 3 linear, "bump": relief in metres, "normal": h x w x 3 in -1..1, "rough", "shut", "clear": h x w in 0..1}

Every point of the skin's charts is painted by where it is on the fish, so no seam between two charts shows. What the photographs and the film show:
- the film (lamplit, 1 m off): skull bulges a warm orange brown that light goes into; cheeks duller; the body behind plum brown, thin and dark; the ledge
  of the jaw blotched with pale; the lips pale, the mouth's dome grey, its sides red with gill;
- the photograph off Tenerife: on that ground a loose net of paler flecks, a few white dots, the jaw's chin paler; fins of clear skin between dark rays;
- evolbyo's: soft clouds of darker brown, a fine grain, rows of pale pores from the eye down to the lip and over the jaw's hinge, small pale scars, a
  pinkish lip and pale floor of the mouth, a pale skin round the eye.
"""
from __future__ import annotations

import functools

import numpy as np
from numba import njit
from scipy.ndimage import distance_transform_edt, gaussian_filter

from aquarium.tools import deep_sea_angler as A
from aquarium.tools import scene_film as F

step = A.step
rgb = lambda *v: np.array(v, np.float32)
PLUM, BROWN, AMBER, PALE, LIP = rgb(.0110, .0066, .0092), rgb(.028, .0158, .0156), rgb(.092, .051, .040), rgb(.20, .150, .132), rgb(.098, .066, .060)
DOME, GULLET, RED = rgb(.040, .029, .038), rgb(.010, .0060, .0080), rgb(.080, .011, .010)


@njit(cache=True, fastmath=True)
def _lay(uv, Fc, P, N, extra, size, out_i, out_p, out_n, out_e):
    """Which point of the skin each point of the map is: its place, normal and extra numbers."""
    for f in range(len(Fc)):
        a, b, c = Fc[f]
        ax, ay, bx, by, cx, cy = uv[a, 0], uv[a, 1], uv[b, 0], uv[b, 1], uv[c, 0], uv[c, 1]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-9:
            continue
        for y in range(max(int(min(ay, by, cy)), 0), min(int(max(ay, by, cy)) + 1, size - 1) + 1):
            for x in range(max(int(min(ax, bx, cx)), 0), min(int(max(ax, bx, cx)) + 1, size - 1) + 1):
                px, py = x + .5, y + .5
                u = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
                v = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
                if u < -1e-6 or v < -1e-6 or u + v > 1 + 1e-6:
                    continue
                w = 1 - u - v
                out_i[y, x] = 1
                for k in range(3):
                    out_p[y, x, k] = P[a, k] * u + P[b, k] * v + P[c, k] * w
                    out_n[y, x, k] = N[a, k] * u + N[b, k] * v + N[c, k] * w
                for k in range(extra.shape[1]):
                    out_e[y, x, k] = extra[a, k] * u + extra[b, k] * v + extra[c, k] * w


def mix(a, b, w):
    return a + (b - a) * np.asarray(w, np.float32)[..., None]


def near_line(P, line):
    """Metres to a line of points, and how far along it (0..1)."""
    d, t = np.full(len(P), 9.0, np.float32), np.zeros(len(P), np.float32)
    for i in range(len(line) - 1):
        ab = line[i + 1] - line[i]
        q = np.clip(((P - line[i]) @ ab) / (ab @ ab), 0, 1)
        e = np.linalg.norm(P - line[i] - q[:, None] * ab, axis=1)
        on = e < d
        d[on], t[on] = e[on], ((i + q) / (len(line) - 1))[on]
    return d, t


# the rows of pale pores, on the right side: over the eye and down to the lip, along the cheek, round the jaw's hinge, along the lower jaw
PORES = [np.array([(.050, .100, .010), (.062, .078, -.016), (.066, .062, -.040)]), np.array([(.078, .036, -.034), (.093, -.010, -.050), (.094, -.060, -.068), (.080, -.105, -.070)]),
         np.array([(.080, -.050, -.010), (.088, -.090, -.050), (.078, -.115, -.105)]), np.array([(.082, -.080, -.120), (.070, -.020, -.158), (.030, .040, -.170), (0, .050, -.172)]),
         np.array([(.060, .010, .080), (.036, .006, .140), (.018, .004, .200)])]


def gaussian_like(x):
    return x * x * (3 - 2 * x)


ROOT = rgb(.0165, .0108, .0142)                       # the skin where the body runs out onto the tail fan


def skin(P, N, jaw, shut):
    """Colour, relief (metres), roughness, clearness at points of the body's skin."""
    P = P.astype(np.float64)
    side = np.where(P[:, 0] < 0, 0, 100)                                                          # the two sides are not alike
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
    n = lambda s, seed, a=(1, 1, 1): A.noise(P, s * a[0], s * a[1], s * a[2], seed)
    cloud = .55 * n(.045, 21) + .30 * n(.020, 22) + .25 * n(.009, 23)
    grain = .6 * n(.0034, 24) + .4 * n(.0016, 25)
    # --- the ground
    head = step(.11, .0, z + .30 * np.clip(-.02 - y, 0, .1))
    c = mix(PLUM, BROWN, np.clip(.80 * head + .06 + .22 * cloud, 0, 1))
    bulge = np.minimum(A.rope(np.stack([x, y, z], 1), np.array([(.028, .075, -.026), (.034, .082, .012), (.035, .081, .052), (.030, .074, .088)]), [.034, .039, .037, .025]), .05)
    glow = step(.021, -.012, bulge + .003 * n(.022, 39)) * step(.008, .026, x + .5 * np.maximum(y - .10, 0)) * step(.112, .022, z)          # it goes out softly, all round: the film's has no edge
    c = mix(c, AMBER, np.clip(glow * (.80 + .20 * cloud), 0, 1))
    cheek = np.exp(-(((x - .092) / .034) ** 2 + ((y + .022) / .062) ** 4 + ((z + .050 - .30 * np.clip(-y, 0, .1)) / .034) ** 2)) * (z > -.12)
    c = mix(c, AMBER * .80, np.clip(cheek * (.72 + .22 * cloud), 0, 1))
    chin = step(.35, .8, jaw) * step(-.12, -.165, z)
    c = mix(c, BROWN * .9, np.clip(chin * (.55 + .4 * cloud), 0, 1))
    c = c * np.exp(.30 * cloud + .10 * grain)[:, None]
    # --- a soft net of paler flecks lying along the body (the Tenerife fish), hardly there
    lie = np.stack([P[:, 0], y + .35 * z + .010 * n(.030, 37), z - .35 * y + .010 * n(.030, 38)], 1)              # they lie along the body, drawn down toward the belly
    fleck = np.clip((A.noise(lie, .0021, .0019, .0068, 31) + .35 * n(.0016, 32) - .18) * 2.2, 0, 1)
    patch = step(-.30, .60, n(.030, 33) + .3 * n(.011, 36))
    net = gaussian_like(fleck) * (.20 + .80 * patch) * (1 - .55 * glow) * (1 - .62 * step(.02, -.05, z))     # the face is smooth
    c = mix(c, c * 1.35 + rgb(.017, .0125, .0185), net * .62)
    # --- the tail's end: flecks and relief die out before the fan, in the fan's own ground, so that no line shows where one runs into the other
    end = step(.188, .234, z)
    c = mix(c, ROOT * (1 + .22 * n(.012, 34))[:, None], end)
    # --- the mouth: pale lips, a pale rough floor near the teeth, the grey dome, the dark behind it, red at the sides
    fine = np.stack([x, y, z], 1)
    q, p = A._in(P, A._f1, A._f2, A._JC), A._in(P, A._e1, A._n1, A.SNOUT)
    lipl, _ = near_line(fine, A.lower(31)[15:])
    lipu, _ = near_line(fine, A.upper(31)[15:])
    into_jaw = np.clip(-(N[:, 1] * A._f2[0] + N[:, 2] * A._f2[1]), 0, 1) * (jaw > .5) * step(.004, -.004, q[:, 2] - .040)
    deep_in = step(.006, .014, np.interp(y, A.UPPER[::-1, 1], A.UPPER[::-1, 0]) - x)                # further in than the lips are
    inside = np.maximum(into_jaw * step(.0055, .010, lipl), (jaw < .5) * step(.002, -.006, p[:, 2]) * step(.012, .016, lipu) * step(.099, .092, x) * (np.clip(N @ np.array([0, *A._n1]), -1, 1) > -.55) * (z < -.01) * (y < .088) * (shut > .22) * deep_in)
    floor = mix(LIP * .62, DOME, step(.004, .015, lipl)) * (1 + .22 * cloud + .10 * grain)[:, None]
    c = mix(c, floor, inside * (jaw > .5))
    vault = mix(LIP * .45, GULLET, step(.010, .030, lipu)) * (1 + .3 * cloud + .15 * grain)[:, None]
    c = mix(c, vault, inside * (jaw <= .5))
    side_red = step(.046, .058, x) * step(.010, -.020, y) * step(-.092, -.075, y) * inside * step(.35, .55, shut)
    c = mix(c, RED * (1 + .4 * cloud)[:, None], side_red * .7)
    lip = np.maximum(step(.0085, .0045, lipl), .8 * step(.0085, .0050, lipu))
    c = mix(c, LIP * (1 + .45 * cloud + .3 * grain)[:, None], lip * (.42 + .30 * n(.011, 35)))
    # --- the spine at the jaw's hinge: bone near the skin
    c = mix(c, PALE * 1.5, step(-.124, -.133, y) * step(.05, .06, x) * (z < -.09) * .6)
    # --- pores in rows, dots, scars
    bump = np.zeros(len(P))
    for i, row in enumerate(PORES[:-1]):
        d, t = near_line(fine, row)
        ln = np.linalg.norm(np.diff(row, axis=0), axis=1).sum()
        beat = np.abs((t * ln / .0085 + .9 * n(.021, 40 + i)) % 1 - .5) * .0085
        dot = step(.00105, .0004, np.hypot(np.minimum(d, .02), beat)) * (n(.012, 50 + i) > -.05)
        c = mix(c, PALE, dot * .55)
        bump += dot * .00025
    d, r = A.cells(P + side[:, None], .012, 61)
    size = .0004 + .0011 * np.clip((r - .80) / .20, 0, 1) ** 2
    dot = step(size * 1.4, size * .7, d) * (r > .72)
    c = mix(c, PALE * 1.2, dot * .75)
    d, r = A.cells((P + side[:, None]) * [1, 1, 2.2], .042, 64)                                    # a few small pale scars, longer than wide
    scar = step(.0042, .0026, d + .0016 * n(.003, 65)) * (r > .82) * (1 - inside)
    c = mix(c, PALE * .7, scar * .40)
    # --- shut-in places are darker: the groove, the gill, behind the jaw
    c = c * (1 - .45 * np.clip(shut, 0, 1) * (1 - inside))[:, None]
    # --- relief
    wr = 1 - np.abs(A.noise(P, .020, .020, .0042, 71))                                            # soft wrinkles running round the body, behind the cheeks and on the belly
    where = step(-.06, .02, z) * step(.20, .10, z) * (.35 + .65 * step(.03, -.05, y))
    bump += .00028 * where * wr ** 2 + .00030 * cloud + .00008 * grain + .00005 * net
    warts, r2 = A.cells(P, .0065, 73)                                                             # the skin is set with tiny blunt points
    bump += .00022 * step(.0016, .0003, warts) * (r2 > .5) * (1 - inside)
    bump += inside * (.00016 * n(.0060, 75, (1, 1, .5)))
    bump *= 1 - end
    rough = np.clip(.60 + .10 * n(.02, 81) + .08 * grain - .12 * inside - .10 * lip, .2, .9)
    clear = np.clip(.75 * glow + .35 * cheek + .30 * step(.05, .012, x) * step(.10, .18, z) * (1 - end) + .25 * lip, 0, 1)
    return np.clip(c, .002, 1), bump, rough, clear


# --- the parts drawn by their own measure: each gets (u, s), 0..1 across and along, and gives (colour, relief, rough, clear)

def _fan(u, s, rays, seed, bare=0.0, stalk=(.50, .24)):
    rng = np.random.default_rng(seed)
    n = lambda a, b, k: A.noise(np.stack([u / a, s / b, 0 * u + seed], -1).reshape(-1, 3), 1.0, 1.0, 1.0, k).reshape(u.shape)
    x = u * (rays - 1) + .06 * n(.12, .25, 1)
    at = np.abs(x - np.rint(x))                                                                   # 0 on a ray, .5 midway
    split = np.where(s > .55, np.abs(at - .11 * (s - .55) / .45), at)                              # a ray parts in two toward its tip
    ray = step(.21 - .11 * s, .06 - .04 * s, split)
    joint = .5 + .5 * np.cos(2 * np.pi * s * 30 + 2 * n(.1, .1, 2))
    veil = .5 + .5 * n(.05, .06, 3)
    base = mix(rgb(.022, .017, .020), rgb(.082, .072, .078), step(.10, .60, s))
    c = mix(rgb(.030, .029, .037) * (.88 + .24 * veil)[..., None], base * (.88 + .24 * joint)[..., None], ray)
    root = step(*stalk, s + .10 * n(.06, .5, 4) - .16 * ray)                                                # the body's skin runs a little way up the fan
    c = mix(c, ROOT * (1 + .22 * n(.05, .05, 8))[..., None], root)                      # of one colour with the body behind it
    c = mix(c, rgb(.16, .15, .155), step(.82, .99, s) * (.25 + .35 * ray))                         # its edge catches the light
    solid = np.clip(np.maximum(ray * (.90 - .22 * s), np.maximum(root, .44 + .08 * veil - .12 * s)), 0, 1)
    solid = solid * (1 - step(.955, 1.0, s + .02 * n(.03, .3, 7)) * (1 - .6 * ray))                # and thins out to nothing
    solid = solid * (1 - bare * step(.74, 1.0, s + .10 * n(.04, .3, 5)) * (1 - ray))                # torn between the tips
    h = .0005 * ray * (1 - .6 * s) + .00006 * joint * ray + .00012 * n(.02, .02, 6)
    if bare == .35:                                                                                # the tail's: its rays come up out of the skin little by little
        h = h * step(.14, .46, s)
    return c, h, .50 + 0 * u, 1 - solid


def _tooth(u, s):
    v = .85 + .3 * u
    c = mix(rgb(.090, .060, .050), rgb(.44, .40, .37), step(.02, .50, s)) * v[..., None]
    return mix(c, rgb(.72, .70, .67), step(.55, 1.0, s)), 0 * u, .22 + 0 * u, .15 + .55 * step(.1, .9, s)


def _gill(u, s):
    f = .5 + .5 * np.cos(2 * np.pi * s * 34)
    return RED * (.55 + .5 * f)[..., None], .0004 * f, .4 + 0 * u, .3 + 0 * u


def _rod(u, s):
    g = lambda k: A.noise(np.stack([u * 6, s * 40, 0 * u], -1).reshape(-1, 3), 1.0, 1.0, 1.0, k).reshape(u.shape)
    c = mix(rgb(.080, .054, .052), rgb(.026, .015, .017), step(.55, .95, s)) * (1 + .35 * g(91))[..., None]
    c = mix(c, PALE * 1.3, (g(92) > .86) * .35)
    return c, .0003 * g(93), .4 + 0 * u, .25 + 0 * u


def _lure(u, s):
    """The bulb: dark wine below, a white cap that shines on its end (the photographs: a black lens in a clear bulb, a white tip)."""
    cap = step(.50, .60, s)
    c = mix(rgb(.050, .022, .024), rgb(.88, .90, .95), cap)
    return c, 0 * u, .18 + 0 * u, .1 + .5 * cap


def _eye(u, s):
    """Seen from the front: a silver ring round a glassy blue-black pupil, and a pale skin round that."""
    x, y = 2 * u - 1, 2 * s - 1
    r = np.hypot(x, y)
    a = np.arctan2(y, x)
    n = A.noise(np.stack([np.cos(a) * 3, np.sin(a) * 3, r * 3], -1).reshape(-1, 3), 1.0, 1.0, 1.0, 95).reshape(u.shape)
    c = mix(rgb(.075, .085, .098), rgb(.018, .024, .034), step(.58, .10, np.hypot(x + .10, y + .10)))       # a grey-blue bead, darker in its depth: no black hole, no white ring
    c = mix(c, rgb(.105, .094, .112) * (1 + .5 * n)[..., None], step(.34, .60, r) * (.45 + .35 * n))
    c = mix(c, rgb(.30, .30, .36), step(.20, .05, np.hypot(x - .10, y + .14)))                          # the bright point the lens throws back
    c = mix(c, rgb(.030, .018, .020) * (1 + .4 * n)[..., None], step(.66, .84, r))
    return c, 0 * u, np.where(r < .75, .10, .40), .25 + 0 * u


@functools.lru_cache(2)
def maps(size=4096):
    return F.kept(f"deep-sea-angler-skin-{size}", lambda: _make(size), __file__, A.__file__, A.M.__file__)


def _make(size):
    fish = A.angler()
    k = size / A.SIZE
    Fc = np.ascontiguousarray(fish["F"][(fish["kind"][fish["F"]] == 0).all(1)])
    on = np.zeros((size, size), np.uint8)
    P, N, E = np.zeros((size, size, 3), np.float32), np.zeros((size, size, 3), np.float32), np.zeros((size, size, 2), np.float32)
    _lay(fish["uv"] * k, Fc, fish["base"], fish["N"], np.stack([fish["jaw"], fish["shade"]], 1), size, on, P, N, E)
    on = on > 0
    colour, bump = np.zeros((size, size, 3), np.float32), np.zeros((size, size), np.float32)
    rough, clear, shut = (np.full((size, size), v, np.float32) for v in (.5, 0, 0))
    at = np.nonzero(on.ravel())[0]
    for i in range(0, len(at), 400000):                                                           # in pieces: half a gigabyte at most
        j = at[i:i + 400000]
        nn = N.reshape(-1, 3)[j]
        nn = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
        e = E.reshape(-1, 2)[j]
        c, b, r, t = skin(P.reshape(-1, 3)[j], nn, e[:, 0], e[:, 1])
        colour.reshape(-1, 3)[j], bump.ravel()[j], rough.ravel()[j], clear.ravel()[j], shut.ravel()[j] = c, b, r, t, e[:, 1]
    # past the edge of each chart the nearest skin goes on, so that nothing bleeds in when the map is seen small
    d, (iy, ix) = distance_transform_edt(~on, return_indices=True)
    pad = (~on) & (d < 14 * k + 2)
    for a in (colour, bump, rough, clear, shut):
        a[pad] = a[iy[pad], ix[pad]]
    P[pad] = P[iy[pad], ix[pad]]
    metre = np.full((size, size), 1 / (float(fish["scale"]) * k), np.float32)
    for name, (l, t, w, h) in A.STRIPS.items():
        x0, y0, x1, y1 = (int(round(v * k)) for v in (l, t, l + w, t + h))
        u, s = np.meshgrid(np.clip((np.arange(x1 - x0) + .5 - 6 * k) / (x1 - x0 - 12 * k), 0, 1), np.clip((np.arange(y1 - y0) + .5 - 6 * k) / (y1 - y0 - 12 * k), 0, 1))
        c, b, r, t_ = {"tail": lambda: _fan(u, s, A.TAIL["rays"], 1, .35, (.74, .40)), "dorsal": lambda: _fan(u, s, A.DORSAL["rays"], 2, .3), "anal": lambda: _fan(u, s, A.ANAL["rays"], 3, .3),
                       "pect": lambda: _fan(u, s, A.PECT["rays"], 4, .1), "tooth": lambda: _tooth(u, s), "gill": lambda: _gill(u, s), "rod": lambda: _rod(u, s),
                       "lure": lambda: _lure(u, s), "eye": lambda: _eye(u, s)}[name]()
        if name == "pect":                                                                        # its arm is skin
            arm = step(A.PECT["arm"] * 1.35, A.PECT["arm"] * .8, s)
            c, t_ = mix(c, mix(PLUM, BROWN, .55 + 0 * u), arm), t_ * (1 - arm)
        box = np.s_[y0:y1, x0:x1]
        colour[box], bump[box], rough[box], clear[box] = c, b, r, t_
        metre[box] = {"tail": .15, "dorsal": .09, "anal": .06, "pect": .12, "rod": .165, "tooth": .015, "eye": .017, "gill": .07, "lure": .03}[name] / (y1 - y0)
    # the relief as a normal map, in the map's own directions (across, down): the height's slope over the skin's own metres
    ey = np.stack([bump[:, np.r_[1:size, size - 1]] - bump[:, np.r_[0, 0:size - 1]], bump[np.r_[1:size, size - 1]] - bump[np.r_[0, 0:size - 1]]], -1) / (2 * metre[..., None])
    ey = np.clip(ey, -2.5, 2.5)
    ey[~(on | pad) & (bump == 0)] = 0
    nm = np.concatenate([-ey, np.ones((size, size, 1), np.float32)], -1)
    nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
    return {"colour": np.clip(colour, 0, 1).astype(np.float32), "bump": bump, "normal": nm.astype(np.float32), "rough": rough, "shut": shut, "clear": clear}
