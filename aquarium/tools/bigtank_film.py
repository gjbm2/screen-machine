"""The big tank's tests as films and stills drawn on the processor: no Unreal, no graphics card. For judging motion, shape and markings.

    PY="taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.bigtank_film"
    $PY tank OUT.mp4 south-screen [from to]      # through one TV's glass: the mantas as they behave (bigtank_behave.cast); .png: one still
    $PY belly OUT.png [oceanic|reef]             # one animal's underside, straight on
    $PY world OUT.mp4 south-screen SEED FROM TO [event@second ...] [only]
                                                 # the scene's own world, whole cast (aquarium/service/world/bigtank.py); events as World.event names
                                                 # (manta_sweep@20), each asked for from its second until taken; only: nothing but those; .png: the still at FROM
"""
from __future__ import annotations

import subprocess
import sys

import numpy as np
from numba import njit

from aquarium.tools import bigtank_behave as B
from aquarium.tools import bigtank_manta as M
from aquarium.tools import bigtank_manta_skin as K
from aquarium.tools import bigtank_tank as T

W, H, FPS, SS = 960, 540, 24, 2
_LIN = (np.arange(4096) / 4095) ** 2
CURVE = np.where(_LIN <= .0031308, _LIN * 12.92, 1.055 * np.maximum(_LIN, 1e-9) ** (1 / 2.4) - .055) * 255
NOISE = np.random.default_rng(0).uniform(0, 1, 1000003)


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
    """The lamps' light through the moving surface: a loose bright net, soft at this depth."""
    a = 1 - abs(2 * T.noise(x * 1.9 + t * .30, z * 1.9 - t * .22) - 1)
    b = 1 - abs(2 * T.noise(x * 3.1 - t * .24 + 5, z * 3.1 + t * .33) - 1)
    return .62 + 1.15 * a ** 4 + .55 * b ** 4


@njit(cache=True, fastmath=True)
def shade(out, first, ids, bary, P, N, F, C, flat, skin, maps, reliefs, across, axes, half, length, eye, t, light, water, loss):
    """Colour every point that shows this animal: skin from its maps, relief as a tilt of the normal, lamps above, sand light below."""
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
            side = 1.0 if n[0] * vx + n[1] * vy + n[2] * vz >= 0 else -1.0      # seen from behind (a thin fin): decided before the relief tilts it,
            s = skin[a]                                                          # or a tilt past the edge turns the whole normal over: bright dots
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


def kept(name, make, *sources):
    """Arrays that take long to make, kept in ~/.cache/sm-bigtank until one of the source files changes. `make` returns a dict of arrays."""
    import hashlib
    from pathlib import Path
    key = hashlib.sha1(b"".join(Path(f).read_bytes() for f in sources)).hexdigest()[:12]
    path = Path.home() / ".cache" / "sm-bigtank" / f"{name}-{key}.npz"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        new = path.with_name(f"{path.stem}.{hashlib.sha1(str(id(make)).encode()).hexdigest()[:6]}.part.npz")
        np.savez(new, **make())
        new.replace(path)
    with np.load(path) as f:
        return {k: f[k] for k in f.files}


class Skin:
    """One kind of manta: its body and its maps. Any other animal offers the same: `mesh` (points, faces, colours, flat, skin: bigtank_manta.shape),
    `maps` (n x h x w x 3, linear colour) and `relief` (n x h x w, body lengths), chosen by the mesh's `skin` (-1: plain, its `colours`); a point's `flat`
    is its place on the map, -half..half across and 0..length along; `across`: which body axis runs across each map (0 right, 1 up)."""
    half, length, across = M.HALF, K.LENGTH, np.array([0, 0])

    def __init__(self, kind, nu=241, nv=84, px=2048):
        self.mesh = kept(f"manta-mesh-{kind}-{nu}-{nv}", lambda: M.shape(nu, nv, kind), M.__file__, K.__file__)

        def make():
            m = K.maps(kind, px)
            return {"maps": np.stack([m["belly"][0], m["back"][0]]), "relief": np.stack([m["belly"][1], m["back"][1]])}
        m = kept(f"manta-{kind}-{px}", make, K.__file__, M.__file__)
        self.maps, self.relief = m["maps"], m["relief"]


def skin_for(make, kind):
    """The skin of one of the world's animals: `make` as the scene's species row names it (aquarium/scene/big-tank.json)."""
    if make == "manta":
        return Skin(kind)
    if make == "shark":                                 # as SharkSkin(kind) and U.Skin(), with mesh and maps kept between runs
        from aquarium.tools import bigtank_shark as S, bigtank_shark_skin as SK
        skin = S.SharkSkin.__new__(S.SharkSkin)
        skin.mesh = kept(f"shark-mesh-{kind}", lambda: S.shape(kind), S.__file__, SK.__file__)
        m = kept(f"shark-{kind}-2048", lambda: dict(zip(("maps", "relief"), SK.maps(kind, 2048))), SK.__file__, S.__file__)
        skin.maps, skin.relief = m["maps"], m["relief"]
        return skin
    from aquarium.tools import bigtank_turtle as U, bigtank_turtle_skin as UK
    skin = U.Skin.__new__(U.Skin)
    skin.mesh = kept("turtle-mesh", lambda: U.shape(1.0), U.__file__, UK.__file__)
    m = kept("turtle-2048", lambda: dict(zip(("maps", "relief"), UK.maps(2048))), UK.__file__, U.__file__)
    skin.maps, skin.relief = m["maps"], m["relief"]
    return skin


def views(panes):
    """The TVs as the world is given them: each one's lower left, lower right and upper left corners, and its eye."""
    out = []
    for p in panes.values():
        half = np.array([p["width"] / 2, 0, 0])
        up = np.array([0, p["width"] * H / W / 2, 0])
        out.append({"ll": list(p["mid"] - half - up), "lr": list(p["mid"] + half - up), "ul": list(p["mid"] - half + up), "eye": list(p["eye"])})
    return out


def world(path, pane, floor, seed, first, last, events, only, panes, say=None, propel=None):
    """The scene's own world (aquarium/service/world/bigtank.py), drawn through one TV from second `first` to `last`. events: [(second, name)]: each is
    asked for from that second until the world takes it. only: nothing happens but what is asked for. A .png: the still at `first`."""
    from aquarium.service.world import bigtank
    w = bigtank.World(None, seed, views(panes), propel=propel)
    events, skins = sorted(events), {}
    film = Film(path) if path.endswith(".mp4") else None
    for i in range(int(last * FPS) + 1):
        while w.t < i / FPS:
            if w.tick % 30 == 0:
                if only:
                    w.next = {k: 1e9 for k in w.next}
                while events and w.t >= events[0][0] and w.event(events[0][1]):
                    events.pop(0)
            w.step()
        if say and i % FPS == 0:
            say(w)
        if i < int(first * FPS):
            continue
        things = []
        for a, s in zip(w.animals, w.kind):
            if a.kind not in skins:
                skins[a.kind] = skin_for(s["make"], a.kind)
            things.append((skins[a.kind], a.body(skins[a.kind].mesh["points"]), a.A))
        pic = picture(things, pane, i / FPS, floor)
        if film is None:
            return save(pic, path)
        film.add(pic)
    film.close()


def picture(things, pane, t, floor, size=(W, H)):
    """things: (Skin, points now in the tank, body axes as columns right, up, tail)."""
    w, h = size[0] * SS, size[1] * SS
    eye, mid, width = pane["eye"], pane["mid"], pane["width"]
    out, zb, ids, bary = np.empty((h, w, 3)), np.zeros((h, w)), np.full((h, w), -1), np.empty((h, w, 2))
    first, rows = 0, []
    for skin, P, axes in things:
        F = skin.mesh["faces"]
        k = eye[2] - P[:, 2]
        s = eye[2] / np.maximum(k, 1e-3)
        scr = np.stack([((eye[0] + (P[:, 0] - eye[0]) * s - mid[0]) / width + .5) * w, (.5 - (eye[1] + (P[:, 1] - eye[1]) * s - mid[1]) / (width * h / w)) * h], 1)
        cover(scr, k, F, first, zb, ids, bary)
        rows.append((first, skin, P, axes))
        first += len(F)
    for first, skin, P, axes in rows:
        m = skin.mesh
        shade(out, first, ids, bary, P, normals(P, m["faces"]), m["faces"], m["colours"], m["flat"], m["skin"], skin.maps, skin.relief, skin.across, axes,
              skin.half, skin.length, eye, t, T.LIGHT, T.WATER, T.LOSS)
    return finish(out, zb, *T.background(size, t, pane, floor), eye[2], T.LOSS, CURVE, NOISE, SS, int(t * 7919 * FPS))


class Film:
    def __init__(self, path, size=(W, H)):
        self.p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(FPS),
                                   "-i", "-", "-c:v", "libx264", "-threads", "1", "-crf", "17", "-preset", "fast", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)

    def add(self, pic):
        self.p.stdin.write(pic.tobytes())

    def close(self):
        self.p.stdin.close()
        if self.p.wait():
            raise SystemExit("ffmpeg failed")


def save(pic, path):
    from PIL import Image
    Image.fromarray(pic).save(path)


def main():
    kind, path, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
    panes, floor = T.panes()
    if kind == "belly":
        skin = Skin(rest[0] if rest else "reef", 361, 130)
        axes = B.turn(np.pi + .07, np.radians(82), 0)               # climbing the glass: its underside to the viewer
        P = M.stroke(skin.mesh["points"], 0, held=1) * 1.59
        pane = {"eye": np.array([0, 0, 2.5]), "mid": np.zeros(3), "width": 1.65}
        return save(picture([(skin, P @ axes.T + [0, -.05, -2.6], axes)], pane, 1.0, floor, (1280, 720)), path)
    pane = panes[rest[0]]
    if kind == "world":
        events = [(float(e.split("@")[1]), e.split("@")[0]) for e in rest[4:] if "@" in e]
        return world(path, pane, floor, int(rest[1]), float(rest[2]), float(rest[3]), events, "only" in rest[4:], panes, propel=next((a.split("=")[-1] for a in rest[4:] if a == "body" or a.startswith("body=")), None))
    first, last = (int(FPS * float(x)) for x in (rest[1:3] if len(rest) > 2 else (0, 40)))
    mantas, skins = B.cast([p["mid"][0] for p in panes.values()]), {}
    film = Film(path) if path.endswith(".mp4") else None
    for i in range(last):
        for m in mantas:
            for _ in range(2):
                m.step(1 / FPS / 2)
        if i < first:
            continue
        for m in mantas:
            skins.setdefault(m.kind, Skin(m.kind))
        pic = picture([(skins[m.kind], m.body(skins[m.kind].mesh["points"]), m.A) for m in mantas], pane, i / FPS, floor)
        if film is None:
            return save(pic, path)
        film.add(pic)
    film.close()


if __name__ == "__main__":
    main()
