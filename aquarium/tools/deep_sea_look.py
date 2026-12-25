"""Stills of the deep sea's shapes with their maps, beside the photographs, and through the real panes with the view's own lamps. The processor; no Unreal.

    G=aquarium/tools/builder_cpu.sh; L="python -W ignore -m aquarium.tools.deep_sea_look"
    $G $L round NAME [map size]     # NAME_photos.jpg: the anglerfish in the photographs' and the film's own attitudes, each beside its photograph
    $G $L pane NAME [map size]      # NAME_pane.jpg: through the real glass at life size: near, and at the far end
    $G $L sides NAME [map size]     # NAME_sides.jpg: six sides in plain light
    $G $L gear NAME [map size]      # NAME_gear.jpg: the sphere's gear in plain light and in both windows
    $G $L contact NAME GEARNAME     # <workspace>/review/deep-sea-shapes/shapes.jpg, from the sheets above
Everything goes to <workspace>/assets/deep-sea/shapes/ (the photographs are other people's: never into the repo).

What is drawn as the engine will: normals from the normal map in the maps' own directions, light that goes a little round and into the skin (more where it is
`clear`), clear fans over what is behind them, shut-in places darker, a cast shadow from each lamp. Not here: light scattered back and forth in the mouth,
the lure's light on the brow.
"""
from __future__ import annotations

import sys
from collections import namedtuple

import numpy as np
from numba import njit
from PIL import Image, ImageDraw

from aquarium.tools import deep_sea_angler as A
from aquarium.tools import deep_sea_motion as M
from aquarium.tools import deep_sea_sketch as SK
from aquarium.tools import scene_film as F

# a thing to draw: its points now, faces, uv in points of its maps, the maps, which faces are clear skins, which points shine
Thing = namedtuple("Thing", "P F uv maps clear glow same")
# a lamp: its place, what it sends (three colours), the way it points and the angle to half brightness (None: all round), and whether distance weakens it
Lamp = namedtuple("Lamp", "at colour aim half falls")
Scene = namedtuple("Scene", "lamps low high absorb k")           # light from all round, from below and from above; loss per metre of a lamp's light; exposure


def out_dir():
    from aquarium.tools.scene_glb import folder
    p = folder("deep-sea") / "shapes"
    p.mkdir(exist_ok=True)
    return p


def refs():
    from aquarium.tools.scene_glb import folder
    return folder("deep-sea") / "references"


@njit(cache=True, fastmath=True)
def _gather(ids, bary, first, P, N, Fc, uv, col, nor, rgh, sht, clr, glow, pix, oP, oN, oC, oE):
    """For every point of the picture that shows this thing: its place, its normal with the relief in it, its colour, and (rough, shut, clear, glow)."""
    h, w = ids.shape
    mh, mw = rgh.shape
    m = 0
    for y in range(h):
        for x in range(w):
            i = ids[y, x] - first
            if i < 0 or i >= len(Fc):
                continue
            a, b, c = Fc[i]
            u, v = bary[y, x]
            q = 1 - u - v
            for k in range(3):
                oP[m, k] = P[a, k] * u + P[b, k] * v + P[c, k] * q
                oN[m, k] = N[a, k] * u + N[b, k] * v + N[c, k] * q
            fx = min(max(uv[a, 0] * u + uv[b, 0] * v + uv[c, 0] * q - .5, 0.0), mw - 1.001)
            fy = min(max(uv[a, 1] * u + uv[b, 1] * v + uv[c, 1] * q - .5, 0.0), mh - 1.001)
            j0, i0 = int(fx), int(fy)
            e, g = fx - j0, fy - i0
            w00, w01, w10, w11 = (1 - e) * (1 - g), e * (1 - g), (1 - e) * g, e * g
            r = np.zeros(3)
            for k in range(3):
                oC[m, k] = col[i0, j0, k] * w00 + col[i0, j0 + 1, k] * w01 + col[i0 + 1, j0, k] * w10 + col[i0 + 1, j0 + 1, k] * w11
                r[k] = nor[i0, j0, k] * w00 + nor[i0, j0 + 1, k] * w01 + nor[i0 + 1, j0, k] * w10 + nor[i0 + 1, j0 + 1, k] * w11
            oE[m, 0] = rgh[i0, j0] * w00 + rgh[i0, j0 + 1] * w01 + rgh[i0 + 1, j0] * w10 + rgh[i0 + 1, j0 + 1] * w11
            oE[m, 1] = sht[i0, j0] * w00 + sht[i0, j0 + 1] * w01 + sht[i0 + 1, j0] * w10 + sht[i0 + 1, j0 + 1] * w11
            oE[m, 2] = clr[i0, j0] * w00 + clr[i0, j0 + 1] * w01 + clr[i0 + 1, j0] * w10 + clr[i0 + 1, j0 + 1] * w11
            oE[m, 3] = glow[a] * u + glow[b] * v + glow[c] * q
            # the map's own directions on the skin here (across, down), square to the normal
            x1, y1, x2, y2 = uv[b, 0] - uv[a, 0], uv[b, 1] - uv[a, 1], uv[c, 0] - uv[a, 0], uv[c, 1] - uv[a, 1]
            det = x1 * y2 - x2 * y1
            if abs(det) > 1e-9:
                T, B = np.zeros(3), np.zeros(3)
                for k in range(3):
                    p1, p2 = P[b, k] - P[a, k], P[c, k] - P[a, k]
                    T[k] = (p1 * y2 - p2 * y1) / det
                    B[k] = (p2 * x1 - p1 * x2) / det
                nn = np.sqrt(oN[m, 0] ** 2 + oN[m, 1] ** 2 + oN[m, 2] ** 2) + 1e-12
                n = oN[m] / nn
                for V in (T, B):
                    d = V[0] * n[0] + V[1] * n[1] + V[2] * n[2]
                    V -= d * n
                    V /= np.sqrt(V[0] ** 2 + V[1] ** 2 + V[2] ** 2) + 1e-12
                for k in range(3):
                    oN[m, k] = n[k] * r[2] + T[k] * r[0] + B[k] * r[1]
            pix[m] = y * w + x
            m += 1
    return m


@njit(cache=True, fastmath=True)
def _shaded(P, at, right, up, ahead, zb, scale, n, far, bias):
    """0 in a lamp's shadow .. 1 in its light, soft over three points of its picture."""
    out = np.ones(len(P))
    for i in range(len(P)):
        dx, dy, dz = P[i, 0] - at[0], P[i, 1] - at[1], P[i, 2] - at[2]
        d = dx * ahead[0] + dy * ahead[1] + dz * ahead[2]
        x = (dx * right[0] + dy * right[1] + dz * right[2]) * scale + n / 2
        y = (dx * up[0] + dy * up[1] + dz * up[2]) * scale + n / 2
        s, m = 0.0, 0
        for a in range(-2, 3):
            for b in range(-2, 3):
                j, k = int(x) + a, int(y) + b
                if 0 <= j < n and 0 <= k < n:
                    z = zb[k, j]
                    s += 1.0 if z <= 0 or d + far < 1 / z + bias else 0.0
                    m += 1
        out[i] = s / m if m else 1.0
    return out


def _unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def normals(T):
    """Normals shared by the points that lie at one place (the charts' borders)."""
    N = F.normals(np.ascontiguousarray(T.P), T.F)
    if T.same is None:
        return N
    s = np.zeros((T.same.max() + 1, 3))
    np.add.at(s, T.same, N)
    N = _unit(s)[T.same]
    return A.joined(N) if T.same is _same.get("same") else N                                      # the fish: its body runs out into its tail fan


class Shade:
    """What each lamp sees of the opaque things, for their shadows."""

    def __init__(self, things, lamps, n=1100):
        P = np.concatenate([t.P for t in things])
        self.mid = (P.min(0) + P.max(0)) / 2
        self.r = float(np.linalg.norm(P - self.mid, axis=1).max()) * 1.02
        self.n, self.scale, self.maps = n, n / 2 / self.r, []
        self.bias = max(.0035, 9 * self.r / n)                                                    # a surface seen edge-on by the lamp must not shade itself
        self.far = self.r * 2 + 1.0
        for l in lamps:
            ahead = _unit(self.mid - np.asarray(l.at, float))
            right = _unit(np.cross(ahead, [.13, .97, .21]))
            up = np.cross(right, ahead)
            zb, ids, bary = np.zeros((n, n)), np.full((n, n), -1), np.empty((n, n, 2))
            for t in things:
                q = t.P - self.mid
                scr = np.stack([q @ right * self.scale + n / 2, q @ up * self.scale + n / 2], 1)
                F.cover(scr, q @ ahead + self.far, np.ascontiguousarray(t.F[~t.clear]), 0, zb, ids, bary)
            self.maps.append((right, up, ahead, zb))

    def light(self, i, P):
        right, up, ahead, zb = self.maps[i]
        return _shaded(P, self.mid, right, up, ahead, zb, self.scale, self.n, self.far, self.bias)


WRAP = np.array([.52, .30, .22])                      # how far round the skin each colour of the light goes


def lit(P, N, C, E, thin, eye, scene, shade):
    """The light each point sends to the eye, linear, before the water between."""
    V = _unit(eye - P)
    N = _unit(N)
    side = np.where((N * V).sum(1) < 0, -1.0, 1.0)
    N = N * np.where(thin, side, 1.0)[:, None]
    rough, shut, clear, glow = E.T
    web = np.where(thin, np.clip((clear - .06) / .34, 0, 1), 0.0)                                 # where the body's skin runs out onto a fan it is lit as skin
    up = (N[:, 1] * .5 + .5)[:, None]
    open_ = (1 - .92 * np.clip(shut, 0, 1))[:, None]
    amb = (scene.high * up + scene.low * (1 - up)) * open_
    out = C * amb
    w = WRAP * (.45 + .55 * clear)[:, None]
    for i, l in enumerate(scene.lamps):
        to = np.asarray(l.at, float) - P
        r = np.linalg.norm(to, axis=1)
        L = to / r[:, None]
        e = np.ones(len(P))
        if l.half is not None:
            off = np.degrees(np.arccos(np.clip(-L @ _unit(np.asarray(l.aim, float) - l.at), -1, 1)))
            e = np.exp(-.693 * (off / l.half) ** 2)
        if l.falls:
            e = e / np.maximum(r * r, .02)
        e = e[:, None] * np.asarray(l.colour, float) * np.exp(-np.asarray(scene.absorb) * r[:, None])
        ndl = (N * L).sum(1)
        s = shade.light(i, P) if shade is not None else np.ones(len(P))
        s = (s + web * .5 * (1 - s))[:, None]
        round_ = np.clip((ndl[:, None] + w) / (1 + w), 0, 1) ** 1.35
        d = web[:, None] * (.28 + .55 * np.abs(ndl)[:, None]) + (1 - web[:, None]) * round_
        soft = s + (1 - s) * w * .30                                                              # a little light comes through into its own shadow
        out = out + C / np.pi * e * d * soft * (.35 + .65 * open_)
        H = _unit(L + V)
        p = 2 / np.clip(rough, .12, 1) ** 4 - 2
        gloss = .0055 * (p + 2) / 8 * np.clip((N * H).sum(1), 0, 1) ** p * np.clip(ndl, 0, 1) / np.pi * 1.6
        out = out + (gloss[:, None] * e) * s * open_
    rim = (1 - np.clip((N * V).sum(1), 0, 1)) ** 4
    out = out + (rim * (.018 + .07 * clear))[:, None] * scene.high * open_
    return np.where((glow > .5)[:, None], np.maximum(out, C * 3.2 / scene.k), out)


Camera = namedtuple("Camera", "eye ll right up toward width height glass")


def pane_camera(pane, part=None):
    """A real pane, or a part of it (left, bottom, width, height as shares)."""
    c = Camera(*F.frame(pane))
    if part is None:
        return c
    l, b, w, h = part
    return c._replace(ll=c.ll + c.right * c.width * l + c.up * c.height * b, width=c.width * w, height=c.height * h)


def camera(mid, size, wide, far=1.6):
    """An eye on the +z side looking along -z at `mid`, a picture `wide` metres across there."""
    w = wide
    h = w * size[1] / size[0]
    mid = np.asarray(mid, float)
    return Camera(mid + [0, 0, far], mid - [w / 2, h / 2, 0], np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0]), w, h, far)


def draw(things, cam, size, scene, back, veil=None, loss=None, ss=2, hide=None, shadows=True, tone=True, glass=None):
    """The picture (h x w x 3 bytes). back, veil: h x w x 3, linear, as the screen shows them. hide(x, y index arrays, metres behind the glass) -> what the set covers."""
    w, h = size[0] * ss, size[1] * ss
    shade = Shade(things, scene.lamps) if shadows else None
    up2 = lambda a: np.repeat(np.repeat(np.broadcast_to(a, (size[1], size[0], 3)), ss, 0), ss, 1).astype(np.float64)
    pic = up2(back)
    fog = up2(veil) if veil is not None else None

    def layer(clear, over=None):
        zb, ids, bary = np.zeros((h, w)), np.full((h, w), -1), np.zeros((h, w, 2))
        first, rows = 0, []
        for t in things:
            f = np.ascontiguousarray(t.F[t.clear == clear])
            if not len(f):
                continue
            rel = cam.eye - t.P
            k = rel @ cam.toward
            hit = cam.eye - rel * (cam.glass / np.maximum(k, 1e-3))[:, None] - cam.ll
            scr = np.stack([hit @ cam.right / cam.width * w, (1 - hit @ cam.up / cam.height) * h], 1)
            F.cover(scr, np.ascontiguousarray(k), f, first, zb, ids, bary)
            rows.append((first, t, f))
            first += len(f)
        if over is not None:
            ids[over >= zb] = -1
        for first, t, f in rows:
            n = int(((ids >= first) & (ids < first + len(f))).sum())
            if not n:
                continue
            m = t.maps
            k = m["rough"].shape[0] / A.SIZE if t.uv.max() > 2 else m["rough"].shape[0]
            pix, oP, oN, oC, oE = np.empty(n, np.int64), np.empty((n, 3)), np.empty((n, 3)), np.empty((n, 3)), np.empty((n, 4))
            _gather(ids, bary, first, np.ascontiguousarray(t.P), normals(t), f, np.ascontiguousarray(t.uv * k), m["colour"], m["normal"], m["rough"], m["shut"], m["clear"],
                    np.ascontiguousarray(t.glow), pix, oP, oN, oC, oE)
            c = lit(oP, oN, oC, oE, np.full(n, clear), cam.eye, scene, shade)
            v = 1 - np.exp(-np.clip(c * scene.k, 0, None) * 1.15) if tone else c * scene.k
            deep = np.maximum((cam.eye - oP) @ cam.toward - (cam.glass if glass is None else glass), 0)
            if fog is not None:
                keep = np.exp(-np.asarray(loss) * deep[:, None])
                v = v * keep + fog.reshape(-1, 3)[pix] * (1 - keep)
            a = 1 - oE[:, 2] if clear else np.ones(n)
            if hide is not None:
                a = np.where(hide(pix // w // ss, pix % w // ss, deep), 0, a)
            p = pic.reshape(-1, 3)
            p[pix] = p[pix] * (1 - a[:, None]) + v * a[:, None]
        return zb
    zb = layer(False)
    layer(True, zb)
    pic = pic.reshape(size[1], ss, size[0], ss, 3).mean((1, 3))
    code = F.CURVE[(np.sqrt(np.clip(pic, 0, 1)) * 4095).astype(int)] + np.random.default_rng(1).uniform(0, 1, pic.shape)
    return np.clip(code, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------------------------------------------------------ the anglerfish

_same = {}


def angler(R, X, pose=None, jaw=0.0, size=2048):
    from aquarium.tools import deep_sea_angler_skin as K
    f = A.angler()
    if "same" not in _same:
        _, s = np.unique(np.round(f["base"] * (1 + 7 * (f["part"][:, None] > 0)) + 3 * f["part"][:, None] + 20 * f["kind"][:, None] * [1, 0, 0], 6), axis=0, return_inverse=True)
        own = f["kind"] > 0
        s = s.ravel()
        s[own] = s.max() + 1 + np.arange(own.sum())                                               # only the skin has borders to hide
        _, s = np.unique(s, return_inverse=True)
        _same["same"] = s
    P = A.posed(f, pose or A.still(), 0, jaw) @ np.asarray(R).T + X
    clear = (f["kind"][f["F"]] == 4).any(1) & ~((f["part"][f["F"]] == 1) & (f["s"][f["F"]] < .36)).all(1)     # the tail fan's root is the body's own thick skin
    shines = (f["kind"] == 6) & (f["s"] > .68)
    return Thing(np.ascontiguousarray(P), f["F"], np.ascontiguousarray(f["uv"]), K.maps(size), clear, shines.astype(float), _same["same"])


def facing(tail, back, roll=0.0):
    """Axes as columns (right, up, tail) from where its tail and its back point, in a picture's own directions (right, up, toward the viewer)."""
    t = _unit(tail)
    b = _unit(np.asarray(back, float) - t * (np.asarray(back, float) @ t))
    return np.stack([np.cross(b, t), b, t], 1)


def live(q=.0, amp=.42, fan=.75, open_=.75, phi=.25):
    p = A.still(fan, open_)
    p["q"][:], p["amp"][:], p["phi"][:] = q, amp, phi
    return p


def strobe(back, k=1.0, from_=(-.7, .9, 1.7), power=9.0, tint=(1, .96, .90)):
    """Two flashes beside a camera, and the water's own light all round."""
    b = np.asarray(back, float)
    return Scene([Lamp(np.array(from_, float), np.array(tint) * power, None, None, False), Lamp(np.array([1.2, -.4, 1.5]), np.array(tint) * power * .35, None, None, False)],
                 b * .5 + .03, b * 1.6 + .05, np.zeros(3), k)


WATER = {"film": np.array([.0075, .013, .028]), "tenerife": np.array([.004, .09, .36]), "black": np.array([.0004, .0004, .0005])}

# (title, the photograph and the part of it shown, how ours is held, its jaw, the picture's middle and width in metres, water, exposure, pose)
VIEWS = (
    ("off Tenerife", ("photos_large/i468285045.jpg", (60, 40, 960, 620)), facing((.985, -.10, -.10), (.10, .99, .06)), -.10, (.055, -.005), .62, "tenerife", 1.15, dict(q=.05, amp=.25, open_=.8, phi=-.2)),
    ("film 0:17.2", ("film/cut/sd_17.2.png", (560, 60, 940, 640)), facing((.03, .955, .30), (0, -.30, .955)), .0, (.0, .035), .37, "film", 1.25, dict(q=.10, amp=.62)),
    ("film 0:26.5", ("film/cut/sd_26.5.png", (600, 0, 1120, 640)), facing((.06, .95, .28), (-.86, -.10, .48)), .0, (.02, .055), .44, "film", 1.25, dict(q=.45, amp=.55)),
    ("film 0:30", ("film/cut/sd_30.png", (240, 180, 760, 720)), facing((.36, .90, .22), (-.88, .28, .36)), .05, (.05, .11), .46, "film", 1.25, dict(q=.7, amp=.5)),
    ("evolbyo, face", ("photos_large/i776514846.jpg", (0, 0, 1024, 683)), facing((-.90, .02, -.44), (.0, 1, .08)), .10, (.03, -.005), .40, "black", 1.0, dict(q=0, amp=.2)),
    ("evolbyo, whole", ("photos_large/i776514960.jpg", (220, 20, 940, 620)), facing((.80, .60, -.10), (-.60, .80, .05)), .10, (.075, .06), .60, "black", .45, dict(q=.3, amp=.3, fan=.3)),
)


def beside(name, size=2048, only=None):
    cells = []
    for n, (title, (file, box), R, jaw, at, wide, water, k, pose) in enumerate(VIEWS):
        if only is not None and n not in only:
            continue
        ref = Image.open(refs() / file).convert("RGB")
        ref = ref.crop(box)
        h = 720
        w = int(round(h * ref.width / ref.height))
        t = angler(R, np.zeros(3), live(**pose), jaw, size)
        cam = camera((*at, 0), (w, h), wide)
        lamp = strobe(WATER[water], k) if water != "film" else strobe(WATER[water], k, (-.15, 1.0, 1.6), 9.0, (1, .93, .84))
        pic = draw([t], cam, (w, h), lamp, WATER[water], *((WATER[water], (.50, .48, .47)) if water == "film" else ()), glass=.0)
        if water == "film":                                                                       # both brightened alike, or neither can be read
            ref, pic = (Image.fromarray(F.CURVE[(np.sqrt(np.clip(((np.asarray(im) / 255.0) ** 2.2) * 2.6, 0, 1)) * 4095).astype(int)].astype(np.uint8)) for im in (ref, pic))
            pic = np.asarray(pic)
        cell = Image.new("RGB", (2 * w + 6, h + 24), (18, 18, 20))
        cell.paste(ref.resize((w, h), Image.LANCZOS), (0, 24))
        cell.paste(Image.fromarray(pic), (w + 6, 24))
        ImageDraw.Draw(cell).text((4, 3), title + ": the photograph, then ours", fill=(230, 230, 230), font=SK.font(15))
        cell.save(out_dir() / f"{name}_{n}.jpg", quality=92)
        cells.append(cell)
        print(name, n, title, flush=True)
    sheet(cells, 2, out_dir() / f"{name}_photos.jpg")


def sheet(cells, across, path, wide=2400):
    rows = [cells[i:i + across] for i in range(0, len(cells), across)]
    W = max(sum(c.width for c in r) + 10 * (len(r) - 1) for r in rows)
    H = sum(max(c.height for c in r) + 10 for r in rows)
    out = Image.new("RGB", (W, H), (18, 18, 20))
    y = 0
    for r in rows:
        x = 0
        for c in r:
            out.paste(c, (x, y))
            x += c.width + 10
        y += max(c.height for c in r) + 10
    if out.width > wide:
        out = out.resize((wide, round(out.height * wide / out.width)), Image.LANCZOS)
    out.save(path, quality=92)
    print(path)


SIDES = (("left side", (1, 0, 0), (0, 1, 0), (.03, 0)), ("face", (0, .10, -1), (0, 1, .10), (0, 0)), ("from above", (1, 0, 0), (0, 0, 1), (.03, 0)), ("from below", (1, 0, 0), (0, 0, -1), (.03, 0)),
         ("three-quarter from in front and below", (.45, .25, -.86), (-.1, .96, .22), (.03, 0)), ("from behind", (0, 0, 1), (0, 1, 0), (0, 0)))


def sides(name, size=2048):
    cells = []
    for title, tail, back, at in SIDES:
        t = angler(facing(tail, back), np.zeros(3), A.still(), 0.0, size)
        pic = draw([t], camera((*at, 0), (760, 560), .66 if at[0] else .46, 1.8), (760, 560), strobe(np.array([.02, .03, .04]), 1.6), np.array([.10, .13, .16]))
        c = Image.fromarray(pic)
        ImageDraw.Draw(c).text((6, 4), title, fill=(255, 255, 255), font=SK.font(15))
        cells.append(c)
    sheet(cells, 3, out_dir() / f"{name}_sides.jpg")


# ------------------------------------------------------------------------------------------------------------------ through the real glass

def tv_scene(k):
    """The view's own four lamps (the sketch's), and the water's light all round."""
    return Scene([Lamp(np.array(at, float), np.full(3, float(power)), aim, half, True) for _, at, aim, half, power in SK.LAMPS], np.array([.0035, .010, .013]) / k * 1.2,
                 np.array([.006, .020, .026]) / k * 1.2, SK.ABSORB + SK.SCATTER, k)


FILM_WATER = np.ones(3)                              # the scene file's light is the film's own since 24 Dec, 20:00: nothing is put on top of it here


def through(screen, things, part, size, bare=False, lay=960, water=FILM_WATER, rim_drawn=False):
    """A part of one TV (left, bottom, width, height as shares) with these things in the water behind it."""
    panes = M.room_panes()
    L = M._layout((lay, lay * 9 // 16), bare)
    k = float(L["k"])
    back, veil, rim, z_set = (L[f"{screen}__{n}"] for n in ("back", "veil", "rim", "z_set"))
    H, W = rim.shape
    l, b, w, h = part
    box = (l * W, (1 - b - h) * H, (l + w) * W, (1 - b) * H)

    def cut(a, how=Image.BICUBIC):
        a = np.asarray(a, np.float32)
        if a.ndim == 2:
            return np.array(Image.fromarray(a).resize(size, how, box=box))
        return np.stack([np.array(Image.fromarray(a[..., c]).resize(size, how, box=box)) for c in range(3)], -1)
    rim_, z_ = cut(rim, Image.NEAREST) > .5, cut(np.maximum(z_set, -1e6), Image.NEAREST)
    hide = None if rim_drawn else lambda y, x, deep: rim_[y, x] | (-deep < z_[y, x])
    return draw(things, pane_camera(panes[screen], part), size, tv_scene(k), np.clip(cut(back), 0, 1) * water, np.clip(cut(veil), 0, 1) * water, M.LOSS, hide=hide)


def place(screen, across, up, deep):
    """A point `deep` metres behind the glass on the eye's line through that place of the pane (shares from the left and the bottom)."""
    c = pane_camera(M.room_panes()[screen])
    on = c.ll + c.right * c.width * across + c.up * c.height * up
    return c.eye + (on - c.eye) * (c.glass + deep) / c.glass


# through the glass: (title, screen, where: across, up, metres behind; how held; pose; the part of the pane drawn)
PANES = (("right TV, 0.7 m behind the glass", "north-screen", (.46, .50, .70), facing((.30, .88, -.35), (-.55, .42, .72)), dict(q=.1, amp=.6), (.12, .08, .62, .84)),
         ("left TV, 1.2 m", "south-screen", (.55, .55, 1.20), facing((-.35, .90, -.25), (.75, .35, .56)), dict(q=.55, amp=.6), (.22, .10, .62, .84)),
         ("right TV, 2.5 m", "north-screen", (.45, .55, 2.50), facing((.2, .93, .3), (-.8, .3, .5)), dict(q=.3, amp=.6), (.25, .25, .40, .54)),
         ("left TV, 4.5 m", "south-screen", (.60, .60, 4.50), facing((.4, .85, .3), (-.8, .4, .4)), dict(q=.8, amp=.6), (.40, .33, .40, .54)))


def pane(name, size=2048, only=None):
    cells = []
    for n, (title, screen, (a, u, d), R, pose, part) in enumerate(PANES):
        if only is not None and n not in only:
            continue
        px = (1240, int(round(1240 * part[3] * 9 / (part[2] * 16))))
        pic = Image.fromarray(through(screen, [angler(R, place(screen, a, u, d), live(**pose), 0.0, size)], part, px))
        ImageDraw.Draw(pic).text((8, 5), title, fill=(200, 200, 200), font=SK.font(16))
        pic.save(out_dir() / f"{name}_pane{n}.jpg", quality=93)
        cells.append(pic)
        print(title, flush=True)
    sheet(cells, 2, out_dir() / f"{name}_pane.jpg")


def gear(name, size=2048, only=None):
    """The sphere's gear: close to, in plain light, and both whole windows as the TVs show them."""
    from aquarium.tools import deep_sea_gear as G
    cells = []
    for n, mid, w, far in (("rail", (-2.72, -.40, -.45), .62, 1.2), ("tray", (2.93, -.38, -.80), 1.0, 1.7)):
        water = np.array([.012, .028, .040])
        lamp = strobe(water, 1.1, tuple(np.array(mid) + (-.7, 1.0, 1.3)))
        cells.append(Image.fromarray(draw([G.thing(n, size)], camera(mid, (1180, 664), w, far), (1180, 664), lamp, water)))
    for s, n, e in (("south-screen", "rail", "rim_left"), ("north-screen", "tray", "rim_right")):
        cells.append(Image.fromarray(through(s, [G.thing(n, size), G.thing(e, 512)], (0, 0, 1, 1), (1180, 664), bare=True, rim_drawn=True)))
    sheet(cells, 2, out_dir() / f"{name}_gear.jpg")


GEAR_PHOTO = "photos/c052.jpg"                         # the photograph the gear is judged by (a sphere with its ports and gear, CC BY-SA 4.0): see SOURCES_set.txt


def contact(name, gear_name):
    """<workspace>/review/deep-sea-shapes/shapes.jpg for the keeper: each thing beside its photograph, from the sheets already drawn."""
    from aquarium.tools.common import workspace
    to = workspace() / "review" / "deep-sea-shapes"
    to.mkdir(parents=True, exist_ok=True)
    row = lambda ims, h: _across([im.resize((round(im.width * h / im.height), h), Image.LANCZOS) for im in ims])
    o = lambda n: Image.open(out_dir() / n).convert("RGB")
    g = o(f"{gear_name}_gear.jpg")
    w, h = g.width, g.height
    real = Image.open(refs() / GEAR_PHOTO).convert("RGB")
    rows = [row([o(f"{name}_0.jpg"), o(f"{name}_2.jpg")], 620), row([o(f"{name}_1.jpg"), o(f"{name}_3.jpg"), o(f"{name}_5.jpg")], 560), row([o(f"{name}_4.jpg"), o(f"{name}_pane0.jpg")], 600),
            row([real, g.crop((0, 0, w // 2 - 5, h // 2 - 5)), g.crop((w // 2 + 5, 0, w, h // 2 - 5))], 460), row([g.crop((0, h // 2 + 5, w, h))], 620)]
    wide = 2400
    rows = [r.resize((wide, round(r.height * wide / r.width)), Image.LANCZOS) for r in rows]
    words = ("The anglerfish, side and three-quarter: the photograph or film frame first, ours beside it", "from in front, from behind and whole", "its face; and through the right TV's glass, 0.7 m behind it",
             "the sphere's gear: a real one, then the left window's rail and the right window's tray, in plain light", "both windows as the TVs show them, without animals")
    out = Image.new("RGB", (wide, sum(r.height + 34 for r in rows)), (18, 18, 20))
    y = 0
    for r, t in zip(rows, words):
        ImageDraw.Draw(out).text((8, y + 6), t, fill=(235, 235, 235), font=SK.font(20))
        out.paste(r, (0, y + 34))
        y += r.height + 34
    out.save(to / "shapes.jpg", quality=90)
    print(to / "shapes.jpg", out.size)


def _across(ims):
    out = Image.new("RGB", (sum(i.width for i in ims) + 10 * (len(ims) - 1), ims[0].height), (18, 18, 20))
    x = 0
    for i in ims:
        out.paste(i, (x, 0))
        x += i.width + 10
    return out


def main():
    if sys.argv[1] == "contact":
        return contact(sys.argv[2], sys.argv[3])
    what, name = sys.argv[1], sys.argv[2]
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
    only = [int(v) for v in sys.argv[4].split(",")] if len(sys.argv) > 4 else None
    if what in ("round", "pane", "gear"):
        {"round": beside, "pane": pane, "gear": gear}[what](name, size, only)
    else:
        sides(name, size)


if __name__ == "__main__":
    main()
