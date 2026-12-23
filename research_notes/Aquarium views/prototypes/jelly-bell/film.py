"""Film the prototype as glowing lines and dots: film.py OUT_FOLDER hero|sheet|tank SECONDS.
sheet: specks only in a thin slice through the axis, as a laboratory lights them. Needs ffmpeg. See bell.py."""
import math
import subprocess
import sys
import time
from pathlib import Path

import numba
import numpy as np

from bell import ARM, ARM_N, M, N, PTS, RINGS, TENT, TENT_N, add_ring, fast
from world import World, cubic

W, H, FPS = 960, 720, 30


@fast
def dot(img, x, y, z, eye, f, c, size, near):
    """One soft glowing dot, additive."""
    d = eye - z
    if d < near:
        return
    s = f / d
    u, v = W / 2 + x * s, H / 2 - y * s
    r = max(size * s, 0.7)
    dim = min(1.0, (size * s / 0.7) ** 2 + 0.25)
    if u < -r or v < -r or u > W + r or v > H + r:
        return
    k = int(math.ceil(1.6 * r))
    for j in range(max(int(v) - k, 0), min(int(v) + k + 2, H)):
        for i in range(max(int(u) - k, 0), min(int(u) + k + 2, W)):
            g = math.exp(-((i - u) ** 2 + (j - v) ** 2) / (r * r)) * dim
            img[j, i, 0] += c[0] * g; img[j, i, 1] += c[1] * g; img[j, i, 2] += c[2] * g


@fast
def line(img, a, b, eye, f, c, size, near):
    d = max(eye - 0.5 * (a[2] + b[2]), near)
    n = int(math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) * f / d / 0.9) + 1
    for k in range(n):
        t = k / n
        dot(img, a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2]), eye, f, c, size, near)


@fast
def rim_folds(phi, open_, now, lobes):
    """How far in or out the edge lies, as a share of its radius: what is spare in its length has to go into folds."""
    spare = max(1 - now / open_, 0.0)
    return (0.022 + 2 / lobes * math.sqrt(0.55 * spare)) * math.cos(lobes * phi)


@fast
def surface(shape, pos, R, rad, phi, u, open_, out):
    m = phi / (2 * math.pi) * M
    b = int(math.floor(m)); fr = m - b
    x = u * N
    k = min(int(x), N - 1); g = x - k
    v0 = v1 = 0.0
    for e in range(2):
        t = k + e
        gg = g if e else 1 - g
        v0 += gg * cubic(shape[(b - 1) % M, t, 0], shape[b % M, t, 0], shape[(b + 1) % M, t, 0], shape[(b + 2) % M, t, 0], fr)
        v1 += gg * cubic(shape[(b - 1) % M, t, 1], shape[b % M, t, 1], shape[(b + 1) % M, t, 1], shape[(b + 2) % M, t, 1], fr)
    v0 *= 1 + rim_folds(phi, open_, v0 / max(u, 0.05), 16.0) * u ** 6
    cp, sp = math.cos(phi), math.sin(phi)
    for c in range(3):
        out[c] = pos[c] + rad * (v0 * (cp * R[0, c] + sp * R[2, c]) + v1 * R[1, c])


@fast
def specks(img, P, G, eye, f, look):
    for i in range(P.shape[1]):
        q = 0.20 * G[i]
        dot(img, P[0, i] - look[0], P[1, i] - look[1], P[2, i] - look[2], eye, f, (0.35 * q, 0.80 * q, 0.55 * q), 0.0006, 0.08)


@fast
def draw(img, A, shape, pos, R, D, X, eye, f, look, fine, strands):
    near = 0.08
    a, b = np.empty(3), np.empty(3)
    for i in range(A):
        rad = 0.5 * D[i]
        fog = math.exp(-0.9 * max(eye - pos[i, 2] + look[2] - 0.9, 0.0))
        c = (0.05 * fog, 0.22 * fog, 0.30 * fog)
        n = 96 if fine else 48
        for r in range(2, N + 1):
            k = 1.9 if r == N else 0.6
            surface(shape[i], pos[i] - look, R[i], rad, 0.0, r / N, 0.9, a)
            for s in range(1, n + 1):
                surface(shape[i], pos[i] - look, R[i], rad, s * 2 * math.pi / n, r / N, 0.9, b)
                line(img, a, b, eye, f, (c[0] * k, c[1] * k, c[2] * k), 0.0009, near)
                a[:] = b
        for s in range(32 if fine else 16):
            phi = s * 2 * math.pi / (32 if fine else 16)
            surface(shape[i], pos[i] - look, R[i], rad, phi, 0.0, 0.9, a)
            for r in range(1, 17):
                surface(shape[i], pos[i] - look, R[i], rad, phi, r / 16, 0.9, b)
                line(img, a, b, eye, f, (c[0] * 0.8, c[1] * 0.8, c[2] * 0.8), 0.0008, near)
                a[:] = b
        if not strands:
            continue
        k = 0
        for s in range(TENT + ARM):
            n = TENT_N if s < TENT else ARM_N
            for j in range(n - 1):
                g = (1 - 0.75 * j / n) * fog
                col = (0.34 * g, 0.20 * g, 0.30 * g) if s < TENT else (0.42 * g, 0.36 * g, 0.16 * g)
                for h in range(4):
                    for e in range(2):
                        t = (h + e) / 4
                        for c_ in range(3):
                            x0, x1, x2, x3 = X[i, c_, k + max(j - 1, 0)], X[i, c_, k + j], X[i, c_, k + j + 1], X[i, c_, k + min(j + 2, n - 1)]
                            (a if e == 0 else b)[c_] = cubic(x0, x1, x2, x3, t) - look[c_]
                    line(img, a, b, eye, f, col, 0.0008 if s < TENT else 0.0035 * (1 - 0.7 * j / n), near)
            k += n


@fast
def particles_step(P, U, G, dt, A, pos, vel, axes, D, shape, rings, box, near_, gr):
    """Specks ride the rings and the water each moving bell pushes aside; none may be inside a bell's skin."""
    U[:] = 0
    cnt = 0
    g = np.empty(9, np.float32)
    for b in range(A):
        for k in range(RINGS):
            o = rings[b, k]
            if o[7] < 1e-7:
                continue
            for c in range(9):
                g[c] = o[c]
            reach = 5.0 * g[6]
            n = 0
            for i in range(P.shape[1]):
                d0, d1, d2 = P[0, i] - g[0], P[1, i] - g[1], P[2, i] - g[2]
                if d0 * d0 + d1 * d1 + d2 * d2 < reach * reach:
                    near_[n] = i; n += 1
            for i in range(n):
                for c in range(3):
                    gr[c, i] = P[c, near_[i]]
                    gr[c + 3, i] = 0
            add_ring(gr[0, :n], gr[1, :n], gr[2, :n], gr[3, :n], gr[4, :n], gr[5, :n], g)
            cnt += n
            for i in range(n):
                q = near_[i]
                d0, d1, d2 = gr[0, i] - g[0], gr[1, i] - g[1], gr[2, i] - g[2]
                e = 1 - math.sqrt(d0 * d0 + d1 * d1 + d2 * d2) / reach           # eased to nothing at its reach
                e = min(1.0, 3 * e)
                for c in range(3):
                    U[c, q] += e * gr[3 + c, i]
    for b in range(A):
        a = 0.42 * D[b]
        e = axes[b]
        c0, c1, c2 = pos[b, 0] - 0.12 * D[b] * e[0], pos[b, 1] - 0.12 * D[b] * e[1], pos[b, 2] - 0.12 * D[b] * e[2]
        for i in range(P.shape[1]):
            d0, d1, d2 = P[0, i] - c0, P[1, i] - c1, P[2, i] - c2
            r2 = d0 * d0 + d1 * d1 + d2 * d2
            if r2 > 9 * a * a:
                continue
            r = math.sqrt(r2) + 1e-9
            s = 0.35 * (a / max(r, a)) ** 3
            m = (vel[b, 0] * d0 + vel[b, 1] * d1 + vel[b, 2] * d2) / (r * r)
            for c, d in ((0, d0), (1, d1), (2, d2)):
                U[c, i] += s * (3 * m * d - vel[b, c]) if r > a else 2 * s * vel[b, c]
    for i in range(P.shape[1]):
        sp = math.sqrt(U[0, i] ** 2 + U[1, i] ** 2 + U[2, i] ** 2)
        G[i] += (min(0.16 + (sp / 0.02) ** 1.5, 3.5) - G[i]) * 0.06
        for c in range(3):
            P[c, i] += dt * U[c, i]
            if P[c, i] > box[1, c]:
                P[c, i] -= box[1, c] - box[0, c]
            elif P[c, i] < box[0, c]:
                P[c, i] += box[1, c] - box[0, c]
    return cnt


def main(out, kind, secs):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    hero, sheet = kind != "tank", kind == "sheet"
    if hero:
        w = World(1, seed=4, D=(0.16, 0.16)); w.rate[:] = 0.5; w.phase[:] = 0.4; w.S[0, 2] = 0.10
        eye, f, half, n = 0.95, 1500.0, (0.27, 0.24, 0.16), 14000
        e = np.array([-0.35, 0.93, 0.0 if sheet else 0.12]); e /= np.linalg.norm(e)
        g = np.cross(e, [0, 0, 1.0]); g /= np.linalg.norm(g)
        w.R[0] = np.stack([g, e, -np.cross(e, g)]); w.pos[0] = (0.02, -0.02, 0)
        if sheet:
            half, n = (0.27, 0.24, 0.010), 6000
    else:
        w = World(14, seed=5, D=(0.11, 0.2), spread=(0.75, 0.5, 0.35))
        eye, f, half, n = 1.75, 1000.0, (0.95, 0.72, 0.5), 20000
    r = np.random.default_rng(3)
    P = np.stack([r.uniform(-h, h, n) for h in half]).astype(np.float32)
    U = np.zeros_like(P); G = np.full(n, 0.35, np.float32); near = np.zeros(n, np.int64); gr = np.zeros((6, n), np.float32)
    look = np.zeros(3)
    for _ in range(60 * (3 if hero else 1)):
        w.step()
    if hero:
        look[:] = w.pos[0] - 0.05 * w.R[0, 1]         # the window stands still, as the television does
        P += (look * (1, 1, 0) + w.pos[0] * (0, 0, 1))[:, None].astype(np.float32)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-threads", "1",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out / f"{kind}.mp4")], stdin=subprocess.PIPE)
    tw = tp = 0.0; seen = 0
    img = np.zeros((H, W, 3), np.float32)
    trail = np.zeros_like(img); dust = np.zeros_like(img)
    for k in range(int(secs * FPS)):
        for _ in range(2):
            t = time.perf_counter(); w.step(); tw += time.perf_counter() - t
            box = np.stack([look - half, look + half])
            if sheet:
                P[2] = np.clip(P[2], w.pos[0, 2] - half[2], w.pos[0, 2] + half[2]); box[:, 2] = -9, 9
            t = time.perf_counter()
            seen += particles_step(P, U, G, 1 / 60, w.A, w.pos, w.vel, w.R[:, 1], w.D, w.shape, w.rings, box, near, gr); tp += time.perf_counter() - t
        img[:] = 0
        draw(img, w.A, w.seen, w.pos, w.R, w.D, w.X, eye, f, look, hero, not sheet)
        trail *= 0.3; trail += img * 0.8
        dust *= 0.95 if sheet else 0.86; specks(dust, P, np.maximum(0.6 * G, 0.4) if sheet else G, eye, f, look)
        v = 1 - np.exp(-1.5 * (trail + dust))
        v += np.array([0.004, 0.006, 0.018], np.float32)
        enc.stdin.write((np.clip(v, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8).tobytes())
    enc.stdin.close(); enc.wait()
    s = int(secs * FPS) * 2
    print(f"{kind}: {w.A} animals {1e3 * tw / s:.3f} ms a step; {n} specks {1e3 * tp / s:.3f} ms ({seen / s:.0f} ring sums); finite {np.isfinite(w.X).all()}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]))
