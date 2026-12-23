"""A bony fish or shark as analytic parts: body, eye, median and paired fins, from outlines measured on photographs.

Drawing plane ("photo coordinates"), in body lengths: x from the snout (0) to the tail tip (1), y up. In the model the fish
swims along -Z with its back to +Y, so z = x - 0.5; the parts are built for the left side (x < 0) and mirrored.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.tools import noise as N
from aquarium.tools.assets_surface import Part, Skin, unit

SNOUT = 1.7        # x grows as u ** SNOUT near the snout, which rounds it


def curve(points) -> Callable:
    p = np.asarray(sorted(points), float)
    return PchipInterpolator(p[:, 0], p[:, 1], extrapolate=True)


@dataclass
class Fin:
    """rays: (base x, margin x, margin y) from front to back; for the tail (base y, margin x, margin y) from top to bottom."""
    rays: list
    spines: int = 0                 # hard spines at the front, the membrane notched between them
    spiny: float = 0.0              # the share of the base they take
    soft: int = 14                  # soft rays
    bow: float = 0.0                # the outer rays curve outwards (a lyre tail)
    notch: float = 0.25


@dataclass
class Paired:
    """A paired fin: base points and ray tips in photo coordinates; `out` is the angle it stands off the flank, degrees."""
    base: tuple
    rays: list                      # (margin x, margin y) from the leading (upper) to the trailing (lower) ray
    out: float = 30.0
    soft: int = 14
    curl: float = 0.25


@dataclass
class Shape:
    top: list
    bottom: list
    width: list                     # (x, half width)
    eye: tuple                      # x, y, radius
    dorsal: list
    anal: list
    tail: Fin
    pectoral: Paired
    pelvic: Paired | None
    gill: tuple = (0.24, 0.0, 0.10, 0.035)     # x of the gill cover's rear edge, y, half height, how far its ends curve forward
    mouth: tuple = (0.045, -0.02)              # the corner of the mouth
    scale: float = 0.017                       # scale size, 0 for none
    scaled_from: float = 0.10                  # scales fade in behind this x
    ridge: tuple = (1.12, 0.92)                # cross-section: above 1 pinches the back or belly, below 1 fills it
    detail: float = 1.0                        # mesh density
    stretch: float = 1.0                       # the scales' height over their length
    gills: int = 0                             # a shark's open slits instead of a gill cover


@dataclass
class Flank:
    """What a painter knows about each texel of the body."""
    x: np.ndarray
    y: np.ndarray
    t: np.ndarray                   # 0 at the back, 1 at the belly
    rim: np.ndarray                 # 1 on the free edge of a scale
    spot: np.ndarray                # 1 at the middle of the scale's visible part
    each: np.ndarray                # 0..1, a random value a scale
    edge: np.ndarray                # 0 at a scale's middle to 1 at its edge
    soft: np.ndarray                # slow noise, -1..1
    fine: np.ndarray                # fine noise, -1..1


class Body:
    def __init__(self, s: Shape):
        self.s, self.end = s, s.top[-1][0]
        inv = lambda pts: PchipInterpolator(*np.array([((x / self.end) ** (1 / SNOUT), y) for x, y in sorted(pts)]).T)
        # the flesh ends in a thin edge inside the tail fin's root
        self._top, self._bottom, self._width = inv(s.top), inv(s.bottom), inv(s.width[:-1] + [(self.end, 0.003)])

    def x(self, u): return self.end * np.maximum(u, 0) ** SNOUT
    def u(self, x): return np.clip(np.asarray(x, float) / self.end, 0, 1) ** (1 / SNOUT)
    def top(self, x): return self._top(self.u(x))
    def bottom(self, x): return self._bottom(self.u(x))
    def half(self, x): return np.maximum(self._width(self.u(x)), 0)

    def surf(self, u, v):
        x, a = self.x(u), np.pi * v
        top, bottom, w = self._top(u), self._bottom(u), np.maximum(self._width(u), 0)
        mid = bottom + 0.52 * (top - bottom)
        c = np.cos(a)
        y = mid + np.where(c > 0, top - mid, mid - bottom) * c
        k = np.where(c > 0, self.s.ridge[0], self.s.ridge[1])
        return np.stack([-w * np.sin(a) ** k, y, x - 0.5], -1)

    def side(self, x, y):
        """The flank's half width at a point of the photograph."""
        top, bottom = self.top(x), self.bottom(x)
        mid = bottom + 0.52 * (top - bottom)
        c = np.clip(np.where(y > mid, (y - mid) / np.maximum(top - mid, 1e-6), (y - mid) / np.maximum(mid - bottom, 1e-6)), -1, 1)
        k = np.where(c > 0, self.s.ridge[0], self.s.ridge[1])
        return self.half(x) * np.sqrt(1 - c * c) ** k


def distance(x, y, pts, closed=False):
    """Distance to a polyline."""
    p = np.asarray(pts, float)
    q = np.roll(p, -1, 0) if closed else p[1:]
    best = np.full(np.shape(x), 9.0)
    for (ax, ay), (bx, by) in zip(p if closed else p[:-1], q):
        dx, dy = bx - ax, by - ay
        k = np.clip(((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1e-12), 0, 1)
        best = np.minimum(best, np.hypot(x - ax - k * dx, y - ay - k * dy))
    return best


def rounded(pts, n=4):
    """A polygon's corners rounded off (Chaikin)."""
    p = np.asarray(pts, float)
    for _ in range(n):
        q = np.roll(p, -1, 0)
        p = np.stack([0.75 * p + 0.25 * q, 0.25 * p + 0.75 * q], 1).reshape(-1, 2)
    return p


def inside(x, y, pts, soft=0.004):
    """1 inside a polygon, 0 outside, with a soft edge."""
    p = np.asarray(pts, float)
    odd = np.zeros(np.shape(x), bool)
    for (ax, ay), (bx, by) in zip(p, np.roll(p, -1, 0)):
        if ay != by:
            odd ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    d = distance(x, y, p, closed=True)
    return N.smoothstep(-soft, soft, np.where(odd, d, -d))


def scales(a: np.ndarray, b: np.ndarray, seed: int):
    """Overlapping scales on a lattice (a runs aft, b down; one unit a scale): height 0..1, rim, spot, a random value
    each, and the distance to the edge.
    A scale's rear edge is free and lies over the front of the next one."""
    ia, ib = np.floor(a), np.floor(b * 2)
    best = np.full(a.shape, 99.0)
    r = np.zeros(a.shape); pick = np.zeros(a.shape); ahead = np.zeros(a.shape)
    for dj in (-1, 0, 1, 2):
        j = ib + dj
        for di in (-2, -1, 0, 1):
            i = ia + di
            h = N._cellhash(np.stack([i, j, i * 0], -1).astype(np.int64), seed)
            ca = i + 0.5 * np.mod(j, 2) + 0.12 * (h[..., 1] - 0.5)
            cb = j * 0.5
            d = np.hypot((a - ca) / 0.78, (b - cb) / 0.62)
            hit = (d < 1) & (ca < best)
            best = np.where(hit, ca, best)
            r = np.where(hit, d, r); pick = np.where(hit, h[..., 0], pick); ahead = np.where(hit, a - ca, ahead)
    height = N.smoothstep(-0.5, 0.75, ahead) * (1 - N.smoothstep(0.93, 1.0, r))
    return height, N.smoothstep(0.80, 0.98, r), np.exp(-(((ahead - 0.42) / 0.20) ** 2)), pick, r


def flank(body: Body, u, v, seed: int = 1) -> tuple[Flank, dict]:
    """The body's coordinates and relief."""
    s = body.s
    P = body.surf(u, v)
    x, y = P[..., 2] + 0.5, P[..., 1]
    # arc length from the widest line, so that scales keep their size round the back and belly
    top, bottom, w = body._top(u), body._bottom(u), body._width(u)
    a = np.linspace(0, np.pi / 2, 17)
    hy = np.where(v < 0.5, 0.48, 0.52) * (top - bottom)
    seg = np.abs(v - 0.5) * np.pi
    q = np.zeros(u.shape)
    for k in range(16):
        m = 0.5 * (a[k] + a[k + 1])
        q += np.hypot(hy * np.cos(m), w * np.sin(m)) * np.clip(seg - a[k], 0, a[1])
    q = np.where(v < 0.5, -q, q)
    p3 = np.stack([x, y, 0 * x], -1)
    soft, fine = N.fbm(p3 * 9, 3, seed), N.fbm(p3 * 90, 2, seed + 5)
    relief = dict(height=0.0, shade=1.0)
    rim = spot = edge = np.zeros(u.shape); each = np.full(u.shape, 0.5)
    if s.scale:
        on = N.smoothstep(s.scaled_from, s.scaled_from + 0.05, x) * (1 - N.smoothstep(0.985, 1.0, u))
        h, rim, spot, each, edge = scales(x / s.scale, q / (s.scale * s.stretch) + 0.3 * x / s.scale * (body.top(0.7) + body.bottom(0.7)), seed)
        relief["height"] = (0.042 + 0.02 * each) * s.scale * h * on
        rim, spot, edge, each = rim * on, spot * on, edge * on, 0.5 + (each - 0.5) * on
        # the lateral line: a pore on each scale of one row, following the back
        along = N.smoothstep(s.gill[0], s.gill[0] + 0.03, x) * (1 - N.smoothstep(0.93, 0.99, u))
        d = np.abs(v - (0.33 + 0.16 * N.smoothstep(0.45, 0.9, x / body.end))) * np.pi * 0.5 * (top - bottom)
        pore = np.exp(-((d / (0.10 * s.scale)) ** 2)) * (0.35 + 0.65 * np.cos(np.pi * x / s.scale) ** 2) * along
        relief["height"] = relief["height"] - 0.02 * s.scale * pore
        relief["shade"] = 1 - 0.22 * pore
    gx, gy, gh, gc = s.gill
    if s.gills:
        for k in range(s.gills):
            h = gh * (1 - 0.08 * k)
            f = (y - gy) / h
            behind = x - (gx + 0.0165 * k) - 0.010 * f * f                       # a flap over each slit, bowed forward
            on = 1 - N.smoothstep(0.65, 1.0, np.abs(f))
            relief["height"] = relief["height"] + on * (0.0022 * np.where(behind < 0, np.exp(behind / 0.007), 0) - 0.0012 * np.exp(-((behind / 0.0016) ** 2)))
            relief["shade"] = relief["shade"] * (1 - 0.55 * on * np.exp(-(((behind - 0.0008) / 0.0014) ** 2)))
    else:
        for at, size, depth in ((0.0, 1.0, 0.0050), (-0.34 * gx, 0.72, 0.0016)):      # the gill cover, then the cheek plate
            f = (y - gy) / (gh * size)
            behind = x - (gx + at - gc * f * f)
            on = 1 - N.smoothstep(0.8, 1.05, np.abs(f))
            step = on * np.where(behind < 0, np.exp(behind / 0.03), 0.0)
            crease = on * np.exp(-(((behind - 0.002) / 0.0035) ** 2))
            relief["height"] = relief["height"] + depth * step - 0.3 * depth * crease
            relief["shade"] = relief["shade"] * (1 - 0.40 * (depth / 0.0050) ** 2 * crease)
    mx, my = s.mouth
    y0 = float(body.top(0.0) + body.bottom(0.0)) / 2
    line = distance(x, y, [(0.0, y0), (0.45 * mx, y0 + 0.62 * (my - y0)), (mx, my)])
    lip = 0.35 * mx * (1.1 - 0.75 * np.clip(x / mx, 0, 1))                       # the gape narrows towards its corner
    relief["height"] = relief["height"] + 0.10 * lip * np.exp(-(((line - 0.45 * lip) / (0.35 * lip)) ** 2)) \
        - 0.22 * lip * np.exp(-((line / (0.16 * lip)) ** 2))
    relief["shade"] = relief["shade"] * (1 - 0.8 * np.exp(-((line / (0.14 * lip)) ** 2)))
    ex, ey, er = s.eye
    for nx, ny in ((ex - 1.55 * er, ey + 0.25 * er), (ex - 1.85 * er, ey + 0.05 * er)):
        pit = np.exp(-((np.hypot(x - nx, y - ny) / (0.075 * er)) ** 2))
        relief["height"], relief["shade"] = relief["height"] - 0.03 * er * pit, relief["shade"] * (1 - 0.6 * pit)
    ring = np.hypot(x - ex, y - ey) / er
    relief["height"] = relief["height"] + 0.10 * er * np.exp(-(((ring - 1.13) / 0.10) ** 2))
    relief["shade"] = relief["shade"] * (1 - 0.35 * np.exp(-(((ring - 1.02) / 0.07) ** 2)))
    relief["height"] = relief["height"] + 0.00012 * fine
    return Flank(x, y, v, rim, spot, each, edge, soft, fine), relief


def body_part(s: Shape, colour, seed: int) -> Part:
    body = Body(s)

    def paint(u, v, P):
        f, relief = flank(body, u, v, seed)
        skin = colour("body", f)
        shade = relief["shade"]
        skin.albedo = skin.albedo * np.asarray(shade)[..., None]
        skin.height = relief["height"] + skin.height
        skin.occlusion = np.clip(0.35 + 0.65 * shade, 0, 1) * skin.occlusion
        skin.rough = np.clip(skin.rough + 0.14 * (f.each - 0.5) + 0.05 * f.soft, 0.2, 1)             # no two scales shine alike
        skin.metal = np.clip(skin.metal * (0.75 + 0.5 * f.each), 0, 1)
        return skin

    def normal(u, v, n):
        edge = np.minimum(v, 1 - v)
        n = n * np.stack([N.smoothstep(0, 0.02, edge), np.ones_like(u), np.ones_like(u)], -1)      # no crease on the midline
        nose = (1 - N.smoothstep(0.0, 0.05, u))[..., None]
        return n * (1 - nose) + np.array([0, 0, -1.0]) * nose + 1e-6

    d = s.detail
    depth = max(t[1] for t in s.top) - min(b[1] for b in s.bottom)
    return Part("body", body.surf, paint, (int(84 * d), int(30 * d)), (body.end, 1.25 * depth), normal=normal, mirror=True, displace=0.8)


def eye_part(s: Shape, iris: Callable, detail: float) -> Part:
    body = Body(s)
    ex, ey, er = s.eye
    e = 0.004
    c = np.array([-body.side(ex, ey), ey, ex - 0.5])
    az = np.array([-(body.side(ex + e, ey) - body.side(ex - e, ey)), 0, 2 * e])
    ay = np.array([-(body.side(ex, ey + e) - body.side(ex, ey - e)), 2 * e, 0])
    az, ay = unit(az), unit(ay)
    out = unit(np.cross(az, ay))
    out = out if out[0] < 0 else -out
    out = unit(out + np.array([-0.35, 0, 0]))
    az = unit(az - out * (az @ out)); ay = np.cross(out, az); ay = ay if ay[1] > 0 else -ay

    def surf(u, v):
        px, py = 2 * u - 1, 1 - 2 * v                              # a square mapped to a disc
        dx, dy = px * np.sqrt(1 - py * py / 2), py * np.sqrt(1 - px * px / 2)
        r = np.minimum(np.hypot(dx, dy), 1)
        dome = 0.50 * er * np.sqrt(np.maximum(1 - (r * 0.98) ** 2, 0)) - 0.18 * er
        return c + 1.08 * er * (dx[..., None] * az + dy[..., None] * ay) + dome[..., None] * out

    def paint(u, v, P):
        px, py = 2 * u - 1, 1 - 2 * v
        dx, dy = px * np.sqrt(1 - py * py / 2), py * np.sqrt(1 - px * px / 2)
        r, a = np.hypot(dx, dy) * 1.08, np.arctan2(dy, dx)
        pupil = 0.53 * (1 + 0.10 * np.maximum(-np.cos(a), 0) ** 6)          # drawn forward to a slight point, as in most reef fish
        streak = N.fbm(np.stack([np.cos(a) * 9, np.sin(a) * 9, r * 2.5], -1), 3, 7)
        col = iris(r, a, streak)
        black = 1 - N.smoothstep(pupil - 0.02, pupil + 0.015, r)
        limb = N.smoothstep(0.90, 1.0, r)
        col = col * (1 - 0.8 * limb)[..., None]
        col = col * (1 - black)[..., None] + 0.003 * black[..., None]
        return Skin(col, rough=0.06 + 0.4 * limb, metal=0.35 * (1 - black) * (1 - limb), height=0.0)

    n = max(6, int(9 * detail))
    return Part("eye", surf, paint, (n, n), (2.1 * er, 2.1 * er), mask=lambda u, v: (0.0, 0.0, 1.0), mirror=True, detail=2.2)


def _rays(a, b, fin: Fin | Paired, seed: int):
    """Relief of the rays and how much membrane shows between them. a runs along the fin's base, b from root to margin."""
    spiny, spines = getattr(fin, "spiny", 0.0), getattr(fin, "spines", 0)
    hard = a < spiny
    k = np.where(hard, a / max(spiny, 1e-6) * spines, (a - spiny) / (1 - spiny) * fin.soft)
    d1 = np.abs(k - np.round(k))
    # soft rays split in two half way out, and again near the margin
    split = N.smoothstep(0.40, 0.62, b) * (1 - hard)
    split2 = N.smoothstep(0.68, 0.86, b) * (1 - hard)
    d2 = np.abs(d1 - 0.13 * split)
    d3 = np.abs(d2 - 0.06 * split2)
    width = np.where(hard, 0.07 * (1 - 0.7 * b), 0.055 * (1 - 0.35 * b))
    ray = np.exp(-((d3 / width) ** 2))
    if fin.soft >= 40:                                      # a shark's fin: stiff and smooth
        return np.full(a.shape, 0.6), hard, d1
    joints = 1 - 0.18 * (1 - hard) * (0.5 + 0.5 * np.cos(b * 2 * np.pi * 34)) ** 6 * N.smoothstep(0.25, 0.4, b)
    return ray * joints, hard, d1


def _fin_skin(part_name, colour, a, b, P, fin, length, seed, opacity=0.75, body=None):
    ray, hard, between = _rays(a, b, fin, seed)
    x, y = P[..., 2] + 0.5, P[..., 1]
    p3 = np.stack([x, y, 0 * x], -1)
    f = Flank(x, y, b, ray, a, np.full(a.shape, 0.5), between * 2, N.fbm(p3 * 9, 3, seed), N.fbm(p3 * 60, 2, seed + 5))
    skin = colour(part_name, f)
    if body is not None:                                    # the flank's skin runs out over the root of the tail
        xb = np.minimum(x, body.end)
        flesh = colour("body", replace(f, x=xb, t=np.clip((body.top(xb) - y) / (body.top(xb) - body.bottom(xb)), 0, 1), rim=0 * a, spot=0 * a, edge=0 * a))
        k = (1 - N.smoothstep(0.10, 0.26, b - 0.10 * ray + 0.04 * f.soft))[..., None]
        skin.albedo = skin.albedo * (1 - k) + flesh.albedo * k
    skin.albedo = skin.albedo * (0.80 + 0.28 * ray)[..., None]
    skin.height = skin.height + 0.010 * length * ray * (1 - 0.6 * b) * (0.5 + 0.5 * N.smoothstep(0, 0.1, b))
    root = 1 - N.smoothstep(0.0, 0.18, b)
    skin.alpha = np.clip(opacity + (1 - opacity) * np.maximum(ray, root), 0, 1)
    return skin


def _sheet(b, root, tip=0.0005):
    return tip + (root - tip) * (1 - b) ** 1.5


def median_fin(name: str, s: Shape, fin: Fin, sign: int, colour, seed: int) -> Part:
    body = Body(s)
    r = np.asarray(fin.rays, float)
    k = np.linspace(0, 1, len(r)) if name == "tail" else (r[:, 0] - r[0, 0]) / (r[-1, 0] - r[0, 0])
    mx, my = PchipInterpolator(k, r[:, 1]), PchipInterpolator(k, r[:, 2])
    if name == "tail":
        x0 = body.end - 0.022
        base = lambda a: (np.full(np.shape(a), x0), body.top(body.end) * 0.96 + a * (body.bottom(body.end) - body.top(body.end)) * 0.96)
    else:
        edge = body.top if sign > 0 else body.bottom
        base = lambda a: (r[0, 0] + a * (r[-1, 0] - r[0, 0]),
                          edge(r[0, 0] + a * (r[-1, 0] - r[0, 0])) - sign * 0.012)
    reach = float(np.max(np.hypot(mx(k) - base(k)[0], my(k) - base(k)[1])))

    def surf(u, v):
        a, b = (v, u) if name == "tail" else ((u, 1 - v) if sign > 0 else (u, v))
        bx, by = base(a)
        far = np.ones_like(b)
        if fin.spines:
            n = a / fin.spiny * fin.spines
            cut = np.abs(np.sin(np.pi * n)) ** 0.7
            far = np.where(a < fin.spiny, 1 - fin.notch * cut * (1 - N.smoothstep(0.75, 1, a / fin.spiny) * 0.6), 1.0)
        else:
            far = 1 - 0.012 * np.abs(np.sin(np.pi * a * fin.soft))
        ex, ey = mx(a), my(a)
        c = b * far
        x, y = bx + c * (ex - bx), by + c * (ey - by)
        if fin.bow:
            side = (1 - 2 * a) if name == "tail" else 1.0
            y = y + fin.bow * np.sign(side) * np.abs(side) ** 2 * np.sin(np.pi * c) * reach
        return np.stack([np.zeros_like(x), y, x - 0.5], -1)

    def paint(u, v, P):
        a, b = (v, u) if name == "tail" else ((u, 1 - v) if sign > 0 else (u, v))
        return _fin_skin(name, colour, a, b, P, fin, reach, seed, body=body if name == "tail" else None)

    along = lambda u, v: u if name == "tail" else (1 - v if sign > 0 else v)
    thick = lambda u, v: _sheet(along(u, v), 0.0042 if name != "tail" else 0.0050)
    mask = lambda u, v: (0.0, N.smoothstep(0.02, 0.16, along(u, v)), 0.0)
    d = s.detail
    if name == "tail":
        size, cells = (reach, float(abs(my(0) - my(1)) + abs(r[0, 0] - r[-1, 0])) / 2), (int(12 * d), int(34 * d))
    else:
        span = max(float(r[-1, 0] - r[0, 0]), float(np.ptp(r[:, 1])))
        size, cells = (span, reach), (4, 40) if span < 0.2 * reach else (max(fin.spines * 4 if fin.spines else 0, int(40 * d)), int(7 * d))
    return Part(name, surf, paint, cells, size, mask=mask, thick=thick)


def paired_fin(name: str, s: Shape, fin: Paired, colour, seed: int) -> Part:
    """Pectorals sit on the flank and are tagged red; pelvics hang from the belly."""
    body = Body(s)
    (x0, y0), (x1, y1) = fin.base
    r = np.asarray(fin.rays, float)
    k = np.linspace(0, 1, len(r))
    mx, my = PchipInterpolator(k, r[:, 0]), PchipInterpolator(k, r[:, 1])
    reach = float(np.max(np.hypot(r[:, 0] - (x0 + x1) / 2, r[:, 1] - (y0 + y1) / 2)))
    out = np.radians(fin.out)

    def root(a):
        bx, by = x0 + a * (x1 - x0), y0 + a * (y1 - y0)
        return bx, by, body.side(bx, by) * 0.93

    def surf(u, v):
        a, b = v, u
        bx, by, bw = root(a)
        far = 1 - 0.02 * np.abs(np.sin(np.pi * a * fin.soft))
        c = b * far
        ex, ey = mx(a), my(a)
        length = np.hypot(ex - bx, ey - by)
        x, y = bx + c * (ex - bx), by + c * (ey - by)
        lift = length * np.sin(out) * (c - fin.curl * c * c)                # stands off the flank and curls back towards it
        clear = body.side(np.clip(x, 0, body.end), np.clip(y, body.bottom(np.clip(x, 0, body.end)), body.top(np.clip(x, 0, body.end))))
        w = np.maximum(bw + lift, clear * N.smoothstep(0, 0.2, b) * 0.98 + 0.004 * b) if name == "pectoral" else bw * (1 - 0.3 * b) + lift
        return np.stack([-w, y, bx + (x - bx) * np.sqrt(1 - 0.5 * np.sin(out) ** 2) - 0.5], -1)

    def paint(u, v, P):
        return _fin_skin(name, colour, v, u, P, fin, reach, seed, opacity=0.45 if name == "pectoral" else 0.75)

    pect = name == "pectoral"
    mask = lambda u, v: (u if pect else 0.0, N.smoothstep(0.02, 0.16, u), 0.0)
    d = s.detail
    spread = float(np.hypot(r[0, 0] - r[-1, 0], r[0, 1] - r[-1, 1])) * 0.7 + np.hypot(x1 - x0, y1 - y0) * 0.5
    return Part(name, surf, paint, (int(11 * d), int(12 * d)), (reach, spread), mask=mask, mirror=True, detail=1.25,
                thick=lambda u, v: _sheet(u, 0.0034))


def parts(s: Shape, colour, iris, seed: int = 1) -> list[Part]:
    out = [body_part(s, colour, seed), eye_part(s, iris, s.detail)]
    out += [median_fin("dorsal", s, f, 1, colour, seed + k) for k, f in enumerate(s.dorsal)]
    out += [median_fin("anal", s, f, -1, colour, seed + 3 + k) for k, f in enumerate(s.anal)]
    out.append(median_fin("tail", s, s.tail, 0, colour, seed + 5))
    out.append(paired_fin("pectoral", s, s.pectoral, colour, seed + 6))
    if s.pelvic:
        out.append(paired_fin("pelvic", s, s.pelvic, colour, seed + 7))
    return out
