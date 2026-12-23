"""The big tank's motion tests as films drawn on the processor: no Unreal, no graphics card.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.bigtank_film pass OUT.mp4 [from to]     # the first test: a manta comes in, banks and leaves; .png: one still
    ... stroke OUT.mp4                                                              # one beat again and again from four sides, to judge the wing

World: metres, the TV at z = 0, x to the viewer's right, the picture going away along -z. The set is bigtank_hall.py.
"""
from __future__ import annotations

import functools
import subprocess
import sys

import numpy as np
from numba import njit

from aquarium.tools import bigtank_hall as S
from aquarium.tools import bigtank_manta as M

W, H, FPS, SS = 960, 540, 24, 2
BL = 1.59                                                         # 3.0 m across the wings
TOP, MID, LOW = (np.array(c) for c in ((.020, .30, .62), (.013, .19, .50), (.010, .10, .34)))
LOSS = np.array([.34, .125, .11])                                 # per metre: red goes first


@njit(cache=True)
def draw(scr, dep, nor, col, faces, zb, out):
    h, w = zb.shape
    for f in faces:
        a, b, c = f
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
                t = 1 - u - v
                if u < 0 or v < 0 or t < 0:
                    continue
                q = u / dep[a] + v / dep[b] + t / dep[c]
                if q > zb[y, x]:
                    zb[y, x] = q
                    for k in range(3):
                        out[y, x, k] = (u * col[a, k] / dep[a] + v * col[b, k] / dep[b] + t * col[c, k] / dep[c]) / q


@njit(cache=True)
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


@njit(cache=True)
def finish(lin, zb, back, back_eye, loss, table, noise, ss, shift):
    """`back` is at the final size. Haze over the animal, the average of each ss x ss block, the screen's curve and a moving dither."""
    h, w = zb.shape[0] // ss, zb.shape[1] // ss
    out = np.empty((h, w, 3), np.uint8)
    n = len(noise)
    for y in range(h):
        for x in range(w):
            for k in range(3):
                q = 0.0
                for j in range(ss):
                    for i in range(ss):
                        yy, xx = y * ss + j, x * ss + i
                        z = zb[yy, xx]
                        if z > 0:
                            keep = np.exp(-loss[k] * max(1 / z - back_eye, 0.0))
                            q += lin[yy, xx, k] * keep + back[y, x, k] * (1 - keep)
                        else:
                            q += back[y, x, k]
                q = min(max(q / (ss * ss), 0.0), 1.0)
                out[y, x, k] = int(min(table[int(q ** .5 * 4095)] + noise[(y * w * 3 + x * 3 + k + shift) % n], 255.0))
    return out


@functools.lru_cache(4)
def water(h, w):
    y = np.linspace(1, 0, h)[:, None, None]
    c = np.where(y > .5, MID + (TOP - MID) * (y - .5) * 2, LOW + (MID - LOW) * y * 2)
    x = np.linspace(-1, 1, w)[None, :, None]
    return c * (1 + .16 * np.exp(-((x - .35) ** 2) / .5) * y)


def ripple(P, t):
    """Soft moving light from the surface: broad, as it is some metres down."""
    x, z = P[:, 0] * 2.1, P[:, 2] * 2.1
    a = sum(np.sin(x * np.cos(k) + z * np.sin(k) + t * (1.1 + .17 * i) + i * 2.4) for i, k in enumerate((.3, 1.2, 2.3, 3.7, 5.1)))
    return np.clip(1 + .22 * a, .35, 2.2)


def light(P, N, C, t, eye):
    view = eye - P
    far = np.linalg.norm(view, axis=1, keepdims=True)
    N = np.where((N * view).sum(1, keepdims=True) < 0, -N, N)
    sun = np.array([.30, .92, .25])
    lit = np.maximum(N @ sun, 0) * ripple(P, t) * 1.5
    up = N[:, 1:2] * .5 + .5
    amb = np.array([.10, .34, .52]) * up + np.array([.16, .34, .42]) * (1 - up)          # from below: the pale sand
    c = C * (lit[:, None] * np.array([.55, .95, 1.0]) + amb * 1.25)
    rim = (1 - np.abs((N * view).sum(1, keepdims=True)) / far) ** 4
    return c + rim * .05 * MID


def look(P, eye, pane, size):
    """Points -> place in the picture and depth."""
    w, h = size
    k = eye[2] - P[:, 2]
    s = eye[2] / np.maximum(k, 1e-3)
    return np.stack([((eye[0] + (P[:, 0] - eye[0]) * s) / pane + .5) * w, (.5 - (eye[1] + (P[:, 1] - eye[1]) * s) / (pane * h / w)) * h], 1), k


def frame(P, F, C, t, eye, pane, size):
    """One animal in plain water, close to: to judge its body."""
    w, h = size
    scr, k = look(P, eye, pane, size)
    out, zb = np.empty((h, w, 3)), np.zeros((h, w))
    draw(scr, k, P, light(P, normals(P, F), C, t, eye), F, zb, out)
    return finish(out, zb, water(h // SS, w // SS), eye[2], LOSS, CURVE, NOISE, SS, int(t * 7919 * FPS))


class Set:
    """The hall and the tank; the rocks are drawn once."""

    def __init__(self, size):
        self.size, self.eye = size, np.array([0, 0, S.EYE_Z])
        P, F, C = S.rocks()
        w, h = size
        self.out, self.zb = np.empty((h, w, 3)), np.zeros((h, w))
        self.add(self.out, self.zb, P, F, C, 0)

    def add(self, out, zb, P, F, C, t):
        scr, k = look(P, self.eye, S.PANE, self.size)
        draw(scr, k, P, light(P, normals(P, F), C, t, self.eye) * S.LIGHT, F, zb, out)

    def frame(self, things, t):
        out, zb = self.out.copy(), self.zb.copy()
        for P, F, C in things:
            self.add(out, zb, P, F, C, t)
        back, hall = S.background((self.size[0] // SS, self.size[1] // SS), t)
        zb[hall.repeat(SS, 0).repeat(SS, 1) > 0] = 0
        return finish(out, zb, back, S.GLASS, S.LOSS, CURVE, NOISE, SS, int(t * 7919 * FPS))


_LIN = (np.arange(4096) / 4095) ** 2
CURVE = np.where(_LIN <= .0031308, _LIN * 12.92, 1.055 * np.maximum(_LIN, 1e-9) ** (1 / 2.4) - .055) * 255
NOISE = np.random.default_rng(0).uniform(0, 1, 1000003)


class Film:
    def __init__(self, path, size=(W, H)):
        self.size = size
        self.p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(FPS),
                                   "-i", "-", "-c:v", "libx264", "-threads", "1", "-crf", "17", "-preset", "fast", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)

    def add(self, picture):
        self.p.stdin.write(picture.tobytes())

    def close(self):
        self.p.stdin.close()
        if self.p.wait():
            raise SystemExit("ffmpeg failed")


def turn(yaw, pitch, bank):
    """Body axes as columns (right, up, tail) from heading (0 = away from the viewer), nose up, and bank (right wing down)."""
    cy, sy, cp, sp, cb, sb = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(bank), np.sin(bank)
    A = np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]])           # yaw to the right for a positive angle
    B = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    C = np.array([[cb, sb, 0], [-sb, cb, 0], [0, 0, 1]])
    return A @ B @ C


class Swimmer:
    """The manta's own motion: steered by a wanted turn and climb, everything else follows from the stroke."""

    def __init__(self, pos, yaw, speed=.72):
        self.pos, self.yaw, self.pitch, self.bank = np.array(pos, float), yaw, 0.0, 0.0
        self.w = self.phase = self.held = self.hold = self.climb = 0.0
        self.base, self.speed = speed, speed

    def step(self, dt, want, climb, glide):
        self.w += (np.clip(want, -.42, .42) - self.w) * dt / 1.1
        self.climb += (climb - self.climb) * dt / 1.6
        # a glide starts only at the top of a stroke, and the next stroke starts from there
        top = min(self.phase % 1, 1 - self.phase % 1) < .02
        self.hold = 1.0 if glide and (top or self.hold) else 0.0
        self.held += (self.hold - self.held) * dt / .55
        f = M.beat_hz(self.speed / BL)
        self.phase += f * dt * (1 - self.hold)
        _, down = M._swing(self.phase)
        push = (.13 * max(down, 0) + .07 * max(-down, 0)) * (1 - self.held)
        self.speed += (push - .055 * (self.speed / self.base) ** 2) * dt * 1.0
        self.yaw += self.w * dt
        self.bank += (1.75 * self.w - self.bank) * dt / .7           # about 40 degrees in a hard turn, into the turn
        self.pitch = self.climb + np.radians(3.0) * down * (1 - self.held)
        d = np.array([np.sin(self.yaw) * np.cos(self.climb), np.sin(self.climb), -np.cos(self.yaw) * np.cos(self.climb)])
        self.pos = self.pos + d * self.speed * dt
        heave = -.030 * M._swing(self.phase - .10)[0] * (1 - self.held) * BL        # the body goes up as the wings go down
        return self.pos + [0, heave, 0]

    def body(self, P):
        lean = np.clip(self.w / .42, -1, 1) * .26                 # the outer wing sweeps 1.7 times the inner
        return M.stroke(P, self.phase, 1 + lean, 1 - lean, self.held) * BL


def route(t):
    """The first test's steering: wanted turn (rad/s, right is positive), climb (rad), and whether to glide."""
    want = np.interp(t, [0, 7.0, 8.4, 14.8, 16.8, 30], [.02, .02, -.36, -.36, -.03, 0])
    climb = np.interp(t, [0, 4, 8, 11, 16, 22], [-.03, -.03, .05, .10, .08, .02])
    return want, climb, 2.0 < t < 5.0 or 10.5 < t < 14.5 or 21 < t < 25


class Jacks:
    """Trevally in a loose file: each on the same slow curve, a little apart. Scale and life only, not their real model."""

    def __init__(self, n=34, seed=2):
        r = np.random.default_rng(seed)
        self.late, self.off = np.sort(r.uniform(0, 15, n)), r.normal(0, 1, (n, 3)) * [.4, .55, 1.1]
        self.size, self.beat = r.uniform(.48, .72, n), r.uniform(1.3, 1.9, n)
        self.mesh = S.jack()

    def at(self, t):
        a = .062 * (t - self.late) + 2.35
        return np.stack([-9.5 * np.cos(a) + 1.0, 1.15 + .35 * np.sin(2 * a + 1), S.Z - 9.5 - 4.5 * np.sin(a)], 1) + self.off

    def draw(self, t):
        p, q = self.at(t), self.at(t + .1)
        P, F, C = self.mesh
        parts = []
        for i in range(len(p)):
            d = q[i] - p[i]
            s = P[:, 2] + .5
            V = P + np.stack([.09 * s ** 2 * np.sin(2 * np.pi * (self.beat[i] * t + i * .37 - .8 * s)), 0 * s, 0 * s], 1)
            parts.append(V * self.size[i] @ turn(np.arctan2(d[0], -d[2]), np.arcsin(np.clip(d[1] / np.linalg.norm(d), -1, 1)) * .5, 0).T + p[i])
        n = len(P)
        return np.concatenate(parts), np.concatenate([F + n * i for i in range(len(p))]).astype(np.int32), np.tile(C, (len(p), 1))


def main():
    kind, path = sys.argv[1], sys.argv[2]
    first, last = (int(FPS * float(x)) for x in (sys.argv[3:5] if len(sys.argv) > 4 else (0, 28)))
    P, F, C = M.shape(181, 60)
    size = (W * SS, H * SS)
    film = Film(path) if path.endswith(".mp4") else None
    if kind == "stroke":
        for i in range(first, last):
            Q = M.stroke(P, i / FPS * .30) * BL
            tiles = []
            for yaw, tilt in ((np.pi, 0), (np.pi / 2, 0), (np.radians(145), .35), (np.radians(60), -.5)):
                a, b = np.cos(tilt), np.sin(tilt)
                V = Q @ turn(yaw, 0, 0).T @ np.array([[1, 0, 0], [0, a, b], [0, -b, a]])
                tiles.append(frame(V + [0, 0, -3.2], F, C, i / FPS, np.array([0, 0, 2.0]), 1.66, (size[0] // 2, size[1] // 2)))
            film.add(np.concatenate([np.concatenate(tiles[:2], 1), np.concatenate(tiles[2:], 1)]))
        return film.close()
    tank, jacks, sub = Set(size), Jacks(), 4
    s = Swimmer((-5.6, .25, S.Z - 7.2), np.radians(118))
    far = Swimmer((8.5, 1.5, S.Z - 15), np.radians(-97), .66)                    # a second one, deep in the tank
    for i in range(last):
        t = i / FPS
        for _ in range(sub):
            at = s.step(1 / FPS / sub, *route(t))
            deep = far.step(1 / FPS / sub, .015, .0, 8 < t < 13)
        if i < first:
            continue
        picture = tank.frame([(s.body(P) @ turn(s.yaw, s.pitch, s.bank).T + at, F, C),
                              (far.body(P) @ turn(far.yaw, far.pitch, far.bank).T + deep, F, C), jacks.draw(t)], t)
        if film is None:                                           # a still: the first moment asked for
            from PIL import Image
            return Image.fromarray(picture).save(path)
        film.add(picture)
    film.close()


if __name__ == "__main__":
    main()
