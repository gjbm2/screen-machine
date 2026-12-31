"""The Christmas tree worms as they will be seen, on the processor: the corals' own meshes, the worms' own shader text, the fish as plain bodies.

    python -m aquarium.tools.treeworm_clip <scene> <out> [--seed 3] [--screen devtest-l] [--at x,y,z | --coral n] [--wide 0.4] [--scale 1]
        [--start s] [--stills t,t,..] [--film s] [--fright t]

--at: what is in the middle (world metres; default the biggest group in that window) and --wide how many metres across at its distance;
the picture has the pixels a 4K window has there, times --scale. --stills: a sheet of moments; --film: seconds of film; both: the film, then the stills after it. --fright: look for the first
alarm among that group after that many seconds, and start just before it.
"""
from __future__ import annotations

import argparse
import math
import subprocess
from pathlib import Path

import numpy as np
from numba import njit
from PIL import Image

from aquarium.service.views import windows
from aquarium.service.world.sim import World
from aquarium.service.world.treeworm import Reef, turned
from aquarium.tools import assets_treeworm as A
from aquarium.tools.boulder_skins import triangles
from aquarium.tools.common import assets

WATER = np.array([0.030, 0.17, 0.30])                                   # linear: what the distance fades to
LOSS = np.array([0.300, 0.150, 0.130])                                  # aq_materials LOOK, per metre


@njit(cache=True)
def fill(p, n, c, two, sun, img, deep, smooth):
    """Triangles into a picture (z buffer). p (m, 3, 3): pixels and depth; n (m, 3, 3); c (m, 3, 4): colour, light; linear."""
    H, W = deep.shape
    for m in range(len(p)):
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = p[m]
        if min(z0, z1, z2) <= 0.05:
            continue
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        a0, a1 = max(int(math.floor(min(x0, x1, x2))), 0), min(int(math.ceil(max(x0, x1, x2))), W - 1)
        b0, b1 = max(int(math.floor(min(y0, y1, y2))), 0), min(int(math.ceil(max(y0, y1, y2))), H - 1)
        for y in range(b0, b1 + 1):
            for x in range(a0, a1 + 1):
                u = ((x1 - x) * (y2 - y) - (x2 - x) * (y1 - y)) / area
                v = ((x2 - x) * (y0 - y) - (x0 - x) * (y2 - y)) / area
                w = 1 - u - v
                if u < 0 or v < 0 or w < 0:
                    continue
                z = u * z0 + v * z1 + w * z2
                if z >= deep[y, x]:
                    continue
                deep[y, x] = z
                if smooth:
                    nx = u * n[m, 0, 0] + v * n[m, 1, 0] + w * n[m, 2, 0]
                    ny = u * n[m, 0, 1] + v * n[m, 1, 1] + w * n[m, 2, 1]
                    nz = u * n[m, 0, 2] + v * n[m, 1, 2] + w * n[m, 2, 2]
                else:
                    nx, ny, nz = n[m, 0, 0], n[m, 0, 1], n[m, 0, 2]
                s = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
                f = (nx * sun[0] + ny * sun[1] + nz * sun[2]) / s
                light = u * c[m, 0, 3] + v * c[m, 1, 3] + w * c[m, 2, 3]
                lit = (0.35 + 0.35 * (0.5 + 0.5 * ny / s)) * light + 1.25 * (max(f, 0.0) + (0.45 * max(-f, 0.0) if two else 0.0)) * (0.4 + 0.6 * light)
                for k in range(3):
                    img[y, x, k] = (u * c[m, 0, k] + v * c[m, 1, k] + w * c[m, 2, k]) * lit


@njit(cache=True)
def tone(img, deep, glass, sub, water, loss):
    """The water between, then sub x sub pixels to one, as bytes."""
    out = np.empty((deep.shape[0] // sub, deep.shape[1] // sub, 3), np.uint8)
    for y in range(out.shape[0]):
        for x in range(out.shape[1]):
            for k in range(3):
                s = 0.0
                for b in range(y * sub, (y + 1) * sub):
                    for a in range(x * sub, (x + 1) * sub):
                        z = deep[b, a]
                        path = max(z - glass, 0.0)
                        s += img[b, a, k] * math.exp(-loss[k] * path) * 1.25 + water[k] * (1 - math.exp(-0.13 * path)) if z < 90 else water[k] * 1.1
                s /= sub * sub
                s = 12.92 * s if s < 0.0031308 else 1.055 * s ** (1 / 2.4) - 0.055
                out[y, x, k] = int(min(max(s, 0.0), 1.0) * 255 + 0.5)
    return out


class Camera:
    """A piece of one real window, with the pixels that window has there."""

    def __init__(self, view, at, wide, scale, sub=3):
        self.eye = np.array(view["eye"], float)
        far = self.eye[2] - at[2]
        self.f = 3840 / (view["lr"][0] - view["ll"][0]) * self.eye[2] * scale * sub       # pixels for a metre at a metre
        self.sub = sub
        self.W, self.H = (int(round(wide * r * self.f / far / sub / 2)) * 2 * sub for r in (1.0, 0.62))
        q = at - self.eye
        self.mid = np.array([q[0] / -q[2], q[1] / -q[2]])

    def project(self, p):
        q = p - self.eye
        z = -q[..., 2]
        s = np.maximum(z, 1e-3)
        return np.stack([self.W / 2 + (q[..., 0] / s - self.mid[0]) * self.f, self.H / 2 - (q[..., 1] / s - self.mid[1]) * self.f, z], -1)

    def picture(self, img, deep, back=None):
        """What the eye sees of it, as bytes; with back (the still reef's depths and its picture) only where something else is in front."""
        if back is not None:
            new = (deep != back[0]).reshape(self.H // self.sub, self.sub, self.W // self.sub, self.sub).any((1, 3))
            rows, cols = np.flatnonzero(new.any(1)), np.flatnonzero(new.any(0))
            if not len(rows):
                return back[1]
            a, b, c, d = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
            out, k = back[1].copy(), self.sub
            out[a:b, c:d] = self.develop(img[a * k:b * k, c * k:d * k], deep[a * k:b * k, c * k:d * k])
            return out
        return self.develop(img, deep)

    def develop(self, img, deep):
        return tone(np.ascontiguousarray(img), np.ascontiguousarray(deep), self.eye[2], self.sub, WATER, LOSS)


def reef_picture(cam, reef: Reef, sun, terrain):
    img, deep = np.zeros((cam.H, cam.W, 3), np.float32), np.full((cam.H, cam.W), 99.0, np.float32)
    rng = np.random.default_rng(0)
    # the rock and sand: marched through the distance grid, coarsely
    s = 6
    ys, xs = np.mgrid[0:cam.H:s, 0:cam.W:s]
    d = np.stack([(xs - cam.W / 2) / cam.f + cam.mid[0], -(ys - cam.H / 2) / cam.f + cam.mid[1], -np.ones(xs.shape)], -1)
    z = np.full(xs.shape, cam.eye[2] + 0.02)
    for _ in range(70):
        g = terrain.distance(cam.eye + d * z[..., None])
        z = np.where((g > 0.01) & (z < 16), z + np.clip(0.8 * g, 0.005, 0.6), z)
    _, n = terrain.sample(cam.eye + d * z[..., None])
    lit = 0.45 + 0.9 * np.clip(n @ sun, 0, 1)
    rock = np.array([.16, .13, .09]) * (lit * rng.uniform(0.75, 1.15, lit.shape))[..., None]
    z = np.where(z >= 16, 99.0, z + 0.10)                              # behind the corals' own skins, which the grid has as balls
    big = lambda a: np.repeat(np.repeat(a, s, 0), s, 1)[:cam.H, :cam.W]       # noqa: E731
    img[:], deep[:] = big(rock), big(z)
    known = {}
    for i, o in enumerate(reef.corals):
        q = cam.project(reef.at[i][None])[0]
        r = (reef.R[i] + reef.H[i]) * cam.f / max(q[2], 0.3)
        if q[2] < 0.5 or q[2] > 13 or not (-r < q[0] < cam.W + r and -r < q[1] < cam.H + r):
            continue
        if o["asset"] not in known:
            known[o["asset"]] = triangles(assets() / o["asset"])
        t = known[o["asset"]] @ turned(o["unreal"]["rotator_deg"]).T * o["unreal"]["scale"] + reef.at[i]
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        n = np.repeat(n[:, None], 3, 1)
        c = np.ones((len(t), 3, 4))
        c[..., :3] = np.array(o.get("tint", (.2, .15, .08))) * rng.uniform(0.85, 1.15, (len(t), 1, 1))
        c[..., 3] = np.clip(((t - reef.at[i]) @ reef.up[i]) / max(reef.H[i], 0.02), 0, 1) * 0.6 + 0.4
        fill(cam.project(t), n, c, False, sun, img, deep, False)
    return img, deep


def worms(cam, w, mesh, img, deep, sun, swell):
    v, f = mesh
    q = w.rec["q"] / 32767
    x, y, z, s = q.T
    m = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * s), 2 * (x * z + y * s), 2 * (x * y + z * s), 1 - 2 * (x * x + z * z), 2 * (y * z - x * s),
                  2 * (x * z - y * s), 2 * (y * z + x * s), 1 - 2 * (x * x + y * y)], -1).reshape(-1, 3, 3)
    e = cam.project(w.foot)
    for i in np.flatnonzero((e[:, 0] > -60) & (e[:, 0] < cam.W + 60) & (e[:, 1] > -60) & (e[:, 1] < cam.H + 60)):
        d = np.array([swell[0], swell[1]]) @ m[i][:2]                   # the swell's way in its own axes
        p, n, t = A.pose(v, w.rec["phase"][i] / 32767, (int(w.seed[i]) % 4096) / 4096, w.form[i], d[:2], swell[2], swell[3])
        world = (p @ m[i].T) @ A_C * (0.01 * w.H[i]) + w.foot[i]
        fill(cam.project(world)[f], ((n @ m[i].T) @ A_C)[f], t[f].astype(float), True, sun, img, deep, True)


A_C = np.array([[0.0, 0.0, -1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])        # protocol.C: a row times it is Unreal -> world


def bodies(cam, W, img, deep, sun):
    """Fish as slim ellipsoids: only to see who sent them in."""
    a = W.animals
    u, v = np.meshgrid(np.linspace(0, math.pi, 13), np.linspace(0, 2 * math.pi, 13), indexing="ij")
    ball = np.stack([np.cos(u) * 0.5, np.sin(u) * np.sin(v) * 0.17, np.sin(u) * np.cos(v) * 0.07], -1)
    i = np.arange(169).reshape(13, 13)
    f = np.concatenate([np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 3)])
    near = np.flatnonzero(a.active & (np.abs(cam.project(a.pos)[:, 0] - cam.W / 2) < cam.W) & (a.pos[:, 2] < -0.2))
    for k in near:
        sy, cy, sp, cp = math.sin(a.yaw[k]), math.cos(a.yaw[k]), math.sin(a.pitch[k]), math.cos(a.pitch[k])
        ahead, side = np.array([sy * cp, sp, -cy * cp]), np.array([cy, 0, sy])
        up = np.cross(side, ahead)
        b = ball.reshape(-1, 3)
        p = a.pos[k] + a.L[k] * (b[:, :1] * ahead + b[:, 1:2] * up + b[:, 2:] * side)
        n = b[:, :1] * ahead * 0.3 + b[:, 1:2] * up / 0.17 + b[:, 2:] * side / 0.07
        c = np.ones((len(b), 4)) * [.16, .22, .25, 1]
        fill(cam.project(p)[f], n[f], c[f].astype(float), False, sun, img, deep, True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("scene"), ap.add_argument("out", type=Path)
    ap.add_argument("--seed", type=int, default=3), ap.add_argument("--screen", default="devtest-l"), ap.add_argument("--at"), ap.add_argument("--wide", type=float, default=0.4)
    ap.add_argument("--scale", type=float, default=1.0), ap.add_argument("--start", type=float, default=0.0), ap.add_argument("--stills"), ap.add_argument("--film", type=float, default=0.0)
    ap.add_argument("--fright", type=float, default=-1.0), ap.add_argument("--cols", type=int, default=4), ap.add_argument("--coral", type=int), ap.add_argument("--sub", type=int, default=3)
    o = ap.parse_args()
    v = windows()
    W = World(o.scene, o.seed, [v["devtest-l"], v["devtest-r"]])
    t, reef, sun = W.treeworms, Reef(o.scene), np.array(W.treeworms.sun)
    mine = np.flatnonzero((t.foot[:, 0] < 0) == (o.screen == "devtest-l"))
    host = o.coral if o.coral is not None else max(set(t.host[mine]), key=lambda h: (t.host == h).sum())
    group = np.flatnonzero(t.host == host)
    at = np.array([float(x) for x in o.at.split(",")]) if o.at else t.eyes[group].mean(0)
    cam = Camera(v[o.screen], at, o.wide, o.scale, o.sub)
    group = np.flatnonzero(np.linalg.norm(t.foot - at, axis=1) < 0.6 * o.wide)
    print(f"{t.n} worms; {len(group)} here, {at.round(2)}; {cam.W // cam.sub} x {cam.H // cam.sub}", flush=True)
    back, deep = reef_picture(cam, reef, sun, W.terrain)
    mesh, still = A.names(), (deep, cam.picture(back, deep))

    def shot():
        img, z = back.copy(), deep.copy()
        s = W.water.params(W.t)                                                      # dir x z, amplitude, k, w, phase
        phase = s[4] * W.t - s[5] - s[3] * (at[0] * s[0] + at[2] * s[1]) + math.pi
        worms(cam, t, mesh, img, z, sun, (-s[1], s[0], min(s[2] / 0.27, 1.0), phase))
        bodies(cam, W, img, z, sun)
        return cam.picture(img, z, still)

    for _ in range(round(o.start * 60)):
        W.step()
    lead = []
    if o.fright >= 0:                                                               # run on to an alarm that sends several in, then again to just before it
        for _ in range(round(o.fright * 60)):
            W.step()
        for _ in range(60 * 600):
            was = (t.goal[group] > 0.9).sum()
            W.step()
            if W.tick % 60 == 0:
                lead = lead[-1:] + [(t.goal[group] > 0.9).sum()]
                if len(lead) == 2 and lead[1] - lead[0] >= max(3, len(group) // 5):
                    break
        print("alarm at", round(W.t, 1), flush=True)
        when = W.t
        W = World(o.scene, o.seed, [v["devtest-l"], v["devtest-r"]])
        t = W.treeworms
        for _ in range(round((when - 2.0) * 60)):
            W.step()
    zero = W.t
    if o.film:
        pipe = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{cam.W // cam.sub}x{cam.H // cam.sub}", "-r", "30", "-i", "-",
                                 "-c:v", "libx264", "-threads", "2", "-crf", "17", "-pix_fmt", "yuv420p", str(o.out.with_suffix('.mp4'))], stdin=subprocess.PIPE)
        for k in range(round(o.film * 60)):
            W.step()
            if k % 300 == 0:
                print(k // 60, "s", flush=True)
            if k % 2 == 0:
                pipe.stdin.write(shot().tobytes())
        pipe.stdin.close()
        pipe.wait()
    if o.stills:
        from PIL import ImageDraw
        tiles = []
        for moment in (float(x) for x in o.stills.split(",")):
            while W.t < zero + moment - 1e-6:
                W.step()
            im = Image.fromarray(shot())
            ImageDraw.Draw(im).text((4, 3), f"{moment:g} s", fill=(255, 255, 255))
            tiles.append(im)
        w, h = tiles[0].size
        sheet = Image.new("RGB", (w * min(o.cols, len(tiles)), h * -(-len(tiles) // o.cols)))
        for k, im in enumerate(tiles):
            sheet.paste(im, (k % o.cols * w, k // o.cols * h))
        sheet.save(o.out.with_suffix('.png'))
    print(o.out)


if __name__ == "__main__":
    main()
