"""Any scene's animals as a film or a still drawn on the processor, through one of the real windows: no Unreal, no graphics card.
For judging motion, shape and markings. Not the scene's look: the water here is a plain haze and the light is one lamp from above.

    from aquarium.service import panes
    from aquarium.tools import scene_film as F
    pane = panes.panes("jellies")["south-screen"]            # or panes.panes(scale=..., eye_back=...): aquarium/service/panes.py
    def things(t):                                           # called once a frame, t rising from `first`: step your own world to t here
        return [(skin, points_in_the_world, axes), ...]      # axes: the body's right, up and tail as columns
    F.film("OUT.mp4", pane, things, 0, 12)                   # .png: the one still at `first`
    F.film("OUT.mp4", pane, things, 0, 12, background=mine, water=F.Water(light, water, loss))

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.scene_film demo OUT.mp4 [seconds] [screen] [scene]     # the tool's own test

A skin is anything with `mesh` (points n x 3, faces m x 3, colours n x 3 linear, flat n x 2, skin n: which map, -1 plain), `maps`
(k x h x w x 3, linear), `relief` (k x h x w, metres), `across` (k: the body axis that runs across each map, 0 right, 1 up), `half`,
`length` (a point's `flat` is its place on its map: -half..half across, 0..length along). `Plain(points, faces)` is a skin with no
maps: one colour, for grey clips.

For a film to judge by, draw at single size: `ss=1`, or SCENE_FILM_SS=1 in front of any command that draws with this file (empty is unset; jagged edges, a
fraction of the work). Leave it at 2 for a picture somebody keeps.

A background is `f(size, t, pane) -> (back, veil)`: two h x w x 3 pictures in linear light, what is seen where no animal is and
what an animal fades into with distance. The default is the water's own light, brighter upward. The tank's floor, walls and
surface are the scene's own to draw: write a background, as the big tank's does (bigtank_tank.background).

Not here: any scene's world, cast or set; shadows; light other than the one lamp; refraction. bigtank_film.py holds an older copy
of this drawing for the plane z = 0 only; it keeps working and is not changed by this file.
"""
from __future__ import annotations

import os
import subprocess
import sys
from collections import namedtuple

import numpy as np
from numba import njit

W, H, FPS = 960, 540, 24
SS = int(os.environ.get("SCENE_FILM_SS", "").strip() or 2)      # drawn this many times larger each way, then averaged: 2 for a picture to keep, 1 to judge motion by (empty: unset)
_LIN = (np.arange(4096) / 4095) ** 2
CURVE = np.where(_LIN <= .0031308, _LIN * 12.92, 1.055 * np.maximum(_LIN, 1e-9) ** (1 / 2.4) - .055) * 255
NOISE = np.random.default_rng(0).uniform(0, 1, 1000003)
_RAND = np.random.default_rng(11).uniform(0, 1, (256, 256))

# light: what is left of the lamps' light near the glass; water: the water's own light straight ahead; loss: of a thing's light, per metre
Water = namedtuple("Water", "light water loss")
WATER = Water(np.array([.50, .90, 1.0]), np.array([.0006, .105, .47]), np.array([.38, .100, .068]))       # the big tank's, 24 Dec


@njit(cache=True, fastmath=True)
def noise(x, y):
    """Smooth random 0..1, one change a metre; repeats after 256."""
    fi, fj = np.floor(x), np.floor(y)
    u, v = x - fi, y - fj
    i, j = int(fi) & 255, int(fj) & 255
    i1, j1 = (i + 1) & 255, (j + 1) & 255
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    a, b, c, d = _RAND[i, j], _RAND[i1, j], _RAND[i, j1], _RAND[i1, j1]
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


@njit(cache=True, fastmath=True)
def cover(scr, dep, faces, first, zb, ids, bary):
    """Which face is seen at each point of the picture, and where on it."""
    h, w = zb.shape
    for n in range(len(faces)):
        a, b, c = faces[n]
        if dep[a] < .05 or dep[b] < .05 or dep[c] < .05:
            continue
        ax, ay, bx, by, cx, cy = scr[a, 0], scr[a, 1], scr[b, 0], scr[b, 1], scr[c, 0], scr[c, 1]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-9:
            continue
        x0, x1 = max(int(min(ax, bx, cx)), 0), min(int(max(ax, bx, cx)) + 1, w - 1)
        y0, y1 = max(int(min(ay, by, cy)), 0), min(int(max(ay, by, cy)) + 1, h - 1)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + .5, y + .5
                u = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
                v = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
                if u < 0 or v < 0 or u + v > 1:
                    continue
                q = u / dep[a] + v / dep[b] + (1 - u - v) / dep[c]
                if q > zb[y, x]:
                    zb[y, x] = q
                    ids[y, x] = first + n
                    bary[y, x, 0], bary[y, x, 1] = u / dep[a] / q, v / dep[b] / q


@njit(cache=True, fastmath=True)
def normals(P, F):
    out = np.zeros_like(P)
    for f in F:
        a, b, c = P[f[0]], P[f[1]], P[f[2]]
        ux, uy, uz, vx, vy, vz = b[0] - a[0], b[1] - a[1], b[2] - a[2], c[0] - a[0], c[1] - a[1], c[2] - a[2]
        x, y, z = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        for i in f:
            out[i, 0] += x; out[i, 1] += y; out[i, 2] += z
    for i in range(len(out)):
        out[i] /= max(np.sqrt((out[i] ** 2).sum()), 1e-12)
    return out


@njit(cache=True, fastmath=True)
def caustic(x, z, t):
    """The lamp's light through a moving surface: a loose bright net."""
    a = 1 - abs(2 * noise(x * 1.9 + t * .30, z * 1.9 - t * .22) - 1)
    b = 1 - abs(2 * noise(x * 3.1 - t * .24 + 5, z * 3.1 + t * .33) - 1)
    return .62 + 1.15 * a ** 4 + .55 * b ** 4


@njit(cache=True, fastmath=True)
def shade(out, first, ids, bary, P, N, F, C, flat, skin, maps, reliefs, across, axes, half, length, eye, t, light, water):
    """Colour every point that shows this animal: skin from its maps, relief as a tilt of the normal, the lamp above, soft light from all round."""
    h, w = ids.shape
    mh, mw = maps.shape[1:3]
    p, n, c = np.empty(3), np.empty(3), np.empty(3)
    for y in range(h):
        for x in range(w):
            i = ids[y, x] - first
            if i < 0 or i >= len(F):
                continue
            a, b, d = F[i]
            u, v = bary[y, x]
            q = 1 - u - v
            for k in range(3):
                p[k] = P[a, k] * u + P[b, k] * v + P[d, k] * q
                n[k] = N[a, k] * u + N[b, k] * v + N[d, k] * q
                c[k] = C[a, k] * u + C[b, k] * v + C[d, k] * q
            vx, vy, vz = eye[0] - p[0], eye[1] - p[1], eye[2] - p[2]
            far = np.sqrt(vx * vx + vy * vy + vz * vz)
            side = 1.0 if n[0] * vx + n[1] * vy + n[2] * vz >= 0 else -1.0      # seen from behind (a thin fin): decided before the relief tilts it
            s = skin[a]
            if s >= 0:
                fx = (flat[a, 0] * u + flat[b, 0] * v + flat[d, 0] * q + half) / (2 * half) * mw - .5
                fz = (flat[a, 1] * u + flat[b, 1] * v + flat[d, 1] * q) / length * mh - .5
                i0, j0 = min(max(int(fz), 1), mh - 3), min(max(int(fx), 1), mw - 3)
                g, e = min(max(fz - i0, 0.0), 1.0), min(max(fx - j0, 0.0), 1.0)
                for k in range(3):
                    c[k] = (maps[s, i0, j0, k] * (1 - e) + maps[s, i0, j0 + 1, k] * e) * (1 - g) + (maps[s, i0 + 1, j0, k] * (1 - e) + maps[s, i0 + 1, j0 + 1, k] * e) * g
                R = reliefs[s]
                per = mw / (2 * half) * .5
                gx = ((R[i0, j0 + 1] - R[i0, j0 - 1]) * (1 - e) + (R[i0, j0 + 2] - R[i0, j0]) * e) * per
                gz = ((R[i0 + 1, j0] - R[i0 - 1, j0]) * (1 - g) + (R[i0 + 2, j0] - R[i0, j0]) * g) * per
                for k in range(3):
                    n[k] -= gx * axes[k, across[s]] + gz * axes[k, 2]
            m = side * max(np.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2), 1e-9)
            face = max((n[0] * vx + n[1] * vy + n[2] * vz) / (m * far), 0.0)
            nx, ny, nz = n[0] / m, n[1] / m, n[2] / m
            net = caustic(p[0], p[2], t)
            sun = max(nx * .22 + ny * .93 + nz * .29, 0.0) * net
            up = ny * .5 + .5
            hx, hy, hz = vx / far + .22, vy / far + .93, vz / far + .29
            gloss = max((nx * hx + ny * hy + nz * hz) / np.sqrt(hx * hx + hy * hy + hz * hz), 0.0) ** 26 * .05 * net
            rim = (1 - face) ** 4 * .10
            for k in range(3):
                amb = (.26, .42, .50)[k] * up + (.30, .33, .30)[k] * (1 - up) * (.75 + .25 * net)
                out[y, x, k] = (c[k] * (sun * 1.15 + amb) + gloss + rim * water[k]) * light[k]


@njit(cache=True, fastmath=True)
def finish(out, zb, back, veil, glass, loss, table, noise, ss, shift):
    """`back` is at the final size. Haze over the animals by the water between, the average of each ss x ss block, the screen's curve, a moving dither."""
    h, w = back.shape[:2]
    pic = np.empty((h, w, 3), np.uint8)
    size = len(noise)
    for y in range(h):
        for x in range(w):
            for k in range(3):
                q = 0.0
                for j in range(ss):
                    for i in range(ss):
                        z = zb[y * ss + j, x * ss + i]
                        if z > 0:
                            keep = np.exp(-loss[k] * max(1 / z - glass, 0.0))
                            q += out[y * ss + j, x * ss + i, k] * keep + veil[y, x, k] * (1 - keep)
                        else:
                            q += back[y, x, k]
                q = min(max(q / (ss * ss), 0.0), 1.0)
                pic[y, x, k] = int(min(table[int(q ** .5 * 4095)] + noise[(y * w * 3 + x * 3 + k + shift) % size], 255.0))
    return pic


def frame(pane):
    """A pane's eye, lower left corner, right, up and out-to-the-eye directions, width, height, and the eye's distance from the glass."""
    eye, ll, lr, ul = (np.asarray(pane[k], float) for k in ("eye", "ll", "lr", "ul"))
    width, height = float(np.linalg.norm(lr - ll)), float(np.linalg.norm(ul - ll))
    right, up = (lr - ll) / width, (ul - ll) / height
    out = np.cross(right, up)
    if (eye - ll) @ out < 0:
        out = -out
    return eye, ll, right, up, out, width, height, float((eye - ll) @ out)


def plain(water=WATER):
    """The default background: nothing but the water's own light, brighter the more steeply a sight line rises."""
    def background(size, t, pane):
        eye, ll, right, up, out, width, height, glass = frame(pane)
        rows = ll + right * width / 2 + up[None] * (height * (1 - (np.arange(size[1]) + .5) / size[1]))[:, None] - eye
        g = np.clip(.74 + 1.5 * rows[:, 1] / glass, .15, 2.5)
        veil = np.ascontiguousarray(np.broadcast_to((g[:, None] * water.water)[:, None], (size[1], size[0], 3)))
        return veil, veil
    return background


class Plain:
    """A skin with no maps: the mesh in one colour (or `colours`, n x 3 linear). For grey clips of a body's motion."""
    half, length, across = 1.0, 1.0, np.zeros(1, np.int64)
    maps, relief = np.zeros((1, 4, 4, 3)), np.zeros((1, 4, 4))

    def __init__(self, points, faces, colours=(.30, .30, .30)):
        n = len(points)
        self.mesh = {"points": np.asarray(points, float), "faces": np.asarray(faces, np.int64), "flat": np.zeros((n, 2)), "skin": np.full(n, -1),
                     "colours": np.broadcast_to(np.asarray(colours, float), (n, 3)).copy()}


def _arrays(skin):
    m = skin.mesh
    c = np.ascontiguousarray
    return (c(m["faces"], np.int64), c(np.asarray(m["colours"])[:, :3], np.float64), c(m["flat"], np.float64), c(m["skin"], np.int64),
            c(skin.maps, np.float64), c(skin.relief, np.float64), c(skin.across, np.int64))


def picture(things, pane, t, background=None, water=WATER, size=(W, H), ss=None):
    """things: (skin, its points now in the world, its body axes as columns right, up, tail). The picture as h x w x 3 bytes."""
    ss = ss or SS
    w, h = size[0] * ss, size[1] * ss
    eye, ll, right, up, toward, width, height, glass = frame(pane)
    out, zb, ids, bary = np.empty((h, w, 3)), np.zeros((h, w)), np.full((h, w), -1), np.empty((h, w, 2))
    first, rows = 0, []
    for skin, P, axes in things:
        P, a = np.ascontiguousarray(P, np.float64), _arrays(skin)
        rel = eye - P
        k = rel @ toward                                                    # how far behind the eye's plane, along the glass's normal
        hit = eye - rel * (glass / np.maximum(k, 1e-3))[:, None] - ll        # where its sight line meets the glass
        scr = np.stack([hit @ right / width * w, (1 - hit @ up / height) * h], 1)
        cover(scr, k, a[0], first, zb, ids, bary)
        rows.append((first, skin, P, np.ascontiguousarray(axes, np.float64), a))
        first += len(a[0])
    for first, skin, P, axes, (F, C, flat, which, maps, relief, across) in rows:
        shade(out, first, ids, bary, P, normals(P, F), F, C, flat, which, maps, relief, across, axes, float(skin.half), float(skin.length), eye, float(t),
              water.light, water.water)
    back, veil = (background or plain(water))(size, t, pane)
    return finish(out, zb, np.ascontiguousarray(back, np.float64), np.ascontiguousarray(veil, np.float64), glass, water.loss, CURVE, NOISE, ss,
                  int(t * 7919 * FPS))


class Film:
    def __init__(self, path, size=(W, H), fps=FPS):
        self.p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(fps),
                                   "-i", "-", "-c:v", "libx264", "-threads", "1", "-crf", "17", "-preset", "fast", "-pix_fmt", "yuv420p", str(path)],
                                  stdin=subprocess.PIPE)

    def add(self, pic):
        self.p.stdin.write(pic.tobytes())

    def close(self):
        self.p.stdin.close()
        if self.p.wait():
            raise SystemExit("ffmpeg failed")


def save(pic, path):
    from PIL import Image
    Image.fromarray(pic).save(path)


def film(path, pane, things, first, last, background=None, water=WATER, size=(W, H), fps=FPS, ss=None):
    """From second `first` to `last` through one pane. `things(t)` gives that moment's animals; it is called in order, once a frame."""
    path = str(path)
    if not path.endswith(".mp4"):
        return save(picture(things(float(first)), pane, float(first), background, water, size, ss), path)
    out = Film(path, size, fps)
    for i in range(int(round(first * fps)), int(round(last * fps))):
        out.add(picture(things(i / fps), pane, i / fps, background, water, size, ss))
    out.close()


def kept(name, make, *sources):
    """Arrays that take long to make, kept in ~/.cache/sm-aquarium-film until one of the source files changes. `make` returns a dict of arrays."""
    import hashlib
    from pathlib import Path
    key = hashlib.sha1(b"".join(Path(f).read_bytes() for f in sources)).hexdigest()[:12]
    path = Path.home() / ".cache" / "sm-aquarium-film" / f"{name}-{key}.npz"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        new = path.with_name(f"{path.stem}.{os.getpid()}.part.npz")
        np.savez(new, **make())
        new.replace(path)
    with np.load(path) as f:
        return {k: f[k] for k in f.files}


# -- the tool's own test: a made-up world, nobody's scene


def _blob(length, wide, high, nu=28, nv=14):
    """A plain fish-sized body: nose at z = 0, tail at z = length (the body's axes: x right, y up, z to the tail)."""
    v, u = np.meshgrid(np.linspace(0, np.pi, nv), np.linspace(0, 2 * np.pi, nu, endpoint=False), indexing="ij")
    girth = np.sin(v) * (1 - .45 * (1 - np.cos(v)) / 2)
    P = np.stack([np.cos(u) * girth * wide / 2, np.sin(u) * girth * high / 2, (1 - np.cos(v)) / 2 * length], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing="ij")
    a, b, c, d = i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu
    return P, np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)


def demo(path, seconds=2.0, screen=None, scene=None):
    """Five grey bodies of 0.3 to 1.5 m circling behind one real window. They slide round a circle: a test of the drawing, not of swimming."""
    from aquarium.service import panes
    all_panes = panes.panes(scene)
    pane = all_panes[screen or sorted(all_panes)[0]]
    eye, ll, right, up, toward, width, height, glass = frame(pane)
    rng = np.random.default_rng(3)
    cast = []
    for size in (1.5, .9, .6, .4, .3):
        P, F = _blob(size, size * .16, size * .24)
        deep = rng.uniform(1.2, 4.0)                 # behind the glass, on the eye's own line through the pane's middle: in the picture from any eye
        centre = eye + (pane["mid"] - eye) * (1 + deep / glass) + right * rng.uniform(-.35, .35) * width + up * rng.uniform(-.3, .3) * height
        cast.append((Plain(P - [0, 0, size / 2], F), centre, rng.uniform(.5, 1.6), rng.uniform(.5, 1.0) / size ** .5, rng.uniform(0, 6.28)))

    def things(t):
        out = []
        for skin, centre, radius, rate, start in cast:
            a = start + rate * t
            tail = -(-np.sin(a) * right - np.cos(a) * toward)               # the way it came from
            axes = np.stack([np.cross(up, tail), up, tail], 1)
            out.append((skin, skin.mesh["points"] @ axes.T + centre + radius * (np.cos(a) * right - np.sin(a) * toward), axes))
        return out
    film(path, pane, things, 0, seconds)
    print("wrote", path, "through", screen or sorted(all_panes)[0], "width %.2f m, eye %.2f m from the glass" % (width, glass))


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "demo":
        raise SystemExit(__doc__)
    r = sys.argv[3:]
    demo(sys.argv[2], float(r[0]) if r else 2.0, r[1] if len(r) > 1 else None, r[2] if len(r) > 2 else None)
