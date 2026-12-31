"""Stills of the penguins' view on the processor, to judge its shapes and skins beside photographs: no Unreal, no graphics card.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look study OUT.jpg [--only side,roll] [--scale .5]     # the bird as each photograph shows it, the photograph above
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look grey OUT.jpg                     # the same with no maps, for the shape alone
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look window OUT.jpg [--width 960] [--birds few|far|none] [--only south-screen]      # both TVs at life size
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look joints OUT.jpg                    # the skin where it bends the most
    SCENE_FILM_SS=1 in front draws at single size, for judging.

What it draws that aquarium/tools/scene_film.py does not (whose `cover` finds what is seen where): normal maps, maps read at the size they are seen at, wet highlights, the
pool's light from above, its pale floor's from below, and shadows. Not Unreal's picture: colour and light are settled there.
"""
from __future__ import annotations

import argparse
import functools
import sys
from collections import namedtuple

import numpy as np
from numba import njit

from aquarium.service.world import penguins_set as PS
from aquarium.tools import penguins_bird as B
from aquarium.tools import penguins_motion as M
from aquarium.tools import penguins_sketch as K
from aquarium.tools import scene_film as F

LINEAR = ((lambda a: np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4))(np.arange(256) / 255)).astype(np.float64)

# to: toward the sun, under water; sun, sky, floor: what falls on a face turned to it; loss: a metre; veil: the water's own light; net: how strong the moving net of light is
Light = namedtuple("Light", "to sun sky floor side loss veil net")


def light(veil=(.05, .47, .50), sun=2.3, sky=.85, floor=.55, side=.45, to=(.30, .90, .32), net=1.0, loss=(.30, .085, .080)):
    v = np.asarray(veil, float)
    tint = (v + .12) / (v + .12).max()
    to = np.asarray(to, float)
    return Light(to / np.linalg.norm(to), sun * np.array([.86, 1.0, .97]), sky * (.45 + .55 * tint), floor * (.25 + .75 * tint), side * (.10 + .90 * tint), np.asarray(loss, float), v, net)


class Skin:
    """Maps ready to be read at any size: colour, normal and (wet, relief, air), each a run of ever smaller copies."""

    def __init__(self, colour, normal, more):
        self.at, self.dims = [], []
        cols, nors, mors = [], [], []
        c, n, m, off = LINEAR[colour].astype(np.float32), normal.astype(np.float32), more.astype(np.float32), 0
        while True:
            h, w = c.shape[:2]
            cols.append((F.CURVE[(np.clip(c, 0, 1) ** .5 * 4095).astype(int)] + .5).astype(np.uint8).reshape(-1, 3))
            nors.append(n.astype(np.uint8).reshape(-1, 3))
            mors.append(m.astype(np.uint8).reshape(-1, 3))
            self.at.append(off)
            self.dims.append((h, w))
            off += h * w
            if min(h, w) <= 8:
                break
            c, n, m = ((a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4 for a in (c, n, m))
        self.colour, self.normal, self.more = np.concatenate(cols), np.concatenate(nors), np.concatenate(mors)
        self.at, self.dims = np.array(self.at), np.array(self.dims)


def plain(rgb):
    """A skin of one colour."""
    c = np.broadcast_to((F.CURVE[(np.clip(np.asarray(rgb, float), 0, 1) ** .5 * 4095).astype(int)]).astype(np.uint8), (16, 16, 3))
    return Skin(c, np.broadcast_to(np.uint8([128, 128, 255]), (16, 16, 3)), np.broadcast_to(np.uint8([130, 128, 0]), (16, 16, 3)))


@functools.lru_cache(8)
def skins(kind="a"):
    """The bird's two skins: (body, limbs)."""
    from aquarium.tools import penguins_bird_skin as K
    m = dict(K.maps())
    x0, y0, x1, y1 = (int(q * K.SIZE) for q in B.ATLAS["band"])                # the band's colour is the bird's own (in Unreal: the tint)
    m["limbs"] = m["limbs"].copy()
    m["limbs"][y0:y1, x0:x1] = {"a": (214, 180, 30), "b": (190, 40, 36), "c": (190, 40, 36), "young": (40, 90, 170)}[kind]
    return Skin(m[f"body_{kind}"], m["body_n"], m["body_m"]), Skin(m["limbs"], m["limbs_n"], m["limbs_m"])


def frames(P, faces, uv):
    """Each point's directions along u and v on the skin, for the normal map."""
    a, b, c = (P[faces[:, k]] for k in range(3))
    ua, ub, uc = (uv[faces[:, k]] for k in range(3))
    e1, e2, d1, d2 = b - a, c - a, ub - ua, uc - ua
    det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]
    area = np.linalg.norm(np.cross(e1, e2), axis=1)[:, None]
    tu, tv = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det, (e2 * d1[:, :1] - e1 * d2[:, :1]) / det
    U, V = np.zeros_like(P), np.zeros_like(P)
    for k in range(3):
        np.add.at(U, faces[:, k], M._unit(tu) * area)
        np.add.at(V, faces[:, k], M._unit(tv) * area)
    return M._unit(U), M._unit(V)


@njit(cache=True, fastmath=True)
def _read(buf, at, dims, lod, u, v, k):
    """One channel of a map at (u, v), read from the copy whose points are about as big as the picture's."""
    q = 0.0
    lo = int(lod)
    f = lod - lo
    for t in range(2):
        i = min(lo + t, len(at) - 1)
        g = (1 - f) if t == 0 else f
        if g <= 0:
            continue
        h, w = dims[i]
        x, y = u * w - .5, v * h - .5
        x0, y0 = int(np.floor(x)), int(np.floor(y))
        a, b = x - x0, y - y0
        x1, y1 = min(max(x0 + 1, 0), w - 1), min(max(y0 + 1, 0), h - 1)
        x0, y0 = min(max(x0, 0), w - 1), min(max(y0, 0), h - 1)
        o = at[i]
        q += g * ((buf[o + y0 * w + x0, k] * (1 - a) + buf[o + y0 * w + x1, k] * a) * (1 - b) + (buf[o + y1 * w + x0, k] * (1 - a) + buf[o + y1 * w + x1, k] * a) * b)
    return q


@njit(cache=True, fastmath=True)
def net_of_light(x, z, t):
    """The sun through a rippled surface on whatever it falls on: thin bright lines round dim cells a hand across. Mean about 1."""
    a = F.noise(x * 7.1 + t * .55 + 2 * F.noise(x * 3.3, z * 3.3 + t * .3), z * 7.1 - t * .4)
    b = F.noise(x * 11.3 - t * .5 + 9, z * 11.3 + t * .6 + 2 * F.noise(x * 4.1 + 7, z * 4.1))
    a, b = 1 - abs(2 * a - 1), 1 - abs(2 * b - 1)
    return .52 + 1.55 * a ** 7 + .95 * b ** 7


@njit(cache=True, fastmath=True)
def _shade(out, first, ids, bary, faces, P, N, U, V, uv, dark, lod, lin, colour, normal, more, at, dims, eye, to, sun, sky, floor, side, net, t, top, loss, sb, sm, sc, silver):
    h, w = ids.shape
    p, n, c, tu, tv = np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3)
    sh, sw = sb.shape
    for y in range(h):
        for x in range(w):
            i = ids[y, x] - first
            if i < 0 or i >= len(faces):
                continue
            a, b, d = faces[i]
            bu, bv = bary[y, x]
            q = 1 - bu - bv
            for k in range(3):
                p[k] = P[a, k] * bu + P[b, k] * bv + P[d, k] * q
                n[k] = N[a, k] * bu + N[b, k] * bv + N[d, k] * q
                tu[k] = U[a, k] * bu + U[b, k] * bv + U[d, k] * q
                tv[k] = V[a, k] * bu + V[b, k] * bv + V[d, k] * q
            mu, mv = uv[a, 0] * bu + uv[b, 0] * bv + uv[d, 0] * q, uv[a, 1] * bu + uv[b, 1] * bv + uv[d, 1] * q
            ao = dark[a] * bu + dark[b] * bv + dark[d] * q
            ml = min(max(lod[a] * bu + lod[b] * bv + lod[d] * q, 0.0), len(at) - 1.0)
            vx, vy, vz = eye[0] - p[0], eye[1] - p[1], eye[2] - p[2]
            far = np.sqrt(vx * vx + vy * vy + vz * vz)
            vx, vy, vz = vx / far, vy / far, vz / far
            flip = 1.0 if n[0] * vx + n[1] * vy + n[2] * vz >= -.15 else -1.0
            for k in range(3):
                c[k] = _read(colour, at, dims, ml, mu, mv, k) / 255
                c[k] = c[k] / 12.92 if c[k] <= .04045 else ((c[k] + .055) / 1.055) ** 2.4
            nx, ny, nz = (_read(normal, at, dims, ml, mu, mv, 0) - 127.5) / 127.5, (_read(normal, at, dims, ml, mu, mv, 1) - 127.5) / 127.5, (_read(normal, at, dims, ml, mu, mv, 2) - 127.5) / 127.5
            rough, air = _read(more, at, dims, ml, mu, mv, 0) / 255, _read(more, at, dims, ml, mu, mv, 2) / 255 * silver
            l = np.sqrt((n ** 2).sum()) + 1e-12
            for k in range(3):
                n[k] = (n[k] / l * nz + tu[k] * nx + tv[k] * ny) * flip
            l = np.sqrt((n ** 2).sum()) + 1e-12
            n /= l
            nv = max(n[0] * vx + n[1] * vy + n[2] * vz, .02)
            # the sun, and what stands in its way
            s0 = (p[0] * sm[0, 0] + p[1] * sm[0, 1] + p[2] * sm[0, 2] - sc[0]) * sc[2]
            s1 = (p[0] * sm[1, 0] + p[1] * sm[1, 1] + p[2] * sm[1, 2] - sc[1]) * sc[2]
            dz = 1 / (100.0 - (p[0] * to[0] + p[1] * to[1] + p[2] * to[2]) - .0045)
            lit = 0.0
            for j in range(-1, 2):
                for m in range(-1, 2):
                    iy, ix = int(s1 + j * 1.6), int(s0 + m * 1.6)
                    if 0 <= iy < sh and 0 <= ix < sw:
                        lit += 1.0 if dz >= sb[iy, ix] else 0.0
                    else:
                        lit += 1.0
            lit /= 9
            deep = max(top - p[1], 0.0)
            wave = 1 + (net_of_light(p[0] - to[0] / to[1] * p[1], p[2] - to[2] / to[1] * p[1], t) - 1) * net
            nl = n[0] * to[0] + n[1] * to[1] + n[2] * to[2]
            direct = max((nl + .12) / 1.12, 0.0) * lit * wave
            up = n[1]
            # a wet highlight: sharp where it is smooth
            hx, hy, hz = vx + to[0], vy + to[1], vz + to[2]
            hl = np.sqrt(hx * hx + hy * hy + hz * hz) + 1e-9
            nh = max((n[0] * hx + n[1] * hy + n[2] * hz) / hl, 0.0)
            al = max(rough * rough, .006)
            dd = nh * nh * (al * al - 1) + 1
            spec = al * al / (3.1416 * dd * dd) * .25 * lit * wave * max(nl, 0.0) / max(max(nl, .05) * .6 + nv * .4, .1)
            ry = 2 * nv * n[1] - vy
            fr = .022 + .978 * (1 - nv) ** 5
            shine = fr * (1 - .75 * rough)
            for k in range(3):
                dim = np.exp(-loss[k] * deep)
                amb = (sky[k] * max(up, 0.0) ** 1 + floor[k] * max(-up, 0.0) + side[k] * (1 - abs(up))) * ao
                env = sky[k] * 1.5 * max(ry, 0.0) + floor[k] * max(-ry, 0.0) + side[k] * (1 - abs(ry))
                body = c[k] * (1 - .5 * air) + .5 * .42 * air
                sheen = .05 * (1 - nv) ** 3
                out[y, x, k] = (body * (sun[k] * direct / 1.9 + amb) + (spec * .05 * (1 + 5 * air) * sun[k]) + (shine + sheen + .30 * air) * env * ao) * dim


class Body:
    """One mesh in the world: its points, which skins its points use, and how its folds are darkened."""

    def __init__(self, P, faces, uv, sheet, skins_, dark=None, silver=0.0):
        self.P, self.faces, self.uv, self.sheet, self.skins = np.ascontiguousarray(P, np.float64), np.asarray(faces, np.int64), np.ascontiguousarray(uv, np.float64), sheet, skins_
        self.dark = np.ones(len(P)) if dark is None else np.ascontiguousarray(dark, np.float64)
        self.silver = float(silver)


def _smooth(P, faces):
    """Normals shared by points at one place, so a seam of the maps does not show."""
    n = np.zeros_like(P)
    fn = np.cross(P[faces[:, 1]] - P[faces[:, 0]], P[faces[:, 2]] - P[faces[:, 0]])
    for k in range(3):
        np.add.at(n, faces[:, k], fn)
    _, same = np.unique(np.round(P, 5), axis=0, return_inverse=True)
    same = same.ravel()
    t = np.zeros((same.max() + 1, 3))
    np.add.at(t, same, n)
    out = M._unit(t[same])
    bad = np.einsum("ei,ei->e", out, M._unit(n)) < .2                              # two sheets that touch back to back keep their own
    out[bad] = M._unit(n)[bad]
    return np.ascontiguousarray(out)


def render(bodies, pane, li: Light, size, back, t=0.0, top=2.0, ss=None, through=None):
    """The picture, linear, h x w x 3, and which points show a body. `back`: (h x w x 3 what is behind, the same shape the veil). `through(P)`: where a flat picture through
    the pane must have a point for it to be seen where the porthole's dome shows it."""
    ss_ = ss or F.SS
    w, h = size[0] * ss_, size[1] * ss_
    eye, ll, right, up, toward, width, height, glass = F.frame(pane)
    zb, ids, bary, out = np.zeros((h, w)), np.full((h, w), -1), np.empty((h, w, 2)), np.zeros((h, w, 3))
    first, rows = 0, []
    every = np.concatenate([b.P for b in bodies])
    e1 = M._unit(np.cross(li.to, [.1, .2, 1.0]))
    sm = np.stack([e1, np.cross(li.to, e1)])
    a = every @ sm.T
    lo, hi = a.min(0) - .01, a.max(0) + .01
    k = min(1500 / float((hi - lo).max()), 1600.0)
    sb = np.zeros((int((hi - lo)[1] * k) + 2, int((hi - lo)[0] * k) + 2))
    for b in bodies:
        F.cover((b.P @ sm.T - lo) * k, 100.0 - b.P @ li.to, b.faces, 0, sb, np.full(sb.shape, -1), np.empty(sb.shape + (2,)))
    for b in bodies:
        V = b.P if through is None else through(b.P)
        rel = eye - V
        d = rel @ toward
        hit = eye - rel * (glass / np.maximum(d, 1e-3))[:, None] - ll
        scr = np.stack([hit @ right / width * w, (1 - hit @ up / height) * h], 1)
        F.cover(scr, d, b.faces, first, zb, ids, bary)
        rows.append((first, b, scr, d))
        first += len(b.faces)
    for first, b, scr, d in rows:
        N = _smooth(b.P, b.faces)
        U, V = frames(b.P, b.faces, b.uv)
        for s, skin in enumerate(b.skins):
            on = b.sheet[b.faces[:, 0]] == s
            if not on.any():
                continue
            pick = np.flatnonzero(on)
            f = b.faces[on]
            area = lambda q: np.abs((q[f[:, 1], 0] - q[f[:, 0], 0]) * (q[f[:, 2], 1] - q[f[:, 0], 1]) - (q[f[:, 1], 1] - q[f[:, 0], 1]) * (q[f[:, 2], 0] - q[f[:, 0], 0]))
            one = .5 * np.log2(np.maximum(area(b.uv) * skin.dims[0][0] * skin.dims[0][1], 1e-6) / np.maximum(area(scr), 1e-3))
            tot, cnt = np.zeros(len(b.P)), np.zeros(len(b.P))
            for c in range(3):
                np.add.at(tot, f[:, c], one)
                np.add.at(cnt, f[:, c], 1)
            lod = np.maximum(tot / np.maximum(cnt, 1), 0) - .25
            mine = np.full(ids.shape, -1)
            m = (ids >= first) & (ids < first + len(b.faces))
            back_to = np.full(len(b.faces), -1)
            back_to[pick] = np.arange(len(pick))
            mine[m] = back_to[ids[m] - first]
            _shade(out, 0, mine, bary, np.ascontiguousarray(f), b.P, N, U, V, b.uv, b.dark, lod, LINEAR, skin.colour, skin.normal, skin.more, skin.at, skin.dims, eye, li.to, li.sun, li.sky,
                   li.floor, li.side, li.net, t, top, li.loss, sb, sm, np.array([lo[0], lo[1], k]), b.silver)
    on = ids >= 0
    far = np.where(on, 1 / np.maximum(zb, 1e-9) - glass, 0.0)
    keep = np.exp(-li.loss * far[..., None])
    big = lambda a: np.repeat(np.repeat(a, ss_, 0), ss_, 1)
    pic = np.where(on[..., None], out * keep + big(back[1]) * (1 - keep), big(back[0]))
    avg = lambda a: a.reshape(size[1], ss_, size[0], ss_, -1).mean((1, 3))
    return avg(pic), avg(on[..., None].astype(float))[..., 0]


def screen(pic, exposure=1.0):
    """Linear light to the screen's bytes, the brightest parts rolled off."""
    a = np.maximum(pic * exposure, 0)
    a = np.where(a < .6, a, .6 + .4 * (1 - np.exp(-(a - .6) / .4)))
    return F.CURVE[(np.clip(a, 0, 1) ** .5 * 4095).astype(int)].astype(np.uint8)


def axes(yaw, pitch=0.0, roll=0.0):
    """Degrees: yaw 90 swims to the picture's right; pitch bill up; roll its right side up. Columns right, up, tail."""
    y, p, r = np.radians([yaw, pitch, roll])
    right, up, tail = np.array([np.cos(y), 0, np.sin(y)]), np.array([0, 1.0, 0]), np.array([-np.sin(y), 0, np.cos(y)])
    tail, up = tail * np.cos(p) - up * np.sin(p), up * np.cos(p) + tail * np.sin(p)
    right, up = right * np.cos(r) + up * np.sin(r), up * np.cos(r) - right * np.sin(r)
    return np.stack([right, up, tail], 1)


def camera(at, look, wide, size, tilt=0.0):
    """A plain camera as a pane: `wide` degrees across; tilt: the picture turned clockwise."""
    f = M._unit(np.asarray(look, float) - at)
    right = M._unit(np.cross(f, [0, 1.0, 0]))
    up = np.cross(right, f)
    a = np.radians(tilt)
    right, up = right * np.cos(a) - up * np.sin(a), up * np.cos(a) + right * np.sin(a)
    w = 2 * np.tan(np.radians(wide) / 2) * .05                                 # the glass 5 cm before the eye: the distance through water starts there
    h = w * size[1] / size[0]
    ll = np.asarray(at, float) + f * .05 - right * w / 2 - up * h / 2
    return {"eye": np.asarray(at, float), "ll": ll, "lr": ll + right * w, "ul": ll + up * h}


@functools.lru_cache(4)
def bird(level=0):
    return B.Bird(level)


def penguin(pose, X=(0, 0, 0), R=np.eye(3), kind="a", level=0, silver=0.0, grey=False):
    b = bird(level)
    s = (plain((.36, .36, .36)),) * 2 if grey else skins(kind)
    return Body(b.posed(pose) @ np.asarray(R).T + np.asarray(X, float), b.faces, b.uv, b.sheet, s, b.shade, silver)


# -- the bird as each photograph shows it: file, crop (left, top, right, bottom of the photograph, shares), pose, the bird's axes, camera (metres off, degrees, where it looks,
# its height against the bird), the water behind (linear) and the light
RAW = "references/photos/raw/"
VIEWS = {
    "side": dict(photo=RAW + "commons_021.jpg", by="Luna Moonshine, CC BY-SA 4.0", pose=dict(wings=((-60, 26), (-2, 70)), look=(0, .22), arch=.10, leg=(.35, .22), web=(.2, .1)),
                 R=(90, -20, 9), cam=(2.0, 25, (.045, .01), .0), veil=(.035, .20, .10), kind="a", li=dict(sun=1.6, sky=1.0, floor=.45, side=.45)),
    "roll": dict(photo=RAW + "commons_032.jpg", by="Wilfried Wittkowsky, CC BY-SA 3.0", pose=dict(wings=((-10, 40), (-30, 62)), look=(0, .16), arch=.14, leg=(-.2, -.1), web=(.55, .5)),
                 R=(-90, -20, 34), cam=(1.9, 25, (-.05, .0), .0), veil=(.25, .38, .40), kind="b", li=dict(sun=1.6, sky=1.0, floor=.6, side=.6)),
    "front": dict(photo=RAW + "commons_034.jpg", by="Frettie - Jiri Sedlacek, CC BY-SA 3.0", pose=dict(wings=((4, 14), (-30, 30)), look=(.10, .55), leg=(.9, .8), web=(.8, .5)),
                 R=(168, 10, -6), cam=(.78, 58, (.0, -.03), .02), veil=(.17, .27, .19), kind="b", li=dict(sun=1.3, sky=1.0, floor=.55, side=.5)),
    "back": dict(photo=RAW + "commons_005.jpg", by="mdid, CC BY 2.0", pose=dict(wings=((8, 30), (8, 22)), look=(.10, -.05), leg=(0, 0)),
                 R=(188, -76, 0), cam=(.95, 44, (.0, -.13), .10), veil=(.015, .28, .42), kind="a", li=dict(sun=1.6, sky=1.0, floor=.4, side=.45)),
    "belly": dict(photo="references/film/frames/10_56.9_wings-folded-back-gliding.jpg", by="film: D&B TRAVELS", pose=dict(wings=((-16, 74), (-62, 24)), look=(0, .10), arch=.06, leg=(.12, .0), web=(.3, .8)),
                 R=(-90, 34, -38), cam=(.80, 52, (.05, -.0), .0), veil=(.005, .52, .30), kind="c", li=dict(sun=2.0, sky=1.0, floor=.6, side=.5)),
    "hull": dict(photo="references/film/frames/08_50.0_a-hull-paddling-past.jpg", by="film: D&B TRAVELS", crop=(0, .33, 1, 1), pose=dict(wings=((-70, 28), (-14, 68)), look=(0, -.10), leg=(.7, .3), web=(.4, .4)),
                 R=(90, 2, 10), cam=(.80, 50, (.10, -.09), -.04), veil=(.005, .50, .28), kind="c", li=dict(sun=2.0, sky=1.0, floor=.6, side=.5)),
    "head": dict(photo=RAW + "commons_022.jpg", by="Aurelien Guichard, CC BY-SA 2.0", pose=dict(wings=((-28, 46), (-28, 46)), look=(0, .05)),
                 R=(-90, 10, 4), cam=(.80, 23, (-.255, .02), .0), veil=(.0, .36, .40), kind="c", li=dict(sun=1.5, sky=1.0, floor=.45, side=.5)),
    "dry": dict(photo=RAW + "commons_091.jpg", by="Simon, CC BY 2.0", pose=dict(wings=((-28, 46), (-28, 46)), look=(0, .0)),
                R=(-90, 8, 0), cam=(.80, 13.5, (-.262, .036), .0), veil=(.10, .09, .07), kind="a", li=dict(sun=1.3, sky=1.1, floor=.4, side=.7, net=0, loss=(0, 0, 0))),
    "top": dict(photo=RAW + "commons_051.jpg", by="Eric de Redelijkheid, CC BY-SA 2.0", pose=dict(wings=((-6, 12), (0, 0)), look=(0, -.35), leg=(.4, .4)),
                R=(160, -4, 0), cam=(1.7, 34, (.0, .0), 1.7), veil=(.14, .15, .14), kind="a", li=dict(sun=1.4, sky=1.0, floor=.4, side=.5)),
    "dive": dict(photo=RAW + "commons_039.jpg", by="nakimusi, CC BY 2.0", pose=dict(wings=((-35, 25), (10, 30)), look=(0, .22)),
                 R=(-62, -32, 0), cam=(.80, 40, (-.16, -.10), .12), veil=(.0, .55, .42), kind="b", li=dict(sun=1.7, sky=1.0, floor=.5, side=.5)),
}


def view(name, size, grey=False):
    v = VIEWS[name]
    li = light(v["veil"], **{"loss": (.10, .035, .035), **v["li"]})             # the photographs were taken in clear water
    R = axes(*v["R"])
    off, wide, (ax, ay), high = v["cam"]
    pane = camera(np.array([ax, ay + high, off if high < 1 else off * .6]), (ax, ay, 0), wide, size, v.get("tilt", 0))
    g = np.linspace(1.12, .88, size[1])[:, None, None]
    back = np.ascontiguousarray(np.broadcast_to(np.asarray(v["veil"], float) * g, (size[1], size[0], 3)))
    pic, _ = render([penguin(B.held(**v["pose"]), R=R, kind=v["kind"], silver=v.get("silver", 0.0), grey=grey)], pane, li, size, (back, back), t=1.0, top=.9)
    return screen(pic)


def photo(name, size):
    from PIL import Image
    from aquarium.tools.common import assets
    v = VIEWS[name]
    im = Image.open(assets() / "penguins" / v["photo"]).convert("RGB")
    c = v.get("crop", (0, 0, 1, 1))
    im = im.crop([int(q * d) for q, d in zip(c, (im.width, im.height) * 2)])
    k = max(size[0] / im.width, size[1] / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - size[0]) // 2, (im.height - size[1]) // 2
    return im.crop((x, y, x + size[0], y + size[1]))


def study(out, names, scale=1.0, cols=2, grey=False):
    """Photograph above, ours below, for each view."""
    from PIL import Image, ImageDraw
    w, h = int(960 * scale), int(620 * scale)
    rows = -(-len(names) // cols)
    sheet = Image.new("RGB", (cols * (w + 6), rows * (2 * h + 34)), (14, 14, 14))
    d = ImageDraw.Draw(sheet)
    for k, n in enumerate(names):
        x, y = (k % cols) * (w + 6), (k // cols) * (2 * h + 34)
        sheet.paste(photo(n, (w, h)), (x, y))
        sheet.paste(Image.fromarray(view(n, (w, h), grey)), (x, y + h + 4))
        d.text((x + 6, y + 2 * h + 10), f"{n}: above, {VIEWS[n]['by']}; below, ours", fill=(220, 220, 220))
    sheet.save(out, quality=92)
    print(out, sheet.size)


# ------------------------------------------------------------------------------------------------------------- through the porthole

POOL = dict(veil=(.085, .530, .560), sun=2.5, sky=.95, floor=.62, side=.50, to=(.34, .88, -.30), loss=(.32, .075, .066))      # bright turquoise, bluer than the phone film (keeper, 24 Dec, 14:56)


@functools.lru_cache(1)
def set_skins():
    from aquarium.tools import penguins_window as S
    m = S.maps()
    return {k: Skin(m[k], m[k + "_n"], m[k + "_m"]) for k in ("wall0", "wall1", "rim", "stone", "floor")}


@njit(cache=True, fastmath=True)
def _triplanar(out, first, ids, bary, faces, P, N, buf, nor, at, dims, side, per, spread):
    """Colour and normal of a repeating map laid on from three sides: (h, w, 3) of colour into out[..., 0:3], of the normal into out[..., 3:6]."""
    h, w = ids.shape
    for y in range(h):
        for x in range(w):
            i = ids[y, x] - first
            if i < 0 or i >= len(faces):
                continue
            a, b, d = faces[i]
            u, v = bary[y, x]
            q = 1 - u - v
            p = P[a] * u + P[b] * v + P[d] * q
            n = N[a] * u + N[b] * v + N[d] * q
            n = n / (np.sqrt((n ** 2).sum()) + 1e-12)
            wx, wy, wz = abs(n[0]) ** 3, abs(n[1]) ** 3, abs(n[2]) ** 3
            s = wx + wy + wz
            lod = min(max(np.log2(max(spread[y, x] * per, 1e-6)), 0.0), len(at) - 1.0)
            c = np.zeros(3)
            m = n * 1.0
            for ax, g in ((0, wx / s), (1, wy / s), (2, wz / s)):
                if g < .02:
                    continue
                if ax == 0:
                    tu, tv = p[2] / side, -p[1] / side
                elif ax == 1:
                    tu, tv = p[0] / side, -p[2] / side
                else:
                    tu, tv = p[0] / side + .37, -p[1] / side + .21
                tu, tv = tu - np.floor(tu), tv - np.floor(tv)
                r, e, o = _read(buf, at, dims, lod, tu, tv, 0), _read(buf, at, dims, lod, tu, tv, 1), _read(buf, at, dims, lod, tu, tv, 2)
                for k, z in ((0, r), (1, e), (2, o)):
                    z = z / 255
                    c[k] += g * (z / 12.92 if z <= .04045 else ((z + .055) / 1.055) ** 2.4)
                nx, ny = (_read(nor, at, dims, lod, tu, tv, 0) - 127.5) / 127.5, (_read(nor, at, dims, lod, tu, tv, 1) - 127.5) / 127.5
                if ax == 0:
                    m[2] += g * nx; m[1] -= g * ny
                elif ax == 1:
                    m[0] += g * nx; m[2] -= g * ny
                else:
                    m[0] += g * nx; m[1] -= g * ny
            m = m / (np.sqrt((m ** 2).sum()) + 1e-12)
            for k in range(3):
                out[y, x, k], out[y, x, 3 + k] = c[k], m[k]


@njit(cache=True, fastmath=True)
def _lay(out, buf, ids, bary, first, faces, P, eye, to, sun, sky, floor, side, t, top, loss, sb, sm, sc, count, net):
    """Light the three-sided things (floor, rock): as `_shade`, with no highlight to speak of."""
    h, w = ids.shape
    sh, sw = sb.shape
    for y in range(h):
        for x in range(w):
            i = ids[y, x] - first
            if i < 0 or i >= count:
                continue
            a, b, d = faces[i]
            u, v = bary[y, x]
            q = 1 - u - v
            p = P[a] * u + P[b] * v + P[d] * q
            nx, ny, nz = buf[y, x, 3], buf[y, x, 4], buf[y, x, 5]
            s0 = (p[0] * sm[0, 0] + p[1] * sm[0, 1] + p[2] * sm[0, 2] - sc[0]) * sc[2]
            s1 = (p[0] * sm[1, 0] + p[1] * sm[1, 1] + p[2] * sm[1, 2] - sc[1]) * sc[2]
            dz = 1 / (100.0 - (p[0] * to[0] + p[1] * to[1] + p[2] * to[2]) - .06)
            lit = 0.0
            for j in range(-2, 3):
                for m in range(-2, 3):
                    iy, ix = int(s1 + j * 1.5), int(s0 + m * 1.5)
                    lit += 1.0 if not (0 <= iy < sh and 0 <= ix < sw) or dz >= sb[iy, ix] else 0.0
            lit /= 25
            deep = max(top - p[1], 0.0)
            wave = 1 + (net_of_light(p[0] - to[0] / to[1] * p[1], p[2] - to[2] / to[1] * p[1], t) - 1) * net
            direct = max(nx * to[0] + ny * to[1] + nz * to[2], 0.0) * lit * wave
            for k in range(3):
                amb = sky[k] * max(ny, 0.0) + floor[k] * max(-ny, 0.0) + side[k] * (1 - abs(ny))
                out[y, x, k] = buf[y, x, k] * (sun[k] * direct / 1.9 + amb) * np.exp(-loss[k] * deep)


GLOW = 1.45                                   # the glass throws more sideways (sun from the floor and the surface) than it shows straight on: measured on the owner's picture


class Porthole:
    """One TV's picture of the pool at life size, for the eye of somebody standing before it: aquarium/service/world/penguins_set.py's window, with the real shapes and skins in it."""

    def __init__(self, name, width=960):
        from aquarium.tools import penguins_window as S
        self.S, self.name, self.side = S, name, 0 if name == "south-screen" else 1
        self.pane, self.size = K.panes()[0][name], (width, width * 9 // 16)
        self.glass, self.pool = PS.Glass(self.pane, K.SCENE["window"]), S.the_pool()
        mid = np.array([self.pane["mid"][0], self.pane["mid"][1], 0.0])
        P, f, uv = S.wall_mesh(self.side)
        self.wall = (P + mid, f, uv, S.glow(P, _smooth(P, f)))
        P, f, uv = S.rim_mesh()
        self.rim = (P + mid, f, uv, S.glow(P, _smooth(P, f)))
        self.solid = [("floor",) + S.floor_mesh(self.pool)[:2]]
        for rock, (at, _) in (zip(S.PLACED, self.pool.rocks)):
            P, f = S.rock(rock)
            self.solid.append(("stone", P + [at[0], float(self.pool.floor(at[:1], at[2:])[0]), at[2]], f))
        x, z = (K.GRILLE[0] + K.GRILLE[1]) / 2, -(self.pool.deep + (K.GRILLE[2] + K.GRILLE[3]) / 2)
        P, f = S.grille()
        P = P + [x, 0, z]
        P[:, 1] += self.pool.floor(P[:, 0], P[:, 2]) + .034
        self.solid.append((( .035, .037, .036), P, f))
        at, _, _ = self.pool.pipe
        P, f = S.pipe()
        self.solid.append(((.16, .165, .16), P + at, f))

    def seen(self, P):
        """Where the dome shows each point (penguins_motion.Glass), solved a few thousand at a time."""
        out = np.empty_like(P)
        for k in range(0, len(P), 6000):
            out[k:k + 6000] = self.glass.seen(P[k:k + 6000])[0]
        return out

    def _solids(self, mirror):
        """The floor, the rocks and the rest, where the dome shows them; or their doubles in the surface."""
        key = "_kept" + str(mirror)
        if not hasattr(self, key):
            rows = []
            for skin, P, f in self.solid:
                Q = P * [1, -1, 1] + [0, 2 * self.pool.top, 0] if mirror else P
                near = (P[:, 2] < -(self.pool.deep + .05)) & (np.abs(P[:, 0] - self.pane["mid"][0]) < 3.0 + .75 * -P[:, 2])
                V = np.tile(self.glass.eye + [0, 0, 1.0], (len(P), 1))
                V[near] = self.seen(Q[near])
                rows.append((skin, P, f, V))
            setattr(self, key, rows)
        return getattr(self, key)

    def _pool(self, birds, li, t, mirror):
        """The pool with its birds, linear, and how far away each point is: the picture itself, or the one the surface reflects."""
        ss_, eye, ll, right, up, toward, width, height, glass = F.SS, *F.frame(self.pane)
        w, h = self.size[0] * ss_, self.size[1] * ss_
        zb, ids, bary, out = np.zeros((h, w)), np.full((h, w), -1), np.empty((h, w, 2)), np.zeros((h, w, 3))
        rows, first = [], 0

        def put(V, f):
            rel = eye - V
            d = rel @ toward
            hit = eye - rel * (glass / np.maximum(d, 1e-3))[:, None] - ll
            scr = np.stack([hit @ right / width * w, (1 - hit @ up / height) * h], 1)
            F.cover(scr, d, f, first, zb, ids, bary)
            return scr
        solid = self._solids(mirror)
        e1 = M._unit(np.cross(li.to, [.1, .2, 1.0]))
        sm = np.stack([e1, np.cross(li.to, e1)])
        mid = np.array([self.pane["mid"][0], self.pool.top - 1, -4.0]) @ sm.T
        lo, k = mid - 5.0, 180.0
        sb = np.zeros((1800, 1800))
        for P, f in [(q[1], q[2]) for q in solid[1:]] + [(b.P, b.faces) for b in birds]:
            F.cover((P @ sm.T - lo) * k, 100.0 - P @ li.to, np.asarray(f, np.int64), 0, sb, np.full(sb.shape, -1), np.empty(sb.shape + (2,)))
        sc = np.array([lo[0], lo[1], k])
        for skin, P, f, V in solid:
            scr = put(V, np.asarray(f, np.int64))
            rows.append((first, skin, P, np.asarray(f, np.int64), V, None, scr))
            first += len(f)
        for b in birds:
            Q = b.P * [1, -1, 1] + [0, 2 * self.pool.top, 0] if mirror else b.P
            V, ok = self.glass.body(Q)
            if not ok.any():
                continue
            scr = put(V, b.faces)
            rows.append((first, b, b.P, b.faces, V, ok, scr))
            first += len(b.faces)
        far = np.where(ids >= 0, 1 / np.maximum(zb, 1e-9), 60.0)
        sk = set_skins()
        for first, skin, P, f, V, ok, scr in rows:
            if ok is None:
                N = _smooth(P, f)
                if N[:, 1].mean() < 0 and skin == "floor":
                    N = -N
                buf = np.zeros((h, w, 6))
                if isinstance(skin, str):
                    s = sk[skin]
                    side = self.S.FLOOR_SIDE if skin == "floor" else self.S.STONE_SIDE
                    spread = far / (glass / width * w) * (2.2 if skin == "floor" else 1.0)
                    _triplanar(buf, first, ids, bary, f, P, N, s.colour, s.normal, s.at, s.dims, side, s.dims[0][0] / side, spread)
                else:
                    s = plain(skin)
                    _triplanar(buf, first, ids, bary, f, P, N, s.colour, s.normal, s.at, s.dims, 1.0, 1.0, far)
                _lay(out, buf, ids, bary, first, f, P, eye, li.to, li.sun, li.sky, li.floor, li.side, t, self.pool.top, li.loss, sb, sm, sc, len(f), li.net)
            else:
                b = skin
                N = _smooth(P, f)
                U, W = frames(P, f, b.uv)
                look = eye if not mirror else eye * [1, -1, 1] + [0, 2 * self.pool.top, 0]
                for s, skin_ in enumerate(b.skins):
                    pick = np.flatnonzero(b.sheet[f[:, 0]] == s)
                    if not len(pick):
                        continue
                    g = f[pick]
                    area = lambda q: np.abs((q[g[:, 1], 0] - q[g[:, 0], 0]) * (q[g[:, 2], 1] - q[g[:, 0], 1]) - (q[g[:, 1], 1] - q[g[:, 0], 1]) * (q[g[:, 2], 0] - q[g[:, 0], 0]))
                    one = .5 * np.log2(np.maximum(area(b.uv) * skin_.dims[0][0] * skin_.dims[0][1], 1e-6) / np.maximum(area(scr), 1e-3))
                    tot, cnt = np.zeros(len(P)), np.zeros(len(P))
                    for c in range(3):
                        np.add.at(tot, g[:, c], one)
                        np.add.at(cnt, g[:, c], 1)
                    back_to = np.full(len(f), -1)
                    back_to[pick] = np.arange(len(pick))
                    mine, m = np.full(ids.shape, -1), (ids >= first) & (ids < first + len(f))
                    mine[m] = back_to[ids[m] - first]
                    _shade(out, 0, mine, bary, np.ascontiguousarray(g), P, N, U, W, b.uv, b.dark, np.maximum(tot / np.maximum(cnt, 1), 0) - .25, LINEAR, skin_.colour, skin_.normal, skin_.more,
                           skin_.at, skin_.dims, look, li.to, li.sun, li.sky, li.floor, li.side, li.net, t, self.pool.top, li.loss, sb, sm, sc, b.silver)
        return out, far, ids >= 0

    def picture(self, birds, t=0.0, li=None, room=.80):
        li = li or light(**POOL)
        ss_ = F.SS
        w, h = self.size[0] * ss_, self.size[1] * ss_
        eye, ll, right, up, toward, width, height, glass = F.frame(self.pane)
        real, far, hit = self._pool(birds, li, t, False)
        twin, far2, hit2 = self._pool(birds, li, t, True)
        # each point's ray in the water, and where it meets the surface
        u, v = np.meshgrid((np.arange(w) + .5) / w, 1 - (np.arange(h) + .5) / h)
        o2 = (ll + right * (u * width)[..., None] + up * (v * height)[..., None]).reshape(-1, 3)
        o, ph, dw = self.glass.ray(o2[:, :2])
        before = np.linalg.norm(ph - eye, axis=1).reshape(h, w)
        before = np.where(np.isfinite(before), before, 1.7)
        dy = dw[:, 1].reshape(h, w)
        ts = np.where(dy > 1e-3, (self.pool.top - ph[:, 1].reshape(h, w)) / np.maximum(dy, 1e-3), 1e6)
        path = np.maximum(far - before, 0)
        under = (ts < path) & (ts < 60)
        ps = ph.reshape(h, w, 3) + np.minimum(ts, 60)[..., None] * dw.reshape(h, w, 3)
        # the surface: small crossing waves; what it mirrors is shifted by their slope, and where they are steep the sky comes through
        a = np.where(under[..., None], ps, 0.0)
        wave = lambda s, k: self.S.F_noise(a[..., 0] * s + .55 * t + 17 * k, a[..., 2] * s * .8 - .4 * t + 5 * k) - .5
        soft = np.exp(-np.minimum(ts, 60) / 9)
        sx = (.62 * wave(3.1, 1) + .44 * wave(7.3, 2) + .10 * wave(17, 3) * soft) * .42
        sy = (.62 * wave(2.6, 4) + .44 * wave(6.1, 5) + .10 * wave(15, 6) * soft) * .42
        foc = glass / width * w
        graze = np.clip(np.abs(dy), .05, 1)
        jx = np.clip(np.arange(w)[None] + (sx * 1.2 * foc * .55).astype(int), 0, w - 1)
        jy = np.clip(np.arange(h)[:, None] + (sy * 2.0 * foc * .55 * (.35 + graze)).astype(int), 0, h - 1)
        img2, f2, h2 = twin[jy, jx], np.maximum(far2[jy, jx] - before, 0), hit2[jy, jx]
        img2 = np.where(h2[..., None], img2, (img2[h2].mean(0) if h2.any() else li.veil) * (.75 + .5 * self.S.F_noise(a[..., 0] * 9, a[..., 2] * 9))[..., None])        # past the floor's edge it is the pool's painted near wall
        keep2 = np.exp(-li.loss * f2[..., None])
        mirror = img2 * keep2 + li.veil * (1 - keep2)
        steep = dy + 1.15 * sy + .5 * np.abs(sx)
        sky = S_step(.62, .80, steep)                                          # past the critical angle no longer: the sky, bent small
        glint = S_step(.30, .52, steep) * S_step(.10, .21, np.abs(sx) + np.abs(sy)) * .8
        air = np.array([.78, .95, 1.0]) * 1.10
        mirror = mirror * (1 - sky[..., None]) + air * sky[..., None] + (air * .55) * glint[..., None] * np.exp(-li.loss * ts[..., None].clip(0, 60))
        keep = np.exp(-li.loss * path[..., None])
        pool = np.where(hit[..., None], real, li.veil) * keep + li.veil * (1 - keep)
        ktop = np.exp(-li.loss * .25 * np.minimum(ts, 60)[..., None])
        pool = np.where(under[..., None], mirror * ktop + li.veil * (1 - ktop), pool)
        # wall and rim, lit by the pool through the glass, and by next to nothing in the room
        shine = pool[(h * 2 // 5):(h * 4 // 5), (w * 2 // 5):(w * 3 // 5)].mean((0, 1))
        zb, ids, bary, face = np.zeros((h, w)), np.full((h, w), -1), np.empty((h, w, 2)), np.zeros((h, w, 3))
        first, sk = 0, set_skins()
        for (P, f, uv, g), skin in ((self.wall, sk[f"wall{self.side}"]), (self.rim, sk["rim"])):
            rel = eye - P
            d = rel @ toward
            hitp = eye - rel * (glass / np.maximum(d, 1e-3))[:, None] - ll
            scr = np.stack([hitp @ right / width * w, (1 - hitp @ up / height) * h], 1)
            F.cover(scr, d, np.asarray(f, np.int64), first, zb, ids, bary)
            on = (ids >= first) & (ids < first + len(f))
            tri = f[ids[on] - first]
            b = np.concatenate([bary[on], 1 - bary[on].sum(1, keepdims=True)], 1)
            at = lambda q: np.einsum("ek,ek...->e...", b, q[tri])
            N, (U, W) = _smooth(P, f), frames(P, f, uv)
            n, uu, vv, tuv, pp, gl = M._unit(at(N)), at(U), at(W), at(uv), at(P), at(g[:, None])[:, 0]
            lod = max(np.log2(skin.dims[0][1] / (width if len(f) > 0 and skin is not sk["rim"] else 3.45) * (width / w)), 0)
            c, nm = _many(skin.colour, skin.at, skin.dims, lod, tuv), _many(skin.normal, skin.at, skin.dims, lod, tuv) / 127.5 - 1
            more = _many(skin.more, skin.at, skin.dims, lod, tuv) / 255
            c = LINEAR_AT(c / 255)
            m = M._unit(n * nm[:, 2:] + uu * nm[:, :1] + vv * nm[:, 1:2])
            gc = self.glass.gc
            way = M._unit(gc - [0, .10, 0] - pp)
            rake = np.clip((m * way).sum(1), 0, 1) / np.maximum(np.clip((n * way).sum(1), 0, 1), .22)              # the relief, raked by light from the glass
            bright = gl * np.clip(rake, .15, 2.6)
            over = np.clip(m @ np.array([.22, .84, .50]), 0, 1)                # a lamp in the ceiling, raking down the wall
            low = 1 + .55 * np.clip(-(pp[:, 1] - gc[1]) / .55, -.4, 1) if skin is sk["rim"] else 1.0      # the floor throws more up than the surface throws down
            bright = bright * low
            lamp = room * (.18 + 1.45 * over)[:, None] * np.array([1.0, .90, .80])       # the room: dim, warm, from above
            face[on] = c * (bright[:, None] * shine * GLOW + lamp)
            if skin is sk["rim"]:
                face[on] += (shine * .55 * more[:, 2:]) * c
            first += len(f)
        on = ids >= 0
        pic = np.where(on[..., None], face, pool * .96)
        return pic.reshape(self.size[1], ss_, self.size[0], ss_, 3).mean((1, 3))


def S_step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def LINEAR_AT(a):
    return np.where(a <= .04045, a / 12.92, ((np.maximum(a, 0) + .055) / 1.055) ** 2.4)


@njit(cache=True, fastmath=True)
def _many(buf, at, dims, lod, uv):
    out = np.empty((len(uv), 3))
    for i in range(len(uv)):
        for k in range(3):
            out[i, k] = _read(buf, at, dims, lod, uv[i, 0], uv[i, 1], k)
    return out


def cast(name, pool, pane, which="few"):
    """Birds held where a real one might be, to judge shape and skin at the size the TV shows them (their movement is penguins_motion.py's, not shown here):
    one close before the glass, one a metre and a half off, one afloat with its double, one far."""
    x, top = float(pane["mid"][0]), pool.top
    side = 1 if name == "north-screen" else -1
    birds = [
        penguin(B.held(wings=((-52, 32), (-24, 66)), look=(.05 * side, .10), arch=.06, leg=(.10, .0), web=(.2, .5)), (x + .16 * side, .02, -.86), axes(90 * side, 16, 20 * side), "c"),
        penguin(B.held(phase=.30, big=.2, look=(0, -.10), leg=(.05, .0), web=(.2, .2)), (x - .55 * side, -.18, -2.0), axes(-70 * side, -14, 6), "a", 0, .6),
        penguin(B.held(wings=((-78, 18), (-12, 66)), look=(0, -.05), leg=(.8, .5), web=(.4, .7)), (x + .75 * side, top - .035, -2.7), axes(78 * side, 0, 0), "b"),
        penguin(B.held(phase=.62, look=(0, .1)), (x - .3 * side, .1, -5.0), axes(100 * side, 5, 0), "young", 1),
    ]
    return birds if which == "few" else birds[1:] if which == "far" else []


def window(out, width=960, which="few", names=("south-screen", "north-screen"), t=3.0):
    from PIL import Image
    tiles = []
    for n in names:
        p = Porthole(n, width)
        from aquarium.tools import penguins_window as S
        birds = cast(n, p.pool, p.pane, which)
        if n == "south-screen":                                                # the leaf, afloat
            P, f, uv, col = S.leaf()
            birds = birds + [Leaf(P + [p.pane["mid"][0] + .35, p.pool.top - .012, -1.75], f, uv, col)]
        tiles.append(np.asarray(screen(p.picture(birds, t))))
    im = np.concatenate([np.pad(q, ((0, 0), (0, 12 if k < len(tiles) - 1 else 0), (0, 0))) for k, q in enumerate(tiles)], 1)
    Image.fromarray(im).save(out, quality=94)
    print(out, im.shape)


SET_PHOTO = "references/photos/raw/commons_031.jpg", "Manuelito2021consupadre, CC BY-SA 4.0"


# where the skin has to bend: pose, the bird's axes, the camera's place and what it looks at (metres from the bird), degrees across
JOINTS = {
    "the sharpest turn, from above": (dict(curl=1.0, look=(.55, 0), wings=((-10, 15), (-28, 46)), twist=(0, 62), leg=(.3, .3), web=(1, 1)), (90, 0, 0), (0, 1.09, .25), (0, 0), 40),
    "its belly": (dict(curl=1.0, look=(.55, 0), wings=((-60, 20), (-10, 15)), twist=(0, 62), leg=(.3, .3), web=(1, 1)), (90, 0, 60), (0, .1, 1.0), (0, 0), 40),
    "the top of a stroke": (dict(phase=0.0, big=1.0), (90, 0, 0), (.06, .08, .55), (.06, .03), 45),
    "its bottom": (dict(phase=.43, big=1.0), (90, 0, 0), (.06, .02, .55), (.06, -.03), 45),
    "the armpit": (dict(phase=0.0, big=1.0), (90, 0, 50), (.06, .05, .55), (.06, 0), 45),
    "wings laid back": (dict(wings=((-62, 80), (-62, 80))), (90, 0, 0), (0, .05, .6), (0, 0), 45),
    "the kick": (dict(leg=(1.45, .6), web=(1, .4)), (35, 0, 10), (-.13, .07, .5), (-.13, -.05), 40),
    "from the side": (dict(leg=(1.45, 1.45), web=(1, 1)), (90, -10, 0), (-.24, 0, .45), (-.24, -.05), 40),
}


def joint(name, size, kind="b", grey=False):
    pose, R, at, (x, y), wide = JOINTS[name]
    veil = np.array([.02, .33, .36])
    back = np.ascontiguousarray(np.broadcast_to(veil, (size[1], size[0], 3)))
    pic, _ = render([penguin(B.held(**dict(pose)), R=axes(*R), kind=kind, grey=grey)], camera(np.array(at, float), (x, y, 0), wide, size),
                    light(veil, loss=(.10, .035, .035), sun=1.9, sky=1.0, floor=.6, side=.5, net=0), size, (back, back), t=1.0, top=.9)
    return screen(pic)


def joints(out, scale=1.0, cols=4, grey=False):
    """The soft skin where it has to bend (the owner, 24 Dec): shoulders, thighs, neck."""
    from PIL import Image, ImageDraw
    w, h = int(640 * scale), int(480 * scale)
    rows = -(-len(JOINTS) // cols)
    sheet = Image.new("RGB", (cols * (w + 4), rows * (h + 4)), (14, 14, 14))
    d = ImageDraw.Draw(sheet)
    for k, n in enumerate(JOINTS):
        x, y = (k % cols) * (w + 4), (k // cols) * (h + 4)
        sheet.paste(Image.fromarray(joint(n, (w, h), grey=grey)), (x, y))
        d.text((x + 6, y + 4), n, fill=(255, 255, 255))
    sheet.save(out, quality=92)
    print(out, sheet.size)


def contact(out, wide=2540):
    """For the keeper: each side of the bird under its photograph, and the window by each TV beside a real window in rock."""
    import tempfile
    from PIL import Image, ImageDraw
    from aquarium.tools.common import assets
    names, gap = ("side", "roll", "belly", "hull", "head", "dry", "back", "front"), 6
    w = (wide - 3 * gap) // 4
    h = round(w * .62)
    with tempfile.TemporaryDirectory() as d:
        F.SS, was = 1, F.SS                                                    # drawn large and made small: the same, in less memory
        window(d + "/w.png", 1920)
        F.SS = was
        both = Image.open(d + "/w.png").convert("RGB")
    ph = Image.open(assets() / "penguins" / SET_PHOTO[0]).convert("RGB")
    hw = round((wide - 2 * gap) / (2 * 16 / 9 + 12 / 720 + ph.width / ph.height))
    jh = round(w * .72)
    sheet = Image.new("RGB", (wide, 2 * (2 * h + 30) + hw + 30 + 2 * (jh + 4) + 26), (14, 14, 14))
    d = ImageDraw.Draw(sheet)
    for k, n in enumerate(names):
        x, y = (k % 4) * (w + gap), (k // 4) * (2 * h + 30)
        sheet.paste(photo(n, (w, h)), (x, y))
        sheet.paste(Image.fromarray(view(n, (w, h))), (x, y + h + 4))
        d.text((x + 6, y + 2 * h + 10), f"above: {VIEWS[n]['by']}; below: ours", fill=(220, 220, 220))
    y = 2 * (2 * h + 30)
    a, b = ph.resize((round(hw * ph.width / ph.height), hw), Image.LANCZOS), both.resize((round(hw * both.width / both.height), hw), Image.LANCZOS)
    sheet.paste(a, (0, y))
    sheet.paste(b, (a.width + gap, y))
    d.text((6, y + hw + 6), f"a real window: {SET_PHOTO[1]}", fill=(220, 220, 220))
    d.text((a.width + gap + 6, y + hw + 6), "ours: left TV, right TV (the bird closest is 0.6 m behind the glass)", fill=(220, 220, 220))
    y += hw + 30
    for k, n in enumerate(JOINTS):
        x0, y0 = (k % 4) * (w + gap), y + (k // 4) * (jh + 4)
        sheet.paste(Image.fromarray(joint(n, (w, jh))), (x0, y0))
        d.text((x0 + 6, y0 + 4), n, fill=(255, 255, 255))
    d.text((6, y + 2 * (jh + 4) + 4), "one soft skin: the joints where they bend the most", fill=(220, 220, 220))
    sheet.save(out, quality=88)
    print(out, sheet.size)


class Leaf(Body):
    def __init__(self, P, f, uv, col):
        f = np.concatenate([f, f[:, ::-1]])
        n = 128
        img = np.zeros((n, n, 3)) + col[:, :].mean(0)
        i = np.clip((uv * n).astype(int), 0, n - 1)
        from scipy.interpolate import griddata
        gy, gx = np.mgrid[0:n, 0:n]
        img = griddata(i[:, ::-1] + 1e-3 * np.random.default_rng(0).normal(size=i.shape), col, (gy, gx), method="nearest")
        from aquarium.tools.penguins_bird_skin import srgb
        super().__init__(P, f, uv, np.zeros(len(P), int), (Skin(srgb(img), np.broadcast_to(np.uint8([128, 128, 255]), (n, n, 3)), np.broadcast_to(np.uint8([120, 128, 0]), (n, n, 3))),))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("study", "grey", "window", "contact", "joints"))
    ap.add_argument("out")
    ap.add_argument("--only", default="")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--cols", type=int, default=2)
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--birds", default="few", choices=("few", "far", "none"))
    a = ap.parse_args()
    if a.what == "window":
        return window(a.out, a.width, a.birds, tuple(a.only.split(",")) if a.only else ("south-screen", "north-screen"))
    if a.what == "contact":
        return contact(a.out)
    if a.what == "joints":
        return joints(a.out, a.scale, a.cols if a.cols != 2 else 4)
    names = a.only.split(",") if a.only else list(VIEWS)
    study(a.out, names, a.scale, a.cols, a.what == "grey")


if __name__ == "__main__":
    main()
