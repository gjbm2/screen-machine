"""The built reef near the glass as the engine draws it, on the processor: its own meshes, as triangles in world metres.

The animals' distance grid is 12.5 cm to a cell, which is no use for a hole that a hand would fill. This reads the meshes that reef.json
names, and gives: ``Solid`` (what is rock or coral, a centimetre at a time) and ``Shot`` (a picture through a real window, or a part of
one, with sun, shadow and the dark of a hole). For tools only: the service has no meshes.
"""
from __future__ import annotations

import json
import math
import struct
from functools import lru_cache
from pathlib import Path

import numba as nb
import numpy as np

from aquarium.service import protocol as P
from aquarium.tools.common import assets, workspace

BIG = 1e9
fast = nb.njit(cache=True, fastmath=False)


@lru_cache(maxsize=None)
def read(asset: str):
    """(vertices, faces, vertex colours 0..1 or None) of a glb, all its primitives."""
    b = (assets() / asset).read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    js, blob = json.loads(b[20:20 + n]), b[28 + n:]

    def acc(i):
        a = js["accessors"][i]
        v = js["bufferViews"][a["bufferView"]]
        c = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        t = np.dtype({5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]])
        q = np.ndarray((a["count"], c), t, blob, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride", t.itemsize * c), t.itemsize))
        return q / float(np.iinfo(t).max) if a.get("normalized") else q
    vs, fs, cs, at = [], [], [], 0
    for m in js["meshes"]:
        for p in m["primitives"]:
            v = acc(p["attributes"]["POSITION"]).astype(np.float32)
            vs.append(v); fs.append(acc(p["indices"])[:, 0].reshape(-1, 3).astype(np.int64) + at)
            cs.append(acc(p["attributes"]["COLOR_0"]).astype(np.float32)[:, :3] if "COLOR_0" in p["attributes"] else np.ones((len(v), 3), np.float32))
            at += len(v)
    return np.concatenate(vs), np.concatenate(fs), np.concatenate(cs)


def pose(o: dict) -> tuple[np.ndarray, np.ndarray]:
    """(3x3 with the scale in it, place) that take an object's mesh to world metres."""
    u = o["unreal"]
    r, p, y = (math.radians(u["rotator_deg"][k]) for k in ("roll", "pitch", "yaw"))
    sr, cr, sp, cp, sy, cy = math.sin(r), math.cos(r), math.sin(p), math.cos(p), math.sin(y), math.cos(y)
    R = np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
                  [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T
    x, yy, z = (v / 100 for v in u["location_cm"])
    return P.C.T @ R @ P.C * u["scale"], np.array([yy, z, -x])


class Near:
    """What stands within a box: [(name, vertices, faces, colour of each vertex, kind)]. Corals keep the colour the layout gave them."""

    def __init__(self, lo, hi, scene: Path | None = None):
        made = json.loads(((scene or workspace() / "scene") / "reef.json").read_text())
        self.lo, self.hi = np.array(lo, float), np.array(hi, float)
        self.sun = np.array(made["sun"]["to_sun"], float)
        self.things = []
        for k, o in enumerate(made["objects"]):
            M, at = pose(o)
            if o["role"] not in ("rock", "sand"):
                r = o.get("radius", 0.2) + o.get("height", 0.2)
                if (at + r < self.lo).any() or (at - r > self.hi).any():
                    continue
            v, f, c = read(o["asset"])
            w = v @ M.T + at
            if (w.max(0) < self.lo).any() or (w.min(0) > self.hi).any():
                continue
            if o["role"] in ("rock", "sand"):
                inside = ((w > self.lo - 0.1) & (w < self.hi + 0.1)).all(1)
                f = f[inside[f].any(1)]
            if not len(f):
                continue
            if o["role"] == "rock":
                col = np.array([0.105, 0.085, 0.060]) * (0.75 + 0.5 * c[:, :1]) + np.array([0.12, 0.03, 0.05]) * c[:, 1:2] * 0.6
            elif o["role"] == "sand":
                col = np.full((len(v), 3), (0.52, 0.45, 0.34)) * (0.8 + 0.3 * c[:, :1])
            else:
                col = np.array(o.get("tint", (0.2, 0.16, 0.1))) * (1 - 0.5 * c[:, 1:2]) + np.array(o.get("accent", (0.3, 0.25, 0.2))) * 0.5 * c[:, 1:2]
            self.things.append((f"{k}:{o['asset']}", w.astype(np.float32), f.astype(np.int32), col.astype(np.float32), o["role"]))


# ---------------------------------------------------------------------------------------------------- what is solid

@fast
def _mark(v, f, lo, h, grid):
    nx, ny, nz = grid.shape
    for t in range(len(f)):
        a, b, c = v[f[t, 0]], v[f[t, 1]], v[f[t, 2]]
        e = 0.0
        for k in range(3):
            e = max(e, abs(a[k] - b[k]), abs(b[k] - c[k]), abs(c[k] - a[k]))
        n = max(1, int(math.ceil(e / (0.55 * h))))
        if n > 400:
            n = 400
        for i in range(n + 1):
            for j in range(n + 1 - i):
                p, q = i / n, j / n
                r = 1 - p - q
                x = int((a[0] * r + b[0] * p + c[0] * q - lo[0]) / h)
                y = int((a[1] * r + b[1] * p + c[1] * q - lo[1]) / h)
                z = int((a[2] * r + b[2] * p + c[2] * q - lo[2]) / h)
                if 0 <= x < nx and 0 <= y < ny and 0 <= z < nz:
                    grid[x, y, z] = True


class Solid:
    """Metres to the nearest rock or coral, on a fine grid; inside the rock it is the distance out of its skin, so ask ``free``."""

    def __init__(self, near: Near, h: float = 0.0125, skip=("fish",)):
        from scipy import ndimage
        self.h, self.lo = h, near.lo
        n = np.ceil((near.hi - near.lo) / h).astype(int)
        g = np.zeros(n, bool)
        for _, v, f, _, role in near.things:
            _mark(v, f, self.lo, h, g)
        self.dist = (ndimage.distance_transform_edt(~g) * h - 0.5 * h).astype(np.float32)
        self.skin = g

    def index(self, p):
        return tuple(np.clip(((np.asarray(p, float) - self.lo) / self.h).astype(int), 0, np.array(self.dist.shape) - 1).T)

    def at(self, p) -> np.ndarray:
        return self.dist[self.index(p)]

    def centre(self, idx) -> np.ndarray:
        return self.lo + (np.asarray(idx, float) + 0.5) * self.h

    def openness(self, p, reach: float = 0.6, rays: int = 48) -> np.ndarray:
        """0 shut in .. 1 open: the share of the light from above and the sides that gets to p."""
        p = np.atleast_2d(np.asarray(p, float))
        return _open(p, self.dist, self.lo, self.h, reach, _fan(rays))


def _fan(n):
    """Directions over the upper hemisphere and a little below, evenly."""
    k = np.arange(n) + 0.5
    y, a = 1 - 1.25 * k / n, math.pi * (1 + 5 ** 0.5) * k
    r = np.sqrt(np.maximum(1 - y * y, 0))
    return np.stack([r * np.cos(a), y, r * np.sin(a)], 1)


@nb.njit(cache=True)
def _open(p, dist, lo, h, reach, fan):
    out = np.zeros(len(p))
    nx, ny, nz = dist.shape
    for i in range(len(p)):
        tot = 0.0
        for d in fan:
            t, light, w = 1.8 * h, 1.0, 0.35 + max(d[1], 0.0)
            tot += w
            while t < reach:
                x, y, z = int((p[i, 0] + d[0] * t - lo[0]) / h), int((p[i, 1] + d[1] * t - lo[1]) / h), int((p[i, 2] + d[2] * t - lo[2]) / h)
                if not (0 <= x < nx and 0 <= y < ny and 0 <= z < nz):
                    break
                q = dist[x, y, z]
                if q <= 0.5 * h:
                    light = 0.0
                    break
                light = min(light, 5.0 * q / t)
                t += max(0.8 * q, h)
            out[i] += w * light
        out[i] /= tot
    return out


# ---------------------------------------------------------------------------------------------------- a picture

@fast
def _raster(xy, z, f, first, depth, face, bary):
    """Perspective-right depths: z is linear in 1/z on the screen."""
    h, w = depth.shape
    for t in range(len(f)):
        a, b, c = f[t]
        if z[a] < 0.05 or z[b] < 0.05 or z[c] < 0.05:
            continue
        ax, ay, bx, by, cx, cy = xy[a, 0], xy[a, 1], xy[b, 0], xy[b, 1], xy[c, 0], xy[c, 1]
        x0, x1 = max(0, int(math.floor(min(ax, bx, cx)))), min(w - 1, int(math.ceil(max(ax, bx, cx))))
        y0, y1 = max(0, int(math.floor(min(ay, by, cy)))), min(h - 1, int(math.ceil(max(ay, by, cy))))
        if x0 > x1 or y0 > y1:
            continue
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 1e-12:
            continue
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + 0.5, y + 0.5
                u = ((bx - px) * (cy - py) - (cx - px) * (by - py)) / area
                v = ((cx - px) * (ay - py) - (ax - px) * (cy - py)) / area
                s = 1 - u - v
                if u < -1e-9 or v < -1e-9 or s < -1e-9:
                    continue
                iz = u / z[a] + v / z[b] + s / z[c]
                d = 1 / iz
                if d < depth[y, x]:
                    depth[y, x], face[y, x] = d, first + t
                    bary[y, x, 0], bary[y, x, 1] = u / z[a] * d, v / z[b] * d


def window_view(screen: str, crop=None) -> dict:
    """views.py's window, or the part x, y, w, h (0..1 from its upper left corner) of it."""
    from aquarium.service.views import windows
    v = {k: np.array(x, float) for k, x in windows()[screen].items()}
    if crop:
        cx, cy, cw, ch = crop
        ll, X, Y = v["ll"], v["lr"] - v["ll"], v["ul"] - v["ll"]
        o = ll + cx * X + (1 - cy - ch) * Y
        v.update(ll=o, lr=o + cw * X, ul=o + ch * Y)
    return v


class Lens:
    """From world metres to a picture's pixels and metres from the eye along the view."""

    def __init__(self, view, size):
        e, ll, lr, ul = (np.array(view[k], float) for k in ("eye", "ll", "lr", "ul"))
        self.e, self.size, self.ll, self.x, self.y = e, size, ll, lr - ll, ul - ll
        self.n = np.cross(self.x, self.y); self.n /= np.linalg.norm(self.n)
        self.d = (e - ll) @ self.n                              # eye to glass

    def project(self, p):
        r = np.asarray(p, float) - self.e
        z = -(r @ self.n)
        hit = r * (self.d / np.where(np.abs(z) < 1e-4, 1e-4, z))[..., None] + self.e - self.ll
        return np.stack([hit @ self.x / (self.x @ self.x) * self.size[0], (1 - hit @ self.y / (self.y @ self.y)) * self.size[1]], -1), z

    def world(self, x, y, z):
        u, v = x / self.size[0], 1 - y / self.size[1]
        r = self.ll + u[..., None] * self.x + v[..., None] * self.y - self.e
        return self.e + r * (z / self.d)[..., None]


class Sunlight:
    """What the sun reaches: a depth picture from it, straight along its light."""

    def __init__(self, near: Near, cell: float = 0.004):
        s = near.sun / np.linalg.norm(near.sun)
        a = np.cross(s, [0, 0, 1.0]); a /= np.linalg.norm(a)
        self.s, self.a, self.b, self.cell = s, a, np.cross(s, a), cell
        c = np.array([[x, y, z] for x in (near.lo[0], near.hi[0]) for y in (near.lo[1], near.hi[1]) for z in (near.lo[2], near.hi[2])])
        self.u0, self.v0 = (c @ self.a).min(), (c @ self.b).min()
        self.far = (c @ s).max() + 1.0
        w, h = int(((c @ self.a).max() - self.u0) / cell) + 2, int(((c @ self.b).max() - self.v0) / cell) + 2
        self.depth = np.full((h, w), BIG)
        for _, v, f, _, _ in near.things:
            self.add(v, f, self.depth)

    def add(self, v, f, into):
        q = np.stack([(v @ self.a - self.u0) / self.cell, (v @ self.b - self.v0) / self.cell], -1)
        # the rasteriser takes perspective depths; far away and near level, 1/z is as good as straight
        _raster(q, 1000.0 + self.far - v @ self.s, f, 0, into, np.zeros(into.shape, np.int32), np.zeros(into.shape + (2,)))

    def lit(self, p, depth=None, bias: float = 0.008):
        depth = self.depth if depth is None else depth
        x, y, z = (p @ self.a - self.u0) / self.cell - 0.5, (p @ self.b - self.v0) / self.cell - 0.5, 1000.0 + self.far - p @ self.s
        out = np.zeros(z.shape)
        for dx in (-1, 0, 1, 2):
            for dy in (-1, 0, 1, 2):
                i, j = np.clip((y + dy).astype(int), 0, depth.shape[0] - 1), np.clip((x + dx).astype(int), 0, depth.shape[1] - 1)
                out += z < depth[i, j] + bias
        return out / 16


SUN, SKY = np.array([1.0, 0.97, 0.90]) * 2.6, np.array([0.45, 0.72, 0.95]) * 0.85
ABSORB, HAZE = np.array([0.29, 0.105, 0.08]), np.array([0.013, 0.17, 0.42])


def water(col, depth_m):
    """The way from a thing to the glass: its colour lost, the water's own light gained."""
    k = np.exp(-ABSORB * np.maximum(depth_m, 0)[..., None])
    return col * k + HAZE * (1 - k)


class Shot:
    """The reef through a window, once; then things put into it."""

    def __init__(self, near: Near, solid: Solid, sun: Sunlight, view: dict, size):
        self.lens, self.sun, self.solid = Lens(view, size), sun, solid
        W, H = size
        self.z = np.full((H, W), BIG)
        face, bary = np.full((H, W), -1, np.int32), np.zeros((H, W, 2))
        first, table = 0, []
        for name, v, f, c, role in near.things:
            xy, z = self.lens.project(v)
            _raster(xy, z, f, first, self.z, face, bary)
            table.append((first, first + len(f), v, f, c, name))
            first += len(f)
        self.table = table
        rgb = np.tile(HAZE, (H, W, 1)) * 1.0
        hit = face >= 0
        n_all, p_all, c_all = np.zeros((H, W, 3)), np.zeros((H, W, 3)), np.zeros((H, W, 3))
        self.who = np.full((H, W), -1, np.int32)
        for k, (a, b, v, f, c, _) in enumerate(table):
            m = hit & (face >= a) & (face < b)
            if not m.any():
                continue
            t = f[face[m] - a]
            u = bary[m]
            u = np.c_[u, 1 - u.sum(1)]
            n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
            n_all[m] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)
            p_all[m] = (v[t] * u[:, :, None]).sum(1)
            c_all[m] = (c[t] * u[:, :, None]).sum(1)
            self.who[m] = k
        eye = self.lens.e
        n, p, c = n_all[hit], p_all[hit], c_all[hit]
        n = np.where(((eye - p) * n).sum(1)[:, None] < 0, -n, n)
        self.open = np.ones((H, W))
        self.open[hit] = solid.openness(p + n * 0.012, rays=32)
        rgb[hit] = self.light(p, n, c, self.open[hit])
        rgb[hit] = water(rgb[hit], self.z[hit] - self.lens.d)
        self.rgb = rgb

    def light(self, p, n, c, open_, extra=None):
        lit = self.sun.lit(p + n * 0.006)
        if extra is not None:
            lit = np.minimum(lit, self.sun.lit(p + n * 0.006, extra))
        s = np.clip(n @ self.sun.s, 0, 1) * lit
        up = 0.55 + 0.45 * n[:, 1]
        return c * (SUN * s[:, None] + SKY * (open_ ** 1.3 * up)[:, None])

    def name(self, x: int, y: int) -> str:
        k = self.who[y, x]
        return self.table[k][5] if k >= 0 else "water"


def picture(rgb, gain: float = 1.5) -> np.ndarray:
    from aquarium.tools.assets_gltf import linear_to_srgb
    a = rgb * gain
    a = a * (1 + a / 6.0) / (1 + a)                             # a soft shoulder, so that nothing clips
    return (np.clip(linear_to_srgb(np.clip(a, 0, 1)), 0, 1) * 255 + 0.5).astype(np.uint8)
