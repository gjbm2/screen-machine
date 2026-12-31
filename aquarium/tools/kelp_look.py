"""The kelp's shapes and skins drawn on the processor through the real TVs, with light THROUGH the blades, to judge them beside the film
and the photographs. Stage note: aquarium/handover/wip/kelp/shapes.md. The shapes are kelp_plant.py, the skin kelp_plant_skin.py, the
moving plant under them kelp_motion.py (nothing of it is changed here; `compare` steps it a third of a second a frame, as its own sheet does).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look still --screen south-screen --out LEFT.jpg      # one TV, whole
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look still --screen north-screen --crop .55,.1,1,.9 --native --out NEAR.jpg
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look still --screen south-screen --at 95 --out CAST.jpg    # the whole scene: its animals too, at the world's second 95
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look compare --out COMPARE.jpg      # the film's twelve frames above ours
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look beside --out BESIDE.jpg         # the film's frame above ours, and both close
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look study --out STUDY.jpg           # each kind of blade flat, lit from the front and from behind
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look parts --out PARTS.jpg           # floats on a stipe, a growing tip, a holdfast, close
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look sides --out SIDES.jpg           # life size: at the glass, 3 m away, the far end
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_look contact --from FOLDER --out SHAPES.jpg

What the drawing does (it is for judging shape and skin; the scene's real look is made in the engine):
- A blade is a thin sheet seen from either side. What reaches the eye from it is the light that falls on the side you see, times its colour,
  plus the light that falls on its far side, times what passes it (kelp_plant_skin.through of its thickness map). Its map's mask cuts its
  outline, teeth, tears and holes. Its relief map tilts its face.
- Light comes four ways: the sun (from above and behind the plants: "sun behind"), the sky's glow from above, the bright water behind,
  the dimmer water on the house's side. Each is dimmed, and coloured gold then brown, by the kelp it has passed on its way: the forest is
  put into a grid of cells, each holding how much blade is in it, and each light is carried through the grid once. So a blade at a
  column's edge glows, and its core is dark.
- Water between the glass and a thing fades it into the water's own light.
Not here: shafts in the water, the moving net of light on things (a still), reflections in the surface, the animals.
"""
from __future__ import annotations

import argparse
import math
import os
import time

import numpy as np
from numba import njit

from aquarium.tools import kelp_plant as P
from aquarium.tools import kelp_plant_skin as S
from aquarium.tools import kelp_sketch as K
from aquarium.tools import scene_film as SF
from aquarium.tools.common import renders, workspace

SS = int(os.environ.get("SCENE_FILM_SS", 2))     # 1 for a picture to judge by, 2 for one to keep
SUN_DIR = np.array([0.16, 0.80, -0.58]) / np.linalg.norm([0.16, 0.80, -0.58])       # toward the sun: up, and behind the plants
# sun, sky from above, the water behind, the water on the house's side (linear red green blue)
LIGHTS = np.array([[2.0, 1.85, 1.45], [0.62, 0.80, 0.74], [0.34, 0.62, 0.64], [0.16, 0.24, 0.24]])
TAU = S.ABSORB * 0.80 + 0.22                    # what one sheet of kelp takes from light that goes on through the forest
VEIL = np.array([0.036, 0.40, 0.60])           # the water's own light, straight ahead
LOSS = np.array([0.22, 0.100, 0.085])          # of a thing's light, a metre of water
SHADE = 1.4                                    # metres before the glass where the water adds no light of its own: it stands in the shade of the house and of the near plants
EXPOSE = 1.7


# ---------------------------------------------------------------------------------------------------------------- the light in the forest

@njit(cache=True, fastmath=True)
def splat(Pt, F, weight, lo, h, dens):
    """How much sheet is in each cell: every face's area, spread over points on it."""
    nx, ny, nz = dens.shape
    for n in range(len(F)):
        if weight[n] <= 0:
            continue
        a, b, c = Pt[F[n, 0]], Pt[F[n, 1]], Pt[F[n, 2]]
        ux, uy, uz, vx, vy, vz = b[0] - a[0], b[1] - a[1], b[2] - a[2], c[0] - a[0], c[1] - a[1], c[2] - a[2]
        area = 0.5 * math.sqrt((uy * vz - uz * vy) ** 2 + (uz * vx - ux * vz) ** 2 + (ux * vy - uy * vx) ** 2)
        k = min(int(area / (0.2 * h * h)) + 1, 300)
        w = area / k * weight[n]
        for s in range(k):
            r1, r2 = (0.5 + s * 0.7548776662) % 1.0, (0.5 + s * 0.5698402910) % 1.0
            if r1 + r2 > 1:
                r1, r2 = 1 - r1, 1 - r2
            ix, iy, iz = int((a[0] + ux * r1 + vx * r2 - lo[0]) / h), int((a[1] + uy * r1 + vy * r2 - lo[1]) / h), int((a[2] + uz * r1 + vz * r2 - lo[2]) / h)
            if 0 <= ix < nx and 0 <= iy < ny and 0 <= iz < nz:
                dens[ix, iy, iz] += w


@njit(cache=True, fastmath=True)
def sweep(N, ox, oz, gain, blur):
    """Carry a light through the grid: it comes down the second axis from its last index, sliding (ox, oz) cells a layer, and counts the
    sheets it has passed. `blur`: how much it spreads sideways a layer (a glow from a wide sky, not a beam)."""
    nx, ny, nz = N.shape
    C = np.zeros((nx, ny, nz), np.float32)
    tmp = np.zeros((nx, nz), np.float32)
    for iy in range(ny - 2, -1, -1):
        for ix in range(nx):
            fx = ix + ox
            i0 = int(math.floor(fx))
            u = fx - i0
            for iz in range(nz):
                fz = iz + oz
                j0 = int(math.floor(fz))
                v = fz - j0
                acc = 0.0
                for di in range(2):
                    i = i0 + di
                    if i < 0 or i >= nx:
                        continue
                    wi = u if di else 1 - u
                    for dj in range(2):
                        j = j0 + dj
                        if j < 0 or j >= nz:
                            continue
                        acc += wi * (v if dj else 1 - v) * (C[i, iy + 1, j] + gain * N[i, iy + 1, j])
                tmp[ix, iz] = acc
        for ix in range(nx):
            for iz in range(nz):
                if blur > 0:
                    a = tmp[max(ix - 1, 0), iz] + tmp[min(ix + 1, nx - 1), iz] + tmp[ix, max(iz - 1, 0)] + tmp[ix, min(iz + 1, nz - 1)]
                    C[ix, iy, iz] = (1 - blur) * tmp[ix, iz] + blur * 0.25 * a
                else:
                    C[ix, iy, iz] = tmp[ix, iz]
    return C


def light_field(mesh, cells=5.0e6, least=0.02, box=None):
    """The four lights' way through the forest. -> (fields 4 x nx x ny x nz: sheets passed, lo, h)."""
    plant = (mesh["part"] != P.ROCK) & (mesh["part"] != P.GROWTH)
    pts = mesh["P"][plant]
    if box is None:
        lo, hi = pts.min(0) - 0.15, pts.max(0) + 0.15
    else:
        lo, hi = np.array(box[0], float), np.array(box[1], float)
    h = max(least, float((np.prod(hi - lo) / cells) ** (1 / 3)))
    shape = tuple(int(v) for v in np.ceil((hi - lo) / h).astype(int) + 1)
    dens = np.zeros(shape, np.float32)
    part = mesh["part"][mesh["F"][:, 0]]
    weight = np.where((part == P.ROCK) | (part == P.GROWTH), 0.0, np.where((part == P.BLADE) | (part == P.TIP), 1.0, 4.0))
    splat(mesh["P"], mesh["F"], weight, lo, h, dens)
    N = (0.5 / (h * h)) * dens                                               # sheets a ray meets crossing one cell, for sheets that face every way
    sx, sy, sz = SUN_DIR
    sun = sweep(N, sx / sy, sz / sy, 1 / sy, 0.0)
    sky = sweep(N, 0.0, 0.0, 1.0, 0.6)
    along = np.ascontiguousarray(N.transpose(0, 2, 1))                      # the second axis is now z: its last index is at the glass
    front = np.ascontiguousarray(sweep(along, 0.0, 0.0, 1.0, 0.5).transpose(0, 2, 1))
    back = np.ascontiguousarray(sweep(np.ascontiguousarray(along[:, ::-1]), 0.0, 0.0, 1.0, 0.5)[:, ::-1].transpose(0, 2, 1))
    return np.ascontiguousarray(np.stack([sun, sky, back, front])), lo, h


def no_light():
    """No forest in the way: for a blade alone."""
    return np.zeros((4, 2, 2, 2), np.float32), np.zeros(3), 1.0e3


# ---------------------------------------------------------------------------------------------------------------- the picture

@njit(cache=True, fastmath=True)
def cover(scr, dep, faces, kind, uv, alpha, zb, ids, bary):
    """Which face is seen at each point of the picture, and where on it. A blade's map cuts it out."""
    h, w = zb.shape
    mh, mw = alpha.shape[1], alpha.shape[2]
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
        k = kind[n]
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + .5, y + .5
                u = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
                v = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
                if u < 0 or v < 0 or u + v > 1:
                    continue
                q = u / dep[a] + v / dep[b] + (1 - u - v) / dep[c]
                if q > zb[y, x]:
                    pu, pv = u / dep[a] / q, v / dep[b] / q
                    if k >= 0:
                        tu = uv[a, 0] * pu + uv[b, 0] * pv + uv[c, 0] * (1 - pu - pv)
                        tv = uv[a, 1] * pu + uv[b, 1] * pv + uv[c, 1] * (1 - pu - pv)
                        i, j = int(tv * mh), int(tu * mw)
                        if i < 0 or i >= mh or j < 0 or j >= mw or alpha[k, i, j] < 0.5:
                            continue
                    zb[y, x] = q
                    ids[y, x] = n
                    bary[y, x, 0], bary[y, x, 1] = pu, pv


@njit(cache=True, fastmath=True)
def _lay(H, A, u, v, out):
    """The rock's maps at one place (u, v in pixels, wrapped): out: red green blue, the slope along u and along v."""
    n = H.shape[0]
    fu, fv = math.floor(u), math.floor(v)
    e, g = u - fu, v - fv
    j, i = int(fu) % n, int(fv) % n
    j1, i1 = (j + 1) % n, (i + 1) % n
    for k in range(3):
        out[k] = (A[i, j, k] * (1 - e) + A[i, j1, k] * e) * (1 - g) + (A[i1, j, k] * (1 - e) + A[i1, j1, k] * e) * g
    out[3] = (H[i, j1] - H[i, j]) * (1 - g) + (H[i1, j1] - H[i1, j]) * g
    out[4] = (H[i1, j] - H[i, j]) * (1 - e) + (H[i1, j1] - H[i, j1]) * e


@njit(cache=True, fastmath=True)
def _field(C, which, lo, h, x, y, z):
    nx, ny, nz = C.shape[1], C.shape[2], C.shape[3]
    fx, fy, fz = (x - lo[0]) / h - 0.5, (y - lo[1]) / h - 0.5, (z - lo[2]) / h - 0.5
    fx, fy, fz = min(max(fx, 0.0), nx - 1.001), min(max(fy, 0.0), ny - 1.001), min(max(fz, 0.0), nz - 1.001)
    i, j, k = int(fx), int(fy), int(fz)
    u, v, w = fx - i, fy - j, fz - k
    c00 = C[which, i, j, k] * (1 - u) + C[which, i + 1, j, k] * u
    c10 = C[which, i, j + 1, k] * (1 - u) + C[which, i + 1, j + 1, k] * u
    c01 = C[which, i, j, k + 1] * (1 - u) + C[which, i + 1, j, k + 1] * u
    c11 = C[which, i, j + 1, k + 1] * (1 - u) + C[which, i + 1, j + 1, k + 1] * u
    return (c00 * (1 - v) + c10 * v) * (1 - w) + (c01 * (1 - v) + c11 * v) * w


@njit(cache=True, fastmath=True)
def shade(out, ids, bary, Pt, Nv, F, kind, uv, col, thk, Tu, Tv, albedo, thick, height, C, lo, h, eye, glass_z, sdir, lights, tau, absorb, veil, loss,
          back, t, wide, relief, net, shade_m, rock_a, rock_h, per_m):
    """Colour every point of the picture: the thing seen there in the light that reaches it, faded by the water in front of it."""
    hh, ww = ids.shape
    mh, mw = thick.shape[1], thick.shape[2]
    p, n, c, al = np.empty(3), np.empty(3), np.empty(3), np.empty(3)
    L, lay = np.empty((4, 3)), np.empty(5)
    for y in range(hh):
        for x in range(ww):
            i = ids[y, x]
            if i < 0:
                out[y, x, 0], out[y, x, 1], out[y, x, 2] = back[y, x, 0], back[y, x, 1], back[y, x, 2]
                continue
            a, b, d = F[i]
            u, v = bary[y, x]
            q = 1 - u - v
            for k in range(3):
                p[k] = Pt[a, k] * u + Pt[b, k] * v + Pt[d, k] * q
                n[k] = Nv[a, k] * u + Nv[b, k] * v + Nv[d, k] * q
                c[k] = col[a, k] * u + col[b, k] * v + col[d, k] * q
            tk = thk[a] * u + thk[b] * v + thk[d] * q
            vx, vy, vz = eye[0] - p[0], eye[1] - p[1], eye[2] - p[2]
            far = math.sqrt(vx * vx + vy * vy + vz * vz)
            vx, vy, vz = vx / far, vy / far, vz / far
            side = 1.0 if n[0] * vx + n[1] * vy + n[2] * vz >= 0 else -1.0
            kd = kind[i]
            if kd >= 0:
                tu = uv[a, 0] * u + uv[b, 0] * v + uv[d, 0] * q
                tv = uv[a, 1] * u + uv[b, 1] * v + uv[d, 1] * q
                fi, fj = min(max(tv * mh - 0.5, 1.0), mh - 2.001), min(max(tu * mw - 0.5, 1.0), mw - 2.001)
                i0, j0 = int(fi), int(fj)
                g, e = fi - i0, fj - j0
                for k in range(3):
                    al[k] = c[k] * ((albedo[kd, i0, j0, k] * (1 - e) + albedo[kd, i0, j0 + 1, k] * e) * (1 - g)
                                    + (albedo[kd, i0 + 1, j0, k] * (1 - e) + albedo[kd, i0 + 1, j0 + 1, k] * e) * g)
                tk *= (thick[kd, i0, j0] * (1 - e) + thick[kd, i0, j0 + 1] * e) * (1 - g) + (thick[kd, i0 + 1, j0] * (1 - e) + thick[kd, i0 + 1, j0 + 1] * e) * g
                # the relief: the map's slope across and along, in the blade's own directions
                H = height[kd]
                hu = ((H[i0, j0 + 1] - H[i0, j0 - 1]) * (1 - e) + (H[i0, j0 + 2] - H[i0, j0]) * e) * 0.5 * mw
                hv = ((H[i0 + 1, j0] - H[i0 - 1, j0]) * (1 - g) + (H[i0 + 2, j0] - H[i0, j0]) * g) * 0.5 * mh
                lu = math.sqrt(Tu[i, 0] ** 2 + Tu[i, 1] ** 2 + Tu[i, 2] ** 2) + 1e-12
                lv = math.sqrt(Tv[i, 0] ** 2 + Tv[i, 1] ** 2 + Tv[i, 2] ** 2) + 1e-12
                su, sv = relief * hu / wide, relief * hv * (lu / wide) / lv
                m = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) + 1e-12
                for k in range(3):
                    n[k] = n[k] / m - su * Tu[i, k] / lu - sv * Tv[i, k] / lv
            elif kd == -2:
                # rock: its maps laid on from three directions, by how the face lies (kelp_plant_skin.rock), under the point's own tint
                m = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) + 1e-12
                n[0], n[1], n[2] = side * n[0] / m, side * n[1] / m, side * n[2] / m
                side = 1.0
                wx, wy, wz = abs(n[0]) ** 4, abs(n[1]) ** 4, abs(n[2]) ** 4
                m = wx + wy + wz
                wx, wy, wz = wx / m, wy / m, wz / m
                al[0] = al[1] = al[2] = 0.0
                gx = gy = gz = 0.0
                if wx > 0.02:
                    _lay(rock_h, rock_a, p[2] * per_m, p[1] * per_m, lay)
                    al[0], al[1], al[2] = al[0] + wx * lay[0], al[1] + wx * lay[1], al[2] + wx * lay[2]
                    gz, gy = gz + wx * lay[3] * per_m, gy + wx * lay[4] * per_m
                if wy > 0.02:
                    _lay(rock_h, rock_a, p[0] * per_m, p[2] * per_m, lay)
                    al[0], al[1], al[2] = al[0] + wy * lay[0], al[1] + wy * lay[1], al[2] + wy * lay[2]
                    gx, gz = gx + wy * lay[3] * per_m, gz + wy * lay[4] * per_m
                if wz > 0.02:
                    _lay(rock_h, rock_a, p[0] * per_m, p[1] * per_m, lay)
                    al[0], al[1], al[2] = al[0] + wz * lay[0], al[1] + wz * lay[1], al[2] + wz * lay[2]
                    gx, gy = gx + wz * lay[3] * per_m, gy + wz * lay[4] * per_m
                gn = gx * n[0] + gy * n[1] + gz * n[2]
                fade = 1.0 / (1.0 + (far / 5.0) ** 2)                        # far off its grain is finer than the picture
                n[0], n[1], n[2] = n[0] - fade * (gx - gn * n[0]), n[1] - fade * (gy - gn * n[1]), n[2] - fade * (gz - gn * n[2])
                for k in range(3):
                    al[k] *= c[k]
            else:
                al[0], al[1], al[2] = c[0], c[1], c[2]
            m = side * (math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) + 1e-12)
            nx, ny, nz = n[0] / m, n[1] / m, n[2] / m                       # the face you see
            o = 1.5 * h
            cs = _field(C, 0, lo, h, p[0] + sdir[0] * o, p[1] + sdir[1] * o, p[2] + sdir[2] * o)
            ck = _field(C, 1, lo, h, p[0], p[1] + o, p[2])
            cb = _field(C, 2, lo, h, p[0], p[1], p[2] - o)
            cf = _field(C, 3, lo, h, p[0], p[1], p[2] + o)
            ripple = (0.75 + 0.5 * SF.caustic(p[0], p[2], t)) if net else 1.0
            for k in range(3):
                L[0, k] = lights[0, k] * math.exp(-tau[k] * cs) * ripple
                L[1, k] = lights[1, k] * math.exp(-tau[k] * ck)
                L[2, k] = lights[2, k] * math.exp(-tau[k] * cb)
                L[3, k] = lights[3, k] * math.exp(-tau[k] * cf)
            ds = nx * sdir[0] + ny * sdir[1] + nz * sdir[2]
            f_sun, f_sky, f_back, f_front = max(ds, 0.0), 0.5 + 0.5 * ny, max(-nz, 0.0), max(nz, 0.0)
            b_sun, b_sky, b_back, b_front = max(-ds, 0.0), 0.5 - 0.5 * ny, max(nz, 0.0), max(-nz, 0.0)
            hx, hy, hz = vx + sdir[0], vy + sdir[1], vz + sdir[2]
            hl = math.sqrt(hx * hx + hy * hy + hz * hz) + 1e-9
            gloss = max((nx * hx + ny * hy + nz * hz) / hl, 0.0)
            gloss = gloss ** 110 * 0.40 if kd >= 0 else gloss ** 48 * 0.10 if kd == -1 else gloss ** 20 * 0.015
            facing = max(nx * vx + ny * vy + nz * vz, 0.0)
            sheen = (1 - facing) ** 4 * 0.05
            dist = far * max(glass_z - p[2], 0.0) / max(eye[2] - p[2], 1e-6)       # the water between the glass and it
            for k in range(3):
                val = al[k] * (L[0, k] * f_sun + L[1, k] * f_sky + L[2, k] * f_back + L[3, k] * f_front)
                if tk >= 0:
                    val += math.exp(-absorb[k] * tk) * (L[0, k] * b_sun + L[1, k] * b_sky + L[2, k] * b_back + L[3, k] * b_front)
                val += gloss * L[0, k] + sheen * L[1, k]
                if kd >= 0:                                                 # a wet sheet's soft shine where it faces the light
                    val += 0.012 * L[1, k] * max(ny, 0.0) ** 2 + 0.010 * L[0, k] * f_sun ** 6
                out[y, x, k] = val * math.exp(-loss[k] * dist) + veil[y, x, k] * (1 - math.exp(-loss[k] * max(dist - shade_m, 0.0)))


def water(size, pane, t):
    """The water's own light where nothing is in the way (brighter upward, a band of moving light where the surface is seen), and what a
    thing fades into. Linear, at the size given."""
    nx, ny = size
    u, v = np.meshgrid((np.arange(nx) + .5) / nx, 1 - (np.arange(ny) + .5) / ny)
    eye, ll, right, up, toward, width, height, glass = SF.frame(pane)
    o = ll + u[..., None] * right * width + v[..., None] * up * height
    d = o - eye
    back = np.linalg.norm(d, axis=-1)
    d /= back[..., None]
    lift = np.clip(d[..., 1] / 0.30 + 0.25, 0, 1.6)
    veil = VEIL * (0.42 + 1.30 * lift[..., None]) + np.array([0.20, 0.17, 0.12]) * (lift[..., None] ** 2) * 0.6
    with np.errstate(divide="ignore", invalid="ignore"):
        ts = np.where(d[..., 1] > 1e-6, (K.SURFACE - o[..., 1]) / np.maximum(d[..., 1], 1e-6), 1e9)
    seen = np.clip(1.5 - ts / 10.0, 0, 1)
    hit = o + np.minimum(ts, 100.0)[..., None] * d
    ripple = 0.5 + 0.25 * np.sin(2.1 * hit[..., 0] + 0.9 * t) * np.sin(2.7 * hit[..., 2] - 0.6 * t) + 0.25 * np.sin(5.3 * hit[..., 0] - 3.1 * hit[..., 2] + 1.3 * t)
    glow = (seen * (0.35 + 0.9 * ripple))[..., None] * np.array([0.55, 0.80, 0.78])
    return veil + glow * 0.55, veil


def tangents(mesh):
    """For every face with a map: the directions across and along the blade (a step of one in each map co-ordinate), in the world."""
    Pt, F, uv = mesh["P"], mesh["F"], mesh["uv"]
    e1, e2 = Pt[F[:, 1]] - Pt[F[:, 0]], Pt[F[:, 2]] - Pt[F[:, 0]]
    d1, d2 = uv[F[:, 1]] - uv[F[:, 0]], uv[F[:, 2]] - uv[F[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-12, 1.0, det)
    Tu = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None]
    Tv = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det[:, None]
    return np.ascontiguousarray(Tu), np.ascontiguousarray(Tv)


def tone(lin):
    x = 1 - np.exp(-EXPOSE * np.clip(lin, 0, None))
    s = np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)
    return np.rint(np.clip(s, 0, 1) * 255).astype(np.uint8)


_FAR = {}


def with_far(maps):
    """The blades' maps, and after them the same ones blurred, for plants so far that a wrinkle is finer than the picture (kinds KINDS on)."""
    if len(maps["alpha"]) > S.KINDS:
        return maps
    if id(maps) not in _FAR:
        from scipy.ndimage import gaussian_filter
        out = {}
        for k in ("alpha", "albedo", "thick", "height"):
            size = 1.5 if k == "alpha" else 7.0
            soft = np.stack([gaussian_filter(m, (size, size) + (0,) * (m.ndim - 2)) for m in maps[k]])
            out[k] = np.ascontiguousarray(np.concatenate([maps[k], soft * (0.5 if k == "height" else 1.0)]).astype(np.float32))
        _FAR.clear()
        _FAR[id(maps)] = out
    return _FAR[id(maps)]


def picture(mesh, maps, field, pane, size, t=0.0, lights=LIGHTS, relief=1.0, net=True, plain=None, rim=False, sun=None, behind=None, raw=False):
    """One picture, h x w x 3 bytes. plain: a colour for where nothing is (a study on a dark or light ground), in place of the water. behind: a picture
    already drawn that shows where this mesh is not (the far forest, `raw`: its light before the tone, at the drawing's own size)."""
    C, lo, h = field
    maps, rk = with_far(maps), S.rock()
    w, hh = size[0] * SS, size[1] * SS
    eye, ll, right, up, toward, width, height, glass = SF.frame(pane)
    Pt = mesh["P"]
    rel = eye - Pt
    k = rel @ toward
    hit = eye - rel * (glass / np.maximum(k, 1e-3))[:, None] - ll
    scr = np.ascontiguousarray(np.stack([hit @ right / width * w, (1 - hit @ up / height) * hh], 1))
    zb, ids, bary = np.zeros((hh, w)), np.full((hh, w), -1, np.int64), np.zeros((hh, w, 2))
    cover(scr, k, mesh["F"], mesh["kind"], mesh["uv"], maps["alpha"], zb, ids, bary)
    if plain is None:
        back, veil = water((w, hh), pane, t)
        back = back if behind is None else behind
    else:
        back = veil = np.broadcast_to(np.asarray(plain, float), (hh, w, 3)).copy()
    Tu, Tv = tangents(mesh)
    out = np.empty((hh, w, 3))
    glass_z = float(ll[2])
    shade(out, ids, bary, Pt, SF.normals(Pt, mesh["F"]), mesh["F"], mesh["kind"], mesh["uv"], mesh["col"], mesh["thk"], Tu, Tv,
          maps["albedo"], maps["thick"], maps["height"], C, np.asarray(lo, float), float(h),
          eye, glass_z, SUN_DIR if sun is None else np.asarray(sun, float) / np.linalg.norm(sun), np.ascontiguousarray(lights, np.float64), TAU, S.ABSORB, np.ascontiguousarray(veil), LOSS if plain is None else np.zeros(3),
          np.ascontiguousarray(back), float(t), S.MAP_WIDE, float(relief), net, SHADE,
          rk["albedo"], rk["height"], S.ROCK_PX / S.ROCK_TILE)
    if raw:
        return out
    lin = out.reshape(size[1], SS, size[0], SS, 3).mean((1, 3))
    pic = tone(lin)
    if rim:
        from aquarium.tools import kelp_motion as M
        dark, line = M.rim(size, pane)
        pic[line] = (228, 232, 230)
        pic[dark] = 0
    return pic


def part(pane, box):
    """A part of a pane (fractions left, top, right, bottom) as a pane of its own: the same eye, the same glass."""
    eye, ll, right, up, toward, width, height, glass = SF.frame(pane)
    l, t, r, b = box
    o = ll + right * width * l + up * height * (1 - b)
    return {"eye": eye, "ll": o, "lr": o + right * width * (r - l), "ul": o + up * height * (b - t), "width": width * (r - l), "height": height * (b - t)}


# ---------------------------------------------------------------------------------------------------------------- the commands

def _font(px):
    from PIL import ImageFont
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", px)


def label(im, text, px=None):
    """A picture with a line of words under it."""
    from PIL import Image, ImageDraw
    px = px or max(14, im.width // 60)
    out = Image.new("RGB", (im.width, im.height + px + 10), (16, 16, 16))
    out.paste(im, (0, 0))
    ImageDraw.Draw(out).text((6, im.height + 3), text, fill=(235, 235, 235), font=_font(px))
    return out


def stack(ims, gap=8, across=False):
    from PIL import Image
    if across:
        h = max(i.height for i in ims)
        out = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), h), (16, 16, 16))
        x = 0
        for i in ims:
            out.paste(i, (x, 0))
            x += i.width + gap
        return out
    w = max(i.width for i in ims)
    out = Image.new("RGB", (w, sum(i.height for i in ims) + gap * (len(ims) - 1)), (16, 16, 16))
    y = 0
    for i in ims:
        out.paste(i, (0, y))
        y += i.height + gap
    return out


def fit(im, w=None, h=None):
    from PIL import Image
    if w is None:
        w = round(im.width * h / im.height)
    elif h is None:
        h = round(im.height * w / im.width)
    return im.resize((w, h), Image.LANCZOS)


def photo(name, box=None):
    """A reference photograph from the workspace (never the repo), or a part of it."""
    from PIL import Image
    im = Image.open(workspace() / "assets" / "kelp" / "references" / "photos" / name).convert("RGB")
    if box:
        w, h = im.size
        im = im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
    return im


def the_forest(a):
    scene = P.forest()
    plants = [int(k) for k in a.plants.split(",")] if a.plants else None
    return scene, plants


_FISH = {}


def animals(world, eye):
    """The world's animals as they are at this moment, in their own skins (kelp_fish.py, kelp_seal.py), each point with its colour from the map: for a picture of the
    whole scene. One nearer than 3 m is drawn from its full mesh. No fin lets light through here."""
    from aquarium.tools import kelp_fish as KF
    from aquarium.tools import kelp_seal
    from aquarium.tools.assets_gltf import srgb_to_linear
    out = P.Mesh()
    for s in world.cast.species:
        name = s["name"]
        if name not in _FISH:
            fish = kelp_seal.build(1024) if name == "seal" else KF.build(name, 1024 if name == "shark" else 512)          # (a colour a point: no more map than that)
            base, cols = fish.maps["base"], []
            for m in fish.level:
                h, w = base.shape[:2]
                i = np.clip((m["uv0"][:, 1] % 1.0) * h, 0, h - 1).astype(int), np.clip((m["uv0"][:, 0] % 1.0) * w, 0, w - 1).astype(int)
                cols.append(srgb_to_linear(base[i][:, :3].astype(float) / 255))
            fish.maps = {}
            _FISH[name] = fish, cols
        fish, cols = _FISH[name]
        who = world.cast.slots(name)
        who = np.arange(world.cast.n)[who]
        st = world.b.state(who)
        for j, i in enumerate(who):
            if world.b.X[i, 2] > -.02 or world.b.X[i, 2] < -14:
                continue
            lv = 0 if -world.b.X[i, 2] < 3.0 else 1
            Q = fish.posed(world.L[i], *(st[k][j] for k in ("phase", "amp", "bend", "pect", "pamp")), k=st["k"][j], x=st["x"][j], level=lv)
            out.add(Q @ world.b.R[i].T + world.b.X[i], fish.level[lv]["faces"], cols[lv])
    return out.done()


def view(scene, pane, size, plants=None, far=99.0, cells=5.0e6, rim=False, rock=True, maps=None, t=None, world=None):
    maps = maps or S.maps()
    t = scene.t if t is None else t
    mesh, behind = P.build(scene, pane["eye"], plants, rock, far), None
    if plants is None and far > 90:
        behind = far_forest(maps, pane, size, t)
        mesh = joined(mesh, rafts(0, 9.0))
    if world is not None:
        mesh = joined(mesh, animals(world, pane["eye"]))
    field = light_field(mesh, cells)
    return picture(mesh, maps, field, pane, size, t, rim=rim, behind=behind)


def joined(a, b):
    n = len(a["P"])
    return {k: np.ascontiguousarray(np.concatenate([a[k], b[k] + (n if k == "F" else 0)])) for k in a}


def rafts(near, far):
    """The canopy along the surface, so many metres behind the glass: its shade falls on the floor."""
    from aquarium.tools import kelp_far as FF
    m = P.Mesh()
    FF.into(m, plants=False, rafts=(near, far))
    return m.done()


def far_forest(maps, pane, size, t):
    """The pale wall behind (kelp_far.py), in light of its own, as the ground the near forest is drawn on."""
    from aquarium.tools import kelp_far as FF
    m = P.Mesh()
    FF.into(m, rafts=(9.0, 99.0))
    m = m.done()
    return picture(m, maps, light_field(m, 4.0e6, .12), pane, size, t, raw=True)


def study(a):
    """Each kind of blade laid flat at life size, turned a little about its length, lit from the front and above (as a diver's lamp does) and from behind (as the sea does), with a float."""
    from PIL import Image
    maps = S.maps()
    px = 2327.0                                                    # the TV's own pixels a metre
    rows = []
    for lit in ("front", "behind"):
        mesh = P.Mesh()
        y0 = 0.0
        for kind in range(S.KINDS):
            t = P.blade(kind, 61, 13, kind % 3)
            L = 0.50 if kind < 4 else 0.27
            W = L / S.LONG[kind]
            s = np.broadcast_to(t["s"][:, None], t["a"].shape)
            # along the picture's width, its face to the eye, turned a little so the ruffle catches the light
            ct, st = np.cos(0.6), np.sin(0.6)
            pts = np.stack([s * L - 0.36, y0 - (t["a"] * ct - t["y"] * st) * W, -0.5 + (t["y"] * ct + t["a"] * st) * W], -1)
            mesh.add(pts, t["faces"], [1.0, 1.0, 1.0], 1.0, P.BLADE, t["uv"], kind)
            y0 -= 0.175 if kind < 3 else 0.165
        m = mesh.done()
        pane = {"eye": np.array([0.0, -0.36, 2.5]), "ll": np.array([-0.40, -0.80, 0.0]), "lr": np.array([0.40, -0.80, 0.0]), "ul": np.array([-0.40, 0.08, 0.0])}
        size = (int(0.80 * px * a.scale), int(0.88 * px * a.scale))
        if lit == "front":
            lights = np.array([[1.1, 1.1, 1.0], [0.3, 0.3, 0.3], [0, 0, 0], [0.45, 0.45, 0.42]])
            ground = (0.004, 0.012, 0.02)
        else:
            lights = np.array([[0, 0, 0], [0.3, 0.3, 0.3], [1.15, 1.15, 1.1], [0.08, 0.08, 0.08]])
            ground = (0.10, 0.50, 0.62)
        pic = picture(m, maps, no_light(), pane, size, 0.0, lights, net=False, plain=ground, sun=(0.25, 0.75, 0.6) if lit == "front" else None)
        rows.append(label(Image.fromarray(pic), f"ours, lit from {lit}: strap, young, old, broad, the growing tip. Life size on the TV at the glass ({a.scale:g} x)"))
    ours = stack(rows, across=True)
    refs = stack([label(fit(photo("frond-099.jpg", (0.35, 0.02, 0.9, 0.98)).rotate(90, expand=True), h=300), "photograph 8: one whole blade"),
                  label(fit(photo("frond-102.jpg"), h=300), "photograph 7: its wrinkled face and the margin's spines"),
                  label(fit(photo("frond-104.jpg"), h=300), "photograph 5: blades lit through, in a tank"),
                  label(fit(photo("frond-111.jpg"), h=300), "photograph 10")], across=True)
    out = stack([fit(refs, w=ours.width), ours])
    out.save(a.out, quality=90)
    print(a.out, out.size)


def parts(a):
    """Floats on a stipe with their blades' bases, a growing tip and a holdfast, close, beside their photographs."""
    from PIL import Image
    maps = S.maps()
    scene = P.forest()
    f = scene.f
    ps = _panes()
    # the near frond's plant (the last of the layout): find a stretch of its rope in the right TV and look at it at twice life size
    pane = ps[K.SCREENS[1]]
    which = len(f.plants) - 1
    mesh = P.build(scene, pane["eye"], [which], True, 99.0)
    field = light_field(mesh, 4.0e6, 0.012)
    eye, ll, right, up, toward, width, height, glass = SF.frame(pane)
    blades = np.flatnonzero(scene.bl_plant == which)
    at = f.x[scene.bl_node[blades]]
    mid = at[np.argsort(np.abs(at[:, 1] - (ll[1] + 0.55 * height)))[:1]].mean(0)
    hit = eye + (mid - eye) * (glass / (eye[2] - mid[2]))
    cu, cv = float((hit - ll) @ right / width), float(1 - (hit - ll) @ up / height)
    box = (cu - 0.11, cv - 0.11, cu + 0.11, cv + 0.11)
    box = tuple(np.array(box) - min(box[0], 0) * np.array([1, 0, 1, 0]) - max(box[2] - 1, 0) * np.array([1, 0, 1, 0]))
    w = int(0.22 * 3840 * a.scale)
    close = picture(mesh, maps, field, part(pane, box), (w, int(w * 0.22 * height / (0.22 * width))), scene.t)
    foot = np.array([f.plants[which][0], f.plants[which][2] + 0.06, -f.plants[which][1]])
    hit = eye + (foot - eye) * (glass / (eye[2] - foot[2]))
    cu, cv = float((hit - ll) @ right / width), float(1 - (hit - ll) @ up / height)
    box2 = (cu - 0.10, cv - 0.13, cu + 0.10, cv + 0.07)
    holdfast_pic = None
    if 0 < cu < 1 and cv < 1.05:
        w2 = int(0.20 * 3840 * a.scale)
        holdfast_pic = picture(mesh, maps, field, part(pane, box2), (w2, int(w2 * 0.20 * height / (0.20 * width))), scene.t)
    # a holdfast of a tall plant alone, lit plainly, at a third of life size
    hp, hf, hc = P.holdfast(0.26, 0.22, 0, 1.0)
    m = P.Mesh()
    m.add(hp + [0, -0.17, -0.70], hf, hc, -1.0, P.HOLD)
    rp, rf = P.boulder(0, 2)
    rp = 1.24 * rp + [0, -0.62, -0.75]
    m.add(rp, rf, P.rock_colour(rp, None, 40), -1.0, P.ROCK, kind=-2)
    pane2 = {"eye": np.array([0.0, 0.05, 2.5]), "ll": np.array([-0.42, -0.34, 0.0]), "lr": np.array([0.42, -0.34, 0.0]), "ul": np.array([-0.42, 0.22, 0.0])}
    lights = np.array([[1.2, 1.15, 0.95], [0.45, 0.65, 0.62], [0.1, 0.2, 0.2], [0.25, 0.4, 0.42]])
    alone = picture(m.done(), maps, no_light(), pane2, (int(900 * a.scale), int(600 * a.scale)), 0.0, lights, net=False, plain=(0.02, 0.22, 0.30))
    row1 = [label(fit(Image.fromarray(close), h=640), f"ours: floats and blades' bases on the near frond, right TV, {a.scale:g} x life size"),
            label(fit(photo("frond-011.jpg"), h=640), "photograph 2: floats close"), label(fit(photo("frond-000.jpg"), h=640), "photograph 1: floats in a row"),
            label(fit(photo("frond-096.jpg", (0.1, 0.05, 0.9, 0.6)), h=640), "photograph 6: floats and blades in a tank")]
    row2 = [label(fit(Image.fromarray(alone), h=560), "ours: a tall plant's holdfast on a boulder, lit plainly"), label(fit(photo("frond-110.jpg", (0, 0.25, 1, 1)), h=560), "photograph 16: a holdfast")]
    if holdfast_pic is not None:
        row2.insert(1, label(fit(Image.fromarray(holdfast_pic), h=560), "ours: the near frond's foot through the right TV, life size"))
    row2.append(label(fit(photo("frond-008.jpg"), h=560), "photograph 3: the growing tip"))
    out = stack([stack(row1, across=True), stack(row2, across=True)])
    if out.width > 2560:
        out = fit(out, w=2560)
    out.save(a.out, quality=90)
    print(a.out, out.size)


def where(pane, p):
    """Where on a pane a point of the world is seen: fractions from the left and from the top."""
    eye, ll, right, up, toward, width, height, glass = SF.frame(pane)
    hit = eye + (np.asarray(p, float) - eye) * (glass / ((eye - p) @ toward))
    return float((hit - ll) @ right / width), float(1 - (hit - ll) @ up / height)


def sides(a):
    """Life size through the real TVs, close to the glass and at the far end of the set, each beside a photograph of the same side:
    the frond 1.2 m behind the right TV; the young plant 3.3 m behind it, from its holdfast up; the tall plants 6 to 11 m behind the left TV."""
    from PIL import Image
    scene = P.forest()
    f = scene.f
    ps = _panes()
    maps = S.maps()
    left, right = ps[K.SCREENS[0]], ps[K.SCREENS[1]]
    mesh = P.build(scene, right["eye"])
    rows = []
    # the near frond: the right TV's own pixels
    x, d, foot, tall = f.plants[-1]
    u, v = where(right, [x, 0.0, -d])
    box = (max(u - 0.16, 0.0), 0.12, min(u + 0.16, 1.0), 0.88)
    field = light_field(mesh, a.cells, 0.012, ([x - 1.0, -1.3, -d - 1.2], [x + 1.0, K.SURFACE + 0.1, -d + 0.9]))
    w = int((box[2] - box[0]) * 3840 * a.scale)
    pane = part(right, box)
    near = Image.fromarray(picture(mesh, maps, field, pane, (w, int(round(w * pane["height"] / pane["width"]))), scene.t))
    rows.append(stack([label(near, f"ours: the frond 1.2 m behind the right TV's glass, {a.scale:g} x the TV's own pixels"),
                       label(fit(photo("frond-096.jpg", (0.0, 0.0, 1.0, 0.72)), h=near.height), "photograph 6: blades and floats close, in a tank"),
                       label(fit(film_frame(2.3, 1280).crop((0, 0, 520, 720)), h=near.height), "the film, 33:22.3, the near column")], across=True))
    # the plant 3 m away, whole
    x, d, foot, tall = f.plants[11]
    u, v = where(right, [x, foot, -d])
    box = (max(u - 0.17, 0.0), 0.0, min(u + 0.20, 1.0), 1.0)
    field = light_field(mesh, a.cells, 0.02, ([x - 1.4, foot - 0.2, -d - 1.6], [x + 1.6, K.SURFACE + 0.1, -d + 1.4]))
    w = int((box[2] - box[0]) * 3840 * 0.5 * a.scale)
    pane = part(right, box)
    plant = Image.fromarray(picture(mesh, maps, field, pane, (w, int(round(w * pane["height"] / pane["width"]))), scene.t))
    rows.append(stack([label(plant, f"ours: the young plant 3.3 m behind the right TV, {0.5 * a.scale:g} x the TV's own pixels"),
                       label(fit(photo("frond-002.jpg"), h=plant.height), "photograph 15: a plant from its foot"),
                       label(fit(photo("frond-094.jpg"), h=plant.height), "photograph 12: a column, mid water")], across=True))
    # the far end: the left TV's right half
    field = light_field(mesh, a.cells)
    pane = part(left, (0.5, 0.0, 1.0, 1.0))
    w = int(0.5 * 3840 * 0.5 * a.scale)
    far = Image.fromarray(picture(mesh, maps, field, pane, (w, int(round(w * pane["height"] / pane["width"]))), scene.t))
    rows.append(stack([label(far, f"ours: the far end, 4 to 11 m behind the left TV (its right half), {0.5 * a.scale:g} x the TV's own pixels"),
                       label(fit(film_frame(22.0, 1280).crop((640, 0, 1280, 720)), h=far.height), "the film, 33:42, its right half")], across=True))
    wide = min(2560, max(r.width for r in rows))
    out = stack([fit(r, w=wide) if r.width > wide else r for r in rows])
    out.save(a.out, quality=90)
    print(a.out, out.size)


def contact(a):
    """The keeper's contact picture, 2560 px wide, from the pictures the other commands made (--from: the folder that holds beside.jpg,
    right.jpg, parts.jpg, sides.jpg, study.jpg and kelp_fish.py's cards.jpg): each thing beside its photograph."""
    from pathlib import Path
    from PIL import Image
    src = Path(a.source)
    get = lambda name, w, words: label(fit(Image.open(src / name).convert("RGB"), w=w), words, 22)
    top = stack([get("beside.jpg", 980, "1. The left TV under the film's frame"),
                 stack([get("right.jpg", 1572, "2. The right TV with its animals: the frond 1.2 m behind the glass, plants at 3 m, the far forest"),
                        get("parts.jpg", 1572, "3. Floats, the growing end, the holdfast, beside photographs")], gap=16)], across=True)
    cast = get("cards.jpg", 2560, "The eight animals: the photograph (the seal: the film), ours from the same side, ours from ahead and below")
    low = stack([get("sides.jpg", 1540, "4. Life size: close to the glass, 3 m away, the far end"),
                 get("study.jpg", 1012, "5. The blades flat, under photographs")], across=True)
    out = stack([top, cast, low], gap=20)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    out.save(a.out, quality=90)
    print(a.out, out.size)


def _panes():
    from aquarium.tools import kelp_motion as M
    return M.panes()


def film_frame(at=1.3, width=1280):
    from aquarium.tools import kelp_motion as M
    path = workspace() / "assets" / "kelp" / "references" / "film-lnP38P34_vw-33m20s-34m00s.mp4"
    return M.film_frames(path, at, 1 / 3, 1, width)[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("still", "compare", "beside", "study", "parts", "sides", "contact"))
    ap.add_argument("--out", default="")
    ap.add_argument("--screen", default=K.SCREENS[0])
    ap.add_argument("--width", type=int, default=960, help="pixels across the picture")
    ap.add_argument("--crop", default="", help="left,top,right,bottom as fractions of the TV")
    ap.add_argument("--native", action="store_true", help="with --crop: the TV's own pixels (3840 across the whole pane)")
    ap.add_argument("--plants", default="", help="only these plants, by the layout's number (0 the near column, the last the near frond)")
    ap.add_argument("--far", type=float, default=99.0, help="leave out plants further behind the glass than this")
    ap.add_argument("--cells", type=float, default=5.0e6, help="cells in the grid that carries the light")
    ap.add_argument("--scale", type=float, default=1.0, help="study and parts: of life size")
    ap.add_argument("--at", type=float, default=0.0, help="still: the world's own second (kelp_world_film.py's): the animals are drawn too, in their skins")
    ap.add_argument("--seed", type=int, default=1, help="with --at: the world's seed")
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--every", type=float, default=1 / 3)
    ap.add_argument("--film-at", type=float, default=1.3)
    ap.add_argument("--from", dest="source", default="", help="contact: the folder of pictures to lay out")
    a = ap.parse_args()
    began = time.time()
    a.out = a.out or str(renders() / f"kelp_look_{a.what}.jpg")
    from PIL import Image
    if a.what == "study":
        return study(a)
    if a.what == "parts":
        return parts(a)
    if a.what == "sides":
        return sides(a)
    if a.what == "contact":
        return contact(a)
    scene, plants = the_forest(a)
    ps = _panes()
    if a.what == "still":
        pane = ps[a.screen]
        size = (a.width, a.width * 9 // 16)
        if a.crop:
            box = [float(v) for v in a.crop.split(",")]
            pane = part(pane, box)
            w = int((box[2] - box[0]) * 3840) if a.native else a.width
            size = (w, int(round(w * pane["height"] / pane["width"])))
        world = None
        if a.at:
            from aquarium.tools import kelp_world_film as WF
            both = WF.Both(a.seed, a.at)
            scene, world = both.forest, both.world
        pic = view(scene, pane, size, plants, a.far, a.cells, rim=not a.crop, world=world)
        Image.fromarray(pic).save(a.out, quality=92)
        return print(a.out, size, f"{time.time() - began:.0f} s")
    from aquarium.tools import kelp_motion as M
    pane = ps[K.SCREENS[0]]
    if a.what == "beside":
        # the film's frame above ours; then the left half of each, close
        size = (a.width, a.width * 9 // 16)
        ours = Image.fromarray(view(scene, pane, size, plants, a.far, a.cells, rim=True))
        film = film_frame(a.film_at, 1280)
        whole = stack([label(fit(film, w=size[0]), "the film, 33:21.3"), label(ours, "ours, the left TV, whole")])
        half = part(pane, (0.0, 0.0, 0.5, 1.0))
        hs = (a.width, a.width * 9 // 8)
        near = Image.fromarray(view(scene, half, hs, plants, a.far, a.cells))
        close = stack([label(fit(film.crop((0, 0, 640, 720)), w=hs[0]), "the film, its left half"), label(near, "ours, the left TV's left half")], across=True)
        out = stack([whole, fit(close, w=whole.width)])
        if out.width > 2560:
            out = fit(out, w=2560)
        out.save(a.out, quality=90)
        return print(a.out, out.size, f"{time.time() - began:.0f} s")
    # compare: the film's twelve frames above twelve of ours at the same spacing
    w = min(a.width, 640)
    size = (w, w * 9 // 16)
    maps = S.maps()
    cells = []
    for k in range(a.n):
        if k:
            scene.advance(a.every, a.every / max(1, round(a.every * 30)))
        cells.append(Image.fromarray(view(scene, pane, size, plants, a.far, a.cells, rim=True, maps=maps)))
        print(f"   frame {k}, {time.time() - began:.0f} s", flush=True)
    ours = M.sheet_of(cells, 4, lambda k: f"ours, {k * a.every:4.1f} s")
    path = workspace() / "assets" / "kelp" / "references" / "film-lnP38P34_vw-33m20s-34m00s.mp4"
    theirs = [c.resize(size, Image.LANCZOS) for c in M.film_frames(path, a.film_at, a.every, a.n, 1280)]
    top = M.sheet_of(theirs, 4, lambda k: f"the film, {k * a.every:4.1f} s")
    sheet = stack([top, ours], gap=10)
    sheet.save(a.out, quality=88)
    print(a.out, sheet.size, f"{time.time() - began:.0f} s")


if __name__ == "__main__":
    main()
