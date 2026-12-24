"""Look at the hawkfish on the processor: the model by itself, or the simulation, sitting on the corals' own meshes with the fish shader's own bends.

    python -m aquarium.tools.hawkfish_film model OUT.png GLB [yaw,pitch,zoom ...]
    python -m aquarium.tools.hawkfish_film world OUT.png|OUT.mp4 GLB SCENE --fish 0 --at 5 --every 0.5 --frames 12 [--wide 0.34] [--event shark@8] [--seed 1]

A rasteriser with a sun, its shadow and a sky: for shape, contact and movement, not for the light of the tank.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import struct
import subprocess
from pathlib import Path

import numba
import numpy as np
from PIL import Image

SUN = np.array([-0.35, 0.88, 0.32]) / np.linalg.norm([-0.35, 0.88, 0.32])
WAVE = 0.025, -0.065, 0.14, 1 / 0.93


def bounds(path):
    """(least, most) of a GLB's positions, from its head alone."""
    with open(path, "rb") as f:
        n = struct.unpack("<I", f.read(16)[12:16])[0]
        doc = json.loads(f.read(4 + n)[4:])
    q = [doc["accessors"][p["attributes"]["POSITION"]] for m in doc["meshes"] for p in m["primitives"]]
    return np.min([a["min"] for a in q], 0), np.max([a["max"] for a in q], 0)


def load(path, pictures=True):
    """positions, normals, uv, colours, faces, base, normal map (linear) of a GLB."""
    b = Path(path).read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    doc, blob = json.loads(b[20:20 + n]), b[28 + n:]
    p = doc["meshes"][0]["primitives"][0]

    def get(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        t = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]]
        w = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        size = np.dtype(t).itemsize
        q = np.ndarray((a["count"], w), t, blob, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride", size * w), size)).copy()
        return q / {"u1": 255.0, "<u2": 65535.0}[t] if a.get("normalized") else q

    def picture(i):
        v = doc["bufferViews"][doc["images"][i]["bufferView"]]
        o = v.get("byteOffset", 0)
        return np.asarray(Image.open(io.BytesIO(blob[o:o + v["byteLength"]])).convert("RGB"), np.float32) / 255
    at = p["attributes"]
    m = dict(v=get(at["POSITION"]).astype(float), n=get(at["NORMAL"]).astype(float), f=get(p["indices"]).reshape(-1, 3).astype(np.int64))
    m["uv"] = get(at["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in at else np.zeros((len(m["v"]), 2))
    m["c"] = get(at["COLOR_0"])[:, :3].astype(float) if "COLOR_0" in at else np.ones((len(m["v"]), 3))
    if not pictures:
        return m
    mat = doc["materials"][p.get("material", 0)] if doc.get("materials") else {}
    tex = lambda q: picture(doc["textures"][q["index"]]["source"]) if q else None            # noqa: E731
    m["base"] = tex(mat.get("pbrMetallicRoughness", {}).get("baseColorTexture"))
    m["map"] = tex(mat.get("normalTexture"))
    return m


@numba.njit(cache=True)
def _fill(P, F, depth, face, bary):
    """z-buffer: P (n, 3) pixels and depth."""
    h, w = depth.shape
    for t in range(len(F)):
        a, b, c = P[F[t, 0]], P[F[t, 1]], P[F[t, 2]]
        if min(a[2], b[2], c[2]) < 0.05:
            continue
        x0, x1 = max(int(math.floor(min(a[0], b[0], c[0]))), 0), min(int(math.ceil(max(a[0], b[0], c[0]))), w - 1)
        y0, y1 = max(int(math.floor(min(a[1], b[1], c[1]))), 0), min(int(math.ceil(max(a[1], b[1], c[1]))), h - 1)
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if area == 0:
            continue
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                u = ((b[0] - x) * (c[1] - y) - (b[1] - y) * (c[0] - x)) / area
                v = ((c[0] - x) * (a[1] - y) - (c[1] - y) * (a[0] - x)) / area
                q = 1 - u - v
                if u < 0 or v < 0 or q < 0:
                    continue
                z = 1 / (u / a[2] + v / b[2] + q / c[2])
                if z < depth[y, x]:
                    depth[y, x], face[y, x] = z, t
                    bary[y, x, 0], bary[y, x, 1], bary[y, x, 2] = u * z / a[2], v * z / b[2], q * z / c[2]


class Eye:
    def __init__(self, eye, at, wide, w, h, up=(0, 1, 0)):
        self.e, self.w, self.h = np.asarray(eye, float), w, h
        f = np.asarray(at, float) - self.e
        self.far = np.linalg.norm(f)
        f /= self.far
        r = np.cross(f, up); r /= np.linalg.norm(r)
        self.R, self.k = np.stack([r, np.cross(r, f), f]), w * self.far / wide

    def __call__(self, p):
        q = (p - self.e) @ self.R.T
        z = np.maximum(q[:, 2], 1e-3)
        return np.stack([self.w / 2 + self.k * q[:, 0] / z, self.h / 2 - self.k * q[:, 1] / z, q[:, 2]], 1)


class Stage:
    """A camera on something that stands still, drawn once; then the fish over it, with its shadow, as often as wanted."""

    def __init__(self, still, eye: Eye, around, haze=(0.05, 0.22, 0.36), per_m=0.10, over=2, shadow=1000):
        self.eye, self.haze, self.per_m, self.over, self.side = eye, np.asarray(haze), per_m, over, shadow
        self.big = Eye.__new__(Eye)
        self.big.__dict__.update(eye.__dict__, w=eye.w * over, h=eye.h * over, k=eye.k * over)
        self.a = np.cross(SUN, [1, 0, 0]); self.a /= np.linalg.norm(self.a); self.b = np.cross(SUN, self.a)
        self.mid, self.wide = np.asarray(around, float), eye.far * eye.w / eye.k * 1.5
        self.lit = np.full((shadow, shadow), 1e9)
        self.depth = np.full((self.big.h, self.big.w), 1e9)
        self.img = np.empty((self.big.h, self.big.w, 3))
        self.img[:] = self.haze * np.linspace(1.25, .75, self.big.h)[:, None, None]
        self.g = None
        for m in still:
            self._light(m, self.lit)
            self.g = self._cover(m, self.depth)
            y, x, p, n, c, shine = self.g
            self.img[y, x] = self._shade(p, n, c, shine, self.lit, self.depth[y, x])

    def _flat(self, p):
        q = p - self.mid
        return np.stack([self.side * (.5 + q @ self.a / self.wide), self.side * (.5 + q @ self.b / self.wide), 50 - q @ SUN], 1)

    def _light(self, m, lit):
        _fill(self._flat(m["v"]), m["f"], lit, np.zeros(lit.shape, np.int64), np.zeros((*lit.shape, 3)))

    def _cover(self, m, depth):
        """Pixels that m is in front in: y, x, place, normal, colour, shine."""
        big, eye = self.big, self.eye
        face, bary = np.full((big.h, big.w), -1), np.zeros((big.h, big.w, 3))
        _fill(big(m["v"]), m["f"], depth, face, bary)
        y, x = np.nonzero(face >= 0)
        f, w = m["f"][face[y, x]], bary[y, x][..., None]
        get = lambda q: (q[f] * w).sum(1)                                       # noqa: E731
        p, n = get(m["v"]), get(m["n"])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        if m.get("base") is not None:
            uv = get(m["uv"])
            H, W = m["base"].shape[:2]
            i, j = np.clip((uv[:, 1] * H).astype(int), 0, H - 1), np.clip((uv[:, 0] * W).astype(int), 0, W - 1)
            c = m["base"][i, j] ** 2.2
            e1, e2 = m["v"][f[:, 1]] - m["v"][f[:, 0]], m["v"][f[:, 2]] - m["v"][f[:, 0]]         # a frame from the triangle's own uv
            d1, d2 = m["uv"][f[:, 1]] - m["uv"][f[:, 0]], m["uv"][f[:, 2]] - m["uv"][f[:, 0]]
            s = np.sign(d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1])[:, None]
            T = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) * s
            T -= n * (T * n).sum(1, keepdims=True); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
            B = -(e2 * d1[:, :1] - e1 * d2[:, :1]) * s                           # v runs down
            B -= n * (B * n).sum(1, keepdims=True) + T * (B * T).sum(1, keepdims=True); B /= np.linalg.norm(B, axis=1, keepdims=True) + 1e-9
            t = m["map"][i, j] * 2 - 1
            n = T * t[:, :1] + B * t[:, 1:2] + n * t[:, 2:]
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        else:
            c = get(m["paint"])
        v = eye.e - p; v /= np.linalg.norm(v, axis=1, keepdims=True)
        return y, x, p, np.where((n * v).sum(1, keepdims=True) < -.15, -n, n), c, m.get("shine", .10)

    def _shade(self, p, n, c, shine, lit, d):
        v = self.eye.e - p; v /= np.linalg.norm(v, axis=1, keepdims=True)
        q, top = self._flat(p + n * .0012), self.side - 1
        seen = sum(q[:, 2] - .0012 < lit[np.clip(q[:, 1] + dy, 0, top).astype(int), np.clip(q[:, 0] + dx, 0, top).astype(int)]
                   for dx in (-1.2, 0, 1.2) for dy in (-1.2, 0, 1.2)) / 9.0
        sun = np.clip(n @ SUN, 0, 1) * seen
        half = v + SUN; half /= np.linalg.norm(half, axis=1, keepdims=True)
        glint = np.clip((n * half).sum(1), 0, 1) ** 40 * seen * shine
        rgb = c * (np.array([1.0, .97, .90]) * 1.55 * sun[:, None] + np.array([.40, .56, .66]) * (.55 + .35 * n[:, 1:2])) + glint[:, None]
        k = np.exp(-self.per_m * np.maximum(d - .6 * self.eye.far, 0))[:, None]
        return rgb * k + self.haze * (1 - k)

    def __call__(self, fish=None, reach=0.16):
        img = self.img
        if fish is not None:
            img, lit, depth = self.img.copy(), self.lit.copy(), self.depth.copy()
            self._light(fish, lit)
            if self.g is not None:                          # what its shadow may fall on
                y, x, p, n, c, shine = self.g
                q = p - fish["v"].mean(0)
                along = q @ SUN
                k = np.linalg.norm(q - np.outer(np.clip(along, -.5, 0), SUN), axis=1) < reach
                img[y[k], x[k]] = self._shade(p[k], n[k], c[k], shine, lit, self.depth[y[k], x[k]])
            y, x, p, n, c, shine = self._cover(fish, depth)
            img[y, x] = self._shade(p, n, c, shine, lit, depth[y, x])
        img = np.clip(img, 0, 1) ** (1 / 2.2)
        o, e = self.over, self.eye
        return (img.reshape(e.h, o, e.w, o, 3).mean((1, 3)) * 255).astype(np.uint8)


def near(still, at, reach):
    """Of a merged reef, the triangles about one place."""
    out = []
    for m in still:
        keep = (np.abs(m["v"] - at).max(1) < reach)[m["f"]].any(1)
        out.append({**m, "f": m["f"][keep]})
    return out


def swim(m, phase=0.0, amp=0.0, k=(0, 0, 0), pect=0.0, pamp=0.0):
    """fish_move.hlsl in numpy, on a mesh a metre long: nose -z, back +y, right +x. Gives moved positions."""
    x, y, z = -100 * m["v"][:, 2], 100 * m["v"][:, 0], 100 * m["v"][:, 1]
    s = np.clip(.5 - x * .01, 0, 1)

    def bent(s, k):
        u = np.clip((np.asarray(s)[..., None] - [.30, .55, .80]) * 4, -1, 1)
        return (.25 * (.5 * u + .5 + np.sin(np.pi * u) / (2 * np.pi))) @ k
    b = np.asarray(k, float) * 7
    a0 = np.clip(b @ [.0183, -.0552, -.0107], -.22, .22) - bent(.38, b)
    cx, cy, ds = np.zeros(len(s)), np.full(len(s), b @ [-.0071, -.0046, -.0005]), (s - .38) / 4
    for i in range(4):
        a = bent(.38 + ds * (i + .5), b) + a0
        cx += ds * np.cos(a); cy += ds * np.sin(a)
    A, th = bent(s, b) + a0, 2 * np.pi * (phase - s * WAVE[3])
    env, denv = WAVE[0] + WAVE[1] * s + WAVE[2] * s * s, WAVE[1] + 2 * WAVE[2] * s
    cx -= np.sin(A) * amp * env * np.sin(th); cy += np.cos(A) * amp * env * np.sin(th)
    A = A + np.arctan(amp * (denv * np.sin(th) - env * 2 * np.pi * WAVE[3] * np.cos(th)))
    qx, qy, qz = x - (50 - 100 * s), y.copy(), z.copy()
    beat, reach, side = 2 * np.pi * pect, m["c"][:, 0] * 11, np.sign(y)
    sweep = pamp * .8 * np.sin(beat)
    qx -= reach * np.sin(sweep)
    qy += side * reach * (np.cos(sweep) - 1) * .5 + side * pamp * reach * .35
    qz += pamp * .35 * reach * np.cos(beat)
    sn, cs = np.sin(-A), np.cos(-A)
    X, Y = 12 - 100 * cx + cs * qx - sn * qy, 100 * cy + sn * qx + cs * qy
    return np.stack([Y, qz, -X], 1) / 100


def turned(q):
    """The rotation of a STATE quaternion (Unreal axes) in the world's axes."""
    x, y, z, w = q
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                  [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
    C = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], float)                  # world x y z -> Unreal
    return C.T @ R @ C


def standing(o):
    """(rotation, scale, foot) of a coral of reef.json."""
    u = o["unreal"]
    r, p, y = (math.radians(u["rotator_deg"][k]) for k in ("roll", "pitch", "yaw"))
    sr, cr, sp, cp, sy, cy = math.sin(r), math.cos(r), math.sin(p), math.cos(p), math.sin(y), math.cos(y)
    R = np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp], [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T
    C = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], float)
    return C.T @ R @ C, u["scale"], np.array(o["at"], float)


PAINT = dict(pocillopora=(.42, .26, .24), bushy=(.40, .30, .17), staghorn=(.42, .33, .18), massive=(.30, .27, .15), brain=(.26, .24, .13), plate=(.34, .24, .15),
             table=(.36, .27, .15), finger=(.38, .31, .17), encrusting=(.30, .20, .15), softtree=(.45, .18, .24), fan=(.36, .14, .22), leather=(.40, .35, .22))


KEPT: dict = {}                       # what has been read, for one place


def reef(scene, middle, reach, assets):
    """The corals and the rock within reach of a place, as parts to draw."""
    doc, out, kept = json.loads((Path(scene) / "reef.json").read_text()), [], {**{k: m for k, m in KEPT.items() if m}}
    for o in doc["objects"]:
        if "unreal" not in o or "location_cm" not in o["unreal"]:
            continue
        rock = o["role"] != "coral"
        R, s, at = standing({**o, "at": o.get("at") or [o["unreal"]["location_cm"][1] / 100, o["unreal"]["location_cm"][2] / 100, -o["unreal"]["location_cm"][0] / 100]})
        if not rock and np.linalg.norm(at - middle) > reach + o["radius"]:
            continue
        big = o["asset"].startswith(("framework/rock", "framework/sand"))
        if rock and not big and np.linalg.norm(at - middle) > reach + 0.3:
            continue
        f = Path(assets) / o["asset"]
        if rock and (not f.exists() or "sand_outer" in o["asset"]):
            continue
        if o["asset"] not in kept:
            if big:
                lo, hi = bounds(f)
                if (lo > middle + reach).any() or (hi < middle - reach).any():
                    kept[o["asset"]] = None
                    continue
            kept[o["asset"]] = load(f, False)
        elif kept[o["asset"]] is None:
            continue
        m = kept[o["asset"]]
        v = m["v"] * s @ R.T + at
        near = (np.linalg.norm(v - middle, axis=1) < reach)[m["f"]].any(1)
        if not near.any():
            continue
        c = np.array(PAINT.get(o.get("kind"), (.24, .21, .17)))
        tip = np.clip(m["v"][:, 1:2] / max(m["v"][:, 1].max(), 1e-3), 0, 1) if not rock else .4
        KEPT[o["asset"]] = m
        out.append(dict(v=v, n=m["n"] @ R.T, f=m["f"][near], paint=np.broadcast_to(c * (.55 + .75 * tip), v.shape), shine=.02))
    if not out:
        return out
    at = np.cumsum([0] + [len(m["v"]) for m in out[:-1]])               # one mesh: far quicker to draw than hundreds
    return [dict(v=np.concatenate([m["v"] for m in out]), n=np.concatenate([m["n"] for m in out]), paint=np.concatenate([m["paint"] for m in out]),
                 f=np.concatenate([m["f"] + k for m, k in zip(out, at)]), shine=.02)]


def sheet(tiles, cols):
    h, w = tiles[0].shape[:2]
    out = np.zeros((h * -(-len(tiles) // cols), w * cols, 3), np.uint8)
    for k, t in enumerate(tiles):
        out[(k // cols) * h:(k // cols + 1) * h, (k % cols) * w:(k % cols + 1) * w] = t
    return Image.fromarray(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=("model", "world")); ap.add_argument("out"); ap.add_argument("glb"); ap.add_argument("rest", nargs="*")
    ap.add_argument("--size", type=int, default=700); ap.add_argument("--cols", type=int, default=2)
    ap.add_argument("--fish", type=int, default=0); ap.add_argument("--at", type=float, default=2.0); ap.add_argument("--every", type=float, default=0.5)
    ap.add_argument("--frames", type=int, default=12); ap.add_argument("--wide", type=float, default=0.34); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--event"); ap.add_argument("--hop", action="store_true", help="begin a moment before its next hop"); ap.add_argument("--night", type=float, default=0.0)
    ap.add_argument("--assets", default="/mnt/c/Users/Greg/sm-aquarium/assets"); ap.add_argument("--window", action="store_true", help="from where a viewer stands")
    a = ap.parse_args()
    fish = load(a.glb)
    if a.what == "model":
        tiles = []
        for r in [q.lstrip("v") for q in a.rest] or ["0,0,1", "-38,12,1", "-80,6,1", "0,78,1"]:
            y, p, z, *more = (float(q) for q in r.split(","))
            v = swim(fish, pect=more[0] if more else 0, pamp=more[1] if more else 0)
            y, p = math.radians(y), math.radians(p)
            aim = np.array([0, .03, 0 if z < 2 else -.36])
            e = aim + 2.6 * np.array([-math.cos(y) * math.cos(p), math.sin(p), math.sin(y) * math.cos(p)])
            tiles.append(Stage([], Eye(e, aim, 1.12 / z, a.size, int(a.size * .62)), aim, per_m=0)({**fish, "v": v}, 2.0))
        return sheet(tiles, a.cols).save(a.out)
    from aquarium.service import protocol as P
    from aquarium.service.views import windows
    from aquarium.service.world.sim import World
    v = windows()
    w = World(a.rest[0], a.seed, [v["devtest-l"], v["devtest-r"]], night=a.night)
    k = w.cast.slots("hawkfish")[a.fish]
    mine = w.hawkfish.fish[a.fish]
    while w.t < a.at or (a.hop and not mine.about_to_go()):
        w.step()
    at0 = w.animals.pos[k].copy()
    around = mine.middle if a.wide > .6 else at0
    parts = reef(a.rest[0], around, max(.45, 1.3 * a.wide), a.assets)
    eyes = np.array([s[0] for s in w.windows.sides])
    e = eyes[np.linalg.norm(eyes - around, axis=1).argmin()]
    toward = (e - around) / np.linalg.norm(e - around)
    if a.window:
        eye = Eye(e, around, a.wide, a.size, int(a.size * .6))
    else:
        eye = Eye(around + 1.3 * toward + [0, .12, 0], around, a.wide, a.size, int(a.size * .6))
    print(f"fish {a.fish} at {np.round(at0, 2)}, {np.linalg.norm(e - at0):.2f} m from the eye, {len(parts)} pieces", flush=True)
    stage = Stage(parts, eye, around)
    film, tiles = None, []
    if a.out.endswith(".mp4"):
        film = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{eye.w}x{eye.h}", "-r", str(round(1 / a.every)),
                                 "-i", "-", "-c:v", "libx264", "-threads", "2", "-crf", "18", "-pix_fmt", "yuv420p", a.out], stdin=subprocess.PIPE)
    name, _, when = (a.event or "").partition("@")
    begun = w.t
    for n in range(a.frames):
        while w.t < begun + n * a.every - 1e-6:
            if name and w.t - begun > float(when):
                w.event(name); name = ""
            w.step()
        _, groups = P.unpack_state(P.unpack_header((m := w.message(n, w.t))[:32]), m[32:])
        r = next(g[2] for g in groups if g[0] == w.cast.sp[k])[a.fish]
        body = swim(fish, r["phase"] / 65536, r["amp"] / 255, r["k"] / 127.0, r["pect"] / 65536, r["pamp"] / 255)
        R, p = turned(r["q"] / 32767.0), r["p"] / 100.0
        body = body * w.cast.length[k] @ R.T + [p[1], p[2], -p[0]]
        img = stage({**fish, "v": body, "n": fish["n"] @ R.T})
        film.stdin.write(img.tobytes()) if film else tiles.append(img)
    if film:
        film.stdin.close(); film.wait()
    else:
        sheet(tiles, a.cols).save(a.out)


if __name__ == "__main__":
    main()
