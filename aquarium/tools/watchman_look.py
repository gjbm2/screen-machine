"""A cheap picture of the goby, its shrimp and their burrow on the processor: sun, its shadow, sky, a little water. Judge shape and movement before
Unreal is asked. Meshes from assets_watchman, moved by the shaders' own text (watchman_pose).

    python -m aquarium.tools.watchman_look FOLDER OUT.png|OUT.mp4 [--at S ...] [--start S --secs S --fps N] [--true] [--fright S ...] [--night S]

FOLDER: where assets_watchman wrote. The pictures are of the world's own STATE rows on the built reef's own sand. ``--at``: a sheet of those
seconds; ``--true``: through the window, pixel for pixel of a 4K screen (and enlarged beside it); ``--fright``: something big goes by then.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import numba as nb
import numpy as np
from PIL import Image, ImageDraw

from aquarium.service import protocol as P

SUN = np.array([-.30, .35, .89]) / np.linalg.norm([-.30, .35, .89])         # Unreal's axes: from before and above


@nb.njit(cache=True, fastmath=True)
def raster(P, F, A, W, H, z, buf, who, me):
    """P: x y pixels, depth. A: attributes (n, k). Nearest wins."""
    for f in range(len(F)):
        a, b, c = F[f]
        x0, y0, x1, y1, x2, y2 = P[a, 0], P[a, 1], P[b, 0], P[b, 1], P[c, 0], P[c, 1]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9 or P[a, 2] <= 0 or P[b, 2] <= 0 or P[c, 2] <= 0:
            continue
        for y in range(max(0, int(np.ceil(min(y0, y1, y2)))), min(H - 1, int(np.floor(max(y0, y1, y2)))) + 1):
            for x in range(max(0, int(np.ceil(min(x0, x1, x2)))), min(W - 1, int(np.floor(max(x0, x1, x2)))) + 1):
                w1 = ((x - x0) * (y2 - y0) - (x2 - x0) * (y - y0)) / area
                w2 = ((x1 - x0) * (y - y0) - (x - x0) * (y1 - y0)) / area
                w0 = 1 - w1 - w2
                if w0 < 0 or w1 < 0 or w2 < 0:
                    continue
                d = w0 * P[a, 2] + w1 * P[b, 2] + w2 * P[c, 2]
                if d < z[y, x]:
                    z[y, x] = d
                    who[y, x] = me
                    for k in range(A.shape[1]):
                        buf[y, x, k] = w0 * A[a, k] + w1 * A[b, k] + w2 * A[c, k]


_same: dict = {}


def welded(v, f, still):
    """Normals across the seams of the texture: vertices that lie together in the still mesh share one."""
    idx = _same.get(id(still))
    if idx is None:
        q = np.round(np.asarray(still, float) * 1000).astype(np.int64) + (1 << 20)
        idx = _same[id(still)] = np.unique(q[:, 0] << 42 | q[:, 1] << 21 | q[:, 2], return_inverse=True)[1].reshape(-1)
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    s = np.zeros((idx.max() + 1, 3))
    for k in range(3):
        for c in range(3):
            s[:, c] += np.bincount(idx[f[:, k]], n[:, c], len(s))
    n = s[idx]
    return -n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)         # Unreal's axes are left-handed: glTF's winding faces the other way


def mips(tex):
    out = [tex]
    while min(out[-1].shape[:2]) > 8:
        t = out[-1]
        h, w = t.shape[0] // 2 * 2, t.shape[1] // 2 * 2
        out.append((t[:h:2, :w:2] + t[1:h:2, :w:2] + t[:h:2, 1:w:2] + t[1:h:2, 1:w:2]) / 4)
    return out


def linear(s):
    return np.where(s <= .04045, s / 12.92, ((s + .055) / 1.055) ** 2.4)


class Thing:
    def __init__(self, mesh, textured=True):
        self.mesh, self.still = mesh, mesh["verts"]
        self.tex = mips(linear(mesh["base"]) * (.4 + .6 * mesh["orm"][..., :1])) if textured and mesh.get("base") is not None else None


def draw(things, cam, size, ss=2, sky=1.0, haze=(.010, .085, .17), fog=0.13, near=0.0):
    """things: (Thing or None, vertices in world (Unreal axes, metres), faces, normals, colours (n, 3) linear or None for its texture).
    cam: project(p) -> (pixels (n, 2) for ``size``, depth). Returns 8-bit RGB."""
    W, H = size[0] * ss, size[1] * ss
    z, who, buf = np.full((H, W), 1e9), np.full((H, W), -1, np.int32), np.zeros((H, W, 9))
    allv = np.concatenate([t[1] for t in things])
    shadows = [t for t in things if len(t) < 6 or t[5]]
    # the sun's own view, fitted to what is there
    a = np.cross(SUN, [0, 0, 1.0]); a /= np.linalg.norm(a); b = np.cross(SUN, a)
    c = np.concatenate([t[1] for t in shadows]) if shadows else allv
    lo, hi = np.array([(c @ a).min(), (c @ b).min()]), np.array([(c @ a).max(), (c @ b).max()])
    M = 1400
    per = (M - 8) / max((hi - lo).max(), 1e-6)
    sm, none = np.full((M, M), 1e9), np.zeros((M, M), np.int32)
    base_ = 50.0
    for t in shadows:
        q = np.c_[(t[1] @ a - lo[0]) * per + 4, (t[1] @ b - lo[1]) * per + 4, base_ - t[1] @ SUN]
        raster(q, t[2], np.zeros((len(q), 1)), M, M, sm, np.zeros((M, M, 1)), none, 0)
    for i, t in enumerate(things):
        px, d = cam(t[1])
        n = t[3]
        col = t[4] if t[4] is not None else np.c_[t[0].mesh["uv"], np.zeros(len(n))]
        raster(np.c_[px * ss, d], t[2], np.c_[n, col, t[1]], W, H, z, buf, who, i)
    hit = who >= 0
    out = np.zeros((H, W, 3)) + np.array(haze) * np.linspace(1.6, .8, H)[:, None, None]
    for i, t in enumerate(things):
        m = who == i
        if not m.any():
            continue
        g = buf[m]
        n = g[:, :3] / np.maximum(np.linalg.norm(g[:, :3], axis=1, keepdims=True), 1e-9)
        if t[4] is None:
            uv = g[:, 3:5]
            span = np.ptp(uv, axis=0)
            texels = max(t[0].tex[0].shape[0] * np.sqrt(max(span.prod(), 1e-9)), 1)       # roughly how many texels to a sample
            lod = int(np.clip(np.log2(max(texels / np.sqrt(m.sum()) * .7, 1)), 0, len(t[0].tex) - 1))
            tx = t[0].tex[lod]
            y, x = np.clip((uv[:, 1] * tx.shape[0]).astype(int), 0, tx.shape[0] - 1), np.clip((uv[:, 0] * tx.shape[1]).astype(int), 0, tx.shape[1] - 1)
            alb = tx[y, x]
        else:
            alb = g[:, 3:6]
        p = g[:, 6:9]
        ii, jj = ((p @ b - lo[1]) * per + 4).astype(int), ((p @ a - lo[0]) * per + 4).astype(int)
        lit = np.ones(len(p))
        inn = (ii >= 1) & (jj >= 1) & (ii < M - 1) & (jj < M - 1)
        depth = base_ - p @ SUN
        s_ = 0
        for di, dj in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            s_ = s_ + (depth[inn] < sm[ii[inn] + di, jj[inn] + dj] + .0011)
        lit[inn] = s_ / 5
        # both faces of a thin blade are lit
        nl = np.clip(n @ SUN, 0, 1)
        amb = .34 + .30 * n[:, 2]
        c_ = alb * (2.1 * (lit * nl)[:, None] * np.array([1, .97, .9]) + amb[:, None] * np.array([.62, .92, 1.15]) * sky)
        keep = np.exp(-fog * np.maximum(z[m] - near, 0))[:, None]
        out[m] = c_ * keep + np.array(haze) * (1 - keep)
    out = out.reshape(size[1], ss, size[0], ss, 3).mean((1, 3)) * 1.05
    out = np.clip(out / (1 + .22 * out), 0, 1) ** (1 / 2.2)
    return (out * 255 + .5).astype(np.uint8)


def orbit(centre, away, dist, yaw, pitch, size, wide):
    """A camera round a point: yaw 0 sees the left side with the nose to the left; ``wide`` metres across the picture at the centre."""
    y, p = np.radians(yaw), np.radians(pitch)
    d = np.array([np.sin(y) * np.cos(p), -np.cos(y) * np.cos(p), np.sin(p)])
    right = np.array([-np.cos(y), -np.sin(y), 0.0])
    up = np.cross(right, -d) * -1
    up = up if up[2] > 0 else -up
    e, c = np.asarray(centre) + d * dist, np.asarray(centre, float)

    def cam(v):
        r = v - e
        z = -(r @ d)
        s = size[0] / wide * dist / np.maximum(z, 1e-4)
        return np.c_[size[0] / 2 + (r @ right) * s, size[1] / 2 - (r @ up) * s], z
    return cam


def alone(thing, kind, size=(900, 560), view=(0, 0), wide=1.15, centre=(0, 0, 0), scale=1.0, floor=None, ss=2, **state):
    from aquarium.tools.watchman_pose import pose
    v = pose(thing.mesh, kind, **state) / 100 * scale
    f = thing.mesh["faces"]
    things = [(thing, v, f, welded(v, f, thing.still), None)]
    if floor is not None:
        s = 3 * wide * scale
        q = np.array([[-s, -s, floor], [s, -s, floor], [s, s, floor], [-s, s, floor]], float) * [1, 1, scale]
        things.append((None, q, np.array([[0, 1, 2], [0, 2, 3]], np.int32), np.tile([0, 0, 1.0], (4, 1)), np.tile([.50, .43, .33], (4, 1)), False))
    return draw(things, orbit(np.array(centre) * scale, None, 6 * wide * scale, *view, size, wide * scale), size, ss, fog=0.0)


# ---------------------------------------------------------------------------------------------------- the world's own rows, drawn
SAND = np.array([.50, .43, .33])


def turned(q) -> np.ndarray:
    x, y, z, w = np.asarray(q, float) / np.linalg.norm(np.asarray(q, float))
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def burrow_colours(m: dict) -> np.ndarray:
    """What pistol_skin's burrow half (Shaders/burrow_sand.hlsl) makes of it, roughly."""
    c = m["colours"]
    own, r = c[:, 2:3], np.random.default_rng(1)
    out = SAND * r.uniform(.85, 1.1, (len(c), 1))
    stone = np.where(own > .72, [.58, .52, .42], np.where(own > .45, [.40, .34, .26], np.where(own > .25, [.40, .29, .25], [.23, .17, .11])))
    out = np.where(own > .02, stone * .85 + out * .15, out)
    d = np.clip((c[:, 1:2] - .02) / .73, 0, 1)
    return out * (1 - .98 * d * d * (3 - 2 * d))


class Stage:
    """The burrows of one Watchmen, their meshes, and the reef's sand round them."""

    def __init__(self, folder: Path, men, scene=None):
        from aquarium.tools.watchman_pose import read_glb
        self.men, self.meshes = men, {}
        for key, f in (((65, 0), "watchman_goby/watchman_goby"), ((66, 0), "pistol_shrimp/pistol_shrimp"), ((66, 1), "pistol_shrimp/pistol_shrimp_v1")):
            self.meshes[key] = Thing(read_glb(Path(folder) / f"{f}.glb"), key != (66, 1))
        self.dust = burrow_colours(self.meshes[66, 1].mesh)
        self.ground = [self._ground(scene, i) for i in range(len(men.pairs))]

    def _ground(self, scene, i, wide=.75):
        """The sand within ``wide`` metres, in Unreal's axes: its own triangles."""
        from scipy.spatial import Delaunay

        from aquarium.service.world import watchman as W
        m = self.men.pairs[i].mouth
        p = np.concatenate([W.points(f, m - wide, m + wide) for f in W.tiles(scene)[0]]) if scene else np.zeros((0, 3))
        if len(p) < 9:                                          # no scene: flat
            a = self.men.pairs[i].axes
            p = np.array([m + a[0] * x + a[1] * y for x in np.linspace(-wide, wide, 30) for y in np.linspace(-wide, wide, 30)])
        f = Delaunay(p[:, [0, 2]]).simplices.astype(np.int32)
        v = p @ P.C.T
        n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        s = np.zeros_like(v)
        for k in range(3):
            np.add.at(s, f[:, k], n * np.sign(n[:, 2:3]))
        return v, f, s / np.linalg.norm(s, axis=1, keepdims=True), SAND * np.random.default_rng(3).uniform(.90, 1.06, (len(v), 1))

    def things(self, i: int, rows=None) -> list:
        from aquarium.tools.watchman_pose import pose
        roster = self.men.rows(0)
        rec = np.concatenate([g[2] for g in (rows if rows is not None else self.men.groups(0))])
        out = [(None, *self.ground[i], False)]
        for j in (2, 1, 0):
            r, who = rec[j * self.men.n + i], roster[j * self.men.n + i]
            if r["flags"] & P.HIDDEN:
                continue
            key = int(who["species"]), int(who["variant"])
            kind = {(65, 0): "fish", (66, 0): "pistol", (66, 1): "burrow"}[key]
            th = self.meshes[key]
            v = pose(th.mesh, kind, phase=r["phase"] / 65536, amp=r["amp"] / 255, pect=r["pect"] / 65536, pamp=r["pamp"] / 255, k=r["k"] / 127, bend=r["bend"] / 127,
                     seed=(int(who["seed"]) % 4096) / 4096, wave=(0.0, -.03, .13, 1 / .95))
            f = th.mesh["faces"]
            n = welded(v, f, th.still)
            m = turned(r["q"])
            out.append((th, v / 100 * float(who["scale"]) @ m.T + r["p"] / 100, f, n @ m.T, self.dust if kind == "burrow" else None))
        return out

    def beside(self, i: int, size, wide=.20, high=14.0, ahead=.022):
        """A camera at the height of a diver's, on the side the window is."""
        a = self.men.pairs[i].axes @ P.C.T
        c = P.C @ self.men.pairs[i].mouth + a[0] * ahead + a[2] * .010
        look = a[0] * np.cos(np.radians(48)) + a[1] * np.sin(np.radians(48))
        d = look * np.cos(np.radians(high)) + a[2] * np.sin(np.radians(high))
        return lens(c + d * 1.4, c, size, size[0] / wide * 1.4)

    def through(self, i: int, eye, size, times=1.0):
        """The window's own: 4649 pixels at a metre's distance on a 4K screen (``times`` larger)."""
        c = self.men.pairs[i].mouth + self.men.pairs[i].axes[0] * .02 + [0, .015, 0]
        e = np.asarray(eye, float)

        def cam(v):
            q = v @ P.C - e
            d, z0 = -q[:, 2], (c - e)
            return np.c_[size[0] / 2 + 4649 * times * (q[:, 0] / d - z0[0] / -z0[2]), size[1] / 2 - 4649 * times * (q[:, 1] / d - z0[1] / -z0[2])], d
        return cam


def lens(e, c, size, focal):
    d = (c - e) / np.linalg.norm(c - e)
    right = np.cross([0, 0, 1.0], d)
    right /= np.linalg.norm(right)
    up = np.cross(d, right)

    def cam(v):
        r = v - e
        z = r @ d
        return np.c_[size[0] / 2 + (r @ right) * focal / np.maximum(z, 1e-4), size[1] / 2 - (r @ up) * focal / np.maximum(z, 1e-4)], z
    return cam


def main() -> None:
    from aquarium.service import config
    from aquarium.service.views import windows
    from aquarium.service.world.terrain import Terrain
    from aquarium.service.world.watchman import Watchmen
    from aquarium.service.world.window import Windows
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--at", type=float, nargs="*")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--secs", type=float, default=20.0)
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--fright", type=float, nargs="*", default=[])
    ap.add_argument("--wary", type=float, nargs="*", default=[])
    ap.add_argument("--night", type=float, default=1e9, help="when it falls")
    ap.add_argument("--dawn", type=float, default=1e9)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--which", type=int, default=1)
    ap.add_argument("--true", action="store_true")
    ap.add_argument("--wide", type=float, default=.20)
    ap.add_argument("--size", type=int, nargs=2, default=(640, 360))
    ap.add_argument("--cols", type=int, default=4)
    o = ap.parse_args()
    scene = config.built_scene()
    names = windows()
    win = Windows([names["devtest-l"], names["devtest-r"]])
    men = Watchmen.load(scene, o.seed, 0.0, win, Terrain.load(scene))
    stage = Stage(o.folder, men, scene)
    i, size = min(o.which, len(men.pairs) - 1), tuple(o.size)
    eye = win.sides[int(np.argmin([abs(men.pairs[i].mouth[0] - e[0]) for e, _ in win.sides]))][0]
    print("placed", [p.mouth.round(3).tolist() for p in men.pairs], flush=True)
    times = sorted(o.at) if o.at else list(np.arange(o.start, o.start + o.secs, 1 / o.fps))
    pics, tick = [], 0
    film = None
    for at in times:
        while tick / 60 < at:
            t = tick / 60
            level = 2.0 if any(f <= t < f + .4 for f in o.fright) else 1.3 if any(f <= t < f + .6 for f in o.wary) else 0.0
            if tick % 6 == 0:
                men.pairs[i].danger(level)
            men.step(1 / 60, 1.0 if o.night < t < o.dawn else 0.0)
            tick += 1
        things = stage.things(i)
        print(f"{at:.2f}", men.report(), flush=True)
        if o.true:
            one = (size[0] // 3, size[1] // 3)
            a = Image.fromarray(draw(things, stage.through(i, eye, one), one, 3))
            im = Image.new("RGB", size)
            im.paste(a.resize((one[0] * 3, one[1] * 3), Image.BICUBIC))
            im.paste(a, (size[0] - one[0], 0))
        else:
            im = Image.fromarray(draw(things, stage.beside(i, size, o.wide), size, 2, fog=0.05))
        if o.at:
            ImageDraw.Draw(im).text((6, 4), f"{at:.2f}", fill=(255, 255, 255))
            pics.append(im)
        else:
            if film is None:
                film = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(o.fps), "-i", "-",
                                         "-pix_fmt", "yuv420p", "-crf", "17", str(o.out)], stdin=subprocess.PIPE)
            film.stdin.write(im.tobytes())
    if film:
        film.stdin.close()
        film.wait()
    else:
        c = min(o.cols, len(pics))
        sheet = Image.new("RGB", (c * size[0], -(-len(pics) // c) * size[1]))
        for k, im in enumerate(pics):
            sheet.paste(im, (k % c * size[0], k // c * size[1]))
        sheet.save(o.out)


if __name__ == "__main__":
    main()
