"""The fire gobies through a real window, drawn on the processor: their own meshes and textures, moved by the arithmetic of fish_move.hlsl from
the STATE records that Unreal would get. Neither Unreal's light nor its water: for judging movement, posture and the hole.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.firegoby_film <scene folder> <meshes folder> <out.png|out.mp4> [--hole 0] [--at 20] [--seconds 6]
        [--every 0.25] [--wide 0.6] [--scare 21] [--size 480x360] [--cols 6] [--night 0]
"""
from __future__ import annotations

import argparse
import io
import json
import math
import struct
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

from aquarium.service import protocol as P
from aquarium.service.views import windows
from aquarium.service.world.anemones import Anemones
from aquarium.service.world.firegoby import CREST
from aquarium.service.world.sim import World
from aquarium.service.world.terrain import Terrain
from aquarium.service.world.water import Water
from aquarium.service.world.window import Windows
from aquarium.tools import world_view as V

WAVE, FIN = (0.025, -0.065, 0.14, 1 / 0.93), (0.8, 0.35)
SUN = np.array([.42, .85, .32]) / np.linalg.norm([.42, .85, .32])


def cloud(path: Path, n: int, seed: int = 0) -> dict:
    """n points spread over a mesh, in the mesh's Unreal axes (cm, nose +x, right +y, up +z), with colour, normal and mask."""
    b = path.read_bytes()
    size = struct.unpack("<I", b[12:16])[0]
    js, blob = json.loads(b[20:20 + size]), b[28 + size:]

    def view(i):
        v = js["bufferViews"][i]
        return blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
    kind = {5126: "<f4", 5125: "<u4", 5121: "u1"}
    wide = {"VEC2": 2, "VEC3": 3, "VEC4": 4, "SCALAR": 1}
    get = lambda i: np.frombuffer(view(js["accessors"][i]["bufferView"]), kind[js["accessors"][i]["componentType"]]).reshape(-1, wide[js["accessors"][i]["type"]])
    m = js["meshes"][0]["primitives"][0]
    p, nrm, uv, vc = (get(m["attributes"][k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"))
    f = get(m["indices"]).reshape(-1, 3)
    base, orm = (np.asarray(Image.open(io.BytesIO(view(js["images"][i]["bufferView"]))).convert("RGB"), float) / 255 for i in (0, 2))
    area = np.linalg.norm(np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), axis=1)
    rng = np.random.default_rng(seed)
    k = np.searchsorted(np.cumsum(area) / area.sum(), rng.random(n)).clip(0, len(f) - 1)
    a, c = rng.random((2, n))
    a, c = np.where(a + c > 1, 1 - a, a)[:, None], np.where(a + c > 1, 1 - c, c)[:, None]
    mixed = lambda q: q[f[k, 0]] * (1 - a - c) + q[f[k, 1]] * a + q[f[k, 2]] * c
    turn = lambda q: np.stack([-q[:, 2], q[:, 0], q[:, 1]], 1)
    t = mixed(uv.astype(float))
    y, x = (t[:, 1] * base.shape[0]).astype(int).clip(0, base.shape[0] - 1), (t[:, 0] * base.shape[1]).astype(int).clip(0, base.shape[1] - 1)
    colour = np.where(base <= .04045, base / 12.92, ((base + .055) / 1.055) ** 2.4)[y, x] * (0.3 + 0.7 * orm[y, x, :1])
    nn = mixed(nrm.astype(float))
    return {"p": turn(mixed(p.astype(float))) * 100, "n": turn(nn / np.linalg.norm(nn, axis=1, keepdims=True)), "c": colour, "vc": mixed(vc.astype(float)) / 255}


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def swim(m: dict, r, crest) -> np.ndarray:
    """fish_move.hlsl, in numpy, for one record."""
    LP, VC = m["p"], m["vc"]
    phase, amp, bend, pect, pamp = r["phase"] / 65536, r["amp"] / 255, r["bend"] / 127, r["pect"] / 65536, r["pamp"] / 255
    K = r["k"].astype(float) / 127 * 7

    def spine(s):
        u = np.clip((s[..., None] - np.array([.30, .55, .80])) * 4, -1, 1)
        return ((0.25 * (0.5 * u + 0.5 + np.sin(np.pi * u) / (2 * np.pi))) * K).sum(-1)
    s = np.clip(0.5 - LP[:, 0] * 0.01, 0, 1)
    a0 = np.clip(K @ [0.0183, -0.0552, -0.0107], -.22, .22) - spine(np.array(0.38))
    cx, cy = np.zeros(len(s)), np.full(len(s), K @ [-0.0071, -0.0046, -0.0005])
    ds = (s - .38) / 4
    for i in range(4):
        a = spine(.38 + ds * (i + .5)) + a0
        cx, cy = cx + ds * np.cos(a), cy + ds * np.sin(a)
    A, th = spine(s) + a0, 2 * np.pi * (phase - s * WAVE[3])
    env, denv = WAVE[0] + WAVE[1] * s + WAVE[2] * s * s, WAVE[1] + 2 * WAVE[2] * s
    cx, cy = cx - np.sin(A) * amp * env * np.sin(th), cy + np.cos(A) * amp * env * np.sin(th)
    A = A + np.arctan(amp * (denv * np.sin(th) - env * 2 * np.pi * WAVE[3] * np.cos(th)))
    q = np.stack([LP[:, 0] - (50 - 100 * s), LP[:, 1], LP[:, 2]], 1)
    k = (VC[:, 2] > .02) & (VC[:, 2] < .3)                                        # the first dorsal
    dx, dz = LP[:, 0] - (crest[0] + (crest[1] - crest[0]) * np.clip((VC[:, 2] - .04) / .16, 0, 1)), LP[:, 2] - crest[2]
    f = crest[3] * np.clip(bend, 0, 1)
    q[:, 0] += k * (math.cos(f) * dx - math.sin(f) * dz - dx)
    q[:, 2] += k * (math.sin(f) * dx + math.cos(f) * dz - dz)
    beat, sweep = 2 * np.pi * pect, pamp * FIN[0] * math.sin(2 * np.pi * pect)
    reach, side = VC[:, 0] * 11, np.sign(LP[:, 1])
    q[:, 0] -= reach * math.sin(sweep)
    q[:, 1] += side * reach * (math.cos(sweep) - 1) * .5 + side * pamp * reach * .35
    q[:, 2] += pamp * FIN[1] * reach * math.cos(beat)
    sn, cs = np.sin(-A), np.cos(-A)
    return np.stack([12 - 100 * cx + cs * q[:, 0] - sn * q[:, 1], 100 * cy + sn * q[:, 0] + cs * q[:, 1], q[:, 2]], 1)


def turned(q):
    x, y, z, w = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def camera(at: np.ndarray, wide: float, ratio: float, out: float | None = None, high: float = 0.35) -> dict:
    """What the nearest window's eye sees of ``wide`` metres round a point; or, with ``out``, an eye 1.2 m off on that heading."""
    if out is None:
        eye = min((np.array(windows()[s]["eye"], float) for s in ("devtest-l", "devtest-r")), key=lambda e: np.linalg.norm(e - at))
    else:
        eye = at + 1.2 * np.array([math.sin(out) * math.cos(high), math.sin(high), -math.cos(out) * math.cos(high)])
    f = at - eye
    f /= np.linalg.norm(f)
    x = np.cross(f, [0, 1.0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(x, f)
    ll = at - f * 0.6 * wide - x * wide / 2 - y * wide / ratio / 2
    return {"eye": eye, "ll": ll, "lr": ll + x * wide, "ul": ll + y * wide / ratio}


class Film:
    def __init__(self, meshes: Path, eye: V.Eye, terrain, dense: int = 260000, paint=None):
        self.eye, (w, h) = eye, eye.size
        self.crest = CREST
        self.fish, self.hole = cloud(meshes / "fire_goby.glb", dense), cloud(meshes / "fire_goby_v1.glb", 2 * dense, 1)
        back, deep = V.backdrop(eye, terrain)
        if paint:
            back, deep = paint(back.astype(float), deep.astype(float))
        rng = np.random.default_rng(0)
        self.back = np.clip(back * (1 + .10 * rng.normal(size=(h, w, 1))) / 255, 0, 1) ** 2.2
        self.deep = deep + eye.d                                                 # from the eye

    def add(self, img, z, m, r, scale):
        p = swim(m, r, self.crest) if m is self.fish else m["p"]
        R = turned(r["q"].astype(float))
        w = (p * scale @ R.T + r["p"].astype(float)) / 100
        w = np.stack([w[:, 1], w[:, 2], -w[:, 0]], 1)                              # the world's axes
        n = m["n"] @ R.T
        n = np.stack([n[:, 1], n[:, 2], -n[:, 0]], 1)
        q, d = self.eye.project(w)
        d = d + self.eye.d
        x, y = np.floor(q[:, 0]).astype(int), np.floor(q[:, 1]).astype(int)
        ok = (x >= 0) & (x < self.eye.size[0]) & (y >= 0) & (y < self.eye.size[1])
        x, y, d, n, c = x[ok], y[ok], d[ok], n[ok], m["c"][ok]
        fin = m["vc"][ok, 1:2] * (m is self.fish)
        side = np.sum(n * (self.eye.e - w[ok]), 1)
        n = n * np.sign(side)[:, None]
        lit = .30 + .20 * n[:, 1:2] + .85 * np.clip(n @ SUN, 0, 1)[:, None]
        lit = lit * (1 - fin) + (.55 + .35 * np.abs(n @ SUN)[:, None]) * fin
        s = np.argsort(-d)
        x, y, d, c = x[s], y[s], d[s], (c * lit)[s]
        k = d < z[y, x] + (.004 if m is self.fish else .015)                       # the grid's sand is a centimetre out
        img[y[k], x[k]] = c[k]
        z[y[k], x[k]] = np.minimum(z[y[k], x[k]], d[k])

    def draw(self, records, scales, variants) -> np.ndarray:
        img, z = self.back.copy(), self.deep.copy()
        for r, s, v in sorted(zip(records, scales, variants), key=lambda q: -q[2]):
            if not r["flags"] & 1:
                self.add(img, z, self.hole if v else self.fish, r, s)
        return (np.clip(img, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("scene"), ap.add_argument("meshes", type=Path), ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=3), ap.add_argument("--hole", type=int, default=0)
    for k, v in dict(at=20.0, seconds=6.0, every=0.25, wide=0.6, scare=-1.0, night=0.0, up=0.10).items():
        ap.add_argument("--" + k, type=float, default=v)
    ap.add_argument("--size", default="480x360"), ap.add_argument("--cols", type=int, default=6), ap.add_argument("--dense", type=int, default=260000)
    ap.add_argument("--world", action="store_true", help="with all the other animals, and what they frighten")
    ap.add_argument("--corals", default="", help="handover/wip/life/tools/clip.py, to have the corals in the picture")
    ap.add_argument("--out-side", action="store_true", help="look from the hole's open side instead of from the window")
    a = ap.parse_args()
    from aquarium.service.world.firegoby import FireGobies
    v = windows()
    if a.world:
        w = World(a.scene, a.seed, [v["devtest-l"], v["devtest-r"]], night=a.night)
        g = w.gobies
    else:                                                   # the gobies alone in the reef's water: quicker
        w = SimpleNamespace(terrain=Terrain.load(a.scene), windows=Windows([v["devtest-l"], v["devtest-r"]]), anemones=Anemones.load(a.scene, a.seed),
                            water=Water(np.random.default_rng([a.seed, 2])))
        g = FireGobies.load(a.scene, a.seed, a.night, w)
    hole = g.holes[a.hole]
    print("holes", [(h.at.round(3).tolist(), round(h.out, 2)) for h in g.holes])
    size = tuple(int(q) for q in a.size.split("x"))
    eye = V.Eye(camera(hole.at + [0, a.up, 0], a.wide, size[0] / size[1], hole.out + .5 if a.out_side else None), size)
    paint = None
    if a.corals:                                            # another tool's painter of the reef's corals: its paint(scene, eye, picture, depth)
        import importlib.util
        spec = importlib.util.spec_from_file_location("painter", a.corals)
        painter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(painter)
        paint = lambda back, deep: painter.paint(a.scene, eye, back, deep)
    film = Film(a.meshes, eye, w.terrain, a.dense, paint)
    who, frames, movie = g.who(), [], a.out.endswith("mp4")
    pipe = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", a.size, "-r", "30", "-i", "-", "-c:v", "libx264", "-threads", "2",
                             "-crf", "18", "-pix_fmt", "yuv420p", a.out], stdin=subprocess.PIPE) if movie else None
    every = 2 if movie else max(1, round(a.every * 60))
    for n in range(round((a.at + a.seconds) * 60)):
        t = n / 60
        if a.world:
            w.step()
        else:
            w.water.move(t, 1 / 60)
            g.step(1 / 60, a.night, w.water)
        for h in g.holes:
            if 0 <= t - a.scare < 0.4:
                h.near = 0.5
            elif 0 <= t - a.scare < 0.5:
                h.near = 9.0
        if t >= a.at and n % every == 0:
            rec = g.groups(0, w.water)[0][2]
            pic = film.draw(rec, [q["scale"] for q in who], [q["variant"] for q in who])
            pipe.stdin.write(pic.tobytes()) if movie else frames.append(pic)
    if movie:
        pipe.stdin.close(), pipe.wait()
    else:
        cols, (W, H) = a.cols, size
        sheet = np.zeros((-(-len(frames) // cols) * H, cols * W, 3), np.uint8)
        for i, f in enumerate(frames):
            sheet[i // cols * H:(i // cols + 1) * H, i % cols * W:(i % cols + 1) * W] = f
        Image.fromarray(sheet).save(a.out)
    print(a.out)


if __name__ == "__main__":
    main()
