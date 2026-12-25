"""Stills of the terrarium's shapes and skins on the processor, for judging them beside photographs (24 Dec 2026, Run 2, stage "shapes").

scene_film.py has one lamp, no shadows and one light on everything: good for motion, no use for deciding whether a shell looks like a shell. This draws a
few still things properly: colour, relief and roughness from maps, a lamp with a soft shadow, light from the whole sky and what the ground sends
back, each blocked by whatever stands in its way (a depth picture from each of some fifty directions), and gloss for wet things. In air. Its rasteriser is
scene_film's `cover`.

    from aquarium.tools import terrarium_draw as D
    thing = D.Thing(points, faces, uv, maps)          # maps: {"color": h x w x 3 linear, "relief": h x w metres, "rough": h x w}; uv 0..1, v down
    pic = D.draw([thing, ...], D.look(at, frm, wide, size), size, light=D.LIGHT)      # h x w x 3 bytes
    D.look(...) or any pane of panes.py ({eye, ll, lr, ul}) is the camera
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import numpy as np
from numba import njit

from aquarium.tools import scene_film as F


@dataclass
class Thing:
    points: np.ndarray                       # n x 3, metres, the world
    faces: np.ndarray
    uv: np.ndarray                           # n x 2, 0..1; v runs down the map
    maps: dict
    normals: np.ndarray | None = None        # None: worked out, shared by points at one place
    wet: float = 0.0                         # 0 dry .. 1 just out of the water: darker, and a sheen
    waterline: float | None = None           # wet below this height as well
    tint: tuple = (1.0, 1.0, 1.0)
    thin: float = 0.0                        # a leaf: how much of the light on its far side comes through
    tile: bool = False                       # its map repeats: uv may run past 1

    paint: np.ndarray | None = None          # n x 4: colour and roughness on the points themselves, times the maps

    def __post_init__(self):                 # half the memory: the maps are the greatest part of it
        for k in ("color", "relief", "rough"):
            if getattr(self.maps.get(k), "dtype", None) == np.float64:
                self.maps[k] = self.maps[k].astype(np.float32)


@dataclass
class Light:
    lamp: tuple = (.35, .88, .32)            # towards the lamp (x, y, z: z towards the glass)
    power: tuple = (6.2, 5.8, 5.0)
    soft: float = .07                        # radians: how wide the lamp is
    sky: tuple = (.48, .53, .52)             # the light from above, all round
    side: tuple = (.20, .23, .18)            # from the side (plants, walls)
    ground: tuple = (.16, .15, .11)          # from below
    back: tuple = (.022, .030, .020)         # what is seen behind everything
    expose: float = 1.0
    extra: list = field(default_factory=list)


LIGHT = Light()


def look(at, frm, wide, size):
    """A camera at `frm` looking at `at`, `wide` metres across at that distance."""
    at, frm = np.asarray(at, float), np.asarray(frm, float)
    f = at - frm
    dist = np.linalg.norm(f)
    f /= dist
    r = np.cross(f, (0, 1, 0) if abs(f[1]) < .98 else (0, 0, -1))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    tall = wide * size[1] / size[0]
    return {"eye": frm, "ll": at - r * wide / 2 - u * tall / 2, "lr": at + r * wide / 2 - u * tall / 2, "ul": at - r * wide / 2 + u * tall / 2}


@njit(cache=True, fastmath=True)
def _depth(P, Fc, R, lo, scale, n):
    """The nearest thing along one direction: an n x n picture of heights along R's third row."""
    z = np.full((n, n), -1e9)
    q = np.empty((len(P), 3))
    for i in range(len(P)):
        for k in range(3):
            q[i, k] = P[i, 0] * R[k, 0] + P[i, 1] * R[k, 1] + P[i, 2] * R[k, 2]
        q[i, 0], q[i, 1] = (q[i, 0] - lo[0]) * scale, (q[i, 1] - lo[1]) * scale
    for f in range(len(Fc)):
        a, b, c = Fc[f]
        ax, ay, bx, by, cx, cy = q[a, 0], q[a, 1], q[b, 0], q[b, 1], q[c, 0], q[c, 1]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-9:
            continue
        x0, x1 = max(int(min(ax, bx, cx)), 0), min(int(max(ax, bx, cx)) + 1, n - 1)
        y0, y1 = max(int(min(ay, by, cy)), 0), min(int(max(ay, by, cy)) + 1, n - 1)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + .5, y + .5
                u = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
                v = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
                if u < -.001 or v < -.001 or u + v > 1.001:
                    continue
                h = u * q[a, 2] + v * q[b, 2] + (1 - u - v) * q[c, 2]
                if h > z[y, x]:
                    z[y, x] = h
    return z


@njit(cache=True, fastmath=True)
def _clear(z, X, R, lo, scale, bias, out):
    """How much of the light from this direction reaches each point (four neighbours of the depth picture, weighed)."""
    n = len(z)
    for i in range(len(X)):
        gx = (X[i, 0] * R[0, 0] + X[i, 1] * R[0, 1] + X[i, 2] * R[0, 2] - lo[0]) * scale - .5
        gy = (X[i, 0] * R[1, 0] + X[i, 1] * R[1, 1] + X[i, 2] * R[1, 2] - lo[1]) * scale - .5
        h = X[i, 0] * R[2, 0] + X[i, 1] * R[2, 1] + X[i, 2] * R[2, 2] + bias
        jx, jy = int(np.floor(gx)), int(np.floor(gy))
        if jx < 0 or jy < 0 or jx > n - 2 or jy > n - 2:
            out[i] = 1.0
            continue
        fx, fy = gx - jx, gy - jy
        out[i] = ((z[jy, jx] < h) * (1 - fx) + (z[jy, jx + 1] < h) * fx) * (1 - fy) + ((z[jy + 1, jx] < h) * (1 - fx) + (z[jy + 1, jx + 1] < h) * fx) * fy


def _axes(d):
    d = np.asarray(d, float) / np.linalg.norm(d)
    a = np.cross(d, (0, 0, 1.0) if abs(d[2]) < .9 else (1.0, 0, 0))
    a /= np.linalg.norm(a)
    return np.stack([a, np.cross(d, a), d])


@njit(cache=True, fastmath=True)
def _sample(m, u, v, out):
    """A map (h, w, k) read between its points."""
    h, w, k = m.shape
    for i in range(len(u)):
        x, y = min(max(u[i] * w - .5, 0.0), w - 1.001), min(max(v[i] * h - .5, 0.0), h - 1.001)
        a, b = int(y), int(x)
        g, e = y - a, x - b
        for c in range(k):
            out[i, c] = (m[a, b, c] * (1 - e) + m[a, b + 1, c] * e) * (1 - g) + (m[a + 1, b, c] * (1 - e) + m[a + 1, b + 1, c] * e) * g


def _smaller(m, times):
    for _ in range(times):
        h, w = m.shape[0] // 2 * 2, m.shape[1] // 2 * 2
        m = (m[0:h:2, 0:w:2] + m[1:h:2, 0:w:2] + m[0:h:2, 1:w:2] + m[1:h:2, 1:w:2]) / 4
    return m


def _prepared(maps, times):
    """color, relief's two slopes (a texel), rough; made smaller first when the picture shows many texels a pixel."""
    key = ("_ready", times)
    if key not in maps:
        c = _smaller(np.asarray(maps["color"]), times)
        r = _smaller(np.asarray(maps["relief"])[..., None], times)[..., 0]
        q = _smaller(np.asarray(maps["rough"])[..., None], times)
        gv, gu = np.gradient(r)
        maps[key] = np.ascontiguousarray(np.concatenate([c, gu[..., None] * r.shape[1], gv[..., None] * r.shape[0], q], 2).astype(np.float32))
    return maps[key]


def smooth_normals(P, Fc):
    from aquarium.tools import scene_glb as G
    return G.smooth(P, Fc)


def _sky(n=44):
    """Directions spread evenly over the whole sphere, and the solid angle's share of each."""
    i = np.arange(n) + .5
    y = 1 - 2 * i / n
    a = np.pi * (1 + 5 ** .5) * i
    r = np.sqrt(1 - y * y)
    return np.stack([r * np.cos(a), y, r * np.sin(a)], 1)


def draw(things, cam, size, light=LIGHT, ss=int(os.environ.get("SCENE_FILM_SS", 2)), back=None, shadow=900, sky=44, floor=None):
    """`back`: a picture (h x w x 3, linear) behind everything, or None for the light's own. -> h x w x 3 bytes."""
    w, h = size[0] * ss, size[1] * ss
    eye, ll, right, up, toward, width, height, glass = F.frame(cam)
    zb, ids, bary = np.zeros((h, w)), np.full((h, w), -1), np.empty((h, w, 2))
    P = np.concatenate([np.asarray(t.points, float) for t in things])
    n0 = np.cumsum([0] + [len(t.points) for t in things])
    f0 = np.cumsum([0] + [len(t.faces) for t in things])
    Fc = np.ascontiguousarray(np.concatenate([np.asarray(t.faces, np.int64) + n for t, n in zip(things, n0)]))
    N = np.concatenate([smooth_normals(t.points, t.faces) if t.normals is None else t.normals for t in things])
    UV = np.concatenate([np.asarray(t.uv, float) for t in things])
    rel = eye - P
    k = rel @ toward
    hit = eye - rel * (glass / np.maximum(k, 1e-3))[:, None] - ll
    F.cover(np.ascontiguousarray(np.stack([hit @ right / width * w, (1 - hit @ up / height) * h], 1)), np.ascontiguousarray(k), Fc, 0, zb, ids, bary)
    yy, xx = np.nonzero(ids >= 0)
    face = ids[yy, xx]
    tri = Fc[face]
    b0, b1 = bary[yy, xx, 0], bary[yy, xx, 1]
    bb = np.stack([b0, b1, 1 - b0 - b1], 1)
    at = lambda A: (A[tri] * bb[:, :, None]).sum(1)      # noqa: E731
    X, n, uv = at(P), at(N), at(UV)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    view = eye - X
    dist = np.linalg.norm(view, axis=1, keepdims=True)
    view /= dist
    flat = n.copy()
    n[(n * view).sum(1) < 0] *= -1
    # the skin: colour, relief as a tilt along the surface, roughness
    e1, e2 = P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]
    d1, d2 = UV[tri[:, 1]] - UV[tri[:, 0]], UV[tri[:, 2]] - UV[tri[:, 0]]
    fn = np.cross(e1, e2)
    area = np.maximum((fn * fn).sum(1), 1e-24)[:, None]
    g1, g2 = np.cross(e2, fn) / area, np.cross(fn, e1) / area               # the two barycentric gradients on the face's plane
    gu, gv = d1[:, :1] * g1 + d2[:, :1] * g2, d1[:, 1:] * g1 + d2[:, 1:] * g2
    col, rough, wet, thin = np.empty((len(X), 3)), np.empty(len(X)), np.empty(len(X)), np.zeros(len(X))
    for i, t in enumerate(things):
        s = np.flatnonzero((face >= f0[i]) & (face < f0[i + 1]))
        if not len(s):
            continue
        texel = 1 / np.maximum(np.median(np.linalg.norm(gu[s], axis=1)) * t.maps["relief"].shape[1], 1e-9)       # metres a texel; metres a pixel:
        pixel = np.median(dist[s]) / glass * width / w
        ready = _prepared(t.maps, int(np.clip(np.floor(np.log2(max(pixel / texel, 1.0)) + .35), 0, 5)))
        o = np.empty((len(s), 6))
        at_ = uv[s] % 1 if t.tile else uv[s]
        _sample(ready, at_[:, 0], at_[:, 1], o)
        thin[s] = t.thin
        if t.paint is not None:
            o[:, [0, 1, 2, 5]] *= (np.asarray(t.paint)[tri[s] - n0[i]] * bb[s][:, :, None]).sum(1)
        col[s] = o[:, :3] * t.tint
        g = o[:, 3:4] * gu[s] + o[:, 4:5] * gv[s]
        nn = n[s] - g + n[s] * (g * n[s]).sum(1, keepdims=True)
        n[s] = nn / np.linalg.norm(nn, axis=1, keepdims=True)
        rough[s] = o[:, 5]
        wet[s] = t.wet if t.waterline is None else np.maximum(t.wet, np.clip((t.waterline + .012 - X[s, 1]) / .010, 0, 1))
    col = np.clip(col, 0, 1) * (1 - .42 * wet[:, None])
    rough = rough * (1 - wet) + np.minimum(rough, .17 + .35 * rough) * wet
    # light: from each direction what is not blocked
    rel = X + flat * np.where((flat * view).sum(1) < 0, -1, 1)[:, None] * .0012
    lo_, hi_ = P.min(0), P.max(0)
    mid, rad = (lo_ + hi_) / 2, np.linalg.norm(hi_ - lo_) / 2 * 1.02
    scale = shadow / (2 * rad)
    near = np.ascontiguousarray(rel)
    out, share = np.zeros((len(X), 3)), np.empty(len(X))
    open_ = np.zeros(len(X))

    def lit(d, n_):
        R = _axes(d)
        lo = R[:2] @ mid - rad
        z = _depth(np.ascontiguousarray(P), Fc, R, lo, shadow / (2 * rad), shadow)
        _clear(z, near, R, lo, scale, 1.6 / scale * .5 + .0006, share)
        return R[2], share
    sk, sd, gr = (np.array(c, float) for c in (light.sky, light.side, light.ground))
    dirs = _sky(sky)
    gloss = np.zeros((len(X), 3))
    alpha = np.maximum(rough, .05) ** 2
    ref = 2 * (n * view).sum(1, keepdims=True) * n - view
    tot = np.zeros(len(X))
    for d in dirs:
        r, v = lit(d, None)
        c = np.where(r[1] > 0, abs(r[1]) ** .7 * sk + (1 - abs(r[1]) ** .7) * sd, sd * (1 - abs(r[1]) ** .6) + gr * abs(r[1]) ** .6)
        cos = n @ r
        out += ((np.maximum(cos, 0) + thin * np.maximum(-cos, 0)) * v)[:, None] * c * 4 / sky
        open_ += v / sky
        lobe = np.exp((ref @ r - 1) / np.maximum(alpha * 1.1, .05))                                                  # the sky seen in a glossy skin, broadly
        gloss += (lobe * v)[:, None] * c
        tot += lobe
    gloss /= np.maximum(tot, 1e-6)[:, None]
    face_ = np.maximum((n * view).sum(1), .02)
    fres = .04 + .96 * (1 - face_) ** 5
    fres = np.where(rough > .25, .04 + (np.maximum(1 - rough, .04) - .04) * (1 - face_) ** 5, fres)
    spec = gloss * (fres * (1 - .55 * rough))[:, None]
    A = _axes(light.lamp)
    rng = np.random.default_rng(3)
    for lampdir, power, m in [(light.lamp, light.power, 7), *[(d, p, 3) for d, p in light.extra]]:
        A = _axes(lampdir)
        for j in range(m):
            a, q = 2 * np.pi * (j + rng.uniform(0, .5)) / m, light.soft * np.sqrt((j + .5) / m)
            r, v = lit(A[2] + q * (np.cos(a) * A[0] + np.sin(a) * A[1]), None)
            cos = np.maximum(n @ r, 0)
            hv = view + r
            hv /= np.linalg.norm(hv, axis=1, keepdims=True)
            nh = np.maximum((n * hv).sum(1), 0)
            D_ = alpha ** 2 / (np.pi * ((nh * nh) * (alpha ** 2 - 1) + 1) ** 2)
            kk = alpha / 2 + .04
            G_ = 1 / (4 * (face_ * (1 - kk) + kk) * (cos * (1 - kk) + kk))
            fl = .04 + .96 * (1 - np.maximum((hv * r).sum(1), 0)) ** 5
            c = np.array(power, float) / m
            out += ((cos + thin * np.maximum(-(n @ r), 0)) * v)[:, None] * c / np.pi * 1.0
            spec += (np.minimum(D_ * G_ * fl, 12) * cos * v)[:, None] * c / 1.0 * .32
    pic = np.empty((h, w, 3))
    pic[:] = np.array(light.back) if back is None else np.repeat(np.repeat(back, ss, 0), ss, 1)
    pic[yy, xx] = (col * out * (1 - fres[:, None] * .5) + spec) * light.expose
    pic = pic.reshape(size[1], ss, size[0], ss, 3)
    pic = tone(pic).mean((1, 3))
    return (255 * np.clip(pic, 0, 1) ** (1 / 2.2) + .5).astype(np.uint8)


def tone(c):
    """A camera's shoulder: the bright end rolls off."""
    return np.where(c < .5, c, .5 + .5 * (1 - np.exp(-(np.maximum(c, .5) - .5) / .5)))


# ---------------------------------------------------------------------------------------------------------------- noise, for the maps

def noise(shape, size, rng, wrap=(False, False)):
    """Smooth noise, mean 0, spread 1, about `size` = (down, across) texels a change."""
    if np.isscalar(size):
        size = (size, size)
    small = [max(int(np.ceil(s / max(z, 1.0) * 2)) + 6, 8) for s, z in zip(shape, size)]          # drawn coarse, read between: any size costs the same
    from scipy.ndimage import gaussian_filter, map_coordinates
    a = gaussian_filter(rng.normal(0, 1, small), 1.0, mode=["wrap" if q else "reflect" for q in wrap])
    ax = []
    for s, m, q in zip(shape, small, wrap):
        t = (np.arange(s) + .5) / s
        ax.append(t * m if q else 2 + t * (m - 5))
    if any(wrap):
        a = np.pad(a, 4, mode="wrap")
        ax = [x + 4 for x in ax]
    out = map_coordinates(a, np.meshgrid(*ax, indexing="ij"), order=1 if min(size) < 3 else 3, mode="nearest")
    return ((out - out.mean()) / max(out.std(), 1e-9)).astype(np.float32)


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    """From a to b by t. Colours are (..., 3); a share without a colour axis is given one."""
    a, b, t = np.asarray(a, np.float32), np.asarray(b, np.float32), np.asarray(t, np.float32)
    if t.ndim and t.shape[-1] not in (1, 3) and any(q.ndim and q.shape[-1] == 3 for q in (a, b)):
        t = t[..., None]
    return a * (1 - t) + b * t


def beside(rows, out, height=520, titles=None, wide=None):
    """Pictures side by side in rows, each row to one height (arrays or files; a file may be (file, (x0, y0, x1, y1) as shares)); a title over each row."""
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    made = []
    for r, row in enumerate(rows):
        ims = []
        for a in row:
            if isinstance(a, tuple):
                im = Image.open(a[0]).convert("RGB")
                im = im.crop([int(c * n) for c, n in zip(a[1], im.size * 2)])
            else:
                im = Image.fromarray(a) if isinstance(a, np.ndarray) else Image.open(a).convert("RGB")
            hh = height[r] if isinstance(height, (list, tuple)) else height
            ims.append(im.resize((round(im.width * hh / im.height), hh), Image.LANCZOS))
        made.append(ims)
    W = max(sum(i.width + 6 for i in row) for row in made)
    H = sum(row[0].height + 30 for row in made)
    im, y = Image.new("RGB", (W, H), (16, 16, 16)), 0
    dr = ImageDraw.Draw(im)
    for r, row in enumerate(made):
        dr.text((6, y + 5), (titles or [""] * len(made))[r], fill=(230, 220, 170), font=font)
        x = 0
        for i in row:
            im.paste(i, (x, y + 28))
            x += i.width + 6
        y += row[0].height + 30
    if wide and im.width > wide:
        im = im.resize((wide, round(im.height * wide / im.width)), Image.LANCZOS)
    im.save(out, quality=90)
    return im.size
