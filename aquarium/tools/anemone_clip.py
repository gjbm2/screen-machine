"""A cheap picture of the anemones, on the processor: judge their shape and movement before Unreal is asked. Sun, its shadow, sky, light
through the flesh. Both sorts from open to shut:

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.anemone_clip sheet.png
"""
from __future__ import annotations

import sys

import numba as nb
import numpy as np

from aquarium.tools import anemone_shape as A


@nb.njit(cache=True, fastmath=True)
def raster(P, F, att, W, H, z, buf):
    """P: x y in pixels, depth. Nearest wins; att interpolated flat enough at this size."""
    for f in range(len(F)):
        a, b, c = F[f]
        x0, y0, x1, y1, x2, y2 = P[a, 0], P[a, 1], P[b, 0], P[b, 1], P[c, 0], P[c, 1]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        for y in range(max(0, int(np.ceil(min(y0, y1, y2)))), min(H - 1, int(max(y0, y1, y2))) + 1):
            for x in range(max(0, int(np.ceil(min(x0, x1, x2)))), min(W - 1, int(max(x0, x1, x2))) + 1):
                w1 = ((x - x0) * (y2 - y0) - (x2 - x0) * (y - y0)) / area
                w2 = ((x1 - x0) * (y - y0) - (x - x0) * (y1 - y0)) / area
                w0 = 1 - w1 - w2
                if w0 < 0 or w1 < 0 or w2 < 0:
                    continue
                d = w0 * P[a, 2] + w1 * P[b, 2] + w2 * P[c, 2]
                if d < z[y, x]:
                    z[y, x] = d
                    for k in range(att.shape[1]):
                        buf[y, x, k] = w0 * att[a, k] + w1 * att[b, k] + w2 * att[c, k]


@nb.njit(cache=True, fastmath=True)
def finish(z, buf, sm, sun, sx, sy, eye, per, ss, pic):
    h, w = z.shape
    M = len(sm)
    for y in range(h):
        f = 1.5 - 0.8 * y / h
        for x in range(w):
            r, g, b = .02 * f, .10 * f, .19 * f
            if z[y, x] < 1e9:
                q = buf[y, x]
                n = q[:3] / max(np.sqrt(q[0] ** 2 + q[1] ** 2 + q[2] ** 2), 1e-6)
                p0, p1, p2 = q[8], q[9], q[10]
                i = min(max(int(M / 2 + per * (p0 * sy[0] + p1 * sy[1] + p2 * sy[2])), 0), M - 1)
                j = min(max(int(M / 2 + per * (p0 * sx[0] + p1 * sx[1] + p2 * sx[2])), 0), M - 1)
                behind = -(p0 * sun[0] + p1 * sun[1] + p2 * sun[2]) - sm[i, j]
                lit = 1.0 if behind < 0.006 else 0.0
                nl = n[0] * sun[0] + n[1] * sun[1] + n[2] * sun[2]
                v0, v1, v2 = eye[0] - p0, eye[1] - p1, eye[2] - p2
                L = np.sqrt(v0 * v0 + v1 * v1 + v2 * v2)
                v0, v1, v2 = v0 / L, v1 / L, v2 / L
                gr = 1 - min(max(n[0] * v0 + n[1] * v1 + n[2] * v2, 0.0), 1.0)
                h0, h1, h2 = v0 + sun[0], v1 + sun[1], v2 + sun[2]
                L = np.sqrt(h0 * h0 + h1 * h1 + h2 * h2)
                sp = max((n[0] * h0 + n[1] * h1 + n[2] * h2) / L, 0.0) ** 40 * 0.25 * lit * q[7]
                k = 2.3 * lit * max(nl, 0.0) + q[7] * 1.1 * np.exp(-max(behind, 0.0) / 0.02) * min(max(0.35 - 0.65 * nl, 0.0), 1.0) + 0.25 * gr ** 3 * q[6]
                am = q[6] * (0.55 + 0.35 * n[2])
                a = min(max((z[y, x] - 1.5) / 14, 0.0), 0.6)
                r, g, b = ((q[3] * (k + .75 * am) + sp) * (1 - a) + r * a, (q[4] * (k + .95 * am) + sp) * (1 - a) + g * a, (q[5] * (k + 1.1 * am) + sp) * (1 - a) + b * a)
            pic[y // ss, x // ss, 0] += r; pic[y // ss, x // ss, 1] += g; pic[y // ss, x // ss, 2] += b
    for y in range(h // ss):
        for x in range(w // ss):
            for c in range(3):
                e = pic[y, x, c] / (ss * ss) * 1.15
                pic[y, x, c] = min(e / (1 + 0.35 * e), 1.0) ** (1 / 2.2) * 255


LOOKS = A.FORMS


def shade(kind, look, v, n, t, ring_turn):
    col, foot, mid, tip = (np.array(c) for c in LOOKS[kind][look])
    u = t[:, 0:1]
    body = v[:, 2:3] < 0
    s = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
    c = foot + (mid - foot) * s(0.0, 0.55, u)
    if kind == "magnifica":
        c = c + (tip - c) * s(0.86, 0.95, u)
    else:                                   # pale round the swelling, a darker nipple with a rosy end
        c = c + (tip - c) * np.clip(t[:, 1:2] * 1.3, 0, 1)
        c = c + (np.array([.34, .16, .20]) - c) * s(0.93, 0.98, u) * 0.7
    ring, turn = v[:, 0:1], v[:, 1:2]
    warts = 0
    bc = np.where(ring <= 1, col * (0.75 + 0.35 * ring), foot * 1.6)
    c = np.where(body, bc, c)
    ao = np.where(body, np.where(ring <= 1, 1.0 - 0.45 * s(0.75, 1.0, ring), 0.30), 0.22 + 0.78 * s(0.0, 0.75, u))
    return c, ao


_room = {}


def room(name, shape, value):
    a = _room.get((name, shape))
    if a is None:
        a = _room[(name, shape)] = np.empty(shape, np.float32)
    a[:] = value
    return a


def draw(items, W=960, H=540, ss=2, eye=(0, -3.0, 0.45), look_at=(0, 0, 0.12), width=0.9, ground=False):
    """items: (points in metres z up, normals, faces, colour, ao, soft). width: metres across the picture at look_at."""
    eye, at = np.array(eye, float), np.array(look_at, float)
    fwd = at - eye; dist = np.linalg.norm(fwd); fwd /= dist
    right = np.cross(fwd, [0, 0, 1]); right /= np.linalg.norm(right); upv = np.cross(right, fwd)
    w, h = W * ss, H * ss
    fpx = w * dist / width
    if ground is not False:                                 # how high it is, m
        gx, gy = np.meshgrid(np.linspace(-1.5, 1.5, 121), np.r_[np.linspace(-1.5, 0.8, 93), 1.2, 2, 4, 8])   # small cells: raster's depth is straight across each
        k = np.arange(gx.size).reshape(gx.shape); a, b, c, d = k[:-1, :-1].ravel(), k[:-1, 1:].ravel(), k[1:, 1:].ravel(), k[1:, :-1].ravel()
        items = items + [(np.stack([gx.ravel(), gy.ravel(), np.full(gx.size, ground)], -1), np.tile([0, 0, 1.0], (gx.size, 1)), np.concatenate([np.stack([a, b, c], -1), np.stack([a, c, d], -1)]).astype(np.int32),
                          np.tile([.20, .17, .12], (gx.size, 1)), np.ones((gx.size, 1)), np.zeros((gx.size, 1)))]
    z, buf = room('z', (h, w), np.inf), room('buf', (h, w, 11), 0)
    sun = np.array([-0.45, -0.35, 0.82]); sun /= np.linalg.norm(sun)
    sx = np.cross(sun, [0, 1, 0]); sx /= np.linalg.norm(sx); sy = np.cross(sun, sx)
    M, per = 1000, 1000 / 1.0
    sm, dummy = room('sun', (M, M), np.inf), room('none', (M, M, 1), 0)
    for p, n, f, c, ao, soft in items:
        q = p - eye
        d = q @ fwd
        P = np.stack([w / 2 + fpx * (q @ right) / d, h / 2 - fpx * (q @ upv) / d, d], -1)
        raster(P, f, np.concatenate([n, c, ao, soft, p], -1), w, h, z, buf)
        if c is not None and soft.any():
            raster(np.stack([M / 2 + per * (p @ sx), M / 2 + per * (p @ sy), -(p @ sun)], -1), f, np.zeros((len(p), 1)), M, M, sm, dummy)
    pic = room("pic", (H, W, 3), 0)
    finish(z, buf, sm, sun, sx, sy, eye, per, ss, pic)
    return pic.astype(np.uint8)


_mesh = {}


def anemone(kind, look=0, size=0.56, at=(0, 0, 0), **state):
    if kind not in _mesh:
        _mesh[kind] = A.names(kind)
    v, f = _mesh[kind]
    p, n, t = A.pose(kind, v, **state)
    c, ao = shade(kind, look, v, n, t, None)
    return (p * 0.01 * size + np.array(at)).astype(float), n.astype(float), f, c, ao, np.ones((len(p), 1))


if __name__ == "__main__":
    from PIL import Image
    rows = []
    for kind, size in (("magnifica", .56), ("quadricolor", .30)):
        row = [draw([anemone(kind, 0, size, open_=o, clock=.1, amp=.5, angle=1.0)], 480, 400, width=size * 1.25, look_at=(0, 0, .22 * size)) for o in (1, .75, .5, .25, 0)]
        rows.append(np.concatenate(row, 1))
        print(kind, len(A.names(kind)[0]), len(A.names(kind)[1]))
    Image.fromarray(np.concatenate(rows, 0)).save(sys.argv[1] if len(sys.argv) > 1 else "sheet.png")
