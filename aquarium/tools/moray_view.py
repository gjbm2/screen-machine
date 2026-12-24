"""The moray in its holes, drawn on the processor from the built reef's own meshes and the shader's own movement: to judge both before Unreal
is asked. ``Scene`` is one window, or a part of it, once; ``draw`` puts the animal in, from the numbers of a STATE record."""
from __future__ import annotations

import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

from aquarium.service import protocol as P
from aquarium.service.world.moray import FRONT_M
from aquarium.tools import moray_shape as M
from aquarium.tools.assets_gltf import srgb_to_linear
from aquarium.tools.reef_near import BIG, SKY, SUN, Lens, Near, Shot, Solid, Sunlight, _raster, picture, water, window_view


class Body:
    def __init__(self, glb: Path):
        b = Path(glb).read_bytes()
        n = struct.unpack("<I", b[12:16])[0]
        js, blob = json.loads(b[20:20 + n]), b[28 + n:]

        def acc(i, t, c):
            a = js["accessors"][i]; v = js["bufferViews"][a["bufferView"]]
            return np.frombuffer(blob, t, a["count"] * c, v["byteOffset"]).reshape(-1, c)
        p = js["meshes"][0]["primitives"][0]; at = p["attributes"]
        v, nrm = acc(at["POSITION"], "<f4", 3), acc(at["NORMAL"], "<f4", 3)
        # glTF's nose -Z, back +Y, right +X -> Unreal's own axes: x nose, y right, z back; a hundred long
        turn = lambda q: np.stack([-q[:, 2], q[:, 0], q[:, 1]], -1)         # noqa: E731
        self.v, self.n = turn(v) * 100.0, turn(nrm)
        self.f = acc(p["indices"], "<u4", 1).reshape(-1, 3).astype(np.int32)
        self.uv, col = acc(at["TEXCOORD_0"], "<f4", 2), acc(at["COLOR_0"], "u1", 4) / 255.0
        self.jaw, self.eye = col[:, 0], col[:, 2]
        self.tex = []
        for i in js["images"]:
            w = js["bufferViews"][i["bufferView"]]
            self.tex.append(np.asarray(Image.open(io.BytesIO(blob[w["byteOffset"]:w["byteOffset"] + w["byteLength"]])).convert("RGB"), float) / 255)
        self.tex[0] = srgb_to_linear(self.tex[0])

    def look(self, k, uv):
        t = self.tex[k]; h, w = t.shape[:2]
        x, y = uv[:, 0] * w - 0.5, uv[:, 1] * h - 0.5
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        a, b = (x - i)[:, None], (y - j)[:, None]
        g = lambda jj, ii: t[np.clip(jj, 0, h - 1), np.clip(ii, 0, w - 1)]     # noqa: E731
        return (g(j, i) * (1 - a) + g(j, i + 1) * a) * (1 - b) + (g(j + 1, i) * (1 - a) + g(j + 1, i + 1) * a) * b

    def posed(self, rec):
        """(vertices, normals, how far before the lip in m) in the world, for one STATE record."""
        p, spin, hole = M.pose(self.v, self.jaw, **M.from_record(rec))
        n = M.turn(self.n, spin)
        x, y, z, w = np.asarray(rec["q"], float) / 32767
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        cm = p @ R.T * FRONT_M + np.asarray(rec["p"], float)
        return cm @ P.C / 100, (n @ R.T) @ P.C, hole * FRONT_M / 100


class Scene:
    def __init__(self, near: Near, solid: Solid, sun: Sunlight, screen: str, crop, width: int, over: int = 2):
        view = window_view(screen, crop)
        aspect = np.linalg.norm(view["ul"] - view["ll"]) / np.linalg.norm(view["lr"] - view["ll"])
        self.size, self.over = (width, int(round(width * aspect / 2)) * 2), over
        self.near, self.sun, self.solid = near, sun, solid
        lens = Lens(view, self.size)
        keep = near.things
        inside = []
        for t in keep:                                      # only what the crop can show
            lo, hi = t[1].min(0), t[1].max(0)
            c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            xy, z = lens.project(c)
            if (z < 0.1).any() or ((xy[:, 0].max() > 0) & (xy[:, 0].min() < self.size[0]) & (xy[:, 1].max() > 0) & (xy[:, 1].min() < self.size[1])):
                inside.append(t)
        near.things = inside
        self.shot = Shot(near, solid, sun, view, (self.size[0] * over, self.size[1] * over))
        near.things = keep
        self.lens = self.shot.lens

    def plain(self):
        return self.finish(self.shot.rgb)

    def finish(self, rgb, gain=1.5):
        o, (w, h) = self.over, self.size
        return picture(rgb.reshape(h, o, w, o, 3).mean((1, 3)), gain)

    def draw(self, body: Body, rec, dark: float = 0.12):
        if rec["flags"] & P.HIDDEN:
            return self.shot.rgb, 0
        v, n, before = body.posed(rec)
        xy, z = self.lens.project(v)
        H, W = self.shot.z.shape
        depth = np.minimum(self.shot.z, BIG).copy()
        face, bary = np.full((H, W), -1, np.int32), np.zeros((H, W, 2))
        _raster(xy, z, body.f, 0, depth, face, bary)
        m = face >= 0
        rgb = self.shot.rgb.copy()
        if not m.any():
            return rgb, 0
        t, u = body.f[face[m]], bary[m]
        u = np.c_[u, 1 - u.sum(1)]
        mix = lambda a: (a[t] * (u[:, :, None] if a.ndim > 1 else u)).sum(1)       # noqa: E731
        p, nn, uv, s, eye = mix(v), mix(n), mix(body.uv), mix(before), mix(body.eye)
        nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        # tangents from the triangles
        a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
        ua, ub, uc = body.uv[t[:, 0]], body.uv[t[:, 1]], body.uv[t[:, 2]]
        d1, d2, e1, e2 = b - a, c - a, ub - ua, uc - ua
        det = e1[:, 0] * e2[:, 1] - e2[:, 0] * e1[:, 1]
        det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]
        T, B = (d1 * e2[:, 1:2] - d2 * e1[:, 1:2]) / det, -(d2 * e1[:, 0:1] - d1 * e2[:, 0:1]) / det
        T = T - nn * (T * nn).sum(1, keepdims=True)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
        B = B - nn * (B * nn).sum(1, keepdims=True); B /= np.maximum(np.linalg.norm(B, axis=1, keepdims=True), 1e-12)
        look = self.lens.e - p
        look /= np.linalg.norm(look, axis=1, keepdims=True)
        tn = body.look(1, uv) * 2 - 1
        nm = T * tn[:, :1] + B * tn[:, 1:2] + nn * tn[:, 2:]
        nm /= np.linalg.norm(nm, axis=1, keepdims=True)
        flip = (nn * look).sum(1) < -0.05
        nm = np.where(flip[:, None], -nm, nm)
        col = body.look(0, uv)
        # its own shadow on itself
        own = np.full(self.sun.depth.shape, BIG)
        self.sun.add(v, body.f, own)
        open_ = self.solid.openness(p + nm * 0.01, rays=32)
        lit = np.minimum(self.sun.lit(p + nm * 0.004), self.sun.lit(p + nm * 0.004, own, 0.006))
        sun = np.clip(nm @ self.sun.s, 0, 1) * lit
        up = 0.55 + 0.45 * nm[:, 1]
        out = col * (SUN * sun[:, None] + SKY * (open_ ** 1.3 * up)[:, None])
        half = look + self.sun.s; half /= np.linalg.norm(half, axis=1, keepdims=True)
        shine = np.clip((nm * half).sum(1), 0, 1)
        wet = eye > 0.5
        out += (np.where(wet, 1.8 * shine ** 260, 0.10 * shine ** 34) * lit)[:, None] * SUN
        graze = (1 - np.clip((nm * look).sum(1), 0, 1)) ** 4
        out += (graze * open_ * np.where(wet, 0.35, 0.05))[:, None] * SKY
        k = np.clip((s + 0.06) / 0.09, 0, 1); k = k * k * (3 - 2 * k)
        out *= (dark + (1 - dark) * k)[:, None]             # the dark of the hole, as the material has it
        rgb[m] = water(out, depth[m] - self.lens.d)
        self.last = dict(mask=m, before=s, p=p)
        return rgb, int(m.sum()) // self.over ** 2


def cached(folder: Path, side: str):
    """What out/view1.py left: the near reef, its grid and the sun's picture of it."""
    import pickle
    near = pickle.load(open(folder / f"near_{side}.pkl", "rb"))
    solid, sun = Solid.__new__(Solid), Sunlight.__new__(Sunlight)
    q = np.load(folder / f"solid_{side}.npz")
    solid.dist, solid.lo, solid.h = q["dist"], q["lo"], float(q["h"])
    s = near.sun / np.linalg.norm(near.sun)
    a = np.cross(s, [0, 0, 1.0]); a /= np.linalg.norm(a)
    sun.s, sun.a, sun.b, sun.cell = s, a, np.cross(s, a), 0.004
    c = np.array([[x, y, z] for x in (near.lo[0], near.hi[0]) for y in (near.lo[1], near.hi[1]) for z in (near.lo[2], near.hi[2])])
    sun.u0, sun.v0, sun.far = (c @ sun.a).min(), (c @ sun.b).min(), (c @ s).max() + 1.0
    sun.depth = np.load(folder / f"sun_{side}.npz")["depth"].astype(float)
    sun.depth[sun.depth > 1e8] = BIG
    return near, solid, sun


def record(hole, out=None, **channels) -> np.void:
    """One record for a still: the animal in ``hole`` (a dict of moray.json) with its channels set by hand."""
    from aquarium.service.world import moray as W
    m = W.Moray([hole], 1)
    m.x[:] = [0.0] * 8
    m.x[W.OUT] = m.h.rest if out is None else out
    m.x[W.GAPE] = 0.06
    for k, v in channels.items():
        if k == "beat":
            m.beat = v
        else:
            m.x[getattr(W, k.upper())] = v
    m._place()
    return m.groups(0)[0][2][0]
